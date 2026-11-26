"""Repair the selected enrolment period and match the 25-field Strata export."""
import collections,hashlib,importlib.util,json,re,shutil,time,sys
from pathlib import Path
import win32com.client
s=importlib.util.spec_from_file_location('common',Path(__file__).with_name('fix-mail-cohorts.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
SOURCE=m.SOURCE;OUT=Path('outputs/tracking-strata-repair');OUT.mkdir(parents=True,exist_ok=True)
HEADERS=['Student ID','Family Name','Given Name','Status (E599)','Allow Enrol?','CN','Module/UoC ID','Status','Final Mark','Result Code','Cmp','Institute Email Address','Primary Email','Secondary Email','FSrc','Suspension Flag','Suspension Names','Credit Points Enrolled','Credit Points Earned','Phone Number','USI','Visa Type','Birth Date','Academic Year','Course ID']
ALIASES={'Campus':'Cmp','Email Address':'Primary Email'}
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def normal(v):return '' if v is None else v
def student_id(value):
    t=str(value or '').strip().removesuffix('.0').upper()
    if t.startswith('S'):t=t[1:]
    return t.zfill(7) if t.isdigit() else t
def values(table):return {ALIASES.get(c.Name,c.Name):tuple(normal(r[0]) for r in c.DataBodyRange.Value2) for c in table.ListColumns}
def move_columns(table):
    for i,name in enumerate(HEADERS,1):
        c=table.ListColumns(name)
        if c.Index!=i:
            c.Range.Cut();table.ListColumns(i).Range.Insert(-4161)
    assert [c.Name for c in table.ListColumns]==HEADERS
def expected_enrolments(table,year,semester):
    names={c.Name:i for i,c in enumerate(table.ListColumns)};result=collections.defaultdict(set)
    for row in table.DataBodyRange.Value2:
        sid=student_id(row[names['Student ID']]);cn=str(row[names['CN']] or '').strip().upper()
        try:yr=int(float(row[names['Academic Year']] or 0))
        except (ValueError,TypeError):yr=0
        status=str(row[names['Status']] or '').strip().upper();code=str(row[names['Module/UoC ID']] or '').strip()
        selected=(cn=='SS') if semester=='SS' else cn.endswith(str(semester))
        if sid and '9' not in cn and yr==year and selected and status!='W' and code:result[sid].add(code)
    return dict(result)
def check_triage(book,raw):
    year=int(book.Names('SE_Year').RefersToRange.Value2);semester=book.Names('SE_Semester').RefersToRange.Value2
    assert year==2026 and semester=='SS',(year,semester)
    expected=expected_enrolments(raw,year,semester);day=book.Worksheets('Triage').ListObjects('Day')
    columns={c.Name:i for i,c in enumerate(day.ListColumns)};checked=0
    for row in day.DataBodyRange.Value2:
        sid=student_id(row[columns['Student ID as String']])
        if not sid:continue
        actual={x.strip() for x in str(row[columns['In Strata (Enrolled) - subject list']] or '').split(',') if x.strip()}
        assert actual==expected.get(sid,set()),('Triage subject mismatch',sid,actual,expected.get(sid,set()))
        checked+=1
    return {'year':year,'semester':semester,'students_in_paste':len(expected),'triage_rows_checked':checked,'subjects':{sid:sorted(codes) for sid,codes in expected.items()}}
def render(ws,address,path):
    ps=ws.PageSetup;old=(ps.Orientation,ps.Zoom,ps.FitToPagesWide,ps.FitToPagesTall)
    ps.Orientation=2;ps.Zoom=False;ps.FitToPagesWide=1;ps.FitToPagesTall=1
    ws.Range(address).ExportAsFixedFormat(0,str(path.resolve()))
    ps.Orientation,ps.Zoom,ps.FitToPagesWide,ps.FitToPagesTall=old
def run():
    digest=sha(SOURCE);backup=OUT/('before-'+digest[:8]+'.xlsx');shutil.copy2(SOURCE,backup)
    candidate=OUT/SOURCE.name;shutil.copy2(SOURCE,candidate)
    report={'source_hash':digest,'backup':str(backup.resolve()),'applied':False,'correct_future_years':'--correct-years' in sys.argv}
    app=win32com.client.DispatchEx('Excel.Application');app.Visible=False;app.DisplayAlerts=False;app.AutomationSecurity=3;app.AskToUpdateLinks=False;app.IgnoreRemoteRequests=True
    seed=app.Workbooks.Add();app.Calculation=-4135;book=None
    try:
        print('Opening current workbook copy',flush=True)
        book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False);app.Calculation=-4135
        ws=book.Worksheets('StrataEnrolments');raw=ws.ListObjects('SharePoint_Paste');derived=ws.ListObjects('StrataEnrolments')
        original=values(raw);old_headers=list(original);report['before_selected_year']=book.Names('SE_Year').RefersToRange.Value2
        raw_widths={ALIASES.get(c.Name,c.Name):ws.Columns(c.Range.Column).ColumnWidth for c in raw.ListColumns}
        assert raw.Range.Address=='$A$5:$P$5005' and derived.Range.Address=='$AJ$5:$BB$5005'
        render(ws,'A5:P12',OUT/'before.pdf')
        # Nine extra raw fields fit before the existing AB:AD working table.
        raw.Resize(ws.Range('A5:Y5005'))
        for old,new in ALIASES.items():raw.ListColumns(old).Name=new
        missing=[h for h in HEADERS if h not in old_headers]
        for i,name in enumerate(missing,17):raw.ListColumns(i).Name=name
        move_columns(raw);app.CutCopyMode=False
        for i,name in enumerate(HEADERS,1):
            ws.Columns(i).ColumnWidth=raw_widths.get(name,18 if 'Email' in name or 'Suspension Names'==name else 14)
        raw.HeaderRowRange.WrapText=True;raw.HeaderRowRange.RowHeight=60
        raw.ListColumns('Birth Date').DataBodyRange.NumberFormat='dd/mm/yyyy'
        # Remove unused historical helper columns, preserving their two unique-ID counts.
        pre=book.Names('preEnrolledInStrata_count').RefersToRange;re_enrolled=book.Names('reEnrolledInStrata_count').RefersToRange
        # Reserve space before deleting table columns: Delete shifts neighbouring
        # row-level helper cells left, unlike the year/semester cells above them.
        ws.Columns('BC:BK').Insert(-4161)
        for name in ['Column1','ReEnrolled','PreEnrolled']:derived.ListColumns(name).Delete()
        for cell,status in [(pre,'P'),(re_enrolled,'R')]:
            cell.Formula2=f'=IFERROR(ROWS(UNIQUE(FILTER(StrataEnrolments[Student ID],(StrataEnrolments[Student ID]<>"")*(StrataEnrolments[Status]="{status}")))),0)'
        # Make room for the wider derived table; Excel rebases every shifted helper/name.
        derived.Resize(ws.Range('AJ5:BH5005'))
        old_derived=[c.Name for c in derived.ListColumns][:16]
        for i,name in enumerate([h for h in HEADERS if h not in old_derived],17):
            column=derived.ListColumns(i);column.Name=name;column.DataBodyRange.NumberFormat='General'
            ref=f'INDEX(SharePoint_Paste[{name}],ROW()-ROW(StrataEnrolments[#Headers]))'
            column.DataBodyRange.Formula2=f'=IF(StrataEnrolments[@[Student ID]]="","",IF({ref}="","",{ref}))'
        move_columns(derived);app.CutCopyMode=False
        ws.Range('CE5').Value2='Current enrolment student IDs'
        ws.Range('CE6').Formula2='=SORT(UNIQUE(FILTER(StrataEnrolments[Student ID],StrataEnrolments[Student ID]<>"","")))'
        book.Names.Add(Name='SE_EnrolledStudentIDs',RefersTo='=StrataEnrolments!$CE$6#')
        si_ids=ws.ListObjects('StrataEnrolmentsSI').ListColumns('student ID String').DataBodyRange
        si_ids.Formula2='=IFERROR(INDEX(SE_EnrolledStudentIDs,ROW()-ROW(StrataEnrolmentsSI[#Headers])),"")'
        # Select this workbook's enrolment period, not the largest year in pasted data.
        # A working/backup copy can live outside the enrolment folder. Retain the
        # original workbook period as its fallback rather than reverting to MAX(year).
        period=re.search(r'Enrol\s+(\d{2,4})_(SS|S?[12])',str(SOURCE),re.I)
        assert period,'Cannot identify the source enrolment period'
        default_year=int(period[1]);default_year+=2000 if default_year<100 else 0
        default_semester='"SS"' if period[2].upper()=='SS' else str(int(period[2][-1]))
        book.Names('SE_Year').RefersToRange.Formula2=f'=IFERROR(LET(token,TEXTBEFORE(TEXTAFTER(TRIM(Current_Semester)," ",-1),"_"),y,--token,IF(y<100,2000+y,y)),{default_year})'
        book.Names('SE_Semester').RefersToRange.Formula2=f'=IFERROR(LET(token,UPPER(TEXTAFTER(TRIM(Current_Semester),"_",-1)),n,IFERROR(--RIGHT(token,1),0),IF(token="SS","SS",IF(OR(n=1,n=2),n,{default_semester}))),{default_semester})'
        ws.Range('A2').Formula2='=IF(OR(SE_Year=0,SE_Semester=0),"Check the enrolment folder in Info: the academic year/semester could not be read.","Selected academic year: "&SE_Year&" | Semester: "&IF(SE_Semester="SS","Summer Semester",SE_Semester)&" | Paste the 25-column Strata export into A6. CN containing 9 and Status W are excluded.")'
        ws.Range('A3').Formula2='=LET(ids,TRIM(SharePoint_Paste[Student ID]&""),yr,IFERROR(--SharePoint_Paste[Academic Year],0),n,SUM(--((ids<>"")*(yr<>SE_Year))),IF(n=0,"","Check Academic Year: "&n&" pasted rows are outside "&SE_Year&" and are excluded. Correct the export if these should be current enrolments."))'
        warning=ws.Range('A3:Y3').FormatConditions.Add(2,0,'=$A3<>""');warning.Font.Bold=True;warning.Font.Color=0xFFFFFF;warning.Interior.Color=0x006699;warning.StopIfTrue=False
        # Source corrections require the user's explicit answer; otherwise retain and flag.
        if report['correct_future_years']:
            years=raw.ListColumns('Academic Year').DataBodyRange
            for i,row in enumerate(years.Value2,1):
                if str(row[0]).removesuffix('.0') in ['2028','2029','2030','2031']:years.Cells(i,1).Value2=2026
        after_raw=values(raw)
        for name,old in original.items():
            if report['correct_future_years'] and name=='Academic Year':continue
            assert after_raw[name]==old,('Raw source values changed',name)
        print('25-column layout updated; calculating repaired period',flush=True)
        start=time.perf_counter();app.CalculateFull();report['full_calculation_seconds']=time.perf_counter()-start
        book.SaveCopyAs(str((OUT/'checkpoint.xlsx').resolve()))
        report['result']=check_triage(book,raw)
        # Real input changes must update the same student's subject list and then restore.
        status=raw.ListColumns('Status').DataBodyRange.Cells(1,1);saved=status.Formula2
        status.Value2='W';app.Calculate();check_triage(book,raw)
        status.Formula2=saved;app.Calculate();assert check_triage(book,raw)==report['result']
        year_cell=raw.ListColumns('Academic Year').DataBodyRange.Cells(1,1);saved=year_cell.Formula2
        year_cell.Value2=2099;app.Calculate();check_triage(book,raw)
        year_cell.Formula2=("'"+saved if isinstance(saved,str) and not saved.startswith('=') else saved)
        app.Calculate();assert check_triage(book,raw)==report['result']
        assert values(raw)==after_raw,'Tests did not restore the raw data'
        report['warning']=ws.Range('A3').Value2
        report['stats_summary']=book.Worksheets('Stats').Range('B6').Value2
        assert [c.Name for c in derived.ListColumns]==HEADERS
        app.Calculation=-4105
        render(ws,'A5:M12',OUT/'after.pdf')
        book.Save();book.Close(False);book=None
        book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False)
        raw=book.Worksheets('StrataEnrolments').ListObjects('SharePoint_Paste')
        assert values(raw)==after_raw and check_triage(book,raw)==report['result']
        report['reopen_verified']=True
    finally:
        if book is not None:book.Close(False)
        if app.Workbooks.Count==0:app.Quit()
        else:app.DisplayAlerts=True
    report['candidate_hash']=sha(candidate);report['bytes']=candidate.stat().st_size
    # Do not apply until the saved file's references and layout have been reviewed.
    (OUT/'report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report),flush=True)
if __name__=='__main__':run()
