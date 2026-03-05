from __future__ import annotations

import io
import re
from dataclasses import dataclass
from typing import Dict, List, Optional

import pandas as pd
import pdfplumber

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

DROP_COLUMNS = {"noofrecords", "documenttype"}
KNOWN_COLUMNS = {
    "description": "Description",
    "value": "Value",
    "totaltaxablevalue": "Value",
    "integratedtax": "Integrated Tax",
    "centraltax": "Central Tax",
    "stateuttax": "State/UT Tax",
    "statetax": "State/UT Tax",
    "uttax": "State/UT Tax",
    "cess": "Cess",
}


@dataclass
class ExtractionResult:
    gst_type: str
    month: str
    financial_year: Optional[str]
    dataframe: pd.DataFrame


def _clean_text(value: object) -> str:
    if value is None:
        return ""
    text = str(value).replace("\n", " ").replace("\r", " ").replace("₹", "").strip()
    return re.sub(r"\s+", " ", text)


def _normalize_key(value: str) -> str:
    value = _clean_text(value).lower()
    return re.sub(r"[^a-z0-9]+", "", value)


def _parse_amount(value: object) -> Optional[float]:
    text = _clean_text(value)
    if not text or text in {"-", "--", "na", "n/a"}:
        return None
    text = text.replace(",", "")
    if re.fullmatch(r"\(?\d+(?:\.\d+)?\)?", text):
        if text.startswith("(") and text.endswith(")"):
            return -float(text[1:-1])
        return float(text)
    return None


def _make_unique_headers(headers: List[str]) -> List[str]:
    counts: Dict[str, int] = {}
    unique: List[str] = []
    for header in headers:
        base = _clean_text(header) or "column"
        counts[base] = counts.get(base, 0) + 1
        unique.append(base if counts[base] == 1 else f"{base}_{counts[base]}")
    return unique


def detect_gst_type(text: str) -> Optional[str]:
    lowered = text.lower()
    if "gstr-1" in lowered:
        return "GSTR-1"
    if "gstr-3b" in lowered:
        return "GSTR-3B"
    return None


def _extract_financial_year(text: str) -> Optional[str]:
    match = re.search(r"(?:financial\s*year|year)\s*([0-9]{4}\s*[-/]\s*[0-9]{2,4})", text, re.IGNORECASE)
    if not match:
        return None
    fy = match.group(1).replace("/", "-").replace(" ", "")
    if re.fullmatch(r"\d{4}-\d{4}", fy):
        return fy
    if re.fullmatch(r"\d{4}-\d{2}", fy):
        start = int(fy[:4])
        end = int(f"{str(start)[:2]}{fy[-2:]}")
        return f"{start}-{end}"
    return fy


def _extract_month_name(text: str) -> Optional[str]:
    month_match = re.search(r"(?:tax\s*period|period)\s*([A-Za-z]+)", text, re.IGNORECASE)
    if month_match:
        candidate = month_match.group(1).strip().title()
        if candidate.lower() in MONTHS:
            return candidate

    inline_month = re.search(
        r"(January|February|March|April|May|June|July|August|September|October|November|December)",
        text,
        re.IGNORECASE,
    )
    if inline_month:
        return inline_month.group(1).title()
    return None


