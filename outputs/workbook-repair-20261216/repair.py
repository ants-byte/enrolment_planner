from pathlib import Path
import zipfile,re,json,hashlib,shutil,io
from lxml import etree as E
ROOT=Path(__file__).resolve().parent
TARGET=Path(r'C:/Users/addve/OneDrive - Melbourne Polytechnic/General - Bachelor of Information Technology Operations/Enrol 27_S1/Enrolment System/Enrolment Data and Tracking.xlsx')
backup=ROOT/'before-repair.xlsx';shutil.copy2(TARGET,backup)
clean=ROOT.parent/'mp-civ-20261216/source.xlsx'
def decode(raw):return raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig')
decl=re.compile(r'xmlns:([\w]+)=[\"\x27]([^\"\x27]+)[\"\x27]')
compat=re.compile(r'(?<![\w])(?:(?:[\w]+):)?(?:Ignorable|Requires|MustUnderstand|ProcessContent|PreserveElements|PreserveAttributes)="([^"]+)"')
registry={}
with zipfile.ZipFile(clean) as z:
    for name in z.namelist():
        if name.endswith(('.xml','.rels')):
            for prefix,uri in decl.findall(decode(z.read(name))):
                if not re.fullmatch(r'ns\d+',prefix):registry[prefix]=uri
with zipfile.ZipFile(backup) as z:
    info=z.infolist();original={x.filename:z.read(x.filename) for x in info}
fixed={};diagnosis=[]
for name,raw in original.items():
    if not name.endswith(('.xml','.rels')):continue
    text=decode(raw);all_decl=dict(decl.findall(text));needed=set()
    for match in compat.finditer(text):needed.update(t.split(':')[0] for t in match[1].split())
    missing=sorted(needed-set(all_decl))
    if missing:
        assert all(p in registry for p in missing),(name,missing)
        root=re.search(r'<(?![?!])[^>]+>',text)
        insertion=''.join(f' xmlns:{p}="{registry[p]}"' for p in missing)
        position=root.end()-2 if root[0].endswith('/>') else root.end()-1
        result=text[:position]+insertion+text[position:]
        assert result[:position]+result[position+len(insertion):]==text
        fixed[name]=result.encode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8')
        diagnosis.append({'part':name,'restoredPrefixes':missing})
destination=ROOT/'Enrolment Data and Tracking.xlsx'
with zipfile.ZipFile(destination,'w') as z:
    for item in info:z.writestr(item,fixed.get(item.filename,original[item.filename]))
with zipfile.ZipFile(destination) as z:
    assert z.testzip() is None
    for name in z.namelist():
        data=z.read(name)
        if name not in fixed:assert data==original[name],name
        if not name.endswith(('.xml','.rels')):continue
        # Validate compatibility prefix values against each element's actual namespace scope.
        for _,elem in E.iterparse(io.BytesIO(data),events=('start','end'),huge_tree=True):
            if elem.tag is None:continue
            for attr,value in elem.attrib.items():
                local=attr.split('}')[-1]
                if local in ['Ignorable','Requires','MustUnderstand','ProcessContent','PreserveElements','PreserveAttributes']:
                    for token in value.split():assert token.split(':')[0] in elem.nsmap,(name,local,token)
            if elem.getparent() is not None and not len(elem):
                elem.clear()
                while elem.getprevious() is not None:del elem.getparent()[0]
    workbook=E.fromstring(z.read('xl/workbook.xml'));n={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    assert {'CIV','CIVProvided','CIVStrata'}<={s.get('name') for s in workbook.find('m:sheets',n)}
report={'sourceSha256':hashlib.sha256(backup.read_bytes()).hexdigest(),'outputSha256':hashlib.sha256(destination.read_bytes()).hexdigest(),'repairs':diagnosis,'onlyNamespaceDeclarationsChanged':True,'compatibilityPrefixScopesValidated':True,'allOtherPartsPreserved':True}
(ROOT/'verification.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2),flush=True)
