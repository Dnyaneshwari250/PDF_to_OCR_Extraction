from __future__ import annotations

from fastapi import FastAPI

from app.config import settings
from app.routes import router as gst_router


app = FastAPI(title=settings.app_title, version=settings.app_version)
app.include_router(gst_router)
