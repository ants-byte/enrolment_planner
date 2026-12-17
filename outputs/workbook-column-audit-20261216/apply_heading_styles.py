from pathlib import Path
import json,copy,hashlib,re,zipfile,xml.etree.ElementTree as E,collections
ROOT=Path(__file__).resolve().parent;NS='http://schemas.openxmlformats.org/spreadsheetml/2006/main';n={'m':NS}
audit=json.loads((ROOT/'column-audit.json').read_text());inv=json.loads((ROOT/'tracking-inventory.json').read_text())
with zipfile.ZipFile(ROOT/'tracking-before.xlsx') as z:original={p:z.read(p) for p in z.namelist()}
styles=E.fromstring(original['xl/styles.xml']);fonts=styles.find('m:fonts',n);xfs=styles.find('m:cellXfs',n)
with zipfile.ZipFile(ROOT/'heading-format-component.xlsx') as z:
    palette=E.fromstring(z.read('xl/styles.xml'));pf=palette.find('m:fonts',n);px=palette.find('m:cellXfs',n)
    cells={c.get('r'):c for c in E.fromstring(z.read('xl/worksheets/sheet1.xml')).findall('.//m:c',n)}
    def color(a):return copy.deepcopy(pf[int(px[int(cells[a].get('s','0'))].get('fontId','0'))].find('m:color',n))
    colors={'site':color('C5'),'working only':color('E5'),'other sheet':color('F5')}
    italic=copy.deepcopy(pf[int(px[int(cells['D5'].get('s','0'))].get('fontId','0'))].find('m:i',n))
assert {k:v.get('rgb')[-6:] for k,v in colors.items()}=={'site':'00FF00','working only':'66B2FF','other sheet':'D9A0FF'}
newstyles={};changed=collections.defaultdict(dict)
for c in audit['columns']:
    kind=c['classification']
    if kind not in colors:continue
    sheet=next(s for s in inv['sheets'] if s['name']==c['sheet']);path=sheet['path'];text=changed[path].get('xml',original[path].decode())
    pattern=rf'<c\b[^>]*\br="{c["address"]}"[^>]*(?:/>|>.*?</c>)';match=re.search(pattern,text,re.S)
    assert match is not None,c['address']
    cell=E.fromstring(match[0]);old=int(cell.get('s','0'));key=(old,kind,c['italic'] if c['site'] else None)
    if key not in newstyles:
        xf=copy.deepcopy(xfs[old]);font=copy.deepcopy(fonts[int(xf.get('fontId','0'))])
        for item in list(font):
            if item.tag=='{'+NS+'}color' or (kind=='site' and item.tag=='{'+NS+'}i'):font.remove(item)
        font.append(copy.deepcopy(colors[kind]))
        if c['italic']:font.append(copy.deepcopy(italic))
        fontid=len(fonts);fonts.append(font);xf.set('fontId',str(fontid));xf.set('applyFont','1');newstyles[key]=len(xfs);xfs.append(xf)
    # Change only the existing cell's style attribute, preserving the worksheet bytes.
    tag=match[0];newid=newstyles[key]
    if re.search(r'\bs="\d+"',tag):tag=re.sub(r'\bs="\d+"',f's="{newid}"',tag,count=1)
    else:tag=tag.replace('<c ',f'<c s="{newid}" ',1)
    text=text[:match.start()]+tag+text[match.end():];changed[path]['xml']=text;changed[path][c['address']]=newid
fonts.set('count',str(len(fonts)));xfs.set('count',str(len(xfs)))
# Keep all original style records intact; append only cloned heading font/style records.
styletext=original['xl/styles.xml'].decode()
originalstyles=E.fromstring(original['xl/styles.xml']);of=originalstyles.find('m:fonts',n);ox=originalstyles.find('m:cellXfs',n)
E.register_namespace('',NS)
for name,items,olditems in [('fonts',fonts,of),('cellXfs',xfs,ox)]:
    match=re.search(rf'<{name}\b[^>]*>.*?</{name}>',styletext,re.S)
    assert match
    oldxml=match[0];oldxml=re.sub(r'\bcount="\d+"',f'count="{len(items)}"',oldxml,count=1)
    appended=''.join(E.tostring(item,encoding='unicode').replace(' xmlns="'+NS+'"','') for item in list(items)[len(olditems):])
    newxml=oldxml.replace('</'+name+'>',appended+'</'+name+'>')
    styletext=styletext[:match.start()]+newxml+styletext[match.end():]
destination=ROOT/'Enrolment Data and Tracking.xlsx'
with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED) as z:
    for p,data in original.items():z.writestr(p,styletext.encode() if p=='xl/styles.xml' else changed[p]['xml'].encode() if p in changed else data)
with zipfile.ZipFile(destination) as z:
    assert z.testzip() is None
    for p in original:
        if p not in changed and p!='xl/styles.xml':assert z.read(p)==original[p],p
        if p in changed:
            before=E.fromstring(original[p]);after=E.fromstring(z.read(p))
            b={c.get('r'):c for c in before.findall('.//m:c',n)};a={c.get('r'):c for c in after.findall('.//m:c',n)}
            assert b.keys()==a.keys()
            for address,cell in a.items():
                if address in changed[p]:cell.set('s',b[address].get('s','0'))
                assert E.tostring(cell)==E.tostring(b[address]),(p,address)
        if p.endswith(('.xml','.rels')):E.fromstring(z.read(p))
    finalstyles=E.fromstring(z.read('xl/styles.xml'));ff=finalstyles.find('m:fonts',n);fx=finalstyles.find('m:cellXfs',n)
    for i,x in enumerate(of):assert E.tostring(x)==E.tostring(ff[i])
    for i,x in enumerate(ox):assert E.tostring(x)==E.tostring(fx[i])
    for c in audit['columns']:
        if c['classification'] not in colors:continue
        sheet=next(s for s in inv['sheets'] if s['name']==c['sheet']);font=ff[int(fx[changed[sheet['path']][c['address']]].get('fontId'))]
        assert font.find('m:color',n).get('rgb')==colors[c['classification']].get('rgb')
        if c['site']:assert (font.find('m:i',n) is not None)==c['italic']
report={'sourceSha256':hashlib.sha256((ROOT/'tracking-before.xlsx').read_bytes()).hexdigest(),'outputSha256':hashlib.sha256(destination.read_bytes()).hexdigest(),'headersExamined':len(audit['columns']),'headersRecoloured':sum(c['classification'] in colors for c in audit['columns']),'siteAndWorkbookItalic':sum(c['italic'] for c in audit['columns']),'classifications':dict(collections.Counter(c['classification'] for c in audit['columns'])),'blueSheets':len({c['sheet'] for c in audit['columns']}),'modifiedParts':['xl/styles.xml',*changed],'allValuesFormulasAndNativePartsPreserved':True}
(ROOT/'format-verification.json').write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k!='modifiedParts'},indent=2))
