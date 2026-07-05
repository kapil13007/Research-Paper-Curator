"""OpenSearch client + index bootstrap for hybrid (BM25 + kNN) search."""
from opensearchpy import OpenSearch

from app.config import get_settings

settings = get_settings()

_client: OpenSearch | None = None


def get_opensearch() -> OpenSearch:
    global _client
    if _client is None:
        _client = OpenSearch(
            hosts=[{"host": settings.opensearch_host, "port": settings.opensearch_port}],
            http_compress=True,
            use_ssl=False,
            verify_certs=False,
        )
    return _client


INDEX_BODY = {
    "settings": {
        "index": {"knn": True, "number_of_shards": 1, "number_of_replicas": 0}
    },
    "mappings": {
        "properties": {
            "paper_id": {"type": "keyword"},
            "title": {"type": "text"},
            "authors": {"type": "keyword"},
            "published": {"type": "date"},
            "arxiv_url": {"type": "keyword"},
            "chunk_index": {"type": "integer"},
            "chunk_text": {"type": "text"},
            "embedding": {
                "type": "knn_vector",
                "dimension": settings.embedding_dim,
                "method": {
                    "name": "hnsw",
                    "space_type": "cosinesimil",
                    "engine": "lucene",
                },
            },
        }
    },
}


def ensure_index(client: OpenSearch | None = None) -> None:
    client = client or get_opensearch()
    if not client.indices.exists(index=settings.opensearch_index):
        client.indices.create(index=settings.opensearch_index, body=INDEX_BODY)
