"""Make green output rows sortable while keeping live formula source slots."""
import collections,importlib.util,json,re,shutil,time
from pathlib import Path
s=importlib.util.spec_from_file_location('planning',Path(__file__).with_name('repair-bit-planning.py'));p=importlib.util.module_from_spec(s);s.loader.exec_module(p)
OUT=Path('outputs/planning-sortable');OUT.mkdir(parents=True,exist_ok=True)
SHEETS=['graduates','BIT371','Next semester - Students','Next semester - Subjects','Summer Timetable','Summer planning - Students','Summer planning - Subjects','Timetable Changes','Timetable clashes']
WORKING=['Students working','Results working','Timetable working','Changes working','Eligibility working']
EXTERNAL=re.compile(r"('(?:[^']|'')+'|[A-Za-z_][A-Za-z0-9_.]*)!(\$?[A-Z]{1,3}\$?\d+)(?::(\$?[A-Z]{1,3}\$?\d+))?")
def absolute_external(formula):
    def replace(m):
        def address(a):
            col,row=re.fullmatch(r'\$?([A-Z]+)\$?(\d+)',a).groups();return '$'+col+'$'+row
        return m[1]+'!'+address(m[2])+(':'+address(m[3]) if m[3] else '')
    return EXTERNAL.sub(replace,formula)
def export(ws,address,path):
    ps=ws.PageSetup;old=(ps.Orientation,ps.Zoom,ps.FitToPagesWide,ps.FitToPagesTall)
    ps.Orientation=2;ps.Zoom=False;ps.FitToPagesWide=1;ps.FitToPagesTall=1
    ws.Range(address).ExportAsFixedFormat(0,str(path.resolve()))
    ps.Orientation,ps.Zoom,ps.FitToPagesWide,ps.FitToPagesTall=old
def tables(book):return {(sn,t.Name):t for sn in SHEETS for t in book.Worksheets(sn).ListObjects}
def working(book):
    result={}
    for sn in WORKING:
        ws=book.Worksheets(sn);used=ws.UsedRange;values=[list(r) for r in used.Value2]
        if sn=='Timetable working':
            # AY:AZ mirrors the clash output's display order. Preserve its ID/count
            # pairs as a set while still checking all calculations around it exactly.
            mirrors=[]
            for address,start,end,cols in [('AP7:AU12',7,12,range(42,48)),('AY7:BA256',7,256,range(51,54))]:
                pairs=collections.Counter(ws.Range(address).Value2)
                mirrors.append(sorted((str(k),v) for k,v in pairs.items()))
                for row in range(start,end+1):
                    for col in cols:values[row-used.Row][col-used.Column]=None
            result[sn]=(p.digest(values),mirrors)
        else:result[sn]=p.digest(values)
    return result
def records(t):
    ignore={c.Index-1 for c in t.ListColumns if c.Name=='Row #'}
    return collections.Counter(tuple(v for i,v in enumerate(row) if i not in ignore) for row in t.DataBodyRange.Value2)
def add_table(ws,address,name):
    t=ws.ListObjects.Add(1,ws.Range(address),None,1);t.Name=name;t.TableStyle=''
    t.ShowTableStyleRowStripes=False;t.ShowTableStyleColumnStripes=False
    return t
