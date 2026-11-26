"""Make the Results overlap warning live, with conditional formatting."""
import collections, hashlib, importlib.util, json, shutil, time
from pathlib import Path
import win32com.client

spec=importlib.util.spec_from_file_location('planning',Path(__file__).with_name('repair-bit-planning.py'));planning=importlib.util.module_from_spec(spec);spec.loader.exec_module(planning)
source=planning.SOURCE;out=Path('outputs/planning-live-warning');out.mkdir(parents=True,exist_ok=True)
source_hash=planning.common.sha(source);backup=out/('before-'+source_hash[:8]+'.xlsx');shutil.copy2(source,backup)
candidate=out/source.name;shutil.copy2(source,candidate)

def formula(table):
    return ('=LET(ids,TRIM('+table+'[Student ID]&""),'
        'normalIDs,IFERROR(TEXT(--SUBSTITUTE(UPPER(ids),"S",""),"0000000"),UPPER(ids)),'
        'keys,normalIDs&"|"&UPPER(TRIM('+table+'[Enrolment Unit]&""))&"|"&TRIM('+table+'[Year]&"")&"|"&UPPER(TRIM('+table+'[CN]&"")),'
        'valid,ids<>"",legacy,('+table+'[Credit Points Enrolled]="")*('+table+'[Enrolled Class Hours]="")*('+table+'[Latest Commencement Date]=""),'
        'oldKeys,UNIQUE(FILTER(keys,valid*legacy,"")),newKeys,SORT(UNIQUE(FILTER(keys,valid*(1-legacy),""))),'
        'overlapCount,SUM((oldKeys<>"")*ISNUMBER(XMATCH(oldKeys,newKeys,0,2))),'
        'pendingKeys,UNIQUE(FILTER(keys,valid*legacy*(TRIM('+table+'[Result ID]&"")=""),"")),'
        'pendingCount,SUM((pendingKeys<>"")*ISNUMBER(XMATCH(pendingKeys,newKeys,0,2))),'
        'IF(overlapCount=0,"OK","Warning: old and new exports overlap in "&TEXT(overlapCount,"#,##0")&" attempt groups. "&'
        'IF(pendingCount>0,"Older ungraded rows remain pending review and can affect forecasts.","Duplicate records remain pending review and can affect counts or forecasts.")))')

def styling(ws):
    band=ws.Range('A5:P5');assert band.FormatConditions.Count==0
    band.Interior.ColorIndex=-4142;band.Font.Color=0;band.Font.Bold=False
    ok=band.FormatConditions.Add(2,0,'=$A$5="OK"');ok.Interior.Color=13561798;ok.Font.Color=24832;ok.Font.Bold=True;ok.StopIfTrue=True
    warning=band.FormatConditions.Add(2,0,'=LEFT($A$5,8)="Warning:"');warning.Interior.Color=16547;warning.Font.Color=16777215;warning.Font.Bold=True;warning.StopIfTrue=True

def independent_count(book):
    ws=book.Worksheets('AllResults');rows=ws.ListObjects('AllResultsExport').DataBodyRange.Value2
    old,new,pending=set(),set(),set()
    for r in rows:
        if r[0] in [None,'']:continue
        sid=str(r[0]).strip().upper().replace('S','')
        try:sid=f'{int(float(sid)):07d}'
        except ValueError:pass
        year=str(int(r[7])) if isinstance(r[7],(int,float)) else str(r[7] or '').strip()
        key=(sid,str(r[3] or '').strip().upper(),year,str(r[8] or '').strip().upper())
        legacy=all(r[i] in [None,''] for i in [13,14,15])
        (old if legacy else new).add(key)
        if legacy and r[4] in [None,'']:pending.add(key)
    return len(old&new),len(pending&new)

