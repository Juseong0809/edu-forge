import asyncio
import logging

from app.models.state import PipelineState
from app.prompts import enrich as enrich_prompts
from app.services import llm_service as llm
from app.services import scholar_service as scholar

logger = logging.getLogger(__name__)


async def enrich_content(state: PipelineState) -> dict:
    sections = state.get("sections", [])
    metadata = state.get("metadata", {})
    domain = metadata.get("domain", "industrial safety engineering")
    validation_details = metadata.get("validation_details", {})

    sections_summary = _summarize_sections(sections)
    section_titles = [s.get("title", "") for s in sections]
    search_query = f"{domain} {' '.join(section_titles[:3])}"

    logger.info("Searching academic papers for: %s", search_query[:100])

    papers, related_standards = await asyncio.gather(
        scholar.search_papers(search_query, limit=5, min_citations=10),
        scholar.find_related_standards(domain, limit=3),
    )

    all_papers = _deduplicate_papers(papers + related_standards)
    papers_summary = _format_papers(all_papers)

    validation_summary = (
        f"Score: {state.get('validation_score', 'N/A')}\n"
        f"Issues: {', '.join(state.get('validation_issues', ['None']))}\n"
        f"Standards: {', '.join(validation_details.get('validated_standards', []))}"
    )

    prompt = enrich_prompts.USER_TEMPLATE.format(
        sections_summary=sections_summary,
        domain=domain,
        papers_summary=papers_summary,
        validation_summary=validation_summary,
    )

    logger.info("Generating enrichment suggestions...")

    result = await llm.chat_completion_json(
        system_prompt=enrich_prompts.SYSTEM,
        user_prompt=prompt,
        temperature=0.4,
        max_tokens=8192,
    )

    enrichments = result.get("enrichment_suggestions", [])
    diagrams = result.get("suggested_diagrams", [])
    additional_queries = result.get("additional_references_needed", [])

    additional_papers = []
    if additional_queries:
        tasks = [
            scholar.search_papers(q, limit=2, min_citations=5)
            for q in additional_queries[:3]
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for r in results:
            if isinstance(r, list):
                additional_papers.extend(r)

    all_references = _deduplicate_papers(all_papers + additional_papers)

    _apply_enrichments_to_sections(sections, enrichments, diagrams)

    logger.info(
        "Enrichment complete: %d suggestions, %d diagrams, %d references",
        len(enrichments),
        len(diagrams),
        len(all_references),
    )

    return {
        "sections": sections,
        "references": all_references,
        "supplementary_content": enrichments,
    }


def _summarize_sections(sections: list[dict]) -> str:
    parts = []
    for i, s in enumerate(sections, 1):
        title = s.get("title", f"Section {i}")
        content = s.get("html_content", "")
        text = _strip_html(content)[:3000]
        parts.append(f"### {i}. {title}\n{text}")
    return "\n\n".join(parts)


def _format_papers(papers: list[dict]) -> str:
    if not papers:
        return "(No papers found)"

    parts = []
    for p in papers:
        parts.append(
            f"- {p.get('title', 'Untitled')} ({p.get('year', 'N/A')})\n"
            f"  Authors: {p.get('authors', 'Unknown')}\n"
            f"  Citations: {p.get('citations', 0)}\n"
            f"  Summary: {p.get('summary', 'No summary available')}"
        )
    return "\n".join(parts)


def _deduplicate_papers(papers: list[dict]) -> list[dict]:
    seen_titles: set[str] = set()
    unique: list[dict] = []
    for p in papers:
        title_key = p.get("title", "").lower().strip()
        if title_key and title_key not in seen_titles:
            seen_titles.add(title_key)
            unique.append(p)
    return unique


def _apply_enrichments_to_sections(
    sections: list[dict],
    enrichments: list[dict],
    diagrams: list[dict],
) -> None:
    section_map = {s.get("title", "").lower(): s for s in sections}

    for enrichment in enrichments:
        target = enrichment.get("target_section", "").lower()
        etype = enrichment.get("type", "")
        content = enrichment.get("content", "")

        if target == "new_section":
            sections.append({
                "title": enrichment.get("title", "Supplementary Content"),
                "html_content": content,
                "images": [],
                "diagrams": [],
                "callouts": [],
                "references": [],
            })
            continue

        matched_section = _find_best_match(target, section_map)
        if not matched_section:
            continue

        if etype == "practical_tip":
            matched_section.setdefault("callouts", []).append({
                "type": "tip",
                "title": enrichment.get("title", "Practical Tip"),
                "text": content,
            })
        elif etype in ("principle", "formula", "case_study"):
            existing = matched_section.get("html_content", "")
            matched_section["html_content"] = existing + f"\n{content}"
        elif etype == "standard_reference":
            matched_section.setdefault("callouts", []).append({
                "type": "important",
                "title": enrichment.get("title", "Standards Reference"),
                "text": content,
            })

    for diagram in diagrams:
        target = diagram.get("target_section", "").lower()
        matched_section = _find_best_match(target, section_map)
        if matched_section:
            matched_section.setdefault("diagrams", []).append({
                "code": diagram.get("mermaid_code", ""),
                "caption": diagram.get("caption", ""),
            })


def _find_best_match(target: str, section_map: dict) -> dict | None:
    if target in section_map:
        return section_map[target]

    for key, section in section_map.items():
        if target in key or key in target:
            return section

    return None


def _strip_html(html: str) -> str:
    import re

    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    return text.strip()
