"""
Configuration for GSTR-3B Structure-Preserving Extractor

Customize extraction behavior, regex patterns, and Excel formatting.
"""

from typing import Dict, List, Pattern
import re

# ============================================================================
# SECTION HEADER DETECTION
# ============================================================================

# Regex pattern for detecting section headers
SECTION_HEADER_PATTERN = r"^(\d+(?:\.\d+)*)\s+"

# Minimum section header level to include (0 = all, 1 = main sections, 2 = subsections)
MIN_SECTION_LEVEL = 0

# ============================================================================
# EXCLUDED ITEMS
# ============================================================================

# Patterns to exclude from extraction
EXCLUDED_PATTERNS = [
    r"verification",
    r"authorized.*signatory",
    r"authorized person",
    r"ip address",
    r"gstin",
    r"financial year",
    r"digital signature",
    r"declaration",
    r"signed at",
    r"date of generation",
    r"place of generation",
]

# ============================================================================
# TEXT PROCESSING
# ============================================================================

# Minimum text length to include (characters)
MIN_TEXT_LENGTH = 1

# Skip blocks that are purely numeric
SKIP_NUMERIC_ONLY = False

# ============================================================================
# EXCEL FORMATTING
# ============================================================================

# Column configuration
EXCEL_COLUMNS = {
    "Type": {
        "width": 12,
        "alignment": "center",
    },
    "Number": {
        "width": 10,
        "alignment": "center",
    },
    "Content": {
        "width": 50,
        "alignment": "left",
    },
    "Description": {
        "width": 30,
        "alignment": "left",
    },
}

# Header formatting
HEADER_ROW_FORMAT = {
    "bold": True,
    "font_size": 12,
    "background_color": "D3D3D3",  # Light gray
    "alignment": "center",
}

# Section header formatting
SECTION_HEADER_FORMAT = {
    "bold": True,
    "font_size": 11,
    "background_color": "E8E8E8",  # Lighter gray
    "alignment": "left",
}

# Cell borders
BORDER_STYLE = "thin"

# Auto-fit columns
AUTO_FIT_COLUMNS = True

# ============================================================================
# EXTRACTION BEHAVIOR
# ============================================================================

# Preserve spaces in extracted text
PRESERVE_SPACES = True

# Remove multiple consecutive spaces
COLLAPSE_SPACES = True

# Maximum spaces to collapse to
MAX_CONSECUTIVE_SPACES = 1

# Strip whitespace from text blocks
STRIP_TEXT = True

# ============================================================================
# MONTH DETECTION
# ============================================================================

# Month name patterns (full names)
MONTH_PATTERNS_FULL = [
    r"January|February|March|April|May|June",
    r"July|August|September|October|November|December",
]

# Month abbreviation patterns
MONTH_PATTERNS_ABBR = [
    r"Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec",
]

# Year pattern (4 digits)
YEAR_PATTERN = r"\d{4}"

# Date format pattern (MM-YYYY)
DATE_PATTERN = r"(0?[1-9]|1[0-2])[- ]?(\d{4})"

# ============================================================================
# DUPLICATE PREVENTION
# ============================================================================

# Track processed section headers to prevent duplicates
TRACK_DUPLICATES = True

# Treat subsections as different from main sections
SUBSECTION_AS_SEPARATE = True

# ============================================================================
# FILE HANDLING
# ============================================================================

# Maximum PDF file size (MB) - 0 = unlimited
MAX_PDF_SIZE = 0

# Accepted file extensions
ACCEPTED_EXTENSIONS = [".pdf"]

# Output format
OUTPUT_FORMAT = "xlsx"  # Only xlsx supported

# ============================================================================
# LOGGING
# ============================================================================

# Enable verbose logging
VERBOSE = False

# Log level
LOG_LEVEL = "INFO"  # DEBUG, INFO, WARNING, ERROR

# ============================================================================
# PERFORMANCE
# ============================================================================

# Number of sections to process in parallel (for batch mode)
PARALLEL_WORKERS = 4

# Maximum blocks per page to process
MAX_BLOCKS_PER_PAGE = 1000

# ============================================================================
# VALIDATION
# ============================================================================

# Validate that extracted text contains expected keywords
VALIDATE_GSTR3B = True

# Expected keywords for GSTR-3B validation
GSTR3B_KEYWORDS = [
    "gstr-3b",
    "form gstr-3b",
    "outward supplies",
]

# Minimum sections required for valid extraction
MIN_SECTIONS = 1

# ============================================================================
# Helper Functions
# ============================================================================

def get_excluded_pattern() -> Pattern:
    """Get compiled regex for excluded items."""
    combined = "|".join(EXCLUDED_PATTERNS)
    return re.compile(combined, re.IGNORECASE)


def get_section_header_pattern() -> Pattern:
    """Get compiled regex for section headers."""
    return re.compile(SECTION_HEADER_PATTERN)


def get_month_pattern() -> Pattern:
    """Get compiled regex for month detection."""
    patterns = MONTH_PATTERNS_FULL + MONTH_PATTERNS_ABBR + [YEAR_PATTERN]
    combined = rf"({r'|'.join(patterns)})"
    return re.compile(combined, re.IGNORECASE)


def validate_config() -> List[str]:
    """Validate configuration values. Returns list of issues."""
    issues = []
    
    # Check column widths
    for col, config in EXCEL_COLUMNS.items():
        if not isinstance(config.get("width"), int) or config["width"] < 1:
            issues.append(f"Invalid width for column '{col}'")
    
    # Check colors
    for color in [HEADER_ROW_FORMAT.get("background_color"), 
                  SECTION_HEADER_FORMAT.get("background_color")]:
        if color and not re.match(r"^[0-9A-F]{6}$", color):
            issues.append(f"Invalid color format: {color}")
    
    # Check workers
    if PARALLEL_WORKERS < 1:
        issues.append("PARALLEL_WORKERS must be >= 1")
    
    # Check minimum sections
    if MIN_SECTIONS < 0:
        issues.append("MIN_SECTIONS must be >= 0")
    
    return issues


# ============================================================================
# Quick Reference
# ============================================================================

"""
Quick Configuration Changes:

1. Add new excluded pattern:
   EXCLUDED_PATTERNS.append(r"your pattern")

2. Change Excel column width:
   EXCEL_COLUMNS["Content"]["width"] = 60

3. Change header color:
   HEADER_ROW_FORMAT["background_color"] = "CCCCCC"

4. Enable verbose logging:
   VERBOSE = True
   LOG_LEVEL = "DEBUG"

5. Disable duplicate tracking:
   TRACK_DUPLICATES = False

6. Customize section format:
   SECTION_HEADER_FORMAT["font_size"] = 10
   SECTION_HEADER_FORMAT["background_color"] = "F0F0F0"
"""

if __name__ == "__main__":
    # Validate configuration on import
    issues = validate_config()
    if issues:
        print("Configuration Issues:")
        for issue in issues:
            print(f"  • {issue}")
    else:
        print("✓ Configuration is valid")
