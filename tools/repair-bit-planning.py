"""Audit and repair the planning workbook on native Excel copies."""
import argparse, collections, hashlib, importlib.util, json, re, shutil, statistics, tempfile, time
from pathlib import Path
import xml.etree.ElementTree as ET
import win32com.client

spec=importlib.util.spec_from_file_location('mailrepair',Path(__file__).with_name('fix-mail-cohorts.py'));common=importlib.util.module_from_spec(spec);spec.loader.exec_module(common)
SOURCE=common.SOURCE.with_name('BIT planning, capstone, summer, graduates.xlsx')
OUT=Path('outputs/bit-planning-repair');OUT.mkdir(parents=True,exist_ok=True)
HEADERS=['Student ID','Family Name','Given Name','Enrolment Unit','Result ID','Final Mark','Result Date','Year','CN','Cp','Status','FS','Credit Points Earned','Credit Points Enrolled','Enrolled Class Hours','Latest Commencement Date']

def audit():
    b=common.XmlBook(SOURCE); rows={'old':[],'new':[],'unknown':[]}; physical={}
    for row in range(9,34753):
        vals=[b.value('AllResults',chr(65+c)+str(row)) for c in range(18)]
        if vals[0]=='':continue
        def year(v):return isinstance(v,(int,float)) and 1900<=v<=2100
        schema='new' if year(vals[7]) else 'old' if year(vals[6]) else 'unknown'
        aligned=vals[:16] if schema=='new' else [vals[i] if i is not None else '' for i in [0,1,2,3,8,7,17,6,4,9,5,12,15,None,None,None]]
        rows[schema].append((row,aligned,vals));physical[row]=schema
    key=lambda r:tuple(str(r[i]).strip().upper() for i in [0,3,7,8])
    exact=lambda r:tuple(str(v).strip().upper() for v in r[:13])
    old=collections.defaultdict(list);new=collections.defaultdict(list)
    for row,r,raw in rows['old']:old[key(r)].append((row,r,raw))
    for row,r,raw in rows['new']:new[key(r)].append((row,r,raw))
    report={'hash':common.sha(SOURCE),'bytes':SOURCE.stat().st_size,'counts':{k:len(v) for k,v in rows.items()},
        'old_only_attempts':len(set(old)-set(new)),'overlap_attempt_keys':len(set(old)&set(new)),
        'old_duplicate_attempt_keys':sum(len(v)>1 for v in old.values()),'new_duplicate_attempt_keys':sum(len(v)>1 for v in new.values()),
        'old_exact_attempt_duplicates':sum(any(exact(r)==exact(nr) for _,nr,_ in new[key(r)]) for _,r,_ in rows['old']),
        'old_only_samples':[v[0] for k,v in old.items() if k not in new][:10]}
    (OUT/'audit.json').write_text(json.dumps(report,indent=2))
    (OUT/'aligned-source.json').write_text(json.dumps(rows))
    print(json.dumps({k:v for k,v in report.items() if not k.endswith('samples')},indent=2))
    # Formula patterns and examples for targeted performance review.
    patterns=collections.Counter();examples={};errors=[]
    for s in b.paths:
        for addr,node in b.cells(s).items():
            f=node.findtext('m:f','',common.NS)
            if f:
                norm=re.sub(r'\d+','?',f);key2=(s,norm);patterns[key2]+=1;examples.setdefault(key2,(addr,f))
            if node.get('t')=='e':errors.append((s,addr,b.value(s,addr)))
    groups=[{'sheet':s,'count':count,'cell':examples[(s,f)][0],'formula':examples[(s,f)][1]} for (s,f),count in patterns.most_common()]
    (OUT/'formula-patterns.json').write_text(json.dumps(groups,indent=2))
    print('formula patterns',len(groups),'errors',len(errors))
    print('\n'.join(str((x['sheet'],x['count'],x['cell'],x['formula'][:300])) for x in groups[:12]))

def excel():
    app=win32com.client.DispatchEx('Excel.Application');app.Visible=False;app.DisplayAlerts=False
    app.AutomationSecurity=3;app.AskToUpdateLinks=False;app.IgnoreRemoteRequests=True
    seed=app.Workbooks.Add();app.Calculation=-4135
    return app,seed

