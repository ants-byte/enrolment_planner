"""Integrate the authored CIV component without round-tripping native workbook features."""
from pathlib import Path
import copy, hashlib, html, json, re, zipfile, xml.etree.ElementTree as E

ROOT=Path(__file__).resolve().parent
NS='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
N={'m':NS}
E.register_namespace('',NS);E.register_namespace('r',REL)
model=json.loads((ROOT/'model.json').read_text())
roster=json.loads((ROOT/'civ.json').read_text())
assert len(roster)==len({row[0] for row in roster})==15

def colnum(s):
    value=0
    for c in s:value=value*26+ord(c)-64
    return value

def patch(xml, address, formula=None, value=None, style=None):
    pattern=rf'<c\b[^>]*\br="{address}"[^>]*(?:/>|>.*?</c>)'
    match=re.search(pattern,xml,re.S)
    attrs=re.match(r'<c\b([^>]*?)(?:/?>)',match[0]).group(1).rstrip('/') if match else f' r="{address}"'
    attrs=re.sub(r'\s+t="[^"]*"','',attrs)
    if style is not None:attrs=re.sub(r'\s+s="[^"]*"','',attrs)+f' s="{style}"'
    original=match[0] if match else ''
    oldf=re.search(r'<f\b[^>]*>.*?</f>',original,re.S)
    f=oldf[0] if oldf else ''
    if formula is not None:
        fa=re.match(r'<f([^>]*)>',f).group(1) if f else ''
        f='<f'+fa+'>'+html.escape(formula,quote=False)+'</f>'
    if value is None:
        cached=re.search(r'<v>.*?</v>',original,re.S)
        v=cached[0] if cached else ''
    else:
        if isinstance(value,(int,float)):v='<v>'+str(value)+'</v>'
        elif f:attrs+=' t="str"';v='<v>'+html.escape(str(value),quote=False)+'</v>'
        else:attrs+=' t="inlineStr"';v='<is><t xml:space="preserve">'+html.escape(str(value),quote=False)+'</t></is>'
    cell='<c'+attrs+'>'+f+v+'</c>'
    if match:return xml[:match.start()]+cell+xml[match.end():]
    ri=int(re.search(r'\d+',address)[0]);row=re.search(rf'<row\b[^>]*\br="{ri}"[^>]*>.*?</row>',xml,re.S)
    if row:
        content=row[0];ci=colnum(re.match('[A-Z]+',address)[0]);before=None
        for other in re.finditer(r'<c\b[^>]*\br="([A-Z]+)\d+"',content):
            if colnum(other[1])>ci:before=other.start();break
        before=before if before is not None else content.rfind('</row>')
        return xml[:row.start()]+content[:before]+cell+content[before:]+xml[row.end():]
    data=re.search(r'<sheetData>.*?</sheetData>',xml,re.S);before=data.end()-len('</sheetData>')
    for other in re.finditer(r'<row\b[^>]*\br="(\d+)"',data[0]):
        if int(other[1])>ri:before=data.start()+other.start();break
    return xml[:before]+f'<row r="{ri}">'+cell+'</row>'+xml[before:]

def cached_rows(sheet,columns,start=5):
    data=model['sheets'][sheet]
    rows=[]
    for ri in range(start,max([int(re.search(r'\d+',a)[0]) for a in data])+1):
        vals=[data.get(f'{col}{ri}',{}).get('v','') for col in columns]
        if any(vals):rows.append(vals)
    return rows

def unique(values):return list(dict.fromkeys(values))
def unique_rows(rows):return [list(row) for row in dict.fromkeys(tuple(row) for row in rows)]
def display_key(key):
    return key[2:]+' (no Student ID)' if key.startswith('E:') else key[2:]+' (no Student ID/email)' if key.startswith('N:') else key
def xmlbytes(root):return E.tostring(root,encoding='utf-8',xml_declaration=True)
def expression_end(formula,start):
    depth=0;quoted=False
    for i in range(start,len(formula)):
        char=formula[i]
        if char=='"':quoted=not quoted
        if not quoted:
            if char=='(':depth+=1
            elif char==')':
                depth-=1
                if depth==0:return i+1
    raise AssertionError('Unbalanced source expression')

