from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(slots=True)
class ParsedRow:
    cells: List[str]
    row_type: str = "data"
    indent: int = 0


@dataclass(slots=True)
class SectionBlock:
    code: str
    title: str
    headers: List[str] = field(default_factory=list)
    rows: List[ParsedRow] = field(default_factory=list)


@dataclass(slots=True)
class ParsedReturn:
    return_type: str
    month: int
    year: int
    financial_year: str
    sheet_name: str
    source_file: str
    sections: List[SectionBlock] = field(default_factory=list)


@dataclass(slots=True)
class FileResult:
    file_name: str
    status: str
    return_type: Optional[str] = None
    output_file: Optional[str] = None
    sheet_name: Optional[str] = None
    message: str = ""
