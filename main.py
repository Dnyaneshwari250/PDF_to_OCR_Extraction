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
from pdf_parser import process_gstr1_pdf, process_gstr3b_pdf, validate_saved_pdf
import pdfplumber
import pdf_parser

BASE_DIR = Path(__file__).resolve().parent
UPLOADS_DIR = BASE_DIR / "uploads"
OUTPUTS_DIR = BASE_DIR / "outputs"
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

GSTR1_OUTPUT = OUTPUTS_DIR / "GSTR1_Output.xlsx"
GSTR3B_OUTPUT = OUTPUTS_DIR / "GSTR3B_Output.xlsx"

for folder in [UPLOADS_DIR, OUTPUTS_DIR, TEMPLATES_DIR, STATIC_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="GST PDF Extraction Dashboard", version="3.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

jobs: Dict[str, Dict[str, Any]] = {}
jobs_lock = threading.Lock()


def _safe_filename(filename: str) -> str:
    clean = "".join(ch if ch.isalnum() or ch in {"-", "_", "."} else "_" for ch in filename)
    return clean or f"upload_{datetime.now().strftime('%Y%m%d%H%M%S%f')}.pdf"


def _update_job(job_id: str, **kwargs: Any) -> None:
    with jobs_lock:
        if job_id not in jobs:
            return
        jobs[job_id].update(kwargs)


def _mark_failed(job_id: str, message: str, summary: List[Dict[str, Any]]) -> None:
    _update_job(job_id, progress=100, status="failed", message=message, summary=summary)


async def _save_uploaded_files(files: List[UploadFile]) -> List[Path]:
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
    return [
        {
            "file_name": file_path.name,
            "gst_type": gst_type,
            "month": "-",
            "rows_extracted": 0,
            "status": "Failed",
            "message": message,
        }
    ]


def _run_job(job_id: str, saved_files: List[Path], expected_type: str, output_path: Path, download_url: str) -> None:
    try:
        _update_job(job_id, status="processing", progress=10, message="File Saved")

        for file_path in saved_files:
            validate_saved_pdf(file_path, expected_type)
            print(f"[INFO] GST validated: {file_path.name}")

        _update_job(job_id, progress=30, message="GST Validated")

        month_map: Dict[str, List[pd.DataFrame]] = defaultdict(list)
        summary: List[Dict[str, Any]] = []

        _update_job(job_id, progress=60, message="Extracting Tables")
        for file_path in saved_files:
            parsed = process_gstr1_pdf(file_path) if expected_type == "GSTR-1" else process_gstr3b_pdf(file_path)
            month_map[parsed.month].append(parsed.dataframe)
            summary.append(
                {
                    "file_name": file_path.name,
                    "gst_type": expected_type,
                    "month": parsed.month,
                    "rows_extracted": parsed.rows_extracted,
                    "status": "Success",
                    "message": "Processed",
                }
            )

        _update_job(job_id, progress=85, message="Writing Excel")
        written = write_monthly_excel(month_map, output_path)

        _update_job(
            job_id,
            progress=100,
            status="completed",
            message="Completed",
            processed_files=len(summary),
            summary=summary,
            download=download_url if written else None,
        )
    except Exception as exc:
        message = str(exc)
        failed_summary = _summary_failed(saved_files[0], expected_type, message) if saved_files else []
        _mark_failed(job_id, message, failed_summary)


async def _create_job(files: List[UploadFile], expected_type: str, output_file: Path, download_url: str, background_tasks: BackgroundTasks):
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

    background_tasks.add_task(_run_job, job_id, saved_files, expected_type, output_file, download_url)
    return JSONResponse({"job_id": job_id, "message": "Upload accepted. Processing started."}, status_code=202)


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.post("/upload/gstr1")
async def upload_gstr1(background_tasks: BackgroundTasks, files: List[UploadFile] = File(...)):
    return await _create_job(files, "GSTR-1", GSTR1_OUTPUT, "/download/gstr1", background_tasks)


@app.post("/upload/gstr3b")
async def upload_gstr3b(background_tasks: BackgroundTasks, files: List[UploadFile] = File(...)):
    return await _create_job(files, "GSTR-3B", GSTR3B_OUTPUT, "/download/gstr3b", background_tasks)


@app.post("/upload-folder")
async def upload_folder(files: List[UploadFile] = File(...)):
    """Accept a folder upload (multiple files), save PDFs, detect GST type per file,
    process GSTR-1 and GSTR-3B files and return a processing summary.
    Non-PDF files are ignored.
    """
    print(f"[INFO] Received files for folder upload: {len(files)}")

    saved_files: List[Path] = []
    for upload in files:
        file_name = upload.filename or "uploaded.pdf"
        print(f"[INFO] File received: {file_name}")
        if not file_name.lower().endswith('.pdf'):
            print(f"[INFO] Skipping non-PDF file: {file_name}")
            continue
        content = await upload.read()
        if not content:
            print(f"[WARN] Empty file skipped: {file_name}")
            continue
        out_name = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{_safe_filename(file_name)}"
        out_path = UPLOADS_DIR / out_name
        def _write() -> None:
            with out_path.open('wb') as fh:
                fh.write(content)
        await asyncio.to_thread(_write)
        print(f"[INFO] File saved: {out_path}")
        saved_files.append(out_path)

    print(f"[INFO] Total saved PDF files: {len(saved_files)}")
    if not saved_files:
        raise HTTPException(status_code=400, detail="No valid PDF files uploaded.")

    # process files synchronously and return summary
    gstr1_map: Dict[str, List[pd.DataFrame]] = defaultdict(list)
    gstr3b_map: Dict[str, List[pd.DataFrame]] = defaultdict(list)
    summary: List[Dict[str, Any]] = []
    successful = 0
    failed = 0

    for file_path in saved_files:
        try:
            # detect type from first page text
            with pdfplumber.open(file_path) as pdf:
                first_text = (pdf.pages[0].extract_text() or "").lower()
            gst_type = None
            if pdf_parser.EXPECTED_KEYWORDS['GSTR-1'].lower() in first_text:
                gst_type = 'GSTR-1'
            elif pdf_parser.EXPECTED_KEYWORDS['GSTR-3B'].lower() in first_text:
                gst_type = 'GSTR-3B'
            else:
                raise ValueError('Unable to detect GST return type')

            parsed = process_gstr1_pdf(file_path) if gst_type == 'GSTR-1' else process_gstr3b_pdf(file_path)
            if gst_type == 'GSTR-1':
                gstr1_map[parsed.month].append(parsed.dataframe)
            else:
                gstr3b_map[parsed.month].append(parsed.dataframe)

            summary.append({
                'file_name': file_path.name,
                'gst_type': gst_type,
                'month': parsed.month,
                'rows_extracted': parsed.rows_extracted,
                'status': 'Success',
                'message': 'Processed',
            })
            successful += 1
        except Exception as exc:
            failed += 1
            summary.append({
                'file_name': file_path.name,
                'gst_type': '-',
                'month': '-',
                'rows_extracted': 0,
                'status': 'Failed',
                'message': str(exc),
            })
            print(f"[ERROR] Processing {file_path.name}: {exc}")

    downloads: Dict[str, str] = {}
    if gstr1_map:
        written = write_monthly_excel(gstr1_map, GSTR1_OUTPUT)
        if written:
            downloads['gstr1'] = '/download/gstr1'
    if gstr3b_map:
        written = write_monthly_excel(gstr3b_map, GSTR3B_OUTPUT)
        if written:
            downloads['gstr3b'] = '/download/gstr3b'

    return JSONResponse({
        'total_files': len(files),
        'successful_files': successful,
        'failed_files': failed,
        'summary': summary,
        'downloads': downloads,
    })


@app.get("/status/{job_id}")
async def get_status(job_id: str):
    with jobs_lock:
        payload = jobs.get(job_id)
    if not payload:
        raise HTTPException(status_code=404, detail="Job not found")
    return JSONResponse(payload)


@app.get("/download/gstr1")
async def download_gstr1():
    if not GSTR1_OUTPUT.exists():
        raise HTTPException(status_code=404, detail="GSTR1 output not found.")
    return FileResponse(path=GSTR1_OUTPUT, filename=GSTR1_OUTPUT.name, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.get("/download/gstr3b")
async def download_gstr3b():
    if not GSTR3B_OUTPUT.exists():
        raise HTTPException(status_code=404, detail="GSTR3B output not found.")
    return FileResponse(path=GSTR3B_OUTPUT, filename=GSTR3B_OUTPUT.name, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
