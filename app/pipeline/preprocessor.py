import base64
import logging
import re
import subprocess
import tempfile
from pathlib import Path

import pymupdf

from app.models.state import PipelineState

logger = logging.getLogger(__name__)

MAX_IMAGE_SIZE = 500_000
MAX_IMAGES = 20

OCR_SYSTEM_PROMPT = """\
You are a document OCR specialist. Extract ALL text from this scanned document page image.

Rules:
- Output in Markdown format
- Preserve document structure: headings (#, ##, ###), lists, tables, paragraphs
- Keep original language (Korean/English mixed)
- For tables, use Markdown table syntax
- For mathematical formulas, use LaTeX: inline $...$ or display $$...$$
- For diagrams/figures, describe briefly as [Figure: description]
- Do NOT add interpretation or commentary — extract text ONLY
- If a section title is clearly visible, use appropriate heading level"""


async def preprocess_pdf(state: PipelineState) -> dict:
    pdf_path = Path(state["pdf_path"])
    if not pdf_path.exists():
        return {"error": f"PDF not found: {pdf_path}"}

    logger.info("Preprocessing PDF: %s", pdf_path.name)

    try:
        doc = pymupdf.open(str(pdf_path))
        is_scanned = _detect_scanned(doc)
        page_count = len(doc)
        logger.info("PDF type: %s (%d pages)", "scanned" if is_scanned else "native text", page_count)

        if is_scanned:
            markdown_text = await _ocr_with_gpt4o_vision(doc)
        else:
            markdown_text = _extract_with_pymupdf(doc)

        images = _extract_images_pymupdf(doc)
        doc.close()
    except Exception as e:
        logger.error("PDF extraction failed: %s", e)
        return {"error": f"PDF extraction failed: {e}"}

    sections = _parse_sections(markdown_text)
    metadata = {
        "source_pdf": pdf_path.name,
        "page_count": page_count,
        "has_images": len(images) > 0,
        "extraction_method": "gpt4o_vision_ocr" if is_scanned else "pymupdf_native",
    }

    logger.info(
        "Extracted %d sections, %d images from %s (method: %s)",
        len(sections), len(images), pdf_path.name, metadata["extraction_method"],
    )

    return {
        "raw_markdown": markdown_text,
        "sections": sections,
        "images": images,
        "metadata": metadata,
    }


def _detect_scanned(doc: pymupdf.Document) -> bool:
    text_chars = 0
    pages_to_check = min(3, len(doc))
    for i in range(pages_to_check):
        text = doc[i].get_text("text")
        text_chars += len(text.strip())
    return text_chars < 50 * pages_to_check


def _extract_with_pymupdf(doc: pymupdf.Document) -> str:
    parts = []
    for page_num in range(len(doc)):
        page = doc[page_num]
        blocks = page.get_text("dict")["blocks"]

        for block in blocks:
            if block["type"] == 0:
                for line in block.get("lines", []):
                    line_text = ""
                    max_size = 0
                    is_bold = False
                    for span in line.get("spans", []):
                        line_text += span["text"]
                        max_size = max(max_size, span["size"])
                        if "bold" in span.get("font", "").lower():
                            is_bold = True

                    line_text = line_text.strip()
                    if not line_text:
                        continue

                    if max_size >= 16 or (is_bold and max_size >= 14):
                        parts.append(f"\n# {line_text}\n")
                    elif max_size >= 13 or (is_bold and max_size >= 12):
                        parts.append(f"\n## {line_text}\n")
                    elif is_bold and max_size >= 10:
                        parts.append(f"\n### {line_text}\n")
                    else:
                        parts.append(line_text)

        try:
            tables = page.find_tables()
            if tables and tables.tables:
                import pandas as pd
                for table in tables.tables:
                    df = table.to_pandas()
                    parts.append("\n" + df.to_markdown(index=False) + "\n")
        except Exception:
            pass

        if page_num < len(doc) - 1:
            parts.append("\n---\n")

    return "\n".join(parts)


