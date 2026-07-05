"""Hybrid retrieval: BM25 + vector search over OpenSearch, fused with RRF,
then filtered/sorted to the most recent papers.
"""
from collections import defaultdict

from app.config import get_settings
from app.db.opensearch_client import get_opensearch

settings = get_settings()


def _bm25_search(query: str, k: int) -> list[dict]:
    body = {
        "size": k,
        "query": {
            "multi_match": {
                "query": query,
                "fields": ["chunk_text^2", "title"],
            }
        },
    }
    resp = get_opensearch().search(index=settings.opensearch_index, body=body)
    return resp["hits"]["hits"]


def _vector_search(query_vector: list[float], k: int) -> list[dict]:
    body = {
        "size": k,
        "query": {"knn": {"embedding": {"vector": query_vector, "k": k}}},
    }
    resp = get_opensearch().search(index=settings.opensearch_index, body=body)
    return resp["hits"]["hits"]


def reciprocal_rank_fusion(result_lists: list[list[dict]], k: int | None = None) -> list[dict]:
    """RRF: score(d) = sum over lists of 1 / (k + rank(d)). Robust, score-scale-free."""
    k = k or settings.rrf_k
    scores: dict[str, float] = defaultdict(float)
    doc_by_id: dict[str, dict] = {}

    for results in result_lists:
        for rank, hit in enumerate(results, start=1):
            doc_id = hit["_id"]
            scores[doc_id] += 1.0 / (k + rank)
            doc_by_id[doc_id] = hit

    fused = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    out = []
    for doc_id, score in fused:
        hit = doc_by_id[doc_id]
        hit["_rrf_score"] = score
        out.append(hit)
    return out


def filter_latest_papers(hits: list[dict], paper_limit: int | None = None) -> list[dict]:
    """Keep chunks belonging to the N most recent distinct papers in the fused list."""
    paper_limit = paper_limit or settings.latest_papers_limit
    papers_seen: list[str] = []
    for hit in hits:
        pid = hit["_source"]["paper_id"]
        if pid not in papers_seen:
            papers_seen.append(pid)
    # rank papers by their most recent publish date
    dates = {
        h["_source"]["paper_id"]: h["_source"].get("published") or ""
        for h in hits
    }
    keep = set(sorted(papers_seen, key=lambda p: dates.get(p, ""), reverse=True)[:paper_limit])
    return [h for h in hits if h["_source"]["paper_id"] in keep]


async def hybrid_retrieve(query: str, query_vector: list[float]) -> list[dict]:
    bm25_hits = _bm25_search(query, settings.bm25_top_k)
    vec_hits = _vector_search(query_vector, settings.vector_top_k)
    fused = reciprocal_rank_fusion([bm25_hits, vec_hits])
    return filter_latest_papers(fused)
