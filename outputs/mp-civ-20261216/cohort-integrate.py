from pathlib import Path
import copy,hashlib,json,re,zipfile,xml.etree.ElementTree as E
from openpyxl.formula.translate import Translator
from datetime import datetime,timedelta
root=Path(__file__).resolve().parent
N='http://schemas.openxmlformats.org/spreadsheetml/2006/main';R='http://schemas.openxmlformats.org/officeDocument/2006/relationships';n={'m':N}
E.register_namespace('',N);E.register_namespace('r',R)
model=json.loads((root/'cohort-formulas.json').read_text());inputs=json.loads((root/'cohort-input.json').read_text())
with zipfile.ZipFile(root/'cohort-before.xlsx') as z:data={p:z.read(p) for p in z.namelist()}
original=data.copy();book=E.fromstring(data['xl/workbook.xml'])
rels={x.get('Id'):x.get('Target') for x in E.fromstring(data['xl/_rels/workbook.xml.rels'])}
paths={x.get('name'):'xl/'+rels[x.get('{'+R+'}id')].lstrip('/') for x in book.find('m:sheets',n)}
def numbercol(a):
    result=0
    for c in re.match('[A-Z]+',a)[0]:result=result*26+ord(c)-64
    return result
roots={s:E.fromstring(data[paths[s]]) for s in ['CIV','CIVProvided','CIVStrata']}
maps={s:{c.get('r'):c for c in r.findall('.//m:c',n)} for s,r in roots.items()}
def put(sheet,a,value,formula=None,style=None):
    sd=roots[sheet].find('m:sheetData',n);rownum=int(re.search(r'\d+',a)[0]);cell=maps[sheet].get(a)
    if cell is None:
        row=next((r for r in sd if r.get('r')==str(rownum)),None)
        if row is None:
            row=E.Element('{'+N+'}row',{'r':str(rownum)});pos=next((i for i,r in enumerate(sd) if int(r.get('r'))>rownum),len(sd));sd.insert(pos,row)
        cell=E.Element('{'+N+'}c',{'r':a});pos=next((i for i,c in enumerate(row) if numbercol(c.get('r'))>numbercol(a)),len(row));row.insert(pos,cell);maps[sheet][a]=cell
    for child in list(cell):cell.remove(child)
    cell.attrib.pop('t',None)
    if style is not None:cell.set('s',style)
    if formula:E.SubElement(cell,'{'+N+'}f').text=formula.lstrip('=')
    if isinstance(value,(float,int)):E.SubElement(cell,'{'+N+'}v').text=str(value)
    elif formula:cell.set('t','str');E.SubElement(cell,'{'+N+'}v').text=str(value)
    else:cell.set('t','inlineStr');E.SubElement(E.SubElement(cell,'{'+N+'}is'),'{'+N+'}t').text=str(value)

year=model['year'];semester=model['semester'];epoch=datetime(1899,12,30)
cutoff=(datetime(year-1,12,1) if semester=='S1' else datetime(year,6,1))-epoch;cutoff=cutoff.days
raw=inputs['strata'];provided=inputs['provided']
def norm(value):return str(value or '').strip().upper()
providedids=[str(provided.get('B'+str(r),'')) for r in range(7,2007) if provided.get('B'+str(r),'')!='']
v={r:int(bool(raw.get('B'+str(r))) and norm(raw.get('E'+str(r)))=='ICTCLD401' and norm(raw.get('F'+str(r)))=='C') for r in range(7,2007)}
w={r:raw.get('H'+str(r),0) or 0 for r in range(7,2007)}
w={r:value if raw.get('B'+str(r)) and norm(raw.get('E'+str(r)))=='ICTICT443' else 0 for r,value in w.items()}
assert all(isinstance(x,(int,float)) for x in w.values()),'ICTICT443 Result Date must contain Excel dates.'
latest=max(w.values(),default=0)
if latest:
    date=epoch+timedelta(days=latest);month=date.month-1 or 12;yr=date.year-(date.month==1)
    import calendar
    window=(datetime(yr,month,min(date.day,calendar.monthrange(yr,month)[1]))-epoch).days