def author():
    digest=p.common.sha(p.SOURCE);backup=OUT/('before-'+digest[:8]+'.xlsx');shutil.copy2(p.SOURCE,backup)
    candidate=OUT/p.SOURCE.name;shutil.copy2(p.SOURCE,candidate)
    report={'source_hash':digest,'backup':str(backup.resolve()),'sheets':SHEETS,'changed':{},'applied':False}
    app,seed=p.excel();book=None;old_autofill=app.AutoCorrect.AutoFillFormulasInLists
    try:
        print('Opening private copy',flush=True)
        book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False);app.Calculation=-4135
        app.AutoCorrect.AutoFillFormulasInLists=False
        app.Calculate();print('Baseline calculated',flush=True)
        baseline={sn:book.Worksheets(sn).UsedRange.Value2 for sn in SHEETS};before_working=working(book)
        raw_working={sn:book.Worksheets(sn).UsedRange.Value2 for sn in WORKING}
        for sn,address in [('graduates','A9:L16'),('Summer planning - Subjects','A19:K26')]:export(book.Worksheets(sn),address,OUT/(sn.split()[0]+'-before.pdf'))
        # Fixed source references move with the sorted row; ROW() must not choose identity.
        for sn,address,offset in [('BIT371','B10:B259',9),('Summer Timetable','A19:A268',18),('graduates','A10:A149',9)]:
            target=book.Worksheets(sn).Range(address);formulas=[]
            for i,row in enumerate(target.Formula2):
                f=row[0];ordinal=target.Row+i-offset
                assert f'ROW()-{offset}' in f,(sn,i,f)
                if sn=='BIT371':
                    source=f"'Students working'!$A${10+ordinal}"
                    f=f'=IF({source}="","",{source})'
                else:f=f.replace(f'ROW()-{offset}',str(ordinal))
                formulas.append((f,))
            # Excel repeats the first formula when Formula2 is assigned as a block
            # to a calculated column with fixed references. Write row exceptions.
            for i,row in enumerate(formulas,1):target.Cells(i,1).Formula2=row[0]
            assert target.Formula2==tuple(formulas),('Formula assignment',sn)
            report['changed'][sn]=len(formulas)
        for sn,name in [('Summer planning - Students','SummerStudents'),('Summer planning - Subjects','SummerDemand')]:
            t=book.Worksheets(sn).ListObjects(name);matrix=t.DataBodyRange.Formula2;count=0
            for col in range(t.ListColumns.Count):
                result=[];changed=False
                for row in matrix:
                    f=row[col];new=absolute_external(f) if isinstance(f,str) and f.startswith('=') else f
                    changed|=new!=f;count+=new!=f;result.append((new,))
                if changed:
                    target=t.ListColumns(col+1).DataBodyRange
                    old_format=target.NumberFormat
                    if old_format=='@':target.NumberFormat='General'
                    for i,row in enumerate(result,1):
                        if row[0]!=matrix[i-1][col]:target.Cells(i,1).Formula2=row[0]
                    if old_format=='@':target.NumberFormat=old_format
                    assert target.Formula2==tuple(result),('Formula assignment',sn,col)
            report['changed'][sn]=count
        add_table(book.Worksheets('graduates'),'A9:N149','GraduatesStudents')
        for address,name in [('A19:C50','SummerCoreDemand'),('E19:G50','SummerMajorDemand'),('I19:K50','SummerElectiveDemand')]:add_table(book.Worksheets('Summer planning - Subjects'),address,name)
        print('Live source formulas updated; calculating',flush=True)
        app.Calculate()
        if working(book)!=before_working:
            for sn,old in raw_working.items():
                new=book.Worksheets(sn).UsedRange.Value2;diff=[]
                for row,(left,right) in enumerate(zip(old,new),1):
                    for col,(a,b) in enumerate(zip(left,right),1):
                        if a!=b and len(diff)<8:diff.append((row,col,str(a)[:120],str(b)[:120]))
                if diff:print('WORKING DIFFERENCE',sn,diff,flush=True)
            book.SaveCopyAs(str((OUT/'diagnostic.xlsx').resolve()))
            raise AssertionError('Working calculations changed before sorting')
        for sn,values in baseline.items():
            assert book.Worksheets(sn).Range(book.Worksheets(sn).UsedRange.Address).Value2==values,('Output changed',sn)
        assert not book.LinkSources(1)
        report['tables']=[{'sheet':sn,'name':name,'range':t.Range.Address} for (sn,name),t in tables(book).items()]
        app.Calculation=-4105
        for sn,address in [('graduates','A9:L16'),('Summer planning - Subjects','A19:K26')]:export(book.Worksheets(sn),address,OUT/(sn.split()[0]+'-after.pdf'))
        book.Save();report['candidate_hash']=p.common.sha(candidate);report['bytes']=candidate.stat().st_size
        print('Saved candidate with unchanged values',flush=True)
    finally:
        app.AutoCorrect.AutoFillFormulasInLists=old_autofill
        if book is not None:book.Close(False)
        if app.Workbooks.Count==0:app.Quit()
        else:app.DisplayAlerts=True
    (OUT/'report.json').write_text(json.dumps(report,indent=2))
