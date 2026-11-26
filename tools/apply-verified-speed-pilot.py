"""Reopen and apply only a speed pilot meeting the two-second/25 MB limits."""
import json, runpy, statistics, shutil, time
from collections import Counter
from pathlib import Path
import win32com.client

perf=runpy.run_path('tools/pilot-results-performance.py')
repair=runpy.run_path('tools/fix-mail-cohorts.py')
out=Path('outputs/speed-two-seconds')
report=json.loads((out/'mail-count-report.json').read_text())
assert report['qualifies'], 'Pilot did not meet speed/size requirements'
reference=json.loads((out/'clean-timing-reference.json').read_text())
assert reference['source_hash']==report['source_hash']
report['clean_reference_full_seconds']=reference['before_full_seconds']
source=repair['SOURCE'];candidate=Path(report['candidate'])
assert repair['sha'](source)==report['source_hash']
assert repair['sha'](candidate)==report['candidate_hash']
baseline=json.loads((out/'baseline-output-digests.json').read_text())
assert baseline['source_hash']==report['source_hash']
app=win32com.client.DispatchEx('Excel.Application');app.Visible=False;app.DisplayAlerts=False;app.AutomationSecurity=3;app.AskToUpdateLinks=False;app.IgnoreRemoteRequests=True
seed=app.Workbooks.Add();app.Calculation=-4135;book=None
try:
    book=perf['open_book'](app,candidate,seed)
    times=[]
    for trial in range(3):
        start=time.perf_counter();app.CalculateFull();times.append(time.perf_counter()-start)
        print('Reopened full',trial+1,round(times[-1],3),flush=True)
    report['reopened_full_seconds']=times
    saving=min(statistics.median(report['before_full_seconds']),statistics.median(reference['before_full_seconds']))-statistics.median(times)
    report['reopened_median_saving']=saving
    assert saving>=2, 'Reopened workbook did not retain a two-second median saving'
    actual=perf['exclusion_snapshot'](book)
    for cell in ['O5#','P5#']:
        actual['credits:'+cell]=perf['digest'](book.Worksheets('StudentWorkings').Range(cell).Value2)
    for cell in ['EB5#','EF5#','EI5#','EJ5#','EK5#','EL5#','EM5#','EN5#','EO5#','EP5#']:
        actual['mail:'+cell]=perf['digest'](book.Worksheets('MailEngineWorkings').Range(cell).Value2)
    perf['compare'](actual,baseline['baseline'],'saved and reopened speed pilot')
    app.Calculation=-4105;book.Save()
finally:
    if book is not None:book.Close(False)
    if app.Workbooks.Count==0:app.Quit()
    else:app.DisplayAlerts=True

original=repair['XmlBook'](source);updated=repair['XmlBook'](candidate)
allowed={'MailEngineWorkings':{'EJ5','EF5','ER5','ES5','EX5'},'StudentWorkings':{'O5','P5'}}
for sheet in original.paths:
    def formulas(workbook):
        return {address:child.text for address,cell in workbook.cells(sheet).items()
                for child in cell.findall('m:f',repair['NS']) if child.text}
    old,new=formulas(original),formulas(updated)
    changes={address for address in set(old)|set(new) if old.get(address)!=new.get(address)}
    assert changes<=allowed.get(sheet,set()), (sheet,changes,'unexpected formulas')
    if sheet=='Results':
        for address in original.cells(sheet):
            column=''.join(c for c in address if c.isalpha())
            if column in list('BCDEFGHIJKLMNOPQ'):
                assert original.value(sheet,address)==updated.value(sheet,address),('Results input',address)
    original.cache.pop(sheet,None);updated.cache.pop(sheet,None)
assert all(updated.names.get(name)==formula for name,formula in original.names.items()),'Existing named ranges changed'
for prefix in ['customXml/','xl/queryTables/','xl/tables/']:
    def parts(package):
        return Counter(package.read(member) for member in package.namelist() if member.startswith(prefix) and member.endswith('.xml'))
    assert parts(original.zip)==parts(updated.zip),'Query/table content changed: '+prefix
original.zip.close();updated.zip.close()
report['final_bytes']=candidate.stat().st_size
assert report['final_bytes']<25_000_000,'File exceeds conservative 25 MB limit'
assert repair['sha'](source)==report['source_hash'],'Source changed during verification'
staged=source.with_name('.Enrolment Data and Tracking-speed-update.xlsx');assert not staged.exists()
shutil.copy2(candidate,staged)
assert repair['sha'](source)==report['source_hash']
final_hash=repair['sha'](candidate);assert repair['sha'](staged)==final_hash
staged.replace(source);assert repair['sha'](source)==final_hash
report['applied']=True;report['final_hash']=final_hash;report['reopened_verified']=True
(out/'mail-count-report.json').write_text(json.dumps(report,indent=2))
print(json.dumps({key:report[key] for key in ['applied','before_full_seconds','after_full_seconds','reopened_full_seconds','before_results_edit_seconds','after_results_edit_seconds','final_bytes','backup']}),flush=True)
