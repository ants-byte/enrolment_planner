"""Benchmark a filtered mailing pass cache on copies; verify before applying."""
import hashlib, importlib.util, json, shutil, statistics, tempfile, time
from pathlib import Path
import win32com.client

def module(name, filename):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(filename)); obj=importlib.util.module_from_spec(spec);spec.loader.exec_module(obj);return obj

repair=module('repair','fix-mail-cohorts.py')
perf=module('perf','pilot-results-performance.py')
source=repair.SOURCE
out=Path('outputs/speed-two-seconds');out.mkdir(parents=True,exist_ok=True)
report={'source_hash':repair.sha(source),'source_bytes':source.stat().st_size,'applied':False}
backup=out/('before-speed-'+report['source_hash'][:8]+'.xlsx')
if not backup.exists():shutil.copy2(source,backup)
candidate=out/'Enrolment Data and Tracking - speed pilot.xlsx';shutil.copy2(source,candidate)
baseline=None

def snapshot(book):
    data=perf.exclusion_snapshot(book)
    for cell in ['O5#','P5#']:
        data['credits:'+cell]=perf.digest(book.Worksheets('StudentWorkings').Range(cell).Value2)
    for cell in ['EB5#','EF5#','EI5#','EJ5#','EK5#','EL5#','EM5#','EN5#','EO5#','EP5#']:
        data['mail:'+cell]=perf.digest(book.Worksheets('MailEngineWorkings').Range(cell).Value2)
    return data

