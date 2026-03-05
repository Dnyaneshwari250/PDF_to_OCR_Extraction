from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import pandas as pd
import pdfplumber
from PIL import Image

# optional Camelot for lattice table extraction
try:
    import camelot
except ImportError:  # pragma: no cover - optional dependency
    camelot = None

# optional OCR libs (kept for compatibility but not used by FITZ extractor)
try:
    import pytesseract
    from pdf2image import convert_from_path
    import cv2
    import numpy as np
except Exception:
    pytesseract = None
    convert_from_path = None
    cv2 = None
    np = None

# PyMuPDF (fitz) for text extraction without OCR
try:
    import fitz
except Exception:
    fitz = None

MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

EXPECTED_KEYWORDS = {
    "GSTR-1": "FORM GSTR-1",
    "GSTR-3B": "Form GSTR-3B",
}

TABLE_SETTINGS = {
    "vertical_strategy": "lines",
    "horizontal_strategy": "lines",
}

HEADER_KEYWORDS = ["Description", "Value", "Integrated", "Central", "State"]
DROP_COLUMNS = {"noofrecords", "documenttype"}
SKIP_WORDS = ["Financial", "GSTIN", "Legal", "Trade", "ARN", "Address"]
GSTR3B_META_SKIP = ["Financial", "GSTIN", "Legal", "ARN", "Verification", "Designation", "Director", "Address"]
GSTR3B_STOP_WORDS = ["verification", "authorized signatory"]
GSTR3B_OUTPUT_COLUMNS = ["Description", "Value", "Integrated Tax", "Central Tax", "State/UT Tax", "Cess"]
GSTR3B_DESC_DROP_EXACT = {
    "on",
    "description",
    "descripti",
    "integrated tax",
    "central tax",
    "state/ut tax",
    "cess",
}

# ordered list of known section headers with explicit text snippets used for detection
GSTR3B_SECTIONS: List[tuple[str, str]] = [
    ("3.1", "3.1 Details of Outward supplies"),
    ("3.1.1", "3.1.1 Details of Supplies notified"),
    ("3.2", "3.2 Out of supplies made"),
    ("4", "4 Eligible ITC"),
    ("5", "5 Values of exempt supplies"),
    ("5.1", "5.1 Interest and Late fee"),
    ("6.1", "6.1 Payment of tax"),
]
GSTR3B_BROKEN_ROW_WORDS = ["verification", "authorized signatory", "designation", "director"]


@dataclass
class ParsedPDF:
    gst_type: str
    month: str
    dataframe: pd.DataFrame
    rows_extracted: int


def _normalize_text(value: object) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r", " ").replace("\n", " ").strip()
    text = re.sub(r"\s+", " ", text)
    if text == "-":
        return "0"
    return text


