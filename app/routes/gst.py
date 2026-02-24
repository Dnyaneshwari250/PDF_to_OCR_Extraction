from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel

from app.config import settings
from app.services import UploadReturnsError, process_folder, process_uploaded_returns, process_uploaded_zip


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


@router.post("/upload-returns")
async def upload_returns(
    gstr1_file: UploadFile | None = File(default=None),
    gstr3b_file: UploadFile | None = File(default=None),
) -> Response:
    try:
        archive = await process_uploaded_returns(gstr1_file=gstr1_file, gstr3b_file=gstr3b_file)
    except UploadReturnsError as exc:
        return JSONResponse(status_code=exc.status_code, content={"error": exc.message})

    headers = {"Content-Disposition": 'attachment; filename="gst_return_outputs.zip"'}
    return StreamingResponse(archive, media_type="application/zip", headers=headers)
