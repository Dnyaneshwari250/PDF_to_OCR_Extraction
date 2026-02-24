from __future__ import annotations

from pathlib import Path

from openpyxl.styles import Alignment

from app.core.constants import GSTR1_HEADERS
from app.domain.models import ParsedReturn
from app.excel.styles import ALIGN_CENTER, ALIGN_LEFT, ALIGN_RIGHT, FONT_BOLD, apply_grid
from app.excel.workbook import load_or_create_workbook, replace_sheet


def write_gstr1_workbook(output_path: Path, parsed: ParsedReturn) -> Path:
    wb = load_or_create_workbook(output_path)
    ws = replace_sheet(wb, parsed.sheet_name)

    col_widths = [42, 14, 14, 15, 15, 15, 15, 12]
    for idx, width in enumerate(col_widths, start=1):
        ws.column_dimensions[chr(64 + idx)].width = width

    row = 1
    ws.cell(row=row, column=1, value=f"GSTR-1 - {parsed.sheet_name} ({parsed.source_file})")
    ws.cell(row=row, column=1).font = FONT_BOLD
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
    row += 2

    for section in parsed.sections:
        ws.cell(row=row, column=1, value=section.title)
        ws.cell(row=row, column=1).font = FONT_BOLD
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
        row += 1

        for col_idx, header in enumerate(GSTR1_HEADERS, start=1):
            cell = ws.cell(row=row, column=col_idx, value=header)
            cell.font = FONT_BOLD
            cell.alignment = ALIGN_CENTER
        apply_grid(ws, row, row, 1, 8)
        row += 1

        start_data = row
        for parsed_row in section.rows:
            for col_idx, value in enumerate(parsed_row.cells, start=1):
                cell = ws.cell(row=row, column=col_idx, value=value if value != "" else None)
                if col_idx == 1:
                    cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=parsed_row.indent)
                    if parsed_row.row_type in {"group", "amendment", "total"}:
                        cell.font = FONT_BOLD
                else:
                    cell.alignment = ALIGN_RIGHT
            row += 1

        if row > start_data:
            apply_grid(ws, start_data, row - 1, 1, 8)

        row += 1

    ws.freeze_panes = "A4"
    wb.save(output_path)
    return output_path
