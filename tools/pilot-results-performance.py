"""Pilot grouped identity checks fed by Results; never replace the source workbook."""


import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import time

import win32com.client
import win32api
import win32process


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False,
        separators=(',', ':')).encode('utf8')).hexdigest()


def open_book(app, path, seed=None):
    book = app.Workbooks.Open(str(path.resolve()), UpdateLinks=0, ReadOnly=False)
    if seed is not None:
        seed.Close(False)
    app.Calculation = -4135
    book.ForceFullCalculation = False
    return book


def snapshot(book):
    ranges = {
        'StudentFactsWorkings': [cell + '#' for cell in
            ['A5', 'B5', 'C5', 'D5', 'E5', 'F5', 'G5', 'H5', 'I5', 'J5', 'K5',
             'L5', 'M5', 'P5', 'Q5', 'R5', 'AA5', 'AB5', 'AC5', 'AD5', 'BA5', 'BT5', 'BU5']],
        'ResultsWorkings': ['T1:AB1', 'T6#', 'U6#', 'V6#', 'W6#', 'Y6#'],
        'Stats': ['B5:H30'],
        'Triage': ['F4:DN233'],
        'Email&PhoneChaser': ['H20:S582'],
        'StudentsWebWorkings': ['J2:BA5000'],
    }
    return {s + '!' + a: digest(book.Worksheets(s).Range(a).Value2)
            for s, addresses in ranges.items() for a in addresses}


def compare(actual, expected, label):
    changed = [key for key in expected if expected[key] != actual[key]]
    if changed:
        raise AssertionError(f'{label}: outputs changed at {changed}')
    print('PASS outputs:', label, flush=True)


EXCLUSION_COLUMNS = {'StudentWorkings': ['DE'], 'InternationalOfficeWorkings': ['BH', 'BP'],
                     'DiplomaWorkings': ['AB', 'DH']}


def exclusion_columns(book):
    for sheet_name, columns in EXCLUSION_COLUMNS.items():
        sheet = book.Worksheets(sheet_name)
        for letter in columns:
            number = sheet.Range(letter + '1').Column
            matches = [table for table in sheet.ListObjects
                       if table.Range.Column <= number < table.Range.Column + table.Range.Columns.Count]
            assert len(matches) == 1
            yield sheet_name, letter, matches[0].ListColumns(number - matches[0].Range.Column + 1).DataBodyRange


def exclusion_snapshot(book):
    values = snapshot(book)
    for sheet, column, data in exclusion_columns(book):
        values[sheet + '!' + column] = digest(data.Value2)
    for item in book.Names:
        name = str(item.Name)
        if name.startswith('RB_Mail_'):
            values['mail:' + name] = digest(item.RefersToRange.Value2)
    return values


def arguments(expression):
    """Split an Excel function's arguments without changing its expressions."""
    start = expression.index('(') + 1
    text = expression[start:-1]
    result, current, depth, quoted_text = [], [], 0, False
    i = 0
    while i < len(text):
        char = text[i]
        if char == '"':
            current.append(char)
            if quoted_text and i + 1 < len(text) and text[i + 1] == '"':
                current.append('"')
                i += 2
                continue
            quoted_text = not quoted_text
        elif not quoted_text and char in '({[':
            depth += 1
            current.append(char)
        elif not quoted_text and char in ')}]':
            depth -= 1
            current.append(char)
        elif char == ',' and not quoted_text and depth == 0:
            result.append(''.join(current))
            current = []
        else:
            current.append(char)
        i += 1
    result.append(''.join(current))
    assert not quoted_text and depth == 0
    return result


