"""Verify and apply the BIT371 layout after matching rendered formatting."""
import importlib.util,json,shutil,time
from pathlib import Path
spec=importlib.util.spec_from_file_location('planning',Path(__file__).with_name('repair-bit-planning.py'));p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
out=Path('outputs/bit371-layout');report=json.loads((out/'report.json').read_text());source=p.SOURCE;candidate=out/source.name
reference=Path(r'C:\Users\addve\Documents\BIT371 Likelies - 2027 Semester 1.xlsx')
assert p.common.sha(source)==report['source_hash'];assert p.common.sha(reference)==report['reference_hash'];assert p.common.sha(candidate)==report['candidate_hash']
app,seed=p.excel();book=None;ref=None
try:
    book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False);app.Calculation=-4135
    app.CalculateFull();before=p.snapshot(book);ws=book.Worksheets('BIT371');table=ws.ListObjects('BIT371Students')
    # Excel adds new conditions at the end. Restore the reference's precedence.
    rules=sorted(list(table.DataBodyRange.FormatConditions),key=lambda rule:rule.Priority)
    for rule in rules:rule.SetFirstPriority()
    ref=app.Workbooks.Open(str(reference),UpdateLinks=0,ReadOnly=True);app.Calculation=-4135;rw=ref.Worksheets(1)
    report['widths_points']=[]
    for col in range(1,26):
        wanted=rw.Columns(col).Width
        for attempt in range(4):
            actual=ws.Columns(col).Width
            if abs(actual-wanted)<=.5:break
            ws.Columns(col).ColumnWidth=ws.Columns(col).ColumnWidth*wanted/actual
        assert abs(ws.Columns(col).Width-wanted)<=.75,(col,wanted,ws.Columns(col).Width)
        report['widths_points'].append(ws.Columns(col).Width)
    ref.Close(False);ref=None
    assert p.snapshot(book)==before,'Formatting changed values'
    ps=ws.PageSetup;old=(ps.Orientation,ps.Zoom,ps.FitToPagesWide,ps.FitToPagesTall)
    ps.Orientation=2;ps.Zoom=False;ps.FitToPagesWide=1;ps.FitToPagesTall=1
    ws.Range('A9:M15').ExportAsFixedFormat(0,str((out/'after.pdf').resolve()))
    ps.Orientation,ps.Zoom,ps.FitToPagesWide,ps.FitToPagesTall=old
    assert not book.LinkSources(1)
    app.Calculation=-4105;book.Save();book.Close(False);book=None
    book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False)
    assert p.snapshot(book)==before,'Saved/reopened values differ'
    table=book.Worksheets('BIT371').ListObjects('BIT371Students')
    assert [c.Name for c in table.ListColumns]==report['column_order']
    assert not book.LinkSources(1)
    report['reopen_verified']=True
finally:
    if ref is not None:ref.Close(False)
    if book is not None:book.Close(False)
    if app.Workbooks.Count==0:app.Quit()
    else:app.DisplayAlerts=True
report['candidate_hash']=p.common.sha(candidate);report['bytes']=candidate.stat().st_size
assert p.common.sha(source)==report['source_hash'];assert p.common.sha(reference)==report['reference_hash']
staged=source.with_name('.BIT371-layout-update.xlsx');assert not staged.exists();shutil.copy2(candidate,staged)
assert p.common.sha(staged)==report['candidate_hash'];assert p.common.sha(source)==report['source_hash'];staged.replace(source)
assert p.common.sha(source)==report['candidate_hash'];report['applied']=True
(out/'report.json').write_text(json.dumps(report,indent=2));print('Applied layout; formulas, values and reopening verified',flush=True)
