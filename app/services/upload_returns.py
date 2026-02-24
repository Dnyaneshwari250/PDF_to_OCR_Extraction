from __future__ import annotations

import io
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Pattern

import pdfplumber
from fastapi import UploadFile

from app.core.logging import close_logger
from app.domain.models import ParsedReturn
from app.excel.gstr1_writer import write_gstr1_workbook
from app.excel.gstr3b_writer import write_gstr3b_workbook
from app.extractors.gstr1 import extract_gstr1
from app.extractors.gstr3b import extract_gstr3b


class UploadReturnsError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        self.message = message
        super().__init__(message)


@dataclass(slots=True)
class InputPdf:
    path: Path
    from_zip: bool


_GSTR1_MARKER: Pattern[str] = re.compile(r"\bform\s+gstr-1\b", re.IGNORECASE)
_GSTR3B_MARKER: Pattern[str] = re.compile(r"\bform\s+gstr-3b\b", re.IGNORECASE)


def _save_upload(upload: UploadFile, target_path: Path) -> None:
    with open(target_path, "wb") as dst:
        upload.file.seek(0)
        shutil.copyfileobj(upload.file, dst)


def _is_pdf(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() == ".pdf"


def _validate_zip_member(member: zipfile.ZipInfo) -> None:
    member_path = Path(member.filename)
    if member_path.is_absolute() or ".." in member_path.parts:
        raise UploadReturnsError(status_code=400, message="Invalid ZIP structure")


def _safe_extract_zip(zip_path: Path, target_dir: Path) -> None:
    try:
        with zipfile.ZipFile(zip_path, "r") as archive:
            for member in archive.infolist():
                _validate_zip_member(member)
                archive.extract(member, path=target_dir)
    except zipfile.BadZipFile as exc:
        raise UploadReturnsError(status_code=400, message="Invalid ZIP file uploaded") from exc


def _extract_pdf_text(pdf_path: Path, from_zip: bool) -> str:
    try:
        with pdfplumber.open(pdf_path) as pdf:
            text_chunks: list[str] = []
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                if page_text:
                    text_chunks.append(page_text)
            return "\n".join(text_chunks)
    except Exception as exc:
        message = "Corrupted PDF inside ZIP" if from_zip else "Invalid or corrupted PDF"
        raise UploadReturnsError(status_code=422, message=message) from exc


def _collect_pdfs(upload_path: Path, extract_dir: Path, invalid_message: str) -> list[InputPdf]:
    suffix = upload_path.suffix.lower()
    if suffix == ".pdf":
        return [InputPdf(path=upload_path, from_zip=False)]
    if suffix != ".zip":
        raise UploadReturnsError(status_code=400, message=invalid_message)

    _safe_extract_zip(upload_path, extract_dir)
    pdf_paths = sorted(path for path in extract_dir.rglob("*.pdf") if _is_pdf(path))
    if not pdf_paths:
        raise UploadReturnsError(status_code=400, message=invalid_message)
    return [InputPdf(path=path, from_zip=True) for path in pdf_paths]


def validate_pdf_content(pdf: InputPdf, expected_return_type: str) -> None:
    text = _extract_pdf_text(pdf.path, pdf.from_zip)
    if expected_return_type == "GSTR1":
        if _GSTR1_MARKER.search(text):
            return
        raise UploadReturnsError(status_code=400, message="Invalid GSTR-1 file uploaded")
    if expected_return_type == "GSTR3B":
        if _GSTR3B_MARKER.search(text):
            return
        raise UploadReturnsError(status_code=400, message="Invalid GSTR-3B file uploaded")
    raise UploadReturnsError(status_code=400, message="Unsupported return type")


def _zip_output_files(paths: list[Path]) -> io.BytesIO:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in paths:
            archive.write(path, arcname=path.name)
    buffer.seek(0)
    return buffer


def _process_returns(
    pdfs: list[InputPdf],
    output_path: Path,
    parser: Callable[[Path], ParsedReturn],
    writer: Callable[[Path, ParsedReturn], Path],
) -> None:
    for pdf in pdfs:
        try:
            parsed = parser(pdf.path)
            writer(output_path, parsed)
        except UploadReturnsError:
            raise
        except Exception as exc:
            message = "Corrupted PDF inside ZIP" if pdf.from_zip else "Invalid or corrupted PDF"
            raise UploadReturnsError(status_code=422, message=message) from exc


async def process_uploaded_returns(
    gstr1_file: UploadFile | None,
    gstr3b_file: UploadFile | None,
) -> io.BytesIO:
    has_gstr1 = bool(gstr1_file and gstr1_file.filename)
    has_gstr3b = bool(gstr3b_file and gstr3b_file.filename)
    if not has_gstr1 and not has_gstr3b:
        raise UploadReturnsError(status_code=400, message="At least one file must be uploaded")

    base = Path(tempfile.mkdtemp(prefix="gst_returns_"))
    try:
        outputs: list[Path] = []
        gstr1_pdfs: list[InputPdf] = []
        gstr3b_pdfs: list[InputPdf] = []

        if has_gstr1 and gstr1_file is not None:
            gstr1_upload_path = base / f"gstr1_upload_{Path(gstr1_file.filename or 'file').name}"
            _save_upload(gstr1_file, gstr1_upload_path)
            gstr1_extract_dir = base / "gstr1_extracted"
            gstr1_extract_dir.mkdir(parents=True, exist_ok=True)
            gstr1_pdfs = _collect_pdfs(
                upload_path=gstr1_upload_path,
                extract_dir=gstr1_extract_dir,
                invalid_message="Invalid GSTR-1 file uploaded",
            )
            for pdf in gstr1_pdfs:
                validate_pdf_content(pdf, "GSTR1")

            gstr1_xlsx = base / "GSTR1_Output.xlsx"
            _process_returns(gstr1_pdfs, gstr1_xlsx, extract_gstr1, write_gstr1_workbook)
            outputs.append(gstr1_xlsx)

        if has_gstr3b and gstr3b_file is not None:
            gstr3b_upload_path = base / f"gstr3b_upload_{Path(gstr3b_file.filename or 'file').name}"
            _save_upload(gstr3b_file, gstr3b_upload_path)
            gstr3b_extract_dir = base / "gstr3b_extracted"
            gstr3b_extract_dir.mkdir(parents=True, exist_ok=True)
            gstr3b_pdfs = _collect_pdfs(
                upload_path=gstr3b_upload_path,
                extract_dir=gstr3b_extract_dir,
                invalid_message="Invalid GSTR-3B file uploaded",
            )
            for pdf in gstr3b_pdfs:
                validate_pdf_content(pdf, "GSTR3B")

            gstr3b_xlsx = base / "GSTR3B_Output.xlsx"
            _process_returns(gstr3b_pdfs, gstr3b_xlsx, extract_gstr3b, write_gstr3b_workbook)
            outputs.append(gstr3b_xlsx)

        return _zip_output_files(outputs)
    except UploadReturnsError:
        raise
    except Exception as exc:
        raise UploadReturnsError(status_code=422, message="Invalid or corrupted PDF") from exc
    finally:
        if gstr1_file is not None:
            await gstr1_file.close()
        if gstr3b_file is not None:
            await gstr3b_file.close()
        close_logger()
        shutil.rmtree(base, ignore_errors=True)
