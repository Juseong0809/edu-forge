import logging
from datetime import datetime, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.config import settings
from app.models.state import PipelineState

logger = logging.getLogger(__name__)

_env: Environment | None = None


def _get_template_env() -> Environment:
    global _env
    if _env is None:
        template_dir = Path(__file__).parent.parent / "templates"
        _env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(["html"]),
            auto_reload=False,
        )
    return _env


async def render_html(state: PipelineState) -> dict:
    sections = state.get("educational_sections", [])
    metadata = state.get("metadata", {})
    references = state.get("references", [])
    job_id = state.get("job_id", "unknown")

    if not sections:
        return {"error": "No educational sections to render"}

    title = metadata.get("title", "Educational Material")
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    template_data = {
        "title": title,
        "metadata": {
            "subject": metadata.get("subject", "산업안전공학"),
            "level": metadata.get("level", "10년차+ 엔지니어"),
            "date": date_str,
            "source_pdf": metadata.get("source_pdf", ""),
            "summary": metadata.get("summary", ""),
            "standards_validated": metadata.get("standards_validated", []),
        },
        "sections": _prepare_sections(sections),
        "global_references": _prepare_global_references(references),
    }

    try:
        env = _get_template_env()
        template = env.get_template("lesson.html")
        html_output = template.render(**template_data)
    except Exception as e:
        logger.error("Template rendering failed: %s", e)
        return {"error": f"HTML rendering failed: {e}"}

    output_path = settings.output_dir / f"{job_id}.html"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_output, encoding="utf-8")

    logger.info("Rendered HTML: %s (%d bytes)", output_path, len(html_output))

    return {
        "html_output": html_output,
        "output_path": str(output_path),
    }


def _prepare_sections(sections: list[dict]) -> list[dict]:
    prepared = []
    for section in sections:
        prepared.append({
            "title": section.get("title", "Untitled Section"),
            "html_content": section.get("html_content", ""),
            "images": section.get("images", []),
            "diagrams": section.get("diagrams", []),
            "callouts": section.get("callouts", []),
            "references": section.get("references", []),
        })
    return prepared


def _prepare_global_references(references: list[dict]) -> list[dict]:
    prepared = []
    for ref in references:
        doi = ref.get("doi", "")
        prepared.append({
            "title": ref.get("title", "Untitled"),
            "authors": ref.get("authors", "Unknown"),
            "year": ref.get("year", 0),
            "doi": doi,
            "url": ref.get("url", f"https://doi.org/{doi}" if doi else ""),
        })
    return prepared
