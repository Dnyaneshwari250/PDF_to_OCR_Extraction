from __future__ import annotations

from pathlib import Path

from openpyxl.styles import Alignment

from app.core.constants import GSTR3B_61_DATA_HEADERS, GSTR3B_61_HEADERS_ROW1, GSTR3B_61_HEADERS_ROW2, GSTR3B_GENERIC_HEADERS
from app.domain.models import ParsedReturn
from app.excel.styles import ALIGN_CENTER, ALIGN_LEFT, ALIGN_RIGHT, FONT_BOLD, apply_grid
from app.excel.workbook import load_or_create_workbook, replace_sheet


def _write_generic_table(ws, row: int, headers: list[str], rows) -> int:
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=col_idx, value=header)
        cell.font = FONT_BOLD
        cell.alignment = ALIGN_CENTER
    apply_grid(ws, row, row, 1, len(headers))
    row += 1

    start = row
    for item in rows:
        for col_idx, value in enumerate(item.cells, start=1):
            cell = ws.cell(row=row, column=col_idx, value=value if value != "" else None)
            if col_idx == 1:
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=item.indent)
                if item.row_type in {"group", "total"}:
                    cell.font = FONT_BOLD
            else:
                cell.alignment = ALIGN_RIGHT
        row += 1

    if row > start:
        apply_grid(ws, start, row - 1, 1, len(headers))
    return row


def _write_61_table(ws, row: int, rows) -> int:
    for col_idx, header in enumerate(GSTR3B_61_HEADERS_ROW1, start=1):
        cell = ws.cell(row=row, column=col_idx, value=header if header else None)
        cell.font = FONT_BOLD
        cell.alignment = ALIGN_CENTER

    for col_idx, header in enumerate(GSTR3B_61_HEADERS_ROW2, start=1):
        cell = ws.cell(row=row + 1, column=col_idx, value=header if header else None)
        cell.font = FONT_BOLD
        cell.alignment = ALIGN_CENTER

    ws.merge_cells(start_row=row, start_column=1, end_row=row + 1, end_column=1)
    ws.merge_cells(start_row=row, start_column=2, end_row=row + 1, end_column=2)
    ws.merge_cells(start_row=row, start_column=3, end_row=row + 1, end_column=3)
    ws.merge_cells(start_row=row, start_column=4, end_row=row + 1, end_column=4)
    ws.merge_cells(start_row=row, start_column=5, end_row=row, end_column=8)
    ws.merge_cells(start_row=row, start_column=9, end_row=row + 1, end_column=9)
    ws.merge_cells(start_row=row, start_column=10, end_row=row + 1, end_column=10)
    ws.merge_cells(start_row=row, start_column=11, end_row=row + 1, end_column=11)

    apply_grid(ws, row, row + 1, 1, 11)
    row += 2

    start = row
    for item in rows:
        for col_idx, value in enumerate(item.cells, start=1):
            cell = ws.cell(row=row, column=col_idx, value=value if value != "" else None)
            if col_idx == 1:
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=item.indent)
                if item.row_type in {"group", "total"}:
                    cell.font = FONT_BOLD
            else:
                cell.alignment = ALIGN_RIGHT
        row += 1

    if row > start:
        apply_grid(ws, start, row - 1, 1, 11)
    return row


def write_gstr3b_workbook(output_path: Path, parsed: ParsedReturn) -> Path:
    wb = load_or_create_workbook(output_path)
    ws = replace_sheet(wb, parsed.sheet_name)

    col_widths = [44, 15, 18, 16, 15, 12, 12, 12, 15, 17, 17]
    for idx, width in enumerate(col_widths, start=1):
        ws.column_dimensions[chr(64 + idx)].width = width

    row = 1
    ws.cell(row=row, column=1, value=f"GSTR-3B - {parsed.sheet_name} ({parsed.source_file})")
    ws.cell(row=row, column=1).font = FONT_BOLD
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=11)
    row += 2

    for section in parsed.sections:
        ws.cell(row=row, column=1, value=section.title)
        ws.cell(row=row, column=1).font = FONT_BOLD
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=11)
        row += 1

        if section.code == "6.1":
            row = _write_61_table(ws, row, section.rows)
        elif section.code in {"BREAKUP", "VERIFICATION"}:
            for item in section.rows:
                ws.cell(row=row, column=1, value=item.cells[0])
                ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=11)
                row += 1
        else:
            row = _write_generic_table(ws, row, GSTR3B_GENERIC_HEADERS, section.rows)

        row += 1

    ws.freeze_panes = "A4"
    wb.save(output_path)
    return output_path
