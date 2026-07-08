"""Daily arXiv ingestion DAG — V2 with full PDF parsing via Docling service.

daily_sync -> fetch_and_parse -> chunk_and_index -> generate_report -> clean_up

fetch_and_parse now calls the dedicated Docling HTTP service for full PDF text,
falling back to the abstract if parsing fails.
"""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

default_args = {
    "owner": "curator",
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
}

DOCLING_URL = "http://docling-service:8001/parse"


def task_daily_sync(**ctx):
    from ingestion.arxiv_fetcher import fetch_recent_papers
    from ingestion.indexer import known_paper_ids

    papers = fetch_recent_papers()
    existing = known_paper_ids([p.arxiv_id for p in papers])
    new_papers = [
        {
            "arxiv_id": p.arxiv_id,
            "title": p.title,
            "abstract": p.abstract,
            "authors": p.authors,
            "categories": p.categories,
            "published": p.published.isoformat() if p.published else None,
            "pdf_url": p.pdf_url,
        }
        for p in papers if p.arxiv_id not in existing
    ]
    print(f"fetched={len(papers)} new={len(new_papers)}")
    ctx["ti"].xcom_push(key="fetched_count", value=len(papers))
    ctx["ti"].xcom_push(key="new_papers", value=new_papers)


def task_fetch_and_parse(**ctx):
    """Download + parse PDFs via Docling service, fall back to abstract on failure."""
    import httpx
    import psycopg2
    from ingestion.config import IngestConfig

    new_papers = ctx["ti"].xcom_pull(key="new_papers", task_ids="daily_sync") or []
    if not new_papers:
        print("No new papers to ingest.")
        ctx["ti"].xcom_push(key="errors", value=[])
        return

    conn = psycopg2.connect(IngestConfig.POSTGRES_DSN)
    cur = conn.cursor()
    cur.execute("""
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
        )
    """)
    conn.commit()

    errors = []
    parsed_full = 0
    parsed_abstract = 0

    for p in new_papers:
        # Try Docling service for full PDF text
        parsed_text = None
        method = "abstract"
        try:
            resp = httpx.post(
                DOCLING_URL,
                json={"pdf_url": p["pdf_url"], "arxiv_id": p["arxiv_id"]},
                timeout=180,
            )
            if resp.status_code == 200:
                parsed_text = resp.json().get("text", "").strip()
                method = resp.json().get("method", "docling")
                if parsed_text:
                    parsed_full += 1
        except Exception as e:
            print(f"[parser] Docling service error for {p['arxiv_id']}: {e}")

        # Fall back to abstract if Docling failed or returned empty
        if not parsed_text:
            parsed_text = p["abstract"]
            parsed_abstract += 1

        try:
            cur.execute("""
                INSERT INTO papers (arxiv_id, title, authors, abstract,
                                    categories, published, pdf_url, parsed_text)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (arxiv_id) DO UPDATE
                  SET parsed_text = EXCLUDED.parsed_text
            """, (
                p["arxiv_id"],
                p["title"],
                ", ".join(p["authors"]),
                p["abstract"],
                ",".join(p["categories"]),
                p["published"],
                p["pdf_url"],
                parsed_text,
            ))
        except Exception as e:
            errors.append(f"{p['arxiv_id']}: {e}")
            conn.rollback()

    conn.commit()
    cur.close()
    conn.close()
    print(f"parsed_full={parsed_full} parsed_abstract={parsed_abstract} errors={len(errors)}")
    ctx["ti"].xcom_push(key="errors", value=errors)


def task_chunk_and_index(**ctx):
    import psycopg2
    from ingestion.chunker import chunk_text
    from ingestion.embedder import embed_passages
    from ingestion.indexer import index_chunks
    from ingestion.arxiv_fetcher import ArxivPaper
    from datetime import datetime as dt
    from ingestion.config import IngestConfig

    new_papers = ctx["ti"].xcom_pull(key="new_papers", task_ids="daily_sync") or []
    if not new_papers:
        ctx["ti"].xcom_push(key="chunks_indexed", value=0)
        return

    conn = psycopg2.connect(IngestConfig.POSTGRES_DSN)
    cur = conn.cursor()
    total_chunks = 0

    for p in new_papers:
        cur.execute("SELECT parsed_text FROM papers WHERE arxiv_id = %s", (p["arxiv_id"],))
        row = cur.fetchone()
        text = (row[0] if row else "") or p["abstract"]
        chunks = chunk_text(text)
        if not chunks:
            continue
        paper = ArxivPaper(
            arxiv_id=p["arxiv_id"],
            title=p["title"],
            authors=p["authors"],
            abstract=p["abstract"],
            categories=p["categories"],
            published=dt.fromisoformat(p["published"]) if p["published"] else None,
            pdf_url=p["pdf_url"],
        )
        embeddings = embed_passages(chunks)
        total_chunks += index_chunks(paper, chunks, embeddings)

    cur.close()
    conn.close()
    print(f"chunks_indexed={total_chunks}")
    ctx["ti"].xcom_push(key="chunks_indexed", value=total_chunks)


def task_generate_report(**ctx):
    from ingestion.report import write_report
    ti = ctx["ti"]
    new_papers = ti.xcom_pull(key="new_papers", task_ids="daily_sync") or []
    write_report(
        fetched=ti.xcom_pull(key="fetched_count", task_ids="daily_sync") or 0,
        new=len(new_papers),
        indexed_chunks=ti.xcom_pull(key="chunks_indexed", task_ids="chunk_and_index") or 0,
        errors=ti.xcom_pull(key="errors", task_ids="fetch_and_parse") or [],
    )


def task_clean_up(**ctx):
    from ingestion.cleanup import clean_workdir
    clean_workdir()


with DAG(
    dag_id="paper_ingestion",
    description="Daily arXiv paper curation: fetch -> parse (Docling) -> chunk -> embed -> index",
    default_args=default_args,
    schedule="@daily",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["rag", "arxiv"],
) as dag:
    daily_sync = PythonOperator(task_id="daily_sync", python_callable=task_daily_sync)
    fetch_and_parse = PythonOperator(task_id="fetch_and_parse", python_callable=task_fetch_and_parse)
    chunk_and_index = PythonOperator(task_id="chunk_and_index", python_callable=task_chunk_and_index)
    generate_report = PythonOperator(task_id="generate_report", python_callable=task_generate_report)
    clean_up = PythonOperator(task_id="clean_up", python_callable=task_clean_up)

    daily_sync >> fetch_and_parse >> chunk_and_index >> generate_report >> clean_up