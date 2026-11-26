"""Finish and verify the staged 25-column enrolment repair."""
import importlib.util,json,shutil,time,collections
from pathlib import Path
s=importlib.util.spec_from_file_location('repair',Path(__file__).with_name('repair-tracking-strata.py'));r=importlib.util.module_from_spec(s);s.loader.exec_module(r)
OUT=r.OUT;source=r.SOURCE;digest=r.sha(source);backup=OUT/('before-'+digest[:8]+'.xlsx');assert backup.exists() and r.sha(backup)==digest
candidate=OUT/source.name;shutil.copy2(OUT/'checkpoint.xlsx',candidate)
report={'source_hash':digest,'backup':str(backup.resolve()),'corrected_year_rows':4,'applied':False}
app=r.win32com.client.DispatchEx('Excel.Application');app.Visible=False;app.DisplayAlerts=False;app.AutomationSecurity=3;app.AskToUpdateLinks=False;app.IgnoreRemoteRequests=True
seed=app.Workbooks.Add();app.Calculation=-4135;book=None
try:
    print('Reconnecting the student lookup to its named spill',flush=True)
    book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False);app.Calculation=-4135
    ws=book.Worksheets('StrataEnrolments');raw=ws.ListObjects('SharePoint_Paste');derived=ws.ListObjects('StrataEnrolments');si=ws.ListObjects('StrataEnrolmentsSI')
    assert [c.Name for c in raw.ListColumns]==r.HEADERS and [c.Name for c in derived.ListColumns]==r.HEADERS
    ws.Range('CE5').Value2='Current enrolment student IDs'
    ws.Range('CE6').Formula2='=SORT(UNIQUE(FILTER(StrataEnrolments[Student ID],StrataEnrolments[Student ID]<>"","")))'
    book.Names.Add(Name='SE_EnrolledStudentIDs',RefersTo='=StrataEnrolments!$CE$6#')
    col=si.ListColumns('student ID String').DataBodyRange;fmt=col.NumberFormat;col.NumberFormat='General'
    col.Formula2='=IFERROR(INDEX(SE_EnrolledStudentIDs,ROW()-ROW(StrataEnrolmentsSI[#Headers])),"")'
    if fmt is not None:col.NumberFormat=fmt
    start=time.perf_counter();app.CalculateFull();report['full_calculation_seconds']=round(time.perf_counter()-start,3)
    result=r.check_triage(book,raw);assert result['students_in_paste']==10
    report['result']=result
    # Cross-check the raw values by semantic header, not the new column positions.
    original=r.m.XmlBook(backup);old_headers=[original.value('StrataEnrolments',r_col+'5') for r_col in ['A','B','C','D','E','F','G','H','I','J','K','L','M','N','O','P']]
    after_raw=r.values(raw)
    for index,name in enumerate(old_headers,1):
        name=r.ALIASES.get(name,name);letter=chr(64+index)
        before=tuple(original.value('StrataEnrolments',letter+str(row)) for row in range(6,5006))
        if name=='Academic Year':before=tuple(2026 if str(v).removesuffix('.0') in ['2028','2029','2030','2031'] else v for v in before)
        assert after_raw[name]==before,('Raw data changed',name)
    # Exercise the actual workbook dependency chain, then restore every test input.
    tests=[]
    for field,value in [('Status','W'),('Academic Year',2099),('Student ID','S0411012')]:
        cell=raw.ListColumns(field).DataBodyRange.Cells(1,1);saved=cell.Value2
        cell.Value2=value;app.Calculate();r.check_triage(book,raw)
        if isinstance(saved,str):cell.Formula2="'"+saved
        else:cell.Value2=saved
        app.Calculate();assert r.check_triage(book,raw)==result
        tests.append(field)
    assert r.values(raw)==after_raw
    report['input_change_tests']=tests
    # Reconcile the subject statistics directly with unique student/subject pairs.
    stats=book.Worksheets('Stats');expected=collections.Counter(code for codes in result['subjects'].values() for code in codes)
    title=next(row for row in range(18,36) if str(stats.Cells(row,2).Value2 or '').strip().lower() in ['subject enrolment','subject enrolments'])
    header=title+1;heads={str(v or '').strip().lower():i for i,v in enumerate(stats.Range(stats.Cells(header,2),stats.Cells(header,10)).Value2[0],2)}
    counts=[]
    for row in range(header+1,header+5):
        code=stats.Cells(row,heads['subject']).Value2;count=stats.Cells(row,heads['strata']).Value2
        assert count==expected[code],('Stats count',code,count,expected[code])
        counts.append((code,count))
    report['subject_counts']=counts;report['stats_summary']=stats.Range('B6').Value2;report['warning']=ws.Range('A3').Value2
    assert report['warning'] in ('',None)
    app.Calculation=-4105
    r.render(ws,'A5:M12',OUT/'after.pdf');r.render(stats,'B5:H27',OUT/'stats-after.pdf')
    book.Save();book.Close(False);book=None
    book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False)
    raw=book.Worksheets('StrataEnrolments').ListObjects('SharePoint_Paste')
    assert r.values(raw)==after_raw and r.check_triage(book,raw)==result
    report['reopen_verified']=True
finally:
    if book is not None:book.Close(False)
    if app.Workbooks.Count==0:app.Quit()
    else:app.DisplayAlerts=True
report['candidate_hash']=r.sha(candidate);report['bytes']=candidate.stat().st_size
(OUT/'report.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report),flush=True)
