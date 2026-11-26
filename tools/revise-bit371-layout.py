"""Match BIT371Students to the supplied layout without replacing its data."""
import importlib.util,json,hashlib,shutil,tempfile,time,xml.etree.ElementTree as ET
from pathlib import Path

spec=importlib.util.spec_from_file_location('planning',Path(__file__).with_name('repair-bit-planning.py'));p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
source=p.SOURCE;reference=Path(r'C:\Users\addve\Documents\BIT371 Likelies - 2027 Semester 1 - Copy.xlsx')
out=Path('outputs/bit371-revised');out.mkdir(parents=True,exist_ok=True)
digest=p.common.sha(source);backup=out/('before-'+digest[:8]+'.xlsx');shutil.copy2(source,backup)
candidate=out/source.name;shutil.copy2(source,candidate)
refcopy=Path(tempfile.mkdtemp(prefix='bit371-reference-'))/reference.name;shutil.copy2(reference,refcopy)
report={'source_hash':digest,'reference_hash':p.common.sha(reference),'backup':str(backup.resolve()),'applied':False}
rename={'Satisfied / near':'Prerequisites'}

def column_values(table):return {rename.get(c.Name,c.Name):c.DataBodyRange.Value2 for c in table.ListColumns}

def export(ws,address,dest):
    ps=ws.PageSetup;old=(ps.Orientation,ps.Zoom,ps.FitToPagesWide,ps.FitToPagesTall)
    ps.Orientation=2;ps.Zoom=False;ps.FitToPagesWide=1;ps.FitToPagesTall=1
    ws.Range(address).ExportAsFixedFormat(0,str(dest.resolve()))
    ps.Orientation,ps.Zoom,ps.FitToPagesWide,ps.FitToPagesTall=old

from bit371_revised_rules import apply_calculations

