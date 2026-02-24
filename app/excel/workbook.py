from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook, load_workbook


def load_or_create_workbook(path: Path):
    if path.exists():
        try:
            return load_workbook(path)
        except Exception:
            pass

    wb = Workbook()
    if wb.active:
        wb.remove(wb.active)
    return wb


def replace_sheet(wb, name: str):
    if name in wb.sheetnames:
        wb.remove(wb[name])
    return wb.create_sheet(name)
