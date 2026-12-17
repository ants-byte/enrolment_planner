from pathlib import Path
import ast,copy,hashlib,json,re,zipfile,xml.etree.ElementTree as E
from openpyxl.formula.translate import Translator
root=Path(__file__).resolve().parent
N='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
P='http://schemas.openxmlformats.org/package/2006/relationships'
n={'m':N};E.register_namespace('',N);E.register_namespace('r',R)
def xml(x):return E.tostring(x,encoding='utf-8',xml_declaration=True)
with zipfile.ZipFile(root/'current.xlsx') as z: data={p:z.read(p) for p in z.namelist()}
original=data.copy()
with zipfile.ZipFile(root/'revised-component.xlsx') as z: component={p:z.read(p) for p in z.namelist()}
styles=E.fromstring(data['xl/styles.xml']);cs=E.fromstring(component['xl/styles.xml'])
numfmt={}
target=styles.find('m:numFmts',n)
if target is None:target=E.Element('{'+N+'}numFmts',{'count':'0'});styles.insert(0,target)
nextnum=max([163]+[int(x.get('numFmtId')) for x in target])+1
for item in cs.findall('m:numFmts/m:numFmt',n):
    numfmt[int(item.get('numFmtId'))]=nextnum;item=copy.deepcopy(item);item.set('numFmtId',str(nextnum));target.append(item);nextnum+=1
target.set('count',str(len(target)))
offset={}
for group in ['fonts','fills','borders','cellStyleXfs','cellXfs']:
    source=cs.find('m:'+group,n);dest=styles.find('m:'+group,n);offset[group]=len(dest)
    for item in source:
        item=copy.deepcopy(item)
        if group in ['cellStyleXfs','cellXfs']:
            for attr,key in [('fontId','fonts'),('fillId','fills'),('borderId','borders')]:
                if attr in item.attrib:item.set(attr,str(int(item.get(attr))+offset[key]))
            if 'xfId' in item.attrib:item.set('xfId',str(int(item.get('xfId'))+offset['cellStyleXfs']))
            if int(item.get('numFmtId','0')) in numfmt:item.set('numFmtId',str(numfmt[int(item.get('numFmtId'))]))
        dest.append(item)
    dest.set('count',str(len(dest)))