def profile():
    digest=common.sha(SOURCE);backup=OUT/('before-'+digest[:8]+'.xlsx')
    if not backup.exists():shutil.copy2(SOURCE,backup)
    work=Path(tempfile.mkdtemp(prefix='bit-planning-profile-'))/SOURCE.name;shutil.copy2(backup,work)
    app,seed=excel();book=None
    report={'source_hash':digest,'backup':str(backup.resolve()),'source_bytes':SOURCE.stat().st_size}
    try:
        start=time.perf_counter();book=app.Workbooks.Open(str(work),UpdateLinks=0,ReadOnly=False);report['manual_open_seconds']=time.perf_counter()-start
        seed.Close(False);app.Calculation=-4135;book.ForceFullCalculation=False
        print('Opened in',report['manual_open_seconds'],flush=True)
        start=time.perf_counter();app.CalculateFull();report['full_seconds']=time.perf_counter()-start
        print('Full calculation',report['full_seconds'],flush=True)
        report['settings']=book.Worksheets('settings').Range('B160:B170').Value2
        report['active_students']=app.WorksheetFunction.CountA(book.Worksheets('Results working').Range('AB9#'))
        ws=book.Worksheets('AllResults');ws.PageSetup.Orientation=2;ws.PageSetup.Zoom=False;ws.PageSetup.FitToPagesWide=1;ws.PageSetup.FitToPagesTall=1
        ws.Range('A2:R12').ExportAsFixedFormat(0,str((OUT/'before-results.pdf').resolve()))
        report['ranges']={}
        for name,addr in [('Students working','A11:YR11'),('Changes working','A4:PN4'),('Timetable working','BU7:DA7')]:
            start=time.perf_counter();book.Worksheets(name).Range(addr).Calculate();report['ranges'][name+'!'+addr]=time.perf_counter()-start
            print(name,report['ranges'][name+'!'+addr],flush=True)
    finally:
        if book is not None:book.Close(False)
        if app.Workbooks.Count==0:app.Quit()
        else:app.DisplayAlerts=True
    (OUT/'profile-original.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report),flush=True)

def align(merge=False):
    audit_report=json.loads((OUT/'audit.json').read_text());assert common.sha(SOURCE)==audit_report['hash']
    rows=json.loads((OUT/'aligned-source.json').read_text());key=lambda r:tuple(str(r[i]).strip().upper() for i in [0,3,7,8])
    newkeys={key(r) for _,r,_ in rows['new']}
    records=[(pos,r) for pos,r,_ in rows['new']]+[(pos,r) for pos,r,_ in rows['old'] if not merge or key(r) not in newkeys]
    records.sort(key=lambda x:x[0]);values=[r for _,r in records]
    path=OUT/('BIT planning - aligned'+('-merged' if merge else '')+'.xlsx');shutil.copy2(SOURCE,path)
    app,seed=excel();book=None
    report={'source_hash':audit_report['hash'],'candidate':str(path.resolve()),'merge':merge,'rows':len(values)}
    try:
        book=app.Workbooks.Open(str(path.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False);app.Calculation=-4135;book.ForceFullCalculation=False
        xml=common.XmlBook(SOURCE);affected=[]
        for s in xml.paths:
            for addr,node in xml.cells(s).items():
                if 'AllResultsExport' in node.findtext('m:f','',common.NS):affected.append((s,addr,book.Worksheets(s).Range(addr).Formula2))
        names={str(n.Name):str(n.RefersTo) for n in book.Names if 'AllResultsExport' in str(n.RefersTo)}
        ws=book.Worksheets('AllResults');table=ws.ListObjects('AllResultsExport')
        # Preserve table identity; restore affected semantic references after changing its headers.
        for i,col in enumerate(table.ListColumns):col.Name='Import field '+str(i+1)
        table.Resize(ws.Range('A8:P'+str(8+len(values))))
        for i,name in enumerate(HEADERS):table.ListColumns(i+1).Name=name
        ws.Range('A9:R34752').ClearContents();ws.Range('Q8:R8').ClearContents()
        data=tuple(tuple("'"+v if isinstance(v,str) and v!='' else v if v!='' else None for v in row) for row in values)
        table.DataBodyRange.Formula2=data
        for index in [1,2,3,4,5,9,10,11,12]:table.ListColumns(index).DataBodyRange.NumberFormat='@'
        for index in [6,8,13,14,15]:table.ListColumns(index).DataBodyRange.NumberFormat='0.##'
        table.ListColumns(8).DataBodyRange.NumberFormat='0'
        for index in [7,16]:table.ListColumns(index).DataBodyRange.NumberFormat='dd/mm/yyyy'
        table.HeaderRowRange.WrapText=True;table.HeaderRowRange.RowHeight=48
        widths=[13,22,23,18,12,12,14,9,10,10,10,12,18,18,18,20]
        for i,width in enumerate(widths):ws.Columns(i+1).ColumnWidth=width
        ws.Range('A4').Value2='Paste the 16-column Strata Results export here, in the same order as Enrolment Data and Tracking.'
        ws.Range('A6').Value2='Older exports did not provide enrolled credits, class hours or latest commencement date; those historical fields are blank.'
        helper=book.Worksheets('Results working');assert app.WorksheetFunction.CountA(helper.Range('AE1:AE50000'))==0
        helper.Range('AE7').Value2='Course scope: this workbook imports HEBSIT course Results'
        helper.Range('AE9').Formula2='=IF(AllResultsExport[Student ID]="","","HEBSIT")';helper.Columns('AE').Hidden=True
        for name,formula in names.items():book.Names(name).RefersTo="='Results working'!$AE$9#" if name=='_OptARCode' else formula
        for s,addr,formula in affected:book.Worksheets(s).Range(addr).Formula2=formula.replace('AllResultsExport[Code]','_OptARCode')
        report['affected_formulas']=affected;report['affected_names']=names
        start=time.perf_counter();app.CalculateFull();report['full_seconds']=time.perf_counter()-start
        print('Aligned rows',len(values),'full',report['full_seconds'],flush=True)
        report['active_students']=app.WorksheetFunction.CountA(book.Worksheets('Results working').Range('AB9#'))
        app.Calculation=-4105;book.Save()
    finally:
        if book is not None:book.Close(False)
        if app.Workbooks.Count==0:app.Quit()
        else:app.DisplayAlerts=True
    report['hash']=common.sha(path);report['bytes']=path.stat().st_size
    (OUT/('aligned'+('-merged' if merge else '')+'-report.json')).write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if not k.startswith('affected')}),flush=True)

