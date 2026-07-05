"""Parse arXiv PDFs into clean text using Docling, with abstract fallback.
Docling is installed on first use (pip install at runtime) to keep the
Docker image lightweight.
"""
import os
import subprocess
import sys

import httpx

from ingestion.config import IngestConfig


def download_pdf(pdf_url: str, arxiv_id: str) -> str:
    os.makedirs(IngestConfig.WORK_DIR, exist_ok=True)
    path = os.path.join(IngestConfig.WORK_DIR, f"{arxiv_id.replace('/', '_')}.pdf")
    with httpx.stream("GET", pdf_url, timeout=120, follow_redirects=True) as resp:
        resp.raise_for_status()
        with open(path, "wb") as f:
            for chunk in resp.iter_bytes():
                f.write(chunk)
    return path


def _ensure_docling():
    """Install docling at runtime if not already present."""
    try:
        import docling  # noqa: F401
    except ImportError:
        print("[parser] Installing docling (first-time setup, may take a few minutes)...")
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "--quiet", "docling>=2.0"]
        )


def parse_pdf(pdf_path: str) -> str:
    _ensure_docling()
    from docling.document_converter import DocumentConverter
    converter = DocumentConverter()
    result = converter.convert(pdf_path)
    return result.document.export_to_markdown()


def parse_paper(pdf_url: str, arxiv_id: str, abstract: str) -> str:
    """Best-effort: full Docling parse, falling back to the abstract on failure."""
    try:
        pdf_path = download_pdf(pdf_url, arxiv_id)
        return parse_pdf(pdf_path)
    except Exception as e:
        print(f"[parser] Falling back to abstract for {arxiv_id}: {e}")
        return abstract