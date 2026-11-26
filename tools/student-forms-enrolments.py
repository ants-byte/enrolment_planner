"""Scan synced Student Forms and optionally update the enrolment workbook.

Requires Python packages olefile, pypdf and pywin32, and desktop Excel.
Run with --apply to save; the default only writes a JSON review report.
"""
import argparse
from collections import defaultdict
import hashlib
from html import unescape
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

EMAIL_PDF = re.compile(r"^(?:re|fw|fwd|reply|forward)(?=[\s_.:\-\[])", re.I)
EXCLUDED = re.compile(r"reduced[\s_-]*study[\s_-]*load|study[\s_-]*overload|\bRSL\b|\bCoE\b|transcript|passport|identity|birth[\s_-]*certificate", re.I)
MESSAGE_EXTENSIONS = {'.msg', '.pst', '.ost', '.tmp', '.dat', '.nk2', '.srs', '.asd', '.eml'}
DOCUMENT_EXTENSIONS = {'.pdf', '.docx', '.doc', '.rtf', '.txt'}
WITHDRAWAL = re.compile(r'\bwithdrawal\b', re.I)
ADD_DOCUMENT = re.compile(r'(?<![a-z])add(?![a-z])', re.I)
COLUMN = 'SharePoint subject references'


def normal_name(value):
    text = unicodedata.normalize('NFKD', str(value or ''))
    return tuple(sorted(re.findall(r'[a-z]+', text.encode('ascii', 'ignore').decode().lower())))


def message_text(path):
    import olefile
    if not olefile.isOleFile(str(path)):
        raise ValueError('Not an Outlook MSG compound file; archive/metadata formats require a separate reader')
    with olefile.OleFileIO(str(path)) as ole:
        parts = []
        for prop in ['0037', '1000']:
            for suffix, encoding in [('001F', 'utf-16-le'), ('001E', 'cp1252')]:
                stream = '__substg1.0_' + prop + suffix
                if ole.exists(stream):
                    parts.append(ole.openstream(stream).read().decode(encoding, errors='replace'))
                    break
        if not parts or len(parts) < 2:
            raise ValueError('MSG has no readable plain-text body; review HTML/RTF-only message manually')
        return '\n'.join(parts)


def is_add_document(path, identity):
    # Ignore an Add surname when the filename contains the student's full name.
    stem = path.stem
    names = [word for word in normal_name(identity) if word not in {'done', 'complete', 'completed'}]
    if len(names) >= 2 and all(re.search(r'(?<![a-z])' + re.escape(word) + r'(?![a-z])', stem, re.I) for word in names):
        for word in names:
            stem = re.sub(r'(?<![a-z])' + re.escape(word) + r'(?![a-z])', ' ', stem, count=1, flags=re.I)
    return bool(ADD_DOCUMENT.search(stem))


def document_text(path):
    if path.suffix.lower() == '.docx':
        with zipfile.ZipFile(path) as archive:
            root = ET.fromstring(archive.read('word/document.xml'))
            return ' '.join(node.text or '' for node in root.iter() if node.tag.endswith('}t'))
    if path.suffix.lower() == '.txt':
        data = path.read_bytes()
        return data.decode('utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig', errors='replace')
    import win32com.client
    app = win32com.client.DispatchEx('Word.Application')
    app.Visible = False
    app.DisplayAlerts = 0
    app.AutomationSecurity = 3
    doc = None
    try:
        doc = app.Documents.Open(str(path), ReadOnly=True, AddToRecentFiles=False, Visible=False)
        return doc.Content.Text
    finally:
        if doc is not None:
            doc.Close(False)
        app.Quit()


