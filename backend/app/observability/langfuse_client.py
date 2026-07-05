"""Langfuse wrapper. Fully optional — if keys are missing, everything no-ops
so the app runs fine without observability configured.
"""
from app.config import get_settings

settings = get_settings()

_langfuse = None


def get_langfuse():
    global _langfuse
    if _langfuse is None and settings.langfuse_public_key and settings.langfuse_secret_key:
        from langfuse import Langfuse

        _langfuse = Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
        )
    return _langfuse


class Trace:
    """Minimal trace helper: spans for retrieval/generation, safe no-op fallback."""

    def __init__(self, name: str, input_: dict):
        lf = get_langfuse()
        self._trace = lf.trace(name=name, input=input_) if lf else None

    @property
    def id(self) -> str | None:
        return self._trace.id if self._trace else None

    def span(self, name: str, input_: dict | None = None):
        if self._trace:
            return self._trace.span(name=name, input=input_ or {})
        return _NoopSpan()

    def end(self, output: dict | None = None):
        if self._trace:
            self._trace.update(output=output or {})
            lf = get_langfuse()
            if lf:
                lf.flush()


class _NoopSpan:
    def end(self, **kwargs):
        pass
