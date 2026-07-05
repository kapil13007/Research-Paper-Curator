"""Daily ingestion report — written to Postgres and logged."""
import json
from datetime import datetime, timezone

from ingestion.indexer import get_pg

REPORT_DDL = """
CREATE TABLE IF NOT EXISTS ingestion_reports (
    id         SERIAL PRIMARY KEY,
    run_date   TIMESTAMP DEFAULT NOW(),
    payload    JSONB
);
"""


def write_report(fetched: int, new: int, indexed_chunks: int, errors: list[str]) -> dict:
    payload = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "papers_fetched": fetched,
        "papers_new": new,
        "chunks_indexed": indexed_chunks,
        "errors": errors,
    }
    with get_pg() as conn, conn.cursor() as cur:
        cur.execute(REPORT_DDL)
        cur.execute(
            "INSERT INTO ingestion_reports (payload) VALUES (%s)", (json.dumps(payload),)
        )
    print(f"[ingestion report] {json.dumps(payload, indent=2)}")
    return payload
