import json
import logging
import re

from app.models.state import PipelineState
from app.prompts import generate as gen_prompts
from app.services import llm_service as llm

logger = logging.getLogger(__name__)


async def generate_educational_content(state: PipelineState) -> dict:
    sections = state.get("sections", [])
    references = state.get("references", [])
    enrichments = state.get("supplementary_content", [])
    metadata = state.get("metadata", {})
    validated_standards = metadata.get("validated_standards", [])

    original_sections = _format_sections(sections)
    enrichment_data = _format_enrichments(enrichments)
    references_text = _format_references(references)

    prompt = gen_prompts.USER_TEMPLATE.format(
        original_sections=original_sections,
        enrichment_data=enrichment_data,
        references=references_text,
        validated_standards=json.dumps(validated_standards, ensure_ascii=False),
    )

    logger.info("Generating educational content with GPT-4o...")

    logger.info("Prompt size: %d chars", len(prompt))

    result = await llm.chat_completion_json(
        system_prompt=gen_prompts.SYSTEM,
        user_prompt=prompt,
        temperature=0.4,
        max_tokens=16384,
    )

    if "error" in result:
        logger.error("Content generation failed: %s", result.get("error"))
        return {"error": f"Content generation failed: {result.get('error')}"}

    generated_sections = result.get("sections", [])
    generated_metadata = result.get("metadata", {})

    images = state.get("images", [])
    _distribute_images(generated_sections, images)

    merged_metadata = {
        **metadata,
        "summary": generated_metadata.get("summary", metadata.get("summary", "")),
        "subject": generated_metadata.get("subject", "산업안전공학"),
        "level": generated_metadata.get("level", "10년차+ 엔지니어"),
        "standards_validated": generated_metadata.get(
            "standards_validated", validated_standards
        ),
    }

    title = result.get("title", metadata.get("source_pdf", "Educational Material"))

    logger.info("Generated %d educational sections", len(generated_sections))

    return {
        "educational_sections": generated_sections,
        "metadata": {**merged_metadata, "title": title},
    }


def _format_sections(sections: list[dict]) -> str:
    parts = []
    for i, s in enumerate(sections, 1):
        title = s.get("title", f"Section {i}")
        content = s.get("html_content", "")
        text = _strip_html(content)
        parts.append(f"## {i}. {title}\n{text}")
    full = "\n\n".join(parts)
    if len(full) > 80000:
        logger.warning("Content too long (%d chars), truncating to 80k", len(full))
        full = full[:80000]
    return full


def _format_enrichments(enrichments: list[dict]) -> str:
    if not enrichments:
        return "(No enrichment suggestions)"

    parts = []
    for e in enrichments:
        parts.append(
            f"- [{e.get('type', 'unknown')}] {e.get('title', 'Untitled')}\n"
            f"  Target: {e.get('target_section', 'N/A')}\n"
            f"  Content: {e.get('content', '')[:2000]}"
        )
    return "\n".join(parts)


def _format_references(references: list[dict]) -> str:
    if not references:
        return "(No references found)"

    parts = []
    for r in references:
        parts.append(
            f"- {r.get('title', 'Untitled')} ({r.get('year', 'N/A')})\n"
            f"  Authors: {r.get('authors', 'Unknown')}\n"
            f"  DOI: {r.get('doi', 'N/A')}\n"
            f"  Summary: {r.get('summary', '')[:200]}"
        )
    return "\n".join(parts)


def _distribute_images(sections: list[dict], images: list[dict]) -> None:
    if not images:
        return

    for section in sections:
        if "images" not in section:
            section["images"] = []

    if len(sections) == 0:
        return

    per_section = max(1, len(images) // len(sections))
    remaining = list(images)

    for section in sections:
        to_add = remaining[:per_section]
        remaining = remaining[per_section:]
        section["images"].extend(to_add)

    if remaining and sections:
        sections[-1]["images"].extend(remaining)


def _strip_html(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    return text.strip()
