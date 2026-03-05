# GSTR-3B Structure-Preserving Extractor - QUICK START

## 🚀 Get Started in 5 Minutes

### Step 1: Install Requirements (2 min)
```bash
pip install -r requirements.txt
```

Verify PyMuPDF installation:
```bash
python -c "import fitz; print(f'✓ PyMuPDF {fitz.version}')"
```

### Step 2: Run FastAPI Server (1 min)
```bash
uvicorn app_structure_preserving:app --reload
```

Expected output:
```
INFO:     Uvicorn running on http://127.0.0.1:8000
INFO:     Started reloader process
```

### Step 3: Open Web Dashboard (1 min)
Open your browser: **http://127.0.0.1:8000**

### Step 4: Upload GSTR-3B PDF (1 min)
1. Click "Select Files" or drag-drop PDF
2. Click "Start Extraction"
3. Monitor progress bar
4. Download Excel when complete

---

## 💻 Command Line Test

If you have a GSTR-3B PDF file:

```bash
python test_gstr3b_structure.py "path/to/gstr3b.pdf"
```

Output:
```
================================================================================
GSTR-3B Structure-Preserving Extraction Test
================================================================================

PDF File: path/to/gstr3b.pdf
File Size: 1.50 MB

================================================================================
EXTRACTION PROCESS
================================================================================

1. Extracting blocks using PyMuPDF (fitz)...
   ✓ Blocks extracted: 523
   ✓ Month detected: Apr-2025

2. Processing blocks into sections...
   ✓ Sections found: 15
      1. [3] Details of Outward supplies
         └─ 12 content line(s)
      2. [3.1] Details of supplies notified
         └─ 8 content line(s)
      ...

3. Converting to DataFrame...
   ✓ DataFrame created: 180 rows

4. Creating Excel workbook...
   ✓ Excel file created: outputs/GSTR3B_Structure_Apr_2025.xlsx
   ✓ File size: 245.3 KB

================================================================================
EXTRACTION COMPLETE
================================================================================

✓ Output Excel file: outputs/GSTR3B_Structure_Apr_2025.xlsx
✓ Total sections: 15
✓ Total blocks: 523
✓ Month: Apr-2025
```

---

## 🎯 What's Extracted

Your Excel file will contain:

✅ **Exact PDF Structure Preserved**
- Section headers (3, 3.1, 3.1.1, etc.)
- All content in reading order
- Subsections properly hierarchized

✅ **Professional Formatting**
- Bold section headers
- Auto-sized columns
- Cell borders
- Text wrapping
- One sheet per month

✅ **No Data Loss**
- Every text block captured
- Layout preserved
- Duplicates removed
- Format validated

---

## 📋 API Quick Reference

### Upload PDF
```bash
curl -X POST \
  -F "files=@gstr3b.pdf" \
  http://127.0.0.1:8000/upload/gstr3b-structure
```

Response:
```json
{
  "job_id": "abc123def456",
  "message": "Upload accepted. Structure extraction started."
}
```

### Check Progress
```bash
curl http://127.0.0.1:8000/status/abc123def456
```

Response:
```json
{
  "job_id": "abc123def456",
  "status": "processing",
  "progress": 75,
  "message": "Creating Excel Workbook"
}
```

### Download Excel
```bash
curl -o gstr3b_output.xlsx http://127.0.0.1:8000/download/gstr3b-structure
```

---

## 🔧 Troubleshooting

### Issue: "ModuleNotFoundError: No module named 'fitz'"
```bash
pip install --upgrade PyMuPDF
```

### Issue: "Cannot import app_structure_preserving"
Make sure you're in the correct directory:
```bash
cd "c:\Users\HP\Desktop\pdf extraction"
uvicorn app_structure_preserving:app --reload
```

### Issue: Port 8000 already in use
Use a different port:
```bash
uvicorn app_structure_preserving:app --reload --port 8001
```

### Issue: PDF has no text extracted
Your PDF might be image-based (scanned). PyMuPDF requires text-based PDFs.

---

## 📝 Python Script Usage

```python
from pathlib import Path
from gstr3b_structure_extractor import GSTR3BExtractor, create_excel_workbook

# Extract from PDF
pdf_path = Path("gstr3b.pdf")
extractor = GSTR3BExtractor()
result = extractor.extract_from_pdf(pdf_path)

# Get statistics
print(f"Month: {extractor.month}")
print(f"Sections: {len(extractor.sections)}")
print(f"Blocks: {result['block_count']}")

# Get DataFrame for analysis
df = extractor.to_dataframe()
print(df.head(10))

# Generate Excel
month_map = {extractor.month: extractor}
create_excel_workbook(month_map, Path("output.xlsx"))
```

---

## 📊 Performance

- **Small PDF (< 1 MB):** < 2 seconds
- **Medium PDF (1-5 MB):** 2-10 seconds
- **Large PDF (5-10 MB):** 10-30 seconds

---

## 🎓 Features Explained

### PyMuPDF Block Extraction
Uses `page.get_text("blocks")` to extract text with position info (x, y coordinates), preserving layout.

### Section Detection
Regex pattern `^\d+(\.\d+)*` detects headers like:
- `3` → Main section
- `3.1` → Subsection
- `3.1.1` → Sub-subsection

### Duplicate Prevention
Tracks processed section numbers to prevent re-processing same sections across multiple pages.

### Excel Formatting
Uses openpyxl to apply:
- Bold fonts to headers
- Gray background to header rows
- Borders around all cells
- Auto-width columns
- Text wrapping

---

## 📚 Full Documentation

See [README_STRUCTURE_PRESERVING.md](README_STRUCTURE_PRESERVING.md) for complete documentation.

---

**Questions?** Check the troubleshooting section or review the test output.

**Ready to extract!** 🚀
