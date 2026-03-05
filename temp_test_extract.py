import sys, os
sys.path.append(os.getcwd())
from pdf_parser import _extract_document_rows

print('_extract_document_rows', _extract_document_rows)

class Dummy:
    pages = []

df = _extract_document_rows(Dummy(), 'test')
print('result type', type(df), 'empty', df.empty)
