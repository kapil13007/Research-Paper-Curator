"""Docling microservice — GPU-accelerated PDF parser."""
import os
import tempfile

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Docling PDF Parser (GPU)")


class ParseRequest(BaseModel):
    pdf_url: str
    arxiv_id: str


class ParseResponse(BaseModel):
    arxiv_id: str
    text: str
    method: str


@app.get("/health")
async def health():
    import torch
    gpu_available = torch.cuda.is_available()
    gpu_name = torch.cuda.get_device_name(0) if gpu_available else "none"
    return {"status": "ok", "gpu": gpu_available, "gpu_name": gpu_name}


@app.post("/parse", response_model=ParseResponse)
async def parse_pdf(req: ParseRequest):
    try:
        async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
            resp = await client.get(req.pdf_url)
            resp.raise_for_status()
            pdf_bytes = resp.content

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(pdf_bytes)
            pdf_path = f.name

        from docling.document_converter import DocumentConverter
        converter = DocumentConverter()
        result = converter.convert(pdf_path)
        text = result.document.export_to_markdown()
        os.unlink(pdf_path)

        if not text.strip():
            raise ValueError("Empty text from Docling")

        return ParseResponse(arxiv_id=req.arxiv_id, text=text, method="docling-gpu")

    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))