def grouped_identity_checks(book):
    sheet = book.Worksheets('StudentContradictions')
    assert book.Application.WorksheetFunction.CountA(sheet.Range('AE5:AU60000')) == 0
    names = {str(n.Name) for n in book.Names}
    assert not {'IdentityComparisonRows', 'IdentityStudentGroups'} & names
    book.Names.Add('IdentityComparisonRows', '=StudentContradictions!$AE$7#')
    book.Names.Add('IdentityStudentGroups', '=StudentContradictions!$AS$7#')
    sheet.Range('AE5').Value2 = 'Identity records by student'
    sheet.Range('AS5').Value2 = 'Student record groups'
    sheet.Range('AE7').Formula2 = (
        '=LET(data,RB_IdentityRecords,pos,SEQUENCE(ROWS(data)),'
        'records,FILTER(HSTACK(data,pos),INDEX(data,,1)<>"",'
        'HSTACK("","","","","","","","","","","","",1)),'
        'SORTBY(records,INDEX(records,,1),1,INDEX(records,,13),1))')
    sheet.Range('AS7').Formula2 = (
        '=LET(keys,INDEX(IdentityComparisonRows,,1),countRows,ROWS(keys),'
        'positions,SEQUENCE(countRows),previous,INDEX(keys,IF(positions=1,1,positions-1)),'
        'following,INDEX(keys,IF(positions=countRows,countRows,positions+1)),'
        'firstRows,FILTER(positions,((positions=1)+(keys<>previous))>0),'
        'lastRows,FILTER(positions,((positions=countRows)+(keys<>following))>0),'
        'HSTACK(INDEX(keys,firstRows),firstRows,lastRows))')
    changes = {}
    for letter in ['Q', 'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z']:
        old = sheet.Range(letter + '7').Formula2
        assert old.startswith('=LET(')
        parts = arguments(old)
        assert parts[-1].startswith('MAP(')
        map_args = arguments(parts[-1])
        assert map_args[0] == 'P7#'
        lambda_args = arguments(map_args[1])
        assert lambda_args[0] == 'id'
        body = lambda_args[1]
        assert body.count('(k=id)*') == 2
        body = body.replace('(k=id)*', '')
        declarations = []
        for key, value in zip(parts[:-1:2], parts[1:-1:2]):
            if key == 'k':
                continue
            value = value.replace('RB_IdentityRecords', 'records')
            value = value.replace('AB7#', 'INDEX($AB:$AB,6+INDEX(records,,13))')
            declarations.extend([key, value])
        new = ('=MAP(INDEX(IdentityStudentGroups,,2),INDEX(IdentityStudentGroups,,3),'
            'LAMBDA(firstRow,lastRow,LET(records,'
            'INDEX($AE:$AQ,6+firstRow,1):INDEX($AE:$AQ,6+lastRow,13),'
            + ','.join(declarations) + ',' + body + ')))')
        sheet.Range(letter + '7').Formula2 = new
        changes[letter + '7'] = {'old': old, 'new': new}
    sheet.Range('AE:AU').EntireColumn.Hidden = True
    return changes


def identity_snapshot(book):
    values = exclusion_snapshot(book)
    sheet = book.Worksheets('StudentContradictions')
    values['StudentContradictions!D4:N5'] = digest(sheet.Range('D4:N5').Value2)
    for letter in list('ABCDEFGHIJKLMN') + ['P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z', 'AA', 'AB']:
        values['StudentContradictions!' + letter + '7#'] = digest(sheet.Range(letter + '7#').Value2)
    return values


