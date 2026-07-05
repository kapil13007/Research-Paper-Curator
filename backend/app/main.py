"""FastAPI application entrypoint."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.db.opensearch_client import ensure_index
from app.db.postgres import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Bootstrap: create tables + search index if missing
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        ensure_index()
    except Exception:
        pass  # OpenSearch may still be starting; ingestion also ensures the index
    yield


app = FastAPI(title="Research Paper Curator API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
