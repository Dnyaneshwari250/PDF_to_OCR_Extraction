# 🚀 GSTR-3B Extractor - Quick Reference Card

## ⚡ 5-Second Setup

```bash
pip install -r requirements.txt
python test_gstr3b_structure.py "sample.pdf"
```

## 🚀 30-Second Server Start

```bash
uvicorn app_structure_preserving:app --reload
# Open: http://127.0.0.1:8000
```

---

## 📖 Essential Files

| Need | Go To |
|------|-------|
| Get started fast | [QUICKSTART.md](QUICKSTART.md) |
| Run the app | `uvicorn app_structure_preserving:app --reload` |
| See examples | `python examples.py 1` |
| Test it | `python test_gstr3b_structure.py sample.pdf` |
| Understand design | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Full docs | [README_STRUCTURE_PRESERVING.md](README_STRUCTURE_PRESERVING.md) |
| Deploy | [DEPLOYMENT.md](DEPLOYMENT.md) |

---

## 💻 Command Reference

```bash
# Install packages
pip install -r requirements.txt

# Run web server
uvicorn app_structure_preserving:app --reload

# Test single PDF
python test_gstr3b_structure.py "Report GSTR-1 and 3B/GSTR-3B/sample.pdf"

# Run code examples
python examples.py 1        # Basic extraction
python examples.py 2        # Batch processing
python examples.py 10       # Full pipeline

# Use Python directly
python -c "from gstr3b_structure_extractor import GSTR3BExtractor; e = GSTR3BExtractor(); e.extract_from_pdf('sample.pdf')"
```

---

## 🌐 API Quick Reference

```bash
# Upload PDF
curl -X POST -F "files=@gstr3b.pdf" http://127.0.0.1:8000/upload/gstr3b-structure

# Check status (returns job_id from above)
curl http://127.0.0.1:8000/status/YOUR_JOB_ID

# Download when completed
curl -o result.xlsx http://127.0.0.1:8000/download/gstr3b-structure

# Health check
curl http://127.0.0.1:8000/health
```

---

## 🔧 Python Quick Usage

```python
from pathlib import Path
from gstr3b_structure_extractor import GSTR3BExtractor, create_excel_workbook

# Extract
extractor = GSTR3BExtractor()
result = extractor.extract_from_pdf(Path("gstr3b.pdf"))

# Get data
print(f"Month: {extractor.month}")
print(f"Sections: {len(extractor.sections)}")

# Get DataFrame
df = extractor.to_dataframe()

# Generate Excel
month_map = {extractor.month: extractor}
create_excel_workbook(month_map, Path("output.xlsx"))
```

---

## 🔍 Key Features

✅ PyMuPDF block-based extraction (preserves layout)
✅ Regex section header detection (3.1, 3.1.1, etc.)
✅ Y-coordinate sorting (maintains reading order)
✅ Duplicate prevention (no repeated sections)
✅ Professional Excel formatting (bold, borders, widths)
✅ FastAPI web server (async, job tracking)
✅ Background processing (progress monitoring)

---

## 📁 Important Files

**Code:**
- `gstr3b_structure_extractor.py` - Extraction engine
- `app_structure_preserving.py` - Web server
- `config.py` - Configuration
- `test_gstr3b_structure.py` - Tests/CLI
- `examples.py` - Code examples

**Docs:**
- `QUICKSTART.md` - Start here!
- `README_STRUCTURE_PRESERVING.md` - Full reference
- `ARCHITECTURE.md` - System design
- `DEPLOYMENT.md` - Production setup
- `FILE_GUIDE.md` - File index

---

## ⚠️ Troubleshooting

| Issue | Fix |
|-------|-----|
| `ModuleNotFoundError: No module named 'fitz'` | `pip install --upgrade PyMuPDF` |
| `Port 8000 in use` | Use `--port 8001` |
| `No module named 'app_structure_preserving'` | Run from project directory |
| PDF has no text extracted | PDF is image-based (scanned) |
| Excel generation fails | Check `outputs/` directory exists |

---

## 🎯 Configuration (config.py)

```python
# Regex for section headers
SECTION_HEADER_PATTERN = r"^(\d+(?:\.\d+)*)\s+"

# Skip these items
EXCLUDED_PATTERNS = [r"verification", r"signature", ...]

# Excel formatting
HEADER_ROW_FORMAT = {
    "bold": True,
    "background_color": "D3D3D3",
}

# Performance
PARALLEL_WORKERS = 4
```

---

## 📊 What You Get

