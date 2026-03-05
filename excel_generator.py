from __future__ import annotations

import os
import re
import tempfile
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List
from zipfile import BadZipFile

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HEADER_FONT = Font(bold=True, color="FFFFFF")
HEADER_FILL = PatternFill(fill_type="solid", start_color="0F4C81", end_color="0F4C81")
SECTION_FONT = Font(bold=True, size=12, color="000000")
SECTION_FILL = PatternFill(fill_type="solid", start_color="E8E8E8", end_color="E8E8E8")
THIN_BORDER = Border(
    left=Side(style="thin", color="D9D9D9"),
    right=Side(style="thin", color="D9D9D9"),
    top=Side(style="thin", color="D9D9D9"),
    bottom=Side(style="thin", color="D9D9D9"),
)
CURRENCY_FORMAT = '"₹"#,##0.00'
DROP_COLUMNS = {"noofrecords", "documenttype"}
SKIP_ROW_WORDS = {"financial", "gstin", "legal", "trade", "arn", "address", "period", "year", "tax period"}
SKIP_COL_WORDS = {"financial", "gstin", "legal", "trade", "arn", "address", "period", "year"}

_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _get_lock(path: Path) -> threading.Lock:
    key = str(path.resolve()).lower()
    with _LOCKS_GUARD:
        if key not in _LOCKS:
            _LOCKS[key] = threading.Lock()
        return _LOCKS[key]


