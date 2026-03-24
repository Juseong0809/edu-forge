import logging

from langgraph.graph import END, START, StateGraph

from app.config import settings
from app.models.state import PipelineState
from app.pipeline.enricher import enrich_content
from app.pipeline.generator import generate_educational_content
from app.pipeline.preprocessor import preprocess_pdf
from app.pipeline.renderer import render_html
from app.pipeline.validator import validate_content

logger = logging.getLogger(__name__)


def _check_preprocess_result(state: PipelineState) -> str:
    if state.get("error"):
        return "error"
    if not state.get("sections"):
        return "error"
    return "validate"


def _check_validation_gate(state: PipelineState) -> str:
    if state.get("error"):
        return "error"

    score = state.get("validation_score", 0.0)
    iteration = state.get("validation_iteration", 0)

    logger.info("Validation score: %.2f — proceeding to enrichment", score)
    return "enrich"


def _check_generation_result(state: PipelineState) -> str:
    if state.get("error"):
        return "error"
    if not state.get("educational_sections"):
        return "error"
    return "render"


def _handle_error(state: PipelineState) -> dict:
    error = state.get("error", "Unknown error in pipeline")
    logger.error("Pipeline error: %s", error)
    return {"error": error}


def build_pipeline() -> StateGraph:
    workflow = StateGraph(PipelineState)

    workflow.add_node("preprocess", preprocess_pdf)
    workflow.add_node("validate", validate_content)
    workflow.add_node("enrich", enrich_content)
    workflow.add_node("generate", generate_educational_content)
    workflow.add_node("render", render_html)
    workflow.add_node("handle_error", _handle_error)

    workflow.add_edge(START, "preprocess")

    workflow.add_conditional_edges(
        "preprocess",
        _check_preprocess_result,
        {
            "validate": "validate",
            "error": "handle_error",
        },
    )

    workflow.add_conditional_edges(
        "validate",
        _check_validation_gate,
        {
            "enrich": "enrich",
            "error": "handle_error",
        },
    )

    workflow.add_edge("enrich", "generate")

    workflow.add_conditional_edges(
        "generate",
        _check_generation_result,
        {
            "render": "render",
            "error": "handle_error",
        },
    )

    workflow.add_edge("render", END)
    workflow.add_edge("handle_error", END)

    return workflow.compile()


_compiled_pipeline = None


def get_pipeline():
    global _compiled_pipeline
    if _compiled_pipeline is None:
        _compiled_pipeline = build_pipeline()
    return _compiled_pipeline


async def run_pipeline(job_id: str, pdf_path: str) -> dict:
    pipeline = get_pipeline()

    initial_state: PipelineState = {
        "pdf_path": pdf_path,
        "job_id": job_id,
        "validation_iteration": 0,
    }

    logger.info("Starting pipeline for job %s (PDF: %s)", job_id, pdf_path)

    result = await pipeline.ainvoke(initial_state)

    if result.get("error"):
        logger.error("Pipeline failed for job %s: %s", job_id, result["error"])
    else:
        logger.info(
            "Pipeline completed for job %s -> %s",
            job_id,
            result.get("output_path", "no output"),
        )

    return result