def _normalize_key(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", _normalize_text(value).lower())


def _extract_month_name(full_text: str) -> Optional[str]:
    month_match = re.search(r"(?:tax\s*period|period)\s*([A-Za-z]+)", full_text, re.IGNORECASE)
    if month_match:
        month = month_match.group(1).strip().title()
        if month.lower() in MONTHS:
            return month

    fallback = re.search(
        r"(January|February|March|April|May|June|July|August|September|October|November|December)",
        full_text,
        re.IGNORECASE,
    )
    if fallback:
        return fallback.group(1).title()
    return None


def _extract_financial_year(full_text: str) -> Optional[str]:
    match = re.search(r"(?:financial\s*year|year)\s*([0-9]{4}\s*[-/]\s*[0-9]{2,4})", full_text, re.IGNORECASE)
    if not match:
        return None

    raw = match.group(1).replace("/", "-").replace(" ", "")
    if re.fullmatch(r"\d{4}-\d{2}", raw):
        start = int(raw[:4])
        end = int(f"{str(start)[:2]}{raw[-2:]}")
        return f"{start}-{end}"
    return raw


def _build_sheet_name(month: str, financial_year: Optional[str], full_text: str) -> str:
    explicit = re.search(rf"{month}\s+([0-9]{{4}})", full_text, re.IGNORECASE)
    if explicit:
        return f"{month}_{explicit.group(1)}"

    if financial_year and re.fullmatch(r"\d{4}-\d{4}", financial_year):
        start_year, end_year = [int(part) for part in financial_year.split("-")]
        month_number = MONTHS.get(month.lower())
        if month_number is not None:
            year = start_year if month_number >= 4 else end_year
            return f"{month}_{year}"

    return month


def validate_saved_pdf(file_path: Path, expected_type: str) -> str:
    try:
        with pdfplumber.open(file_path) as pdf:
            if not pdf.pages:
                raise ValueError("Empty PDF file.")
            first_page_text = pdf.pages[0].extract_text() or ""
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Corrupt or unreadable PDF: {file_path.name}") from exc

    if EXPECTED_KEYWORDS[expected_type].lower() in first_page_text.lower():
        return expected_type

    raise ValueError("Wrong document uploaded. Please upload correct GST return.")


def _header_match_count(header: List[object]) -> int:
    header_text = str(header).lower()
    return sum(word.lower() in header_text for word in HEADER_KEYWORDS)


def _is_metadata_row(row: List[str]) -> bool:
    row_text = " ".join(row)
    return any(word.lower() in row_text.lower() for word in SKIP_WORDS)


def _remove_unwanted_columns(table: List[List[object]]) -> Optional[tuple[List[str], List[List[str]]]]:
    if not table:
        return None

    normalized_table = [[_normalize_text(cell) for cell in row] for row in table if row is not None]
    normalized_table = [row for row in normalized_table if any(cell != "" for cell in row)]
    if len(normalized_table) < 2:
        return None

    max_len = max(len(row) for row in normalized_table)
    normalized_table = [row + [""] * (max_len - len(row)) for row in normalized_table]

    header = normalized_table[0]
    if _header_match_count(header) < 4:
        return None

    drop_indexes = [
        idx for idx, col in enumerate(header)
        if _normalize_key(col) in DROP_COLUMNS
    ]

    keep_indexes = [idx for idx in range(len(header)) if idx not in drop_indexes]
    if not keep_indexes:
        return None

    cleaned_header = [header[idx] for idx in keep_indexes]
    cleaned_rows = [[row[idx] for idx in keep_indexes] for row in normalized_table[1:]]

    return cleaned_header, cleaned_rows


def _normalize_headers(headers: List[str]) -> List[str]:
    unique: List[str] = []
    counts: dict[str, int] = {}
    for col in headers:
        base = col if col else "column"
        counts[base] = counts.get(base, 0) + 1
        unique.append(base if counts[base] == 1 else f"{base}_{counts[base]}")
    return unique


def _extract_document_rows(pdf: pdfplumber.PDF, file_name: str) -> pd.DataFrame:
    all_rows: List[List[str]] = []
    seen_rows = set()
    header_saved = False
    final_header: Optional[List[str]] = None

    # iterate through all pages and collect rows from tables
    total_tables = 0
    valid_tables = 0

    for page in pdf.pages:
        tables = page.extract_tables(table_settings=TABLE_SETTINGS) or []
        total_tables += len(tables)

        for table in tables:
            extracted = _remove_unwanted_columns(table)
            if extracted is None:
                continue

            header, rows = extracted
            valid_tables += 1

            if not header_saved:
                final_header = header
                header_saved = True

            if final_header is None:
                continue

            header_key = tuple(_normalize_key(col) for col in final_header)

            for row in rows:
                target_len = len(final_header)
                if len(row) < target_len:
                    row = row + [""] * (target_len - len(row))
                elif len(row) > target_len:
                    row = row[:target_len]

                if tuple(_normalize_key(c) for c in row) == header_key:
                    continue

                if _is_metadata_row(row):
                    continue

                if row and _normalize_text(row[0]) == "":
                    continue

                row_key = tuple(_normalize_text(cell) for cell in row)
                if row_key in seen_rows:
                    continue

                seen_rows.add(row_key)
                all_rows.append(list(row_key))

    print(f"[INFO] Tables detected: {file_name} tables={total_tables}, valid_tables={valid_tables}")

    if not all_rows or final_header is None:
        return pd.DataFrame()

    headers = _normalize_headers(final_header)
    df = pd.DataFrame(all_rows, columns=headers)

    # Ensure first output column is Description.
    first_col = df.columns[0]
    if first_col != "Description":
        df = df.rename(columns={first_col: "Description"})

    df["Description"] = df["Description"].astype(str).str.strip()
    df = df[df["Description"] != ""]

    return df.reset_index(drop=True)

def _preprocess_pil_image(pil_img: Image.Image) -> Image.Image:
    """Basic preprocessing: convert to grayscale and apply adaptive threshold to improve OCR."""
    if cv2 is None or np is None:
        return pil_img
    arr = np.array(pil_img.convert('RGB'))
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    # use adaptive thresholding
    proc = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
    return Image.fromarray(proc)

def _image_to_text(pil_img: Image.Image) -> str:
    if pytesseract is None:
        raise ValueError('pytesseract not available; install pytesseract and Tesseract-OCR')
    return pytesseract.image_to_string(pil_img, config='--psm 6')

def _extract_gstr3b_rows_ocr(file_path: Path) -> tuple[pd.DataFrame, str]:
    """OCR-based extraction returning (dataframe, sheet_name).

    This function converts PDF pages to images, runs OCR, then scans the text
    between the 3.1 start and verification stop markers, detects sections and
    maps numbers into the six required columns.
    """
    if convert_from_path is None or pytesseract is None:
        raise ValueError('OCR dependencies not installed (pdf2image, pytesseract, opencv-python).')

    images = convert_from_path(str(file_path), dpi=300)
    page_texts: List[str] = []
    for img in images:
        proc = _preprocess_pil_image(img)
        text = _image_to_text(proc)
        page_texts.append(text)

    full_text = "\n".join(page_texts)
    month = _extract_month_name(full_text)
    if not month:
        raise ValueError(f"Unable to detect tax period month in {file_path.name}.")
    financial_year = _extract_financial_year(full_text)
    sheet_name = _build_sheet_name(month, financial_year, full_text)

    lines = [ln.strip() for ln in full_text.splitlines()]
    # find start index
    start_idx = 0
    for i, ln in enumerate(lines):
        if '3.1 details of outward supplies' in ln.lower() or ln.strip().lower().startswith('3.1'):
            start_idx = i
            break

    # find stop index
    stop_idx = len(lines)
    for i in range(start_idx + 1, len(lines)):
        if any(stop_word in lines[i].lower() for stop_word in GSTR3B_STOP_WORDS):
            stop_idx = i
            break

    current_section: Optional[str] = None
    payment_group = ''
    all_rows: List[List[str]] = []
    seen_rows = set()

    for ln in lines[start_idx:stop_idx]:
        if not ln or ln.strip() == '':
            continue
        sec = _detect_section_from_text(ln)
        if sec:
            current_section = sec
            continue

        low = ln.lower()
        # skip obvious headers/meta lines
        if any(k.lower() in low for k in HEADER_KEYWORDS) and len(re.findall(r'\d', ln)) < 2:
            continue

        # handle payment group labels
        if '(a)' in low:
            payment_group = '(A) Other than reverse charge'
            continue
        if '(b)' in low:
            payment_group = '(B) Reverse charge and supplies made u/s 9(5)'
            continue

        # extract numbers (allow commas)
        nums_raw = re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", ln)
        nums = [_clean_gstr3b_number(n) for n in nums_raw]

        desc = _clean_gstr3b_description(re.sub(r"\d+(?:,\d{3})*(?:\.\d+)?", "", ln)).strip()
        if not desc:
            # fallback to first words before numbers
            desc = _clean_gstr3b_description(ln)

        out_row = [desc, '0', '0', '0', '0', '0']

        try:
            if current_section in {None, '3.1', '3.1.1'}:
                # Expect: Value, IGST, CGST, SGST, Cess
                if len(nums) >= 5:
                    out_row[1] = nums[0]
                    out_row[2] = nums[1]
                    out_row[3] = nums[2]
                    out_row[4] = nums[3]
                    out_row[5] = nums[4]
                else:
                    # fill from left
                    for i, v in enumerate(nums[:5]):
                        out_row[1 + i] = v
            elif current_section == '3.2':
                # only IGST present
                out_row[2] = nums[0] if nums else '0'
            elif current_section == '4':
                # ITC: Value = 0, map IGST/CGST/SGST
                if len(nums) >= 3:
                    out_row[2] = nums[0]
                    out_row[3] = nums[1]
                    out_row[4] = nums[2]
            elif current_section == '5':
                # inter + intra -> Value = sum
                total = 0.0
                for n in nums[:2]:
                    try:
                        total += float(n)
                    except Exception:
                        pass
                out_row[1] = str(int(total) if float(total).is_integer() else str(total))
            elif current_section == '5.1':
                # interest rows: IGST, Central, State, Cess
                if len(nums) >= 4:
                    out_row[2] = nums[0]
                    out_row[3] = nums[1]
                    out_row[4] = nums[2]
                    out_row[5] = nums[3]
            elif current_section == '6.1':
                # payment table: map first numbers to IGST, Central, State, Cess
                if len(nums) >= 4:
                    out_row[2] = nums[0]
                    out_row[3] = nums[1]
                    out_row[4] = nums[2]
                    out_row[5] = nums[3]
                if payment_group:
                    out_row[0] = f"{payment_group} {out_row[0]}".strip()
        except Exception:
            # on any mapping error, leave zeros
            pass

        # normalize and dedupe
        key = tuple(_normalize_text(v).lower() for v in out_row)
        if not out_row[0] or _is_broken_gstr3b_row(out_row[0]) or key in seen_rows:
            continue
        seen_rows.add(key)
        all_rows.append(out_row)

    if not all_rows:
        return pd.DataFrame(columns=GSTR3B_OUTPUT_COLUMNS), sheet_name

    df = pd.DataFrame(all_rows, columns=GSTR3B_OUTPUT_COLUMNS)
    df['Description'] = df['Description'].astype(str).str.strip()
    df = df[df['Description'] != '']
    return df.reset_index(drop=True), sheet_name


def _extract_gstr3b_rows_fitz(file_path: Path) -> tuple[pd.DataFrame, str]:
    """Extract GSTR-3B using PyMuPDF (fitz) text extraction (no OCR).

    This reads page text, scans between 3.1 start and Verification stop markers,
    parses lines and maps numbers into the six-column output.
    """
    if fitz is None:
        raise ValueError('PyMuPDF (fitz) is not installed')

    doc = fitz.open(str(file_path))
    page_texts: List[str] = []
    for page in doc:
        page_texts.append(page.get_text("text") or "")

    full_text = "\n".join(page_texts)
    month = _extract_month_name(full_text)
    if not month:
        raise ValueError(f"Unable to detect tax period month in {file_path.name}.")
    financial_year = _extract_financial_year(full_text)
    sheet_name = _build_sheet_name(month, financial_year, full_text)

    lines = [ln.strip() for ln in full_text.splitlines()]
    # find start index
    start_idx = 0
    for i, ln in enumerate(lines):
        if '3.1 details of outward supplies' in ln.lower() or ln.strip().lower().startswith('3.1'):
            start_idx = i
            break

    # find stop index
    stop_idx = len(lines)
    for i in range(start_idx + 1, len(lines)):
        if any(stop_word in lines[i].lower() for stop_word in GSTR3B_STOP_WORDS):
            stop_idx = i
            break

    current_section: Optional[str] = None
    payment_group = ''
    all_rows: List[List[str]] = []
    seen_rows = set()

    num_re = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")

    for ln in lines[start_idx:stop_idx]:
        if not ln:
            continue
        sec = _detect_section_from_text(ln)
        if sec:
            current_section = sec
            continue

        low = ln.lower()
        # skip header-like lines
        if any(k.lower() in low for k in HEADER_KEYWORDS) and len(re.findall(r'\d', ln)) < 2:
            continue

        if '(a)' in low:
            payment_group = '(A) Other than reverse charge'
            continue
        if '(b)' in low:
            payment_group = '(B) Reverse charge and supplies made u/s 9(5)'
            continue

        nums_raw = num_re.findall(ln)
        nums = [_clean_gstr3b_number(n) for n in nums_raw]

        # extract description by removing number tokens
        desc = re.sub(num_re, '', ln).strip()
        desc = _clean_gstr3b_description(desc)
        if not desc:
            desc = _clean_gstr3b_description(ln)

        out_row = [desc, '0', '0', '0', '0', '0']

        try:
            if current_section in {None, '3.1', '3.1.1'}:
                # Value, IGST, CGST, SGST, Cess
                for i, v in enumerate(nums[:5]):
                    out_row[1 + i] = v
            elif current_section == '3.2':
                out_row[2] = nums[0] if nums else '0'
            elif current_section == '4':
                if len(nums) >= 3:
                    out_row[2] = nums[0]
                    out_row[3] = nums[1]
                    out_row[4] = nums[2]
            elif current_section == '5':
                # combine inter + intra
                total = 0.0
                for n in nums[:2]:
                    try:
                        total += float(n)
                    except Exception:
                        pass
                out_row[1] = str(int(total) if float(total).is_integer() else str(total))
            elif current_section == '5.1':
                if len(nums) >= 4:
                    out_row[2] = nums[0]
                    out_row[3] = nums[1]
                    out_row[4] = nums[2]
                    out_row[5] = nums[3]
            elif current_section == '6.1':
                if len(nums) >= 4:
                    out_row[2] = nums[0]
                    out_row[3] = nums[1]
                    out_row[4] = nums[2]
                    out_row[5] = nums[3]
                if payment_group:
                    out_row[0] = f"{payment_group} {out_row[0]}".strip()
        except Exception:
            pass

        key = tuple(_normalize_text(v).lower() for v in out_row)
        if not out_row[0] or _is_broken_gstr3b_row(out_row[0]) or key in seen_rows:
            continue
        seen_rows.add(key)
        all_rows.append(out_row)

    if not all_rows:
        return pd.DataFrame(columns=GSTR3B_OUTPUT_COLUMNS), sheet_name

    df = pd.DataFrame(all_rows, columns=GSTR3B_OUTPUT_COLUMNS)
    df['Description'] = df['Description'].astype(str).str.strip()
    df = df[df['Description'] != '']
    return df.reset_index(drop=True), sheet_name


def _process_pdf(file_path: Path, expected_type: str) -> ParsedPDF:
    try:
        with pdfplumber.open(file_path) as pdf:
            full_text = "\n".join((page.extract_text() or "") for page in pdf.pages)

            month = _extract_month_name(full_text)
            if not month:
                raise ValueError(f"Unable to detect tax period month in {file_path.name}.")

            financial_year = _extract_financial_year(full_text)
            sheet_name = _build_sheet_name(month, financial_year, full_text)

            # Document-wise extraction: collect all rows first, create dataframe once.
            dataframe = _extract_document_rows(pdf, file_path.name)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Extraction failure in {file_path.name}") from exc

    if dataframe.empty:
        raise ValueError(f"Empty tables in {file_path.name}")

    rows_extracted = len(dataframe)
    print(f"[INFO] Rows extracted: {file_path.name} rows={rows_extracted}")

    return ParsedPDF(
        gst_type=expected_type,
        month=sheet_name,
        dataframe=dataframe,
        rows_extracted=rows_extracted,
    )


def process_gstr1_pdf(file_path: Path) -> ParsedPDF:
    return _process_pdf(file_path, "GSTR-1")


def _clean_gstr3b_number(value: object) -> str:
    # strict numeric cleaning based on latest requirements
    text = str(value)
    # remove currency, commas, newlines, spaces and any letters
    text = re.sub(r"[^0-9.]", "", text)
    if text == "":
        return "0"
    return text


def _clean_gstr3b_description(value: object) -> str:
    text = _normalize_text(value)
    text = re.sub(r"^[A-Za-z]\s+(?=\()", "", text)
    return text.strip()


def _is_broken_gstr3b_row(description: str) -> bool:
    lowered = description.lower().strip()
    if lowered in GSTR3B_DESC_DROP_EXACT:
        return True
    # drop rows that are clearly part of the form footer/metadata
    if any(word in lowered for word in ["gstin", "legal name", "arn", "verification", "filed", "signature", "watermark"]):
        return True
    return False
    lowered = description.lower().strip()
    if lowered in GSTR3B_DESC_DROP_EXACT:
        return True
    return any(word in lowered for word in GSTR3B_BROKEN_ROW_WORDS)


# sections are identified by distinctive phrases rather than bare numbers


def _detect_section_from_text(text: str) -> Optional[str]:
    """Return section label if text contains a known section marker.

    We look for meaningful substrings to avoid matching stray digits like
    "5" in tax amounts.  This is used both when scanning the full page text
    and when analysing a few rows of a table.
    """
    t = text.lower()
    if "3.1.1 details of supplies notified" in t:
        return "3.1.1"
    if "3.1 details of outward supplies" in t:
        return "3.1"
    if "3.2 out of supplies made" in t:
        return "3.2"
    if "4 eligible itc" in t:
        return "4"
    if "5.1 interest and late fee" in t:
        return "5.1"
    if "5 values of exempt" in t or "5 exempt" in t:
        return "5"
    if "6.1 payment of tax" in t:
        return "6.1"
    return None


def _detect_gstr3b_section(rows: List[List[str]], current: Optional[str]) -> Optional[str]:
    """Return the section identifier for a table by scanning its first rows.

    Only the first few rows are examined for efficiency. The detection uses
    ``_detect_section_from_text`` to match full phrases rather than bare numbers
    (which can be confused with tax values).
    """
    snippet = " ".join(" ".join(r) for r in rows[:4])
    section = _detect_section_from_text(snippet)
    if section:
        return section
    return current


def _find_gstr3b_header(rows: List[List[str]]) -> Optional[tuple[List[str], int]]:
    """Locate the first header row within a table.

    The header is considered to be a row containing one of the description
    keywords.  In some documents the header spans two rows; we attempt to
    merge those as well.  Returns ``(header_row, start_index)`` where
    ``start_index`` points to the first data row following the header.
    """
    limit = min(8, len(rows))
    width = len(rows[0]) if rows else 0
    for idx in range(limit):
        row_key = _normalize_key(" ".join(rows[idx]))
        if any(tok in row_key for tok in ["natureofsupplies", "details", "description", "descripti"]):
            return rows[idx], idx + 1
        if idx + 1 < len(rows):
            merged = [f"{rows[idx][i]} {rows[idx + 1][i]}".strip() for i in range(width)]
            merged_key = _normalize_key(" ".join(merged))
            if any(tok in merged_key for tok in ["natureofsupplies", "details", "description", "descripti"]):
                return merged, idx + 2
    return None


def _gstr3b_col_map(header: List[str]) -> dict[str, Optional[int]]:
    mapping: dict[str, Optional[int]] = {col: None for col in GSTR3B_OUTPUT_COLUMNS}
    for idx, col in enumerate(header):
        key = _normalize_key(col)
        if key in DROP_COLUMNS:
            continue
        if mapping["Description"] is None and any(x in key for x in ["natureofsupplies", "details", "description", "descripti"]):
            mapping["Description"] = idx
            continue
        if mapping["Value"] is None and any(x in key for x in ["totaltaxablevalue", "taxablevalue", "value"]):
            mapping["Value"] = idx
            continue
        if mapping["Integrated Tax"] is None and (("integrated" in key and "tax" in key) or "igst" in key):
            mapping["Integrated Tax"] = idx
            continue
        if mapping["Central Tax"] is None and (("central" in key and "tax" in key) or "cgst" in key):
            mapping["Central Tax"] = idx
            continue
        if mapping["State/UT Tax"] is None and ((("state" in key or "ut" in key) and "tax" in key) or "sgst" in key or "statetax" in key or "stateuttax" in key):
            mapping["State/UT Tax"] = idx
            continue
        if mapping["Cess"] is None and "cess" in key:
            mapping["Cess"] = idx

    if mapping["Description"] is None:
        mapping["Description"] = 0
    return mapping


def _extract_payment_row(row: List[str], group_label: str) -> Optional[List[str]]:
    desc = _clean_gstr3b_description(row[0] if row else "")
    key = _normalize_key(desc)
    if not any(t in key for t in ["integratedtax", "centraltax", "stateuttax", "statetax", "uttax", "cess"]):
        return None

    # Choose first numeric as tax payable in payment table rows.
    nums = [_clean_gstr3b_number(v) for v in row[1:]]
    first_num = next((n for n in nums if n not in {"", "0"}), "0")

    out = [f"{group_label} {desc}".strip(), "0", "0", "0", "0", "0"]
    if "integratedtax" in key:
        out[2] = first_num
    elif "centraltax" in key:
        out[3] = first_num
    elif "state" in key or "ut" in key:
        out[4] = first_num
    elif "cess" in key:
        out[5] = first_num
    return out


def _find_section_positions(pdf: pdfplumber.PDF) -> List[tuple[str, int, float]]:
    """Return a list of (section_number, page_index, y_top) sorted by page/y.

    We look for the full textual header first (e.g. "3.1 Details of Outward
    supplies"). When that fails we fall back to the bare section number.  The
    y-coordinates come from ``page.search`` result and are measured from the
    top of the page (pdfplumber coordinate system).
    """
    positions: List[tuple[str, int, float]] = []
    for page_idx, page in enumerate(pdf.pages):
        page_text = (page.extract_text() or "").lower()
        for sec_num, sec_title in GSTR3B_SECTIONS:
            # search using explicit phrase
            matches = []
            try:
                if sec_title.lower() in page_text:
                    matches = page.search(sec_title, regex=False)
                else:
                    matches = page.search(sec_num, regex=False)
            except Exception:
                # some dummy pages in tests may not implement search
                matches = []
            for m in matches:
                positions.append((sec_num, page_idx, m.get("top", 0)))
    positions.sort(key=lambda t: (t[1], t[2]))
    return positions


def _extract_section_headers_with_text(pdf: pdfplumber.PDF) -> dict[tuple[int, float], str]:
    """Extract section header text with their Y-coordinates.
    
    Returns a dict mapping (page_idx, y_top) to the full header text.
    This is used to match headers with their corresponding tables.
    """
    headers: dict[tuple[int, float], str] = {}
    
    for page_idx, page in enumerate(pdf.pages):
        text = page.extract_text() or ""
        lines = text.split("\n")
        
        # extract character offsets for each line
        char_count = 0
        for line in lines:
            stripped = line.strip()
            if not stripped:
                char_count += len(line) + 1
                continue
            
            # check if line matches a section header pattern
            is_header = False
            header_text = None
            
            for sec_num, sec_title in GSTR3B_SECTIONS:
                if stripped.lower().startswith(sec_num.lower()):
                    is_header = True
                    header_text = stripped
                    break
            
            if is_header and header_text:
                # find Y coordinate of this line using word_margin scan
                try:
                    line_search = page.search(header_text, regex=False)
                    if line_search:
                        y_top = line_search[0].get("top", 0)
                        headers[(page_idx, y_top)] = header_text
                except Exception:
                    pass
            
            char_count += len(line) + 1
    
    return headers


def _camelot_extract_section_tables(
    file_path: Path, coords: List[tuple[str, int, float]], pdf: pdfplumber.PDF
) -> List[tuple[str, str, List[List[str]]]]:
    """Use Camelot to pull tables from each section region.

    Returns a list of tuples ``(section_number, header_text, rows)`` where ``rows`` is the
    raw table data (list of lists of strings).  If Camelot is unavailable or
    fails we propagate the exception so the caller can fall back to the
    original extraction method.
    """
    if camelot is None:
        raise RuntimeError("Camelot not installed")

    # extract headers with their positions
    headers_map = _extract_section_headers_with_text(pdf)
    
    # build a lookup: section_number -> header_text from GSTR3B_SECTIONS
    sec_to_title: dict[str, str] = {sec: title for sec, title in GSTR3B_SECTIONS}

    tables_by_section: List[tuple[str, str, List[List[str]]]] = []

    for idx, (sec, page_idx, y_start) in enumerate(coords):
        page = pdf.pages[page_idx]
        # determine bottom of crop region; if next section is on same page use its
        # y coordinate, otherwise use page bottom
        if idx + 1 < len(coords) and coords[idx + 1][1] == page_idx:
            y_end = coords[idx + 1][2] - 1  # just above next header
        else:
            y_end = page.height

        # convert pdfplumber coords (origin top) to camelot coords (origin bottom)
        top = page.height - y_start
        bottom = page.height - y_end
        left = 0
        right = page.width
        area = f"{left},{top},{right},{bottom}"

        try:
            camelot_tables = camelot.read_pdf(
                str(file_path),
                flavor="lattice",
                pages=str(page_idx + 1),
                table_areas=[area],
            )
        except Exception as exc:
            # propagate so caller can log/warn and fallback later
            raise

        # get header text for this section
        header_text = sec_to_title.get(sec, sec)

        for table in camelot_tables:
            df_table = table.df.fillna("")
            # convert DataFrame into list-of-lists of normalized strings
            rows: List[List[str]] = []
            for r in df_table.values.tolist():
                rows.append([_normalize_text(c) for c in r])
            tables_by_section.append((sec, header_text, rows))

    return tables_by_section


def _extract_gstr3b_rows(pdf: pdfplumber.PDF, file_name: str, file_path: Path | None = None) -> pd.DataFrame:
    """Extract all rows from 3.1 through 6.1 and normalise them.

    The implementation has two modes:
    
    * **Camelot mode** – if ``camelot`` is installed *and* a real ``file_path``
      is supplied we first locate section headings, crop the page and hand the
      area off to Camelot.  Each section is processed independently and a
      header row is inserted before its table.
    * **legacy mode** – falls back to the previous pdfplumber-only code.  This
      path is exercised when Camelot isn't available, when Camelot extraction
      raises an error, or when the section detector fails to find any headers.

    The rest of the docstring from the original version still applies.
    """
    all_rows: List[List[str]] = []
    seen_rows: set[tuple[str, ...]] = set()
    total_tables = 0
    valid_tables = 0

    current_section: Optional[str] = None
    started = False
    payment_group = ""

    # attempt Camelot-based, section‑aware extraction first
    tables_by_section: List[tuple[str, str, List[List[str]]]] = []
    if camelot is not None and file_path is not None:
        try:
            coords = _find_section_positions(pdf)
            if coords:
                tables_by_section = _camelot_extract_section_tables(file_path, coords, pdf)
                total_tables = len(tables_by_section)
        except Exception as exc:
            print(f"[WARN] Camelot extraction failed for {file_name}: {exc}. Falling back to pdfplumber.")
            tables_by_section = []

    if tables_by_section:
        # process each section independently
        prev_section: Optional[str] = None
        for section, header_text, rows in tables_by_section:
            # insert section header row before any data for that section
            if section != prev_section:
                all_rows.append([header_text, "", "", "", "", ""])
                prev_section = section
            # treat the rows as if they were a single pdfplumber table
            # reuse the old loop logic to normalise them
            current_section = section
            if section == "3.1":
                started = True

            # preserve header detection inside the cropped chunk
            found = _find_gstr3b_header(rows)
            if not found:
                continue
            header, data_start = found
            col_map = _gstr3b_col_map(header)
            valid_tables += 1
            header_sig = tuple(_normalize_key(c) for c in header)

            for raw_row in rows[data_start:]:
                if any(_normalize_key(cell) in GSTR3B_META_SKIP for cell in raw_row):
                    continue
                if tuple(_normalize_key(c) for c in raw_row) == header_sig:
                    continue

                # perform same mapping rules as legacy code
                if current_section == "6.1":
                    first = _normalize_text(raw_row[0]).lower()
                    if first.startswith("(a)"):
                        payment_group = "(A) Other than reverse charge"
                        continue
                    if first.startswith("(b)"):
                        payment_group = "(B) Reverse charge and supplies made u/s 9(5)"
                        continue
                    tax_indices: dict[str, int] = {}
                    header_keys = [_normalize_key(c) for c in header]
                    for idx, key in enumerate(header_keys):
                        if ("integrated" in key and "tax" in key) or "igst" in key:
                            tax_indices["Integrated Tax"] = idx
                        elif ("central" in key and "tax" in key) or "cgst" in key:
                            tax_indices["Central Tax"] = idx
                        elif (("state" in key or "ut" in key) and "tax" in key) or "sgst" in key or "statetax" in key or "stateuttax" in key:
                            tax_indices["State/UT Tax"] = idx
                        elif "cess" in key:
                            tax_indices["Cess"] = idx
                    desc = _clean_gstr3b_description(raw_row[0])
                    out_row = [desc, "0", "0", "0", "0", "0"]
                    if payment_group:
                        out_row[0] = f"{payment_group} {desc}".strip()
                    for col_name, idx in tax_indices.items():
                        if idx < len(raw_row):
                            out_row[GSTR3B_OUTPUT_COLUMNS.index(col_name)] = _clean_gstr3b_number(raw_row[idx])
                else:
                    desc_idx = col_map.get("Description")
                    desc = _clean_gstr3b_description(raw_row[desc_idx]) if desc_idx is not None and desc_idx < len(raw_row) else ""
                    out_row = [desc]
                    for col_name in GSTR3B_OUTPUT_COLUMNS[1:]:
                        idx = col_map.get(col_name)
                        val = raw_row[idx] if idx is not None and idx < len(raw_row) else ""
                        out_row.append(_clean_gstr3b_number(val))

                    if current_section == "3.2":
                        out_row[1] = out_row[1] or "0"
                    elif current_section == "4":
                        out_row[1] = "0"
                    elif current_section == "5":
                        total = 0.0
                        for cell in raw_row[1:]:
                            n = _clean_gstr3b_number(cell)
                            try:
                                total += float(n)
                            except Exception:
                                pass
                        if float(total).is_integer():
                            total_str = str(int(total))
                        else:
                            total_str = str(total).rstrip('0').rstrip('.')
                        out_row = [desc, total_str, "0", "0", "0", "0"]
                    elif current_section == "5.1":
                        pass

                out_row = out_row[:6]
                while len(out_row) < 6:
                    out_row.append("0")

                desc_norm = _normalize_text(out_row[0])
                if not desc_norm or _is_broken_gstr3b_row(desc_norm):
                    continue

                row_key = tuple(_normalize_text(v).lower() for v in out_row)
                if row_key in seen_rows:
                    continue
                seen_rows.add(row_key)
                all_rows.append(out_row)

            # add blank spacer row after section's tables
            all_rows.append(["", "", "", "", "", ""])

        # after Camelot branch we can construct DataFrame directly
        if not all_rows:
            return pd.DataFrame(columns=GSTR3B_OUTPUT_COLUMNS)
        df = pd.DataFrame(all_rows, columns=GSTR3B_OUTPUT_COLUMNS)
        df["Description"] = df["Description"].astype(str).str.strip()
        df = df[df["Description"] != ""]
        return df.reset_index(drop=True)

    # legacy path follows (unchanged)
    for page in pdf.pages:
        page_text = (page.extract_text() or "").lower()

        # update section from entire page text
        sec = _detect_section_from_text(page_text)
        if sec:
            current_section = sec
            if sec == "3.1":
                started = True

        # start when we first see 3.1 phrase anywhere
        if not started and "3.1 details of outward supplies" in page_text:
            started = True
            current_section = "3.1"

        # stop after encountering footer markers
        if started and any(stop_word in page_text for stop_word in GSTR3B_STOP_WORDS):
            break

        tables = page.extract_tables(table_settings=TABLE_SETTINGS) or []
        total_tables += len(tables)

        for table in tables:
            rows = [[_normalize_text(cell) for cell in row] for row in table if row is not None]
            rows = [r for r in rows if any(cell != "" for cell in r)]
            if len(rows) < 2:
                continue

            width = max(len(r) for r in rows)
            rows = [r + [""] * (width - len(r)) for r in rows]

            sec = _detect_gstr3b_section(rows, current_section)
            if sec is not None:
                current_section = sec
                if sec == "3.1":
                    started = True

            if not started:
                continue
            if current_section not in {"3.1", "3.1.1", "3.2", "4", "5", "5.1", "6.1"}:
                continue

            found = _find_gstr3b_header(rows)
            if not found:
                continue
            header, data_start = found
            col_map = _gstr3b_col_map(header)
            valid_tables += 1

            header_sig = tuple(_normalize_key(c) for c in header)

            for raw_row in rows[data_start:]:
                if any(_normalize_key(cell) in GSTR3B_META_SKIP for cell in raw_row):
                    continue
                if tuple(_normalize_key(c) for c in raw_row) == header_sig:
                    continue

                if current_section == "6.1":
                    first = _normalize_text(raw_row[0]).lower()
                    if first.startswith("(a)"):
                        payment_group = "(A) Other than reverse charge"
                        continue
                    if first.startswith("(b)"):
                        payment_group = "(B) Reverse charge and supplies made u/s 9(5)"
                        continue
                    # map specific tax columns by header indices
                    tax_indices: dict[str, int] = {}
                    header_keys = [_normalize_key(c) for c in header]
                    for idx, key in enumerate(header_keys):
                        if ("integrated" in key and "tax" in key) or "igst" in key:
                            tax_indices["Integrated Tax"] = idx
                        elif ("central" in key and "tax" in key) or "cgst" in key:
                            tax_indices["Central Tax"] = idx
                        elif (("state" in key or "ut" in key) and "tax" in key) or "sgst" in key or "statetax" in key or "stateuttax" in key:
                            tax_indices["State/UT Tax"] = idx
                        elif "cess" in key:
                            tax_indices["Cess"] = idx
                    desc = _clean_gstr3b_description(raw_row[0])
                    out_row = [desc, "0", "0", "0", "0", "0"]
                    if payment_group:
                        out_row[0] = f"{payment_group} {desc}".strip()
                    for col_name, idx in tax_indices.items():
                        if idx < len(raw_row):
                            out_row[GSTR3B_OUTPUT_COLUMNS.index(col_name)] = _clean_gstr3b_number(raw_row[idx])
                else:
                    desc_idx = col_map.get("Description")
                    desc = _clean_gstr3b_description(raw_row[desc_idx]) if desc_idx is not None and desc_idx < len(raw_row) else ""
                    out_row = [desc]
                    for col_name in GSTR3B_OUTPUT_COLUMNS[1:]:
                        idx = col_map.get(col_name)
                        val = raw_row[idx] if idx is not None and idx < len(raw_row) else ""
                        out_row.append(_clean_gstr3b_number(val))

                    if current_section == "3.2":
                        out_row[1] = out_row[1] or "0"
                    elif current_section == "4":
                        out_row[1] = "0"
                    elif current_section == "5":
                        total = 0.0
                        for cell in raw_row[1:]:
                            n = _clean_gstr3b_number(cell)
                            try:
                                total += float(n)
                            except Exception:
                                pass
                        # format total without unnecessary decimal when whole number
                        if float(total).is_integer():
                            total_str = str(int(total))
                        else:
                            total_str = str(total).rstrip('0').rstrip('.')
                        out_row = [desc, total_str, "0", "0", "0", "0"]
                    elif current_section == "5.1":
                        # interest table mapping by position: assume first column desc,
                        # subsequent columns correspond to taxes in sequence
                        # value column not used
                        # if header contains tax names, col_map already handled earlier
                        pass

                out_row = out_row[:6]
                while len(out_row) < 6:
                    out_row.append("0")

                desc_norm = _normalize_text(out_row[0])
                if not desc_norm or _is_broken_gstr3b_row(desc_norm):
                    continue

                row_key = tuple(_normalize_text(v).lower() for v in out_row)
                if row_key in seen_rows:
                    continue
                seen_rows.add(row_key)
                all_rows.append(out_row)

    print(f"[INFO] Tables detected: {file_name} tables={total_tables}, valid_tables={valid_tables}, rows_collected={len(all_rows)}")

    if not all_rows and total_tables > 0:
        # fallback to generic extraction if nothing matched
        generic_df = _extract_document_rows(pdf, file_name)
        if not generic_df.empty:
            gen_map = _gstr3b_col_map(list(generic_df.columns))
            for _, row in generic_df.iterrows():
                out_row: List[str] = []
                for col_name in GSTR3B_OUTPUT_COLUMNS:
                    idx = gen_map.get(col_name)
                    val = row.iloc[idx] if idx is not None and idx < len(row) else ""
                    if col_name == "Description":
                        out_row.append(_clean_gstr3b_description(val))
                    else:
                        out_row.append(_clean_gstr3b_number(val))
                out_row = out_row[:6]
                while len(out_row) < 6:
                    out_row.append("0")
                desc_norm = _normalize_text(out_row[0])
                if not desc_norm or _is_broken_gstr3b_row(desc_norm):
                    continue
                key = tuple(_normalize_text(v).lower() for v in out_row)
                if key in seen_rows:
                    continue
                seen_rows.add(key)
                all_rows.append(out_row)

    if not all_rows:
        return pd.DataFrame(columns=GSTR3B_OUTPUT_COLUMNS)

    df = pd.DataFrame(all_rows, columns=GSTR3B_OUTPUT_COLUMNS)
    df["Description"] = df["Description"].astype(str).str.strip()
    df = df[df["Description"] != ""]
    return df.reset_index(drop=True)


def process_gstr3b_pdf(file_path: Path) -> ParsedPDF:
    # Prefer OCR-based extraction, but fall back to table-based extraction
    # Prefer PyMuPDF text extraction first (no OCR)
    try:
        df, sheet_name = _extract_gstr3b_rows_fitz(file_path)
        if df.empty:
            raise ValueError("Empty extraction from PyMuPDF")
        rows_extracted = len(df)
        print(f"[INFO] PyMuPDF Rows extracted: {file_path.name} rows={rows_extracted}")
        return ParsedPDF(gst_type="GSTR-3B", month=sheet_name, dataframe=df, rows_extracted=rows_extracted)
    except Exception as e:
        # fallback to existing pdfplumber table extraction
        print(f"[WARN] PyMuPDF extraction failed for {file_path.name}: {e}. Falling back to table extraction.")
        try:
            with pdfplumber.open(file_path) as pdf:
                full_text = "\n".join((page.extract_text() or "") for page in pdf.pages)
                month = _extract_month_name(full_text)
                if not month:
                    sheet_name = "Unknown"
                else:
                    financial_year = _extract_financial_year(full_text)
                    sheet_name = _build_sheet_name(month, financial_year, full_text)
                dataframe = _extract_gstr3b_rows(pdf, file_path.name, file_path)
        except Exception as exc:
            raise ValueError(f"Fallback extraction failure in {file_path.name}") from exc

        if dataframe.empty:
            raise ValueError(f"Empty tables in {file_path.name} after fallback extraction")

        rows_extracted = len(dataframe)
        print(f"[INFO] Table Rows extracted (fallback): {file_path.name} rows={rows_extracted}")
        return ParsedPDF(gst_type="GSTR-3B", month=sheet_name, dataframe=dataframe, rows_extracted=rows_extracted)
