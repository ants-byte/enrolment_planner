from pathlib import Path
import json,re,zipfile,xml.etree.ElementTree as E,posixpath,html,functools,collections
ROOT=Path(__file__).resolve().parent
inventory=json.loads((ROOT/'tracking-inventory.json').read_text())
NS='http://schemas.openxmlformats.org/spreadsheetml/2006/main';n={'m':NS}
def colnum(v):
    out=0
    for c in v.upper():out=out*26+ord(c)-64
    return out
def colname(v):
    out=''
    while v:v,r=divmod(v-1,26);out=chr(65+r)+out
    return out
blue=[s for s in inventory['sheets'] if s['color'].get('rgb') in ['FF00B0F0','FF4BD0FF']]
blue_names={s['name'].lower():s['name'] for s in blue}
working={s['name'] for s in inventory['sheets'] if 'working' in s['name'].lower()}
tables={};columns=[];by_sheet=collections.defaultdict(list)
for sheet in blue:
    for table in sheet['tables']:
        start,end=table['ref'].split(':');a=re.fullmatch(r'([A-Z]+)(\d+)',start);b=re.fullmatch(r'([A-Z]+)(\d+)',end)
        table={**table,'sheet':sheet['name'],'start_col':colnum(a[1]),'header_row':int(a[2]),'end_row':int(b[2])}
        table['ids']=[]
        for offset,name in enumerate(table['columns']):
            cid=len(columns);column={'id':cid,'sheet':sheet['name'],'table':table['name'],'column':name,'address':colname(table['start_col']+offset)+str(table['header_row']),'number':table['start_col']+offset,'data_start':table['header_row']+1,'data_end':table['end_row'],'site':False,'siteEvidence':[],'consumers':{}}
            columns.append(column);table['ids'].append(cid);by_sheet[sheet['name'].lower()].append(cid)
        tables[table['name'].lower()]=table

# These reads are actual value imports, not the XLSX sheet whitelist.
bulk={'EmailsAdd':'enrichStudentRecords: per-header source-detail values',
      'EmailExclusions':'buildStaffWorkbookData: scans every cell for excluded addresses; enrichStudentRecords imports source details',
      'Students':'enrichStudentRecords: per-header student detail values',
      'InternationalOffice':'enrichStudentRecords: per-header international detail values',
      'Applications':'enrichStudentRecords: per-header application detail values',
      'APP APR':'enrichStudentRecords: per-header academic-progress detail values',
      'APP APR History':'enrichStudentRecords: per-header academic-progress history values',
      'Results':'enrichStudentRecords: per-header Raw_History values; buildRawResultsHistory and graduate/planning tools'}
for c in columns:
    if c['sheet'] in bulk:c['site']=True;c['siteEvidence']=[bulk[c['sheet']]+' (workbook-parser-worker.js and script.js fallback)']
    if c['sheet']=='StudentFlags' and c['column'] in ['Student ID','Note']:c['site']=True;c['siteEvidence']=['buildStudentRecordsFromWorkbook: first matching student-ID and Note columns (workbook-parser-worker.js)']

with zipfile.ZipFile(ROOT/'tracking-before.xlsx') as source:
    definitions=E.fromstring(source.read('xl/workbook.xml')).findall('m:definedNames/m:definedName',n)
names={x.get('name'):x.text or '' for x in definitions if x.get('localSheetId') is None}
lower_names={k.lower():v for k,v in names.items()};local_names=collections.defaultdict(dict)
for x in definitions:
    if x.get('localSheetId') is not None:
        local_names[inventory['sheets'][int(x.get('localSheetId'))]['name']][x.get('name').lower()]=x.text or ''
