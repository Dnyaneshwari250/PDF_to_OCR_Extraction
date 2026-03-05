"""
FastAPI Application for GSTR PDF Structure-Preserving Extraction

NEW ENDPOINT: /upload/gstr3b-structure-preserve
Uses PyMuPDF (fitz) for block-based extraction maintaining PDF layout.
"""

from __future__ import annotations

import asyncio
import threading
import uuid
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from excel_generator import write_monthly_excel
from gstr3b_structure_extractor import GSTR3BExtractor, create_excel_workbook
from pdf_parser import validate_saved_pdf
import pdfplumber

BASE_DIR = Path(__file__).resolve().parent
UPLOADS_DIR = BASE_DIR / "uploads"
OUTPUTS_DIR = BASE_DIR / "outputs"
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

GSTR3B_STRUCTURE_OUTPUT = OUTPUTS_DIR / "GSTR3B_Structure_Output.xlsx"

for folder in [UPLOADS_DIR, OUTPUTS_DIR, TEMPLATES_DIR, STATIC_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="GSTR PDF Extractor - Structure Preserving",
    version="4.0.0",
    description="Extracts GSTR PDFs preserving exact PDF structure using PyMuPDF"
)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

jobs: Dict[str, Dict[str, Any]] = {}
jobs_lock = threading.Lock()


def _safe_filename(filename: str) -> str:
    """Sanitize filename for safe storage."""
    clean = "".join(ch if ch.isalnum() or ch in {"-", "_", "."} else "_" for ch in filename)
    return clean or f"upload_{datetime.now().strftime('%Y%m%d%H%M%S%f')}.pdf"


def _update_job(job_id: str, **kwargs: Any) -> None:
    """Update job status."""
    with jobs_lock:
        if job_id not in jobs:
            return
        jobs[job_id].update(kwargs)


def _mark_failed(job_id: str, message: str, summary: List[Dict[str, Any]]) -> None:
    """Mark job as failed."""
    _update_job(job_id, progress=100, status="failed", message=message, summary=summary)


async def _save_uploaded_files(files: List[UploadFile]) -> List[Path]:
    """Save uploaded files to disk."""
    saved: List[Path] = []
    for upload in files:
        file_name = upload.filename or "uploaded.pdf"
        print(f"[INFO] File received: {file_name}")

        if not file_name.lower().endswith(".pdf"):
            raise ValueError(f"Invalid file type: {file_name}")

        content = await upload.read()
        if not content:
            raise ValueError(f"Empty PDF file: {file_name}")

        out_name = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{_safe_filename(file_name)}"
        out_path = UPLOADS_DIR / out_name

        def _write() -> None:
            with out_path.open("wb") as buffer:
                buffer.write(content)

        await asyncio.to_thread(_write)
        print(f"[INFO] File saved: {out_path}")
        saved.append(out_path)

    return saved


def _summary_failed(file_path: Path, gst_type: str, message: str) -> List[Dict[str, Any]]:
    """Create failed summary entry."""
    return [
        {
            "file_name": file_path.name,
            "gst_type": gst_type,
            "month": "-",
            "sections_extracted": 0,
            "status": "Failed",
            "message": message,
        }
    ]


