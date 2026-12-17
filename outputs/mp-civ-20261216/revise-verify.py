from pathlib import Path
import json,zipfile,xml.etree.ElementTree as E
import openpyxl
root=Path(__file__).resolve().parent
path=root/'Enrolment Data and Tracking.xlsx'
w=openpyxl.load_workbook(path,read_only=True,data_only=True)
assert all(s in w.sheetnames for s in ['CIV','CIVProvided','CIVStrata'])
roster=json.loads((root/'civ.json').read_text())
assert [[str(row[0]),row[2],row[1]] for row in w['CIVProvided'].iter_rows(min_row=7,max_row=21,min_col=2,max_col=4,values_only=True)]==roster
assert [[str(row[0]),row[2],row[1]] for row in w['CIV'].iter_rows(min_row=7,max_row=21,min_col=2,max_col=4,values_only=True)]==roster
assert w['CIV']['K4'].value==15
assert w['CIV']['K5'].value==15
for s in ['CIV','CIVProvided','CIVStrata']:
    assert w[s]['B3'].value==s
    assert 'CIVProvided takes priority' in w[s]['B5'].value
    assert not any(cell.data_type=='e' for row in w[s].iter_rows() for cell in row)
assert [c.value for c in w['CIVStrata'][6]][1:17]==['Student ID','Family Name','Given Name','Enrolment Unit','Result ID','Final Mark','Result Date','Year','CN','Cp','Status','FS','Credit Points Earned','Credit Points Enrolled','Enrolled Class Hours','Latest Commencement Date']
w.close()
formulas=openpyxl.load_workbook(path,read_only=True,data_only=False)
assert 'CIV!N7:N2006' in formulas['EmailLists']['F78'].value.replace("'",'')
assert 'CIV' in formulas.defined_names['mpCIVGraduatesEmailList'].attr_text
assert all('MPCIVGraduates' in getattr(formulas[s][cell].value,'text',formulas[s][cell].value) for s,cell in [('ContactRegisterWorkings','A5'),('ContactRegisterWorkings','R5'),('MailEngineWorkings','DA5')])
assert '$O$7:O2006' in formulas['CIV']['P2006'].value
assert '$B$7:$B$2006' in formulas['CIV']['Q2006'].value
assert 'U7:U2006' in formulas['CIV']['K5'].value
formulas.close()
with zipfile.ZipFile(root/'current.xlsx') as before,zipfile.ZipFile(path) as after:
    changed=[p for p in before.namelist() if before.read(p)!=after.read(p)]
    assert all(before.read(p)==after.read(p) for p in before.namelist() if any(k in p for k in ['queryTables','customXml','connections.xml']))
    for p in before.namelist():
        if p.startswith('xl/tables/') and p!='xl/tables/table53.xml':assert before.read(p)==after.read(p),p
print('Saved workbook checked: 15 supplied students, 15 recipients, exact Strata headers, CIV list links, no CIV cell errors, native queries and unrelated tables preserved.')
