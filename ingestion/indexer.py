"""Write papers to PostgreSQL (source of truth) and chunks to OpenSearch."""
import psycopg2
from opensearchpy import OpenSearch, helpers

from ingestion.arxiv_fetcher import ArxivPaper
from ingestion.config import IngestConfig

INDEX_BODY = {
    "settings": {"index": {"knn": True, "number_of_shards": 1, "number_of_replicas": 0}},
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
                "dimension": IngestConfig.EMBEDDING_DIM,
                "method": {"name": "hnsw", "space_type": "cosinesimil", "engine": "lucene"},
            },
        }
    },
}

DDL = """
CREATE TABLE IF NOT EXISTS papers (
    arxiv_id    VARCHAR(64) PRIMARY KEY,
    title       TEXT NOT NULL,
    authors     TEXT DEFAULT '',
    abstract    TEXT DEFAULT '',
    categories  VARCHAR(256) DEFAULT '',
    published   TIMESTAMP,
    pdf_url     TEXT DEFAULT '',
    parsed_text TEXT DEFAULT '',
    ingested_at TIMESTAMP DEFAULT NOW()
);
"""


def get_pg():
    return psycopg2.connect(IngestConfig.POSTGRES_DSN)


def get_os() -> OpenSearch:
    client = OpenSearch(
        hosts=[{"host": IngestConfig.OPENSEARCH_HOST, "port": IngestConfig.OPENSEARCH_PORT}],
        use_ssl=False,
        verify_certs=False,
    )
    if not client.indices.exists(index=IngestConfig.OPENSEARCH_INDEX):
        client.indices.create(index=IngestConfig.OPENSEARCH_INDEX, body=INDEX_BODY)
    return client


def known_paper_ids(ids: list[str]) -> set[str]:
    """Which of these arxiv_ids are already ingested? (Makes the DAG idempotent.)"""
    if not ids:
        return set()
    with get_pg() as conn, conn.cursor() as cur:
        cur.execute(DDL)
        cur.execute("SELECT arxiv_id FROM papers WHERE arxiv_id = ANY(%s)", (ids,))
        return {row[0] for row in cur.fetchall()}


def upsert_paper(paper: ArxivPaper, parsed_text: str) -> None:
    with get_pg() as conn, conn.cursor() as cur:
        cur.execute(DDL)
        cur.execute(
            """
            INSERT INTO papers (arxiv_id, title, authors, abstract, categories,
                                published, pdf_url, parsed_text)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (arxiv_id) DO UPDATE
              SET parsed_text = EXCLUDED.parsed_text
            """,
            (
                paper.arxiv_id,
                paper.title,
                ", ".join(paper.authors),
                paper.abstract,
                ",".join(paper.categories),
                paper.published,
                paper.pdf_url,
                parsed_text,
            ),
        )


def index_chunks(paper: ArxivPaper, chunks: list[str], embeddings: list[list[float]]) -> int:
    client = get_os()
    actions = [
        {
            "_index": IngestConfig.OPENSEARCH_INDEX,
            "_id": f"{paper.arxiv_id}::{i}",
            "_source": {
                "paper_id": paper.arxiv_id,
                "title": paper.title,
                "authors": paper.authors,
                "published": paper.published.isoformat() if paper.published else None,
                "arxiv_url": f"https://arxiv.org/abs/{paper.arxiv_id}",
                "chunk_index": i,
                "chunk_text": chunk,
                "embedding": emb,
            },
        }
        for i, (chunk, emb) in enumerate(zip(chunks, embeddings))
    ]
    ok, _ = helpers.bulk(client, actions, raise_on_error=False)
    return ok


def backfill_opensearch_from_postgres() -> int:
    """Re-index everything in Postgres into OpenSearch (disaster recovery /
    index rebuilds). Postgres is the source of truth."""
    from ingestion.chunker import chunk_text
    from ingestion.embedder import embed_passages
    from datetime import datetime

    count = 0
    with get_pg() as conn, conn.cursor() as cur:
        cur.execute(DDL)
        cur.execute(
            "SELECT arxiv_id, title, authors, abstract, categories, published, pdf_url, parsed_text FROM papers"
        )
        for row in cur.fetchall():
            paper = ArxivPaper(
                arxiv_id=row[0], title=row[1],
                authors=[a.strip() for a in (row[2] or "").split(",") if a.strip()],
                abstract=row[3] or "", categories=(row[4] or "").split(","),
                published=row[5], pdf_url=row[6] or "",
            )
            chunks = chunk_text(row[7] or paper.abstract)
            if not chunks:
                continue
            index_chunks(paper, chunks, embed_passages(chunks))
            count += 1
    return count
