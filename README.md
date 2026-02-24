# GST Return PDF Processor API

Production-ready FastAPI backend that accepts a ZIP upload of GST return PDFs (GSTR-1 and GSTR-3B), extracts structured data with `pdfplumber`, and generates month-wise Excel workbooks using `openpyxl`.

## Project Description

This service processes multiple GST PDFs in one request, detects return type and tax period, preserves key PDF structure (including section hierarchy and GSTR-3B 6.1 layout), and returns generated Excel files in a downloadable ZIP.

## Features

- ZIP upload support for folder-like browser uploads
- Safe ZIP extraction with path traversal protection
- Recursive PDF discovery inside extracted ZIP
- Return type detection:
  - GSTR-1
  - GSTR-3B
- Financial-year-wise workbook generation:
  - `GSTR1_<FinancialYear>.xlsx`
  - `GSTR3B_<FinancialYear>.xlsx`
- Month-wise sheets (`Apr-2025`, `May-2025`, etc.)
- Existing month sheet replacement
- Structure-preserving extraction:
  - GSTR-1 section hierarchy and grouped/sub rows
  - GSTR-3B required sections and 6.1 Payment of Tax layout
- Manual Excel construction with formatting/merges/borders
- Skip-and-continue behavior for invalid/corrupted PDFs
- Streaming ZIP response with generated outputs

## Tech Stack

- Python 3.11+
- FastAPI
- Uvicorn
- pdfplumber
- openpyxl
- zipfile (standard library)

## Folder Structure

```text
.
+-- app/
¦   +-- main.py
¦   +-- routes/
¦   ¦   +-- __init__.py
¦   ¦   +-- gst.py
¦   +-- services/
¦   ¦   +-- __init__.py
¦   ¦   +-- processor.py
¦   ¦   +-- upload_zip.py
¦   +-- utils/
¦   ¦   +-- __init__.py
¦   ¦   +-- dates.py
¦   ¦   +-- files.py
¦   +-- config/
¦   ¦   +-- __init__.py
¦   ¦   +-- settings.py
¦   +-- extractors/
¦   +-- excel/
¦   +-- domain/
¦   +-- core/
+-- api.py
+-- main.py
+-- requirements.txt
+-- README.md
+-- LICENSE
+-- .gitignore
```

## API Endpoints

- `GET /health`
- `POST /process`
- `POST /process-upload`

### `POST /process`

Processes PDFs from a local folder path.

Request body:

```json
{
  "input_dir": "input",
  "output_dir": "output",
  "log_file": "gst_processor.log"
}
```

### `POST /process-upload`

Uploads a ZIP containing PDFs (with or without nested folders) and returns generated workbooks as ZIP.

Form-data:

- `file`: `<your_zip_file>.zip`

## How to Install

```bash
python -m venv .venv
# Windows
.\\.venv\\Scripts\\activate
# Linux/macOS
# source .venv/bin/activate

pip install -r requirements.txt
```

## How to Run

### API Server

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Swagger:

- `http://localhost:8000/docs`

### CLI Batch Run

```bash
python main.py --input input --output output --log gst_processor.log
```

## Example Request

### cURL (ZIP upload)

```bash
curl -X POST "http://localhost:8000/process-upload" \
  -H "accept: application/zip" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@gst_returns.zip"
```

## Example Response

```json
{
  "message": "Binary ZIP stream",
  "content_type": "application/zip",
  "filename": "gst_outputs.zip"
}
```

ZIP contains:

- `GSTR1_2025-26.xlsx`
- `GSTR3B_2025-26.xlsx`
- `summary.json`

## Environment Variables

- `APP_TITLE`
- `APP_VERSION`
- `DEFAULT_INPUT_DIR`
- `DEFAULT_OUTPUT_DIR`
- `DEFAULT_LOG_FILE`
- `UPLOAD_MAX_ARCHIVE_BYTES`
- `UPLOAD_MAX_ARCHIVE_ENTRIES`

## Future Improvements

- Async background job queue (Celery/RQ)
- Persistent job tracking + status endpoint
- Authentication and role-based access
- Cloud object storage integration (S3/Azure Blob)
- OCR fallback for scanned PDFs
- Unit/integration test suite with CI pipeline

