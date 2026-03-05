# GSTR-3B Structure-Preserving PDF Extractor

## Overview

This is a **production-grade GSTR-3B PDF to Excel extractor** that preserves the **exact PDF structure** using PyMuPDF (fitz) for block-based extraction with layout preservation.

## Key Features

✅ **Preserves Exact PDF Layout**
- Uses PyMuPDF (fitz) block-based extraction
- Maintains reading order via y-coordinate sorting
- Prevents duplicates across pages

✅ **Section Detection**
- Regex-based section header detection (3.1, 3.1.1, 5, etc.)
- Hierarchical section detection

✅ **Automatic Excel Formatting**
- Bold section headers
- Merged cells for titles
- Auto column width
- Table borders around all cells
- One Excel sheet per month

✅ **Production Features**
- FastAPI backend with async file processing
- Background job tracking with progress monitoring
- File validation and error handling
- Batch PDF processing

## Architecture

```
gstr3b_structure_extractor.py
├── Block (dataclass)              # Text block with layout info
├── Section (dataclass)             # Section with content lines
├── extract_blocks_from_page()      # PyMuPDF extraction
├── sort_blocks_by_position()       # Sort by Y coordinate
├── is_section_header()             # Regex detection
├── GSTR3BExtractor (class)        # Main extraction logic
└── create_excel_workbook()         # Excel formatting

app_structure_preserving.py
├── FastAPI app                     # Web server
├── File upload endpoint            # /upload/gstr3b-structure
├── Job tracking                    # Background tasks
└── Download endpoint               # /download/gstr3b-structure
```

## Installation

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

**Note:** `requirements.txt` must include:
```
PyMuPDF>=1.23.8
fastapi>=0.115.0
uvicorn[standard]>=0.30.0
openpyxl>=3.1.5
pandas>=2.2.2
```

### 2. Verify PyMuPDF Installation

```bash
python -c "import fitz; print(f'PyMuPDF version: {fitz.version}')"
```

## Usage

### Option 1: FastAPI Web Server

#### Start the Server

```bash
# Install packages first
pip install -r requirements.txt

# Run uvicorn
uvicorn app_structure_preserving:app --reload --host 0.0.0.0 --port 8000
```

Then open: `http://127.0.0.1:8000`

**Endpoints:**
- `POST /upload/gstr3b-structure` - Upload PDF(s) for extraction
- `GET /status/{job_id}` - Check job status and progress
- `GET /download/gstr3b-structure` - Download processed Excel
- `GET /health` - Health check

#### API Example (curl)

```bash
# Upload GSTR-3B PDFs
curl -X POST \
  -F "files=@sample_gstr3b.pdf" \
  http://127.0.0.1:8000/upload/gstr3b-structure

# Returns: {"job_id": "abc123def456"}

# Check status
curl http://127.0.0.1:8000/status/abc123def456

# Download when completed
curl -o output.xlsx http://127.0.0.1:8000/download/gstr3b-structure
```

### Option 2: Python Script

#### Direct Extraction

```python
from pathlib import Path
from gstr3b_structure_extractor import GSTR3BExtractor, create_excel_workbook

# Extract from PDF
pdf_path = Path("GSTR-3B/sample.pdf")
extractor = GSTR3BExtractor()
result = extractor.extract_from_pdf(pdf_path)

print(f"Month: {extractor.month}")
print(f"Sections found: {len(extractor.sections)}")
print(f"Blocks processed: {result['block_count']}")

# Generate Excel
month_map = {extractor.month: extractor}
create_excel_workbook(month_map, Path("output.xlsx"))
```

#### Test Script

```bash
python test_gstr3b_structure.py "Report GSTR-1 and 3B/GSTR-3B/sample.pdf"
```

Output:
```
================================================================================
GSTR-3B Structure-Preserving Extraction Test
================================================================================

PDF File: Report GSTR-1 and 3B/GSTR-3B/sample.pdf
File Size: 1.23 MB

================================================================================
EXTRACTION PROCESS
================================================================================

1. Extracting blocks using PyMuPDF (fitz)...
   ✓ Blocks extracted: 456
   ✓ Month detected: Apr-2025

2. Processing blocks into sections...
   ✓ Sections found: 12
      1. [3.1] Details of Outward supplies
         └─ 8 content line(s)
      2. [3.1.1] Details of supplies notified
         └─ 5 content line(s)
      ...

3. Converting to DataFrame...
   ✓ DataFrame created: 142 rows

4. Creating Excel workbook...
   ✓ Excel file created: outputs/GSTR3B_Structure_Apr_2025.xlsx
```

## Excel Output Format

### Example Structure

The resulting Excel file maintains the exact PDF hierarchy:

| Type    | Number | Content                          | Description |
|---------|--------|----------------------------------|-------------|
| HEADER  | 3      | 3 Details of Outward supplies   |             |
| CONTENT |        | Supplies are taxable...          |             |
| CONTENT |        | (a) Taxable supplies             |             |
| HEADER  | 3.1    | 3.1 Sub-section                 |             |
| CONTENT |        | Details of sub-section...        |             |
| HEADER  | 3.1.1  | 3.1.1 Supplies Notified         |             |
| CONTENT |        | Notified supplies details...     |             |

### Formatting

- **Headers:** Bold, 11pt, light gray background
- **Borders:** Thin borders on all cells
- **Column Width:**
  - Type: 120px
  - Number: 100px
  - Content: 500px
  - Description: 300px
