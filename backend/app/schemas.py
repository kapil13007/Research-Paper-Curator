"""Pydantic request/response models for the API."""
from typing import Optional
from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    top_k: Optional[int] = None


class SourceChunk(BaseModel):
    paper_id: str
    title: str
    authors: list[str] = []
    published: Optional[str] = None
    arxiv_url: Optional[str] = None
    chunk_text: str
    score: float


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceChunk]
    rewritten_query: Optional[str] = None
    trace_id: Optional[str] = None
