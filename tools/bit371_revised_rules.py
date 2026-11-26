def apply_calculations(book,ws,table,app,report):
    passed=table.ListColumns('BIT242 pass').DataBodyRange
    formulas=passed.Formula2
    assert all('"Y",""' in row[0] for row in formulas)
    passed.Formula2=tuple((row[0].replace('"Y",""','"Y","N"'),) for row in formulas)
    letter=passed.Cells(1,1).Address.split('$')[1]
    rule=passed.FormatConditions.Add(2,0,f'=${letter}10="N"')
    rule.Interior.Color=0xCCCCFF;rule.StopIfTrue=False;rule.SetFirstPriority()
    major=ws.Range(table.ListColumns('NS').DataBodyRange,table.ListColumns('SD').DataBodyRange)
    major.Font.Bold=False
    rule=major.FormatConditions.Add(2,0,'=AND($F10="Major uncertain",ISNUMBER(K10),K10>=LARGE($K10:$M10,2))')
    rule.Font.Bold=True;rule.StopIfTrue=False;rule.SetFirstPriority()
    rule=major.FormatConditions.Add(2,0,'=AND($F10="Near / review",ISNUMBER(K10),K10=MAX($K10:$M10))')
    rule.Font.Bold=True;rule.StopIfTrue=False;rule.SetFirstPriority()
    # Excel engine tests of all tie patterns requested by the user.
    for vals,want in [((4,2,1),(True,True,False)),((2,2,1),(True,True,False)),((2,1,1),(True,True,True)),((2,2,2),(True,True,True))]:
        got=tuple(bool(ws.Evaluate('='+str(v)+'>=LARGE({'+','.join(map(str,vals))+'},2)')) for v in vals)
        assert got==want,(vals,got)
    col=table.ListColumns.Add(table.ListColumns('Concurrent majors needed').Index)
    col.Name='Too many electives at graduation?'
    # Use existing projected completions, masks, prerequisites and elective allowance.
    # Count subjects once; out-of-catalogue credits (including USE) are elective credits.
    formula='''=IF([@[Student ID]]="","",LET(
      studentID,[@[Student ID]],
      completed,XLOOKUP(studentID,StudentCompletion[Student ID],StudentCompletion[BIT371 completed / projected subjects],"",0),
      codes,IF(completed="","",TEXTSPLIT(SUBSTITUTE(completed," ",""),",")),
      doneMask,FCDoneMask(completed),
      extraCredits,SUM(--(codes<>"")*--ISNA(XMATCH(codes,FCCodes))),
      counts,HSTACK([@NS],[@BA],[@SD]),
      plausible,IF([@Prerequisites]="Major uncertain",counts>=LARGE(counts,2),{"NS","BA","SD"}=[@Major]),
      exceptions,INDEX('Students working'!$YR$11:$YR$260,XMATCH(studentID,StudentCompletion[Student ID],0)),
      electives,MAP({"NS","BA","SD"},LAMBDA(choice,LET(
        majorMask,FCMajorMask(choice),
        requiredMask,BITOR(SUMPRODUCT(FCBits,FCCore),majorMask),
        supportMask,FCDependencyMaskWithExceptions(requiredMask,doneMask,exceptions),
        finalMask,BITOR(doneMask,supportMask),
        outsideMask,2147483647-requiredMask,
        extraCredits+FCCount(BITAND(finalMask,outsideMask))))),
      choices,FILTER(electives,plausible),
      IF(MIN(choices)>FCElectiveRequirement,"Y",IF(MAX(choices)>FCElectiveRequirement,"Depends on major","N"))
    ))'''
    col.DataBodyRange.Formula2=formula
    col.Range.ColumnWidth=18
    # Extend the completed-student styling to the inserted column.
    rule=col.DataBodyRange.FormatConditions.Add(2,0,'=$F10="BIT371 completed"')
    rule.Font.Color=0xA6A6A6;rule.StopIfTrue=False
    for value,color in [('Y',0xCCCCFF),('Depends on major',0xCCEBFF)]:
        rule=col.DataBodyRange.FormatConditions.Add(2,0,f'=$S10="{value}"')
        rule.Interior.Color=color;rule.StopIfTrue=False;rule.SetFirstPriority()
    app.CalculateFull()
    vals=[row[0] for row in col.DataBodyRange.Value2]
    assert all(v in ('','Y','N','Depends on major') for v in vals),vals
    report['elective_flags']={v:vals.count(v) for v in set(vals)}
    assert all(row[0] in ('','Y','N') for row in passed.Value2)
    report['BIT242_counts']={v:sum(row[0]==v for row in passed.Value2) for v in ['Y','N','']}
