from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.core.constants import GSTR3B_61_DATA_HEADERS, GSTR3B_GENERIC_HEADERS
from app.domain.models import ParsedReturn, ParsedRow, SectionBlock
from app.extractors.pdf_utils import PdfLine, extract_full_text, extract_pdf_lines
from app.utils.dates import detect_month_year, financial_year, sheet_name

SECTION_RE = re.compile(r"^(3\.1\.1|3\.1|3\.2|4|5\.1|5|6\.1)\b", re.IGNORECASE)
NUM_RE = re.compile(r"^-?$|^\d[\d,]*(?:\.\d+)?$|^\.\d+$")


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _is_breakup_header(text: str) -> bool:
    return "breakup of tax liability" in _normalize(text)


def _is_verification_header(text: str) -> bool:
    return _normalize(text).startswith("verification")


def _to_section_key(text: str) -> Optional[str]:
    match = SECTION_RE.match(text.strip())
    if not match:
        return None
    return match.group(1)


def _assign_words_by_starts(words: List[Dict], starts: List[float]) -> List[str]:
    cells = ["" for _ in range(len(starts))]
    for word in words:
        x = (word["x0"] + word["x1"]) / 2.0
        idx = 0
        for pos, start in enumerate(starts):
            if x >= start:
                idx = pos
            else:
                break
        cells[idx] = f"{cells[idx]} {word['text']}".strip()
    return cells


def _derive_generic_starts(lines: List[PdfLine], start_idx: int) -> List[float]:
    for i in range(start_idx, min(start_idx + 25, len(lines))):
        low = lines[i].text.lower()
        if "taxable" in low and "integrated" in low:
            words = lines[i].words
            starts = [words[0]["x0"]]
            for key in ["taxable", "integrated", "central", "state", "cess"]:
                x = next((w["x0"] for w in words if key in w["text"].lower()), None)
                if x is not None:
                    starts.append(x)
            starts = sorted(dict.fromkeys(starts))
            if len(starts) < len(GSTR3B_GENERIC_HEADERS):
                while len(starts) < len(GSTR3B_GENERIC_HEADERS):
                    starts.append(starts[-1] + 80.0)
            return starts[: len(GSTR3B_GENERIC_HEADERS)]
    return [25.0, 285.0, 410.0, 505.0, 600.0, 690.0]


def _build_bounds(starts: List[Tuple[str, float]], page_width: float) -> List[Tuple[str, float, float]]:
    starts = sorted(starts, key=lambda x: x[1])
    bounds: List[Tuple[str, float, float]] = []
    for idx, (name, start_x) in enumerate(starts):
        end_x = page_width if idx == len(starts) - 1 else starts[idx + 1][1]
        bounds.append((name, start_x, end_x))
    return bounds


def _assign_row_bounds(words: List[Dict], bounds: List[Tuple[str, float, float]]) -> Dict[str, str]:
    row = {name: "" for name, _, _ in bounds}
    for word in words:
        x = (word["x0"] + word["x1"]) / 2.0
        for name, start_x, end_x in bounds:
            if start_x <= x < end_x:
                row[name] = f"{row[name]} {word['text']}".strip()
                break
    return row


def _line_has_numeric_payload(row: Dict[str, str], headers: List[str]) -> bool:
    for header in headers[1:]:
        tokens = row.get(header, "").split()
        if any(NUM_RE.match(token) for token in tokens):
            return True
    return False


def _find_61_header_indices(lines: List[PdfLine], start_idx: int) -> Tuple[Optional[int], Optional[int]]:
    first = None
    second = None
    for i in range(start_idx, len(lines)):
        low = _normalize(lines[i].text)
        if _is_breakup_header(low) or _is_verification_header(low):
            break
        if first is None and "tax paid through itc" in low and "tax" in low:
            first = i
            continue
        if first is not None and second is None and "integrated" in low and "central" in low and "cess" in low:
            second = i
            return first, second
    return first, second


def _build_61_locked_bounds(lines: List[PdfLine], header1_idx: int, header2_idx: int) -> List[Tuple[str, float, float]]:
    header1_words = sorted(lines[header1_idx].words, key=lambda w: w["x0"])
    header2_words = sorted(lines[header2_idx].words, key=lambda w: w["x0"])
    page_width = lines[header1_idx].page_width

    def find(prefix: str, words: List[Dict], fallback: float) -> float:
        hit = next((w["x0"] for w in words if w["text"].lower().startswith(prefix)), None)
        return hit if hit is not None else fallback

    desc_x = header1_words[0]["x0"]
    tax_payable_x = find("payable", header1_words, desc_x + 120)
    adjustment_x = find("adjustment", header1_words, tax_payable_x + 65)
    net_x = find("net", header1_words, adjustment_x + 65)

    igst_x = find("integrated", header2_words, net_x + 70)
    cgst_x = find("central", header2_words, igst_x + 70)
    sgst_x = find("state", header2_words, cgst_x + 70)
    cess_x = find("cess", header2_words, sgst_x + 70)

    cash_x = next((w["x0"] for w in header1_words if _normalize(w["text"]) == "cash" and w["x0"] > cess_x), cess_x + 70)
    interest_x = find("interest", header1_words, cash_x + 70)
    late_fee_x = find("late", header1_words, interest_x + 70)

    starts = [
        ("Description", desc_x),
        ("Tax payable", tax_payable_x),
        ("Adjustment", adjustment_x),
        ("Net Tax Payable", net_x),
        ("Integrated tax", igst_x),
        ("Central tax", cgst_x),
        ("State/UT tax", sgst_x),
        ("Cess", cess_x),
        ("Tax paid in cash", cash_x),
        ("Interest paid in cash", interest_x),
        ("Late fee paid in cash", late_fee_x),
    ]

    return _build_bounds(starts, page_width)


