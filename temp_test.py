from pdf_parser import _clean_gstr3b_number
from excel_generator import write_monthly_excel
import pandas as pd
from pathlib import Path

cols=['Description','Value','Integrated Tax','Central Tax','State/UT Tax','Cess']
df=pd.DataFrame([
    ['3.1 Details of Outward supplies','','','','',''],
    ['Out1','100','10','5','5','0'],
    ['','','','','',''],
], columns=cols)
month_map={'TestMonth':[df]}
output=Path('outputs/test.xlsx')
write_monthly_excel(month_map, output)
print('written', output)
