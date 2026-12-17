from pathlib import Path
import json,re,zipfile,xml.etree.ElementTree as E
root=Path(__file__).resolve().parent
n={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
roster=json.loads((root/'civ.json').read_text())
def get(z,path):return E.fromstring(z.read(path))
def value(c,strings):
    if c is None:return ''
    if c.get('t')=='inlineStr':return ''.join(c.find('m:is',n).itertext())
    v=c.findtext('m:v','',n);return strings[int(v)] if c.get('t')=='s' else v
def balanced(formula):
    depth=0;quoted=False
    for char in formula:
        if char=='"':quoted=not quoted
        elif not quoted:
            if char=='(':depth+=1
            elif char==')':depth-=1
            assert depth>=0,formula[:60]
    assert depth==0 and not quoted,formula[:80]
with zipfile.ZipFile(root/'source.xlsx') as src,zipfile.ZipFile(root/'Enrolment Data and Tracking.xlsx') as final:
    strings=[''.join(s.itertext()) for s in get(final,'xl/sharedStrings.xml')]
    workbook=get(final,'xl/workbook.xml');sheets=workbook.find('m:sheets',n)
    assert len(sheets)==42
    names=[s.get('name') for s in sheets];assert names[names.index('Diploma')+1]=='MP CIV'
    rels={r.get('Id'):r.get('Target') for r in get(final,'xl/_rels/workbook.xml.rels')}
    civ=next(s for s in sheets if s.get('name')=='MP CIV');path='xl/'+rels[civ.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')]
    worksheet=get(final,path);cells={c.get('r'):c for c in worksheet.findall('m:sheetData/m:row/m:c',n)}
    for row,(id,given,family) in enumerate(roster,7):
        assert value(cells['B'+str(row)],strings)==id
        assert value(cells['C'+str(row)],strings)==family
        assert value(cells['D'+str(row)],strings)==given
        assert value(cells['E'+str(row)],strings)=='S'+id+'@student.mp.edu.au'
        assert value(cells['K'+str(row)],strings)=='s'+id+'@student.mp.edu.au'
    assert value(cells['K4'],strings)=='15'
    assert all(c.get('t')!='e' for c in cells.values())
    for c in cells.values():
        if c.find('m:f',n) is not None:balanced(c.findtext('m:f','',n))
    mails=get(final,'xl/worksheets/sheet6.xml');mailcells={c.get('r'):c for c in mails.findall('m:sheetData/m:row/m:c',n)}
    before=get(src,'xl/worksheets/sheet6.xml');beforecells={c.get('r'):c for c in before.findall('m:sheetData/m:row/m:c',n)}
    for row in [39,41,42,78]:
        recipients=[v.strip() for v in value(mailcells['C'+str(row)],strings).split(';') if v.strip()]
        assert len(recipients)==len(set(recipients))
        assert all('s'+id+'@student.mp.edu.au' in recipients for id,*_ in roster)
        ids=[v.strip() for v in value(mailcells['F'+str(row)],strings).split(';') if v.strip()]
        assert len(ids)==int(value(mailcells['D'+str(row)],strings))
        if row!=78:
            previous=set(v.strip() for v in value(beforecells['C'+str(row)],strings).split(';') if v.strip())
            assert previous<=set(recipients),'Existing recipients dropped'
            assert int(value(mailcells['D'+str(row)],strings))==int(value(beforecells['D'+str(row)],strings))+15
    for row in [31,32]:
        for col in ['B','C','D','E','F','G']:
            addr=col+str(row)
            if addr in beforecells:assert E.tostring(beforecells[addr])==E.tostring(mailcells[addr]),'Diploma-only list changed'
    for part in ['xl/worksheets/sheet28.xml','xl/worksheets/sheet29.xml']:
        data=get(final,part)
        for addr in (['A5','R5'] if '28.' in part else ['DA5','DB5','AN4']):
            cell=data.find(f'.//m:c[@r="{addr}"]',n);balanced(cell.findtext('m:f','',n))
    native=[p for p in src.namelist() if any(s in p for s in ['customXml','queryTables','connections.xml','xl/tables/','xl/styles.xml'])]
    assert all(src.read(p)==final.read(p) for p in native)
    assert final.read('xl/worksheets/sheet24.xml')==src.read('xl/worksheets/sheet24.xml')
    print('Verified 15 exact CIV records; shared-list counts each rise by 15; no duplicate or dropped recipients; Diploma-only lists, original tables, queries, styles and connections preserved.')