- **Text Wrapping:** Enabled for overflow text

## API Response Format

### Upload Response
```json
{
  "job_id": "a1b2c3d4e5f6",
  "message": "Upload accepted. Structure extraction started."
}
```

### Job Status Response
```json
{
  "job_id": "a1b2c3d4e5f6",
  "status": "processing",
  "progress": 60,
  "message": "Extracting Structure",
  "processed_files": 0,
  "summary": []
}
```

### Completed Response
```json
{
  "job_id": "a1b2c3d4e5f6",
  "status": "completed",
  "progress": 100,
  "message": "Structure Extraction Completed",
  "processed_files": 1,
  "summary": [
    {
      "file_name": "sample_gstr3b.pdf",
      "gst_type": "GSTR-3B",
      "month": "Apr-2025",
      "sections_extracted": 12,
      "status": "Success",
      "message": "Extracted 12 sections"
    }
  ],
  "download": "/download/gstr3b-structure"
}
```

## Section Header Detection

The extractor detects section headers using this regex pattern:

```regex
^\d+(\.\d+)*\s+
```

**Valid Patterns:**
- `3` - Main section
- `3.1` - Subsection
- `3.1.1` - Sub-subsection
- `4`, `5`, `5.1`, `6.1` - All valid

**Example Detection:**
```
Text: "3.1 Details of Outward supplies"
Match: "3.1"
Header: YES
```

## Excluded Items

These items are automatically skipped:

- Verification sections
- Authorized Signatory blocks
- IP Address fields
- GSTIN information
- Financial Year statements
- Digital Signature data
- Declaration blocks

## Error Handling

### Input Validation
```python
try:
    extractor = GSTR3BExtractor()
    result = extractor.extract_from_pdf(pdf_path)
except FileNotFoundError:
    print("PDF file not found")
except Exception as e:
    print(f"Extraction error: {e}")
```

### Common Issues

**Issue:** `ModuleNotFoundError: No module named 'fitz'`
```bash
# Solution:
pip install --upgrade PyMuPDF
```

**Issue:** PDF has no extractable text
```
This typically means the PDF is scanned/image-based.
PyMuPDF requires text-based PDFs.
```

**Issue:** Excel file too large
```
Limit PDF sizes to <10 MB for optimal performance
```

## Performance

| PDF Size | Processing Time | Output Size |
|----------|-----------------|-------------|
| < 500 KB | < 1 second      | < 100 KB    |
| 1-2 MB   | 2-5 seconds     | 100-300 KB  |
| 5-10 MB  | 5-15 seconds    | 300-500 KB  |

## Development

### Project Structure
```
.
├── app_structure_preserving.py    # FastAPI app
├── gstr3b_structure_extractor.py  # Core extraction logic
├── test_gstr3b_structure.py       # Test script
├── requirements.txt               # Python dependencies
├── templates/
│   └── dashboard_structure_preserving.html
├── static/
│   └── script_structure_preserving.js
└── outputs/                       # Generated Excel files
```

### Key Classes

**Block**
- Represents a text block from PDF with position info
- Attributes: text, x0, y0, x1, y1, block_type

**Section**
- Represents a section in GSTR-3B
- Attributes: header, header_number, content_lines, blocks

**GSTR3BExtractor**
- Main extraction engine
- Methods: extract_from_pdf(), to_dataframe()

## Advanced Usage

### Batch Processing

```python
from pathlib import Path
from gstr3b_structure_extractor import GSTR3BExtractor, create_excel_workbook

pdf_dir = Path("Report GSTR-1 and 3B/GSTR-3B")
month_map = {}

for pdf_file in pdf_dir.glob("*.pdf"):
    extractor = GSTR3BExtractor()
    extractor.extract_from_pdf(pdf_file)
    month_map[extractor.month] = extractor

create_excel_workbook(month_map, Path("batch_output.xlsx"))
```

### Custom Filtering

```python
from gstr3b_structure_extractor import is_excluded_item, is_section_header

# Skip custom items
for block in blocks:
    if is_excluded_item(block.text):
        print(f"Skipping: {block.text}")
        continue
    
    is_header, number = is_section_header(block.text)
    if is_header:
        print(f"Found section: {number}")
```

## Troubleshooting

### Debug Mode

```python
import logging
logging.basicConfig(level=logging.DEBUG)

from gstr3b_structure_extractor import GSTR3BExtractor

extractor = GSTR3BExtractor()
result = extractor.extract_from_pdf(pdf_path)
```

### Verify PDF Content

```bash
python -c "
import fitz
pdf = fitz.open('sample.pdf')
print('Pages:', len(pdf))
print('First page text:', pdf[0].get_text()[:200])
"
```

## Contributing

Issues and improvements are welcome. Please ensure:
1. Code follows PEP 8
2. All functions have docstrings
3. Changes are tested with `test_gstr3b_structure.py`

## License

Proprietary - GST Extraction System

## Support

For issues or questions:
1. Check the troubleshooting section
2. Review FastAPI logs: `--log-level debug`
3. Use test script to isolate issues: `python test_gstr3b_structure.py <pdf>`

---

**Version:** 4.0.0 (Structure-Preserving)
**Last Updated:** 2026-02-28
**Technology:** PyMuPDF, FastAPI, openpyxl, pandas