def cache_masks(book):
    ws=book.Worksheets('Students working');assert book.Application.WorksheetFunction.CountA(ws.Range('YZ1:ZE1000'))==0
    relocation={'YS':'YZ','YT':'ZA','YU':'ZB','YV':'ZC','YW':'ZD','YX':'ZE'}
    configs=[('YS','SummerConcurrentMasks','=MAP(StudentCompletion[Student ID],$YJ$11:$YJ$260,$CZ$11:$CZ$260,LAMBDA(id,done,planned,IF(id="","",FCConcurrentMask(done,planned))))'),
             ('YT','SummerMajorMasks','=MAP(StudentCompletion[Student ID],LAMBDA(id,IF(id="","",FCMajorMask(XLOOKUP(id,SummerStudents[Student ID],SummerStudents[Assumed major],"NS",0)))))'),
             ('YU','NextConcurrentMasks','=MAP(StudentCompletion[Student ID],$YK$11:$YK$260,$HG$11:$HG$260,LAMBDA(id,done,planned,IF(id="","",FCConcurrentMask(done,planned))))'),
             ('YV','NextMajorMasks','=MAP(StudentCompletion[Student ID],$HI$11:$HI$260,LAMBDA(id,major,IF(id="","",FCMajorMask(major))))'),
             ('YW','CapstoneConcurrentMasks','=MAP(StudentCompletion[Student ID],$YL$11:$YL$260,$KI$11:$KI$260,LAMBDA(id,done,planned,IF(id="","",FCConcurrentMask(done,planned))))'),
             ('YX','CapstoneMajorMasks','=MAP(StudentCompletion[Student ID],$IE$11:$IE$260,LAMBDA(id,major,IF(id="","",FCMajorMask(major))))')]
    for col,name,formula in configs:
        col=relocation[col]
        unquoted=re.sub(r'"[^"]*"','',formula);assert unquoted.count('(')==unquoted.count(')'),name
        book.Names.Add(name,"='Students working'!$"+col+'$11#');ws.Range(col+'9').Value2=name;ws.Range(col+'11').Formula2=formula
    changes=[]
    # Replace repeated arguments while retaining each existing subject eligibility rule.
    for row in range(11,261):
        blocks=[('DA','EE',f'FCConcurrentMask($YJ{row},$CZ{row})',f'FCMajorMask(XLOOKUP($A{row},SummerStudents[Student ID],SummerStudents[Assumed major],"NS",0))','YS','YT'),
                ('GB','HF',f'FCConcurrentMask($YK{row},$HG{row})',f'FCMajorMask($HI{row})','YU','YV'),
                ('JO','KG',f'FCConcurrentMask($YL{row},$KI{row})',f'FCMajorMask($IE{row})','YW','YX')]
        for first,last,concurrent,major,cc,mc in blocks:
            cc,mc=relocation[cc],relocation[mc]
            target=ws.Range(first+str(row)+':'+last+str(row));before=target.Formula2
            after=tuple(tuple(f.replace(concurrent,f'${cc}{row}').replace(major,f'${mc}{row}') if isinstance(f,str) and 'FCApprovedEligible(' in f else f for f in line) for line in before)
            if after!=before:target.Formula2=after;changes.append(target.Address)
    assert ws.ListObjects('StudentCompletion').Range.Address=='$A$10:$YR$260','Cache must remain outside the table'
    ws.Range('YZ:ZE').EntireColumn.Hidden=True
    return changes

