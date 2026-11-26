import importlib.util,json,shutil
from pathlib import Path
s=importlib.util.spec_from_file_location('p',Path(__file__).with_name('repair-bit-planning.py'));p=importlib.util.module_from_spec(s);s.loader.exec_module(p)
out=Path('outputs/bit371-revised');report=json.loads((out/'report.json').read_text());candidate=out/p.SOURCE.name
b=p.common.XmlBook(candidate)
def val(sheet,col,row):return b.value(sheet,col+str(row))
codes=[val('Timetable working','BJ',r) for r in range(7,38)]
bits=[int(val('Timetable working','BK',r)) for r in range(7,38)]
core={c for c,r in zip(codes,range(7,38)) if val('Timetable working','BN',r)}
majors={m:{c for c,r in zip(codes,range(7,38)) if val('Timetable working',col,r)} for m,col in [('NS','BO'),('BA','BP'),('SD','BQ')]}
consider=bool(val('Timetable clashes','A',4));allowance=val('settings','C',34)
def expand(mask):return {c for c,bit in zip(codes,bits) if mask&bit}
prereqs={c:expand(int(val('Timetable working','BL',r) or 0)) for c,r in zip(codes,range(7,38))}
coreqs={c:expand(int(val('Timetable working','BM',r) or 0)) for c,r in zip(codes,range(7,38))}
checked=0;examples=[]
for row in range(10,260):
    student=val('BIT371','B',row)
    if not student:continue
    swrow=row+1
    assert student==val('Students working','A',swrow)
    completed={c.strip() for c in str(val('Students working','IF',swrow)).split(',') if c.strip()}
    exceptions=expand(int(val('Students working','YR',swrow) or 0))
    counts=[val('BIT371',col,row) for col in ['K','L','M']]
    status=val('BIT371','F',row)
    plausible=[m for m,n in zip(['NS','BA','SD'],counts) if n>=sorted(counts,reverse=True)[1]] if status=='Major uncertain' else [val('BIT371','Q',row)]
    elective_counts={}
    for major in plausible:
        required=core|majors[major];support=set(required)
        while True:
            expanded=set(support)
            if consider:
                for c in support-completed:
                    expanded|=coreqs[c]
                    if c not in exceptions:expanded|=prereqs[c]
            if expanded==support:break
            support=expanded
        elective_counts[major]=len((completed|support)-required)
    counts2=list(elective_counts.values())
    expected='Y' if min(counts2)>allowance else 'Depends on major' if max(counts2)>allowance else 'N'
    actual=val('BIT371','S',row)
    assert actual==expected,(row,actual,expected,elective_counts)
    assert val('BIT371','N',row)==('Y' if val('Students working','IW',swrow)==1 else 'N')
    checked+=1
    if expected!='N' and len(examples)<6:examples.append({'student':student,'counts':elective_counts,'flag':actual})
assert checked>0
report['independently_verified_students']=checked;report['elective_examples']=examples
assert p.common.sha(p.SOURCE)==report['source_hash'],'Source changed during editing'
assert p.common.sha(candidate)==report['candidate_hash']
stage=p.SOURCE.with_name('.BIT371-revised-update.xlsx');assert not stage.exists()
shutil.copy2(candidate,stage)
assert p.common.sha(p.SOURCE)==report['source_hash']
stage.replace(p.SOURCE)
report['applied']=True
(out/'report.json').write_text(json.dumps(report,indent=2))
print(json.dumps({'verified':checked,'flags':report['elective_flags'],'examples':examples,'applied':True}))
