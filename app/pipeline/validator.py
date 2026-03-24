import asyncio
import logging

from app.models.state import PipelineState
from app.prompts import validate as validate_prompts
from app.services import knowledge_base as kb
from app.services import llm_service as llm

logger = logging.getLogger(__name__)


async def validate_content(state: PipelineState) -> dict:
    sections = state.get("sections", [])
    if not sections:
        return {
            "validation_score": 0.0,
            "validation_issues": ["No content sections found to validate"],
            "validation_iteration": state.get("validation_iteration", 0) + 1,
        }

    content_summary = _build_content_summary(sections)
    standards_context = _query_standards_context(content_summary)

    prompt = validate_prompts.USER_TEMPLATE.format(
        content=content_summary,
        standards_context=standards_context,
    )

    logger.info("Validating content against safety standards...")

    result = await llm.chat_completion_json(
        system_prompt=validate_prompts.SYSTEM,
        user_prompt=prompt,
        temperature=0.1,
        max_tokens=4096,
    )

    score = float(result.get("validation_score", 0.5))
    issues = result.get("issues", [])
    validated_standards = result.get("validated_standards", [])
    domain = result.get("domain_classification", "Industrial Safety")

    issue_descriptions = []
    for issue in issues:
        severity = issue.get("severity", "minor")
        desc = issue.get("description", "")
        suggestion = issue.get("suggestion", "")
        issue_descriptions.append(f"[{severity.upper()}] {desc} -> {suggestion}")

    iteration = state.get("validation_iteration", 0) + 1
    logger.info(
        "Validation score: %.2f (iteration %d), %d issues found",
        score,
        iteration,
        len(issues),
    )

    metadata = state.get("metadata", {})
    metadata["validated_standards"] = validated_standards
    metadata["domain"] = domain
    metadata["validation_details"] = result

    return {
        "validation_score": score,
        "validation_issues": issue_descriptions,
        "validation_iteration": iteration,
        "metadata": metadata,
    }


def _build_content_summary(sections: list[dict]) -> str:
    parts = []
    for i, section in enumerate(sections, 1):
        title = section.get("title", f"Section {i}")
        content = section.get("html_content", "")
        content_text = _strip_html(content)
        # Limit each section summary to prevent token overflow
        truncated = content_text[:2000] if len(content_text) > 2000 else content_text
        parts.append(f"### Section {i}: {title}\n{truncated}")
    return "\n\n".join(parts)


def _query_standards_context(content_summary: str) -> str:
    try:
        results = kb.query_standards(content_summary[:500], n_results=5)
        if not results:
            return "(No standards documents in knowledge base. Validate using your expert knowledge.)"

        context_parts = []
        for r in results:
            source = r.get("source", "unknown")
            content = r.get("content", "")[:500]
            score = r.get("relevance_score", 0)
            context_parts.append(f"[{source}] (relevance: {score})\n{content}")
        return "\n\n---\n\n".join(context_parts)
    except Exception as e:
        logger.warning("Knowledge base query failed: %s", e)
        return "(Knowledge base unavailable. Validate using your expert knowledge.)"


def _strip_html(html: str) -> str:
    import re

    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    return text.strip()
