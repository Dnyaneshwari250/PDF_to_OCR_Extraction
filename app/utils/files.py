from __future__ import annotations

from pathlib import Path
from typing import List


def list_pdfs(input_dir: Path) -> List[Path]:
    if not input_dir.exists() or not input_dir.is_dir():
        return []
    return sorted([p for p in input_dir.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"])


def discover_pdfs(input_dir: Path) -> List[Path]:
    if not input_dir.exists() or not input_dir.is_dir():
        return []
    return sorted([p for p in input_dir.rglob("*.pdf") if p.is_file()])
