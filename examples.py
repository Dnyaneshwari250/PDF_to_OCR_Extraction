"""
Examples: GSTR-3B Structure-Preserving Extractor

Demonstrates various ways to use the extractor.
"""

# Example 1: Basic Extraction and Excel Generation
# ============================================================================
def example_basic_extraction():
    """Extract a single GSTR-3B PDF and generate Excel."""
    from pathlib import Path
    from gstr3b_structure_extractor import GSTR3BExtractor, create_excel_workbook
    
    pdf_path = Path("Report GSTR-1 and 3B/GSTR-3B/sample.pdf")
    
    # Extract
    extractor = GSTR3BExtractor()
    result = extractor.extract_from_pdf(pdf_path)
    
    # Get statistics
    print(f"Month: {extractor.month}")
    print(f"Sections extracted: {len(extractor.sections)}")
    print(f"Blocks processed: {result['block_count']}")
    
    # Generate Excel
    month_map = {extractor.month: extractor}
    output = Path("outputs/example_basic.xlsx")
    success = create_excel_workbook(month_map, output)
    
    print(f"Excel generated: {output}" if success else "Failed to generate Excel")


# Example 2: Batch Processing Multiple PDFs
# ============================================================================
def example_batch_processing():
    """Extract multiple GSTR-3B PDFs into separate sheets."""
    from pathlib import Path
    from gstr3b_structure_extractor import GSTR3BExtractor, create_excel_workbook
    
    pdf_dir = Path("Report GSTR-1 and 3B/GSTR-3B")
    month_map = {}
    
    # Process each PDF
    for pdf_file in pdf_dir.glob("*.pdf"):
        print(f"Processing: {pdf_file.name}")
        
        extractor = GSTR3BExtractor()
        extractor.extract_from_pdf(pdf_file)
        
        month = extractor.month
        month_map[month] = extractor
        
        print(f"  → {month}: {len(extractor.sections)} sections")
    
    # Generate Excel with multiple sheets
    output = Path("outputs/example_batch.xlsx")
    create_excel_workbook(month_map, output)
    print(f"\nBatch processing complete: {output}")


# Example 3: Analyzing Extracted Sections
# ============================================================================
def example_section_analysis():
    """Extract and analyze sections."""
    from pathlib import Path
    from gstr3b_structure_extractor import GSTR3BExtractor
    
    pdf_path = Path("Report GSTR-1 and 3B/GSTR-3B/sample.pdf")
    
    extractor = GSTR3BExtractor()
    extractor.extract_from_pdf(pdf_path)
    
    print(f"Found {len(extractor.sections)} sections:\n")
    
    for section in extractor.sections:
        print(f"Header: {section.header}")
        print(f"Number: {section.header_number}")
        print(f"Lines:  {len(section.content_lines)}")
        print(f"Blocks: {len(section.blocks)}")
        
        # Show first 2 content lines
        for line in section.content_lines[:2]:
            print(f"  • {line[:70]}...")
        
        print()


# Example 4: DataFrame Manipulation
# ============================================================================
def example_dataframe_analysis():
    """Extract and analyze using pandas DataFrame."""
    from pathlib import Path
    from gstr3b_structure_extractor import GSTR3BExtractor
    
    pdf_path = Path("Report GSTR-1 and 3B/GSTR-3B/sample.pdf")
    
    extractor = GSTR3BExtractor()
    extractor.extract_from_pdf(pdf_path)
    
    df = extractor.to_dataframe()
    
    print("DataFrame shape:", df.shape)
    print("\nFirst 10 rows:")
    print(df.head(10))
    
    print("\nHeaders only:")
    print(df[df["Type"] == "HEADER"])
    
    print("\nStatistics:")
    print(f"Total rows: {len(df)}")
    print(f"Headers: {len(df[df['Type'] == 'HEADER'])}")
    print(f"Content: {len(df[df['Type'] == 'CONTENT'])}")
    print(f"Spacing: {len(df[df['Type'] == 'SPACING'])}")


# Example 5: Custom Section Filtering
# ============================================================================
def example_custom_filtering():
    """Extract specific sections based on criteria."""
    from pathlib import Path
    from gstr3b_structure_extractor import GSTR3BExtractor
    
    pdf_path = Path("Report GSTR-1 and 3B/GSTR-3B/sample.pdf")
    
    extractor = GSTR3BExtractor()
    extractor.extract_from_pdf(pdf_path)
    
    # Filter sections starting with "3" (supplies)
    supplies_sections = [
        s for s in extractor.sections
        if s.header_number and s.header_number.startswith("3")
    ]
    
    print(f"Found {len(supplies_sections)} supply-related sections:")
    for section in supplies_sections:
        print(f"  • {section.header_number}: {section.header}")


