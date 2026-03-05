# GSTR-3B Extractor - Installation & Deployment Guide

## Complete Setup Instructions

### Prerequisites

- **Python:** 3.8+
- **OS:** Windows, macOS, or Linux
- **Disk Space:** 500 MB minimum
- **RAM:** 2 GB minimum

### Step 1: Verify Python Installation

```bash
python --version
```

Expected: `Python 3.8.0` or higher.

### Step 2: Install Dependencies

Navigate to your project directory:

```bash
cd "c:\Users\HP\Desktop\pdf extraction"
```

Install all required packages:

```bash
pip install -r requirements.txt
```

**Note:** This will install:
- **PyMuPDF 1.23.8+** - For PDF text extraction with layout preservation
- **FastAPI 0.115.0+** - Web framework
- **Uvicorn 0.30.0+** - ASGI server
- **openpyxl 3.1.5+** - Excel file generation
- **pandas 2.2.2+** - Data manipulation

### Step 3: Verify Installation

```bash
python -c "import fitz, fastapi, openpyxl; print('✓ All packages installed')"
```

### Step 4: Run the Application

#### Option A: FastAPI Web Server

```bash
uvicorn app_structure_preserving:app --reload --host 0.0.0.0 --port 8000
```

Expected output:
```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Started reloader process
```

Then open: **http://127.0.0.1:8000**

#### Option B: Test Script

```bash
python test_gstr3b_structure.py "Report GSTR-1 and 3B/GSTR-3B/sample.pdf"
```

#### Option C: Python Script

```bash
python examples.py 1
```

---

## Production Deployment

### Using Gunicorn (Recommended)

Install gunicorn:
```bash
pip install gunicorn
```

Run with multiple workers:
```bash
gunicorn app_structure_preserving:app --workers 4 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

### Using Docker

Create `Dockerfile`:
```dockerfile
FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["uvicorn", "app_structure_preserving:app", "--host", "0.0.0.0", "--port", "8000"]
```

Build and run:
```bash
docker build -t gstr-extractor .
docker run -p 8000:8000 gstr-extractor
```

### Using Systemd (Linux)

Create `/etc/systemd/system/gstr-extractor.service`:
```ini
[Unit]
Description=GSTR-3B Extractor
After=network.target

[Service]
Type=notify
User=www-data
WorkingDirectory=/opt/gstr-extractor
ExecStart=/usr/bin/python3 -m uvicorn app_structure_preserving:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable gstr-extractor
sudo systemctl start gstr-extractor
```

---

## Project Structure

```
.
├── app_structure_preserving.py      # FastAPI application
├── gstr3b_structure_extractor.py    # Core extraction engine
├── config.py                        # Configuration settings
├── test_gstr3b_structure.py        # Unit tests and CLI tool
├── examples.py                      # Usage examples
├── requirements.txt                 # Python dependencies
├── QUICKSTART.md                   # Quick start guide
├── README_STRUCTURE_PRESERVING.md  # Full documentation
├── DEPLOYMENT.md                   # This file
├── templates/
│   └── dashboard_structure_preserving.html  # Web UI
├── static/
│   └── script_structure_preserving.js       # Frontend JS
├── outputs/                        # Generated Excel files
├── uploads/                        # Uploaded PDFs
└── tests/
    └── test_pdf_parser.py         # Existing tests
```

---

## Configuration

Edit `config.py` to customize:

### Exclude Additional Items
```python
EXCLUDED_PATTERNS = [
    r"verification",
    r"your custom pattern",
]
```

### Excel Formatting
```python
HEADER_ROW_FORMAT = {
    "bold": True,
    "background_color": "D3D3D3",
}
```

### Performance
```python
PARALLEL_WORKERS = 4
MAX_BLOCKS_PER_PAGE = 1000
```

---

## Troubleshooting

### Common Issues & Solutions

#### 1. ModuleNotFoundError: No module named 'fitz'

**Problem:** PyMuPDF not installed.

**Solution:**
```bash
pip install --upgrade PyMuPDF
```

#### 2. Port 8000 already in use

**Problem:** Another application is using port 8000.

**Solution:**
```bash
# Use different port
uvicorn app_structure_preserving:app --port 8001

# Or kill process on port 8000
# Windows:
netstat -ano | findstr :8000
taskkill /PID <PID> /F

