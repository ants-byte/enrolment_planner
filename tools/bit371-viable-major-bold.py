"""Bold viable major choices, using the existing projected-completion rules."""
import importlib.util,json,shutil,time
from pathlib import Path
s=importlib.util.spec_from_file_location('p',Path(__file__).with_name('repair-bit-planning.py'));p=importlib.util.module_from_spec(s);s.loader.exec_module(p)
out=Path('outputs/bit371-viable-majors');out.mkdir(parents=True,exist_ok=True)
source=p.SOURCE;digest=p.common.sha(source);backup=out/('before-'+digest[:8]+'.xlsx');shutil.copy2(source,backup)
candidate=out/source.name;shutil.copy2(source,candidate)
b=p.common.XmlBook(backup)
def val(sn,col,row):return b.value(sn,col+str(row))
codes=[val('Timetable working','BJ',r) for r in range(7,38)]
bits=[int(val('Timetable working','BK',r)) for r in range(7,38)]
core={c for c,r in zip(codes,range(7,38)) if val('Timetable working','BN',r)}
majors={m:{c for c,r in zip(codes,range(7,38)) if val('Timetable working',col,r)} for m,col in [('NS','BO'),('BA','BP'),('SD','BQ')]}
def expand(mask):return {c for c,bit in zip(codes,bits) if mask&bit}
prereqs={c:expand(int(val('Timetable working','BL',r) or 0)) for c,r in zip(codes,range(7,38))}
coreqs={c:expand(int(val('Timetable working','BM',r) or 0)) for c,r in zip(codes,range(7,38))}
consider=bool(val('Timetable clashes','A',4));expected={}
for row in range(11,261):
    student=val('Students working','A',row)
    if not student:continue
    done={c.strip() for c in str(val('Students working','IF',row)).split(',') if c.strip()}
    exceptions=expand(int(val('Students working','YR',row) or 0))
    for major in ['NS','BA','SD']:
        required=core|majors[major];support=set(required)
        while True:
            more=set(support)
            if consider:
                for c in support-done:
                    more|=coreqs[c]
                    if c not in exceptions:more|=prereqs[c]
            if more==support:break
            support=more
        expected[student,major]=len((done|support)-required)
function='''=LAMBDA(studentID,major,IF(studentID="",0,LET(
completed,XLOOKUP(studentID,StudentCompletion[Student ID],StudentCompletion[BIT371 completed / projected subjects],"",0),
codes,IF(completed="","",TEXTSPLIT(SUBSTITUTE(completed," ",""),",")),
doneMask,FCDoneMask(completed),
extraCredits,SUM(--(codes<>"")*--ISNA(XMATCH(codes,FCCodes))),
majorMask,FCMajorMask(major),
requiredMask,BITOR(SUMPRODUCT(FCBits,FCCore),majorMask),
exceptions,INDEX('Students working'!$YR$11:$YR$260,XMATCH(studentID,StudentCompletion[Student ID],0)),
supportMask,FCDependencyMaskWithExceptions(requiredMask,doneMask,exceptions),
finalMask,BITOR(doneMask,supportMask),
extraCredits+FCCount(BITAND(finalMask,2147483647-requiredMask)))))'''
app,seed=p.excel();book=None
report={'source_hash':digest,'backup':str(backup.resolve()),'applied':False}
def check(ws,table):
    counts={};tested=0
    for i,row in enumerate(table.DataBodyRange.Value2,1):
        student=row[1]
        if not student:continue
        eligible=row[5] in ['Near / review','Major uncertain']
        for col,major in [(11,'NS'),(12,'BA'),(13,'SD')]:
            actual=ws.Evaluate(f'=BIT371ElectiveCountForMajor("{student}","{major}")')
            assert actual==expected[student,major],(student,major,actual,expected[student,major])
            bold=bool(table.DataBodyRange.Cells(i,col).DisplayFormat.Font.Bold)
            assert bold==(eligible and actual<=4),(student,major,row[5],actual,bold)
            tested+=1
        if eligible:counts[student]={m:expected[student,m] for m in ['NS','BA','SD']}
    return tested,counts
try:
    print('Opening private copy',flush=True)
    book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False);app.Calculation=-4135
    ws=book.Worksheets('BIT371');table=ws.ListObjects('BIT371Students');before=table.Range.Value2
    # The current layout was rendered in the preceding task; render this changed view.
    from importlib.util import spec_from_file_location,module_from_spec
    q=spec_from_file_location('sorter',Path(__file__).with_name('sort-planning-outputs.py'));sorter=module_from_spec(q);q.loader.exec_module(sorter)
    sorter.export(ws,'B9:N15',out/'before.pdf')
    target=ws.Range('K10:M259');removed=0
    conditions=target.FormatConditions
    for index in range(conditions.Count,0,-1):
        rule=conditions.Item(index)
        if rule.Type!=2:continue
        f=str(rule.Formula1)
        if ('Major uncertain' in f or 'Near / review' in f) and ('LARGE(' in f or 'MAX(' in f):rule.Delete();removed+=1
    assert removed==2,('Expected both previous ranking rules',removed)
    target.Font.Bold=False
    book.Names.Add(Name='BIT371ElectiveCountForMajor',RefersTo=function)
    rule=target.FormatConditions.Add(2,0,'=AND($B10<>"",OR($F10="Major uncertain",$F10="Near / review"),BIT371ElectiveCountForMajor($B10,K$9)<=4)')
    rule.Font.Bold=True;rule.StopIfTrue=False;rule.SetFirstPriority()
    app.Calculation=-4105;app.Calculate()
    start=time.perf_counter();report['checked_cells'],report['eligible_student_electives']=check(ws,table)
    report['check_seconds']=time.perf_counter()-start
    assert table.Range.Value2==before
    sorter.export(ws,'B9:N15',out/'after.pdf')
    book.Save();book.Close(False);book=None
    book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False)
    assert book.Worksheets('BIT371').ListObjects('BIT371Students').Range.Value2==before
    assert not book.LinkSources(1)
    report['reopen_verified']=True
finally:
    if book is not None:book.Close(False)
    if app.Workbooks.Count==0:app.Quit()
    else:app.DisplayAlerts=True
# Native save must not change any workbook data, including other output views.
after=p.common.XmlBook(candidate)
for sn in b.paths:
    for a in set(b.cells(sn))|set(after.cells(sn)):
        assert b.value(sn,a)==after.value(sn,a),('Workbook value changed',sn,a)
report['candidate_hash']=p.common.sha(candidate);report['bytes']=candidate.stat().st_size
assert p.common.sha(source)==digest,'Source changed during work'
stage=source.with_name('.BIT371-viable-major-update.xlsx');assert not stage.exists();shutil.copy2(candidate,stage)
assert p.common.sha(source)==digest;stage.replace(source)
report['applied']=True;(out/'report.json').write_text(json.dumps(report,indent=2))
print(json.dumps({'checked_cells':report['checked_cells'],'affected_students':len(report['eligible_student_electives']),'applied':True}),flush=True)