async def _ocr_with_gpt4o_vision(doc: pymupdf.Document) -> str:
    from app.services.llm_service import get_client
    from app.config import settings

    client = get_client()
    parts = []
    page_count = len(doc)

    for page_num in range(page_count):
        page = doc[page_num]
        pix = page.get_pixmap(dpi=200)
        img_bytes = pix.tobytes("png")
        b64 = base64.b64encode(img_bytes).decode("utf-8")
        pix = None

        logger.info("OCR page %d/%d with GPT-4o Vision...", page_num + 1, page_count)

        try:
            response = await client.chat.completions.create(
                model=settings.openai_model,
                messages=[
                    {"role": "system", "content": OCR_SYSTEM_PROMPT},
                    {"role": "user", "content": [
                        {"type": "text", "text": f"Extract all text from this document page ({page_num + 1}/{page_count}):"},
                        {"type": "image_url", "image_url": {
                            "url": f"data:image/png;base64,{b64}",
                            "detail": "high",
                        }},
                    ]},
                ],
                temperature=0.1,
                max_tokens=4096,
            )
            text = response.choices[0].message.content or ""
            if text.strip():
                parts.append(text.strip())
        except Exception as e:
            logger.error("GPT-4o Vision OCR failed on page %d: %s", page_num + 1, e)
            parts.append(f"## Page {page_num + 1}\n(OCR failed: {e})\n")
            parts.append(_ocr_page_tesseract_fallback(page, page_num))

        if page_num < page_count - 1:
            parts.append("\n---\n")

    return "\n".join(parts)


def _ocr_page_tesseract_fallback(page, page_num: int) -> str:
    pix = page.get_pixmap(dpi=300)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_path = tmp.name
        pix.save(tmp_path)
    try:
        result = subprocess.run(
            ["tesseract", tmp_path, "stdout", "-l", "kor+eng", "--psm", "6"],
            capture_output=True, text=True, timeout=60,
        )
        return result.stdout.strip()
    except Exception:
        return ""
    finally:
        Path(tmp_path).unlink(missing_ok=True)
        pix = None


def _extract_images_pymupdf(doc: pymupdf.Document) -> list[dict]:
    images = []
    for page_num in range(len(doc)):
        if len(images) >= MAX_IMAGES:
            break
        page = doc[page_num]
        for img in page.get_images(full=True):
            if len(images) >= MAX_IMAGES:
                break
            xref = img[0]
            try:
                pix = pymupdf.Pixmap(doc, xref)
                if pix.n > 4:
                    pix = pymupdf.Pixmap(pymupdf.csRGB, pix)

                if pix.width < 50 or pix.height < 50:
                    pix = None
                    continue

                img_bytes = pix.tobytes("png")

                if len(img_bytes) > MAX_IMAGE_SIZE:
                    scale = (MAX_IMAGE_SIZE / len(img_bytes)) ** 0.5
                    new_w = max(int(pix.width * scale), 100)
                    new_h = max(int(pix.height * scale), 100)
                    small_pix = pymupdf.Pixmap(pix, new_w, new_h)
                    img_bytes = small_pix.tobytes("png")
                    small_pix = None

                b64 = base64.b64encode(img_bytes).decode("utf-8")
                images.append({
                    "src": f"data:image/png;base64,{b64}",
                    "alt": f"Figure from page {page_num + 1}",
                    "caption": f"Figure {len(images) + 1} (page {page_num + 1})",
                })
                pix = None
            except Exception as e:
                logger.warning("Failed to extract image xref=%d: %s", xref, e)
    return images


def _parse_sections(markdown_text: str) -> list[dict]:
    lines = markdown_text.split("\n")
    sections: list[dict] = []
    current_title = ""
    current_lines: list[str] = []

    for line in lines:
        heading_match = re.match(r"^(#{1,3})\s+(.+)$", line)
        if heading_match:
            if current_title or current_lines:
                sections.append({
                    "title": current_title or "Introduction",
                    "html_content": _markdown_lines_to_html(current_lines),
                    "images": [], "diagrams": [], "callouts": [], "references": [],
                })
            current_title = heading_match.group(2).strip()
            current_lines = []
        else:
            current_lines.append(line)

    if current_title or current_lines:
        sections.append({
            "title": current_title or "Content",
            "html_content": _markdown_lines_to_html(current_lines),
            "images": [], "diagrams": [], "callouts": [], "references": [],
        })

    if not sections:
        sections.append({
            "title": "Document Content",
            "html_content": _markdown_lines_to_html(lines),
            "images": [], "diagrams": [], "callouts": [], "references": [],
        })

    return sections


def _markdown_lines_to_html(lines: list[str]) -> str:
    try:
        import markdown
        md_text = "\n".join(lines).strip()
        return markdown.markdown(md_text, extensions=["tables", "fenced_code"])
    except ImportError:
        text = "\n".join(lines).strip()
        paragraphs = re.split(r"\n\n+", text)
        return "\n".join(f"<p>{p.strip()}</p>" for p in paragraphs if p.strip())
