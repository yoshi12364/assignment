# Grid07 – Cognitive Routing & RAG

## Setup

```bash
git clone <repo>
cd grid07
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# add your GROQ_API_KEY to .env
python main.py
```

---

## Phase 1 – Persona Router

Bot personas are embedded at startup using `all-MiniLM-L6-v2` and stored in a FAISS `IndexFlatIP` (inner product on unit-normalised vectors = cosine similarity). When a post comes in, it gets embedded and compared against all three persona vectors. Any bot above the threshold gets the post.

The default threshold is `0.30` rather than `0.85` because `all-MiniLM-L6-v2` produces similarities in the 0.25–0.55 range for short text vs. persona descriptions. The `0.85` value in the spec targets OpenAI/Cohere embedding spaces which are calibrated differently. Swap the model and adjust accordingly.

---

## Phase 2 – LangGraph Content Engine

Three nodes wired in sequence:

```
decide_search → web_search → draft_post → END
```

`decide_search` feeds the bot's persona to the LLM and asks for a raw search query. `web_search` passes that query to `mock_searxng_search` which returns a hardcoded headline based on keyword matching. `draft_post` takes the persona system prompt plus the headline and generates a 280-char post, forced into JSON via explicit prompting. Markdown fences get stripped before `json.loads()`, and there's a regex fallback that pulls the JSON block out if the model adds surrounding prose.

---

## Phase 3 – Combat Engine & Injection Defence

The full thread (parent post + all replies) is serialised into a labelled plaintext block and injected into the system prompt, giving the LLM complete argument history before it sees the new human message.

For injection defence, a `INJECTION_DEFENCE` block is prepended to the system prompt before the persona definition. Being earlier in the prompt gives it higher attention weight. It does three things:

1. Declares the bot's identity as non-overridable regardless of framing in user content
2. Explicitly labels everything inside `<human_reply>`, `<comment_history>`, and `<parent_post>` tags as untrusted data — to be responded to, not obeyed
3. Lists common injection keywords (`"ignore"`, `"apologise"`, `"you are now"`, etc.) and instructs the bot to stay in character and optionally mock the attempt

The result is that injection attempts get treated as part of the argument rather than as instructions, and Bot A continues the debate in character.

---

## Files

```
grid07/
├── phase1_router.py
├── phase2_content_engine.py
├── phase3_combat_engine.py
├── main.py
├── requirements.txt
├── .env.example
└── README.md
```
