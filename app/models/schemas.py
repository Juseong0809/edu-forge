from enum import Enum

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    PENDING = "pending"
    PREPROCESSING = "preprocessing"
    VALIDATING = "validating"
    ENRICHING = "enriching"
    GENERATING = "generating"
    RENDERING = "rendering"
    COMPLETED = "completed"
    FAILED = "failed"


class GenerateRequest(BaseModel):
    use_llm_ocr: bool = Field(
        default=False,
        description="Use LLM-assisted OCR for higher accuracy (slower, costs more)",
    )


class JobResponse(BaseModel):
    job_id: str
    status: JobStatus
    message: str = ""


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    progress: str = ""
    error: str | None = None
    download_url: str | None = None
