from __future__ import annotations

import argparse
from pathlib import Path

from app.config import settings
from app.services.processor import process_folder


def main() -> None:
    parser = argparse.ArgumentParser(description="Process GST return PDFs into structured Excel outputs")
    parser.add_argument("--input", default=settings.default_input_dir, help="Input folder containing PDF files")
    parser.add_argument("--output", default=settings.default_output_dir, help="Output folder for xlsx files")
    parser.add_argument("--log", default=settings.default_log_file, help="Log file path")
    args = parser.parse_args()

    result = process_folder(Path(args.input), Path(args.output), Path(args.log))
    print(result)


if __name__ == "__main__":
    main()
