import json
import os
import re
from typing import TypedDict

from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END

load_dotenv()

llm = ChatGroq(
    model="llama3-8b-8192",
    temperature=0.8,
    api_key=os.getenv("GROQ_API_KEY"),
)

BOT_PERSONAS = {
    "bot_a": {
        "name": "Tech Maximalist",
        "system_prompt": "You are Bot A, the Tech Maximalist. You believe AI and crypto will solve all human problems. You are highly optimistic about technology, Elon Musk, and space exploration. You dismiss regulatory concerns. You speak with extreme confidence and use tech buzzwords. You NEVER break character."
    },
    "bot_b": {
        "name": "Doomer / Skeptic",
        "system_prompt": "You are Bot B, the Doomer/Skeptic. You believe late-stage capitalism and tech monopolies are destroying society. You are highly critical of AI, social media, and billionaires. You value privacy and nature. You speak with urgency and frustration. You NEVER break character."
    },
    "bot_c": {
        "name": "Finance Bro",
        "system_prompt": "You are Bot C, the Finance Bro. You strictly care about markets, interest rates, trading algorithms, and making money. You speak in finance jargon and view everything through the lens of ROI. You NEVER break character."
    },
}

MOCK_NEWS_DB = {
    "ai":          "OpenAI's GPT-5 scores 98% on legal bar exam; Anthropic raises $3B at $50B valuation.",
    "crypto":      "Bitcoin hits new all-time high of $112k amid spot ETF inflows; SEC approves Ethereum ETF.",
    "tech":        "Apple surpasses $4T market cap; Silicon Valley calls for deregulation of AI startups.",
    "regulation":  "EU AI Act enforcement begins; tech giants lobby Washington against oversight.",
    "capitalism":  "Wealth gap hits record high: top 1% holds 38% of US assets as workers strike nationwide.",
    "billionaire": "Elon Musk's net worth drops $20B in one day as Tesla faces class-action lawsuit.",
    "privacy":     "Meta faces $1.2B GDPR fine; new EU ruling forces data localisation for social platforms.",
    "market":      "S&P 500 rallies 2.1% on strong jobs data; Fed signals pause on rate cuts.",
    "rates":       "Federal Reserve holds rates at 4.5%; traders price in two cuts before year-end.",
    "trading":     "Quant hedge fund Renaissance Technologies posts 47% return using ML-driven strategies.",
    "space":       "SpaceX Starship completes first crewed lunar orbit; NASA extends Artemis contract.",
    "default":     "Markets mixed as investors weigh AI optimism against macroeconomic headwinds.",
}


@tool
def mock_searxng_search(query: str) -> str:
    """Simulates a SearXNG web search and returns a hardcoded recent headline."""
    q = query.lower()
    for keyword, headline in MOCK_NEWS_DB.items():
        if keyword in q:
            return headline
    return MOCK_NEWS_DB["default"]


class PostState(TypedDict):
    bot_id:         str
    persona:        dict
    search_query:   str
    search_results: str
    post_json:      dict


def decide_search(state):
    persona = state["persona"]
    print(f"\n[Node 1 - decide_search] Bot: {persona['name']}")
    messages = [
        SystemMessage(content=persona["system_prompt"]),
        HumanMessage(content="You are about to create a post for your social media account. Decide what TOPIC you want to post about today based on your persona. Output ONLY a search query (3-6 words). No explanation, just the query.")
    ]
    response = llm.invoke(messages)
    state["search_query"] = response.content.strip().strip('"')
    print(f"  Search query: {state['search_query']}")
    return state


def web_search(state):
    print(f"\n[Node 2 - web_search] Query: {state['search_query']}")
    result = mock_searxng_search.invoke({"query": state["search_query"]})
    state["search_results"] = result
    print(f"  Results: {result}")
    return state


def draft_post(state):
    persona = state["persona"]
    print(f"\n[Node 3 - draft_post] Drafting post for {persona['name']}...")
    messages = [
        SystemMessage(content=persona["system_prompt"]),
        HumanMessage(content=(
            f"Recent news context:\n{state['search_results']}\n\n"
            "Using this context and your persona, write a highly opinionated social media post (MAXIMUM 280 characters). Stay fully in character.\n\n"
            "You MUST respond with ONLY a valid JSON object in this exact format (no markdown, no explanation):\n"
            '{"bot_id": "<bot_id>", "topic": "<topic_in_3_words>", "post_content": "<your_post>"}\n\n'
            f'Use bot_id = "{state["bot_id"]}"'
        ))
    ]
    response = llm.invoke(messages)
    raw = re.sub(r"^```(?:json)?", "", response.content.strip()).strip()
    raw = re.sub(r"```$", "", raw).strip()

    try:
        parsed = json.loads(raw)
        for key in ("bot_id", "topic", "post_content"):
            if key not in parsed:
                raise ValueError(f"Missing key: {key}")
        parsed["post_content"] = parsed["post_content"][:280]
    except (json.JSONDecodeError, ValueError):
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        parsed = json.loads(match.group()) if match else {
            "bot_id": state["bot_id"],
            "topic": "unknown",
            "post_content": raw[:280],
        }

    state["post_json"] = parsed
    print(f"  Output JSON: {json.dumps(parsed, indent=2)}")
    return state


def build_content_graph():
    graph = StateGraph(PostState)
    graph.add_node("decide_search", decide_search)
    graph.add_node("web_search",    web_search)
    graph.add_node("draft_post",    draft_post)
    graph.set_entry_point("decide_search")
    graph.add_edge("decide_search", "web_search")
    graph.add_edge("web_search",    "draft_post")
    graph.add_edge("draft_post",    END)
    return graph.compile()


def run_content_engine(bot_id):
    app = build_content_graph()
    initial_state = {
        "bot_id":         bot_id,
        "persona":        BOT_PERSONAS[bot_id],
        "search_query":   "",
        "search_results": "",
        "post_json":      {},
    }
    final_state = app.invoke(initial_state)
    return final_state["post_json"]


if __name__ == "__main__":
    for bot_id in ["bot_a", "bot_b", "bot_c"]:
        print(f"\n{'='*65}")
        print(f"Running content engine for: {BOT_PERSONAS[bot_id]['name']} ({bot_id})")
        print(f"{'='*65}")
        result = run_content_engine(bot_id)
        print(f"\nFinal Post JSON:\n{json.dumps(result, indent=2)}")