def scan(folder, running):
    from email import policy
    from email.parser import BytesParser
    from pypdf import PdfReader
    entries, warnings = [], []
    for path in sorted(folder.rglob('*')):
        if not path.is_file() or EXCLUDED.search(path.stem):
            continue
        ext = path.suffix.lower()
        if ext not in MESSAGE_EXTENSIONS | DOCUMENT_EXTENSIONS:
            continue
        try:
            ancestors = list(reversed(path.relative_to(folder).parts[:-1]))
            identity = next((part for part in ancestors if re.match(r'^\d{7}(?:\D|$)', part)), ancestors[0] if ancestors else '')
            student_id = re.match(r'^(\d{7})(?:\D|$)', identity)
            is_add = is_add_document(path, identity)
            is_email = ext in MESSAGE_EXTENSIONS
            if ext == '.pdf':
                text = '\n'.join(page.extract_text() or '' for page in PdfReader(path).pages)
                header = text[:2000]
                is_email = bool(EMAIL_PDF.match(path.name)) or all(re.search(r'\b' + field + r'\s*:', header, re.I) for field in ['From', 'To', 'Subject'])
            elif ext == '.eml':
                message = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
                body = message.get_body(preferencelist=('plain', 'html'))
                text = str(message.get('Subject', '')) + '\n' + (body.get_content() if body else '')
            elif ext in MESSAGE_EXTENSIONS:
                text = message_text(path)
            else:
                text = document_text(path)
            text = unescape(re.sub(r'<[^>]+>', ' ', text))
            # Routine declarations define W (Withdrawal); that is not a request.
            withdrawal_text = re.sub(r'\bW\s*\(\s*Withdrawal\s*\)', '', text, flags=re.I)
            is_withdrawal = bool(WITHDRAWAL.search(path.stem) or WITHDRAWAL.search(withdrawal_text))
            if not (is_email or is_add or is_withdrawal):
                continue
            if not text.strip() and (is_add or is_withdrawal):
                raise ValueError('No readable document text; review this enrolment change manually')
            codes = sorted(set(re.findall(r'\bBIT\s*\d{3}\b', text.upper())))
            codes = sorted(set(re.sub(r'\s+', '', code) for code in codes) & set(running))
            if not codes:
                continue
            entries.append({'student_id': student_id[1] if student_id else '', 'folder_name': identity,
                            'subjects': codes, 'file': str(path),
                            'action': 'withdrawal' if is_withdrawal else 'add' if is_add else 'enrolment'})
        except Exception as exc:
            warnings.append({'file': str(path), 'error': str(exc)})
    student_key = lambda entry: entry['student_id'] or 'name:' + ' '.join(normal_name(entry['folder_name']))
    withdrawals = defaultdict(set)
    for entry in entries:
        if entry['action'] == 'withdrawal':
            withdrawals[student_key(entry)].update(entry['subjects'])
    for entry in entries:
        entry['referenced_subjects'] = entry['subjects']
        entry['withdrawn_subjects'] = sorted(withdrawals[student_key(entry)] & set(entry['subjects']))
        entry['subjects'] = sorted(set(entry['subjects']) - withdrawals[student_key(entry)])
    return entries, warnings


