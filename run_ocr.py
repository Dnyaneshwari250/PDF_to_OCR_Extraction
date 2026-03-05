from pathlib import Path
from pdf_parser import process_gstr3b_pdf

p = Path(r'uploads\20260227153455287920_GSTR-3B_GSTR3B_27AAGCT6091D1Z8_042025.pdf')
res = process_gstr3b_pdf(p)
print(res.month, res.rows_extracted)
print(res.dataframe.to_string(index=False))
