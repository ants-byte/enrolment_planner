from pathlib import Path,PurePosixPath
import zipfile,xml.etree.ElementTree as E,json,posixpath,shutil
ROOT=Path(__file__).resolve().parent
BASE=Path(r'C:/Users/addve/OneDrive - Melbourne Polytechnic/General - Bachelor of Information Technology Operations/Enrol 27_S1/Enrolment System')
NS='http://schemas.openxmlformats.org/spreadsheetml/2006/main';R='http://schemas.openxmlformats.org/officeDocument/2006/relationships';n={'m':NS}
def resolve(part,target):return target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(part),target))
def inspect(filename,key):
    src=BASE/filename;backup=ROOT/(key+'-before.xlsx');shutil.copy2(src,backup)
    result={'source':str(src),'backup':str(backup),'sheets':[]}
    with zipfile.ZipFile(backup) as z:
        book=E.fromstring(z.read('xl/workbook.xml'));rels={r.get('Id'):resolve('xl/workbook.xml',r.get('Target')) for r in E.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        strings=[''.join(t.itertext()) for t in E.fromstring(z.read('xl/sharedStrings.xml'))] if 'xl/sharedStrings.xml' in z.namelist() else []
        def value(c):
            if c.get('t')=='inlineStr':return ''.join(c.find('m:is',n).itertext())
            v=c.findtext('m:v','',n)
            return strings[int(v)] if c.get('t')=='s' and v else v
        for s in book.find('m:sheets',n):
            path=rels[s.get('{'+R+'}id')];sheet=E.fromstring(z.read(path));color=sheet.find('m:sheetPr/m:tabColor',n)
            entry={'name':s.get('name'),'path':path,'state':s.get('state','visible'),'color':color.attrib if color is not None else {},'tables':[]}
            cells={c.get('r'):c for c in sheet.findall('m:sheetData/m:row/m:c',n)}
            sr=posixpath.join(posixpath.dirname(path),'_rels',posixpath.basename(path)+'.rels')
            shrels={r.get('Id'):resolve(path,r.get('Target')) for r in E.fromstring(z.read(sr))} if sr in z.namelist() else {}
            for t in sheet.findall('m:tableParts/m:tablePart',n):
                tp=shrels[t.get('{'+R+'}id')];table=E.fromstring(z.read(tp));entry['tables'].append({'name':table.get('name'),'ref':table.get('ref'),'path':tp,'columns':[x.get('name') for x in table.find('m:tableColumns',n)]})
            if key=='planning':
                entry['opening']=[{'r':r.get('r'),'cells':[(c.get('r'),value(c),c.findtext('m:f','',n)[:160]) for c in r if c.tag.endswith('}c') and (value(c) or c.find('m:f',n) is not None)]} for r in sheet.findall('m:sheetData/m:row',n) if int(r.get('r'))<=35]
                entry['definedNameUses']=[]
            result['sheets'].append(entry)
        result['names']={x.get('name'):x.text for x in book.findall('m:definedNames/m:definedName',n)}
    (ROOT/(key+'-inventory.json')).write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(key.upper())
    for s in result['sheets']:print(s['name'],s['state'],s['color'],[(t['name'],t['ref'],len(t['columns'])) for t in s['tables']])
inspect('Enrolment Data and Tracking.xlsx','tracking')
inspect('BIT planning, capstone, summer, graduates.xlsx','planning')
