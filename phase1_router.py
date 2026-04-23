import numpy as np
from sentence_transformers import SentenceTransformer
import faiss

BOT_PERSONAS = {
    "bot_a": {
        "name": "Tech Maximalist",
        "description": "I believe AI and crypto will solve all human problems. I am highly optimistic about technology, Elon Musk, and space exploration. I dismiss regulatory concerns."
    },
    "bot_b": {
        "name": "Doomer / Skeptic",
        "description": "I believe late-stage capitalism and tech monopolies are destroying society. I am highly critical of AI, social media, and billionaires. I value privacy and nature."
    },
    "bot_c": {
        "name": "Finance Bro",
        "description": "I strictly care about markets, interest rates, trading algorithms, and making money. I speak in finance jargon and view everything through the lens of ROI."
    },
}

model = SentenceTransformer("all-MiniLM-L6-v2")


def embed(text):
    return model.encode([text], normalize_embeddings=True).astype("float32")


def build_index(personas):
    bot_ids = list(personas.keys())
    embeddings = np.vstack([embed(personas[bid]["description"]) for bid in bot_ids])
    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)
    return index, bot_ids


index, bot_ids = build_index(BOT_PERSONAS)


def route_post_to_bots(post_content, threshold=0.30):
    post_vec = embed(post_content)
    similarities, indices = index.search(post_vec, k=len(bot_ids))
    
    matched = []
    for sim, idx in zip(similarities[0], indices[0]):
        bot_id = bot_ids[idx]
        persona = BOT_PERSONAS[bot_id]
        status = "MATCHED" if sim >= threshold else "below threshold"
        print(f"  [{bot_id}] {persona['name']:20s}  similarity = {sim:.4f}  {status}")
        if sim >= threshold:
            matched.append({
                "bot_id": bot_id,
                "bot_name": persona["name"],
                "similarity": round(float(sim), 4),
            })
    return matched


if __name__ == "__main__":
    posts = [
        "OpenAI just released a new model that might replace junior developers.",
        "Bitcoin hits new all-time high amid regulatory ETF approvals.",
        "Big Tech companies are building monopolies and killing small businesses.",
        "The Federal Reserve signals three rate cuts amid cooling inflation data.",
    ]

    for post in posts:
        print(f"\n{'='*65}")
        print(f"POST: {post}")
        print(f"{'='*65}")
        results = route_post_to_bots(post)
        if results:
            print(f"\n  Routed to: {[r['bot_id'] for r in results]}")
        else:
            print(f"\n  No bots matched")
