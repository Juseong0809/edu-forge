import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

S2_BASE = "https://api.semanticscholar.org/graph/v1"
CROSSREF_BASE = "https://api.crossref.org/works"

RETURNED_FIELDS = [
    "title",
    "abstract",
    "year",
    "citationCount",
    "authors",
    "venue",
    "externalIds",
    "openAccessPdf",
    "tldr",
]


async def search_papers(
    query: str,
    *,
    limit: int = 5,
    min_citations: int = 10,
    year_from: int = 2010,
) -> list[dict]:
    headers: dict[str, str] = {}
    if settings.s2_api_key:
        headers["x-api-key"] = settings.s2_api_key

    params = {
        "query": query,
        "limit": min(limit * 2, 20),
        "fields": ",".join(RETURNED_FIELDS),
        "year": f"{year_from}-",
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.get(f"{S2_BASE}/paper/search", params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        except (httpx.HTTPError, Exception) as e:
            logger.warning("Semantic Scholar search failed: %s", e)
            return []

    papers = []
    for item in data.get("data", []):
        citation_count = item.get("citationCount", 0) or 0
        if citation_count < min_citations:
            continue
        authors_list = item.get("authors", []) or []
        author_names = ", ".join(a.get("name", "") for a in authors_list[:3])
        if len(authors_list) > 3:
            author_names += " et al."

        tldr = item.get("tldr")
        summary = tldr.get("text", "") if isinstance(tldr, dict) else ""

        papers.append({
            "title": item.get("title", ""),
            "authors": author_names,
            "year": item.get("year"),
            "venue": item.get("venue", ""),
            "citations": citation_count,
            "doi": (item.get("externalIds") or {}).get("DOI", ""),
            "summary": summary,
            "url": f"https://doi.org/{(item.get('externalIds') or {}).get('DOI', '')}"
            if (item.get("externalIds") or {}).get("DOI")
            else "",
        })

    papers.sort(key=lambda p: p["citations"], reverse=True)
    return papers[:limit]


async def lookup_crossref(doi: str) -> dict | None:
    if not doi:
        return None

    headers = {"User-Agent": "EduForge/1.0 (mailto:eduforge@example.com)"}

    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            resp = await client.get(f"{CROSSREF_BASE}/{doi}", headers=headers)
            resp.raise_for_status()
            msg = resp.json().get("message", {})
        except (httpx.HTTPError, Exception) as e:
            logger.warning("CrossRef lookup failed for %s: %s", doi, e)
            return None

    titles = msg.get("title", [])
    authors = msg.get("author", [])
    author_names = ", ".join(a.get("family", "") for a in authors[:3])
    if len(authors) > 3:
        author_names += " et al."

    return {
        "title": titles[0] if titles else "",
        "authors": author_names,
        "journal": (msg.get("container-title") or [""])[0],
        "year": (msg.get("published", {}).get("date-parts") or [[None]])[0][0],
        "doi": doi,
        "citations": msg.get("is-referenced-by-count", 0),
        "url": f"https://doi.org/{doi}",
    }


async def find_related_standards(topic: str, *, limit: int = 3) -> list[dict]:
    safety_keywords = [
        "occupational safety",
        "ISO 45001",
        "risk assessment",
        "process safety management",
        "OSHA",
        "hazard analysis",
    ]
    enriched_query = f"{topic} {' '.join(safety_keywords[:2])}"
    return await search_papers(enriched_query, limit=limit, min_citations=20, year_from=2015)
