import pandas as pd
import pytest
from pathlib import Path

from pdf_parser import (
    _extract_gstr3b_rows,
    _normalize_text,
    GSTR3B_OUTPUT_COLUMNS,
    _extract_document_rows,
)


class DummyPage:
    def __init__(self, text: str, tables: list):
        self._text = text
        self._tables = tables
        # provide some default geometry attributes used by camelot conversion logic
        self.height = 1000
        self.width = 800

    def extract_text(self):
        return self._text

    def extract_tables(self, table_settings=None):
        return self._tables

    def search(self, text, regex=False):
        # mimic pdfplumber.search API; default to no matches
        return []


class DummyPDF:
    def __init__(self, pages):
        self.pages = pages


def make_row(*cells):
    return [str(c) for c in cells]


def test_section_start_from_plain_text():
    # first page contains verification but no 3.1; second page has the 3.1 header
    pages = [
        DummyPage("Verification page header", []),
        DummyPage("3.1 Details of Outward supplies", [
            [
                make_row("Description", "Value", "Integrated Tax"),
                make_row("A", "100", "10"),
            ],
        ]),
    ]
    pdf = DummyPDF(pages)
    # legacy mode (no file path) should still work and insert no headers
    df = _extract_gstr3b_rows(pdf, "dummy.pdf")
    assert not df.empty
    assert "Description" in df.columns


def test_stop_word_before_start_does_not_abort():
    # page text has "verification" but extraction shouldn't stop
    pages = [
        DummyPage("Verification text present", []),
        DummyPage("3.1 Details of Outward supplies", [
            [
                make_row("Description", "Value"),
                make_row("B", "200"),
            ],
        ]),
    ]
    pdf = DummyPDF(pages)
    df = _extract_gstr3b_rows(pdf, "dummy2.pdf")
    assert not df.empty

def test_extract_document_rows_returns_dataframe():
    # ensure the document-wide extraction function never returns None
    pdf = DummyPDF([])
    df = _extract_document_rows(pdf, "empty.pdf")
    assert isinstance(df, pd.DataFrame)
    # no pages == empty result but still a DataFrame
    assert df.empty

    # simple case with a single page/table
    pages = [DummyPage("", [[make_row("A", "B"), make_row("1", "2")]])]
    pdf = DummyPDF(pages)
    df = _extract_document_rows(pdf, "single.pdf")
    assert not df.empty
    assert "A" in df.columns

def test_section_specific_rules():
    # build a PDF covering each required section
    pages = []
    # 3.1 normal row with all taxes
    pages.append(DummyPage("3.1 Details of Outward supplies", [
        [
            make_row("Description", "Taxable Value", "IGST", "CGST", "SGST", "Cess"),
            make_row("Out1", "100", "10", "5", "5", "0"),
        ],
    ]))
    # 3.2 only IGST
    pages.append(DummyPage("3.2 out of supplies made in 3.1", [
        [
            make_row("Description", "IGST"),
            make_row("Out2", "20"),
        ],
    ]))
    # 4 eligible ITC only taxes
    pages.append(DummyPage("4 Eligible ITC", [
        [
            make_row("Description", "IGST", "CGST", "SGST"),
            make_row("ITC1", "1", "2", "3"),
        ],
    ]))
    # 5 exempt supplies with inter + intra state
    pages.append(DummyPage("5 Values of exempt supplies", [
        [
            make_row("Description", "Inter state", "Intra state"),
            make_row("Ex1", "50", "25"),
        ],
    ]))
    # 5.1 interest rows - header contains tax columns per spec
    pages.append(DummyPage("5.1 Interest and Late fee", [
        [
            make_row("Details", "Integrated tax", "Central tax", "State/UT tax", "Cess"),
            make_row("System computed Interest", "1", "2", "3", "4"),
            make_row("Interest Paid", "5", "6", "7", "8"),
            make_row("Late fee", "9", "10", "11", "12"),
        ],
    ]))
    # 6.1 payment with group label and tax row
    pages.append(DummyPage("6.1 Payment of tax", [
        [
            make_row("Description", "IGST", "Central Tax", "State/UT Tax", "Cess"),
            make_row("(a) Other than reverse charge", "", "", "", ""),
            make_row("Tax payable", "5", "6", "7", "0"),
        ],
    ]))
    pdf = DummyPDF(pages)
    df = _extract_gstr3b_rows(pdf, "dummy_full.pdf")

    assert len(df) == 8
    assert df.iloc[0].tolist() == ["Out1", "100", "10", "5", "5", "0"]
    assert df.iloc[1].tolist() == ["Out2", "0", "20", "0", "0", "0"]
    assert df.iloc[2].tolist() == ["ITC1", "0", "1", "2", "3", "0"]
    assert df.iloc[3].tolist() == ["Ex1", "75", "0", "0", "0", "0"]
    # interest rows now map by tax columns with value zero
    assert df.iloc[4].tolist() == ["System computed Interest", "0", "1", "2", "3", "4"]
    assert df.iloc[5].tolist() == ["Interest Paid", "0", "5", "6", "7", "8"]
    assert df.iloc[6].tolist() == ["Late fee", "0", "9", "10", "11", "12"]
    # payment row should reflect group and tax columns
    assert df.iloc[7].tolist() == ["(A) Other than reverse charge Tax payable", "0", "5", "6", "7", "0"]


def test_camelot_section_cropping_and_headers(monkeypatch, tmp_path):
    """When Camelot is available and sections are located we should obtain
    separate blocks and a header row inserted for each section.
    """
    pages = [DummyPage("3.1 Details of Outward supplies", [])]
    pdf = DummyPDF(pages)

    # fake camelot module returning a single table
    class DummyTable:
        def __init__(self, df):
            self.df = df

    class DummyCamelot:
        def read_pdf(self, path, flavor, pages, table_areas):
            assert flavor == "lattice"
            assert pages == "1"
            assert table_areas
            # simulate a typical Camelot output with a header row followed by a data row
            data = pd.DataFrame(
                [
                    ["Description", "Taxable Value", "IGST", "CGST", "SGST", "Cess"],
                    ["Out1", "100", "10", "5", "5", "0"],
                ],
                columns=GSTR3B_OUTPUT_COLUMNS,
            )
            return [DummyTable(data)]

    monkeypatch.setattr('pdf_parser.camelot', DummyCamelot())
    # ensure section detector returns at least one header
    monkeypatch.setattr('pdf_parser._find_section_positions', lambda p: [("3.1", 0, 10.0)])

    df = _extract_gstr3b_rows(pdf, "dummy.pdf", file_path=Path("dummy.pdf"))
    assert df.iloc[0].tolist() == ["3.1 Details of Outward supplies", "", "", "", "", ""]
    assert df.iloc[1].tolist() == ["Out1", "100", "10", "5", "5", "0"]


def test_number_cleaning():
    from pdf_parser import _clean_gstr3b_number, _is_broken_gstr3b_row

    # stray letter should be removed
    assert _clean_gstr3b_number("E1099500") == "1099500"
    assert _clean_gstr3b_number("₹1,000.00") == "1000.00"
    assert _clean_gstr3b_number("abc") == "0"

    # metadata rows detected properly
    assert _is_broken_gstr3b_row("GSTIN: 27AAAAA0000A1Z5")
    assert _is_broken_gstr3b_row("Filed Watermark")
