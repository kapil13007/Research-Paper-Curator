# Tome — Agentic RAG Research Paper Curator

Tome is a production-grade agentic Retrieval-Augmented Generation (RAG) system that automatically ingests daily arXiv papers, indexes them with hybrid search, and lets users have contextual multi-turn conversations grounded entirely in recent research.

---

## Table of Contents

1. [What is Tome?](#what-is-tome)
2. [Architecture](#architecture)
3. [App Flow](#app-flow)
4. [Docker Containers](#docker-containers)
5. [Technologies & Versions](#technologies--versions)
6. [Backend API Endpoints](#backend-api-endpoints)
7. [Monitoring & Observability](#monitoring--observability)
8. [Evaluation](#evaluation)
9. [Setup](#setup)

---

## What is Tome?

Tome solves a real problem for researchers: keeping up with the flood of papers published daily on arXiv is overwhelming. Instead of manually searching and reading, Tome automatically fetches, parses, and indexes new papers every day — then lets you ask natural language questions and get answers grounded in the actual paper content, with citations.

Key capabilities:
- Daily automated ingestion of arXiv papers via a scheduled pipeline
- GPU-accelerated PDF parsing that handles complex academic layouts
- Hybrid keyword + semantic search for accurate retrieval
- Agentic query rewriting that reformulates vague questions into precise search queries
- Multi-turn conversations with persistent chat history per user
- Every answer is grounded in retrieved context — no hallucination from general knowledge
- Full observability with trace-level monitoring of every pipeline step

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        OFFLINE PIPELINE                         │
│                    (runs daily via Airflow)                      │
│                                                                 │
│  arXiv API → Airflow DAG → Docling Service → Jina Embeddings   │
│                                    ↓               ↓            │
│                              PDF Parsing      Vector + BM25     │
│                                    └───────────────→ OpenSearch │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                        ONLINE PIPELINE                          │
│                     (per user query)                            │
│                                                                 │
│  React UI → FastAPI → Query Rewriter (Groq LLM)                │
│                  ↓                                              │
│           OpenSearch Hybrid Search (BM25 + Vector, RRF)        │
│                  ↓                                              │
│           Top-K Chunks → Groq LLM Generation                   │
│                  ↓                                              │
│           Streamed Answer → React UI                            │
│                  ↓                                              │
│           Langfuse (full trace logged)                          │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                     SUPPORTING SYSTEMS                          │
│                                                                 │
│  PostgreSQL — user accounts, conversation history               │
│  Redis      — session/token management                          │
│  JWT Auth   — per-user authentication                           │
└─────────────────────────────────────────────────────────────────┘
```

---

## App Flow

### Offline (Ingestion) Pipeline
1. **Airflow DAG** triggers daily, fetching new paper listings from the arXiv API
2. **PDF Download** — raw PDFs are fetched for each paper
3. **Docling Service** — GPU-accelerated microservice parses PDFs, handling complex layouts, tables, and math notation
4. **Chunking** — parsed text is split into semantically coherent chunks
5. **Jina Embeddings** — each chunk is embedded into a dense vector via the Jina API
6. **OpenSearch Indexing** — chunks are indexed with both their text (for BM25) and vector embeddings (for semantic search)

### Online (Query) Pipeline
1. **User sends a question** via the React frontend
2. **JWT authentication** validates the user session
3. **Agentic Query Rewriting** — Groq LLM rewrites the raw question into an optimised search query (removes filler words, expands abbreviations, preserves technical terms)
4. **Hybrid Search** — OpenSearch runs BM25 keyword search and vector similarity search in parallel; results are fused using Reciprocal Rank Fusion (RRF)
5. **Top-K Retrieval** — the top 5 most relevant chunks are selected as context
6. **LLM Generation** — Groq LLM generates a grounded answer using only the retrieved chunks, with inline citations; the last 12 messages of conversation history are included for follow-up question handling
7. **Streaming Response** — answer is streamed token-by-token to the frontend via Server-Sent Events (SSE)
8. **Persistence** — the Q&A pair is saved to PostgreSQL under the user's conversation
9. **Observability** — the full pipeline trace (rewrite → retrieval → generation) is logged to Langfuse

---

## Docker Containers

| Container | Image | Port | Purpose |
|---|---|---|---|
| `backend` | custom build | 8000 | FastAPI application server — handles all API requests, auth, search orchestration, and LLM generation |
| `frontend` | custom build (nginx) | 3000 | React UI served via nginx |
| `postgres` | postgres:16 | 5433 | Primary database — stores user accounts, conversations, and chat messages |
| `opensearch` | opensearchproject/opensearch:2.14.0 | 9200 | Search engine — stores paper chunks and handles hybrid BM25 + vector search |
| `redis` | redis:7-alpine | 6379 | Token and session management |
| `ollama` | ollama/ollama:latest | 11434 | Local LLM server (available as a fallback; primary generation uses Groq API) |
| `docling-service` | custom build (GPU) | 8001 | GPU-accelerated PDF parsing microservice — isolated to avoid numpy/PyTorch conflicts with Airflow |
| `airflow-webserver` | custom build | 8080 | Airflow UI for monitoring and triggering ingestion DAGs |
| `airflow-scheduler` | custom build | — | Airflow scheduler that runs DAGs on schedule |
| `airflow-db` | postgres:16 | — | Dedicated PostgreSQL instance for Airflow metadata (separate from app DB) |

---

## Technologies & Versions

### Backend
| Technology | Version | Role |
|---|---|---|
| Python | 3.11 | Runtime |
| FastAPI | 0.139.0 | API framework |
| Uvicorn | 0.51.0 | ASGI server |
| SQLAlchemy | 2.0.51 | ORM for PostgreSQL |
| asyncpg | 0.31.0 | Async PostgreSQL driver |
| opensearch-py | 3.2.0 | OpenSearch client |
| httpx | 0.28.1 | Async HTTP client (Groq, Jina API calls) |
| python-jose | 3.5.0 | JWT token handling |
| bcrypt | 5.0.0 | Password hashing |
| langfuse | 2.60.10 | LLM observability and tracing |
| pydantic | 2.13.4 | Data validation and settings |
| redis | 8.0.1 | Redis client |

### Frontend
| Technology | Version | Role |
|---|---|---|
| React | 18.3.1 | UI framework |
| Vite | 5.3.1 | Build tool and dev server |

### Infrastructure
| Technology | Version | Role |
|---|---|---|
| PostgreSQL | 16 | Primary database + Airflow metadata DB |
| OpenSearch | 2.14.0 | Hybrid search engine |
| Redis | 7-alpine | Session management |
| Apache Airflow | 2.x | Pipeline orchestration |
| Docker Compose | — | Local container orchestration |
| Nginx | alpine | Frontend serving and reverse proxy |

### External APIs
| Service | Role |
|---|---|
| Groq (llama-3.1-8b-instant) | LLM for query rewriting and answer generation |
| Jina AI | Text embeddings for vector search |
| arXiv API | Daily paper metadata and PDF source |

---

## Backend API Endpoints

### Auth (`/auth`)
| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Register a new user, returns JWT access + refresh tokens |
| POST | `/auth/login` | Login with credentials, returns JWT tokens |
| POST | `/auth/refresh` | Refresh an expired access token |
| POST | `/auth/logout` | Invalidate the current session |
| GET | `/auth/me` | Get the current authenticated user's profile |

### Search (`/search`)
| Method | Endpoint | Description |
|---|---|---|
| POST | `/search/ask-agentic` | Agentic RAG endpoint — rewrites query, runs hybrid search, generates grounded answer |
| POST | `/search/stream` | Streaming version of agentic search via SSE |
| GET | `/search/health` | Health check for the search service |

### Conversations (`/conversations`)
| Method | Endpoint | Description |
|---|---|---|
| POST | `/conversations` | Create a new conversation |
| GET | `/conversations` | List all conversations for the authenticated user |
| GET | `/conversations/{conv_id}/messages` | Get all messages in a conversation |
| PATCH | `/conversations/{conv_id}/rename` | Rename a conversation |
| DELETE | `/conversations/{conv_id}` | Delete a conversation and its messages |
| POST | `/conversations/{conv_id}/stream` | Send a message to a conversation and stream the response |

---

## Monitoring & Observability

Tome uses **Langfuse** for full pipeline observability. Every user query generates a structured trace that breaks down each step of the RAG pipeline:

### What is traced
- **Query Rewrite** — the original user question and the rewritten search query produced by the LLM, with latency
- **Hybrid Search** — BM25 and vector search results, RRF fusion, and the final top-K chunks selected as context
- **LLM Generation** — the full prompt sent to Groq, the streamed response, token counts, and latency
- **End-to-end latency** — total time from user query to first token

### What Langfuse provides
- Trace timeline showing each pipeline stage and its duration
- Input/output at every step for debugging retrieval and generation quality
- Token usage and cost tracking per query
- Session grouping by user conversation for multi-turn analysis

### Key insight from observability
Langfuse traces revealed that the primary latency bottleneck was not OpenSearch retrieval (~0.01s) but an extra LLM contextualization call that was removed — cutting response time significantly. This kind of optimization is only possible with trace-level visibility.

---

## Evaluation

Tome includes a custom RAG evaluation framework that measures pipeline quality across three RAGAS-inspired metrics using an LLM-as-judge approach.

### Metrics

| Metric | Description | Current Score |
|---|---|---|
| **Faithfulness** | Are all claims in the answer grounded in the retrieved context? | 0.62 |
| **Answer Relevancy** | Does the answer directly and completely address the question asked? | 0.85 |
| **Context Precision** | Do the retrieved chunks contain the information needed to answer? | 0.61 |

### How it works
1. **Question generation** (`evaluate.py`) — pulls high-quality chunks from OpenSearch and uses the LLM to generate 20 diverse, specific questions grounded in the indexed content
2. **Pipeline execution** — each question is run through the full Tome pipeline (rewrite → retrieve → generate), capturing the question, retrieved contexts, and generated answer
3. **LLM-as-judge scoring** (`score_only.py`) — a separate Groq LLM call scores each Q&A pair on all three metrics using carefully designed judge prompts that allow partial credit
4. **Aggregation** — per-question scores are averaged to produce final metric values

### Running the evaluation
```bash
# Copy eval scripts into the container
docker compose cp backend/evaluate.py backend:/app/evaluate.py
docker compose cp backend/score_only.py backend:/app/score_only_v2.py

# Generate questions and run through pipeline (~15 mins)
docker compose exec backend python3 /app/evaluate.py

# Score the results
docker compose exec backend python3 /app/score_only_v2.py
```

### Key tuning decisions
- Reduced `final_top_k` from 8 → 5 chunks passed to the LLM — fewer, more targeted chunks improved faithfulness and relevancy
- Reduced `bm25_top_k` and `vector_top_k` from 20 → 10 — tighter candidate set before RRF fusion
- Stricter generation prompt (v3) with mandatory inline citations and explicit fallback for insufficient context

---

## Setup

### Prerequisites
- Docker Desktop with WSL2 (Windows) or Docker Engine (Linux/Mac)
- NVIDIA GPU + nvidia-container-toolkit (for Docling PDF parsing)
- API keys for Groq and Jina AI

### 1. Clone the repository
```bash
git clone https://github.com/kapil13007/Research-Paper-Curator.git
cd Research-Paper-Curator
```

### 2. Configure environment variables
```bash
cp .env.example .env
```

Edit `.env` and fill in:
```env
# LLM
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.1-8b-instant

# Embeddings
JINA_API_KEY=your_jina_api_key

# Auth
SECRET_KEY=your_jwt_secret_key

# Observability (optional)
LANGFUSE_PUBLIC_KEY=your_langfuse_public_key
LANGFUSE_SECRET_KEY=your_langfuse_secret_key
LANGFUSE_HOST=https://cloud.langfuse.com
```

### 3. Start all services
```bash
docker compose up --build -d
```

First startup takes 5-10 minutes as images build and OpenSearch initialises.

### 4. Fix the ingested_at column default (first run only)
```bash
docker compose exec postgres psql -U curator -d papers -c "ALTER TABLE chunks ALTER COLUMN ingested_at SET DEFAULT NOW();"
```

### 5. Trigger the ingestion pipeline
Open the Airflow UI at `http://localhost:8080` (admin/admin) and trigger the arXiv ingestion DAG manually for the first run. Subsequent runs happen automatically on schedule.

### 6. Access Tome
| Service | URL |
|---|---|
| Tome UI | http://localhost:3000 |
| FastAPI docs | http://localhost:8000/docs |
| Airflow UI | http://localhost:8080 |
| OpenSearch | http://localhost:9200 |

### 7. Pull an Ollama model (optional)
If you want to use the local Ollama fallback instead of Groq:
```bash
docker compose exec ollama ollama pull llama3.1:8b
```