# Sheet-qualified A1/cell/column ranges. External workbook references are excluded.
cell=r'\$?[A-Z]{1,3}(?:\$?\d+)?'
sheet_alternatives='|'.join(re.escape(s['name']) for s in sorted(blue,key=lambda s:len(s['name']),reverse=True))
sheetref=re.compile(r"(?<![\w\]])(?:'("+sheet_alternatives+r")'|("+sheet_alternatives+r"))!((?:"+cell+r')(?::(?:'+cell+r'))?)',re.I)
identifier=re.compile(r'(?<![\w.])[A-Za-z_\\][A-Za-z0-9_.\\]*')
quoted=re.compile(r'"(?:[^"]|"")*"')
def outside_structured_refs(expr):
    depth=0;out=[]
    for char in expr:
        if char=='[':depth+=1;out.append(' ')
        elif char==']':depth=max(0,depth-1);out.append(' ')
        else:out.append(' ' if depth else char)
    return ''.join(out)
table_pattern=re.compile(r'(?<![A-Za-z0-9_.])('+ '|'.join(re.escape(t) for t in sorted(tables,key=len,reverse=True))+r')(?![A-Za-z0-9_.])',re.I)
dynamic=[];name_deps={};scoped_deps={}
def addresses(expr):
    found=set()
    for match in sheetref.finditer(expr):
        sheet=(match[1] or match[2]).replace("''", "'").strip().lower()
        if sheet not in by_sheet:continue
        parts=match[3].replace('$','').upper().split(':');parts=parts if len(parts)==2 else parts*2
        bounds=[re.fullmatch(r'([A-Z]+)(\d*)',p) for p in parts]
        if not all(bounds):continue
        lo,hi=sorted([colnum(p[1]) for p in bounds]);rlo=int(bounds[0][2]) if bounds[0][2] else 1;rhi=int(bounds[1][2]) if bounds[1][2] else 1048576
        for cid in by_sheet[sheet]:
            c=columns[cid]
            if lo<=c['number']<=hi and max(rlo,c['data_start'])<=min(rhi,c['data_end']):found.add(cid)
    return found

@functools.lru_cache(maxsize=40000)
def expr_refs(expr,resolve_names=True,scope=''):
    found=set();without_strings=quoted.sub(lambda m:' '*len(m[0]),expr);outside=outside_structured_refs(without_strings)
    found.update(addresses(without_strings))
    for match in table_pattern.finditer(outside):
        table=tables[match[1].lower()];pos=match.end();spec=''
        if without_strings[pos:pos+1]=='!' or without_strings[pos:pos+2]=="'!":continue
        if pos<len(without_strings) and without_strings[pos]=='[':
            depth=0
            for j in range(pos,len(without_strings)):
                if without_strings[j]=='[':depth+=1
                elif without_strings[j]==']':
                    depth-=1
                    if depth==0:spec=without_strings[pos:j+1];break
        if spec and ('#Headers' in spec or '#Totals' in spec) and '#Data' not in spec and '#All' not in spec:continue
        if not spec or '#All' in spec or spec in ['[#Data]','[@]']:found.update(table['ids']);continue
        positions=[]
        for i,name in enumerate(table['columns']):
            escaped=name.replace('[',"'[").replace(']',"']").replace('#',"'#").replace('@',"'@")
            if '['+name+']' in spec or '['+escaped+']' in spec or '[@'+name+']' in spec:positions.append(i)
        if positions and ']:' in spec:positions=list(range(min(positions),max(positions)+1))
        found.update(table['ids'][i] for i in positions)
    if resolve_names:
        for token in set(identifier.findall(outside)):
            found.update(scoped_deps.get(scope,name_deps).get(token.lower(),()))
    if 'INDIRECT(' in expr.upper():
        for literal in quoted.findall(expr):
            text=literal[1:-1].replace('""','"');found.update(addresses(text))
            for m in table_pattern.finditer(text):
                # A literal complete structured reference is statically resolvable.
                if '[' in text:found.update(expr_refs(text,resolve_names,scope))
    return frozenset(found)

def named_closure(available):
    edges={key:{t.lower() for t in identifier.findall(outside_structured_refs(quoted.sub(' ',formula))) if t.lower() in available} for key,formula in available.items()}
    deps={key:set(expr_refs(formula,False)) for key,formula in available.items()}
    changed=True
    while changed:
        changed=False
        for key,targets in edges.items():
            before=len(deps[key])
            for target in targets:deps[key].update(deps[target])
            changed|=before!=len(deps[key])
    return deps
