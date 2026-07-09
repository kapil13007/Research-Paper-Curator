"""Agentic orchestrator with conversation history support.

Steps:
  1. Rewrite the user question into a better search query (LLM step).
  2. Run hybrid retrieval (BM25 + vector + RRF + recency filtering).
  3. Self-check: if retrieval looks weak, retry with original question.
  4. Build context and generate a cited answer.
  5. If conversation history provided, include it in the generation prompt.
"""
from typing import AsyncGenerator, Optional

from app.config import get_settings
from app.llm import ollama_client
from app.llm.prompts import (
    ANSWER_TEMPLATE, HISTORY_TEMPLATE,
    SYSTEM_ANSWER, SYSTEM_REWRITE, PROMPT_VERSION
)
from app.observability.langfuse_client import Trace
from app.retrieval.context_builder import build_context
from app.retrieval.embedder import embed_query
from app.retrieval.hybrid_search import hybrid_retrieve
from app.schemas import SourceChunk

settings = get_settings()

MIN_HITS_BEFORE_RETRY = 3


async def _rewrite_query(question: str) -> str:
    rewritten = (await ollama_client.chat(SYSTEM_REWRITE, question)).strip()
    if not rewritten or len(rewritten) > 300:
        return question
    return rewritten


async def _retrieve(query: str) -> list[dict]:
    vector = await embed_query(query)
    return await hybrid_retrieve(query, vector)


def _build_history_section(history: list[dict]) -> str:
    """Format conversation history for the prompt."""
    if not history:
        return ""
    lines = []
    for msg in history[-12:]:  # last 6 turns
        role = "User" if msg["role"] == "user" else "Assistant"
        content = msg["content"][:300]  # truncate long messages
        lines.append(f"{role}: {content}")
    return HISTORY_TEMPLATE.format(history="\n".join(lines))


async def prepare(
    question: str,
    top_k: int | None,
    trace: Trace,
    history: list[dict] | None = None,
) -> tuple[str, list[SourceChunk], str]:
    """Shared agentic steps. Returns (prompt, sources, rewritten_query)."""
    span = trace.span("rewrite_query", {"question": question})
    rewritten = await _rewrite_query(question)
    span.end(output={"rewritten": rewritten})

    span = trace.span("hybrid_retrieval", {"query": rewritten})
    hits = await _retrieve(rewritten)
    span.end(output={"hits": len(hits)})

    # Self-check: retry with original if weak retrieval
    if len(hits) < MIN_HITS_BEFORE_RETRY and rewritten != question:
        span = trace.span("retrieval_retry", {"query": question})
        hits = await _retrieve(question)
        span.end(output={"hits": len(hits)})

    context, sources = build_context(hits, top_k)
    history_section = _build_history_section(history or [])

    prompt = ANSWER_TEMPLATE.format(
        context=context,
        history_section=history_section,
        question=question,
    )
    return prompt, sources, rewritten


async def answer_question(
    question: str,
    top_k: int | None = None,
    history: list[dict] | None = None,
) -> dict:
    trace = Trace("ask-agentic", {"question": question, "prompt_version": PROMPT_VERSION})
    prompt, sources, rewritten = await prepare(question, top_k, trace, history)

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


async def stream_answer(
    question: str,
    top_k: int | None = None,
    history: list[dict] | None = None,
) -> AsyncGenerator[dict, None]:
    """Yields {'type': 'sources'|'token'|'done', ...} events for SSE streaming."""
    trace = Trace("ask-stream", {"question": question, "prompt_version": PROMPT_VERSION})
    prompt, sources, rewritten = await prepare(question, top_k, trace, history)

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