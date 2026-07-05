"""Agentic orchestrator.

Not a single hardcoded RAG call — the agent:
  1. Rewrites the user question into a better search query (LLM step).
  2. Runs hybrid retrieval (BM25 + vector + RRF + recency filtering).
  3. Self-checks: if retrieval looks weak (few/low-score hits), retries retrieval
     with the ORIGINAL question as a fallback query.
  4. Builds context and generates a cited answer.

Every step is traced in Langfuse (when configured).
"""
from typing import AsyncGenerator

from app.config import get_settings
from app.llm import ollama_client
from app.llm.prompts import ANSWER_TEMPLATE, SYSTEM_ANSWER, SYSTEM_REWRITE, PROMPT_VERSION
from app.observability.langfuse_client import Trace
from app.retrieval.context_builder import build_context
from app.retrieval.embedder import embed_query
from app.retrieval.hybrid_search import hybrid_retrieve
from app.schemas import SourceChunk

settings = get_settings()

MIN_HITS_BEFORE_RETRY = 3


async def _rewrite_query(question: str) -> str:
    rewritten = (await ollama_client.chat(SYSTEM_REWRITE, question)).strip()
    # Guardrail: a broken rewrite (empty / absurdly long) falls back to the original
    if not rewritten or len(rewritten) > 300:
        return question
    return rewritten


async def _retrieve(query: str) -> list[dict]:
    vector = await embed_query(query)
    return await hybrid_retrieve(query, vector)


async def prepare(question: str, top_k: int | None, trace: Trace) -> tuple[str, list[SourceChunk], str]:
    """Shared agentic steps 1-3 + context building. Returns (prompt, sources, rewritten)."""
    span = trace.span("rewrite_query", {"question": question})
    rewritten = await _rewrite_query(question)
    span.end(output={"rewritten": rewritten})

    span = trace.span("hybrid_retrieval", {"query": rewritten})
    hits = await _retrieve(rewritten)
    span.end(output={"hits": len(hits)})

    # Agentic self-check: weak retrieval -> retry with original phrasing
    if len(hits) < MIN_HITS_BEFORE_RETRY and rewritten != question:
        span = trace.span("retrieval_retry", {"query": question})
        hits = await _retrieve(question)
        span.end(output={"hits": len(hits)})

    context, sources = build_context(hits, top_k)
    prompt = ANSWER_TEMPLATE.format(context=context, question=question)
    return prompt, sources, rewritten


async def answer_question(question: str, top_k: int | None = None) -> dict:
    trace = Trace("ask-agentic", {"question": question, "prompt_version": PROMPT_VERSION})
    prompt, sources, rewritten = await prepare(question, top_k, trace)

    span = trace.span("generate", {"prompt_version": PROMPT_VERSION})
    answer = await ollama_client.chat(SYSTEM_ANSWER, prompt)
    span.end(output={"answer_len": len(answer)})

    trace.end({"answer": answer[:500]})
    return {
        "answer": answer,
        "sources": sources,
        "rewritten_query": rewritten,
        "trace_id": trace.id,
    }


async def stream_answer(question: str, top_k: int | None = None) -> AsyncGenerator[dict, None]:
    """Yields {'type': 'sources'|'token'|'done', ...} events for SSE streaming."""
    trace = Trace("ask-stream", {"question": question, "prompt_version": PROMPT_VERSION})
    prompt, sources, rewritten = await prepare(question, top_k, trace)

    yield {
        "type": "sources",
        "sources": [s.model_dump() for s in sources],
        "rewritten_query": rewritten,
    }

    span = trace.span("generate_stream", {"prompt_version": PROMPT_VERSION})
    full = []
    async for token in ollama_client.chat_stream(SYSTEM_ANSWER, prompt):
        full.append(token)
        yield {"type": "token", "token": token}
    span.end(output={"answer_len": sum(len(t) for t in full)})

    trace.end({"answer": "".join(full)[:500]})
    yield {"type": "done", "trace_id": trace.id}