app,seed=planning.excel();book=None;fixture=None
report={'source_hash':source_hash,'backup':str(backup.resolve())}
try:
    book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False);app.Calculation=-4135
    before=planning.snapshot(book);raw_hash=planning.digest(book.Worksheets('AllResults').ListObjects('AllResultsExport').DataBodyRange.Value2)
    ws=book.Worksheets('AllResults');ws.Range('A5').Formula2=formula('AllResultsExport');styling(ws)
    start=time.perf_counter();ws.Range('A5').Calculate();report['warning_calc_seconds']=time.perf_counter()-start
    count,pending=independent_count(book);report['overlap_count']=count;report['pending_group_count']=pending;report['message']=ws.Range('A5').Value2
    assert (report['message']=='OK')==(count==0)
    if count:assert f'{count:,} attempt groups' in report['message']
    assert ws.Range('A5').DisplayFormat.Interior.Color==(16547 if count else 13561798)
    print('Verified live count',count,'in',round(report['warning_calc_seconds'],3),'seconds',flush=True)

    # A separate unsaved workbook exercises clean, duplicated and cleared imports.
    fixture=app.Workbooks.Add();fs=fixture.Worksheets(1);fs.Range('A5:P5').Merge()
    fs.Range('A8:P8').Value2=(tuple(planning.HEADERS),)
    table=fs.ListObjects.Add(1,fs.Range('A8:P9'),None,1);table.Name='ResultFixture';styling(fs);fs.Range('A5').Formula2=formula('ResultFixture')
    old=[1533706,'SUMARNA','Mahran','BIT214',None,None,None,2026,'S2','P','E','FH',168,None,None,None]
    new=[1533706,'SUMARNA','Mahran','BIT214','N',8,46343,2026,'S2','P','C','FH',180,180,15,45859]
    old2=old.copy();old2[3]='BIT313';new2=new.copy();new2[3]='BIT313'
    cases=[('empty',[[None]*16],0),('overlap',[old,new],1),('duplicate copy',[old,old,new],1),('two groups',[old,new,old2,new2],2),('new only',[new,new2],0),('new duplicates only',[new,new],0)]
    report['verified_cases']=[]
    for label,rows,wanted in cases:
        fs.Range('A9:P20').ClearContents();table.Resize(fs.Range('A8:P'+str(8+len(rows))));table.DataBodyRange.Value2=tuple(tuple(r) for r in rows)
        fs.Range('A5').Calculate();value=fs.Range('A5').Value2
        assert (value=='OK')==(wanted==0),(label,value)
        if wanted:assert f'{wanted} attempt groups' in value,(label,value)
        assert fs.Range('A5').DisplayFormat.Interior.Color==(16547 if wanted else 13561798),(label,'format')
        report['verified_cases'].append(label)
    fixture.Close(False);fixture=None
    assert planning.snapshot(book)==before,'Unrelated outputs changed'
    assert planning.digest(ws.ListObjects('AllResultsExport').DataBodyRange.Value2)==raw_hash
    app.Calculation=-4105;book.Save();book.Close(False);book=None
    # Reopen under normal calculation and verify the saved formula and rules.
    book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False)
    ws=book.Worksheets('AllResults');assert ws.Range('A5').Value2==report['message'];assert ws.Range('A5:P5').FormatConditions.Count==2
    assert planning.snapshot(book)==before,'Reopen changed unrelated outputs';book.Close(False);book=None
finally:
    if fixture is not None:fixture.Close(False)
    if book is not None:book.Close(False)
    if app.Workbooks.Count==0:app.Quit()
    else:app.DisplayAlerts=True
assert planning.common.sha(source)==source_hash,'Source changed during the update'
staged=source.with_name('.BIT planning-live-warning.xlsx');assert not staged.exists();shutil.copy2(candidate,staged)
new_hash=planning.common.sha(candidate);assert planning.common.sha(staged)==new_hash;assert planning.common.sha(source)==source_hash
staged.replace(source);assert planning.common.sha(source)==new_hash
report['applied']=True;report['final_hash']=new_hash;report['bytes']=source.stat().st_size
(out/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
