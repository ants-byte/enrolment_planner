"""Read-only native Excel timing on a disposable copy."""
import hashlib, json, runpy, shutil, tempfile, time
from pathlib import Path
import win32com.client

m = runpy.run_path(str(Path(__file__).with_name('fix-mail-cohorts.py')))
source = m['SOURCE']
folder = Path(tempfile.mkdtemp(prefix='workbook-speed-'))
copy = folder / source.name
shutil.copy2(source, copy)
report = {'source_hash': hashlib.sha256(source.read_bytes()).hexdigest(), 'copy': str(copy), 'sheets': {}, 'anchors': {}}
app = win32com.client.DispatchEx('Excel.Application')
app.Visible = False
app.DisplayAlerts = False
app.AutomationSecurity = 3
app.AskToUpdateLinks = False
seed = app.Workbooks.Add()
app.Calculation = -4135
book = None
try:
    book = app.Workbooks.Open(str(copy), UpdateLinks=0, ReadOnly=False)
    seed.Close(False)
    app.Calculation = -4135
    book.ForceFullCalculation = False
    start=time.perf_counter(); app.CalculateFull(); report['full_seconds']=time.perf_counter()-start
    print('Full', report['full_seconds'], flush=True)
    for sheet in book.Worksheets:
        start=time.perf_counter(); sheet.Calculate(); seconds=time.perf_counter()-start
        report['sheets'][sheet.Name]=seconds
        if seconds > .15: print(sheet.Name, round(seconds,3), flush=True)
    targets = {'StudentFactsWorkings':['L5','R5','BA5','P5'],
               'StudentWorkings':['U5','O5','P5','JF5','JG5','JH5'],
               'StudentContradictions':['Q7','R7','S7','T7','U7','V7','W7','X7','Y7','Z7','AB7'],
               'MailEngineWorkings':['EB5','EF5','EI5','EJ5','EP5']}
    for name, cells in targets.items():
        for cell in cells:
            start=time.perf_counter(); book.Worksheets(name).Range(cell).Calculate(); seconds=time.perf_counter()-start
            report['anchors'][name+'!'+cell]=seconds
            if seconds > .1: print(name+'!'+cell,round(seconds,3),flush=True)
    out=Path('outputs/speed-two-seconds'); out.mkdir(exist_ok=True,parents=True)
    (out/'profile.json').write_text(json.dumps(report,indent=2))
finally:
    if book is not None: book.Close(False)
    app.Quit()
