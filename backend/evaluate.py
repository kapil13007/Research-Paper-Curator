"""
TOME RAG Evaluation v2 — generates better conceptual questions.
Run: docker compose exec backend python3 /app/evaluate_v2.py
"""
import asyncio
import json
import os
import httpx
from opensearchpy import OpenSearch

OPENSEARCH_HOST = os.getenv("OPENSEARCH_HOST", "opensearch")
OPENSEARCH_PORT = int(os.getenv("OPENSEARCH_PORT", "9200"))
OPENSEARCH_INDEX = os.getenv("OPENSEARCH_INDEX", "paper_chunks")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
BACKEND_URL = "http://localhost:8000"
NUM_QUESTIONS = 20
OUTPUT_FILE = "/app/ragas_results_raw_v2.json"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


def get_sample_chunks(n=40):
    client = OpenSearch(
        hosts=[{"host": OPENSEARCH_HOST, "port": OPENSEARCH_PORT}],
        use_ssl=False, verify_certs=False
    )
    resp = client.search(
        index=OPENSEARCH_INDEX,
        body={
            "size": n,
            "query": {"function_score": {"query": {"match_all": {}}, "random_score": {}}},
            "_source": ["paper_id", "title", "chunk_text", "published"]
        }
    )
    chunks = []
    for hit in resp["hits"]["hits"]:
        src = hit["_source"]
        text = src.get("chunk_text", "")
        # Filter out chunks that are too short, contain XML artifacts, or are reference lists
        if (len(text) > 300 
            and "<FACT" not in text 
            and text.count("[") < 10  # avoid reference-heavy chunks
            and "et al." not in text[:50]):  # avoid chunks starting with citations
            chunks.append({
                "paper_id": src["paper_id"],
                "title": src.get("title", ""),
                "chunk_text": text,
                "published": src.get("published", ""),
            })
    print(f"[eval] Pulled {len(chunks)} quality chunks from OpenSearch")
    return chunks


async def generate_questions(chunks, n=NUM_QUESTIONS):
    questions = []
    import random
    random.shuffle(chunks)
    selected = chunks[:n]

    # Better prompt — asks for conceptual questions, not specific numbers
    PROMPT = """Given this excerpt from a research paper, generate ONE question that:
- Asks about a concept, method, approach, or finding described in the excerpt
- Can be answered using the information in this excerpt
- Is a CONCEPTUAL question (not asking for specific numbers, percentages, or table values)
- Would be useful for someone trying to understand this research area
- Is clear and self-contained (doesn't use "this paper" or "the authors")

Paper title: {title}
Excerpt: {chunk}

Examples of GOOD questions:
- "How does DynaKRAG control evidence acquisition in multi-hop RAG?"
- "What approach does Co-LMLM use to preserve editable memory?"
- "What is the main limitation of standard RAG systems according to recent research?"

Return ONLY the question, nothing else."""

    async with httpx.AsyncClient(timeout=30) as client:
        for i, chunk in enumerate(selected):
            try:
                resp = await client.post(
                    GROQ_URL,
                    headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
                    json={
                        "model": GROQ_MODEL,
                        "messages": [{"role": "user", "content": PROMPT.format(
                            title=chunk["title"],
                            chunk=chunk["chunk_text"][:800]
                        )}],
                        "max_tokens": 100,
                        "temperature": 0.3,
                    }
                )
                if resp.status_code == 429:
                    await asyncio.sleep(15)
                    continue
                resp.raise_for_status()
                question = resp.json()["choices"][0]["message"]["content"].strip()
                # Skip questions that are too specific (contain numbers/percentages)
                if any(c.isdigit() for c in question) and "%" in question:
                    print(f"[eval] Skipping too-specific Q{i+1}: {question[:50]}")
                    continue
                questions.append({
                    "question": question,
                    "source_chunk": chunk["chunk_text"],
                    "source_title": chunk["title"],
                    "paper_id": chunk["paper_id"],
                })
                print(f"[eval] Q{i+1}: {question[:80]}...")
                await asyncio.sleep(2)
            except Exception as e:
                print(f"[eval] Error Q{i+1}: {e}")

    print(f"[eval] Generated {len(questions)} quality questions")
    return questions


async def run_questions(questions):
    results = []
    async with httpx.AsyncClient(timeout=120) as client:
        for i, q in enumerate(questions):
            try:
                resp = await client.post(
                    f"{BACKEND_URL}/ask-agentic",
                    json={"question": q["question"]}
                )
                resp.raise_for_status()
                data = resp.json()
                results.append({
                    "question": q["question"],
                    "answer": data["answer"],
                    "contexts": [s["chunk_text"] for s in data.get("sources", [])],
                    "source_title": q["source_title"],
                    "ground_truth_chunk": q["source_chunk"],
                })
                print(f"[eval] Answer {i+1}/{len(questions)} done")
                await asyncio.sleep(4)
            except Exception as e:
                print(f"[eval] Error on Q{i+1}: {e}")
    return results


async def main():
    print("=" * 60)
    print("TOME RAG EVALUATION v2")
    print("=" * 60)

    chunks = get_sample_chunks(60)
    questions = await generate_questions(chunks, NUM_QUESTIONS)

    print(f"\n[eval] Running {len(questions)} questions through Tome...")
    results = await run_questions(questions)

    with open(OUTPUT_FILE, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\n[eval] Saved {len(results)} Q&A pairs to {OUTPUT_FILE}")
    print("[eval] Now run: docker compose exec backend python3 /app/score_only_v2.py")


if __name__ == "__main__":
    asyncio.run(main())