from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.core.constants import GSTR1_HEADERS, GSTR1_SECTIONS
from app.domain.models import ParsedReturn, ParsedRow, SectionBlock
from app.extractors.pdf_utils import PdfLine, extract_full_text, extract_pdf_lines
from app.utils.dates import detect_month_year, financial_year, sheet_name

SECTION_RE = re.compile(r"^(4A|4B|5|6A|6B|6C|7|8|9A)\b", re.IGNORECASE)
HEADER_HINT_RE = re.compile(r"description", re.IGNORECASE)
VALUE_HINT_RE = re.compile(r"value", re.IGNORECASE)
SUB_ROW_RE = re.compile(r"^(EXPWP|EXPWOP|SEZWP|SEZWOP|DE|B2B|B2CL|B2CS|CDNR|CDNUR)\b", re.IGNORECASE)


def _to_section_key(text: str) -> Optional[str]:
    match = SECTION_RE.match(text.strip())
    if not match:
        return None
    return match.group(1).upper()


def _assign_words(words: List[Dict], starts: List[float]) -> List[str]:
    cells = ["" for _ in range(len(starts))]
    for word in words:
        x = (word["x0"] + word["x1"]) / 2.0
        col_idx = 0
        for idx, start in enumerate(starts):
            if x >= start:
                col_idx = idx
            else:
                break
        cells[col_idx] = f"{cells[col_idx]} {word['text']}".strip()
    return cells


def _derive_column_starts(lines: List[PdfLine]) -> List[float]:
    for line in lines:
        low = line.text.lower()
        if HEADER_HINT_RE.search(low) and VALUE_HINT_RE.search(low):
            words = line.words
            starts = [words[0]["x0"]]
            wanted = ["record", "document", "value", "integrated", "central", "state", "cess"]
            for key in wanted:
                x = next((w["x0"] for w in words if key in w["text"].lower()), None)
                if x is not None:
                    starts.append(x)
            starts = sorted(dict.fromkeys(starts))
            if len(starts) >= 6:
                if len(starts) < len(GSTR1_HEADERS):
                    gap = 70.0
                    while len(starts) < len(GSTR1_HEADERS):
                        starts.append(starts[-1] + gap)
                return starts[: len(GSTR1_HEADERS)]

    base = [25.0, 170.0, 250.0, 340.0, 430.0, 510.0, 590.0, 670.0]
    return base


def _row_kind(description: str) -> Tuple[str, int]:
    text = description.strip()
    lower = text.lower()
    if text.startswith("("):
        return "group", 0
    if SUB_ROW_RE.match(text):
        return "sub", 1
    if "amend" in lower:
        return "amendment", 1
    if lower.startswith("total"):
        return "total", 0
    if text.startswith("-"):
        return "sub", 1
    return "data", 0


def extract_gstr1(pdf_path: Path) -> ParsedReturn:
    lines = extract_pdf_lines(pdf_path)
    if not lines:
        raise ValueError("PDF has no extractable text words")

    full_text = extract_full_text(lines)
    month_year = detect_month_year(full_text, pdf_path)
    if not month_year:
        raise ValueError("Month/year not detected")

    month, year = month_year
    col_starts = _derive_column_starts(lines)

    sections: Dict[str, SectionBlock] = {}
    section_order: List[str] = []
    current: Optional[SectionBlock] = None

    for line in lines:
        text = line.text.strip()
        if not text:
            continue

        section_key = _to_section_key(text)
        if section_key and section_key in GSTR1_SECTIONS:
            if section_key not in sections:
                sections[section_key] = SectionBlock(
                    code=section_key,
                    title=text,
                    headers=GSTR1_HEADERS.copy(),
                    rows=[],
                )
                section_order.append(section_key)
            current = sections[section_key]
            continue

        if current is None:
            continue

        lower = text.lower()
        if "description" in lower and "value" in lower:
            continue

        cells = _assign_words(line.words, col_starts)
        if not any(cells):
            continue

        if not any(cells[1:]):
            if current.rows and current.rows[-1].cells[0]:
                current.rows[-1].cells[0] = f"{current.rows[-1].cells[0]} {cells[0]}".strip()
            continue

        kind, indent = _row_kind(cells[0])
        current.rows.append(ParsedRow(cells=cells, row_type=kind, indent=indent))

    ordered_sections = [sections[key] for key in section_order]

    return ParsedReturn(
        return_type="GSTR1",
        month=month,
        year=year,
        financial_year=financial_year(month, year),
        sheet_name=sheet_name(month, year),
        source_file=pdf_path.name,
        sections=ordered_sections,
    )