def _run_structure_extraction_job(
    job_id: str,
    saved_files: List[Path],
    output_path: Path,
    download_url: str,
) -> None:
    """
    Run GSTR-3B structure-preserving extraction in background.
    
    Uses PyMuPDF (fitz) for block-based extraction maintaining PDF layout.
    Each PDF = separate Excel sheet named by month.
    """
    try:
        _update_job(job_id, status="processing", progress=10, message="Files Saved")

        # Validate GSTR-3B files
        for file_path in saved_files:
            try:
                with pdfplumber.open(file_path) as pdf:
                    first_text = (pdf.pages[0].extract_text() or "").lower()
                if "gstr-3b" not in first_text and "form gstr-3b" not in first_text:
                    raise ValueError("Not a valid GSTR-3B document")
            except Exception as e:
                raise ValueError(f"Validation failed: {str(e)}")

        print(f"[INFO] GSTR-3B validated for {len(saved_files)} file(s)")
        _update_job(job_id, progress=30, message="GSTR-3B Validated")

        # Extract structures
        _update_job(job_id, progress=50, message="Extracting Structure")

        month_map: Dict[str, GSTR3BExtractor] = {}
        summary: List[Dict[str, Any]] = []

        for file_path in saved_files:
            try:
                extractor = GSTR3BExtractor()
                result = extractor.extract_from_pdf(file_path)
                
                month = extractor.month
                month_map[month] = extractor

                summary.append({
                    "file_name": file_path.name,
                    "gst_type": "GSTR-3B",
                    "month": month,
                    "sections_extracted": len(extractor.sections),
                    "status": "Success",
                    "message": f"Extracted {len(extractor.sections)} sections",
                })
                
                print(f"[INFO] {file_path.name}: {len(extractor.sections)} sections, {result['block_count']} blocks")
            
            except Exception as exc:
                print(f"[ERROR] {file_path.name}: {str(exc)}")
                summary.append({
                    "file_name": file_path.name,
                    "gst_type": "GSTR-3B",
                    "month": "-",
                    "sections_extracted": 0,
                    "status": "Failed",
                    "message": str(exc),
                })

        if not month_map:
            raise ValueError("No valid GSTR-3B data extracted")

        _update_job(job_id, progress=75, message="Creating Excel Workbook")

        # Create Excel with structure preservation
        success = create_excel_workbook(month_map, output_path)

        if not success:
            raise ValueError("Failed to create Excel workbook")

        _update_job(
            job_id,
            progress=100,
            status="completed",
            message="Structure Extraction Completed",
            processed_files=len(summary),
            summary=summary,
            download=download_url,
        )

        print(f"[INFO] Job {job_id}: Completed. Output: {output_path}")

    except Exception as exc:
        message = str(exc)
        print(f"[ERROR] Job {job_id}: {message}")
        failed_summary = _summary_failed(saved_files[0], "GSTR-3B", message) if saved_files else []
        _mark_failed(job_id, message, failed_summary)


async def _create_structure_job(
    files: List[UploadFile],
    output_file: Path,
    download_url: str,
    background_tasks: BackgroundTasks,
):
    """Create a new structure extraction job."""
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded.")

    try:
        saved_files = await _save_uploaded_files(files)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    job_id = uuid.uuid4().hex
    with jobs_lock:
        jobs[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "progress": 0,
            "message": "Queued",
            "summary": [],
            "processed_files": 0,
            "download": None,
        }

    background_tasks.add_task(
        _run_structure_extraction_job,
        job_id,
        saved_files,
        output_file,
        download_url,
    )
    
    return JSONResponse(
        {"job_id": job_id, "message": "Upload accepted. Structure extraction started."},
        status_code=202,
    )


# ============================================================================
# ROUTES
# ============================================================================

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Dashboard home page."""
    return templates.TemplateResponse("dashboard_structure_preserving.html", {"request": request})


@app.post("/upload/gstr3b-structure")
async def upload_gstr3b_structure(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
):
    """
    Upload GSTR-3B PDFs for structure-preserving extraction.
    
    - Uses PyMuPDF (fitz) for block-based text extraction
    - Preserves exact PDF layout (sections, headers, order)
    - One Excel sheet per month
    - Detects section headers (3.1, 3.1.1, etc.)
    - Removes duplicates across pages
    - Formats Excel with bold headers and borders
    """
    return await _create_structure_job(
        files,
        GSTR3B_STRUCTURE_OUTPUT,
        "/download/gstr3b-structure",
        background_tasks,
    )


@app.get("/status/{job_id}")
async def get_status(job_id: str):
    """Get job status and progress."""
    with jobs_lock:
        payload = jobs.get(job_id)
    if not payload:
        raise HTTPException(status_code=404, detail="Job not found")
    return JSONResponse(payload)


@app.get("/download/gstr3b-structure")
async def download_gstr3b_structure():
    """Download processed GSTR-3B Excel file."""
    if not GSTR3B_STRUCTURE_OUTPUT.exists():
        raise HTTPException(status_code=404, detail="GSTR-3B structure output not found.")
    
    return FileResponse(
        path=GSTR3B_STRUCTURE_OUTPUT,
        filename=GSTR3B_STRUCTURE_OUTPUT.name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok", "version": "4.0.0", "mode": "structure-preserving"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app_structure_preserving:app", host="0.0.0.0", port=8000, reload=True)