**Input:** GSTR-3B PDF files
↓
**Processing:** PyMuPDF extraction → Section detection → DataFrame → Excel format
↓
**Output:** Excel file with exact PDF structure preserved

---

## 🎓 Examples Cheat Sheet

```bash
python examples.py 1    # Basic extraction → Excel
python examples.py 2    # Batch process multiple PDFs
python examples.py 3    # Analyze sections
python examples.py 4    # DataFrame analysis
python examples.py 5    # Custom filtering
python examples.py 6    # Use API (requests)
python examples.py 7    # Error handling
python examples.py 8    # Block analysis
python examples.py 9    # Month detection
python examples.py 10   # Full pipeline
```

---

## 🚀 Quick Start Checklist

- [ ] Read [QUICKSTART.md](QUICKSTART.md) (2 min)
- [ ] Run `pip install -r requirements.txt` (1 min)
- [ ] Run `python test_gstr3b_structure.py "sample.pdf"` (2 sec)
- [ ] Run `uvicorn app_structure_preserving:app --reload` (2 sec)
- [ ] Open http://127.0.0.1:8000 (1 sec)
- [ ] Upload PDF and download Excel (10 sec)

**Total time: ~6 minutes**

---

## 📈 Performance

| PDF Size | Time | Output Size |
|----------|------|-------------|
| < 500 KB | < 1s | < 100 KB |
| 1-2 MB | 2-5s | 100-300 KB |
| 5-10 MB | 5-15s | 300-500 KB |

---

## 🔐 Security

- ✅ File type validation
- ✅ Empty file rejection
- ✅ Error handling
- ✅ Temp file cleanup
- ✅ Input sanitization

---

## 🌐 Endpoints

```
POST   /upload/gstr3b-structure   Upload GSTR-3B PDFs
GET    /status/{job_id}           Check progress
GET    /download/gstr3b-structure Download Excel
GET    /health                    Health check
```

---

## 📞 Support

**Most common issue:** `pip install` fails
**Solution:** `pip install --upgrade -r requirements.txt`

**Complete troubleshooting:** [DEPLOYMENT.md](DEPLOYMENT.md)

---

## 📝 Excel Output Structure

```
┌─────────┬─────────┬────────────────────┬──────────┐
│ Type    │ Number  │ Content            │ Descr.   │
├─────────┼─────────┼────────────────────┼──────────┤
│ HEADER  │ 3       │ 3 Supplies...     │          │
│ CONTENT │         │ (a) Taxable...    │          │
│ CONTENT │         │ (b) Non-taxable...│          │
│ HEADER  │ 3.1     │ 3.1 Details...    │          │
│ SPACING │         │                    │          │
└─────────┴─────────┴────────────────────┴──────────┘
```

- **Type:** HEADER, CONTENT, or SPACING
- **Number:** Section number (3.1, 3.1.1, etc.)
- **Content:** Main text from PDF
- **Description:** Additional info

---

## 🎯 Technology Stack

- **PDF Extraction:** PyMuPDF (fitz) 1.23.8+
- **Web Framework:** FastAPI 0.115.0+
- **Server:** Uvicorn 0.30.0+
- **Excel:** openpyxl 3.1.5+
- **Data:** pandas 2.2.2+
- **Python:** 3.8+

---

## 🔄 Feature Highlights

### Block-Based Extraction
```python
blocks = page.get_text("blocks")  # Preserves layout
sorted_blocks = sort_by_y_coordinate(blocks)  # Reading order
```

### Section Detection
```python
header_match = regex.match(r"^\d+(\.\d+)*\s+", text)
section_number = header_match.group(1)  # e.g., "3.1"
```

### Duplicate Prevention
```python
if section_number not in processed_headers:
    add_section(section)
    processed_headers.add(section_number)
```

### Professional Formatting
```python
cell.font = Font(bold=True)
cell.fill = PatternFill(color="D3D3D3")
cell.border = Border(all_sides)
```

---

## 📚 Documentation Map

```
START HERE → QUICKSTART.md
    ↓
More details → README_STRUCTURE_PRESERVING.md
    ↓
Architecture → ARCHITECTURE.md
    ↓
Production → DEPLOYMENT.md
    ↓
Reference → FILE_GUIDE.md
```

---

## ✨ You're Ready!

Everything is set up and documented. Start with:

```bash
pip install -r requirements.txt
uvicorn app_structure_preserving:app --reload
```

Then open: **http://127.0.0.1:8000**

**Happy extracting!** 🎉
