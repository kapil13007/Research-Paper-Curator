# 📚 Research Paper Curator — Agentic RAG System

An end-to-end agentic RAG system that automatically curates arXiv research papers daily and answers natural-language questions about them through a React web app — with hybrid retrieval, cited answers, and full observability.

## Architecture

**Two pipelines sharing a common data store:**

```
INGESTION (daily, Airflow)                      QUERY (real-time)
arXiv API                                       React app
   │                                               │
   ▼                                               ▼
Daily Sync ─▶ Fetch & Parse (Docling)          FastAPI  (/ask-agentic, /stream)
   │              │                                │
   ▼              ▼                                ▼
Chunk & Index (Jina retrieval.passage)         Agentic Layer (rewrite → retrieve → self-check → generate)
   │                                               │
   ▼                                               ▼
PostgreSQL ──backfill──▶ OpenSearch ◀── Hybrid Search: BM25 + kNN → RRF → filter → top-K context
                                                   │
                              Redis cache          ▼
                                               Ollama LLM → cited answer
                                                   │
                                               Langfuse (traces + prompt versions)
```

## Tech stack

| Layer | Technology |
|---|---|
| Orchestration | Apache Airflow 2.9 |
| PDF parsing | Docling |
| Embeddings | Jina v3 (`retrieval.passage` / `retrieval.query`) |
| Metadata store | PostgreSQL 16 |
| Search index | OpenSearch 2.14 (BM25 + HNSW kNN) |
| Cache | Redis 7 |
| API | FastAPI (async) |
| LLM | Ollama (local) |
| Frontend | React 18 + Vite |
| Observability | Langfuse |

## Quickstart

**Prereqs:** Docker + Docker Compose, a free [Jina API key](https://jina.ai/embeddings).

```bash
cp .env.example .env          # add your JINA_API_KEY
docker compose up -d --build

# pull an LLM into Ollama (one-time)
docker compose exec ollama ollama pull llama3.1:8b

# trigger the first ingestion run (or wait for the daily schedule)
# Airflow UI: http://localhost:8080  (admin / admin) → enable + trigger `paper_ingestion`
```

Then open:
- **Web app:** http://localhost:3000
- **API docs:** http://localhost:8000/docs
- **Airflow:** http://localhost:8080

## How a question is answered

1. `POST /stream` receives the question.
2. **Agentic layer** rewrites it into a search query (LLM), embeds it (Jina `retrieval.query`, Redis-cached).
3. **Hybrid retrieval**: BM25 and vector kNN run against OpenSearch; results fused with **Reciprocal Rank Fusion**; filtered to the latest N papers.
4. If retrieval looks weak, the agent **retries** with the original phrasing (self-check step).
5. Top-K chunks are assembled into context; **Ollama** generates the answer with `[n]` citations, streamed token-by-token over SSE.
6. Sources (paper title, authors, arXiv link, matched chunk) render alongside the answer in the React UI.
7. Every step is traced in **Langfuse** (if configured).

## Repo layout

```
airflow/dags/paper_ingestion_dag.py   # daily DAG: sync → parse → chunk+index → report → cleanup
ingestion/                            # fetcher, Docling parser, chunker, Jina embedder, indexer
backend/app/
  agents/agent.py                     # agentic orchestrator (rewrite, retry, trace)
  retrieval/                          # embedder, hybrid_search (RRF), context_builder
  llm/                                # Ollama client (+streaming), prompt templates
  db/                                 # Postgres, OpenSearch, Redis clients
  observability/langfuse_client.py    # optional tracing (no-ops without keys)
frontend/                             # React + Vite streaming chat UI
scripts/backfill_opensearch.py        # rebuild index from Postgres
```

## Useful operations

```bash
# rebuild OpenSearch from Postgres (source of truth)
docker compose exec airflow-scheduler python /opt/airflow/scripts/backfill_opensearch.py

# tail backend logs
docker compose logs -f backend

# run a one-off ingestion without Airflow (debugging)
docker compose exec airflow-scheduler python -c "
from ingestion.arxiv_fetcher import fetch_recent_papers
print([p.title for p in fetch_recent_papers(5)])"
```

## Notes & tuning

- Retrieval knobs live in `backend/app/config.py`: `bm25_top_k`, `vector_top_k`, `rrf_k`, `final_top_k`, `latest_papers_limit`.
- Docling parsing of full PDFs is the slowest ingestion step; `MAX_PAPERS_PER_RUN` caps daily volume. Failed parses fall back to the abstract so runs never die on one bad PDF.
- Answer caching: identical questions are served from Redis (1h TTL) on `/ask-agentic`.
- Langfuse is optional — leave the keys empty and tracing silently no-ops.