# Example 6: Using FastAPI
# ============================================================================
def example_fastapi_usage():
    """Example of using the FastAPI endpoint."""
    import requests
    from pathlib import Path
    import time
    
    # 1. Upload PDF
    pdf_path = Path("Report GSTR-1 and 3B/GSTR-3B/sample.pdf")
    
    with open(pdf_path, "rb") as f:
        response = requests.post(
            "http://127.0.0.1:8000/upload/gstr3b-structure",
            files={"files": f}
        )
    
    data = response.json()
    job_id = data["job_id"]
    print(f"Job started: {job_id}")
    
    # 2. Poll status
    while True:
        response = requests.get(f"http://127.0.0.1:8000/status/{job_id}")
        job = response.json()
        
        print(f"[{job['status']}] {job['progress']}% - {job['message']}")
        
        if job["status"] in ["completed", "failed"]:
            break
        
        time.sleep(1)
    
    # 3. Download result
    if job["status"] == "completed":
        response = requests.get("http://127.0.0.1:8000/download/gstr3b-structure")
        
        output = Path("outputs/api_result.xlsx")
        with open(output, "wb") as f:
            f.write(response.content)
        
        print(f"Downloaded: {output}")


# Example 7: Error Handling
# ============================================================================
def example_error_handling():
    """Demonstrate error handling."""
    from pathlib import Path
    from gstr3b_structure_extractor import GSTR3BExtractor
    
    pdf_path = Path("nonexistent.pdf")
    
    try:
        extractor = GSTR3BExtractor()
        extractor.extract_from_pdf(pdf_path)
    except FileNotFoundError:
        print("Error: PDF file not found")
    except Exception as e:
        print(f"Error: {type(e).__name__}: {e}")


# Example 8: Detailed Block Analysis
# ============================================================================
def example_block_analysis():
    """Analyze individual blocks and their positions."""
    from pathlib import Path
    from gstr3b_structure_extractor import extract_blocks_from_page
    import fitz
    
    pdf_path = Path("Report GSTR-1 and 3B/GSTR-3B/sample.pdf")
    
    with fitz.open(pdf_path) as pdf:
        page = pdf[0]  # First page
        blocks = extract_blocks_from_page(page)
    
    print(f"Page 0: {len(blocks)} blocks\n")
    
    for i, block in enumerate(blocks[:5]):  # First 5 blocks
        print(f"Block {i}:")
        print(f"  Position: ({block.x0:.1f}, {block.y0:.1f}) to ({block.x1:.1f}, {block.y1:.1f})")
        print(f"  Text: {block.text[:50]}...")
        print()


# Example 9: Month Detection
# ============================================================================
def example_month_detection():
    """Test month detection from PDF."""
    from pathlib import Path
    from gstr3b_structure_extractor import extract_month_from_pdf
    
    pdf_path = Path("Report GSTR-1 and 3B/GSTR-3B/sample.pdf")
    month = extract_month_from_pdf(pdf_path)
    
    print(f"Detected month: {month}")


# Example 10: Full Pipeline
# ============================================================================
def example_full_pipeline():
    """Complete pipeline: extract → analyze → save → download."""
    from pathlib import Path
    from gstr3b_structure_extractor import (
        GSTR3BExtractor,
        create_excel_workbook,
        is_section_header,
    )
    
    pdf_path = Path("Report GSTR-1 and 3B/GSTR-3B/sample.pdf")
    
    # Step 1: Extract
    print("Step 1: Extracting...")
    extractor = GSTR3BExtractor()
    result = extractor.extract_from_pdf(pdf_path)
    print(f"  Extracted {result['block_count']} blocks")
    
    # Step 2: Analyze
    print("Step 2: Analyzing...")
    headers = [s for s in extractor.sections if s.header_number]
    print(f"  Found {len(headers)} section headers")
    
    # Step 3: Convert to DataFrame
    print("Step 3: Converting to DataFrame...")
    df = extractor.to_dataframe()
    print(f"  Created DataFrame with {len(df)} rows")
    
    # Step 4: Generate Excel
    print("Step 4: Generating Excel...")
    month_map = {extractor.month: extractor}
    output = Path("outputs/example_full_pipeline.xlsx")
    success = create_excel_workbook(month_map, output)
    
    if success:
        print(f"  ✓ Success: {output}")
        print(f"  File size: {output.stat().st_size / 1024:.1f} KB")
    else:
        print("  ✗ Failed")


# ============================================================================
# MAIN - Run Examples
# ============================================================================

if __name__ == "__main__":
    import sys
    
    examples = {
        "1": ("Basic Extraction", example_basic_extraction),
        "2": ("Batch Processing", example_batch_processing),
        "3": ("Section Analysis", example_section_analysis),
        "4": ("DataFrame Analysis", example_dataframe_analysis),
        "5": ("Custom Filtering", example_custom_filtering),
        "6": ("FastAPI Usage", example_fastapi_usage),
        "7": ("Error Handling", example_error_handling),
        "8": ("Block Analysis", example_block_analysis),
        "9": ("Month Detection", example_month_detection),
        "10": ("Full Pipeline", example_full_pipeline),
    }
    
    print("=" * 70)
    print("GSTR-3B Structure-Preserving Extractor - Examples")
    print("=" * 70)
    print("\nAvailable examples:")
    
    for key, (name, _) in examples.items():
        print(f"  {key}. {name}")
    
    print("\nUsage:")
    print("  python examples.py <number>")
    print("\nExample:")
    print("  python examples.py 1")
    
    if len(sys.argv) > 1:
        example_num = sys.argv[1]
        if example_num in examples:
            name, func = examples[example_num]
            print(f"\n{'=' * 70}")
            print(f"Running: {name}")
            print("=" * 70)
            try:
                func()
            except Exception as e:
                print(f"Error: {e}")
                import traceback
                traceback.print_exc()
        else:
            print(f"Invalid example: {example_num}")
