"""
GSTR-3B PDF to Excel Extractor - Preserves Exact PDF Structure

uses PyMuPDF (fitz) for block-based extraction with layout preservation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import fitz  # PyMuPDF
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


@dataclass
class Block:
    """Represents a text block from PDF with layout info."""
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    block_type: str  # "text", "table", etc.


@dataclass
class Section:
    """Represents a section in GSTR-3B with its content."""
    header: str
    header_number: Optional[str]  # e.g., "3.1", "3.1.1", "5", etc.
    content_lines: List[str]
    blocks: List[Block]
    is_table: bool = False


def extract_blocks_from_page(page: fitz.Page) -> List[Block]:
    """Extract blocks from a page preserving layout using PyMuPDF."""
    blocks = []
    text_blocks = page.get_text("blocks")
    
    for block in text_blocks:
        if len(block) < 5:
            continue
            
        x0, y0, x1, y1 = block[0], block[1], block[2], block[3]
        text = block[4] if len(block) > 4 else ""
        
        # Skip empty blocks
        if not text or not text.strip():
            continue
        
        blocks.append(Block(
            text=text.strip(),
            x0=x0,
            y0=y0,
            x1=x1,
            y1=y1,
            block_type="text"
        ))
    
    return blocks


def sort_blocks_by_position(blocks: List[Block]) -> List[Block]:
    """Sort blocks by vertical position (y0) to maintain reading order."""
    return sorted(blocks, key=lambda b: (b.y0, b.x0))


def is_section_header(text: str) -> Tuple[bool, Optional[str]]:
    """
    Detect if text is a section header using regex pattern.
    
    Matches patterns like:
    - 3.1
    - 3.1.1
    - 3.2
    - 4
    - 5
    - 5.1
    - 6.1
    """
    # Pattern: Starts with digit, followed by optional dots and digits
    pattern = r"^(\d+(?:\.\d+)*)\s+"
    match = re.match(pattern, text.strip())
    
    if match:
        return True, match.group(1)
    
    return False, None


def detect_monetary_columns(text: str) -> bool:
    """Check if text contains monetary column headers."""
    monetary_keywords = [
        "Taxable Value",
        "Integrated Tax",
        "Central Tax",
        "State",
        "Cess",
        "IGST",
        "SGST",
        "UGST"
    ]
    
    return any(keyword.lower() in text.lower() for keyword in monetary_keywords)


def is_excluded_item(text: str) -> bool:
    """Check if this is an item to be excluded."""
    excluded_patterns = [
        r"Verification",
        r"Authorized Signatory",
        r"IP Address",
        r"GSTIN",
        r"Financial Year",
        r"Digital Signature",
        r"Declaration",
    ]
    
    text_lower = text.lower()
    return any(re.search(pattern, text_lower, re.IGNORECASE) for pattern in excluded_patterns)


def extract_month_from_pdf(pdf_path: Path) -> str:
    """Extract financial month/year from PDF."""
    try:
        with fitz.open(pdf_path) as pdf:
            # Check first few pages for month/year pattern
            for page_num in range(min(3, len(pdf))):
                text = pdf[page_num].get_text()
                
                # Look for patterns like "April-2025", "Apr-2025", "04-2025"
                patterns = [
                    r"(January|February|March|April|May|June|July|August|September|October|November|December)[- ]?(\d{4})",
                    r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[- ]?(\d{4})",
                    r"(0[1-9]|1[0-2])[- ]?(\d{4})",
                ]
                
                for pattern in patterns:
                    match = re.search(pattern, text, re.IGNORECASE)
                    if match:
                        month_str = match.group(1)
                        year_str = match.group(2)
                        return f"{month_str}-{year_str}"
    except Exception:
        pass
    
    return "Unknown"


class GSTR3BExtractor:
    """Extracts GSTR-3B PDF preserving exact structure."""
    
    def __init__(self):
        self.sections: List[Section] = []
        self.processed_headers: set = set()
        self.month: str = "Unknown"
    
    def extract_from_pdf(self, pdf_path: Path) -> Dict[str, Any]:
        """Main extraction method."""
        self.month = extract_month_from_pdf(pdf_path)
        all_blocks: List[Block] = []
        
        with fitz.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf):
                blocks = extract_blocks_from_page(page)
                all_blocks.extend(blocks)
        
        # Sort all blocks by position
        all_blocks = sort_blocks_by_position(all_blocks)
        
        # Process blocks into sections
        self._process_blocks(all_blocks)
        
        return {
            "month": self.month,
            "sections": self.sections,
            "block_count": len(all_blocks),
        }
    
    def _process_blocks(self, blocks: List[Block]) -> None:
        """Process blocks into sections."""
        current_section: Optional[Section] = None
        
        for block in blocks:
            # Skip excluded items
            if is_excluded_item(block.text):
                continue
            
            is_header, header_num = is_section_header(block.text)
            
            if is_header:
                # Prevent duplicate sections
                if header_num in self.processed_headers:
                    continue
                
                # Save previous section
                if current_section:
                    self.sections.append(current_section)
                
                # Create new section
                current_section = Section(
                    header=block.text,
                    header_number=header_num,
                    content_lines=[],
                    blocks=[block],
                )
                self.processed_headers.add(header_num)
            
            else:
                # Add to current section
                if current_section:
                    current_section.content_lines.append(block.text)
                    current_section.blocks.append(block)
                else:
                    # Create default section if none exists
                    current_section = Section(
                        header="Introduction",
                        header_number=None,
                        content_lines=[block.text],
                        blocks=[block],
                    )
        
        # Don't forget last section
        if current_section:
            self.sections.append(current_section)
    
    def to_dataframe(self) -> pd.DataFrame:
        """Convert sections to DataFrame for Excel output."""
        rows = []
        
        for section in self.sections:
            # Add section header
            rows.append({
                "Type": "HEADER",
                "Number": section.header_number or "",
                "Content": section.header,
                "Description": "",
            })
            
            # Add content lines
            for line in section.content_lines:
                rows.append({
                    "Type": "CONTENT",
                    "Number": "",
                    "Content": line,
                    "Description": "",
                })
            
            # Add spacing
            rows.append({
                "Type": "SPACING",
                "Number": "",
                "Content": "",
                "Description": "",
            })
        
        return pd.DataFrame(rows)


def create_excel_workbook(
    extractions: Dict[str, GSTR3BExtractor],
    output_path: Path,
) -> bool:
    """Create formatted Excel workbook from extractions."""
    try:
        wb = Workbook()
        wb.remove(wb.active)  # Remove default sheet
        
        for month_key, extractor in extractions.items():
            df = extractor.to_dataframe()
            
            # Create sheet with month name
            sheet_name = month_key[:31]  # Excel sheet name limit
            ws = wb.create_sheet(sheet_name)
            
            # Write headers
            headers = ["Type", "Number", "Content", "Description"]
            for col_num, header in enumerate(headers, 1):
                cell = ws.cell(row=1, column=col_num)
                cell.value = header
                cell.font = Font(bold=True, size=12)
                cell.fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
                cell.alignment = Alignment(horizontal="center", vertical="center")
            
            # Write data rows
            for row_num, (_, row_data) in enumerate(df.iterrows(), 2):
                for col_num, header in enumerate(headers, 1):
                    cell = ws.cell(row=row_num, column=col_num)
                    cell.value = row_data[header]
                    
                    # Format header rows
                    if row_data["Type"] == "HEADER":
                        cell.font = Font(bold=True, size=11)
                        cell.fill = PatternFill(start_color="E8E8E8", end_color="E8E8E8", fill_type="solid")
                    
                    # Add borders
                    thin_border = Border(
                        left=Side(style="thin"),
                        right=Side(style="thin"),
                        top=Side(style="thin"),
                        bottom=Side(style="thin"),
                    )
                    cell.border = thin_border
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
            
            # Auto-fit columns
            ws.column_dimensions["A"].width = 12
            ws.column_dimensions["B"].width = 10
            ws.column_dimensions["C"].width = 50
            ws.column_dimensions["D"].width = 30
        
        wb.save(output_path)
        return True
    
    except Exception as e:
        print(f"Error creating Excel workbook: {e}")
        return False


def process_gstr3b_pdf_structure(pdf_path: Path) -> Tuple[bool, str, Optional[pd.DataFrame]]:
    """
    Process GSTR-3B PDF preserving exact structure.
    
    Returns: (success, message, dataframe)
    """
    try:
        extractor = GSTR3BExtractor()
        result = extractor.extract_from_pdf(pdf_path)
        
        df = extractor.to_dataframe()
        
        message = f"Extracted {len(extractor.sections)} sections from {result['block_count']} blocks. Month: {extractor.month}"
        
        return True, message, df
    
    except Exception as e:
        return False, f"Error processing GSTR-3B: {str(e)}", None
