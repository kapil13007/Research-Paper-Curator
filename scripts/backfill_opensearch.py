"""Rebuild the OpenSearch index from PostgreSQL (source of truth).
Run inside a container with ingestion/ on PYTHONPATH:
    python scripts/backfill_opensearch.py
"""
from ingestion.indexer import backfill_opensearch_from_postgres

if __name__ == "__main__":
    n = backfill_opensearch_from_postgres()
    print(f"Backfilled {n} papers into OpenSearch.")
