"""Fetch recent papers from the arXiv API (Atom feed)."""
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime

import httpx

from ingestion.config import IngestConfig

ARXIV_API = "https://export.arxiv.org/api/query"  # https, not http
NS = {"atom": "http://www.w3.org/2005/Atom"}


@dataclass
class ArxivPaper:
    arxiv_id: str
    title: str
    abstract: str
    authors: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    published: datetime | None = None
    pdf_url: str = ""


def fetch_recent_papers(max_results: int | None = None) -> list[ArxivPaper]:
    max_results = max_results or IngestConfig.MAX_PAPERS_PER_RUN
    cat_query = " OR ".join(f"cat:{c.strip()}" for c in IngestConfig.ARXIV_CATEGORIES)
    params = {
        "search_query": cat_query,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "max_results": max_results,
    }
    resp = httpx.get(ARXIV_API, params=params, timeout=60, follow_redirects=True)
    resp.raise_for_status()

    root = ET.fromstring(resp.text)
    papers: list[ArxivPaper] = []
    for entry in root.findall("atom:entry", NS):
        raw_id = entry.findtext("atom:id", default="", namespaces=NS)
        arxiv_id = raw_id.rsplit("/abs/", 1)[-1]
        pdf_url = ""
        for link in entry.findall("atom:link", NS):
            if link.get("title") == "pdf":
                pdf_url = link.get("href", "")
        published_raw = entry.findtext("atom:published", default="", namespaces=NS)
        papers.append(
            ArxivPaper(
                arxiv_id=arxiv_id,
                title=" ".join(entry.findtext("atom:title", default="", namespaces=NS).split()),
                abstract=" ".join(entry.findtext("atom:summary", default="", namespaces=NS).split()),
                authors=[
                    a.findtext("atom:name", default="", namespaces=NS)
                    for a in entry.findall("atom:author", NS)
                ],
                categories=[c.get("term", "") for c in entry.findall("atom:category", NS)],
                published=datetime.fromisoformat(published_raw.replace("Z", "+00:00"))
                if published_raw else None,
                pdf_url=pdf_url,
            )
        )
    return papers