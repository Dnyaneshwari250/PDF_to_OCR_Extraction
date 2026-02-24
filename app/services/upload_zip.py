from __future__ import annotations

import io
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.config import settings
from app.core.logging import close_logger
from app.services.processor import process_folder
from app.utils.files import discover_pdfs


MAX_ARCHIVE_BYTES = settings.upload_max_archive_bytes
MAX_ARCHIVE_ENTRIES = settings.upload_max_archive_entries


def _validate_zip_member(member: zipfile.ZipInfo) -> None:
    member_path = Path(member.filename)
    if member_path.is_absolute() or ".." in member_path.parts:
        raise HTTPException(status_code=400, detail="ZIP contains unsafe paths.")


def _safe_extract_zip(zip_path: Path, target_dir: Path) -> None:
    with zipfile.ZipFile(zip_path, "r") as zip_ref:
        if len(zip_ref.infolist()) > MAX_ARCHIVE_ENTRIES:
            raise HTTPException(status_code=400, detail="ZIP has too many files.")

        total_uncompressed = sum(entry.file_size for entry in zip_ref.infolist())
        if total_uncompressed > MAX_ARCHIVE_BYTES:
            raise HTTPException(status_code=400, detail="ZIP is too large after extraction.")

        for member in zip_ref.infolist():
            _validate_zip_member(member)
            destination = target_dir / member.filename

            if member.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
                continue

            destination.parent.mkdir(parents=True, exist_ok=True)
            with zip_ref.open(member, "r") as src, open(destination, "wb") as dst:
                shutil.copyfileobj(src, dst)


async def _save_upload_to_path(upload: UploadFile, out_path: Path) -> None:
    with open(out_path, "wb") as dst:
        while True:
            chunk = await upload.read(1024 * 1024)
            if not chunk:
                break
            dst.write(chunk)


def _zip_outputs(output_paths: list[str], summary: dict) -> io.BytesIO:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zip_ref:
        for item in output_paths:
            path = Path(item)
            if path.exists() and path.suffix.lower() == ".xlsx":
                zip_ref.write(path, arcname=path.name)

        zip_ref.writestr("summary.json", json.dumps(summary, indent=2))

    buffer.seek(0)
    return buffer


async def process_uploaded_zip(upload: UploadFile) -> io.BytesIO:
    if not upload.filename or not upload.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Upload a .zip file.")

    base = Path(tempfile.mkdtemp(prefix="gst_upload_"))
    try:
        input_dir = base / "input"
        output_dir = base / "output"
        input_dir.mkdir(parents=True, exist_ok=True)
        output_dir.mkdir(parents=True, exist_ok=True)

        archive_path = base / "payload.zip"
        await _save_upload_to_path(upload, archive_path)
        await upload.close()

        _safe_extract_zip(archive_path, input_dir)
        pdfs = discover_pdfs(input_dir)
        if not pdfs:
            raise HTTPException(status_code=400, detail="No PDF files found inside ZIP.")

        summary = process_folder(input_dir, output_dir, base / "gst_processor.log")
        if not summary["outputs"]:
            raise HTTPException(status_code=400, detail="No output workbooks generated.")

        return _zip_outputs(summary["outputs"], summary)
    finally:
        close_logger()
        shutil.rmtree(base, ignore_errors=True)
