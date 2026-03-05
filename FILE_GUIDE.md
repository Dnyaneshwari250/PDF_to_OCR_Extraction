# 📚 GSTR-3B Extractor - Complete File Guide

## Quick Navigation

### 🚀 Start Here
1. **[QUICKSTART.md](QUICKSTART.md)** - Get running in 5 minutes
2. **[DEPLOYEMNT.md](DEPLOYMENT.md)** - Full setup and deployment
3. **[README_STRUCTURE_PRESERVING.md](README_STRUCTURE_PRESERVING.md)** - Complete documentation

### 🎓 Learn
- **[ARCHITECTURE.md](ARCHITECTURE.md)** - System design and data flow diagrams
- **[examples.py](examples.py)** - 10 working code examples
- **[test_gstr3b_structure.py](test_gstr3b_structure.py)** - Test and validation

### 🔧 Configure & Customize
- **[config.py](config.py)** - All configuration options
- **[gstr3b_structure_extractor.py](gstr3b_structure_extractor.py)** - Core engine (read source)

---

## 📁 All Files Reference

### Core Application Files

#### **gstr3b_structure_extractor.py** (Production Code)
**Purpose:** Main extraction engine using PyMuPDF

**What it does:**
- Extracts PDF blocks using PyMuPDF (fitz)
- Sorts blocks by position to maintain reading order
- Detects section headers with regex
- Groups content into hierarchical sections
- Prevents duplicate sections across pages
- Converts to pandas DataFrame
- Generates formatted Excel files

**Key Classes:**
- `Block` - Text block with position info
- `Section` - Section with header and content
- `GSTR3BExtractor` - Main extraction engine

**Key Functions:**
- `extract_blocks_from_page()` - PyMuPDF extraction
- `sort_blocks_by_position()` - Y-coordinate sorting
- `is_section_header()` - Regex header detection
- `create_excel_workbook()` - Excel generation

**Usage:**
```python
from gstr3b_structure_extractor import GSTR3BExtractor

extractor = GSTR3BExtractor()
extractor.extract_from_pdf("sample.pdf")
df = extractor.to_dataframe()
```

---

#### **app_structure_preserving.py** (Web Application)
**Purpose:** FastAPI web server with file upload and job tracking

**What it does:**
- Provides REST API endpoints
- Handles file uploads
- Validates GSTR-3B documents
- Manages background extraction jobs
- Tracks progress and return results
- Serves web dashboard

**Key Endpoints:**
- `POST /upload/gstr3b-structure` - Upload PDFs
- `GET /status/{job_id}` - Check job progress
- `GET /download/gstr3b-structure` - Download Excel
- `GET /health` - Health check

**Key Functions:**
- `_save_uploaded_files()` - File handling
- `_run_structure_extraction_job()` - Background processing
- `_create_structure_job()` - Job creation

**Usage:**
```bash
uvicorn app_structure_preserving:app --reload
# Open http://127.0.0.1:8000
```

---

#### **config.py** (Configuration)
**Purpose:** Customizable settings for extraction

**What it contains:**
- Section header regex pattern
- Excluded item patterns
- Excel formatting options
- Column width configuration
- Performance tuning settings
- Month detection patterns

**Key Configuration Options:**
```python
SECTION_HEADER_PATTERN      # Regex for headers
EXCLUDED_PATTERNS           # Items to skip
EXCEL_COLUMNS              # Column sizes
HEADER_ROW_FORMAT          # Header formatting
PARALLEL_WORKERS           # For batch mode
```

**Usage:**
```python
from config import (
    SECTION_HEADER_PATTERN,
    EXCLUDED_PATTERNS,
    HEADER_ROW_FORMAT,
)
```

---

### Testing & Utilities

#### **test_gstr3b_structure.py** (Testing)
**Purpose:** CLI test tool and unit testing

**What it does:**
- Tests PDF extraction end-to-end
- Demonstrates extraction process
- Shows statistics and results
- Validates Excel generation
- Can be used for CLI testing