else:window=0
style=maps['CIV']['B3'].get('s','0');datestyle=maps['CIV']['S2'].get('s','0')
for a,value in [('B4','Enrolment year'),('C4',year),('E4','Enrolment semester'),('F4',semester),('G4','Recent from')]:put('CIV',a,value,style=style)
put('CIV','H4',cutoff,model['formulas']['H4'],datestyle)
for a,value in [('R2','Latest ICTICT443 result'),('R3','One-month window starts'),('R4','Recent cohort cutoff'),('R6','Student ICTICT443 date'),('V6','ICTCLD401 C row'),('W6','ICTICT443 date'),('X6','ICTCLD401 C count')]:put('CIV',a,value,style=style)
for a,value in [('S2',latest),('S3',window),('S4',cutoff)]:
    formula=re.sub(r'(:\$?[A-Z]+\$?)56\b',r'\g<1>2006',model['formulas'].get(a,'=IF(S2=0,0,EDATE(S2,-1))'))
    put('CIV',a,value,formula,datestyle)
seen=set();selected=[]
for r in range(7,2007):
    sid=str((provided if providedids else raw).get('B'+str(r),'') or '')
    first=bool(sid) and sid not in seen
    if sid:seen.add(sid)
    positions=[i for i in range(7,2007) if sid and str(raw.get('B'+str(i),'') or '')==sid]
    completed=sum(v[i] for i in positions);studentdate=max((w[i] for i in positions),default=0)
    blank=any(not norm(raw.get('F'+str(i))) and str(raw.get('G'+str(i),'') or '').strip()=='' for i in positions)
    recent=latest>0 and latest>=cutoff
    eligible=first and (bool(providedids) or (completed>0 and (studentdate>0 and studentdate>=window if recent else blank)))
    if eligible:selected.append(sid)
    cached={'R':studentdate,'S':int(eligible),'V':v[r],'W':w[r],'X':completed,'I':('Provided graduate' if providedids else 'Recent graduate' if recent else 'Current') if eligible else ''}
    for col,value in cached.items():
        a=col+str(r);source=a if r<=56 else col+'56';f=model['formulas'][source]
        f=re.sub(r'(:\$?[A-Z]+\$?)56\b',r'\g<1>2006',f)
        if r>56:f=Translator(f,origin=source).translate_formula(a)
        put('CIV',a,value,f,maps['CIV'].get(a,maps['CIV']['S7']).get('s','0'))
assert providedids and len(selected)==len(set(providedids)),'Recalculated downstream email caches are required if the provided roster changes.'
for sheet in roots:
    put(sheet,'B5',model['explanation'])
    row=next(r for r in roots[sheet].find('m:sheetData',n) if r.get('r')=='5');row.set('ht','72');row.set('customHeight','1')
    data[paths[sheet]]=E.tostring(roots[sheet],encoding='utf-8',xml_declaration=True)
calc=book.find('m:calcPr',n);calc.attrib.update(fullCalcOnLoad='1',forceFullCalc='1',calcMode='autoNoTable',iterate='1',iterateCount='100',iterateDelta='0.001')
data['xl/workbook.xml']=E.tostring(book,encoding='utf-8',xml_declaration=True)
out=root/'Enrolment Data and Tracking.xlsx'
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
    for p,value in data.items():z.writestr(p,value)
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None
    for p in z.namelist():
        if p.endswith(('.xml','.rels')):E.fromstring(z.read(p))
    changed={p for p in original if z.read(p)!=original[p]}
    assert changed<=set(paths[s] for s in roots)|{'xl/workbook.xml'}
    for s in ['CIVProvided','CIVStrata']:
        before=E.fromstring(original[paths[s]]);after=roots[s]
        a={c.get('r'):E.tostring(c) for c in before.findall('.//m:c',n) if int(re.search(r'\d+',c.get('r'))[0])>=6}
        b={c.get('r'):E.tostring(c) for c in after.findall('.//m:c',n) if int(re.search(r'\d+',c.get('r'))[0])>=6}
        assert a==b,'Source data changed: '+s
(root/'cohort-verification.json').write_text(json.dumps({'sourceSha256':hashlib.sha256((root/'cohort-before.xlsx').read_bytes()).hexdigest(),'selectedStudents':len(selected),'semester':semester,'year':year,'modifiedParts':sorted(changed),'sourceDataPreserved':True},indent=2))
print('Verified minimal patch: only CIV formulas, intake controls, three sheet explanations and recalculation settings changed. Source data and all downstream parts preserved. Selected:',len(selected))
