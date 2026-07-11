"""Central configuration loaded from environment variables."""
from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # --- Postgres ---
    postgres_host: str = "postgres"
    postgres_port: int = 5432
    postgres_db: str = "papers"
    postgres_user: str = "curator"
    postgres_password: str = "curator"

    # --- OpenSearch ---
    opensearch_host: str = "opensearch"
    opensearch_port: int = 9200
    opensearch_index: str = "paper_chunks"

    # --- Redis ---
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_ttl_seconds: int = 3600

    # --- Jina Embeddings ---
    jina_api_key: str = ""
    jina_model: str = "jina-embeddings-v3"
    embedding_dim: int = 1024

    # --- Ollama ---
    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = "llama3.1:8b"

    # --- Langfuse (optional — leave keys empty to disable) ---
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # --- Retrieval knobs ---
# --- Retrieval knobs ---
    bm25_top_k: int = 10
    vector_top_k: int = 10
    rrf_k: int = 60
    final_top_k: int = 5
    latest_papers_limit: int = 10

    @property
    def postgres_dsn(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()