**Usage:**
```bash
# Test single PDF
python test_gstr3b_structure.py "path/to/gstr3b.pdf"

# Output includes:
# - Blocks extracted
# - Sections found
# - Month detected
# - Excel file generated
```

---

#### **examples.py** (Code Examples)
**Purpose:** 10 working examples showing different usage patterns

**Examples Included:**
1. Basic extraction and Excel generation
2. Batch processing multiple PDFs
3. Section analysis and filtering
4. DataFrame analysis and statistics
5. Custom section filtering
6. FastAPI usage (requests library)
7. Error handling patterns
8. Detailed block analysis
9. Month detection
10. Full pipeline (extract → analyze → format → save)

**Usage:**
```bash
python examples.py 1        # Run example 1
python examples.py 2        # Run example 2
python examples.py 10       # Full pipeline
```

---

### Documentation Files

#### **QUICKSTART.md** (Quick Start Guide)
**Purpose:** Get running in 5 minutes

**Covers:**
- Prerequisites and installation
- Running the FastAPI server
- Testing with sample PDF
- Basic usage examples
- Common troubleshooting

**Read this first!** It's the fastest way to get started.

---

#### **README_STRUCTURE_PRESERVING.md** (Full Documentation)
**Purpose:** Complete technical reference

**Covers:**
- Feature overview
- Architecture explanation
- Installation instructions
- API reference
- Excel output format
- Configuration options
- Performance characteristics
- Development guide
- Troubleshooting
- Contributing guidelines

**Use for:** Deep understanding and troubleshooting

---

#### **DEPLOYMENT.md** (Deployment & Installation)
**Purpose:** Production deployment guide

**Covers:**
- System requirements
- Step-by-step installation
- Production deployment options
  - Gunicorn setup
  - Docker containerization
  - Systemd service
- Configuration management
- Performance tuning
- Security considerations
- Monitoring & logging
- Maintenance tasks

**Use for:** Setting up production environment

---

#### **ARCHITECTURE.md** (System Design)
**Purpose:** Visual diagrams and architecture overview

**Covers:**
- System architecture diagram
- Data flow diagram
- Processing pipeline
- Class hierarchy
- API endpoints flow
- Timeline visualization
- Component interaction
- Memory profile
- Example data flow through system

**Use for:** Understanding how system works

---

#### **IMPLEMENTATION_SUMMARY.md** (Project Summary)
**Purpose:** Overview of what was built

**Covers:**
- What's been created
- File manifest
- Key features implemented
- Quick start commands
- Technical architecture
- Usage methods
- API endpoints
- Performance metrics
- Test procedures
- Support resources

**Use for:** Project summary and overview

---

#### **This File: FILE_GUIDE.md** (Navigation)
**Purpose:** Index of all files and how to use them

**Use for:** Finding the right file for your need

---

### Web Interface Files

#### **templates/dashboard_structure_preserving.html** (Web UI)
**Purpose:** HTML dashboard for web interface

**Features:**
- File upload area with drag-and-drop
- Progress monitoring
- Results table
- Download links
- Responsive design
- Bootstrap styling

**Usage:** Accessed at http://127.0.0.1:8000

---

#### **static/script_structure_preserving.js** (Frontend Code)
**Purpose:** JavaScript for web dashboard

**Features:**
- File selection handling
- Drag-and-drop support
- Upload management
- Progress polling
- Download functionality
- Error handling
- UI updates

---

### Configuration Files

#### **requirements.txt** (Python Dependencies)
**Purpose:** List of Python packages to install

**Contains:**
- PyMuPDF >= 1.23.8 (PDF extraction)
- FastAPI >= 0.115.0 (web framework)
- Uvicorn >= 0.30.0 (ASGI server)
- openpyxl >= 3.1.5 (Excel generation)
- pandas >= 2.2.2 (data manipulation)
- And other supporting packages

**Usage:**
```bash
pip install -r requirements.txt
```

---

## 📊 File Dependencies

