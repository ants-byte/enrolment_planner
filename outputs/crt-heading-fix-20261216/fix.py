from pathlib import Path
import zipfile,xml.etree.ElementTree as E,json,re,copy,hashlib,shutil,posixpath,collections,html
ROOT=Path(__file__).resolve().parent
TARGET=Path(r'C:/Users/addve/OneDrive - Melbourne Polytechnic/General - Bachelor of Information Technology Operations/Enrol 27_S1/Enrolment System/Enrolment Data and Tracking.xlsx')
backup=ROOT/'before.xlsx';shutil.copy2(TARGET,backup)
NS='http://schemas.openxmlformats.org/spreadsheetml/2006/main';REL='http://schemas.openxmlformats.org/officeDocument/2006/relationships';n={'m':NS}
with zipfile.ZipFile(backup) as z:
    original={p:z.read(p) for p in z.namelist()};infos=z.infolist()
book=E.fromstring(original['xl/workbook.xml']);sheets=list(book.find('m:sheets',n));rels={r.get('Id'):r.get('Target') for r in E.fromstring(original['xl/_rels/workbook.xml.rels'])}
paths={s.get('name'):rels[s.get('{'+REL+'}id')].lstrip('/') if rels[s.get('{'+REL+'}id')].startswith('/') else posixpath.normpath('xl/'+rels[s.get('{'+REL+'}id')]) for s in sheets}
strings=[''.join(s.itertext()) for s in E.fromstring(original['xl/sharedStrings.xml'])]
tree=E.fromstring(original[paths['CRT']]);cells={c.get('r'):c for c in tree.findall('.//m:c',n)}
def value(c):return strings[int(c.findtext('m:v','0',n))] if c.get('t')=='s' else ''.join(c.find('m:is',n).itertext()) if c.get('t')=='inlineStr' else c.findtext('m:v','',n)
norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
headers={a:value(c) for a,c in cells.items() if re.search(r'\d+',a)[0]=='7'}
review=next(a for a,text in headers.items() if norm(text)=='reviewstudentid')
def cn(a):
    num=0
    for char in re.match('[A-Z]+',a.upper())[0]:num=num*26+ord(char)-64
    return num
selected={a:text for a,text in headers.items() if cn(a)>=cn(review) and norm(text) in ['reviewstudentid','proposedcreditcodes','creditdocument','amendmentcodes','amendmentdocument']}
assert len(selected)==5,selected
print('Direct site review headings:',selected,flush=True)
# Resolve cross-sheet A1 references and defined names to the five review data columns.
cellref=r'\$?([A-Z]{1,3})(?:\$?(\d+))?'
ref=re.compile(r"(?:'CRT'|(?<![\w\]])CRT)!"+cellref+r'(?::'+cellref+r')?',re.I)
names={x.get('name').lower():x.text or '' for x in book.findall('m:definedNames/m:definedName',n) if x.get('localSheetId') is None}
quoted=re.compile(r'"(?:[^"]|"")*"');ident=re.compile(r'(?<![\w.])[A-Za-z_][A-Za-z0-9_.]*')
def direct(expr):
    out=set()
    for m in ref.finditer(quoted.sub(' ',expr)):
        lo=cn(m[1]);hi=cn(m[3] or m[1]);low=int(m[2] or 1);high=int(m[4] or m[2] or 1048576)
        if high<8:continue
        out.update(a for a in selected if min(lo,hi)<=cn(a)<=max(lo,hi))
    return out
deps={key:direct(expr) for key,expr in names.items()};edges={key:{t.lower() for t in ident.findall(quoted.sub(' ',expr)) if t.lower() in names} for key,expr in names.items()}
changed=True
while changed:
    changed=False
    for key,links in edges.items():
        before=len(deps[key])
        for link in links:deps[key].update(deps[link])
        changed|=before!=len(deps[key])
consumers={a:{} for a in selected}
for sheet,path in paths.items():
    if sheet=='CRT':continue
    for m in re.finditer(r'<c\b([^>]*?)(?<!/)>(.*?)</c>',original[path].decode(),re.S):
        f=re.search(r'<f\b[^>]*>(.*?)</f>',m[2],re.S)
        if not f:continue
        expr=html.unescape(f[1]);refs=direct(expr)
        for token in ident.findall(quoted.sub(' ',expr)):refs.update(deps.get(token.lower(),()))
        if refs:
            address=re.search(r'\br="([A-Z]+\d+)"',m[1])[1]
            for a in refs:consumers[a].setdefault(sheet,address)
