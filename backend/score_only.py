"""Score the v2 eval set."""
import asyncio
import json
import os
import httpx

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
RAW_FILE = "/app/ragas_results_raw_v2.json"
OUTPUT_FILE = "/app/ragas_scores_v2.json"


async def groq_score(prompt: str) -> float:
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    GROQ_URL,
                    headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
                    json={
                        "model": GROQ_MODEL,
                        "messages": [{"role": "user", "content": prompt}],
                        "max_tokens": 10,
                        "temperature": 0,
                    }
                )
                if resp.status_code == 429:
                    await asyncio.sleep(10 * (attempt + 1))
                    continue
                resp.raise_for_status()
                text = resp.json()["choices"][0]["message"]["content"].strip()
                for word in text.replace(",", ".").split():
                    try:
                        val = float(word)
                        return max(0.0, min(1.0, val))
                    except ValueError:
                        continue
                return 0.5
        except Exception:
            await asyncio.sleep(5)
    return 0.5


async def score_all(results):
    scores = []
    for i, r in enumerate(results):
        print(f"Scoring {i+1}/{len(results)}: {r['question'][:60]}...")
        ctx = "\n\n".join(r["contexts"][:3]) if r["contexts"] else "No context"
        ans = r["answer"][:500]
        q = r["question"]

        f = await groq_score(f"""Rate how well this answer is grounded in the provided context.
Score 1.0 if all claims are supported by or reasonably inferable from the context.
Score 0.5 if most claims are grounded but some minor details may go beyond the context.
Score 0.0 if the answer makes major claims not supported by the context at all.
Context: {ctx[:800]}
Answer: {ans}
Reply with only a decimal 0-1:""")
        await asyncio.sleep(2)

        rel = await groq_score(f"""Rate how directly and completely this answer addresses the question.
Score 1.0 if the answer directly and fully addresses what was asked.
Score 0.5 if the answer is related but misses key aspects of the question.
Score 0.0 if the answer is off-topic or does not address the question.
Question: {q}
Answer: {ans}
Reply with only a decimal 0-1:""")
        await asyncio.sleep(2)

        prec = await groq_score(f"""Rate how relevant this context is for answering the question.
Score 1.0 if the context contains clear, specific information needed to answer.
Score 0.5 if the context is partially relevant but missing some key information.
Score 0.0 if the context is irrelevant to the question.
Question: {q}
Context: {ctx[:800]}
Reply with only a decimal 0-1:""")
        await asyncio.sleep(2)

        scores.append({"question": q, "faithfulness": f, "answer_relevancy": rel, "context_precision": prec})
        print(f"  faith={f:.2f} rel={rel:.2f} prec={prec:.2f}")

    avg_f = sum(s["faithfulness"] for s in scores) / len(scores)
    avg_r = sum(s["answer_relevancy"] for s in scores) / len(scores)
    avg_p = sum(s["context_precision"] for s in scores) / len(scores)

    print("\n" + "="*50)
    print("TOME RAG EVALUATION v2 SCORES")
    print("="*50)
    print(f"  Faithfulness:       {avg_f:.3f}  {'█'*int(avg_f*20)}")
    print(f"  Answer Relevancy:   {avg_r:.3f}  {'█'*int(avg_r*20)}")
    print(f"  Context Precision:  {avg_p:.3f}  {'█'*int(avg_p*20)}")
    print("="*50)

    with open(OUTPUT_FILE, "w") as f:
        json.dump({"faithfulness": avg_f, "answer_relevancy": avg_r, "context_precision": avg_p, "per_question": scores}, f, indent=2)
    print(f"\nSaved to {OUTPUT_FILE}")


async def main():
    with open(RAW_FILE) as f:
        results = json.load(f)
    print(f"Loaded {len(results)} Q&A pairs")
    await score_all(results)

if __name__ == "__main__":
    asyncio.run(main())