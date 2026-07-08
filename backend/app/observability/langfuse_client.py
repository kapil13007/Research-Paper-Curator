"""Langfuse observability wrapper — uses Langfuse v2 SDK.
Fully optional: if keys are missing everything no-ops silently.
"""
import os
from functools import lru_cache

_langfuse = None


def get_langfuse():
    global _langfuse
    if _langfuse is not None:
        return _langfuse

    public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY", "")
    host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

    if not public_key or not secret_key:
        return None

    try:
        from langfuse import Langfuse
        _langfuse = Langfuse(
            public_key=public_key,
            secret_key=secret_key,
            host=host,
        )
        return _langfuse
    except Exception as e:
        print(f"[langfuse] Failed to initialize: {e}")
        return None


class Trace:
    """Simple trace wrapper — creates a trace and spans for each step."""

    def __init__(self, name: str, input_: dict):
        lf = get_langfuse()
        self._trace = None
        self._lf = lf
        if lf:
            try:
                self._trace = lf.trace(
                    name=name,
                    input=input_,
                )
            except Exception as e:
                print(f"[langfuse] trace creation failed: {e}")

    @property
    def id(self) -> str | None:
        return self._trace.id if self._trace else None

    def span(self, name: str, input_: dict | None = None):
        if self._trace:
            try:
                return self._trace.span(name=name, input=input_ or {})
            except Exception:
                pass
        return _NoopSpan()

    def generation(self, name: str, input_: dict | None = None, model: str | None = None):
        if self._trace:
            try:
                return self._trace.generation(
                    name=name,
                    input=input_ or {},
                    model=model,
                )
            except Exception:
                pass
        return _NoopSpan()

    def end(self, output: dict | None = None):
        if self._trace and self._lf:
            try:
                self._trace.update(output=output or {})
                self._lf.flush()
            except Exception as e:
                print(f"[langfuse] flush failed: {e}")


class _NoopSpan:
    def end(self, **kwargs):
        pass

    def update(self, **kwargs):
        pass