def identity_pilot(source, output):
    output.mkdir(parents=True, exist_ok=True)
    source = source.resolve()
    report = {'source': str(source), 'source_hash': hashlib.sha256(source.read_bytes()).hexdigest(),
              'applied': False}
    folder = Path(tempfile.mkdtemp(prefix='grouped-identity-pilot-'))
    original = folder / source.name
    shutil.copy2(source, original)
    candidate = output / 'Enrolment Data and Tracking - Results pilot.xlsx'
    report['pilot_workbook'] = str(candidate.resolve())
    baseline = {}
    fake_rows = [
        ['0000006', 'Pilot A', 'FAMILY A', 'Given A', '2001-02-28', 'USI A', 'a@example.invalid', 'a@school.invalid', '', '0412 345 678', 'Country A', 'Visa A'],
        ['0000006', 'Pilot B', 'FAMILY B', 'Given B', '2001-03-28', 'USI B', 'b@example.invalid', 'b@school.invalid', 'second@example.invalid', '+61 412 345 678', 'Country B', 'Visa B'],
        ['0000007', 'Pilot A', ' name ', ' given ', '01/02/2001', 'same', 'same@example.invalid', '', '', '0061 412 345 678', '', ''],
        ['0000007', 'Pilot B', 'NAME', 'GIVEN', '2001-02-01', 'SAME', 'SAME@EXAMPLE.INVALID', '', '', '+61 0412 345 678', '', ''],
        ['0000008', 'Pilot single', 'Single', 'Record', 'not a date', '', '', '', '', '', '', ''],
    ]
    fake_rows.append(fake_rows[0])
    excel_rows = ['HSTACK(' + ','.join('"' + v.replace('"', '""') + '"' for v in row) + ')' for row in fake_rows]
    for mode, path in [('original', original), ('grouped', candidate)]:
        if mode == 'grouped':
            shutil.copy2(source, path)
        app = win32com.client.DispatchEx('Excel.Application')
        app.Visible = False
        app.DisplayAlerts = False
        app.AutomationSecurity = 3
        app.AskToUpdateLinks = False
        process = win32api.OpenProcess(0x410, False, win32process.GetWindowThreadProcessId(app.Hwnd)[1])
        seed = app.Workbooks.Add()
        app.Calculation = -4135
        book = None
        try:
            print('Opening identity comparison:', mode, flush=True)
            book = open_book(app, path, seed)
            if mode == 'grouped':
                report['changed_formulas'] = grouped_identity_checks(book)
            start = time.perf_counter()
            app.CalculateFull()
            report[mode + '_full_seconds'] = time.perf_counter() - start
            report[mode + '_commit_bytes'] = win32process.GetProcessMemoryInfo(process)['PagefileUsage']
            print(mode, 'full:', report[mode + '_full_seconds'], 'commit:', report[mode + '_commit_bytes'], flush=True)
            actual = identity_snapshot(book)
            if mode == 'original':
                baseline['original'] = actual
            else:
                compare(actual, baseline['original'], 'grouped identity original data')
                app.Calculation = -4105
                book.Save()
                report['normal_save_bytes'] = candidate.stat().st_size
                app.Calculation = -4135
            record_cell = book.Worksheets('ContactRegisterWorkings').Range('R5')
            original_formula = record_cell.Formula2
            for case, formula in [('conflicts', '=VSTACK(' + original_formula[1:] + ',' + ','.join(excel_rows) + ')'),
                                  ('empty', '=HSTACK(' + ','.join(['""'] * 12) + ')')]:
                record_cell.Formula2 = formula
                app.Calculate()
                actual = identity_snapshot(book)
                if mode == 'original':
                    baseline[case] = actual
                    if case == 'conflicts':
                        assert book.Worksheets('StudentContradictions').Range('D4').Value2 >= 2
                    (output / 'identity-baseline.json').write_text(json.dumps(baseline, indent=2), encoding='utf8')
                else:
                    compare(actual, baseline[case], 'grouped identity ' + case)
                print('Identity fixture:', mode, case, flush=True)
            (output / 'identity-progress.json').write_text(json.dumps(report, indent=2), encoding='utf8')
        finally:
            if book is not None:
                book.Close(False)
            app.Quit()
            process.Close()
    report['accuracy_verified'] = True
    report['responsiveness_verified'] = report['grouped_full_seconds'] <= report['original_full_seconds'] * 1.05
    report['verified'] = report['responsiveness_verified']
    report['verified_cases'] = list(baseline)
    report['verified_outputs'] = list(baseline['original'])
    assert hashlib.sha256(source.read_bytes()).hexdigest() == report['source_hash']
    (output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps({k: v for k, v in report.items() if k not in ('changed_formulas', 'verified_outputs')}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workbook', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    identity_pilot(args.workbook, args.output)