```
gstr3b_structure_extractor.py
├── requires: PyMuPDF, pandas, openpyxl
├── used by: app_structure_preserving.py
├── used by: examples.py
├── used by: test_gstr3b_structure.py
└── configuration: config.py

app_structure_preserving.py
├── requires: FastAPI, Uvicorn
├── imports: gstr3b_structure_extractor
├── imports: config
└── serves: templates/, static/

config.py
├── imported by: gstr3b_structure_extractor.py
└── imported by: examples.py

templates/dashboard_structure_preserving.html
├── served by: app_structure_preserving.py
└── uses: static/script_structure_preserving.js

static/script_structure_preserving.js
├── used by: dashboard_structure_preserving.html
└── calls: app_structure_preserving.py endpoints

test_gstr3b_structure.py
├── imports: gstr3b_structure_extractor
└── standalone executable

examples.py
├── imports: gstr3b_structure_extractor
├── imports: config
└── standalone executable
```

---

## 🎯 How to Use Different Files

### For Running the Application

**To start web server:**
```bash
uvicorn app_structure_preserving:app --reload
```

**To run tests:**
```bash
python test_gstr3b_structure.py "path/to/pdf"
```

**To run examples:**
```bash
python examples.py 1
```

### For Understanding the System

1. Start: [QUICKSTART.md](QUICKSTART.md)
2. Learn: [ARCHITECTURE.md](ARCHITECTURE.md)
3. Deep dive: [README_STRUCTURE_PRESERVING.md](README_STRUCTURE_PRESERVING.md)

### For Implementing Features

1. Read: [gstr3b_structure_extractor.py](gstr3b_structure_extractor.py)
2. Check: [config.py](config.py) for customization
3. Study: [examples.py](examples.py) for patterns
4. Review: [ARCHITECTURE.md](ARCHITECTURE.md) for design

### For Deploying

1. Follow: [DEPLOYMENT.md](DEPLOYMENT.md)
2. Reference: [QUICKSTART.md](QUICKSTART.md)
3. Setup: Production server of choice

### For Troubleshooting

1. Check: [DEPLOYMENT.md](DEPLOYMENT.md) troubleshooting section
2. Test: `python test_gstr3b_structure.py "sample.pdf"`
3. Enable debug: `uvicorn ... --log-level debug`
4. Review: [README_STRUCTURE_PRESERVING.md](README_STRUCTURE_PRESERVING.md) FAQ

---

## 📈 File Statistics

| File | Lines | Type | Purpose |
|------|-------|------|---------|
| gstr3b_structure_extractor.py | ~600 | Code | Core extraction engine |
| app_structure_preserving.py | ~360 | Code | FastAPI application |
| config.py | ~280 | Code | Configuration |
| test_gstr3b_structure.py | ~130 | Code | Testing and CLI |
| examples.py | ~500 | Code | Usage examples |
| README_STRUCTURE_PRESERVING.md | ~480 | Docs | Full documentation |
| QUICKSTART.md | ~350 | Docs | Quick start guide |
| DEPLOYMENT.md | ~370 | Docs | Deployment guide |
| ARCHITECTURE.md | ~600 | Docs | Architecture diagrams |
| IMPLEMENTATION_SUMMARY.md | ~450 | Docs | Project summary |
| FILE_GUIDE.md | ~350 | Docs | This file |
| dashboard_structure_preserving.html | ~100 | UI | Web interface |
| script_structure_preserving.js | ~300 | UI | Frontend code |
| **Total** | **~5,470** | - | - |

---

## 🔍 Finding What You Need

### "I want to..." → Read this file

| Task | File |
|------|------|
| Get started quickly | [QUICKSTART.md](QUICKSTART.md) |
| Deploy to production | [DEPLOYMENT.md](DEPLOYMENT.md) |
| Understand the architecture | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Learn the API | [README_STRUCTURE_PRESERVING.md](README_STRUCTURE_PRESERVING.md) |
| See code examples | [examples.py](examples.py) |
| Customize extraction | [config.py](config.py) |
| Test the system | [test_gstr3b_structure.py](test_gstr3b_structure.py) |
| Modify extraction logic | [gstr3b_structure_extractor.py](gstr3b_structure_extractor.py) |
| Add web features | [app_structure_preserving.py](app_structure_preserving.py) |
| Learn the full system | [README_STRUCTURE_PRESERVING.md](README_STRUCTURE_PRESERVING.md) |
| Get project overview | [IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md) |