def digest(value):return hashlib.sha256(json.dumps(value,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def snapshot(book):
    # All user-facing views, the full completion table, and forecast details.
    ranges={s:book.Worksheets(s).UsedRange.Address for s in ['graduates','BIT371','Next semester - Students','Next semester - Subjects','Summer Timetable','Summer planning - Students','Summer planning - Subjects','Timetable Changes','Timetable clashes','Timetable S1 S2','settings']}
    ranges.update({'Students working':'A10:YR260','Results working':'A8:AC8008','Timetable working':'W6:DC256','Changes working':'A4:PN253'})
    return {s+'!'+a:digest(book.Worksheets(s).Range(a).Value2) for s,a in ranges.items()}

def pilot(merge=False):
    aligned=json.loads((OUT/('aligned'+('-merged' if merge else '')+'-report.json')).read_text());path=Path(aligned['candidate'])
    candidate=OUT/'BIT planning - speed pilot.xlsx';shutil.copy2(path,candidate)
    report={'aligned':aligned,'candidate':str(candidate.resolve()),'applied':False}
    for mode,target in [('baseline',path),('cached',candidate)]:
        app,seed=excel();book=None
        try:
            start=time.perf_counter();book=app.Workbooks.Open(str(target.resolve()),UpdateLinks=0,ReadOnly=False);report[mode+'_open_seconds']=time.perf_counter()-start
            seed.Close(False);app.Calculation=-4135;book.ForceFullCalculation=False
            if mode=='cached':report['changed_ranges']=cache_masks(book)
            times=[]
            for trial in range(2):
                start=time.perf_counter();app.CalculateFull();times.append(time.perf_counter()-start)
                print(mode,'full',trial+1,times[-1],flush=True)
            report[mode+'_full_seconds']=times
            values=snapshot(book)
            if mode=='baseline':
                expected=values;(OUT/'baseline-values.json').write_text(json.dumps(values,indent=2))
            else:
                changed=[key for key in expected if expected[key]!=values[key]]
                assert not changed,('Changed outputs',changed)
                print('PASS all planning/graduate/timetable outputs',flush=True)
            # Exercise planned concurrency and approved exceptions on a private copy.
            fixture_cells=[('BIT371','X10'),('Summer Timetable','F66')]
            for index,(sheet_name,addr) in enumerate(fixture_cells):
                cell=book.Worksheets(sheet_name).Range(addr);old=cell.Formula2
                cell.Value2='BIT242' if index==0 else 'BIT111'
                app.Calculate();values=snapshot(book)
                if mode=='baseline':
                    (OUT/f'fixture-{index}.json').write_text(json.dumps(values,indent=2))
                else:
                    wanted=json.loads((OUT/f'fixture-{index}.json').read_text());changed=[key for key in wanted if wanted[key]!=values[key]]
                    assert not changed,('Fixture outputs changed',index,changed)
                    print('PASS input fixture',sheet_name,addr,flush=True)
                cell.Formula2=old;app.Calculate()
            if mode=='cached':
                assert snapshot(book)==expected
                app.Calculation=-4105;book.Save()
        finally:
            if book is not None:book.Close(False)
            if app.Workbooks.Count==0:app.Quit()
            else:app.DisplayAlerts=True
        (OUT/'pilot-progress.json').write_text(json.dumps(report,indent=2))
    report['bytes']=candidate.stat().st_size;report['hash']=common.sha(candidate)
    report['median_saving']=statistics.median(report['baseline_full_seconds'])-statistics.median(report['cached_full_seconds'])
    (OUT/'pilot-report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k not in ['changed_ranges','aligned']}),flush=True)

def cache_pairs(book):
    ws=book.Worksheets('Results working');assert book.Application.WorksheetFunction.CountA(ws.Range('AG1:AH10000'))==0
    for col,name,flag in [('AG','PlanningPassedKeys','PR_ConfirmedPasses'),('AH','PlanningCurrentKeys','PR_CurrentEnrolments')]:
        book.Names.Add(name,"='Results working'!$"+col+'$9#');ws.Range(col+'7').Value2=name
        ws.Range(col+'9').Formula2=f'=SORT(UNIQUE(FILTER(PR_StudentIDs&"|"&PR_PlanningCodes,(PR_StudentIDs<>"")*(PR_PlanningCodes<>"")*({flag}=TRUE),"")))'
    ws.Range('AG:AH').EntireColumn.Hidden=True
    ws=book.Worksheets('Students working');changes=[]
    for first,last,name in [('K','AO','PlanningPassedKeys'),('AP','BT','PlanningCurrentKeys')]:
        start,end=ws.Range(first+'1').Column,ws.Range(last+'1').Column
        for col in range(start,end+1):
            target=ws.Range(ws.Cells(11,col),ws.Cells(260,col));before=target.Formula2;after=[]
            for row,line in enumerate(before,11):
                old=line[0];match=re.search(r'COUNTIFS\(_OptPRStudentID,A\d+,_OptPRPlanningcode,"([^"]+)",_OptPR(?:Confirmedpass|Currentenrolment),TRUE\)>0',old)
                assert match,(target.Address,row,old)
                after.append((f'=IF($A{row}="","",--ISNUMBER(XMATCH(A{row}&"|{match[1]}",{name},0,2)))',))
            target.Formula2=tuple(after);changes.append(target.Address)
    return changes

def cache_choice_counts(book):
    ws=book.Worksheets('Timetable working');assert book.Application.WorksheetFunction.CountA(ws.Range('EA1:ED40000'))==0
    ws.Range('EA5:ED5').Value2=(('Core count','NS count','BA count','SD count'),)
    book.Names.Add('FCChoiceCounts',"='Timetable working'!$EA$7#")
    ws.Range('EA7').Formula2='=MMULT(--(BITAND(FCChoiceMask,TRANSPOSE(FCBits))>0),HSTACK(FCCore,FCStreams))'
    ws.Range('EA:ED').EntireColumn.Hidden=True;changes={}
    global_major='MMULT(--(BITAND(FCChoiceMask,TRANSPOSE(FCBits))>0),--(BITAND(majorMask,FCBits)>0))'
    filtered_major='MMULT(--(BITAND(allChoices,TRANSPOSE(FCBits))>0),--(BITAND(majorMask,FCBits)>0))'
    priority='MMULT(--(BITAND(allChoices,TRANSPOSE(FCBits))>0),100*FCCore+50*--(BITAND(majorMask,FCBits)>0)+400*--(FCBits=536870912)+300*--(FCBits=16384)+200*--(FCBits=256))'
    condition='BITAND(FCChoiceMask,poolMask)=FCChoiceMask'
    for name in ['FCMinimum','FCMinimumWithExceptions','FCSearch','FCSearchWithExceptions']:
        old=book.Names(name).RefersTo;new=old.replace('_xlfn.','').replace('_xlpm.','').replace('_xlws.','')
        if name.startswith('FCMinimum'):
            assert new.count(global_major)==1;new=new.replace(global_major,'INDEX(FCChoiceCounts,0,streamIndex+1)')
        else:
            assert new.count(filtered_major)==1 and new.count(priority)==1
            new=new.replace(filtered_major,'FILTER(INDEX(FCChoiceCounts,0,streamIndex+1),'+condition+')')
            new=new.replace(priority,'FILTER(100*INDEX(FCChoiceCounts,0,1)+50*INDEX(FCChoiceCounts,0,streamIndex+1)+400*--(BITAND(FCChoiceMask,536870912)>0)+300*--(BITAND(FCChoiceMask,16384)>0)+200*--(BITAND(FCChoiceMask,256)>0),'+condition+')')
        book.Names(name).RefersTo=new;changes[name]={'old':old,'new':new}
    return changes

def forecast_pilot(merge=False,masks=False,pairs=False,counts=False):
    aligned=json.loads((OUT/('aligned'+('-merged' if merge else '')+'-report.json')).read_text());base=Path(aligned['candidate'])
    candidate=OUT/('BIT planning - counts pilot.xlsx' if counts else 'BIT planning - pairs pilot.xlsx' if pairs else 'BIT planning - mask pilot.xlsx' if masks else 'BIT planning - forecast pilot.xlsx');shutil.copy2(base,candidate)
    expected=json.loads((OUT/'baseline-values.json').read_text())
    report={'aligned':aligned,'candidate':str(candidate.resolve()),'changed_names':{},'applied':False}
    app,seed=excel();book=None
    try:
        start=time.perf_counter();book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False);report['manual_open_seconds']=time.perf_counter()-start
        seed.Close(False);app.Calculation=-4135;book.ForceFullCalculation=False
        if masks:report['changed_ranges']=cache_masks(book)
        if pairs:report['changed_ranges']=cache_pairs(book)
        if counts:report['changed_names']=cache_choice_counts(book)
        for name in ([] if masks or pairs or counts else ['FCSearch','FCSearchWithExceptions']):
            old=book.Names(name).RefersTo
            normalized=old.replace('_xlfn.','').replace('_xlpm.','').replace('_xlws.','')
            matrix='--(BITAND(allChoices,TRANSPOSE(FCBits))>0)';keep='BITAND(FCChoiceMask,poolMask)=FCChoiceMask'
            assert normalized.count(matrix)==4 and normalized.count(keep)==4,(name,'unexpected formula pattern')
            new=normalized.replace(matrix,'choiceBits').replace(keep,'poolKeep')
            new,count=re.subn(r',\s*allChoices,',',poolKeep,'+keep+',allChoices,',new,count=1);assert count==1
            new,count=re.subn(r',\s*allElectives,',',choiceBits,'+matrix+',allElectives,',new,count=1);assert count==1
            assert ',poolKeep,' in new and ',choiceBits,' in new
            book.Names(name).RefersTo=new;report['changed_names'][name]={'old':old,'new':new}
        report['full_seconds']=[]
        for trial in range(2):
            start=time.perf_counter();app.CalculateFull();report['full_seconds'].append(time.perf_counter()-start)
            print('Forecast pilot full',trial+1,report['full_seconds'][-1],flush=True)
        actual=snapshot(book);changed=[k for k in expected if expected[k]!=actual[k]]
        if changed:
            cached=common.XmlBook(base);details=[]
            for row in range(7,40):
                for col in ['BZ','CA','CB','CI','CJ','CK','CL','CM','CN','CO','CP','CQ','CT','CU','CV','CW','CX','CY','CZ','DA','DB']:
                    addr=col+str(row);old=cached.value('Timetable working',addr);now=book.Worksheets('Timetable working').Range(addr).Value2
                    if old!=now:details.append((addr,old,now,book.Worksheets('Timetable working').Range(addr).Text))
            report['differences']=details;report['readback']={n:book.Names(n).RefersTo for n in report['changed_names']}
            (OUT/'forecast-diagnostic.json').write_text(json.dumps(report,indent=2))
            print('Forecast differences',details[:12],flush=True)
        assert not changed,('Forecast outputs differ',changed)
        print('PASS all planning outputs',flush=True)
        for index,(s,addr) in enumerate([('BIT371','X10'),('Summer Timetable','F66')]):
            cell=book.Worksheets(s).Range(addr);old=cell.Formula2;cell.Value2='BIT242' if index==0 else 'BIT111'
            app.Calculate();actual=snapshot(book);wanted=json.loads((OUT/f'fixture-{index}.json').read_text())
            assert actual==wanted,('Forecast fixture differs',s,addr,[k for k in wanted if actual[k]!=wanted[k]])
            print('PASS forecast input fixture',s,addr,flush=True)
            cell.Formula2=old;app.Calculate()
        assert snapshot(book)==expected
        app.Calculation=-4105;book.Save()
    finally:
        if book is not None:book.Close(False)
        if app.Workbooks.Count==0:app.Quit()
        else:app.DisplayAlerts=True
    report['bytes']=candidate.stat().st_size;report['hash']=common.sha(candidate)
    (OUT/('counts-report.json' if counts else 'pairs-report.json' if pairs else 'mask-report.json' if masks else 'forecast-report.json')).write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items() if k not in ['aligned','changed_names','changed_ranges']}),flush=True)

