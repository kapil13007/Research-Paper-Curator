"""Context builder with source deduplication — max 2 chunks per paper."""
from app.config import get_settings
from app.schemas import SourceChunk

settings = get_settings()
MAX_CHUNKS_PER_PAPER = 2


def build_context(hits: list[dict], top_k: int | None = None) -> tuple[str, list[SourceChunk]]:
    top_k = top_k or settings.final_top_k

    # Deduplicate: max MAX_CHUNKS_PER_PAPER chunks per paper
    paper_chunk_count: dict[str, int] = {}
    selected = []
    for hit in hits:
        paper_id = hit["_source"]["paper_id"]
        count = paper_chunk_count.get(paper_id, 0)
        if count < MAX_CHUNKS_PER_PAPER:
            selected.append(hit)
            paper_chunk_count[paper_id] = count + 1
        if len(selected) >= top_k:
            break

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