---

## ✅ Checklist for Different Scenarios

### New User Setup
- [ ] Read [QUICKSTART.md](QUICKSTART.md)
- [ ] Run `pip install -r requirements.txt`
- [ ] Run `python test_gstr3b_structure.py "sample.pdf"`
- [ ] Start server: `uvicorn app_structure_preserving:app --reload`
- [ ] Open http://127.0.0.1:8000

### Developer Setup
- [ ] Read [ARCHITECTURE.md](ARCHITECTURE.md)
- [ ] Study [gstr3b_structure_extractor.py](gstr3b_structure_extractor.py)
- [ ] Review [examples.py](examples.py)
- [ ] Check [config.py](config.py)
- [ ] Run examples: `python examples.py 1-10`

### Production Deployment
- [ ] Read [DEPLOYMENT.md](DEPLOYMENT.md)
- [ ] Install dependencies: `pip install -r requirements.txt`
- [ ] Configure: Edit [config.py](config.py)
- [ ] Set up Gunicorn/Docker
- [ ] Configure backups and monitoring
- [ ] Test thoroughly
- [ ] Deploy

### Troubleshooting
- [ ] Check [DEPLOYMENT.md](DEPLOYMENT.md) "Troubleshooting" section
- [ ] Run diagnostic: `python test_gstr3b_structure.py "sample.pdf"`
- [ ] Enable debug: `--log-level debug`
- [ ] Check [README_STRUCTURE_PRESERVING.md](README_STRUCTURE_PRESERVING.md) FAQ
- [ ] Review system logs

---

## 🎓 Learning Path

### Path 1: Understanding (Non-Developer)
1. [QUICKSTART.md](QUICKSTART.md) - Overview
2. [IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md) - What was built
3. [ARCHITECTURE.md](ARCHITECTURE.md) - How it works

### Path 2: Implementation (Developer)
1. [QUICKSTART.md](QUICKSTART.md) - Setup
2. [ARCHITECTURE.md](ARCHITECTURE.md) - Design
3. [gstr3b_structure_extractor.py](gstr3b_structure_extractor.py) - Code
4. [examples.py](examples.py) - Patterns
5. [config.py](config.py) - Configuration

### Path 3: Production (DevOps)
1. [DEPLOYMENT.md](DEPLOYMENT.md) - Setup
2. [config.py](config.py) - Configure
3. [README_STRUCTURE_PRESERVING.md](README_STRUCTURE_PRESERVING.md) - Reference
4. [ARCHITECTURE.md](ARCHITECTURE.md) - Monitoring

---

## 📞 Support Resources

**In Order of Importance:**

1. **For Quick Help:** [QUICKSTART.md](QUICKSTART.md)
2. **For Configuration:** [config.py](config.py)
3. **For Troubleshooting:** [DEPLOYMENT.md](DEPLOYMENT.md)
4. **For API Details:** [README_STRUCTURE_PRESERVING.md](README_STRUCTURE_PRESERVING.md)
5. **For System Design:** [ARCHITECTURE.md](ARCHITECTURE.md)
6. **For Examples:** [examples.py](examples.py)
7. **For Testing:** [test_gstr3b_structure.py](test_gstr3b_structure.py)

---

## 🎯 Next Steps

1. **Read:** [QUICKSTART.md](QUICKSTART.md) - Takes 5 minutes
2. **Install:** `pip install -r requirements.txt`
3. **Test:** `python test_gstr3b_structure.py "sample.pdf"`
4. **Experience:** Start the server and use the web interface
5. **Explore:** Run examples to see different use cases
6. **Deploy:** Follow [DEPLOYMENT.md](DEPLOYMENT.md) for production

---

**Everything you need is organized and ready to use!** 🚀

Start with [QUICKSTART.md](QUICKSTART.md) for the fastest path to getting started.
