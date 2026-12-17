from pathlib import Path
import shutil,json,zipfile,xml.etree.ElementTree as E
root=Path(__file__).resolve().parent
source=Path(r'C:/Users/addve/OneDrive - Melbourne Polytechnic/General - Bachelor of Information Technology Operations/Enrol 27_S1/Enrolment System/Enrolment Data and Tracking.xlsx')
backup=root/'cohort-before.xlsx'
shutil.copy2(source,backup)
n={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
with zipfile.ZipFile(backup) as z:
    ss=[''.join(x.itertext()) for x in E.fromstring(z.read('xl/sharedStrings.xml'))]
    rel={x.get('Id'):x.get('Target') for x in E.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
    paths={x.get('name'):'xl/'+rel[x.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')].lstrip('/') for x in E.fromstring(z.read('xl/workbook.xml')).find('m:sheets',n)}
    def read(name):
        result={}
        for c in E.fromstring(z.read(paths[name])).findall('.//m:c',n):
            v=c.findtext('m:v','',n)
            if c.get('t')=='s':v=ss[int(v)]
            elif c.get('t')=='inlineStr':v=''.join(c.find('m:is',n).itertext())
            elif c.get('t') not in ['str','e']:
                try:v=float(v) if '.' in v else int(v)
                except ValueError:pass
            result[c.get('r')]=v
        return result
    info=read('Info')
    data={'semesterStart':info['B12'],'currentSemester':info['C30'],'provided':read('CIVProvided'),'strata':read('CIVStrata')}
    (root/'cohort-input.json').write_text(json.dumps(data),encoding='utf-8')
    print('Semester start:',info['B12'],'Current semester:',info['C30'])
    print('Input sheets backed up unchanged.')
