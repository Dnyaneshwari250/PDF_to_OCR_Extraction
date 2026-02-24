from __future__ import annotations

from datetime import datetime
import re
from pathlib import Path
from typing import Optional, Tuple

MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

FILENAME_MMYYYY_RE = re.compile(r"(?<!\d)(0[1-9]|1[0-2])(\d{4})(?!\d)")
TEXT_MMYYYY_RE = re.compile(r"\b(0[1-9]|1[0-2])[/-](\d{4})\b")
TEXT_MONTH_NAME_RE = re.compile(
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s*[,/-]?\s*(\d{4})\b",
    re.IGNORECASE,
)


def financial_year(month: int, year: int) -> str:
    start = year if month >= 4 else year - 1
    end = start + 1
    return f"{start}-{str(end)[-2:]}"


def sheet_name(month: int, year: int) -> str:
    return datetime(year, month, 1).strftime("%b-%Y")


def detect_month_year(source_text: str, source_file: Path) -> Optional[Tuple[int, int]]:
    m = FILENAME_MMYYYY_RE.search(source_file.stem)
    if m:
        return int(m.group(1)), int(m.group(2))

    m = TEXT_MMYYYY_RE.search(source_text)
    if m:
        return int(m.group(1)), int(m.group(2))

    m = TEXT_MONTH_NAME_RE.search(source_text)
    if m:
        month = MONTHS[m.group(1).lower()]
        year = int(m.group(2))
        return month, year

    return None
