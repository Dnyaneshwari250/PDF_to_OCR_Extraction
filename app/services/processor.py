from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import asdict

from app.core.logging import get_logger
from app.domain.models import FileResult, ParsedReturn
from app.excel.gstr1_writer import write_gstr1_workbook
from app.excel.gstr3b_writer import write_gstr3b_workbook
from app.extractors.gstr1 import extract_gstr1
from app.extractors.gstr3b import extract_gstr3b
from app.extractors.pdf_utils import extract_full_text, extract_pdf_lines
from app.utils.files import discover_pdfs


def detect_return_type(pdf_path: Path) -> Optional[str]:
    low_name = pdf_path.name.lower()
    if "gstr1" in low_name or "gstr-1" in low_name:
        return "GSTR1"
    if "gstr3b" in low_name or "gstr-3b" in low_name:
        return "GSTR3B"

    try:
        lines = extract_pdf_lines(pdf_path)
        text = extract_full_text(lines).lower()
    except Exception:
        return None

    if "details of outward supplies" in text or "gstr-1" in text:
        return "GSTR1"
    if "gstr-3b" in text or "payment of tax" in text:
        return "GSTR3B"
    return None


def _output_path(base_dir: Path, parsed: ParsedReturn) -> Path:
    name = f"{parsed.return_type}_{parsed.financial_year}.xlsx"
    return base_dir / name


def process_folder(input_dir: Path, output_dir: Path, log_path: Path) -> Dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    logger = get_logger(log_path)

    pdf_files = discover_pdfs(input_dir)
    results: List[FileResult] = []
    produced_files: set[str] = set()

    for pdf_path in pdf_files:
        try:
            return_type = detect_return_type(pdf_path)
            if not return_type:
                msg = "Unable to identify return type"
                logger.warning("%s: %s", pdf_path.name, msg)
                results.append(FileResult(file_name=pdf_path.name, status="skipped", message=msg))
                continue

            parsed = extract_gstr1(pdf_path) if return_type == "GSTR1" else extract_gstr3b(pdf_path)
            target = _output_path(output_dir, parsed)

            if return_type == "GSTR1":
                write_gstr1_workbook(target, parsed)
            else:
                write_gstr3b_workbook(target, parsed)

            produced_files.add(str(target))
            results.append(
                FileResult(
                    file_name=pdf_path.name,
                    status="processed",
                    return_type=return_type,
                    output_file=str(target),
                    sheet_name=parsed.sheet_name,
                    message="ok",
                )
            )
        except Exception as exc:
            logger.exception("Failed to process %s: %s", pdf_path.name, exc)
            results.append(
                FileResult(
                    file_name=pdf_path.name,
                    status="failed",
                    message=str(exc),
                )
            )

    summary = {
        "input_dir": str(input_dir),
        "output_dir": str(output_dir),
        "total_files": len(pdf_files),
        "processed": len([r for r in results if r.status == "processed"]),
        "failed": len([r for r in results if r.status == "failed"]),
        "skipped": len([r for r in results if r.status == "skipped"]),
        "outputs": sorted(produced_files),
        "files": [asdict(r) for r in results],
    }
    return summary
