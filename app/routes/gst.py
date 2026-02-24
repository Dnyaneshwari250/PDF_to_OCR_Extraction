from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.config import settings
from app.services import process_folder, process_uploaded_zip


router = APIRouter(tags=["gst"])


class ProcessRequest(BaseModel):
    input_dir: str = settings.default_input_dir
    output_dir: str = settings.default_output_dir
    log_file: str = settings.default_log_file


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.post("/process")
def process(request: ProcessRequest) -> dict:
    return process_folder(Path(request.input_dir), Path(request.output_dir), Path(request.log_file))


@router.post("/process-upload")
async def process_upload(file: UploadFile = File(...)) -> StreamingResponse:
    archive = await process_uploaded_zip(file)
    headers = {"Content-Disposition": 'attachment; filename="gst_outputs.zip"'}
    return StreamingResponse(archive, media_type="application/zip", headers=headers)