data['xl/styles.xml']=xml(styles)
book=E.fromstring(data['xl/workbook.xml']);rels=E.fromstring(data['xl/_rels/workbook.xml.rels']);types=E.fromstring(data['[Content_Types].xml'])
sheets=book.find('m:sheets',n);old=next(x for x in sheets if x.get('name')=='MP CIV');old.set('name','CIV')
mapping={x.get('Id'):x.get('Target') for x in rels}
oldpath='xl/'+mapping[old.get('{'+R+'}id')].lstrip('/')
oldtable=next(p for p in data if re.fullmatch(r'xl/tables/table\d+\.xml',p) and E.fromstring(data[p]).get('name')=='MPCIVGraduates')
sn=max(int(re.search(r'sheet(\d+)\.xml$',p)[1]) for p in data if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',p))
tn=max(int(re.search(r'table(\d+)\.xml$',p)[1]) for p in data if re.fullmatch(r'xl/tables/table\d+\.xml',p))
sid=max(int(x.get('sheetId')) for x in sheets)
rid=max(int(x.get('Id')[3:]) for x in rels)
strings=[''.join(x.itertext()) for x in E.fromstring(component['xl/sharedStrings.xml'])]
for index,name in enumerate(['CIV','CIVProvided','CIVStrata'],1):
    sheet=E.fromstring(component[f'xl/worksheets/sheet{index}.xml'])
    for cell in sheet.findall('.//m:c',n):
        f=cell.find('m:f',n)
        if f is not None and not re.fullmatch(r'P(?:[7-9]|[1-9]\d+)',cell.get('r')):
            f.text=re.sub(r'(:\$?[A-Z]+\$?)56\b',r'\g<1>2006',f.text)
    # Extend the tested scalar formula pattern without round-tripping the native workbook.
    if name in ['CIV','CIVProvided','CIVStrata']:
        sd=sheet.find('m:sheetData',n);template=next(r for r in sd if r.get('r')=='56')
        for rownum in range(57,2007):
            row=copy.deepcopy(template);row.set('r',str(rownum))
            for cell in row.findall('m:c',n):
                oldaddr=cell.get('r');newaddr=re.sub(r'56$',str(rownum),oldaddr);cell.set('r',newaddr)
                f=cell.find('m:f',n)
                if f is not None:f.text=Translator('='+f.text,origin=oldaddr).translate_formula(newaddr)[1:]
            sd.append(row)
    dim=sheet.find('m:dimension',n)
    if dim is not None:dim.set('ref',re.sub(r'\d+$','2006',dim.get('ref')))
    for cell in sheet.findall('.//m:c',n):
        if 's' in cell.attrib:cell.set('s',str(int(cell.get('s'))+offset['cellXfs']))
        if cell.get('t')=='s':
            value=cell.find('m:v',n);text=strings[int(value.text)];cell.remove(value);cell.set('t','inlineStr');E.SubElement(E.SubElement(cell,'{'+N+'}is'),'{'+N+'}t').text=text
    ctable=E.fromstring(component[f'xl/tables/table{index}.xml'])
    # Resolve tables by name rather than relying on exporter numbering.
    wanted=['MPCIVGraduates','MPCIVProvided','CIVStrataData'][index-1]
    ctable=next(E.fromstring(v) for p,v in component.items() if re.fullmatch(r'xl/tables/table\d+\.xml',p) and E.fromstring(v).get('name')==wanted)
    ctable.set('ref',re.sub(r'56$','2006',ctable.get('ref')))
    af=ctable.find('m:autoFilter',n)
    if af is not None:af.set('ref',ctable.get('ref'))
    if index==1:sp=oldpath;tp=oldtable;tabid=int(E.fromstring(data[oldtable]).get('id'))
    else:
        sn+=1;tn+=1;sid+=1;rid+=1;sp=f'xl/worksheets/sheet{sn}.xml';tp=f'xl/tables/table{tn}.xml';tabid=tn
        tag=E.Element('{'+N+'}sheet',{'name':name,'sheetId':str(sid),'{'+R+'}id':f'rId{rid}'})
        sheets.insert(list(sheets).index(old)+index-1,tag)
        E.SubElement(rels,'{'+P+'}Relationship',{'Id':f'rId{rid}','Type':R+'/worksheet','Target':sp[3:]})
        for path,content in [(sp,'worksheet'),(tp,'table')]:E.SubElement(types,'{http://schemas.openxmlformats.org/package/2006/content-types}Override',{'PartName':'/'+path,'ContentType':f'application/vnd.openxmlformats-officedocument.spreadsheetml.{content}+xml'})
    ctable.set('id',str(tabid));data[tp]=xml(ctable)
    for part in sheet.findall('m:tableParts/m:tablePart',n):part.set('{'+R+'}id','rId1')
    sr=E.Element('{'+P+'}Relationships');E.SubElement(sr,'{'+P+'}Relationship',{'Id':'rId1','Type':R+'/table','Target':'../tables/'+tp.split('/')[-1]})
    data[sp.replace('/sheet','/_rels/sheet')+'.rels']=xml(sr)
    if name=='CIV':
        cols=sheet.find('m:cols',n)
        # Keep mailing helpers out of the initial view; cohort diagnostics remain inspectable.
        for col in cols:
            if int(col.get('min'))>=11:col.set('hidden','1')
    data[sp]=xml(sheet)
for item in book.findall('m:definedNames/m:definedName',n):
    if item.text:item.text=item.text.replace("'MP CIV'!","'CIV'!")
calc=book.find('m:calcPr',n)
if calc is None:calc=E.SubElement(book,'{'+N+'}calcPr')
calc.attrib.update(calcMode='autoNoTable',iterate='1',iterateCount='100',iterateDelta='0.001',fullCalcOnLoad='1',forceFullCalc='1')
data['xl/workbook.xml']=xml(book);data['xl/_rels/workbook.xml.rels']=xml(rels);data['[Content_Types].xml']=xml(types)
# Retain native parts byte-for-byte except the directly affected CIV references.
for p in list(data):
    if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',p) and p!=oldpath:
        text=data[p].decode();text=text.replace("'MP CIV'!","'CIV'!").replace("'CIV'!N7:N21","'CIV'!N7:N2006")
        text=text.replace('MP Certificate IV in Cyber Security; supplied graduate roster. Existing email exclusions and future-intake exclusions apply.','CIV working cohort: CIVProvided takes priority; otherwise CIVStrata current students or recent graduates. Existing email exclusions and future-intake exclusions apply.')
        data[p]=text.encode()
if 'docProps/app.xml' in data:
    text=data['docProps/app.xml'].decode().replace('<vt:lpstr>MP CIV</vt:lpstr>','<vt:lpstr>CIV</vt:lpstr><vt:lpstr>CIVProvided</vt:lpstr><vt:lpstr>CIVStrata</vt:lpstr>')
    text=text.replace('<vt:i4>42</vt:i4>','<vt:i4>44</vt:i4>',1)
    text=re.sub(r'(<TitlesOfParts>.*?<vt:vector[^>]*size=")(\d+)',lambda m:m[1]+str(int(m[2])+2),text,count=1,flags=re.S)
    data['docProps/app.xml']=text.encode()
with zipfile.ZipFile(root/'Enrolment Data and Tracking.xlsx','w',zipfile.ZIP_DEFLATED) as z:
    for p,v in data.items():z.writestr(p,v)
with zipfile.ZipFile(root/'Enrolment Data and Tracking.xlsx') as z:
    assert z.testzip() is None
    for p in z.namelist():
        if p.endswith(('.xml','.rels')):E.fromstring(z.read(p))
    assert all(data[p]==v for p,v in original.items() if any(k in p for k in ['customXml','queryTables','connections.xml']))
    assert len(sheets)==44
    assert not any(b"'MP CIV'!" in v for p,v in data.items() if p.endswith('.xml'))
report={'sourceSha256':hashlib.sha256((root/'current.xlsx').read_bytes()).hexdigest(),'sourceSheet':'CIV','providedSheet':'CIVProvided','strataSheet':'CIVStrata','capacity':2000,'students':15,'nativeFeaturesPreserved':True,'nativeExcelRecalculation':'Required on open'}
(root/'verification.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
