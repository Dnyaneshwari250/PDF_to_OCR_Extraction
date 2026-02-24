from __future__ import annotations

GSTR1_SECTIONS = ["4A", "4B", "5", "6A", "6B", "6C", "7", "8", "9A"]

GSTR3B_SECTIONS = [
    "3.1",
    "3.1.1",
    "3.2",
    "4",
    "5",
    "5.1",
    "6.1",
    "BREAKUP",
    "VERIFICATION",
]

GSTR1_HEADERS = [
    "Description",
    "No. of Records",
    "Document Type",
    "Value (INR)",
    "Integrated Tax (INR)",
    "Central Tax (INR)",
    "State/UT Tax (INR)",
    "Cess (INR)",
]

GSTR3B_GENERIC_HEADERS = [
    "Description",
    "Taxable Value",
    "Integrated Tax",
    "Central Tax",
    "State/UT Tax",
    "Cess",
]

GSTR3B_61_HEADERS_ROW1 = [
    "Description",
    "Tax payable",
    "Adjustment of negative liability of previous tax period",
    "Net Tax Payable",
    "Tax paid through ITC",
    "",
    "",
    "",
    "Tax paid in cash",
    "Interest paid in cash",
    "Late fee paid in cash",
]

GSTR3B_61_HEADERS_ROW2 = [
    "",
    "",
    "",
    "",
    "Integrated tax",
    "Central tax",
    "State/UT tax",
    "Cess",
    "",
    "",
    "",
]

GSTR3B_61_DATA_HEADERS = [
    "Description",
    "Tax payable",
    "Adjustment",
    "Net Tax Payable",
    "Integrated tax",
    "Central tax",
    "State/UT tax",
    "Cess",
    "Tax paid in cash",
    "Interest paid in cash",
    "Late fee paid in cash",
]

MIN_TEXT_THRESHOLD = 30