def update(workbook, entries, running, report, live=False):
    import win32com.client
    if len(running) != 4:
        raise RuntimeError('The current Stats subject block has four rows; review its layout for another semester')
    lock = workbook.with_name('~$' + workbook.name)
    if lock.exists() and not live:
        raise RuntimeError('Save and close the destination workbook in Excel before running --apply')
    output = Path(tempfile.mkdtemp(prefix='student-forms-'))
    copy = output / workbook.name
    if live:
        book = win32com.client.GetObject(str(workbook))
        app = book.Application
        if Path(book.FullName) != workbook.resolve() or book.ReadOnly:
            raise RuntimeError('The open destination workbook is not writable')
        book.SaveCopyAs(str(output / ('before-' + workbook.name)))
    else:
        original_hash = hashlib.sha256(workbook.read_bytes()).digest()
        shutil.copy2(workbook, copy)
        app = win32com.client.DispatchEx('Excel.Application')
        app.Visible = False
        app.DisplayAlerts = False
        app.AskToUpdateLinks = False
        app.AutomationSecurity = 3
        book = None
    try:
        if not live:
            seed = app.Workbooks.Add()
            calculation = app.Calculation
            app.Calculation = -4135
            print('Opening temporary workbook', flush=True)
            book = app.Workbooks.Open(str(copy), UpdateLinks=0, ReadOnly=False)
            seed.Close(False)
        else:
            calculation = app.Calculation
        app.Calculation = -4135  # xlCalculationManual: calculate once after the batch.
        print('Updating Triage and Stats', flush=True)
        triage = book.Worksheets('Triage')
        table = triage.ListObjects('Day')
        headers = {str(table.ListColumns(i).Name): i for i in range(1, table.ListColumns.Count + 1)}
        if COLUMN not in headers:
            if headers.get('On SharePoint') != 24 or headers.get('New Domestic on Strata') != 25:
                raise RuntimeError('Expected columns X/Y have changed; review the insertion position')
            triage.Columns(25).Insert()
            table.ListColumns(25).Name = COLUMN
        headers = {str(table.ListColumns(i).Name): i for i in range(1, table.ListColumns.Count + 1)}
        rows = table.DataBodyRange.Value2
        by_id, by_name = defaultdict(list), defaultdict(list)
        for i, row in enumerate(rows):
            value = str(row[headers.get('Student ID as String', headers['Student ID']) - 1] or '').removesuffix('.0').strip().lstrip('sS')
            if re.fullmatch(r'\d{7}', value):
                by_id[value].append(i)
            name = normal_name(str(row[headers['Given Names'] - 1] or '') + ' ' + str(row[headers['Family Names'] - 1] or ''))
            if name:
                by_name[name].append(i)
        matched_students, unmatched = {}, []
        for entry in entries:
            matches = by_id.get(entry['student_id'], []) if entry['student_id'] else by_name.get(normal_name(entry['folder_name']), [])
            if entry['student_id'] and matches:
                # Repeated contact rows describe one student: populate only the first.
                matches = matches[:1]
            if len(matches) != 1:
                unmatched.append(entry)
                continue
            row = matches[0]
            matched_students.setdefault(str(row), {'student_id': entry['student_id'], 'folder_name': entry['folder_name']})
        triage.Columns(headers[COLUMN]).ColumnWidth = 27
        table.ListColumns(COLUMN).DataBodyRange.WrapText = True
        form_ids = 'SharePoint[StudentNum Extracted as String]'
        missing = f'({form_ids}<>"")*(COUNTIF(Day[Student ID as String],{form_ids})=0)'
        triage.Range('G3').Formula2 = (
            f'=IF(SUMPRODUCT({missing})=0,"","Student Forms missing in Triage: "&'
            f'TEXTJOIN(", ",TRUE,UNIQUE(FILTER({form_ids},{missing}))))')
        triage.Range('G3').WrapText = False
        alert_range = triage.Range('G3:K3')
        alert_rule = next((rule for rule in alert_range.FormatConditions
                           if rule.Type == 2 and rule.Formula1 == '=$G$3<>""'), None)
        if alert_rule is None:
            alert_rule = alert_range.FormatConditions.Add(2, 0, '=$G$3<>""')
        alert_rule.ModifyAppliesToRange(alert_range)
        alert_rule.Font.Bold = True
        alert_rule.Font.Color = 16777215
        alert_rule.Interior.Color = 197 + 90 * 256 + 17 * 65536  # dark orange #C55A11
        alert_rule.SetFirstPriority()
        stats = book.Worksheets('Stats')
        id_headers = [i for i, value in enumerate(stats.Range('DY1:DY30').Value2, 1)
                      if value[0] == 'SharePoint IDs']
        if len(id_headers) != 1:
            raise RuntimeError('Could not locate the Stats SharePoint ID list')
        id_list = stats.Range(f'DY{id_headers[0] + 1}')
        id_formula = str(id_list.Formula2)
        for reference in ('SharePoint[[#This Row],[StudentNum Extracted as String]]',
                          'SharePoint[@[StudentNum Extracted as String]]'):
            id_formula = id_formula.replace(reference, 'SharePoint[StudentNum Extracted as String]')
        if 'SharePoint[StudentNum Extracted as String]' not in id_formula:
            raise RuntimeError('Unexpected Stats SharePoint ID formula')
        id_list.Formula2 = id_formula
        for row, value in enumerate(stats.Range('B10:B18').Value2, 10):
            if value[0] == 'At SharePoint':
                stats.Cells(row, 2).Value2 = 'Forms awaiting Strata'
        # Keep all scan matches as auditable inputs, including students not in Triage.
        references = {}
        for entry in entries:
            key = entry['student_id'] or 'name:' + ' '.join(normal_name(entry['folder_name']))
            if not entry['student_id']:
                matches = by_name.get(normal_name(entry['folder_name']), [])
                if len(matches) == 1:
                    matched = rows[matches[0]]
                    name = ' '.join((str(matched[headers['Given Names'] - 1] or '') + ' ' + str(matched[headers['Family Names'] - 1] or '')).split())
                    key = str(matched[headers.get('Student ID as String', headers['Student ID']) - 1] or 'name:' + name).removesuffix('.0').lstrip('sS')
            item = references.setdefault(key, {'folder': entry['folder_name'], 'subjects': set()})
            item['subjects'].update(entry['subjects'])
        source = next((item for item in stats.ListObjects if item.Name == 'StudentFormsReferences'), None)
        data = [('Student key', 'Folder', 'Subjects')] + [
            (key, value['folder'], ' '.join(sorted(value['subjects']))) for key, value in sorted(references.items())]
        if source is None:
            col = stats.UsedRange.Column + stats.UsedRange.Columns.Count + 1
            target = stats.Range(stats.Cells(1, col), stats.Cells(max(2, len(data)), col + 2))
            stats.Range(stats.Cells(2, col), stats.Cells(max(2, len(data)), col)).NumberFormat = '@'
            target.Value2 = tuple(data if len(data) > 1 else data + [('', '', '')])
            source = stats.ListObjects.Add(1, target, None, 1)
            source.Name = 'StudentFormsReferences'
        else:
            col = source.Range.Column
            row = source.Range.Row
            if source.DataBodyRange is not None:
                source.DataBodyRange.ClearContents()
            source.Resize(stats.Range(stats.Cells(row, col), stats.Cells(row + max(2, len(data)) - 1, col + 2)))
            source.ListColumns(1).DataBodyRange.NumberFormat = '@'
            source.DataBodyRange.Value2 = tuple(data[1:] or [('', '', '')])
        for i, name in enumerate(data[0], 1):
            source.ListColumns(i).Name = name
        print('Scan source: ' + str(source.Name) + ' ' + str(source.HeaderRowRange.Value2), flush=True)
        source.Range.Columns(1).ColumnWidth = 18
        source.Range.Columns(2).ColumnWidth = 45
        source.Range.Columns(3).ColumnWidth = 32
        student_id = '[@[Student ID as String]]'
        student_name = 'TRIM([@[Given Names]]&" "&[@[Family Names]])'
        table.ListColumns(COLUMN).DataBodyRange.Formula2 = (
            f'=IF(AND({student_id}="",{student_name}=""),"",'
            f'XLOOKUP(IF({student_id}<>"",{student_id},"name:"&{student_name}),'
            'IFERROR(TEXT(--StudentFormsReferences[Student key],"0000000"),StudentFormsReferences[Student key]&""),'
            'StudentFormsReferences[Subjects]&"",""))')
        title_rows = [r for r in range(18, 30) if str(stats.Cells(r, 2).Value2).strip().lower() in ('strata subject enrolments', 'subject enrolment', 'subject enrolments')]
        if len(title_rows) != 1:
            raise RuntimeError('Could not uniquely locate the subject enrolment stats block')
        title = title_rows[0]
        header, first, last = title + 1, title + 2, title + 1 + len(running)
        if str(stats.Cells(title, 2).Value2).strip().lower() == 'strata subject enrolments':
            stats.Cells(title, 2).Value2 = 'Subject Enrolment'
        stats_headers = {str(value or '').strip().lower(): col
                         for col, value in enumerate(stats.Range(f'B{header}:J{header}').Value2[0], 2)}
        if not {'subject', 'strata', 'sharepoint', 'combined'} <= stats_headers.keys():
            raise RuntimeError('The subject count headers were not found')
        code_col, strata_col, forms_col, combined_col = [stats_headers[key] for key in ('subject', 'strata', 'sharepoint', 'combined')]
        names = {str(item.Name).split('!')[-1].lower() for item in book.Names}
        if {'strataenrolmentstudentids', 'strataenrolmentsubjectcodes'} <= names:
            ids_ref, subjects_ref = 'StrataEnrolmentStudentIDs', 'StrataEnrolmentSubjectCodes'
        else:
            ids_ref, subjects_ref = 'StrataEnrolments[Student ID]', 'StrataEnrolments[Module/UoC ID]'
        stats.Cells(first, code_col).ClearContents()
        for r, code in enumerate(running, first):
            code_ref = f'{chr(64 + code_col)}{r}'
            stats.Cells(r, code_col).Value2 = code
            stats.Cells(r, strata_col).Formula2 = f'=IFERROR(ROWS(UNIQUE(FILTER({ids_ref},({subjects_ref}={code_ref})*({ids_ref}<>"")))),0)'
            stats.Cells(r, forms_col).Formula2 = f'=SUMPRODUCT(--ISNUMBER(SEARCH({code_ref},StudentFormsReferences[Subjects])),--(COUNTIFS({ids_ref},StudentFormsReferences[Student key],{subjects_ref},{code_ref})=0))'
            stats.Cells(r, combined_col).Formula = f'={chr(64 + strata_col)}{r}+{chr(64 + forms_col)}{r}'
        for col in (strata_col, forms_col, combined_col):
            stats.Range(stats.Cells(first, col), stats.Cells(last, col)).NumberFormat = '0'
        print('Calculating subject counts', flush=True)
        book.ForceFullCalculation = False
        app.CalculateFull()
        stage_rows = {value[0]: row for row, value in enumerate(stats.Range('B10:B18').Value2, 10)}
        stages = [stats.Cells(stage_rows[label], 3).Value2 for label in
                  ('In Strata', 'Forms awaiting Strata', 'In discussion', 'Total turned up')]
        if any(not isinstance(value, (int, float)) for value in stages) or sum(stages[:3]) != stages[3]:
            raise RuntimeError('Stats stage counts do not reconcile with the total student count')
        if not isinstance(triage.Range('G3').Value2, (str, type(None))):
            raise RuntimeError('Triage G3 alert calculation failed')
        subject_counts = [tuple(stats.Cells(r, col).Value2 for col in (code_col, strata_col, forms_col, combined_col))
                          for r in range(first, last + 1)]
        report['summary'] = {'completed': stats.Range('B6').Value2, 'discussion': stats.Range('B7').Value2,
                             'subject_counts': subject_counts,
                             'triage_alert': triage.Range('G3').Value2}
        report['matched_students'] = list(matched_students.values())
        report['unmatched'] = unmatched
        report['backup'] = str(output / ('before-' + workbook.name))
        for row in subject_counts:
            if any(not isinstance(v, (int, float)) or v < 0 for v in row[1:]):
                raise RuntimeError('Subject count calculation failed: ' + str(row))
        app.Calculation = calculation
        print('Saving verified workbook', flush=True)
        book.Save()
        if live:
            return
        book.Close(False)
        book = None
        if lock.exists() or hashlib.sha256(workbook.read_bytes()).digest() != original_hash:
            raise RuntimeError('The source workbook opened or changed during preparation; source was not replaced')
        shutil.copy2(workbook, output / ('before-' + workbook.name))
        staged = workbook.with_name('.student-forms-update.xlsx')
        try:
            shutil.copy2(copy, staged)
            if lock.exists() or hashlib.sha256(workbook.read_bytes()).digest() != original_hash:
                raise RuntimeError('The source workbook changed before replacement; nothing was saved')
            os.replace(staged, workbook)
        finally:
            staged.unlink(missing_ok=True)
    finally:
        if 'calculation' in locals() and book is not None:
            app.Calculation = calculation
        if book is not None and not live:
            book.Close(False)
        if not live:
            app.Quit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workbook', type=Path)
    parser.add_argument('--forms', type=Path)
    parser.add_argument('--subjects', nargs='+', help='Override the running subjects from semester-config.json')
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--live', action='store_true', help='Update the workbook already open in desktop Excel')
    args = parser.parse_args()
    if not args.subjects:
        config = json.loads((Path(__file__).resolve().parent.parent / 'semester-config.json').read_text(encoding='utf-8-sig'))
        args.subjects = sorted(config['timetable'])
    folder = args.forms or args.workbook.parent.parent / 'Student Forms'
    if not folder.is_dir():
        parser.error('Student Forms folder does not exist')
    entries, warnings = scan(folder, args.subjects)
    report = {'workbook': str(args.workbook), 'forms': str(folder), 'running_subjects': args.subjects,
              'matches': entries, 'warnings': warnings,
              'meaning': 'Distinct student/subject references in saved emails and Add documents, less Withdrawal documents. Withdrawals take precedence over Add documents and duplicate emails; references do not prove enrolment approval.'}
    students = defaultdict(set)
    for entry in entries:
        students[entry['student_id'] or 'name:' + ' '.join(normal_name(entry['folder_name']))].update(entry['subjects'])
    report['student_subjects'] = {student: sorted(codes) for student, codes in students.items()}
    report['sharepoint_subject_counts'] = {code: sum(code in codes for codes in students.values()) for code in args.subjects}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    if args.apply:
        if warnings:
            raise RuntimeError('Some candidate files could not be read. Run without --apply and review the report first.')
        try:
            update(args.workbook, entries, args.subjects, report, live=args.live)
        except Exception as exc:
            report['error'] = str(exc)
            args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
            raise
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({key: report[key] for key in ['summary', 'backup', 'warnings', 'unmatched'] if key in report}, indent=2, ensure_ascii=True))
    print(f'Review report: {args.report}; matching files: {len(entries)}')


if __name__ == '__main__':
    main()
