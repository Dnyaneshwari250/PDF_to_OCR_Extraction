uvicorn app.main:app --reload#!/usr/bin/env python3
"""Simple OCR / extraction tester.

Usage:
  python ocr_test.py [path/to/pdf]

This script checks for system OCR tools (tesseract, pdftoppm), Python OCR packages,
then runs `process_gstr3b_pdf` which will attempt OCR and fall back to table extraction.
"""
import shutil
import sys
from pathlib import Path
import argparse


def check_system_tools():
    t = shutil.which('tesseract')
    p = shutil.which('pdftoppm')
    return t, p


def find_common_windows_paths():
    # Common installs to try on Windows
    candidates = {
        'tesseract': [
            r'C:\Program Files\Tesseract-OCR\tesseract.exe',
            r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
        ],
        'poppler': [
            r'C:\Program Files\poppler-23.10.0\Library\bin',
            r'C:\tools\poppler\Library\bin',
            r'C:\Program Files\poppler\Library\bin',
        ],
    }
    found = {'tesseract': None, 'poppler': None}
    for p in candidates['tesseract']:
        if Path(p).exists():
            found['tesseract'] = p
            break
    for p in candidates['poppler']:
        if Path(p).exists():
            found['poppler'] = p
            break
    return found

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='OCR test runner')
    parser.add_argument('pdf', nargs='?', default=None, help='PDF file to test (optional)')
    parser.add_argument('--tesseract', '-t', help='Path to tesseract executable')
    parser.add_argument('--poppler', '-p', help='Path to poppler bin folder (pdftoppm)')
    args = parser.parse_args()

    pdf = Path(args.pdf) if args.pdf else Path('uploads').resolve()
    if pdf.is_dir():
        # find first pdf in uploads
        files = list(pdf.glob('*.pdf'))
        if not files:
            print('No PDFs found in uploads/ to test.')
            sys.exit(1)
        pdf = files[0]

    print('Testing PDF:', pdf)
    tesseract_path, pdftoppm_path = check_system_tools()

    # override with provided paths
    if args.tesseract:
        tesseract_path = args.tesseract
    if args.poppler:
        pdftoppm_path = Path(args.poppler) / 'pdftoppm'

    # try common Windows locations when binaries not found
    if not tesseract_path or not pdftoppm_path:
        common = find_common_windows_paths()
        if not tesseract_path and common.get('tesseract'):
            tesseract_path = common['tesseract']
        if not pdftoppm_path and common.get('poppler'):
            pdftoppm_path = str(Path(common['poppler']) / 'pdftoppm.exe')

    print('tesseract:', tesseract_path or 'NOT FOUND')
    print('pdftoppm:', pdftoppm_path or 'NOT FOUND')

    try:
        import pytesseract, pdf2image, cv2, numpy
        print('python OCR libs: OK')
    except Exception as e:
        print('python OCR libs missing or failed to import:', e)

    try:
        # set tesseract and poppler paths if provided/located
        if tesseract_path:
            try:
                import pytesseract
                pytesseract.pytesseract.tesseract_cmd = str(tesseract_path)
                print('Configured pytesseract.tesseract_cmd =', tesseract_path)
            except Exception:
                pass

        from pdf_parser import process_gstr3b_pdf
        # if poppler not on PATH, convert_from_path may accept poppler_path via env var
        if pdftoppm_path:
            import os
            os.environ['POPPLER_PATH'] = str(Path(pdftoppm_path).parent)

        res = process_gstr3b_pdf(pdf)
        print('Month:', res.month)
        print('Rows extracted:', res.rows_extracted)
        print(res.dataframe.to_string(index=False))
    except Exception as e:
        print('Extraction error:', e)
        sys.exit(2)