with zipfile.ZipFile(ROOT/'source.xlsx') as src,zipfile.ZipFile(ROOT/'civ-component.xlsx') as authored:
    original={item.filename:src.read(item.filename) for item in src.infolist()}
    changed={}
    sheets={name:original[f'xl/worksheets/sheet{number}.xml'].decode() for name,number in [('EmailLists',6),('MailEngineWorkings',29),('ContactRegisterWorkings',28)]}
    def setcell(sheet,address,formula=None,value=None,style=None):sheets[sheet]=patch(sheets[sheet],address,formula,value,style)
    def spill(sheet,anchor,columns,rows,formula=None):
        first=int(re.search(r'\d+',anchor)[0])
        for ri,values in enumerate(rows,first):
            for col,value in zip(columns,values):
                address=f'{col}{ri}';f=formula if address==anchor else None
                if f is not None or model['sheets'][sheet].get(address,{}).get('v','')!=str(value):setcell(sheet,address,f,value)
        # Native dynamic-array metadata is retained; extend only its declared result range.
        expr=rf'(<c\b[^>]*\br="{anchor}"[^>]*>.*?<f\b[^>]*\bref=")[^"]*(")'
        ref=anchor+(':'+columns[-1]+str(first+len(rows)-1) if len(rows)>1 or len(columns)>1 else '')
        sheets[sheet]=re.sub(expr,lambda m:m[1]+ref+m[2],sheets[sheet],count=1,flags=re.S)

    # Read exactly the same calculated component that was tested and rendered.
    component=E.fromstring(authored.read('xl/worksheets/sheet1.xml'))
    component_strings=[''.join(v.itertext()) for v in E.fromstring(authored.read('xl/sharedStrings.xml'))]
    values={}
    for cell in component.findall('m:sheetData/m:row/m:c',N):
        addr=cell.get('r');v=cell.findtext('m:v','',N)
        if cell.get('t')=='s':
            v=component_strings[int(v)];cell.set('t','inlineStr');old=cell.find('m:v',N);cell.remove(old)
            text=E.SubElement(E.SubElement(cell,'{'+NS+'}is'),'{'+NS+'}t');text.text=v
        values[addr]=v
        row=int(re.search(r'\d+',addr)[0]);cell.set('s','18' if addr=='B2' else '1223' if row==6 and re.match('[B-H]',addr) else '100' if re.match('B(?:[7-9]|1[0-9]|2[01])$',addr) else '0')
    assert int(float(values['K4']))==15
    civpairs=[[row[0],values[f'K{ri}']] for ri,row in enumerate(roster,7) if values.get(f'K{ri}')]
    civpairs+= [[row[0],values[f'L{ri}']] for ri,row in enumerate(roster,7) if values.get(f'L{ri}')]
    civmail=unique([row[1] for row in civpairs]);assert len(civmail)==15

    # Reuse the Diploma branches of the existing contact register, with a distinct CIV source.
    for anchor,needle,tail in [('A5','_xlfn.HSTACK(IF(TRIM(MPDiplomaGraduates','))),_xlfn._xlws.FILTER(_xlpm.data'),('R5','_xlfn.LET(_xlpm.sourceIDs,IF(TRIM(MPDiplomaGraduates',')))')]:
        formula=model['sheets']['ContactRegisterWorkings'][anchor]['f'];pos=formula.index(needle)
        if anchor=='A5':
            first_end=expression_end(formula,pos);second_start=formula.index('_xlfn.HSTACK(',first_end)
            split=expression_end(formula,second_start);branch=formula[pos:split];newformula=formula[:split]+','+branch.replace('MPDiplomaGraduates','MPCIVGraduates')+formula[split:]
            before=cached_rows('ContactRegisterWorkings',['A','B']);after=unique_rows(before+civpairs)
            spill('ContactRegisterWorkings','A5',['A','B'],after,newformula)
            spill('ContactRegisterWorkings','D5',['D'],[[x[0]] for x in after]);spill('ContactRegisterWorkings','F5',['F'],[[x[1]] for x in after])
        else:
            # Find the final source expression using balanced parentheses, not string trimming.
            depth=0;quoted=False;end=None
            for i in range(pos,len(formula)):
                char=formula[i]
                if char=='"':quoted=not quoted
                if not quoted:
                    if char=='(':depth+=1
                    elif char==')':
                        depth-=1
                        if depth==0:end=i+1;break
            assert end
            branch=formula[pos:end];newformula=formula[:end]+','+branch.replace('MPDiplomaGraduates','MPCIVGraduates')+formula[end:]
            cols=['R','S','T','U','V','W','X','Y','Z','AA','AB','AC']
            # R5 is twelve fields, matching the existing source schema.
            before=cached_rows('ContactRegisterWorkings',cols)
            added=[[id,'MPCIVGraduates',family,given,'','','','S'+id+'@student.mp.edu.au','','','',''] for id,given,family in roster]
            spill('ContactRegisterWorkings','R5',cols,unique_rows(before+added),newformula)

    # Known-contact membership includes CIV without misclassifying these students as Diploma.
    for anchor,old,new in [('DA5','MPDiplomaGraduates[Student ID],','MPDiplomaGraduates[Student ID],MPCIVGraduates[Student ID],'),('DB5','MPDiplomaGraduates[Institute Email],','MPDiplomaGraduates[Institute Email],MPCIVGraduates[Primary Email],MPCIVGraduates[Institute Email],')]:
        formula=model['sheets']['MailEngineWorkings'][anchor]['f'];assert old in formula
        col=re.match('[A-Z]+',anchor)[0];prior=[r[0] for r in cached_rows('MailEngineWorkings',[col])]
        addition=[r[0] for r in roster] if anchor=='DA5' else civmail
        spill('MailEngineWorkings',anchor,[col],[[v] for v in unique(prior+addition)],formula.replace(old,new,1))

    # The only shared collection directly taking Diploma is AN4; other shared lists derive from it.
    original_an=model['sheets']['MailEngineWorkings']['AN4']
    setcell('MailEngineWorkings','AN4',original_an['f']+'&";"&mpCIVGraduatesEmailList',original_an['v']+';'+values['K3'])
    contact=dict((mail,id) for id,mail in cached_rows('MailEngineWorkings',['DG','DH']))
    contact.update((mail,id) for id,mail in cached_rows('ContactRegisterWorkings',['A','B']))
    contact.update((mail,id) for id,mail in civpairs)
    shared_counts={}
    for anchor in ['AN5','AP5']:
        col=anchor[:-1];prior=[r[0] for r in cached_rows('MailEngineWorkings',[col])];after=unique(prior+civmail)
        spill('MailEngineWorkings',anchor,[col],[[v] for v in after])
        row=39 if anchor=='AN5' else 41
        keys=unique([contact.get(mail,'E:'+mail) for mail in after]);display=[display_key(key) for key in keys]
        shared_counts[row]=len(keys)
        for col,value in [('C','; '.join(after)+';'),('D',len(keys)),('E',len(after)),('F','; '.join(display))]:setcell('EmailLists',col+str(row),value=value)
    priorpairs=cached_rows('MailEngineWorkings',['CU','CV']);allpairs=unique_rows(priorpairs+civpairs)
    spill('MailEngineWorkings','CU5',['CU','CV'],allpairs)
    allmail=unique([row[1] for row in allpairs if row[1]])
    spill('MailEngineWorkings','CW5',['CW'],[[v] for v in allmail]);spill('MailEngineWorkings','CF5',['CF'],[[v] for v in allmail])
    allkeys=unique([row[0] for row in allpairs if row[0]])
    shared_counts[42]=len(allkeys)
    for col,value in [('C','; '.join(allmail)+';'),('D',len(allkeys)),('E',len(allmail)),('F','; '.join(display_key(key) for key in allkeys))]:setcell('EmailLists',col+'42',value=value)
    setcell('MailEngineWorkings','AP4',value=html.unescape(re.search(r'<c\b[^>]*r="C39"[^>]*>.*?<v>(.*?)</v>',sheets['EmailLists'],re.S)[1])+model['sheets']['EmailLists']['C27']['v'])
    for row in [39,41]:
        old=model['sheets']['EmailLists']['B'+str(row)]['v'];setcell('EmailLists','B'+str(row),value=old.replace('MP Diploma','MP Diploma, MP Certificate IV'))
    oldcount=model['sheets']['EmailLists']['D39']['v'];newcount=len(unique([contact.get(r[0],'E:'+r[0]) for r in cached_rows('MailEngineWorkings',['AN'])]+[id for id,mail in civpairs]))
    setcell('EmailLists','B7',value=model['sheets']['EmailLists']['B7']['v'].replace(oldcount+' students',str(newcount)+' students',1))
    for address,cell in model['sheets']['EmailLists'].items():
        if address.startswith('AA') and any('B'+str(row) in cell['f'] for row in [39,41,42]):
            value=cell['v']
            for row in [39,41,42]:
                if 'B'+str(row) in cell['f']:value=value.replace('('+model['sheets']['EmailLists']['D'+str(row)]['v']+' students)','('+str(shared_counts[row])+' students)')
            value=value.replace('MP Diploma','MP Diploma, MP Certificate IV')
            setcell('EmailLists',address,value=value)

    # Add the separate CIV output and expose it to the existing chaser's batch picker.
    labels={'B78':'MP Certificate IV Cyber Security graduates','G78':'MP Certificate IV in Cyber Security; supplied graduate roster. Existing email exclusions and future-intake exclusions apply.'}
    for addr,value in labels.items():setcell('EmailLists',addr,value=value,style=model['sheets']['EmailLists'].get(addr[0]+'32',{}).get('s') or '0')
    for address,formula,value in [('C78','IF(mpCIVGraduatesEmailList="","",mpCIVGraduatesEmailList&";")',values['K3']+';'),('D78','mpCIVGraduatesEmailList_Count',15),('E78',"'MP CIV'!K5",15),('F78','_xlfn.TEXTJOIN("; ",TRUE,\'MP CIV\'!N7:N21)','; '.join(row[0] for row in roster))]:setcell('EmailLists',address,formula,value,model['sheets']['EmailLists'].get(address[0]+'32',{}).get('s') or '0')
    setcell('EmailLists','AA24','"Certificate IV: "&B78&" ("&D78&" students)"','Certificate IV: MP Certificate IV Cyber Security graduates (15 students)')
    setcell('EmailLists','AB24','ROW(B78)',78)

    # Append only the authored sheet/table and the required package registrations.
    new_sheet_num=max(int(re.search(r'sheet(\d+)\.xml$',p)[1]) for p in original if re.match(r'xl/worksheets/sheet\d+\.xml$',p))+1
    new_table_num=max(int(re.search(r'table(\d+)\.xml$',p)[1]) for p in original if re.match(r'xl/tables/table\d+\.xml$',p))+1
    new_sheet=f'xl/worksheets/sheet{new_sheet_num}.xml';new_table=f'xl/tables/table{new_table_num}.xml'
    table=E.fromstring(authored.read('xl/tables/table1.xml'));table.set('id',str(new_table_num))
    oldstyle=E.fromstring(original[model['tables']['MPDiplomaGraduates']['path']]).find('m:tableStyleInfo',N)
    table.remove(table.find('m:tableStyleInfo',N));table.append(copy.deepcopy(oldstyle))
    cols=component.find('m:cols',N);E.SubElement(cols,'{'+NS+'}col',{'min':'11','max':'14','hidden':'1','width':'18','customWidth':'1'})
    changed[new_sheet]=xmlbytes(component);changed[new_table]=xmlbytes(table)
    sheetrels=E.fromstring(authored.read('xl/worksheets/_rels/sheet1.xml.rels'))
    for rel in sheetrels:rel.set('Target','../tables/table'+str(new_table_num)+'.xml')
    changed[f'xl/worksheets/_rels/sheet{new_sheet_num}.xml.rels']=xmlbytes(sheetrels)
    workbook=original['xl/workbook.xml'].decode();maxid=max(int(s.get('sheetId')) for s in E.fromstring(workbook).find('m:sheets',N))+1
    relationships=original['xl/_rels/workbook.xml.rels'].decode();rid='rId'+str(1+max(int(r.get('Id')[3:]) for r in E.fromstring(relationships)))
    newtag=f'<sheet name="MP CIV" sheetId="{maxid}" r:id="{rid}"/>'
    workbook=re.sub(r'(<sheet\b[^>]*name="Diploma"[^>]*/>)',lambda m:m[1]+newtag,workbook,count=1)
    assert 'name="MP CIV"' in workbook
    named=''.join(f'<definedName name="{name}">{html.escape(ref,quote=False)}</definedName>' for name,ref in [('mpCIVGraduatesEmailList',"'MP CIV'!$K$3"),('mpCIVGraduatesEmailList_Count',"'MP CIV'!$K$4")])
    workbook=workbook.replace('</definedNames>',named+'</definedNames>')
    calc=re.search(r'<calcPr\b[^>]*/>',workbook)
    if calc:
        attrs=re.findall(r'(\w+)="([^"]*)"',calc[0]);attrs=dict(attrs);attrs.update(calcMode='autoNoTable',iterate='1',iterateCount='100',iterateDelta='0.001',fullCalcOnLoad='1',forceFullCalc='1')
        workbook=workbook[:calc.start()]+'<calcPr '+''.join(f'{k}="{v}" ' for k,v in attrs.items())+'/>'+workbook[calc.end():]
    changed['xl/workbook.xml']=workbook.encode()
    tag=f'<Relationship Id="{rid}" Type="{REL}/worksheet" Target="worksheets/sheet{new_sheet_num}.xml"/>'
    changed['xl/_rels/workbook.xml.rels']=relationships.replace('</Relationships>',tag+'</Relationships>').encode()
    types=original['[Content_Types].xml'].decode();types=types.replace('</Types>',f'<Override PartName="/{new_sheet}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/{new_table}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.table+xml"/></Types>');changed['[Content_Types].xml']=types.encode()
    for name,num in [('EmailLists',6),('MailEngineWorkings',29),('ContactRegisterWorkings',28)]:changed[f'xl/worksheets/sheet{num}.xml']=sheets[name].encode()
    # Update application sheet metadata while preserving its existing property schema.
    if 'docProps/app.xml' in original:
        app=original['docProps/app.xml'].decode();app=app.replace('<vt:i4>41</vt:i4>','<vt:i4>42</vt:i4>',1)
        title=re.search(r'(<TitlesOfParts>.*?<vt:vector[^>]*size=")(\d+)("[^>]*>)(.*?)(</vt:vector>)',app,re.S)
        if title:
            contents=title[4].replace('<vt:lpstr>Diploma</vt:lpstr>','<vt:lpstr>Diploma</vt:lpstr><vt:lpstr>MP CIV</vt:lpstr>',1)
            assert contents!=title[4]
            app=app[:title.start()]+title[1]+str(int(title[2])+1)+title[3]+contents+title[5]+app[title.end():]
        changed['docProps/app.xml']=app.encode()
    destination=ROOT/'Enrolment Data and Tracking.xlsx'
    with zipfile.ZipFile(destination,'w',compression=zipfile.ZIP_DEFLATED) as result:
        for item in src.infolist():result.writestr(item,changed.pop(item.filename,original[item.filename]))
        for name,data in changed.items():result.writestr(name,data)
    with zipfile.ZipFile(destination) as result:
        assert result.testzip() is None
        for name in result.namelist():
            if name.endswith('.xml') or name.endswith('.rels'):E.fromstring(result.read(name))
        modified=[name for name in original if result.read(name)!=original[name]]
        assert set(modified)<=set(['xl/workbook.xml','xl/_rels/workbook.xml.rels','[Content_Types].xml','docProps/app.xml','xl/worksheets/sheet6.xml','xl/worksheets/sheet28.xml','xl/worksheets/sheet29.xml'])
        for part in original:
            if any(s in part for s in ['customXml','queryTables','connections.xml','xl/tables/','xl/styles.xml']):assert result.read(part)==original[part],part
        for row in [39,41,42,78]:
            root=E.fromstring(result.read('xl/worksheets/sheet6.xml'));cell=root.find(f'.//m:c[@r="C{row}"]',N);text=cell.findtext('m:v','',N)
            assert all(mail in html.unescape(text).lower() for mail in civmail),(row,'missing CIV')
        assert result.read('xl/worksheets/sheet24.xml')==original['xl/worksheets/sheet24.xml'],'Diploma roster changed'
    report={'sourceSha256':hashlib.sha256((ROOT/'source.xlsx').read_bytes()).hexdigest(),'students':len(roster),'eligibleRecipients':len(civmail),'sourceSheet':'MP CIV','emailListRow':78,'sharedEmailListRows':[39,41,42],'sharedStudentCounts':shared_counts,'modifiedExistingParts':modified,'nativeFeaturesPreserved':True,'nativeExcelRecalculation':'Required on open; saved mailing results independently updated and checked.'}
    (ROOT/'verification.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