def load_benchmark():
    profile=json.loads((OUT/'profile-original.json').read_text());results={}
    paths=[('original',Path(profile['backup'])),('aligned',OUT/'BIT planning - aligned.xlsx'),('tracking',common.SOURCE)]
    for label,path in paths:
        copy=Path(tempfile.mkdtemp(prefix='planning-open-'))/path.name;shutil.copy2(path,copy)
        app,seed=excel();app.Calculation=-4105;book=None
        try:
            start=time.perf_counter();book=app.Workbooks.Open(str(copy),UpdateLinks=0,ReadOnly=False)
            while app.CalculationState!=0:time.sleep(.2)
            results[label]=time.perf_counter()-start;print('Automatic open',label,results[label],flush=True)
            seed.Close(False)
        finally:
            if book is not None:book.Close(False)
            if app.Workbooks.Count==0:app.Quit()
            else:app.DisplayAlerts=True
        (OUT/'load-times.json').write_text(json.dumps(results,indent=2))

def binary_pilot():
    base=OUT/'BIT planning - aligned.xlsx';candidate=OUT/'BIT planning - binary pilot.xlsb'
    report={'candidate':str(candidate.resolve())};expected=json.loads((OUT/'baseline-values.json').read_text())
    app,seed=excel();book=None
    try:
        book=app.Workbooks.Open(str(base.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False);app.Calculation=-4135;book.ForceFullCalculation=False
        app.CalculateFull();assert snapshot(book)==expected
        formulas={ws.Name:digest(ws.UsedRange.Formula2) for ws in book.Worksheets}
        tables={t.Name:(ws.Name,t.Range.Address) for ws in book.Worksheets for t in ws.ListObjects}
        app.Calculation=-4105;book.SaveAs(str(candidate.resolve()),FileFormat=50)
        assert int(book.FileFormat)==50
        assert {ws.Name:digest(ws.UsedRange.Formula2) for ws in book.Worksheets}==formulas
        assert {t.Name:(ws.Name,t.Range.Address) for ws in book.Worksheets for t in ws.ListObjects}==tables
        assert snapshot(book)==expected
    finally:
        if book is not None:book.Close(False)
        if app.Workbooks.Count==0:app.Quit()
        else:app.DisplayAlerts=True
    report['bytes']=candidate.stat().st_size;report['hash']=common.sha(candidate)
    report['open_seconds']=[]
    for trial in range(2):
        app,seed=excel();app.Calculation=-4105;book=None
        try:
            start=time.perf_counter();book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False)
            while app.CalculationState!=0:time.sleep(.2)
            report['open_seconds'].append(time.perf_counter()-start);seed.Close(False)
            print('Binary automatic open',trial+1,report['open_seconds'][-1],flush=True)
            assert snapshot(book)==expected
        finally:
            if book is not None:book.Close(False)
            if app.Workbooks.Count==0:app.Quit()
            else:app.DisplayAlerts=True
    (OUT/'binary-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)

def memoize_forecasts(book):
    # Cache only pure function results, guarded by exact comparisons of EVERY
    # reachable global input, including the entire generated choice/pair arrays.
    names={str(n.Name):str(n.RefersTo) for n in book.Names};pending=['FCMinimumWithExceptions'];seen=set();leaves=[]
    while pending:
        name=pending.pop()
        if name in seen:continue
        seen.add(name);formula=names[name]
        if formula.lstrip('=').startswith(('LAMBDA(','_xlfn.LAMBDA(')):
            pending.extend(n for n in re.findall(r'\bFC[A-Za-z0-9_]+\b',formula) if n in names and n not in seen)
        else:leaves.append(name)
    ws=book.Worksheets('Timetable working');students=book.Worksheets('Students working')
    args=ws.Range('BU7:BY256').Value2;exceptions=students.Range('YR11:YR260').Value2
    cols={'BZ':(1,1),'CA':(2,1),'CB':(3,1),'CI':(1,2),'CJ':(2,2),'CK':(3,2),'CL':(1,3),'CM':(2,3),'CN':(3,3),'CO':(1,4),'CP':(2,4),'CQ':(3,4)}
    records={}
    for col,(stream,goal) in cols.items():
        values=ws.Range(col+'7:'+col+'256').Value2
        for i,(value,) in enumerate(values):
            if not args[i][0] or value in [None,''] or not (isinstance(value,(int,float)) or value=='Beyond 16 semesters'):continue
            params=(args[i][1],args[i][2],stream,goal,args[i][3],exceptions[i][0])
            assert all(isinstance(v,(int,float)) and int(v)==v for v in params),(col,i,params)
            key='|'.join(str(int(v)) for v in params)
            if key in records:assert records[key][0]==value,('Conflicting function results',key)
            records[key]=(value,params)
    assert records
    cache=book.Worksheets.Add(After=book.Worksheets(book.Worksheets.Count));cache.Name='Forecast cache'
    cache.Range('A1').Value2='Cache valid for current rules and timetable'
    cache.Range('A3:H3').Value2=(('Key','Semesters','Completed mask','USE count','Stream','Goal','Reading mask','Exception mask'),)
    data=tuple((key,value,*params) for key,(value,params) in records.items());last=3+len(data)
    cache.Range('A4:H'+str(last)).Value2=data
    cache.Range('J4').Formula2=f'=SORT(A4:B{last},1,1)'
    book.Names.Add('ForecastCacheRows',"='Forecast cache'!$J$4#")
    book.Names.Add('ForecastCacheValid',"='Forecast cache'!$B$1")
    checks=[];column=13;captured={}
    for name in sorted(leaves):
        try:value=book.Names(name).RefersToRange.Value2
        except Exception:value=ws.Evaluate(name)
        if not isinstance(value,tuple):value=((value,),)
        elif value and not isinstance(value[0],tuple):value=tuple((v,) for v in value)
        nr,nc=len(value),len(value[0]);assert nr and nc
        assert all(not(isinstance(v,int) and -2146830000<v<-2146820000) for row in value for v in row),(name,'input error')
        target=cache.Range(cache.Cells(3,column),cache.Cells(2+nr,column+nc-1))
        target.Formula2=tuple(tuple("'"+v if isinstance(v,str) else v for v in row) for row in value)
        cache.Cells(1,column).Value2=name
        address=target.Address
        checks.append(f'IFERROR(AND(ROWS({name})={nr},COLUMNS({name})={nc},SUM(--({name}<>{address}))=0),FALSE)')
        captured[name]={'rows':nr,'columns':nc,'range':address};column+=nc+1
    guard='=AND('+','.join(checks)+')';assert len(guard)<8192
    cache.Range('B1').Formula2=guard
    old=book.Names('FCMinimumWithExceptions').RefersTo
    book.Names.Add('FCMinimumUncached',old)
    parameters=['initial','useCount','streamIndex','goal','readingMask','exceptions']
    key='&"|"&'.join('TEXT('+p+',"0")' for p in parameters)
    integral='IFERROR(AND('+','.join(p+'=INT('+p+')' for p in parameters)+'),FALSE)'
    wrapper='=LAMBDA('+','.join(parameters)+',LET(validArgs,'+integral+',hit,IF(AND(ForecastCacheValid,validArgs),IFNA(XMATCH('+key+',INDEX(ForecastCacheRows,0,1),0,2),0),0),IF(hit>0,INDEX(ForecastCacheRows,hit,2),FCMinimumUncached('+','.join(parameters)+'))))'
    book.Names('FCMinimumWithExceptions').RefersTo=wrapper
    cache.Range('A2').Value2='Exact input match uses stored result. Any changed rule, timetable or uncached student state uses the original live formula.'
    cache.Visible=0
    return {'records':len(records),'global_inputs':captured,'original_formula':old,'wrapper':wrapper,'guard':guard}

def memo_pilot():
    aligned=json.loads((OUT/'aligned-report.json').read_text());base=Path(aligned['candidate']);candidate=OUT/'BIT planning - memo pilot.xlsx';shutil.copy2(base,candidate)
    expected=json.loads((OUT/'baseline-values.json').read_text());report={'aligned':aligned,'candidate':str(candidate.resolve()),'applied':False}
    app,seed=excel();book=None
    try:
        book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False);app.Calculation=-4135;book.ForceFullCalculation=False
        app.CalculateFull();assert snapshot(book)==expected
        report['cache']=memoize_forecasts(book)
        report['full_seconds']=[]
        for trial in range(2):
            start=time.perf_counter();app.CalculateFull();report['full_seconds'].append(time.perf_counter()-start)
            print('Memo full',trial+1,report['full_seconds'][-1],flush=True)
        assert book.Names('ForecastCacheValid').RefersToRange.Value2 is True
        actual=snapshot(book);assert actual==expected,('Memo outputs changed',[k for k in expected if actual[k]!=expected[k]])
        print('PASS memo outputs and complete global guard',flush=True)
        for index,(s,addr) in enumerate([('BIT371','X10'),('Summer Timetable','F66')]):
            cell=book.Worksheets(s).Range(addr);old=cell.Formula2;cell.Value2='BIT242' if index==0 else 'BIT111'
            app.Calculate();actual=snapshot(book);wanted=json.loads((OUT/f'fixture-{index}.json').read_text());assert actual==wanted,('Memo fixture',s,addr,[k for k in wanted if actual[k]!=wanted[k]])
            print('PASS memo fixture',s,addr,flush=True);cell.Formula2=old;app.Calculate()
        cache=book.Worksheets('Forecast cache')
        # A state absent from the cache must execute the unchanged function.
        cache.Range('A2:B2').Formula2=(('=FCMinimumWithExceptions(2147483647,17,1,1,0,0)','=FCMinimumUncached(2147483647,17,1,1,0,0)'),)
        cache.Range('A2:B2').Calculate();assert cache.Range('A2').Value2==cache.Range('B2').Value2==0
        original_load=book.Names('FCMaxLoad').RefersTo;book.Names('FCMaxLoad').RefersTo='=3';cache.Range('B1').Calculate()
        assert cache.Range('B1').Value2 is False,'Changed rules must invalidate cached results'
        cache.Range('A2:B2').Calculate();assert cache.Range('A2').Value2==cache.Range('B2').Value2
        book.Names('FCMaxLoad').RefersTo=original_load;cache.Range('A2:B2').ClearContents();cache.Range('A2').Value2='Changed rules or uncached student states always use the original live formula.'
        app.CalculateFull();assert snapshot(book)==expected
        assert cache.Range('B1').Value2 is True
        app.Calculation=-4105;book.Save()
    finally:
        if book is not None:book.Close(False)
        if app.Workbooks.Count==0:app.Quit()
        else:app.DisplayAlerts=True
    report['bytes']=candidate.stat().st_size;report['hash']=common.sha(candidate);assert report['bytes']<25_000_000
    (OUT/'memo-report.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items() if k not in ['aligned','cache']}),flush=True)

def finish():
    report=json.loads((OUT/'memo-report.json').read_text());candidate=Path(report['candidate']);aligned=Path(report['aligned']['candidate'])
    audit_report=json.loads((OUT/'audit.json').read_text());assert common.sha(SOURCE)==audit_report['hash'],'Source workbook changed'
    assert common.sha(candidate)==report['hash'];expected=json.loads((OUT/'baseline-values.json').read_text())
    report['automatic_open_seconds']=[]
    for trial in range(2):
        app,seed=excel();app.Calculation=-4105;book=None
        try:
            start=time.perf_counter();book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False)
            while app.CalculationState!=0:time.sleep(.2)
            seconds=time.perf_counter()-start;report['automatic_open_seconds'].append(seconds);print('Final automatic open',trial+1,seconds,flush=True)
            seed.Close(False);app.Calculation=-4135
            assert snapshot(book)==expected,'Saved/reopened outputs changed'
            assert book.Names('ForecastCacheValid').RefersToRange.Value2 is True
            assert book.Names('FCMinimumUncached').RefersTo==report['cache']['original_formula']
            table=book.Worksheets('AllResults').ListObjects('AllResultsExport')
            assert [str(c.Name) for c in table.ListColumns]==HEADERS
            assert table.DataBodyRange.Rows.Count==report['aligned']['rows']
            if trial==0:
                # Route unusual arguments to the original function as well.
                wrapper=book.Names('FCMinimumWithExceptions').RefersTo
                start_token='validArgs,AND(';begin=wrapper.index(start_token)+len('validArgs,');level=0;end=begin
                for i in range(begin,len(wrapper)):
                    if wrapper[i]=='(':level+=1
                    elif wrapper[i]==')':
                        level-=1
                        if level==0:end=i+1;break
                wrapper=wrapper[:begin]+'IFERROR('+wrapper[begin:end]+',FALSE)'+wrapper[end:]
                book.Names('FCMinimumWithExceptions').RefersTo=wrapper;report['cache']['wrapper']=wrapper
                ws=book.Worksheets('AllResults')
                ws.Range('A4').Value2='Before each fresh export, clear the existing data rows. Paste all 16 columns in the order shown below.'
                ws.Range('A5:P5').Merge();ws.Range('A5').Value2='Warning: old and new exports overlap in 10,933 attempt groups. Older ungraded rows remain pending review and can affect forecasts.'
                ws.Range('A5:P5').Interior.Color=16547;ws.Range('A5:P5').Font.Color=16777215;ws.Range('A5:P5').Font.Bold=True;ws.Range('A5:P5').WrapText=True;ws.Rows(5).RowHeight=32
                cache=book.Worksheets('Forecast cache');cache.Range('A2').Value2='Changed data/rules use the original formula when no exact valid cache entry exists. Rebuild the cache after editing forecast LAMBDA definitions.'
                app.CalculateFull();assert snapshot(book)==expected
                errors=[]
                for sheet in book.Worksheets:
                    try:
                        bad=sheet.UsedRange.SpecialCells(-4123,16)
                        for cell in bad:errors.append((sheet.Name,cell.Address,cell.Text))
                    except Exception:pass
                assert not errors,('Formula errors',errors[:20]);report['formula_errors']=errors
                ps=ws.PageSetup;original_setup=(ps.Orientation,ps.Zoom,ps.FitToPagesWide,ps.FitToPagesTall)
                ps.Orientation=2;ps.Zoom=False;ps.FitToPagesWide=1;ps.FitToPagesTall=1
                ws.Range('A2:P12').ExportAsFixedFormat(0,str((OUT/'final-results.pdf').resolve()))
                ps.Orientation,ps.Zoom,ps.FitToPagesWide,ps.FitToPagesTall=original_setup
                app.Calculation=-4105;book.Save()
        finally:
            if book is not None:book.Close(False)
            if app.Workbooks.Count==0:app.Quit()
            else:app.DisplayAlerts=True
        (OUT/'finish-progress.json').write_text(json.dumps(report,indent=2))
    assert min(report['automatic_open_seconds'])<60.1363058-3,'No substantial opening gain'
    apply_finished(report)