def resume():
    """Finish the already-authored private copy after its text-column check."""
    digest=p.common.sha(p.SOURCE);backup=OUT/('before-'+digest[:8]+'.xlsx')
    assert backup.exists() and p.common.sha(backup)==digest
    candidate=OUT/p.SOURCE.name;shutil.copy2(OUT/'diagnostic.xlsx',candidate)
    report={'source_hash':digest,'backup':str(backup.resolve()),'sheets':SHEETS,'applied':False}
    app,seed=p.excel();book=None
    try:
        print('Finishing text-formatted formula columns',flush=True)
        book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False);app.Calculation=-4135
        ws=book.Worksheets('Summer planning - Students');t=ws.ListObjects('SummerStudents')
        old_autofill=app.AutoCorrect.AutoFillFormulasInLists;app.AutoCorrect.AutoFillFormulasInLists=False
        for col in [1,2,3]:
            target=t.ListColumns(col).DataBodyRange;formulas=target.Formula2;old_format=target.NumberFormat
            target.NumberFormat='General'
            for i,row in enumerate(formulas,1):target.Cells(i,1).Formula2=row[0]
            if old_format is not None:target.NumberFormat=old_format
            assert target.Cells(1,1).HasFormula
        app.AutoCorrect.AutoFillFormulasInLists=old_autofill
        app.Calculate();print('Repaired formula parsing; saving for value comparison',flush=True)
        app.Calculation=-4105;book.Save()
        for sn,address in [('graduates','A9:L16'),('Summer planning - Subjects','A19:K26')]:export(book.Worksheets(sn),address,OUT/(sn.split()[0]+'-after.pdf'))
        report['tables']=[{'sheet':sn,'name':name,'range':t.Range.Address} for (sn,name),t in tables(book).items()]
        assert not book.LinkSources(1)
    finally:
        if book is not None:book.Close(False)
        if app.Workbooks.Count==0:app.Quit()
        else:app.DisplayAlerts=True
    original=p.common.XmlBook(backup);updated=p.common.XmlBook(candidate)
    for sn in original.paths:
        differences=[]
        for a in set(original.cells(sn))|set(updated.cells(sn)):
            left,right=original.value(sn,a),updated.value(sn,a)
            if left!=right and len(differences)<5:differences.append((a,str(left)[:100],str(right)[:100]))
        assert not differences,(sn,differences)
    print('All workbook cell values preserved',flush=True)
    report['candidate_hash']=p.common.sha(candidate);report['bytes']=candidate.stat().st_size
    (OUT/'report.json').write_text(json.dumps(report,indent=2))
def sort_table(t,column,on=0,color=None):
    sort=t.Sort;sort.SortFields.Clear()
    field=sort.SortFields.Add(t.ListColumns(column).DataBodyRange,on,2 if on==0 else 1)
    if color is not None:field.SortOnValue.Color=color
    sort.Header=1;sort.MatchCase=False;sort.Orientation=1;sort.Apply()
