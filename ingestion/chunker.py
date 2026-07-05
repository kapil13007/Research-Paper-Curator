"""Split parsed paper text into overlapping chunks, breaking at paragraph
boundaries where possible."""
from ingestion.config import IngestConfig


def chunk_text(text: str, size: int | None = None, overlap: int | None = None) -> list[str]:
    size = size or IngestConfig.CHUNK_SIZE
    overlap = overlap or IngestConfig.CHUNK_OVERLAP

    text = text.strip()
    if len(text) <= size:
        return [text] if text else []

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            # prefer to cut at the last paragraph/sentence boundary in-window
            window = text[start:end]
            cut = max(window.rfind("\n\n"), window.rfind(". "))
            if cut > size // 2:
                end = start + cut + 1
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = end - overlap
    return [c for c in chunks if c]
