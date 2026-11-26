"""Tiny native Excel correctness check for a sorted Results group index."""
import json
from pathlib import Path
import win32com.client

HELPER = ('=LET(keys,INDEX(C1#,,1),countRows,ROWS(keys),positions,SEQUENCE(countRows),'
          'previous,INDEX(keys,IF(positions=1,1,positions-1)),'
          'following,INDEX(keys,IF(positions=countRows,countRows,positions+1)),'
          'firstRows,FILTER(positions,((positions=1)+(keys<>previous))>0),'
          'lastRows,FILTER(positions,((positions=countRows)+(keys<>following))>0),'
          'HSTACK(INDEX(keys,firstRows),firstRows,lastRows))')
CASES = {
    'empty_sentinel': [''],
    'single_row': ['0411012'],
    'single_group': ['0411012'] * 4,
    'groups_unsorted': ['1594961', '0411012', '1554454', '0411012', '1554454', '1594961'],
    'blank_group': ['1594961', '', '0411012', '', '1554454', '0411012'],
    'case_insensitive': ['alpha', 'ALPHA', 'Alpha', 'beta', 'BETA', '0411012'],
    'normalized_strings': ['0411012', '0000000', '1554454', '0411012', '0000001', '9999999'],
    'distinct_numeric_text': ['0411012', '411012', '0000000', '0', '1554454'],
}
LOOKUPS = ['', '0411012', '411012', '0000000', '0', '1554454', '1594961',
           '9999999', '0000001', 'MISSING', 'alpha', 'ALPHA', 'Beta', 'BETA']

def strings(values):
    return tuple(('=""' if value == '' else "'" + value,) for value in values)

app = win32com.client.DispatchEx('Excel.Application')
app.Visible = False
app.DisplayAlerts = False
app.AutomationSecurity = 3
book = None
report = {'helper_formula': HELPER.replace('C1#', 'R5#'), 'cases': []}
try:
    book = app.Workbooks.Add()
    app.Calculation = -4135
    sheet = book.Worksheets(1)
    book.Names.Add('ResultsStudentIndex', '=Sheet1!$F$1#')
    for label, values in CASES.items():
        sheet.Cells.ClearContents()
        sheet.Range(f'A1:A{len(values)}').Formula2 = strings(values)
        sheet.Range('C1').Formula2 = f'=SORTBY(HSTACK(A1:A{len(values)},SEQUENCE({len(values)})),A1:A{len(values)},1)'
        sheet.Range('F1').Formula2 = HELPER
        sheet.Range(f'J1:J{len(LOOKUPS)}').Formula2 = strings(LOOKUPS)
        sheet.Range('L1').Formula2 = f'=IFNA(XMATCH(J1:J{len(LOOKUPS)},INDEX(C1#,,1),0),0)'
        sheet.Range('M1').Formula2 = f'=IFNA(XMATCH(J1:J{len(LOOKUPS)},INDEX(C1#,,1),0,-1),0)'
        sheet.Range('O1').Formula2 = f'=LET(idx,ResultsStudentIndex,XLOOKUP(J1:J{len(LOOKUPS)},INDEX(idx,,1),INDEX(idx,,2),0,0,2))'
        sheet.Range('P1').Formula2 = f'=LET(idx,ResultsStudentIndex,XLOOKUP(J1:J{len(LOOKUPS)},INDEX(idx,,1),INDEX(idx,,3),0,0,2))'
        app.CalculateFull()
        old_first = sheet.Range(f'L1:L{len(LOOKUPS)}').Value2
        old_last = sheet.Range(f'M1:M{len(LOOKUPS)}').Value2
        new_first = sheet.Range(f'O1:O{len(LOOKUPS)}').Value2
        new_last = sheet.Range(f'P1:P{len(LOOKUPS)}').Value2
        assert all(isinstance(v[0], (int, float)) and v[0] >= 0 for v in old_first + old_last + new_first + new_last), label + ': formula error'
        assert old_first == new_first and old_last == new_last, (label, old_first, new_first, old_last, new_last)
        assert sheet.Range('F1').SpillingToRange.Columns.Count == 3, label + ': wrong index width'
        report['cases'].append({'case': label, 'rows': len(values), 'groups': sheet.Range('F1').SpillingToRange.Rows.Count, 'passed': True})
        print('PASS', label, flush=True)
    report['passed'] = True
    Path(__file__).with_suffix('.json').write_text(json.dumps(report, indent=2), encoding='utf8')
finally:
    if book is not None:
        book.Close(False)
    app.Quit()