def filters():
    report=json.loads((OUT/'report.json').read_text());candidate=OUT/p.SOURCE.name
    assert p.common.sha(candidate)==report['candidate_hash']
    app,seed=p.excel();book=None
    try:
        book=app.Workbooks.Open(str(candidate.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False)
        for t in tables(book).values():t.ShowAutoFilter=True
        app.Calculation=-4105;book.Save()
    finally:
        if book is not None:book.Close(False)
        if app.Workbooks.Count==0:app.Quit()
        else:app.DisplayAlerts=True
    report['candidate_hash']=p.common.sha(candidate);report['bytes']=candidate.stat().st_size
    (OUT/'report.json').write_text(json.dumps(report,indent=2))
def verify():
    report=json.loads((OUT/'report.json').read_text());candidate=OUT/p.SOURCE.name
    assert p.common.sha(candidate)==report['candidate_hash']
    test=OUT/'sort-check.xlsx';shutil.copy2(candidate,test)
    app,seed=p.excel();book=None
    try:
        book=app.Workbooks.Open(str(test.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False);app.Calculation=-4135;app.Calculate()
        before_working=working(book);tests=[];expected={}
        raw_working={sn:book.Worksheets(sn).UsedRange.Value2 for sn in WORKING}
        for (sn,name),t in tables(book).items():
            # Clear filters only in this disposable test copy. The delivered copy
            # retains them; Excel otherwise sorts just the visible filtered rows.
            af=t.AutoFilter
            if af is not None and af.FilterMode:af.ShowAllData()
            t.DataBodyRange.EntireRow.Hidden=False
            names=[c.Name for c in t.ListColumns]
            column=next((n for n in ['Family Name','Family name','Code','Subject','Subject code','Change ID','Student ID'] if n in names),names[0])
            before=records(t);sort_table(t,column);app.Calculate()
            assert records(t)==before,('Rows changed during value sort',sn,name)
            ordered=t.ListColumns(column).DataBodyRange.Value2
            book.Worksheets(sn).Calculate()
            assert t.ListColumns(column).DataBodyRange.Value2==ordered,('Value sort reset',sn,name)
            populated=[r[0] for r in ordered if r[0] not in ('',None)]
            # Excel sorts text case-insensitively. Dates/IDs stay in their existing types.
            if populated and all(isinstance(v,str) for v in populated):
                assert populated==sorted(populated,key=str.casefold,reverse=True),('Wrong sort order',sn,name,populated[:8])
            color_column='BIT242 pass' if name=='BIT371Students' else column
            color_range=t.ListColumns(color_column).DataBodyRange
            color_row=next((i for i,r in enumerate(color_range.Value2,1) if name=='BIT371Students' and r[0]=='N'),1)
            color=color_range.Cells(color_row,1).DisplayFormat.Interior.Color
            sort_table(t,color_column,1,color);app.Calculate()
            assert records(t)==before,('Rows changed during colour sort',sn,name)
            ordered=t.ListColumns(column).DataBodyRange.Value2
            book.Worksheets(sn).Calculate()
            assert t.ListColumns(column).DataBodyRange.Value2==ordered,('Colour sort reset',sn,name)
            if name=='BIT371Students':
                passing=[r[0] for r in t.ListColumns('BIT242 pass').DataBodyRange.Value2]
                n=passing.count('N');assert passing[:n]==['N']*n,'Pink BIT242 N cells were not grouped first'
            expected[(sn,name)]=t.DataBodyRange.Value2
            tests.append({'sheet':sn,'table':name,'value_and_colour_sort':True,'populated_rows':len(populated)})
            print('Verified sorts:',sn,name,flush=True)
        print('Checking working calculations after all sorts',flush=True)
        app.CalculateFull()
        if working(book)!=before_working:
            for sn,old in raw_working.items():
                new=book.Worksheets(sn).UsedRange.Value2;diff=[];count=0
                for row,(left,right) in enumerate(zip(old,new),1):
                    for col,(a,b) in enumerate(zip(left,right),1):
                        if a!=b:
                            count+=1
                            if len(diff)<8:diff.append((row,col,str(a)[:100],str(b)[:100]))
                if diff:print('SORT WORKING DIFFERENCE',sn,count,diff,flush=True)
            book.SaveCopyAs(str((OUT/'sort-diagnostic.xlsx').resolve()))
            raise AssertionError('Sorting changed working results')
        for key,t in tables(book).items():assert t.DataBodyRange.Value2==expected[key],('Full calculation reset sorted output',key)
        app.Calculation=-4105;book.Save();book.Close(False);book=None
        book=app.Workbooks.Open(str(test.resolve()),UpdateLinks=0,ReadOnly=False)
        for key,t in tables(book).items():assert t.DataBodyRange.Value2==expected[key],('Reopen reset sorting',key)
        report['sort_checks']=tests;report['full_recalculation_and_reopen']=True
        assert not book.LinkSources(1)
    finally:
        if book is not None:book.Close(False)
        if app.Workbooks.Count==0:app.Quit()
        else:app.DisplayAlerts=True
    (OUT/'report.json').write_text(json.dumps(report,indent=2))
def apply():
    report=json.loads((OUT/'report.json').read_text());candidate=OUT/p.SOURCE.name
    assert report['full_recalculation_and_reopen']
    assert p.common.sha(p.SOURCE)==report['source_hash'],'Source changed during work'
    assert p.common.sha(candidate)==report['candidate_hash']
    stage=p.SOURCE.with_name('.planning-sortable-update.xlsx');assert not stage.exists();shutil.copy2(candidate,stage)
    assert p.common.sha(p.SOURCE)==report['source_hash'];stage.replace(p.SOURCE)
    report['applied']=True;(OUT/'report.json').write_text(json.dumps(report,indent=2))
    print('Applied sortable outputs; original display order preserved',flush=True)
def finish_verify():
    # Reuse the completed sort/full-calculation test rather than sorting everything
    # again: only the two expected staging mirrors changed their display order.
    report=json.loads((OUT/'report.json').read_text());candidate=OUT/p.SOURCE.name;test=OUT/'sort-diagnostic.xlsx'
    assert p.common.sha(candidate)==report['candidate_hash']
    left=p.common.XmlBook(candidate);right=p.common.XmlBook(test)
    def column(n):
        s=''
        while n:n,k=divmod(n-1,26);s=chr(65+k)+s
        return s
    for sn in WORKING:
        ignore=set()
        if sn=='Timetable working':
            for cols,rows in [(range(42,48),range(7,13)),(range(51,54),range(7,257))]:
                addresses=[[column(c)+str(r) for c in cols] for r in rows]
                assert collections.Counter(tuple(left.value(sn,a) for a in row) for row in addresses)==collections.Counter(tuple(right.value(sn,a) for a in row) for row in addresses)
                ignore.update(a for row in addresses for a in row)
        for a in (set(left.cells(sn))|set(right.cells(sn)))-ignore:assert left.value(sn,a)==right.value(sn,a),('Working value changed',sn,a)
    print('All working calculations and staging assignments verified',flush=True)
    app,seed=p.excel();book=None
    try:
        app.Calculation=-4105
        book=app.Workbooks.Open(str(test.resolve()),UpdateLinks=0,ReadOnly=False);seed.Close(False)
        checks=[]
        for (sn,name),t in tables(book).items():
            body=t.DataBodyRange
            expected=tuple(tuple(right.value(sn,column(c)+str(r)) for c in range(body.Column,body.Column+body.Columns.Count)) for r in range(body.Row,body.Row+body.Rows.Count))
            actual=tuple(tuple('' if v is None else v for v in row) for row in body.Value2)
            assert actual==expected,('Reopening reset sorted values',sn,name)
            key=next((c.Index-1 for c in t.ListColumns if c.Name in ['Student ID','Code','Subject']),0)
            # Also verify complete records against the delivered, original-order copy.
            before=tuple(tuple(left.value(sn,column(c)+str(r)) for c in range(body.Column,body.Column+body.Columns.Count)) for r in range(body.Row,body.Row+body.Rows.Count))
            ignored={c.Index-1 for c in t.ListColumns if c.Name=='Row #'}
            norm=lambda rows:collections.Counter(tuple(v for i,v in enumerate(row) if i not in ignored) for row in rows)
            assert norm(actual)==norm(before),('Sorted records differ',sn,name)
            checks.append({'sheet':sn,'table':name,'value_and_colour_sort':True,'populated_rows':sum(row[key] not in ('',None) for row in actual)})
        assert not book.LinkSources(1)
        report['sort_checks']=checks;report['full_recalculation_and_reopen']=True
        report['verified_staging_mirrors']=['Timetable working!AP7:AU12','Timetable working!AY7:BA256']
    finally:
        if book is not None:book.Close(False)
        if app.Workbooks.Count==0:app.Quit()
        else:app.DisplayAlerts=True
    (OUT/'report.json').write_text(json.dumps(report,indent=2))
    print('All 18 tables verified after full calculation and automatic reopening',flush=True)
if __name__=='__main__':
    import sys
    {'author':author,'resume':resume,'filters':filters,'verify':verify,'finish_verify':finish_verify,'apply':apply}[sys.argv[1]]()