name_deps=named_closure(lower_names)
scoped_deps={scope:named_closure({**lower_names,**local}) for scope,local in local_names.items()}
expr_refs.cache_clear()

used_names=collections.defaultdict(set)
with zipfile.ZipFile(ROOT/'tracking-before.xlsx') as z:
    for sheet in inventory['sheets']:
        xml=z.read(sheet['path']).decode();consumer=sheet['name'];shared={}
        for match in re.finditer(r'<c\b([^>]*?)(?<!/)>(.*?)</c>',xml,re.S):
            addr=re.search(r'\br="([A-Z]+\d+)"',match[1]);addr=addr[1] if addr else '?'
            f=re.search(r'<f\b([^>]*?)(?:>(.*?)</f>|/>)',match[2],re.S)
            if not f:continue
            attrs=dict(re.findall(r'(\w+)="([^"]*)"',f[1]));formula=html.unescape(f[2] or '')
            if attrs.get('t')=='shared':
                if formula:shared[attrs.get('si')]=(addr,formula)
                elif attrs.get('si') in shared:
                    # All referenced input tables use structured/absolute ranges; shared A1
                    # edge translations are also audited below, once per shared group.
                    continue
            if not formula:continue
            if 'INDIRECT(' in formula.upper():
                if not any(item['sheet']==consumer for item in dynamic):dynamic.append({'sheet':consumer,'cell':addr,'formula':formula[:300]})
            refs=expr_refs(formula,True,consumer)
            for cid in refs:
                c=columns[cid]
                if c['sheet']==consumer:continue
                evidence=c['consumers'].setdefault(consumer,{'working':consumer in working,'examples':[]})
                if len(evidence['examples'])<2:evidence['examples'].append(addr)
        print('Scanned',consumer,flush=True)
    # Cross-sheet shared formulas can shift columns. Translate anchors to their far edge.
    from openpyxl.formula.translate import Translator
    for sheet in inventory['sheets']:
        for f in E.fromstring(z.read(sheet['path'])).findall('.//m:c/m:f',n):
            if f.get('t')!='shared' or not f.text or ':' not in f.get('ref',''):continue
            first,last=f.get('ref').split(':')
            try:edge=Translator('='+f.text,origin=first).translate_formula(last)
            except Exception:continue
            for cid in expr_refs(edge,True,sheet['name']):
                c=columns[cid]
                if c['sheet']==sheet['name']:continue
                evidence=c['consumers'].setdefault(sheet['name'],{'working':sheet['name'] in working,'examples':[]})
                if len(evidence['examples'])<2:evidence['examples'].append(last+' (shared edge)')

for c in columns:
    consumers=c['consumers'];c['italic']=c['site'] and bool(consumers)
    c['classification']='site' if c['site'] else 'other sheet' if any(not item['working'] for item in consumers.values()) else 'working only' if consumers else 'no cross-sheet reference found'
report={'columns':columns,'workingSheets':sorted(working),'dynamicFormulaSheets':dynamic,'excludedUncolouredSheets':['CIV','CIVProvided','CIVStrata'],'definitions':{'site':'Actual value imports in the site parser, including conditional fallback/source-detail reads and whole-sheet email exclusion scans. Loading a sheet name alone is not a direct read.','formula':'Cross-sheet cell/range, table/structured, defined-name or named-function references. Same-sheet-only formulas excluded. Whole-table/range references include all intersecting data columns.','priority':'Site green first; italic if also consumed by another sheet formula. Otherwise purple for any non-working consumer; blue only when all consumers are working sheets. Unreferenced headings retain their original formatting.'}}
(ROOT/'column-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('CLASSIFICATIONS',dict(collections.Counter(c['classification'] for c in columns)))
print('ITALIC',sum(c['italic'] for c in columns),'DYNAMIC',len(dynamic))
for sheet in blue:
    print(sheet['name'],dict(collections.Counter(c['classification'] for c in columns if c['sheet']==sheet['name'])))
