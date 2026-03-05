"""
Test Script for GSTR-3B Structure-Preserving Extractor

Usage:
    python test_gstr3b_structure.py <path_to_gstr3b_pdf>

Example:
    python test_gstr3b_structure.py "Report GSTR-1 and 3B/GSTR-3B/sample.pdf"
"""

import sys
from pathlib import Path
from gstr3b_structure_extractor import (
    GSTR3BExtractor,
    create_excel_workbook,
    process_gstr3b_pdf_structure,
)


def main():
    """Demonstrate structure-preserving extraction."""
    
    if len(sys.argv) < 2:
        print("Usage: python test_gstr3b_structure.py <pdf_path>")
        print("\nExample:")
        print('  python test_gstr3b_structure.py "Report GSTR-1 and 3B/GSTR-3B/sample.pdf"')
        sys.exit(1)
    
    pdf_path = Path(sys.argv[1])
    
    if not pdf_path.exists():
        print(f"ERROR: File not found: {pdf_path}")
        sys.exit(1)
    
    if not pdf_path.suffix.lower() == ".pdf":
        print(f"ERROR: Not a PDF file: {pdf_path}")
        sys.exit(1)
    
    print("=" * 80)
    print(f"GSTR-3B Structure-Preserving Extraction Test")
    print("=" * 80)
    print(f"\nPDF File: {pdf_path}")
    print(f"File Size: {pdf_path.stat().st_size / 1024 / 1024:.2f} MB")
    
    # Extract structure
    print("\n" + "=" * 80)
    print("EXTRACTION PROCESS")
    print("=" * 80)
    
    extractor = GSTR3BExtractor()
    print(f"\n1. Extracting blocks using PyMuPDF (fitz)...")
    result = extractor.extract_from_pdf(pdf_path)
    
    print(f"   ✓ Blocks extracted: {result['block_count']}")
    print(f"   ✓ Month detected: {extractor.month}")
    
    print(f"\n2. Processing blocks into sections...")
    print(f"   ✓ Sections found: {len(extractor.sections)}")
    
    for i, section in enumerate(extractor.sections, 1):
        lines_count = len(section.content_lines)
        print(f"      {i}. [{section.header_number or 'INTRO'}] {section.header[:60]}")
        print(f"         └─ {lines_count} content line(s)")
    
    print(f"\n3. Converting to DataFrame...")
    df = extractor.to_dataframe()
    print(f"   ✓ DataFrame created: {len(df)} rows")
    
    print(f"\n4. Creating Excel workbook...")
    month_map = {extractor.month: extractor}
    output_path = Path("outputs") / f"GSTR3B_Structure_{extractor.month.replace('-', '_')}.xlsx"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    success = create_excel_workbook(month_map, output_path)
    
    if success:
        print(f"   ✓ Excel file created: {output_path}")
        print(f"   ✓ File size: {output_path.stat().st_size / 1024:.2f} KB")
    else:
        print(f"   ✗ Failed to create Excel file")
        sys.exit(1)
    
    # Display sample
    print("\n" + "=" * 80)
    print("SAMPLE EXTRACTED DATA (First 20 rows)")
    print("=" * 80)
    print(df.head(20).to_string())
    
    print("\n" + "=" * 80)
    print("EXTRACTION COMPLETE")
    print("=" * 80)
    print(f"\n✓ Output Excel file: {output_path}")
    print(f"✓ Total sections: {len(extractor.sections)}")
    print(f"✓ Total blocks: {result['block_count']}")
    print(f"✓ Month: {extractor.month}")
    print("\nThe Excel file preserves the exact PDF structure:")
    print("  • Section headers are marked as BOLD")
    print("  • Content follows in reading order")
    print("  • Duplicate sections are prevented")
    print("  • All formatting is applied")


if __name__ == "__main__":
    main()
