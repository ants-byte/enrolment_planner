"""Prepare and verify a named-spill Strata pilot on a disposable workbook copy.

Uses desktop Excel for native calculation and preservation of query connections.
Does not replace the source workbook; the report identifies the verified copy.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import statistics
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile

import win32com.client
from PIL import ImageGrab

NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
HEADERS = [
    'Student ID', 'Family Name', 'Given Name', 'Module/UoC ID', 'CN', 'Status',
    'Academic Year', 'Final Mark', 'Result Code', 'Cmp', 'Institute Email Address',
    'Primary Email', 'FSrc', 'Course ID', 'Suspension Flag', 'Credit Points Enrolled',
    'PreEnrolled', 'ReEnrolled', 'Column1',
]
NAMES = [
    'StrataEnrolmentStudentIDs', 'StrataEnrolmentFamilyNames', 'StrataEnrolmentGivenNames',
    'StrataEnrolmentSubjectCodes', 'StrataEnrolmentClassCodes', 'StrataEnrolmentStatuses',
    'StrataEnrolmentAcademicYears', 'StrataEnrolmentFinalMarks', 'StrataEnrolmentResultCodes',
    'StrataEnrolmentCampuses', 'StrataEnrolmentInstituteEmails', 'StrataEnrolmentPrimaryEmails',
    'StrataEnrolmentFundingSources', 'StrataEnrolmentCourseCodes', 'StrataEnrolmentSuspensionFlags',
    'StrataEnrolmentCreditPoints', 'StrataEnrolmentPreEnrolledIDs', 'StrataEnrolmentReEnrolledIDs',
    'StrataEnrolmentBlankColumn',
]
REFERENCES = {f'StrataEnrolments[{header}]': name for header, name in zip(HEADERS, NAMES)}


def rewrite(formula):
    for old, new in REFERENCES.items():
        formula = formula.replace(old, new)
    if 'StrataEnrolments[' in formula:
        raise RuntimeError('Unmapped enrolment table reference: ' + formula)
    return formula


def external_cells(path):
    """Locate consumers without thousands of individual Excel COM searches."""
    result = []
    with zipfile.ZipFile(path) as archive:
        relationships = {r.attrib['Id']: r.attrib['Target'] for r in ET.fromstring(
            archive.read('xl/_rels/workbook.xml.rels'))}
        workbook = ET.fromstring(archive.read('xl/workbook.xml'))
        for sheet in workbook.find('m:sheets', NS):
            target = relationships[sheet.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']]
            target = target.lstrip('/') if target.startswith('/') else 'xl/' + target
            cells = ET.fromstring(archive.read(target)).findall('.//m:sheetData/m:row/m:c', NS)
            shared = set()
            for cell in cells:
                f = cell.find('m:f', NS)
                if f is not None and f.text and 'StrataEnrolments[' in f.text and 'si' in f.attrib:
                    shared.add(f.attrib['si'])
            for cell in cells:
                address = cell.attrib['r']
                f = cell.find('m:f', NS)
                if f is None or not ((f.text and 'StrataEnrolments[' in f.text) or f.attrib.get('si') in shared):
                    continue
                match = re.fullmatch(r'([A-Z]+)(\d+)', address)
                column = 0
                for char in match[1]:
                    column = column * 26 + ord(char) - 64
                if sheet.attrib['name'] == 'StrataEnrolments' and 36 <= column <= 54 and 6 <= int(match[2]) <= 5005:
                    continue
                result.append((sheet.attrib['name'], address))
    return result


def normal_rows(rows):
    return tuple(tuple('' if value is None else value for value in row) for row in rows)


def trim_enrolments(rows):
    rows = list(normal_rows(rows))
    while rows and all(value == '' for value in rows[-1]):
        rows.pop()
    return tuple(rows) or (('',) * 19,)


def benchmark(app, sheet, original_input):
    """Alternate actual subject-code changes in the populated daily paste."""
    populated_rows = max((i for i, row in enumerate(original_input, 1)
                          if any(value not in (None, '') for value in row)), default=1)
    paste_range = sheet.Range(sheet.Cells(6, 1), sheet.Cells(5 + populated_rows, 16))
    daily_input = tuple(tuple("'" + value if isinstance(value, str) else value
                             for value in row) for row in original_input[:populated_rows])
    alternate_input = [list(row) for row in daily_input]
    alternate_input[0][3] = "'BIT355" if original_input[0][3] != 'BIT355' else "'BIT108"
    alternate_input = tuple(tuple(row) for row in alternate_input)
    times, write, calculate = [], [], []
    app.CutCopyMode = False
    for sample in range(6):
        start = time.perf_counter()
        paste_range.Formula2 = alternate_input if sample % 2 == 0 else daily_input
        calculate_start = time.perf_counter()
        app.Calculate()
        end = time.perf_counter()
        if sample == 0:
            continue
        times.append(end - start)
        write.append(calculate_start - start)
        calculate.append(end - calculate_start)
    return {'paste_and_calculate': times, 'write': write, 'calculate': calculate}


def recheck_saved(report_path):
    """Measure the saved dependency graph without modifying the candidate file."""
    report = json.loads(report_path.read_text(encoding='utf8'))
    assert report['accuracy_verified']
    candidate = Path(report['prepared_workbook'])
    candidate_hash = hashlib.sha256(candidate.read_bytes()).hexdigest()
    app = win32com.client.DispatchEx('Excel.Application')
    app.Visible = False
    app.DisplayAlerts = False
    app.AutomationSecurity = 3
    app.AskToUpdateLinks = False
    seed = app.Workbooks.Add()
    app.Calculation = -4135
    book = None
    try:
        print('Opening saved pilot for performance check', flush=True)
        book = app.Workbooks.Open(str(candidate), UpdateLinks=0, ReadOnly=True)
        seed.Close(False)
        app.Calculation = -4135
        sheet = book.Worksheets('StrataEnrolments')
        raw = sheet.ListObjects('SharePoint_Paste').DataBodyRange
        original_input = raw.Value2
        app.CalculateFull()
        report['reopened_seconds'] = benchmark(app, sheet, original_input)
        assert raw.Value2 == original_input, 'Benchmark did not restore raw input'
        full = []
        for _ in range(2):
            start = time.perf_counter()
            app.CalculateFull()
            full.append(time.perf_counter() - start)
        report['reopened_full_calculation_seconds'] = full
        before = statistics.median(report['before_seconds']['paste_and_calculate'])
        after = statistics.median(report['reopened_seconds']['paste_and_calculate'])
        report['responsiveness_verified'] = (after <= before * 1.05 and
            statistics.median(full) <= report['before_full_calculation_seconds'] * 1.05)
        report['verified'] = report['accuracy_verified'] and report['responsiveness_verified']
        assert hashlib.sha256(candidate.read_bytes()).hexdigest() == candidate_hash
        report_path.write_text(json.dumps(report, indent=2), encoding='utf8')
        print(json.dumps({key: report[key] for key in ('reopened_seconds',
              'reopened_full_calculation_seconds', 'responsiveness_verified')}), flush=True)
    finally:
        if book is not None:
            book.Close(False)
        app.Quit()


def run(source, report_path):
    source = source.resolve()
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    folder = Path(tempfile.mkdtemp(prefix='strata-spill-pilot-'))
    copy = folder / source.name
    shutil.copy2(source, copy)
    targets = external_cells(source)
    app = win32com.client.DispatchEx('Excel.Application')
    app.Visible = False
    app.DisplayAlerts = False
    app.AutomationSecurity = 3
    app.AskToUpdateLinks = False
    seed = app.Workbooks.Add()
    app.Calculation = -4135
    book = None
    report = {'source': str(source), 'source_hash': source_hash, 'prepared_workbook': str(copy),
              'source_bytes': source.stat().st_size, 'names': dict(zip(HEADERS, NAMES)),
              'raw_table_preserved': 'SharePoint_Paste', 'converted_table': 'StrataEnrolments'}
    try:
        print('Opening pilot copy in Excel', flush=True)
        book = app.Workbooks.Open(str(copy), UpdateLinks=0, ReadOnly=False)
        seed.Close(False)
        app.Calculation = -4135
        book.ForceFullCalculation = False
        original_active_sheet = book.ActiveSheet.Name
        sheet = book.Worksheets('StrataEnrolments')
        raw = sheet.ListObjects('SharePoint_Paste').DataBodyRange
        original_input = raw.Value2
        # Excel otherwise coerces numeric text to numbers during a bulk restore.
        assert raw.HasFormula is False, 'The raw paste table must contain values only'
        restore_input = tuple(tuple("'" + value if isinstance(value, str) else value
                                    for value in row) for row in original_input)
        app.CalculateFull()
        old_names = {str(n.Name): str(n.RefersTo) for n in book.Names}
        original_refs = {(s, a): book.Worksheets(s).Range(a).Formula2 for s, a in targets}
        original_name_refs = {name: formula for name, formula in old_names.items() if 'StrataEnrolments[' in formula}
        view_ranges = [('Stats', 'B5:H30'), ('Triage', 'F4:DN233'),
                       ('Email&PhoneChaser', 'H20:S582')]

        def snapshot(spill=False):
            data = sheet.Range('AJ6#').Value2 if spill else sheet.ListObjects('StrataEnrolments').DataBodyRange.Value2
            return {'data': trim_enrolments(data),
                    'refs': {(s, a): book.Worksheets(s).Range(a).Value2 for s, a in targets},
                    'views': {(s, a): book.Worksheets(s).Range(a).Value2 for s, a in view_ranges}}

        def compare(actual, expected, label):
            if actual == expected:
                return
            differences = []
            if actual['data'] != expected['data']:
                differences.append(('data', repr(expected['data'])[:400], repr(actual['data'])[:400]))
            for key, value in expected['refs'].items():
                if actual['refs'][key] != value:
                    differences.append((key, repr(value)[:180], repr(actual['refs'][key])[:180]))
            for key, matrix in expected['views'].items():
                for r, (old, new) in enumerate(zip(matrix, actual['views'][key]), 1):
                    for c, (a, b) in enumerate(zip(old, new), 1):
                        if a != b:
                            differences.append((key, r, c, repr(a)[:120], repr(b)[:120]))
            print('DIFFERENCES', label, differences[:20], flush=True)
            book.SaveCopyAs(str(folder / 'diagnostic.xlsx'))
            raise AssertionError('Pilot output mismatch: ' + label)

        def change_input(rows):
            raw.ClearContents()
            if rows:
                sheet.Range(sheet.Cells(6, 1), sheet.Cells(5 + len(rows), 16)).Value2 = tuple(rows)
            app.Calculate()

        def restore():
            raw.Formula2 = restore_input
            app.Calculate()
            assert raw.Value2 == original_input, 'Raw input types or values changed'

        def fixture_row(sid, code, status='E', year=2026, cn='SS', course='HEBSIT'):
            return (sid, 'TEST', 'Pilot', code, cn, status, year, None, None,
                    'PRESTON', '', '', 'SHD', course, 'N', 24)

        # Internal gaps, duplicate enrolments, leading-zero IDs, exclusions, P/R and growth.
        fixtures = {'empty': [], 'mixed': [
            fixture_row('S0411012', 'BIT108', 'P'), fixture_row('1554454', 'BIT314', 'W'),
            fixture_row('1554454', 'BIT314'), fixture_row('1554454', 'BIT314'),
            fixture_row(411012, 'BIT352', 'R'), fixture_row('1594961', 'BIT355', cn='9T'),
            fixture_row('1594961', 'BIT355', year=2025),
        ] + [fixture_row('1594961', 'BIT355') for _ in range(13)]}
        baseline = {'original': snapshot()}
        restore()
        for name, rows in fixtures.items():
            print('Baseline case:', name, flush=True)
            change_input(rows)
            baseline[name] = snapshot()
        restore()

        report['before_seconds'] = benchmark(app, sheet, original_input)
        start = time.perf_counter()
        app.CalculateFull()
        report['before_full_calculation_seconds'] = time.perf_counter() - start
        print('Baseline recalculation:', report['before_seconds'], flush=True)
        sheet.Activate()
        sheet.Range('AJ5:BB18').CopyPicture(1, 2)
        image = ImageGrab.grabclipboard()
        if image is not None:
            image.save(report_path.parent / 'strata-before.png')
        app.CutCopyMode = False

        table = sheet.ListObjects('StrataEnrolments')
        assert [table.ListColumns(i).Name for i in range(1, 20)] == HEADERS
        table.Unlist()
        sheet.Range('AJ6:BB5005').ClearContents()
        for name, refers in [('StrataEnrolmentSourceIDs', '=StrataEnrolments!$CA$6#'),
                             ('StrataEnrolmentRows', '=StrataEnrolments!$AJ$6#'),
                             ('StrataEnrolmentHeaders', '=StrataEnrolments!$AJ$5:$BB$5')]:
            assert name not in old_names, 'Existing name conflict: ' + name
            book.Names.Add(name, refers)
        for col, name in enumerate(NAMES, 1):
            assert name not in old_names, 'Existing name conflict: ' + name
            book.Names.Add(name, f'=INDEX(StrataEnrolmentRows,0,{col})')
        sheet.Range('AJ6').Formula2 = (
            '=LET(lastRow,IFERROR(XMATCH(TRUE,StrataEnrolmentSourceIDs<>"",0,-1),1),'
            'ids,TAKE(StrataEnrolmentSourceIDs,lastRow),source,TAKE(SharePoint_Paste,lastRow),'
            'status,INDEX(source,,6),fields,DROP(source,,1),'
            'HSTACK(ids,IF((ids<>"")*SEQUENCE(1,COLUMNS(fields),1,0),fields,""),'
            'IF(status="P",ids,""),IF(status="R",ids,""),IF(ids="","","")))')
        for (s, a), formula in original_refs.items():
            book.Worksheets(s).Range(a).Formula2 = rewrite(formula)
        for name, formula in original_name_refs.items():
            book.Names(name).RefersTo = rewrite(formula)
        print('Calculating named spill pilot', flush=True)
        app.CalculateFull()
        compare(snapshot(True), baseline['original'], 'original')
        for name, rows in fixtures.items():
            change_input(rows)
            compare(snapshot(True), baseline[name], name)
            print('PASS named spill case:', name, flush=True)
        restore()
        assert snapshot(True) == baseline['original']
        for name in NAMES:
            assert book.Names(name).RefersToRange.Columns.Count == 1
        report['after_seconds'] = benchmark(app, sheet, original_input)
        start = time.perf_counter()
        app.CalculateFull()
        report['after_full_calculation_seconds'] = time.perf_counter() - start
        print('Pilot recalculation:', report['after_seconds'], flush=True)
        # Allow only small timing noise, not a material responsiveness trade-off.
        before = statistics.median(report['before_seconds']['paste_and_calculate'])
        after = statistics.median(report['after_seconds']['paste_and_calculate'])
        report['responsiveness_verified'] = (after <= before * 1.05 and
            report['after_full_calculation_seconds'] <= report['before_full_calculation_seconds'] * 1.05)
        print('Full calculation baseline/pilot:', report['before_full_calculation_seconds'],
              report['after_full_calculation_seconds'], flush=True)
        assert snapshot(True) == baseline['original'], 'Benchmark did not restore original outputs'
        sheet.Activate()
        sheet.Range('AJ5:BB18').CopyPicture(1, 2)
        image = ImageGrab.grabclipboard()
        if image is not None:
            image.save(report_path.parent / 'strata-after.png')
        assert [sh.Name for sh in book.Worksheets].count('StrataEnrolments') == 1
        assert sheet.ListObjects('SharePoint_Paste').DataBodyRange.Value2 == original_input
        book.Worksheets(original_active_sheet).Activate()
        app.Calculation = -4105
        book.Save()
        report['first_save_bytes'] = copy.stat().st_size
        book.Close(False)
        book = None
        print('Reopening pilot for normal-save size check', flush=True)
        book = app.Workbooks.Open(str(copy), UpdateLinks=0, ReadOnly=False)
        app.Calculate()
        sheet = book.Worksheets('StrataEnrolments')
        assert snapshot(True) == baseline['original'], 'Reopen outputs changed'
        book.Save()
        report['second_save_bytes'] = copy.stat().st_size
        report['verified_cases'] = ['original', *fixtures]
        report['external_reference_cells'] = len(targets)
        report['accuracy_verified'] = True
        report['verified'] = report['responsiveness_verified']
        report_path.write_text(json.dumps(report, indent=2), encoding='utf8')
        print('Pilot report:', json.dumps(report), flush=True)
    finally:
        if book is not None:
            book.Close(False)
        app.Quit()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workbook', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--recheck-saved', action='store_true')
    args = parser.parse_args()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    if args.recheck_saved:
        recheck_saved(args.report)
    else:
        run(args.workbook, args.report)
