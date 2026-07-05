"""API routes: /ask-agentic (full answer) and /stream (SSE token stream)."""
import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.agents.agent import answer_question, stream_answer
from app.db.redis_cache import cache_get, cache_set
from app.schemas import AskRequest, AskResponse

router = APIRouter()


@router.post("/ask-agentic", response_model=AskResponse)
async def ask_agentic(req: AskRequest) -> AskResponse:
    cache_key = f"{req.question}|{req.top_k}"
    cached = await cache_get("answer", cache_key)
    if cached:
        return AskResponse(**cached)

    result = await answer_question(req.question, req.top_k)
    response = AskResponse(**result)
    await cache_set("answer", cache_key, response.model_dump())
    return response


@router.post("/stream")
async def stream(req: AskRequest) -> StreamingResponse:
    async def event_source():
        async for event in stream_answer(req.question, req.top_k):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(event_source(), media_type="text/event-stream")


@router.get("/health")
async def health():
    return {"status": "ok"}