def apply_finished(report=None):
    if report is None:report=json.loads((OUT/'finish-progress.json').read_text())
    candidate=Path(report['candidate']);aligned=Path(report['aligned']['candidate']);audit_report=json.loads((OUT/'audit.json').read_text())
    assert common.sha(SOURCE)==audit_report['hash']
    original=common.XmlBook(aligned);final=common.XmlBook(candidate)
    for sheet in original.paths:
        def formulas(b):return {a:f.text for a,c in b.cells(sheet).items() for f in c.findall('m:f',common.NS) if f.text}
        assert formulas(original)==formulas(final),('Worksheet formulas changed',sheet)
        if sheet=='AllResults':
            for addr in original.cells(sheet):
                row=int(re.search(r'\d+',addr)[0])
                if row>=8:assert original.value(sheet,addr)==final.value(sheet,addr),('Import data changed',addr)
        original.cache.pop(sheet,None);final.cache.pop(sheet,None)
    for name,definition in original.names.items():
        if name!='FCMinimumWithExceptions':assert final.names.get(name)==definition,('Existing name changed',name)
    def table_parts(z):
        styles=list(ET.fromstring(z.read('xl/styles.xml')).find('m:dxfs',common.NS));result={}
        def style_signature(index):
            node=ET.fromstring(ET.tostring(styles[index]))
            for item in node.iter():
                if item.tag.endswith('}numFmt') and 'formatCode' in item.attrib:item.attrib.pop('numFmtId',None)
            return hashlib.sha256(ET.tostring(node)).hexdigest()
        for f in z.namelist():
            if not(f.startswith('xl/tables/table') and f.endswith('.xml')):continue
            table=ET.fromstring(z.read(f))
            for node in table.iter():
                for key,value in list(node.attrib.items()):
                    if key.lower().endswith('dxfid'):node.set(key,style_signature(int(value)))
            result[table.get('name')]=ET.tostring(table)
        return result
    assert table_parts(original.zip)==table_parts(final.zip),'Table definitions changed'
    original.zip.close();final.zip.close()
    report['final_bytes']=candidate.stat().st_size;assert report['final_bytes']<25_000_000
    report['final_hash']=common.sha(candidate);report['duplicate_rows_retained']=True
    assert common.sha(SOURCE)==audit_report['hash'],'Source changed during verification'
    staged=SOURCE.with_name('.BIT planning-verified-update.xlsx');assert not staged.exists();shutil.copy2(candidate,staged)
    assert common.sha(staged)==report['final_hash'];assert common.sha(SOURCE)==audit_report['hash']
    staged.replace(SOURCE);assert common.sha(SOURCE)==report['final_hash'];report['applied']=True
    report['backup']=json.loads((OUT/'profile-original.json').read_text())['backup']
    (OUT/'final-report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({k:report[k] for k in ['applied','automatic_open_seconds','full_seconds','final_bytes','duplicate_rows_retained','backup']}),flush=True)

def polish():
    report=json.loads((OUT/'final-report.json').read_text());assert report['applied'];assert common.sha(SOURCE)==report['final_hash']
    candidate=Path(report['candidate']);assert common.sha(candidate)==report['final_hash']
    expected=json.loads((OUT/'baseline-values.json').read_text());app,seed=excel();book=None
    try:
        book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False);app.Calculation=-4135
        ws=book.Worksheets('AllResults');table=ws.ListObjects('AllResultsExport');inputs=digest(table.DataBodyRange.Value2)
        for col in [6,13,14,15]:table.ListColumns(col).DataBodyRange.NumberFormat='General'
        ws.Range('A6:R6').UnMerge();ws.Range('A6:P6').Merge();ws.Rows(6).Hidden=False;ws.Rows(6).RowHeight=26;ws.Range('A6:P6').WrapText=True
        assert digest(table.DataBodyRange.Value2)==inputs
        app.CalculateFull();assert snapshot(book)==expected
        ps=ws.PageSetup;setup=(ps.Orientation,ps.Zoom,ps.FitToPagesWide,ps.FitToPagesTall)
        ps.Orientation=2;ps.Zoom=False;ps.FitToPagesWide=1;ps.FitToPagesTall=1
        ws.Range('A2:P12').ExportAsFixedFormat(0,str((OUT/'final-results.pdf').resolve()))
        ps.Orientation,ps.Zoom,ps.FitToPagesWide,ps.FitToPagesTall=setup
        app.Calculation=-4105;book.Save()
    finally:
        if book is not None:book.Close(False)
        if app.Workbooks.Count==0:app.Quit()
        else:app.DisplayAlerts=True
    assert common.sha(SOURCE)==report['final_hash']
    staged=SOURCE.with_name('.BIT planning-format-final.xlsx');assert not staged.exists();shutil.copy2(candidate,staged)
    report['final_hash']=common.sha(candidate);report['final_bytes']=candidate.stat().st_size
    assert report['final_bytes']<25_000_000;assert common.sha(staged)==report['final_hash'];staged.replace(SOURCE)
    assert common.sha(SOURCE)==report['final_hash'];report['visual_checked']=True
    (OUT/'final-report.json').write_text(json.dumps(report,indent=2));print('Final format and data checks passed; bytes',report['final_bytes'],flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['audit','profile','align','pilot','forecast_pilot','mask_pilot','pair_pilot','count_pilot','load_benchmark','binary_pilot','memo_pilot','finish','apply_finished','polish'],default='audit',nargs='?');parser.add_argument('--merge',action='store_true');args=parser.parse_args()
    if args.mode=='align':align(args.merge)
    elif args.mode=='pilot':pilot(args.merge)
    elif args.mode=='forecast_pilot':forecast_pilot(args.merge)
    elif args.mode=='mask_pilot':forecast_pilot(args.merge,True)
    elif args.mode=='pair_pilot':forecast_pilot(args.merge,pairs=True)
    elif args.mode=='count_pilot':forecast_pilot(args.merge,counts=True)
    else:globals()[args.mode]()
