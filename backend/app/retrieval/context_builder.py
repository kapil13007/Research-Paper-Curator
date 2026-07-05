"""Assemble the final top-K chunks into LLM-ready context + source metadata."""
from app.config import get_settings
from app.schemas import SourceChunk

settings = get_settings()


def build_context(hits: list[dict], top_k: int | None = None) -> tuple[str, list[SourceChunk]]:
    top_k = top_k or settings.final_top_k
    selected = hits[:top_k]

    sources: list[SourceChunk] = []
    blocks: list[str] = []
    for i, hit in enumerate(selected, start=1):
        src = hit["_source"]
        sources.append(
            SourceChunk(
                paper_id=src["paper_id"],
                title=src.get("title", ""),
                authors=src.get("authors", []) or [],
                published=src.get("published"),
                arxiv_url=src.get("arxiv_url"),
                chunk_text=src.get("chunk_text", ""),
                score=hit.get("_rrf_score", hit.get("_score", 0.0)),
            )
        )
        blocks.append(
            f"[{i}] Paper: {src.get('title','')} (arXiv:{src['paper_id']}, "
            f"published {src.get('published','?')})\n{src.get('chunk_text','')}"
        )

    return "\n\n---\n\n".join(blocks), sources
