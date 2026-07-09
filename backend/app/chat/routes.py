"""Chat endpoints: conversations + messages + streaming with memory.
V2: No contextualization — pass history to generation instead.
"""
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.agent import stream_answer
from app.auth.dependencies import get_current_user
from app.db.postgres import Conversation, Message, User, get_session, SessionLocal

router = APIRouter(prefix="/chat", tags=["chat"])


class NewConversationResponse(BaseModel):
    id: int
    title: str
    created_at: str


class ConversationSummary(BaseModel):
    id: int
    title: str
    updated_at: str


class RenameRequest(BaseModel):
    title: str


class StreamRequest(BaseModel):
    question: str


@router.post("/conversations", response_model=NewConversationResponse)
async def create_conversation(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    conv = Conversation(user_id=user.id, title="New Chat")
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return NewConversationResponse(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at.isoformat(),
    )


@router.get("/conversations", response_model=list[ConversationSummary])
async def list_conversations(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    result = await db.execute(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
    )
    convs = result.scalars().all()
    return [
        ConversationSummary(id=c.id, title=c.title, updated_at=c.updated_at.isoformat())
        for c in convs
    ]


@router.get("/conversations/{conv_id}/messages")
async def get_messages(
    conv_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conv_id, Conversation.user_id == user.id)
        .options(selectinload(Conversation.messages))
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {
        "conversation": {"id": conv.id, "title": conv.title},
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "sources": json.loads(m.sources or "[]"),
                "created_at": m.created_at.isoformat(),
            }
            for m in conv.messages
        ],
    }


@router.patch("/conversations/{conv_id}/rename")
async def rename_conversation(
    conv_id: int,
    req: RenameRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    result = await db.execute(
        select(Conversation).where(Conversation.id == conv_id, Conversation.user_id == user.id)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conv.title = req.title.strip()[:100]
    await db.commit()
    return {"id": conv.id, "title": conv.title}


@router.delete("/conversations/{conv_id}")
async def delete_conversation(
    conv_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    result = await db.execute(
        select(Conversation).where(Conversation.id == conv_id, Conversation.user_id == user.id)
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    await db.delete(conv)
    await db.commit()
    return {"message": "Deleted"}


@router.post("/conversations/{conv_id}/stream")
async def stream_in_conversation(
    conv_id: int,
    req: StreamRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question required")

    result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conv_id, Conversation.user_id == user.id)
        .options(selectinload(Conversation.messages))
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Build conversation history for generation LLM (last 6 turns = 12 messages)
    history = [
        {"role": m.role, "content": m.content}
        for m in conv.messages[-12:]
    ]

    # Auto-generate title from first message
    is_first_message = len(conv.messages) == 0
    if is_first_message:
        conv.title = question[:60] + ("..." if len(question) > 60 else "")
        conv.updated_at = datetime.utcnow()

    # Save user message
    user_msg = Message(
        conversation_id=conv_id,
        role="user",
        content=question,
        sources="[]",
    )
    db.add(user_msg)
    conv.updated_at = datetime.utcnow()
    await db.commit()

    async def event_source():
        full_answer = ""
        sources_data = []

        # Pass question directly (no contextualization)
        # Pass history to generation LLM via stream_answer
        async for event in stream_answer(question, history=history):
            if event["type"] == "sources":
                raw_sources = event.get("sources", [])
                sources_data = [
                    s.model_dump() if hasattr(s, 'model_dump') else s
                    for s in raw_sources
                ]
                yield f"data: {json.dumps({'type': 'sources', 'sources': sources_data, 'rewritten_query': event.get('rewritten_query')})}\n\n"
            elif event["type"] == "token":
                full_answer += event["token"]
                yield f"data: {json.dumps(event)}\n\n"
            elif event["type"] == "done":
                async with SessionLocal() as save_db:
                    asst_msg = Message(
                        conversation_id=conv_id,
                        role="assistant",
                        content=full_answer,
                        sources=json.dumps(sources_data),
                    )
                    save_db.add(asst_msg)
                    await save_db.commit()
                yield f"data: {json.dumps({'type': 'done', 'trace_id': event.get('trace_id'), 'title': conv.title if is_first_message else None})}\n\n"

    return StreamingResponse(event_source(), media_type="text/event-stream")