print('Other-sheet formula consumers:',consumers,flush=True)
styles=E.fromstring(original['xl/styles.xml']);fonts=styles.find('m:fonts',n);xfs=styles.find('m:cellXfs',n);oldfonts=len(fonts);oldxfs=len(xfs)
with zipfile.ZipFile(ROOT.parent/'workbook-column-audit-20261216/heading-format-component.xlsx') as z:
    palette=E.fromstring(z.read('xl/styles.xml'));pc={c.get('r'):c for c in E.fromstring(z.read('xl/worksheets/sheet1.xml')).findall('.//m:c',n)}
    xf=palette.find('m:cellXfs',n)[int(pc['C5'].get('s'))];green=copy.deepcopy(palette.find('m:fonts',n)[int(xf.get('fontId'))].find('m:color',n))
assert green.get('rgb')[-6:]=='00FF00'
E.register_namespace('',NS);cache={};text=original[paths['CRT']].decode();newids={}
for address in selected:
    old=int(cells[address].get('s','0'));italic=bool(consumers[address]);key=(old,italic)
    if key not in cache:
        xf=copy.deepcopy(xfs[old]);font=copy.deepcopy(fonts[int(xf.get('fontId','0'))])
        for child in list(font):
            if child.tag in ['{'+NS+'}color','{'+NS+'}i']:font.remove(child)
        font.append(copy.deepcopy(green))
        if italic:E.SubElement(font,'{'+NS+'}i')
        xf.set('fontId',str(len(fonts)));xf.set('applyFont','1');fonts.append(font);cache[key]=len(xfs);xfs.append(xf)
    newids[address]=cache[key]
    pattern=rf'<c\b[^>]*\br="{address}"[^>]*(?:/>|>.*?</c>)';m=re.search(pattern,text,re.S);assert m
    new=re.sub(r'\bs="\d+"',f's="{cache[key]}"',m[0],count=1) if re.search(r'\bs="\d+"',m[0]) else m[0].replace('<c ',f'<c s="{cache[key]}" ',1)
    text=text[:m.start()]+new+text[m.end():]
styletext=original['xl/styles.xml'].decode()
for group,items,count in [('fonts',fonts,oldfonts),('cellXfs',xfs,oldxfs)]:
    m=re.search(rf'<{group}\b[^>]*>.*?</{group}>',styletext,re.S);assert m
    new=re.sub(r'\bcount="\d+"',f'count="{len(items)}"',m[0],count=1)
    extra=''.join(E.tostring(x,encoding='unicode').replace(' xmlns="'+NS+'"','') for x in list(items)[count:])
    new=new.replace('</'+group+'>',extra+'</'+group+'>');styletext=styletext[:m.start()]+new+styletext[m.end():]
changes={paths['CRT']:text.encode(),'xl/styles.xml':styletext.encode()}
out=ROOT/'Enrolment Data and Tracking.xlsx'
with zipfile.ZipFile(out,'w') as z:
    for info in infos:z.writestr(info,changes.get(info.filename,original[info.filename]))
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None
    for p,data in original.items():
        if p not in changes:assert z.read(p)==data,p
    after=E.fromstring(z.read(paths['CRT']));newcells={c.get('r'):c for c in after.findall('.//m:c',n)}
    assert cells.keys()==newcells.keys()
    for a,c in newcells.items():
        if a in selected:c.set('s',cells[a].get('s','0'))
        assert E.tostring(c)==E.tostring(cells[a]),a
    for p in ['xl/workbook.xml','xl/styles.xml',paths['CRT']]:
        data=z.read(p).decode();decl=set(re.findall(r'xmlns:([\w]+)=',data))
        for m in re.finditer(r'\b(?:Ignorable|Requires)="([^"]+)"',data):assert set(m[1].split())<=decl,(p,m[1])
        E.fromstring(z.read(p))
report={'sourceSha256':hashlib.sha256(backup.read_bytes()).hexdigest(),'outputSha256':hashlib.sha256(out.read_bytes()).hexdigest(),'headings':selected,'otherSheetConsumers':consumers,'onlyFiveHeaderStylesAndAppendedFontStylesChanged':True,'namespaceDeclarationsPreserved':True}
(ROOT/'verification.json').write_text(json.dumps(report,indent=2))
print('Verified five green review headings. Data, formulas, other headings and compatibility metadata preserved.',flush=True)