def _month_year_from_text(text: str, month_name: str) -> Optional[int]:
    match = re.search(rf"{month_name}\s+([0-9]{{4}})", text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    return None


def build_sheet_name(month_name: str, financial_year: Optional[str], full_text: str) -> str:
    explicit_year = _month_year_from_text(full_text, month_name)
    if explicit_year:
        return f"{month_name}_{explicit_year}"

    if financial_year and re.fullmatch(r"\d{4}-\d{4}", financial_year):
        start_year, end_year = [int(part) for part in financial_year.split("-")]
        month_number = MONTHS.get(month_name.lower())
        if month_number is not None:
            year = start_year if month_number >= 4 else end_year
            return f"{month_name}_{year}"

    return month_name


def _find_header_index(rows: List[List[str]]) -> int:
    header_terms = ["description", "nature", "details", "value", "tax", "cess", "integrated", "central", "state"]
    for idx, row in enumerate(rows[:4]):
        row_text = " ".join(_clean_text(cell).lower() for cell in row if _clean_text(cell))
        hits = sum(term in row_text for term in header_terms)
        if hits >= 2:
            return idx
    return 0


def _map_column_name(raw_name: str) -> Optional[str]:
    normalized = _normalize_key(raw_name)
    if not normalized:
        return None
    if normalized in DROP_COLUMNS:
        return None

    for key, mapped in KNOWN_COLUMNS.items():
        if key in normalized:
            return mapped

    if any(token in normalized for token in ["tax", "value", "interest", "latefee", "amount", "payable", "paid"]):
        return _clean_text(raw_name)

    if any(token in normalized for token in ["description", "nature", "details"]):
        return "Description"

    return None


def _normalize_table(table: List[List[object]]) -> pd.DataFrame:
    rows = [[_clean_text(cell) for cell in row] for row in table if row is not None]
    rows = [row for row in rows if any(cell for cell in row)]
    if not rows:
        return pd.DataFrame()

    max_len = max(len(row) for row in rows)
    rows = [row + [""] * (max_len - len(row)) for row in rows]

    header_idx = _find_header_index(rows)
    headers = _make_unique_headers(rows[header_idx])
    data_rows = rows[header_idx + 1 :]
    if not data_rows:
        return pd.DataFrame()

    df = pd.DataFrame(data_rows, columns=headers)
    df = df.replace("", pd.NA).dropna(how="all")
    if df.empty:
        return pd.DataFrame()

    rename_map: Dict[str, str] = {}
    keep_columns: List[str] = []

    for original in df.columns:
        mapped = _map_column_name(original)
        if mapped is None:
            continue
        keep_columns.append(original)
        rename_map[original] = mapped

    if not keep_columns:
        keep_columns = list(df.columns)
        rename_map = {df.columns[0]: "Description"}
        for col in df.columns[1:]:
            series = df[col]
            if isinstance(series, pd.DataFrame):
                series = series.iloc[:, 0]
            if series.map(_parse_amount).notna().any():
                rename_map[col] = col

    df = df[keep_columns].rename(columns=rename_map)

    if "Description" not in df.columns and len(df.columns) > 0:
        first_col = df.columns[0]
        df = df.rename(columns={first_col: "Description"})

    final_columns: List[str] = []
    seen: set[str] = set()
    for col in df.columns:
        if col not in seen:
            final_columns.append(col)
            seen.add(col)
    df = df[final_columns]

    for col in df.columns:
        if col == "Description":
            df[col] = df[col].fillna("").map(_clean_text)
            continue
        df[col] = df[col].map(_parse_amount)

    numeric_cols = [col for col in df.columns if col != "Description"]
    if numeric_cols:
        df = df[df[numeric_cols].notna().any(axis=1)]

    df = df[df["Description"].astype(str).str.strip() != ""]
    return df.reset_index(drop=True)


def extract_tables_to_dataframe(pdf_bytes: bytes) -> pd.DataFrame:
    frames: List[pd.DataFrame] = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables() or []:
                frame = _normalize_table(table)
                if not frame.empty:
                    frames.append(frame)

    frames = [frame for frame in frames if not frame.empty and frame.notna().any().any()]
    if not frames:
        return pd.DataFrame(columns=["Description", "Value", "Integrated Tax", "Central Tax", "State/UT Tax", "Cess"])

    combined = pd.concat(frames, ignore_index=True)

    if "Description" not in combined.columns:
        combined.insert(0, "Description", "")

    preferred_order = ["Description", "Value", "Integrated Tax", "Central Tax", "State/UT Tax", "Cess"]
    ordered = [col for col in preferred_order if col in combined.columns]
    ordered.extend(col for col in combined.columns if col not in ordered)
    combined = combined[ordered]

    combined = combined.drop_duplicates().reset_index(drop=True)
    return combined


def process_pdf_bytes(pdf_bytes: bytes, filename: str = "") -> ExtractionResult:
    if not pdf_bytes:
        raise ValueError("Empty file received.")

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            all_text = "\n".join((page.extract_text() or "") for page in pdf.pages)
    except Exception as exc:
        raise ValueError(f"Invalid PDF: {filename or 'uploaded file'}") from exc

    gst_type = detect_gst_type(all_text)
    if not gst_type:
        raise ValueError(f"Unable to detect GST return type in {filename or 'uploaded file'}.")

    financial_year = _extract_financial_year(all_text)
    month_name = _extract_month_name(all_text)
    if not month_name:
        raise ValueError(f"Unable to detect tax period month in {filename or 'uploaded file'}.")

    month_sheet = build_sheet_name(month_name, financial_year, all_text)
    dataframe = extract_tables_to_dataframe(pdf_bytes)

    return ExtractionResult(
        gst_type=gst_type,
        month=month_sheet,
        financial_year=financial_year,
        dataframe=dataframe,
    )