app,seed=p.excel();book=None;ref=None
try:
    book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False);app.Calculation=-4135
    app.CalculateFull();before=p.snapshot(book);before={k:v for k,v in before.items() if not k.startswith('BIT371!')}
    ws=book.Worksheets('BIT371');table=ws.ListObjects('BIT371Students');values=column_values(table)
    ref=app.Workbooks.Open(str(refcopy),UpdateLinks=0,ReadOnly=False);app.Calculation=-4135
    rw=ref.Worksheets(1);rt=rw.ListObjects(1);desired=[c.Name for c in rt.ListColumns]
    export(rw,'A1:M7',out/'reference.pdf');export(ws,'A9:M15',out/'before.pdf')
    assert set(desired)==set(values),(desired,list(values))
    for old,new in rename.items():table.ListColumns(old).Name=new
    for position,name in enumerate(desired,1):
        current=table.ListColumns(name)
        if current.Index!=position:
            print('Moving',name,'to',position,flush=True)
            current.Range.Cut();table.ListColumns(position).Range.Insert(-4161);app.CutCopyMode=False
    assert [c.Name for c in table.ListColumns]==desired
    app.CalculateFull();assert column_values(table)==values,'Reordering changed table values'
    report['column_order']=desired
    # Snapshot the reference conditions before removing them from the PRIVATE copy,
    # so copying static formats cannot import external workbook/name references.
    conditions=[]
    import zipfile
    z=zipfile.ZipFile(reference);ns=p.common.NS
    raw=ET.fromstring(z.read('xl/worksheets/sheet1.xml'));dxfs=list(ET.fromstring(z.read('xl/styles.xml')).find('m:dxfs',ns))
    for group in raw.findall('m:conditionalFormatting',ns):
        for rule in group:
            conditions.append({'range':group.get('sqref'),'formula':rule.findtext('m:formula','',ns),'priority':int(rule.get('priority')),'stop':rule.get('stopIfTrue')=='1','dxf':dxfs[int(rule.get('dxfId'))]})
    rw.Range('A1:Y251').FormatConditions.Delete();ws.Range(table.Range.Address).FormatConditions.Delete()
    rt.Range.Copy();table.Range.PasteSpecial(-4122);app.CutCopyMode=False
    table.TableStyle=rt.TableStyle.Name;table.ShowTableStyleRowStripes=rt.ShowTableStyleRowStripes;table.ShowTableStyleColumnStripes=rt.ShowTableStyleColumnStripes
    for i in range(1,26):
        sf=rt.HeaderRowRange.Cells(1,i).Font;df=table.HeaderRowRange.Cells(1,i).Font
        for prop in ['Name','Size','Bold','Italic','Color']:setattr(df,prop,getattr(sf,prop))
    table.HeaderRowRange.RowHeight=rt.HeaderRowRange.RowHeight
    for i in range(1,26):
        wanted=rw.Columns(i).Width
        for attempt in range(4):
            actual=ws.Columns(i).Width
            if abs(actual-wanted)<=.5:break
            ws.Columns(i).ColumnWidth=ws.Columns(i).ColumnWidth*wanted/actual
    for item in sorted(conditions,key=lambda c:c['priority'],reverse=True):
        areas=[]
        for area in item['range'].split():
            r=rw.Range(area);areas.append(ws.Range(ws.Cells(r.Row+8,r.Column),ws.Cells(r.Row+r.Rows.Count+7,r.Column+r.Columns.Count-1)))
        target=areas[0]
        for area in areas[1:]:target=app.Union(target,area)
        original_formula='='+item['formula']
        if item['range']=='U2:U251' and '$L2="BIT371 completed"' in original_formula:
            original_formula=original_formula.replace('$L2','$F2')
            report['corrected_reference_rule']='Completed-status colour follows Satisfied / near rather than SD count'
        relative=app.ConvertFormula(original_formula,1,-4150,None,rw.Range(item['range'].split()[0]).Cells(1,1))
        formula=app.ConvertFormula(relative,-4150,1,None,target.Cells(1,1))
        condition=target.FormatConditions.Add(2,0,formula);condition.StopIfTrue=item['stop']
        condition.SetFirstPriority()
        dxf=item['dxf'];font=dxf.find('m:font',ns)
        if font is not None:
            color=font.find('m:color',ns)
            if color is not None and color.get('rgb'):
                s=color.get('rgb')[-6:];condition.Font.Color=int(s[0:2],16)+256*int(s[2:4],16)+65536*int(s[4:6],16)
            for tag,prop in [('b','Bold'),('i','Italic')]:
                node=font.find('m:'+tag,ns)
                if node is not None:setattr(condition.Font,prop,node.get('val','1')!='0')
            if color is not None and color.get('theme'):
                # The only themed font rule is the completed-status grey.
                condition.Font.Color=0xA6A6A6
        fill=dxf.find('m:fill/m:patternFill/m:bgColor',ns)
        if fill is not None:
            if fill.get('rgb'):
                s=fill.get('rgb')[-6:];condition.Interior.Color=int(s[:2],16)+256*int(s[2:4],16)+65536*int(s[4:],16)
            else:
                condition.Interior.ThemeColor=int(fill.get('theme'))+1;condition.Interior.TintAndShade=float(fill.get('tint','0'))
    ref.Close(False);ref=None
    app.CalculateFull();assert column_values(table)==values
    # Requested new calculations and conditional formats.
    apply_calculations(book,ws,table,app,report)
    after=p.snapshot(book);assert all(after[k]==v for k,v in before.items()),'Other planning outputs changed'
    assert not book.LinkSources(1),'Unexpected external workbook links'
    export(ws,'A9:O15',out/'after.pdf')
    app.Calculation=-4105;book.Save()
    saved_values=table.Range.Value2
    report['column_order']=[c.Name for c in table.ListColumns]
    book.Close(False);book=None
    book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False)
    assert book.Worksheets('BIT371').ListObjects('BIT371Students').Range.Value2==saved_values
    assert all(p.snapshot(book)[k]==v for k,v in before.items())
    report['reopen_verified']=True
    report['candidate_hash']=p.common.sha(candidate);report['bytes']=candidate.stat().st_size
finally:
    if ref is not None:ref.Close(False)
    if book is not None:book.Close(False)
    if app.Workbooks.Count==0:app.Quit()
    else:app.DisplayAlerts=True
(out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
