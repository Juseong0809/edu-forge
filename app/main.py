import logging
import shutil
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.models.schemas import JobResponse, JobStatus, JobStatusResponse
from app.pipeline.graph import run_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

# In-memory job tracking (sufficient for 1-5 jobs/day)
_jobs: dict[str, dict] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_dirs()
    logger.info("EduForge started — upload dir: %s, output dir: %s", settings.upload_dir, settings.output_dir)
    yield
    logger.info("EduForge shutting down")


app = FastAPI(
    title="EduForge",
    description="AI-powered PDF to Educational HTML Generator for Senior Engineers",
    version="0.1.0",
    lifespan=lifespan,
)

_react_dir = Path(__file__).parent.parent / "frontend" / "dist"
_react_index = _react_dir / "index.html"

if _react_dir.exists() and (_react_dir / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(_react_dir / "assets")), name="assets")


def _serve_spa():
    if _react_index.exists():
        return HTMLResponse(content=_react_index.read_text(encoding="utf-8"))
    return HTMLResponse(content="<h1>Build frontend first: cd frontend && npm run build</h1>", status_code=500)


@app.get("/", response_class=HTMLResponse)
async def index():
    return _serve_spa()


@app.get("/preview/{job_id}", response_class=HTMLResponse)
async def preview_page(job_id: str):
    return _serve_spa()


@app.post("/api/generate", response_model=JobResponse)
async def generate(file: UploadFile, background_tasks: BackgroundTasks):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    job_id = str(uuid.uuid4())[:8]
    pdf_dir = settings.upload_dir / job_id
    pdf_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = pdf_dir / file.filename

    with open(pdf_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    _jobs[job_id] = {
        "status": JobStatus.PENDING,
        "pdf_path": str(pdf_path),
        "progress": "Queued for processing",
        "error": None,
        "output_path": None,
    }

    background_tasks.add_task(_process_job, job_id, str(pdf_path))

    return JobResponse(
        job_id=job_id,
        status=JobStatus.PENDING,
        message=f"PDF '{file.filename}' uploaded. Processing started.",
    )


@app.get("/api/status/{job_id}", response_model=JobStatusResponse)
async def get_status(job_id: str):
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")

    download_url = f"/api/download/{job_id}" if job["status"] == JobStatus.COMPLETED else None

    return JobStatusResponse(
        job_id=job_id,
        status=job["status"],
        progress=job.get("progress", ""),
        error=job.get("error"),
        download_url=download_url,
    )


@app.get("/api/download/{job_id}")
async def download(job_id: str):
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")

    if job["status"] != JobStatus.COMPLETED:
        raise HTTPException(status_code=409, detail=f"Job is {job['status'].value}, not yet completed")

    output_path = job.get("output_path")
    if not output_path or not Path(output_path).exists():
        raise HTTPException(status_code=404, detail="Output file not found")

    return FileResponse(
        path=output_path,
        media_type="text/html",
        filename=f"eduforge_{job_id}.html",
    )


@app.get("/api/preview/{job_id}", response_class=HTMLResponse)
async def preview(job_id: str):
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")

    if job["status"] != JobStatus.COMPLETED:
        raise HTTPException(status_code=409, detail=f"Job is {job['status'].value}, not yet completed")

    output_path = job.get("output_path")
    if not output_path or not Path(output_path).exists():
        raise HTTPException(status_code=404, detail="Output file not found")

    return HTMLResponse(content=Path(output_path).read_text(encoding="utf-8"))


@app.get("/api/jobs")
async def list_jobs():
    return {
        job_id: {
            "status": job["status"].value,
            "progress": job.get("progress", ""),
            "error": job.get("error"),
        }
        for job_id, job in _jobs.items()
    }


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}


async def _process_job(job_id: str, pdf_path: str):
    try:
        _update_job(job_id, JobStatus.PREPROCESSING, "Extracting content from PDF...")

        result = await run_pipeline(job_id, pdf_path)

        if result.get("error"):
            _update_job(job_id, JobStatus.FAILED, error=result["error"])
            return

        _jobs[job_id]["output_path"] = result.get("output_path")
        _update_job(job_id, JobStatus.COMPLETED, "Educational HTML generated successfully")

    except Exception as e:
        logger.exception("Job %s failed with exception", job_id)
        _update_job(job_id, JobStatus.FAILED, error=str(e))


def _update_job(job_id: str, status: JobStatus, progress: str = "", error: str | None = None):
    if job_id in _jobs:
        _jobs[job_id]["status"] = status
        if progress:
            _jobs[job_id]["progress"] = progress
        if error:
            _jobs[job_id]["error"] = error
        logger.info("Job %s -> %s: %s", job_id, status.value, progress or error or "")