def _normalize_key(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def _canonical_col_name(column: object) -> str:
    key = _normalize_key(column)
    if "description" in key or "natureofsupplies" in key or key == "details":
        return "Description"
    if "integrated" in key and "tax" in key:
        return "Integrated Tax"
    if "central" in key and "tax" in key:
        return "Central Tax"
    if ("state" in key or "ut" in key) and "tax" in key:
        return "State/UT Tax"
    if key == "cess" or ("cess" in key and "tax" in key):
        return "Cess"
    if "value" in key:
        return "Value"
    return str(column)


def _normalize_numeric_like(text: str) -> str:
    raw = text.strip()
    raw = re.sub(r"^[A-Za-z]\s+", "", raw)
    compact = raw.replace(",", "")
    if re.fullmatch(r"-?\d+(?:\.\d+)?", compact):
        return f"{float(compact):.6f}"
    return re.sub(r"\s+", " ", raw).strip().lower()


def _sanitize_dataframe(dataframe: pd.DataFrame) -> pd.DataFrame:
    df = dataframe.copy().fillna("")
    if df.empty:
        return df

    renamed = {col: _canonical_col_name(col) for col in df.columns}
    df = df.rename(columns=renamed)
    df = df.T.groupby(level=0, sort=False).agg(lambda col: next((v for v in col if str(v).strip() != ""), "")).T

    desc_candidates = [col for col in df.columns if "description" in _normalize_key(col)]
    if desc_candidates:
        desc_col = desc_candidates[0]
        start_idx = list(df.columns).index(desc_col)
        df = df.iloc[:, start_idx:]
        if desc_col != "Description":
            df = df.rename(columns={desc_col: "Description"})
    else:
        first_col = df.columns[0]
        if first_col != "Description":
            df = df.rename(columns={first_col: "Description"})

    keep_cols = [col for col in df.columns if _normalize_key(col) not in DROP_COLUMNS]
    df = df[keep_cols]

    filtered_cols = []
    for col in df.columns:
        key = _normalize_key(col)
        if col == "Description":
            filtered_cols.append(col)
            continue
        if not key:
            continue
        if any(word in key for word in SKIP_COL_WORDS):
            continue
        if re.fullmatch(r"\d{4}\d{2}", key) or re.fullmatch(r"\d{4}\d{4}", key):
            continue
        if re.fullmatch(r"[0-9a-z]{15}", key):
            continue
        filtered_cols.append(col)
    df = df[filtered_cols]

    if "Description" in df.columns:
        df["Description"] = df["Description"].astype(str).str.strip()
        df = df[df["Description"] != ""]
        df = df[~df["Description"].str.lower().apply(lambda x: any(word in x for word in SKIP_ROW_WORDS))]

    if df.empty:
        return df

    df = df.loc[:, (df.astype(str).apply(lambda col: col.str.strip()).ne("")).any(axis=0)]
    if "Description" not in df.columns:
        return pd.DataFrame()

    def _row_key(series: pd.Series) -> str:
        return "|".join(_normalize_numeric_like(str(v)) for v in series.tolist())

    keys = df.apply(_row_key, axis=1)
    df = df.loc[~keys.duplicated()].reset_index(drop=True)
    return df


def _sheet_sort_key(sheet_name: str):
    try:
        return datetime.strptime(sheet_name, "%B_%Y")
    except ValueError:
        return datetime.max


def _safe_sheet_name(sheet_name: str) -> str:
    safe = re.sub(r"[:\\/?*\[\]]", "_", sheet_name).strip()
    return safe[:31] if safe else "Sheet1"


def _to_number(text: object):
    value = str(text).replace(",", "").strip()
    if re.fullmatch(r"-?\d+(?:\.\d+)?", value):
        return float(value)
    return text


def _is_numeric_like(text: object) -> bool:
    if isinstance(text, (int, float)):
        return True
    value = str(text).replace(",", "").strip()
    return bool(re.fullmatch(r"-?\d+(?:\.\d+)?", value))


def _format_sheet(worksheet) -> None:
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions

    for cell in worksheet[1]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL

    for row in worksheet.iter_rows(min_row=1, max_row=worksheet.max_row, min_col=1, max_col=worksheet.max_column):
        non_empty = [cell for cell in row if cell.value not in (None, "")]

        for cell in row:
            cell.border = THIN_BORDER
            if cell.row > 1 and _is_numeric_like(cell.value):
                cell.value = _to_number(cell.value)
                if isinstance(cell.value, (int, float)):
                    cell.number_format = CURRENCY_FORMAT

        # detect section header rows: only first cell has content AND it starts with digit.section pattern
        if row[0].row > 1 and len(non_empty) == 1:
            first_val = str(row[0].value or "").strip()
            # section headers start with patterns like "3.1", "3.1.1", "4", "5.1", "6.1"
            if re.match(r"^\d+(?:\.\d+)*", first_val):
                row[0].font = SECTION_FONT
                row[0].fill = SECTION_FILL
                for cell in row:
                    cell.fill = SECTION_FILL

    for col_index in range(1, worksheet.max_column + 1):
        letter = get_column_letter(col_index)
        max_len = max(len(str(cell.value)) if cell.value is not None else 0 for cell in worksheet[letter])
        worksheet.column_dimensions[letter].width = min(max(12, max_len + 2), 54)


def write_monthly_excel(month_map: Dict[str, List[pd.DataFrame]], output_path: Path) -> bool:
    if not month_map:
        return False

    output_path.parent.mkdir(parents=True, exist_ok=True)
    lock = _get_lock(output_path)

    with lock:
        existing: Dict[str, pd.DataFrame] = {}
        if output_path.exists():
            try:
                book = load_workbook(output_path)
                sheet_names = list(book.sheetnames)
                book.close()
                for sheet in sheet_names:
                    loaded = pd.read_excel(output_path, sheet_name=sheet, dtype=str).fillna("")
                    existing[sheet] = _sanitize_dataframe(loaded)
            except (BadZipFile, KeyError, OSError, ValueError):
                print(f"[WARN] Corrupted workbook detected, rebuilding: {output_path}")
                try:
                    output_path.unlink(missing_ok=True)
                except OSError:
                    pass

        merged: Dict[str, pd.DataFrame] = {}
        merged.update(existing)

        for month, frames in month_map.items():
            sheet_name = _safe_sheet_name(month)
            new_data = pd.concat(frames, ignore_index=True, sort=False).fillna("")
            new_data = _sanitize_dataframe(new_data)
            if new_data.empty:
                continue

            if sheet_name in merged:
                merged[sheet_name] = pd.concat([merged[sheet_name], new_data], ignore_index=True, sort=False).fillna("")
                merged[sheet_name] = _sanitize_dataframe(merged[sheet_name])
            else:
                merged[sheet_name] = new_data

        if not merged:
            return False

        fd, tmp_name = tempfile.mkstemp(suffix=".xlsx", dir=str(output_path.parent))
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            with pd.ExcelWriter(tmp_path, engine="openpyxl") as writer:
                for sheet in sorted(merged.keys(), key=_sheet_sort_key):
                    clean = _sanitize_dataframe(merged[sheet])
                    if clean.empty:
                        continue
                    clean.to_excel(writer, sheet_name=sheet, index=False)
                    _format_sheet(writer.book[sheet])

            os.replace(tmp_path, output_path)
        finally:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass

    print(f"[INFO] Excel generated: {output_path}")
    return True