# Linux/Mac:
lsof -i :8000
kill -9 <PID>
```

#### 3. ModuleNotFoundError: No module named 'app_structure_preserving'

**Problem:** Running from wrong directory.

**Solution:** Ensure you're in the correct directory:
```bash
cd "c:\Users\HP\Desktop\pdf extraction"
```

#### 4. PDF extraction returns empty

**Problem:** PDF is image-based (scanned).

**Solution:** PyMuPDF requires text-based PDFs. Use OCR if needed:
```bash
python run_ocr.py input.pdf
```

#### 5. Excel file generation fails

**Problem:** openpyxl not installed or file permissions.

**Solution:**
```bash
pip install --upgrade openpyxl
# Ensure outputs/ directory is writable
```

### Debug Mode

Enable verbose logging:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

Or run with debug output:
```bash
python -u test_gstr3b_structure.py "sample.pdf"
```

---

## Performance Tuning

### For Large PDFs

```python
# config.py
PARALLEL_WORKERS = 8
MAX_BLOCKS_PER_PAGE = 2000
```

### Memory Optimization

```bash
# Run with memory limit
uvicorn app_structure_preserving:app --port 8000 --workers 2
```

### Caching

Enable response caching in FastAPI:
```python
from fastapi_cache2 import FastAPICache2

FastAPICache2.init(InMemoryBackend())
```

---

## Monitoring & Logging

### Application Logs

```bash
# Verbose logging
uvicorn app_structure_preserving:app --log-level debug

# Save to file
uvicorn app_structure_preserving:app 2>&1 | tee server.log
```

### System Monitoring

Monitor resource usage:
```bash
# Windows
tasklist /FI "IMAGENAME eq python.exe"
wmic process where name="python.exe" get ProcessId, WorkingSetSize

# Linux/Mac
ps aux | grep uvicorn
```

---

## Backup & Recovery

### Backup Configuration

```bash
# Backup important files
cp config.py config.py.backup
cp gstr3b_structure_extractor.py gstr3b_structure_extractor.py.backup
```

### Recovery

```bash
cp config.py.backup config.py
cp gstr3b_structure_extractor.py.backup gstr3b_structure_extractor.py
```

---

## Security Considerations

### File Upload Security

The application validates:
- File extension (only .pdf)
- File is not empty
- MIME type verification

### Additional Security Measures

1. **Input Validation:**
```python
# Already implemented in app_structure_preserving.py
if not file_name.lower().endswith(".pdf"):
    raise ValueError("Invalid file type")
```

2. **File Size Limits:**
```python
# In app_structure_preserving.py
MAX_PDF_SIZE = 50  # MB
if len(content) > MAX_PDF_SIZE * 1024 * 1024:
    raise ValueError("File too large")
```

3. **Virus Scanning (Optional):**
```bash
pip install pyclamav
# Integrate into upload handler
```

---

## API Documentation

When running, visit: **http://127.0.0.1:8000/docs**

This provides interactive API documentation (Swagger UI).

---

## Maintenance

### Regular Tasks

```bash
# Clear old uploads (>30 days)
find uploads/ -mtime +30 -delete

# Clear old outputs (>7 days)
find outputs/ -mtime +7 -delete

# Backup databases/logs
tar -czf backup_$(date +%Y%m%d).tar.gz uploads/ outputs/
```

### Update Dependencies

```bash
# Check for updates
pip list --outdated

# Update all packages
pip install --upgrade -r requirements.txt
```

---

## Support & Troubleshooting

1. Check logs: `tail -f server.log`
2. Test with sample: `python test_gstr3b_structure.py sample.pdf`
3. Review: `README_STRUCTURE_PRESERVING.md`
4. Framework help: Visit [FastAPI Docs](https://fastapi.tiangolo.com/)

---

## Version Information

- **Application Version:** 4.0.0 (Structure-Preserving)
- **Python Required:** 3.8+
- **PyMuPDF:** 1.23.8+
- **FastAPI:** 0.115.0+
- **Last Updated:** 2026-02-28

---

### Quick Start Commands

```bash
# Install
pip install -r requirements.txt

# Run server
uvicorn app_structure_preserving:app --reload

# Test
python test_gstr3b_structure.py "sample.pdf"

# Examples
python examples.py 1
```

---

**For full documentation, see:** [README_STRUCTURE_PRESERVING.md](README_STRUCTURE_PRESERVING.md)
