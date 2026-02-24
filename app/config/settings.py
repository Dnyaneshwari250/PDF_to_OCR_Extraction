from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_title: str = os.getenv("APP_TITLE", "GST Return Processor API")
    app_version: str = os.getenv("APP_VERSION", "2.1.0")
    default_input_dir: str = os.getenv("DEFAULT_INPUT_DIR", "input")
    default_output_dir: str = os.getenv("DEFAULT_OUTPUT_DIR", "output")
    default_log_file: str = os.getenv("DEFAULT_LOG_FILE", "gst_processor.log")
    upload_max_archive_bytes: int = int(os.getenv("UPLOAD_MAX_ARCHIVE_BYTES", str(200 * 1024 * 1024)))
    upload_max_archive_entries: int = int(os.getenv("UPLOAD_MAX_ARCHIVE_ENTRIES", "5000"))


settings = Settings()
