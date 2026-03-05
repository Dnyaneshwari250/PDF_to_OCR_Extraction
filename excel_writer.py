from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List

import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


HEADER_FILL = PatternFill(start_color="0F4C81", end_color="0F4C81", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)
CURRENCY_FORMAT = "#,##0.00"


def _sanitize_sheet_name(sheet_name: str) -> str:
    clean = re.sub(r"[:\\/?*\[\]]", "_", sheet_name).strip()
    return clean[:31] if clean else "Sheet1"


def _sort_sheet_keys(keys: List[str]) -> List[str]:
    def sort_key(value: str):
        try:
            return datetime.strptime(value, "%B_%Y")
        except ValueError:
            return datetime.max

    return sorted(keys, key=sort_key)


def _format_worksheet(worksheet) -> None:
    if worksheet.max_row == 0:
        return

    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions

    for cell in worksheet[1]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL

    for column_index in range(1, worksheet.max_column + 1):
        column_letter = get_column_letter(column_index)
        max_length = 0
        for cell in worksheet[column_letter]:
            value = "" if cell.value is None else str(cell.value)
            max_length = max(max_length, len(value))
        worksheet.column_dimensions[column_letter].width = min(max(max_length + 2, 12), 48)

    for row in worksheet.iter_rows(min_row=2, max_row=worksheet.max_row, min_col=1, max_col=worksheet.max_column):
        for cell in row:
            if isinstance(cell.value, (int, float)):
                cell.number_format = CURRENCY_FORMAT


def write_monthly_excel(month_map: Dict[str, List[pd.DataFrame]], output_path: Path) -> bool:
    if not month_map:
        return False

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        for month_sheet in _sort_sheet_keys(list(month_map.keys())):
            dataframe = pd.concat(month_map[month_sheet], ignore_index=True)
            dataframe = dataframe.drop_duplicates().reset_index(drop=True)

            sheet_name = _sanitize_sheet_name(month_sheet)
            dataframe.to_excel(writer, sheet_name=sheet_name, index=False)
            worksheet = writer.book[sheet_name]
            _format_worksheet(worksheet)

    return True
