from pathlib import Path
import json,re,zipfile,xml.etree.ElementTree as E
from openpyxl.formula.translate import Translator
root=Path(__file__).resolve().parent;n={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
model=json.loads((root/'cohort-formulas.json').read_text())
with zipfile.ZipFile(root/'Enrolment Data and Tracking.xlsx') as z:
    book=E.fromstring(z.read('xl/workbook.xml'));rels={x.get('Id'):x.get('Target') for x in E.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
    sheet=next(s for s in book.find('m:sheets',n) if s.get('name')=='CIV');path='xl/'+rels[sheet.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')]
    cells={c.get('r'):c for c in E.fromstring(z.read(path)).findall('.//m:c',n)}
    assert cells['S2'].findtext('m:f','',n)=='MAX(W7:W2006)'
    assert cells['S4'].findtext('m:f','',n)=='H4'
    assert cells['C4'].findtext('m:v','',n)=='2027'
    assert cells['K4'].findtext('m:v','',n)=='15'
    for r in [7,56,57,1000,2006]:
        for col in ['R','S','I','V','W','X']:
            a=col+str(r);source=a if r<=56 else col+'56'
            expected=re.sub(r'(:\$?[A-Z]+\$?)56\b',r'\g<1>2006',model['formulas'][source])
            if r>56:expected=Translator(expected,origin=source).translate_formula(a)
            assert cells[a].findtext('m:f','',n)==expected.lstrip('='),a
    assert not any(c.get('t')=='e' for c in cells.values())
print('Saved CIV formulas verified at first, middle and final rows; cutoff uses visible S1 2027 controls; 15 supplied recipients preserved; no CIV error cells.')