def _parse_generic_section(lines: List[PdfLine], start_idx: int, code: str, title: str) -> Tuple[SectionBlock, int]:
    block = SectionBlock(code=code, title=title, headers=GSTR3B_GENERIC_HEADERS.copy(), rows=[])
    starts = _derive_generic_starts(lines, start_idx)

    idx = start_idx + 1
    while idx < len(lines):
        text = lines[idx].text.strip()
        if not text:
            idx += 1
            continue
        if _to_section_key(text) and _to_section_key(text) != code:
            break
        if _is_breakup_header(text) or _is_verification_header(text):
            break

        low = text.lower()
        if "taxable" in low and "integrated" in low:
            idx += 1
            continue

        cells = _assign_words_by_starts(lines[idx].words, starts)
        if not any(cells):
            idx += 1
            continue

        if not any(cells[1:]):
            if block.rows:
                block.rows[-1].cells[0] = f"{block.rows[-1].cells[0]} {cells[0]}".strip()
            idx += 1
            continue

        row_type = "data"
        indent = 0
        if cells[0].startswith("-") or cells[0].startswith("("):
            row_type = "sub"
            indent = 1
        block.rows.append(ParsedRow(cells=cells, row_type=row_type, indent=indent))
        idx += 1

    return block, idx


def _parse_61(lines: List[PdfLine], start_idx: int, title: str) -> Tuple[SectionBlock, int]:
    block = SectionBlock(code="6.1", title=title, headers=GSTR3B_61_DATA_HEADERS.copy(), rows=[])
    header1_idx, header2_idx = _find_61_header_indices(lines, start_idx)
    if header1_idx is None or header2_idx is None:
        return block, start_idx + 1

    bounds = _build_61_locked_bounds(lines, header1_idx, header2_idx)

    idx = header2_idx + 1
    pending_desc = ""
    while idx < len(lines):
        text = lines[idx].text.strip()
        if not text:
            idx += 1
            continue

        if _is_breakup_header(text) or _is_verification_header(text):
            break
        next_section = _to_section_key(text)
        if next_section and next_section != "6.1":
            break

        row_map = _assign_row_bounds(lines[idx].words, bounds)
        desc = row_map.get("Description", "").strip()

        if desc.lower().startswith("(a)") or desc.lower().startswith("(b)"):
            block.rows.append(ParsedRow(cells=[text] + ["" for _ in range(10)], row_type="group", indent=0))
            pending_desc = ""
            idx += 1
            continue

        if not _line_has_numeric_payload(row_map, GSTR3B_61_DATA_HEADERS):
            if desc:
                pending_desc = f"{pending_desc} {desc}".strip()
            idx += 1
            continue

        cells = [row_map.get(h, "") for h in GSTR3B_61_DATA_HEADERS]
        if pending_desc:
            cells[0] = f"{pending_desc} {cells[0]}".strip()
            pending_desc = ""

        row_type = "data"
        indent = 0
        if cells[0].lower() in {"integrated tax", "central tax", "state/ut tax", "cess"}:
            row_type = "sub"
            indent = 1
        block.rows.append(ParsedRow(cells=cells, row_type=row_type, indent=indent))
        idx += 1

    return block, idx


def _parse_text_block(lines: List[PdfLine], start_idx: int, code: str, title: str) -> Tuple[SectionBlock, int]:
    block = SectionBlock(code=code, title=title, headers=["Text"], rows=[])
    idx = start_idx + 1
    while idx < len(lines):
        text = lines[idx].text.strip()
        if not text:
            idx += 1
            continue
        if code == "BREAKUP" and _is_verification_header(text):
            break
        if code == "VERIFICATION" and _to_section_key(text):
            break
        block.rows.append(ParsedRow(cells=[text], row_type="text", indent=0))
        idx += 1
    return block, idx


def extract_gstr3b(pdf_path: Path) -> ParsedReturn:
    lines = extract_pdf_lines(pdf_path)
    if not lines:
        raise ValueError("PDF has no extractable text words")

    full_text = extract_full_text(lines)
    month_year = detect_month_year(full_text, pdf_path)
    if not month_year:
        raise ValueError("Month/year not detected")

    month, year = month_year
    blocks: List[SectionBlock] = []

    idx = 0
    while idx < len(lines):
        text = lines[idx].text.strip()
        if not text:
            idx += 1
            continue

        if _is_breakup_header(text):
            block, idx = _parse_text_block(lines, idx, "BREAKUP", "Breakup of tax liability")
            blocks.append(block)
            continue

        if _is_verification_header(text):
            block, idx = _parse_text_block(lines, idx, "VERIFICATION", "Verification")
            blocks.append(block)
            continue

        section_key = _to_section_key(text)
        if not section_key:
            idx += 1
            continue

        if section_key == "6.1":
            block, idx = _parse_61(lines, idx, text)
            blocks.append(block)
            continue

        block, idx = _parse_generic_section(lines, idx, section_key, text)
        blocks.append(block)

    return ParsedReturn(
        return_type="GSTR3B",
        month=month,
        year=year,
        financial_year=financial_year(month, year),
        sheet_name=sheet_name(month, year),
        source_file=pdf_path.name,
        sections=blocks,
    )
