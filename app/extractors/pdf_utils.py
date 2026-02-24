from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import pdfplumber


@dataclass(slots=True)
class PdfLine:
    text: str
    words: List[Dict]
    page_no: int
    page_width: float


def group_words_by_line(words: List[Dict], y_tolerance: float = 2.0) -> List[Dict]:
    lines: List[Dict] = []
    current: Dict | None = None

    for word in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if current is None:
            current = {"top": word["top"], "words": [word]}
            continue

        if abs(word["top"] - current["top"]) <= y_tolerance:
            current["words"].append(word)
        else:
            lines.append(current)
            current = {"top": word["top"], "words": [word]}

    if current:
        lines.append(current)

    for line in lines:
        line["words"].sort(key=lambda w: w["x0"])
        line["text"] = " ".join(w["text"] for w in line["words"]).strip()

    return lines


def extract_pdf_lines(pdf_path: Path) -> List[PdfLine]:
    output: List[PdfLine] = []
    with pdfplumber.open(pdf_path) as pdf:
        for idx, page in enumerate(pdf.pages, start=1):
            words = page.extract_words(use_text_flow=True, keep_blank_chars=False) or []
            if not words:
                continue
            for line in group_words_by_line(words):
                output.append(
                    PdfLine(
                        text=line["text"],
                        words=line["words"],
                        page_no=idx,
                        page_width=page.width,
                    )
                )
    return output


def extract_full_text(lines: List[PdfLine]) -> str:
    return "\n".join(line.text for line in lines if line.text)
