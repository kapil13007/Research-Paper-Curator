"""Ingestion-side config (sync context — Airflow workers)."""
import os


class IngestConfig:
    ARXIV_CATEGORIES = os.getenv("ARXIV_CATEGORIES", "cs.AI,cs.CL,cs.LG").split(",")
    MAX_PAPERS_PER_RUN = int(os.getenv("MAX_PAPERS_PER_RUN", "25"))

    POSTGRES_DSN = (
        f"postgresql://{os.getenv('POSTGRES_USER','curator')}:"
        f"{os.getenv('POSTGRES_PASSWORD','curator')}@"
        f"{os.getenv('POSTGRES_HOST','postgres')}:{os.getenv('POSTGRES_PORT','5432')}/"
        f"{os.getenv('POSTGRES_DB','papers')}"
    )
    OPENSEARCH_HOST = os.getenv("OPENSEARCH_HOST", "opensearch")
    OPENSEARCH_PORT = int(os.getenv("OPENSEARCH_PORT", "9200"))
    OPENSEARCH_INDEX = os.getenv("OPENSEARCH_INDEX", "paper_chunks")

    JINA_API_KEY = os.getenv("JINA_API_KEY", "")
    JINA_MODEL = os.getenv("JINA_MODEL", "jina-embeddings-v3")
    EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "1024"))

    CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1200"))       # chars
    CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))  # chars

    WORK_DIR = os.getenv("INGEST_WORK_DIR", "/tmp/paper_ingest")