for mode,path in [('before',backup),('after',candidate)]:
    app=win32com.client.DispatchEx('Excel.Application');app.Visible=False;app.DisplayAlerts=False;app.AutomationSecurity=3;app.AskToUpdateLinks=False;app.IgnoreRemoteRequests=True
    seed=app.Workbooks.Add();app.Calculation=-4135;book=None
    try:
        book=perf.open_book(app,path,seed)
        if mode=='after':
            sheet=book.Worksheets('MailEngineWorkings')
            assert app.WorksheetFunction.CountA(sheet.Range('ER1:ER30010'))==0
            report['old_formula']=sheet.Range('EJ5').Formula2
            book.Names.Add('MailRecentPassIDs','=MailEngineWorkings!$ER$5#')
            sheet.Range('ER3').Value2='Students with first subject passes in or after the mailing semester'
            sheet.Range('ER5').Formula2='=FILTER(INDEX(MailFirstPasses,,1),INDEX(MailFirstPasses,,3)>=MailingSemester,"")'
            assert app.WorksheetFunction.CountA(sheet.Range('ES1:EZ30010'))==0
            book.Names.Add('MailRecentPassCounts','=MailEngineWorkings!$ES$5#')
            sheet.Range('ES3').Value2='Recent first-pass counts by student'
            sheet.Range('ES5').Formula2=('=LET(ids,MailRecentPassIDs,rowNums,SEQUENCE(ROWS(ids)),lastRow,ROWS(ids),'
                'starts,FILTER(rowNums,((rowNums=1)+(ids<>INDEX(ids,IF(rowNums=1,1,rowNums-1))))>0),'
                'ends,FILTER(rowNums,((rowNums=lastRow)+(ids<>INDEX(ids,IF(rowNums=lastRow,lastRow,rowNums+1))))>0),'
                'HSTACK(INDEX(ids,starts),ends-starts+1))')
            sheet.Range('EJ5').Formula2=('=LET(credits,ST_CPEarned,IF(credits="","",IFERROR(--credits,999)-12*'
                'XLOOKUP(ST_ID,INDEX(MailRecentPassCounts,,1),INDEX(MailRecentPassCounts,,2),0,0,2)))')
            old=sheet.Range('EF5').Formula2
            parts=perf.arguments(old)
            index=parts.index('priorPasses')
            parts[index+1]='--ISNUMBER(XMATCH(INDEX(subjects,,1)&"|"&INDEX(subjects,,2),SORT(FILTER(INDEX(MailFirstPasses,,1)&"|"&INDEX(MailFirstPasses,,2),INDEX(MailFirstPasses,,3)<MailingSemester,"")),0,2))'
            sheet.Range('EF5').Formula2='=LET('+','.join(parts)+')'
            book.Names.Add('LatestStudentCredits','=MailEngineWorkings!$EX$5#')
            sheet.Range('EX3').Value2='Latest Results credits by student (original date/order precedence)'
            sheet.Range('EX5').Formula2=('=LET(pos,ResultsWorkings!Y6#,ids,INDEX(ResultsWorkings!T6#,pos),'
                'ordering,SEQUENCE(ROWS(pos)),kept,FILTER(HSTACK(ids,pos,ordering),ids<>"",HSTACK("",1,1)),'
                'ordered,SORTBY(kept,INDEX(kept,,1),1,INDEX(kept,,3),1),keys,INDEX(ordered,,1),'
                'rowNums,SEQUENCE(ROWS(keys)),firstRows,FILTER(rowNums,((rowNums=1)+(keys<>INDEX(keys,IF(rowNums=1,1,rowNums-1))))>0),'
                'chosen,INDEX(ordered,firstRows,2),HSTACK(INDEX(keys,firstRows),'
                'INDEX(IF(Results[Credit Points Enrolled]="","",Results[Credit Points Enrolled]),chosen),'
                'INDEX(IF(Results[Credit Points Earned]="","",Results[Credit Points Earned]),chosen)))')
            report['old_credit_formulas']={letter:book.Worksheets('StudentWorkings').Range(letter+'5').Formula2 for letter in ['O','P']}
            for letter,col in [('O',2),('P',3)]:
                book.Worksheets('StudentWorkings').Range(letter+'5').Formula2=f'=XLOOKUP(ST_ID,INDEX(LatestStudentCredits,,1),INDEX(LatestStudentCredits,,{col}),"",0,2)'
            sheet.Range('ER:EZ').EntireColumn.Hidden=True
        times=[]
        for trial in range(3):
            start=time.perf_counter();app.CalculateFull();times.append(time.perf_counter()-start)
            print(mode,'full',trial+1,round(times[-1],3),flush=True)
        report[mode+'_full_seconds']=times
        actual=snapshot(book)
        if baseline is None:baseline=actual
        else:perf.compare(actual,baseline,'mail cache original inputs')
        # A changed grade is discarded. It tests propagation through the raw Results input.
        raw=book.Worksheets('Results');cell=raw.Range('F5');grade=cell.Value2
        cell.Value2='N' if grade!='N' else 'PA'
        start=time.perf_counter();app.Calculate();report[mode+'_results_edit_seconds']=time.perf_counter()-start
        actual=snapshot(book)
        if mode=='before':fixture=actual
        else:perf.compare(actual,fixture,'mail cache changed Result grade')
        cell.Value2=grade;app.Calculate()
        pos=int(book.Worksheets('ResultsWorkings').Range('Y6').Value2)
        credit_cell=raw.Range('N'+str(pos+4));credit=credit_cell.Value2
        credit_cell.Value2=(credit or 0)+12;app.Calculate()
        credit_actual=snapshot(book)
        if mode=='before':credit_fixture=credit_actual
        else:perf.compare(credit_actual,credit_fixture,'latest credit precedence')
        credit_cell.Value2=credit;app.Calculate()
        if mode=='after':
            perf.compare(snapshot(book),baseline,'mail cache restored input')
            app.Calculation=-4105;book.Save()
    finally:
        if book is not None:book.Close(False)
        if app.Workbooks.Count==0:app.Quit()
        else:app.DisplayAlerts=True
    (out/'mail-count-progress.json').write_text(json.dumps(report,indent=2))
    if mode=='before':
        (out/'baseline-output-digests.json').write_text(json.dumps({'source_hash':report['source_hash'],'baseline':baseline,'grade':fixture,'credits':credit_fixture},indent=2))
report['median_full_saving']=statistics.median(report['before_full_seconds'])-statistics.median(report['after_full_seconds'])
report['candidate_bytes']=candidate.stat().st_size
report['candidate_hash']=repair.sha(candidate)
report['backup']=str(backup.resolve());report['candidate']=str(candidate.resolve())
report['qualifies']=report['median_full_saving']>=2 and report['candidate_bytes']<25_000_000
assert repair.sha(source)==report['source_hash']
(out/'mail-count-report.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report),flush=True)
