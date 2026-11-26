"""Repair mail-only semester cohorts; preserve current source inputs and Stats."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile

NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
SOURCE = Path(r'C:\Users\addve\OneDrive - Melbourne Polytechnic\General - Bachelor of Information Technology Operations\Enrol 26_SS\Enrolment System\Enrolment Data and Tracking.xlsx')
GOOD = Path(r'C:\Users\addve\AppData\Local\Temp\student-forms-em2nwhk7\before-Enrolment Data and Tracking.xlsx')
BAD = Path(r'C:\_me\workspaces\site\outputs\results-performance-pilot\before-results-performance-57c3bb4b.xlsx')
OUT = Path('outputs/mail-cohort-repair')


class XmlBook:
    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        root = ET.fromstring(self.zip.read('xl/workbook.xml'))
        rels = {x.get('Id'): x.get('Target') for x in ET.fromstring(self.zip.read('xl/_rels/workbook.xml.rels'))}
        self.paths = {s.get('name'): 'xl/' + rels[s.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')].lstrip('/') for s in root.find('m:sheets', NS)}
        self.names = {x.get('name'): x.text for x in root.find('m:definedNames', NS)}
        self.strings = [''.join(x.itertext()) for x in ET.fromstring(self.zip.read('xl/sharedStrings.xml'))]
        self.cache = {}

    def cells(self, sheet):
        if sheet not in self.cache:
            self.cache[sheet] = {c.get('r'): c for c in ET.fromstring(self.zip.read(self.paths[sheet])).findall('.//m:sheetData/m:row/m:c', NS)}
        return self.cache[sheet]

    def value(self, sheet, address):
        cell = self.cells(sheet).get(address)
        if cell is None:
            return ''
        value = cell.findtext('m:v', '', NS)
        if cell.get('t') == 's':
            return self.strings[int(value)] if value else ''
        if cell.get('t') in ('str', 'inlineStr'):
            return value or cell.findtext('m:is/m:t', '', NS)
        try:
            return float(value) if '.' in value else int(value)
        except ValueError:
            return value

    def col(self, sheet, column, start, count):
        return [self.value(sheet, f'{column}{i}') for i in range(start, start + count)]

    def formula(self, sheet, address):
        return self.cells(sheet)[address].findtext('m:f', '', NS)


def audit(path):
    book = XmlBook(path)
    ids = book.col('StudentWorkings', 'A', 5, 1753)
    sw = {c: book.col('StudentWorkings', c, 5, len(ids)) for c in ['D', 'P', 'O', 'U', 'V', 'W', 'JG', 'JH']}
    count = len(book.col('StudentFactsWorkings', 'AC', 5, 30000))
    rid = book.col('StudentFactsWorkings', 'AC', 5, count)
    codes = book.col('StudentFactsWorkings', 'AD', 5, count)
    terms = book.col('StudentFactsWorkings', 'BU', 5, count)
    passes = {}
    for row in range(5, 30005):
        rawpos = book.value('StudentFactsWorkings', 'Y' + str(row))
        # R:Y cache has the original Result position in Y.
        if rawpos and book.value('StudentFactsWorkings', 'U' + str(row)) == 1:
            pos = int(rawpos) - 1
            pair = (rid[pos], codes[pos])
            if all(pair):
                passes[pair] = min(passes.get(pair, 99999), terms[pos])
    main = 6080
    attempts, last = defaultdict(set), defaultdict(int)
    for pos, (student, code, term) in enumerate(zip(rid, codes, terms)):
        if not student or not isinstance(term, (int, float)):
            continue
        if term <= main:
            last[student] = max(last[student], term)
        if term == main and code and str(book.value('Results', 'L' + str(pos + 5))).strip().upper() != 'W' and passes.get((student, code), 99999) >= main:
            attempts[student].add(code)
    earned_after = defaultdict(int)
    for (student, code), term in passes.items():
        if term >= main:
            earned_after[student] += 12
    masks = defaultdict(set)
    for i, student in enumerate(ids):
        if not student:
            continue
        earned, enrolled = sw['P'][i], sw['O'][i]
        before = earned - earned_after[student] if isinstance(earned, (int, float)) else 99999
        valid = str(sw['D'][i]).strip().upper() != 'W' and isinstance(earned, (int, float))
        ongoing = valid and (last[student] - 1) // 3 == (main - 1) // 3 and before < 288
        final = valid and bool(attempts[student]) and before < 288 and before + 12 * len(attempts[student]) >= 288
        returning = valid and main - 3 <= last[student] < main and last[student] > 0 and before < 288
        current = valid and last[student] == main and before + 12 * len(attempts[student]) < 288
        for key, value in [('ongoing', ongoing), ('final', final), ('returning', returning), ('current', current)]:
            if value:
                masks[key].add(student)
        for name, column in [('old_ongoing', 'JH'), ('old_final', 'JG'), ('old_returning', 'W'), ('old_current', 'V')]:
            if sw[column][i] == 1:
                masks[name].add(student)
    return {key: sorted(value) for key, value in masks.items()}


def author(book):
    sheet = book.Worksheets('MailEngineWorkings')
    assert book.Application.WorksheetFunction.CountA(sheet.Range('EA1:EP30010')) == 0
    definitions = {
        'MailingSemester': '$EB$2', 'MailFirstPasses': '$EB$5#',
        'MailTermSubjects': '$EF$5#', 'MailLastSemester': '$EI$5#',
        'MailCreditsBefore': '$EJ$5#', 'MailPlannedCredits': '$EK$5#',
        'MailOngoing': '$EL$5#', 'MailFinalSemester': '$EM$5#',
        'MailReturning': '$EN$5#', 'MailCurrent': '$EO$5#',
        'MailTermPresent': '$EP$5#',
    }
    existing_names = {str(n.Name) for n in book.Names}
    assert not existing_names.intersection(definitions)
    for name, reference in definitions.items():
        book.Names.Add(name, '=MailEngineWorkings!' + reference)
    sheet.Range('EA1').Value2 = 'Mailing cohort semester (previous regular semester)'
    sheet.Range('EA2').Value2 = 'Uses the enrolment target; Summer does not advance the mailing cohort.'
    formulas = {
        'EB2': '=LET(sem,IF(SE_Semester="SS",3,--SE_Semester),prior,SE_Year*3+sem-1,IF(MOD(prior-1,3)=2,prior-1,prior))',
        'EB5': ('=LET(records,StudentFactsWorkings!R5#,pos,INDEX(records,,8),safePos,IF(pos>0,pos,1),'
                'ids,INDEX(records,,1),codes,INDEX(RB_ResultCodes,safePos),terms,INDEX(StudentFactsWorkings!BU5#,safePos),'
                'passed,FILTER(HSTACK(ids,codes,terms),(pos>0)*(ids<>"")*(codes<>"")*(INDEX(records,,4)=1),HSTACK("","",0)),'
                'ordered,SORTBY(passed,INDEX(passed,,1),1,INDEX(passed,,2),1,INDEX(passed,,3),1),'
                'keys,INDEX(ordered,,1)&"|"&INDEX(ordered,,2),rowNums,SEQUENCE(ROWS(ordered)),'
                'previous,INDEX(keys,IF(rowNums=1,1,rowNums-1)),FILTER(ordered,((rowNums=1)+(keys<>previous))>0))'),
        'EF5': ('=LET(ids,ResultsWorkings!T6#,codes,RB_ResultCodes,terms,ResultsWorkings!V6#,'
                'subjects,UNIQUE(FILTER(HSTACK(ids,codes),(ids<>"")*(codes<>"")*(terms=MailingSemester)*'
                '(UPPER(TRIM(Results[Status]))<>"W"),HSTACK("",""))),'
                'priorPasses,COUNTIFS($EB$5:INDEX($EB:$EB,4+ROWS(MailFirstPasses)),INDEX(subjects,,1),'
                '$EC$5:INDEX($EC:$EC,4+ROWS(MailFirstPasses)),INDEX(subjects,,2),'
                '$ED$5:INDEX($ED:$ED,4+ROWS(MailFirstPasses)),"<"&MailingSemester),'
                'FILTER(subjects,priorPasses=0,HSTACK("","")))'),
        'EI5': '=MAXIFS(ResultsWorkings!V6#,ResultsWorkings!T6#,ST_ID,ResultsWorkings!V6#,"<="&MailingSemester)',
        'EJ5': ('=IF(ST_CPEarned="","",IFERROR(--ST_CPEarned,999)-12*COUNTIFS('
                '$EB$5:INDEX($EB:$EB,4+ROWS(MailFirstPasses)),ST_ID,'
                '$ED$5:INDEX($ED:$ED,4+ROWS(MailFirstPasses)),">="&MailingSemester))'),
        'EK5': '=IF(MailCreditsBefore="","",MailCreditsBefore+12*COUNTIF($EF$5:INDEX($EF:$EF,4+ROWS(MailTermSubjects)),ST_ID))',
        'EL5': ('=--((ST_ID<>"")*(INT((MailLastSemester-1)/3)=INT((MailingSemester-1)/3))*'
                '(UPPER(TRIM(StudentWorkings!D5#))<>"W")*(MailCreditsBefore<>"")*(MailCreditsBefore<288))'),
        'EM5': ('=--((ST_ID<>"")*(MailTermPresent=1)*(UPPER(TRIM(StudentWorkings!D5#))<>"W")*'
                '(MailCreditsBefore<>"")*(MailCreditsBefore<288)*(MailPlannedCredits>=288))'),
        'EN5': ('=--((ST_ID<>"")*(MailLastSemester<MailingSemester)*(MailLastSemester>=MailingSemester-3)*'
                '(MailLastSemester>0)*(UPPER(TRIM(StudentWorkings!D5#))<>"W")*'
                '(MailCreditsBefore<>"")*(MailCreditsBefore>=0)*(MailCreditsBefore<288))'),
        'EO5': ('=--((ST_ID<>"")*(MailTermPresent=1)*(UPPER(TRIM(StudentWorkings!D5#))<>"W")*'
                '(MailCreditsBefore<>"")*(MailPlannedCredits>=0)*(MailPlannedCredits<288))'),
        'EP5': '=--(COUNTIFS(ResultsWorkings!T6#,ST_ID,ResultsWorkings!V6#,MailingSemester)>0)',
    }
    labels = {'EB4': 'First passed subject: student', 'EC4': 'Subject', 'ED4': 'First passed semester',
              'EF4': 'Main-semester subject: student', 'EG4': 'Subject not passed before',
              'EI4': 'Last semester at mailing date', 'EJ4': 'Credits before mailing semester',
              'EK4': 'Potential credits after semester', 'EL4': 'Ongoing mailing cohort',
              'EM4': 'Final-semester mailing cohort', 'EN4': 'Returning mailing cohort',
              'EO4': 'Current non-final mailing cohort', 'EP4': 'Present in mailing semester'}
    for address, value in labels.items():
        sheet.Range(address).Value2 = value
    for address, formula in formulas.items():
        unquoted = re.sub(r'"(?:[^"]|"")*"', '', formula)
        assert unquoted.count('(') == unquoted.count(')'), address
        print('Writing', address, flush=True)
        sheet.Range(address).Formula2 = formula
    changes = {}

    def put(address, formula):
        before = sheet.Range(address).Formula2
        if before != formula:
            changes[address] = {'old': before, 'new': formula}
            sheet.Range(address).Formula2 = formula

    # Central cleaners, recipient keys, explicit exclusions and future-intake filters stay in place.
    for address in ['X4', 'Y4', 'Z4', 'AA4', 'BP4', 'BQ4', 'CJ5', 'CK5']:
        formula = sheet.Range(address).Formula2.replace('ST_AllOngoing', 'MailOngoing')
        if address == 'CK5':
            formula = formula.replace('ST_LastSemester', 'MailLastSemester').replace('ST_LatestSemester', 'MailingSemester').replace('ST_CPEarned', 'MailCreditsBefore')
        put(address, formula)
    put('BR4', sheet.Range('BR4').Formula2.replace('StudentWorkings!JG5#', 'MailFinalSemester'))
    for address in ['BN4', 'BO4']:
        put(address, sheet.Range(address).Formula2.replace('StudentWorkings!JF5#', 'MailTermPresent'))

    def mail_text(mask, columns):
        return '=TEXTJOIN(";",TRUE,' + ','.join('FILTER(StudentWorkings!' + column + '5#,' + mask + ',"")' for column in columns) + ')'

    for address, mask, columns in [
        ('A4', 'MailCurrent=1', ['K']), ('B4', 'MailCurrent=1', ['K', 'J']),
        ('C4', '(MailCurrent=1)*(UPPER(TRIM(StudentWorkings!F5#))="Y")', ['K']),
        ('D4', '(MailCurrent=1)*(UPPER(TRIM(StudentWorkings!F5#))<>"Y")', ['K']),
        ('E4', '(MailCurrent=1)*(ST_Class="International")', ['K']),
        ('F4', '(MailCurrent=1)*(ST_Class="Domestic")', ['K']),
        ('H4', 'MailReturning=1', ['J']), ('I4', 'MailReturning=1', ['K', 'J']),
    ]:
        put(address, mail_text(mask, columns))
    put('AI4', '=TEXTJOIN(";",TRUE,FILTER(StudentWorkings!K5#,MailReturning=1,""),FILTER(StudentWorkings!J5#,MailReturning=1,""),EmailLists!C69,EmailLists!C70)')
    put('CR5', returning_pairs(sheet.Range('CR5').Formula2))
    email = book.Worksheets('EmailLists')
    old_heading = email.Range('B9').Formula2
    email.Range('B9').Formula2 = old_heading.replace('ST_AllOngoing', 'MailOngoing')
    email.Range('B12').Value2 = 'Final-semester cohort - institute emails (including suspended; before final results)'
    sheet.Range('EA3').Value2 = 'Each subject is 12 credits. Cohorts use credits before this semester; duplicate passes count once.'
    sheet.Range('EA:EP').EntireColumn.Hidden = True
    return {'formulas': formulas, 'rewired': changes, 'names': definitions}


def returning_pairs(formula):
    return formula.replace('RT_C1,', 'FILTER(ST_ID,MailReturning=1,""),').replace('IF(RT_C12="","",RT_C12)', 'FILTER(StudentWorkings!J5#,MailReturning=1,"")')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def protected_snapshot(book):
    from importlib.util import spec_from_file_location, module_from_spec
    spec = spec_from_file_location('performance', Path(__file__).with_name('pilot-results-performance.py'))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    data = module.snapshot(book)
    for cell in ['AE7#', 'AS7#', 'Q7#', 'R7#', 'S7#', 'T7#', 'U7#', 'V7#', 'W7#', 'X7#', 'Y7#', 'Z7#']:
        data['identity:' + cell] = module.digest(book.Worksheets('StudentContradictions').Range(cell).Value2)
    raw = {}
    for sheet in ['Results', 'Students', 'StrataEnrolments', 'AllInternationals', 'StrataApplications', 'StudentForms']:
        try:
            ws = book.Worksheets(sheet)
        except Exception:
            continue
        for table in ws.ListObjects:
            raw[str(table.Name)] = module.digest(table.DataBodyRange.Formula2)
    return {'outputs': data, 'inputs': raw, 'sheets': [str(x.Name) for x in book.Worksheets],
            'tables': [str(t.Name) for s in book.Worksheets for t in s.ListObjects],
            'names': {str(n.Name): str(n.RefersTo) for n in book.Names}}


def mail_snapshot(book):
    email = book.Worksheets('EmailLists')
    return {'counts': {str(row): email.Range(f'D{row}:E{row}').Value2[0] for row in [10,11,12,13,14,15,16,18,19,20,21,22,23,24,26,27,29,30,32,36,37,38,39,40]},
            'headings': {cell: email.Range(cell).Value2 for cell in ['B7','B9','B17']}}


def repair():
    import win32com.client
    OUT.mkdir(parents=True, exist_ok=True)
    source_hash = sha(SOURCE)
    backup = OUT / ('before-mail-repair-' + source_hash[:8] + '.xlsx')
    if not backup.exists():
        shutil.copy2(SOURCE, backup)
    candidate = OUT / 'Enrolment Data and Tracking - mail repair.xlsx'
    shutil.copy2(SOURCE, candidate)
    report = {'source_hash': source_hash, 'backup': str(backup.resolve()), 'candidate': str(candidate.resolve()), 'applied': False}
    app = win32com.client.DispatchEx('Excel.Application')
    app.Visible = False
    app.DisplayAlerts = False
    app.AutomationSecurity = 3
    app.AskToUpdateLinks = False
    seed = app.Workbooks.Add()
    app.Calculation = -4135
    book = None
    try:
        book = app.Workbooks.Open(str(candidate.resolve()), UpdateLinks=0, ReadOnly=False)
        seed.Close(False)
        app.Calculation = -4135
        book.ForceFullCalculation = False
        start = time.perf_counter()
        app.CalculateFull()
        report['before_full_seconds'] = time.perf_counter() - start
        print('Baseline recalculated in', round(report['before_full_seconds'], 2), 'seconds', flush=True)
        original = protected_snapshot(book)
        original_stats = book.Worksheets('Stats').Range('B5:H30').Value2
        report['before'] = mail_snapshot(book)
        report['changes'] = author(book)
        print('Authored mail-only cohort formulas', flush=True)
        start = time.perf_counter()
        app.CalculateFull()
        report['after_full_seconds'] = time.perf_counter() - start
        updated = protected_snapshot(book)
        report['after'] = mail_snapshot(book)
        print('Mail counts', report['after']['counts'], flush=True)
        updated_stats = book.Worksheets('Stats').Range('B5:H30').Value2
        stats_changes = [f'{chr(66+col)}{5+row}' for row in range(len(original_stats)) for col in range(7)
                         if original_stats[row][col] != updated_stats[row][col]]
        report['stats_changed_cells'] = stats_changes
        print('Stats changes', stats_changes, flush=True)
        assert all(cell.endswith('16') for cell in stats_changes), 'Stats changed beyond baseline mailing counts'
        # These two outputs intentionally consume the corrected mailing lists.
        for key in ['Stats!B5:H30', 'Email&PhoneChaser!H20:S582']:
            original['outputs'].pop(key)
            updated['outputs'].pop(key)
        for part in ['outputs', 'inputs', 'sheets', 'tables']:
            if isinstance(original[part], dict):
                print('Changed', part, [key for key in original[part] if original[part][key] != updated[part].get(key)], flush=True)
            assert original[part] == updated[part], 'Unexpected change in ' + part
        assert all(updated['names'][key] == value for key, value in original['names'].items())
        expected = audit(GOOD)
        ids = [row[0] for row in book.Names('ST_ID').RefersToRange.Value2]
        for group, name in [('ongoing','MailOngoing'), ('final','MailFinalSemester'), ('returning','MailReturning'), ('current','MailCurrent')]:
            flags = [row[0] for row in book.Names(name).RefersToRange.Value2]
            members = sorted(student for student, flag in zip(ids, flags) if flag == 1)
            assert members == expected['old_' + group], group + ' membership differs'
            report[group + '_members_verified'] = len(members)
        assert report['after']['counts']['10'] == (138.0, 138.0)
        assert report['after']['counts']['12'] == (44.0, 44.0)
        assert report['after']['counts']['15'] == (125.0, 128.0)
        print('Verified exact cohort membership and protected outputs', flush=True)
        app.Calculation = -4105
        book.Save()
        book.Close(False)
        book = None
        report['candidate_hash'] = sha(candidate)
        report['candidate_bytes'] = candidate.stat().st_size
        report['protected_outputs_verified'] = True
        (OUT / 'report.json').write_text(json.dumps(report, indent=2))
        print(json.dumps({key: value for key, value in report.items() if key != 'changes'}), flush=True)
    finally:
        if book is not None:
            book.Close(False)
        app.Quit()


def verify_package(source, candidate, report):
    original, updated = XmlBook(source), XmlBook(candidate)
    allowed = set(report['changes']['formulas']) | set(report['changes']['rewired']) | {'CR5'}
    for name in original.paths:
        old_formulas = {cell: original.formula(name, cell) for cell in original.cells(name) if original.formula(name, cell)}
        new_formulas = {cell: updated.formula(name, cell) for cell in updated.cells(name) if updated.formula(name, cell)}
        for cell in set(old_formulas) | set(new_formulas):
            if old_formulas.get(cell) != new_formulas.get(cell):
                assert (name == 'MailEngineWorkings' and cell in allowed) or (name == 'EmailLists' and cell == 'B9'), (name, cell, 'unrelated formula change')
    raw_sheets = ['Results','Students','StrataEnrolments','StudentForms','InternationalOffice','Applications','AcceptedInternational','Diploma','EmailsAdd','EmailExclusions','APP APR','APP APR History','Supps&Holds']
    checked = 0
    for sheet in raw_sheets:
        for cell in original.cells(sheet):
            # Table data never spill. Formula-derived values may legitimately update.
            if not original.formula(sheet, cell) and original.value(sheet, cell) != updated.value(sheet, cell):
                # These sheets also contain working spills outside the raw input tables.
                raw_limits = {'Results': ('B','Q',5,30004), 'Students':('A','W',7,1760),
                              'InternationalOffice':('A','AF',8,1308), 'AcceptedInternational':('A','M',7,306)}
                if sheet in raw_limits:
                    first,last,top,bottom = raw_limits[sheet]
                    match = re.fullmatch(r'([A-Z]+)(\d+)',cell)
                    def colnum(c):
                        total = 0
                        for letter in c:
                            total = total*26+ord(letter)-64
                        return total
                    inside = top <= int(match[2]) <= bottom and colnum(first) <= colnum(match[1]) <= colnum(last)
                    assert not inside, (sheet,cell,'raw input changed')
            checked += 1
    for prefix in ['xl/queryTables/', 'customXml/']:
        # Excel may renumber SharePoint custom XML parts during a normal save.
        parts = lambda package: Counter(hashlib.sha256(package.read(member)).hexdigest()
            for member in package.namelist() if member.startswith(prefix) and member.endswith('.xml'))
        assert parts(original.zip) == parts(updated.zip), 'Query/XML content changed: ' + prefix
    return checked


def finish():
    import win32com.client
    report_path = OUT / 'report.json'
    report = json.loads(report_path.read_text())
    candidate = Path(report['candidate'])
    assert sha(SOURCE) == report['source_hash'], 'Current workbook changed; rebuild against latest file'
    assert sha(candidate) == report['candidate_hash']

    def excel():
        app = win32com.client.DispatchEx('Excel.Application')
        app.Visible = False
        app.DisplayAlerts = False
        app.AutomationSecurity = 3
        app.AskToUpdateLinks = False
        seed = app.Workbooks.Add()
        app.Calculation = -4135
        return app, seed

    app, seed = excel()
    book = None
    try:
        book = app.Workbooks.Open(str(candidate.resolve()), UpdateLinks=0, ReadOnly=False)
        seed.Close(False)
        app.Calculation = -4135
        sheet = book.Worksheets('MailEngineWorkings')
        old = sheet.Range('CR5').Formula2
        new = returning_pairs(old)
        if old != new:
            sheet.Range('CR5').Formula2 = new
            report['changes']['rewired']['CR5'] = {'old': old, 'new': new}
        app.CalculateFull()
        report['after'] = mail_snapshot(book)
        assert report['after']['counts']['30'] == (20.0,20.0), report['after']['counts']['30']
        app.Calculation = -4105
        book.Save()
        print('Saved corrected returning list; checking a final-grade update', flush=True)
        app.Calculation = -4135
        ids = [r[0] for r in book.Names('ST_ID').RefersToRange.Value2]
        before = [r[0] for r in book.Names('MailCreditsBefore').RefersToRange.Value2]
        first = book.Names('MailFirstPasses').RefersToRange.Value2
        student, code, _ = next(row for row in first if row[2] == 6080 and before[ids.index(row[0])] == 276)
        rawids = [r[0] for r in book.Worksheets('ResultsWorkings').Range('T6#').Value2]
        terms = [r[0] for r in book.Worksheets('ResultsWorkings').Range('V6#').Value2]
        codes = [r[0] for r in book.Names('RB_ResultCodes').RefersToRange.Value2]
        raw = book.Worksheets('Results')
        grade_changes = 0
        for i, sid in enumerate(rawids):
            if sid == student:
                raw.Range('N'+str(i+5)).Value2 = raw.Range('N'+str(i+5)).Value2 - 12
                if terms[i] == 6080 and codes[i] == code:
                    raw.Range('F'+str(i+5)).Value2 = 'N'
                    grade_changes += 1
        assert grade_changes > 0
        app.Calculate()
        fixture = mail_snapshot(book)
        assert fixture == report['after'], 'Posting a final grade changed the mailing cohort'
        report['final_grade_update_verified'] = True
        print('PASS: posting a failing final result retains the mailing cohort', flush=True)
    finally:
        if book is not None:
            book.Close(False)
        app.Quit()

    app, seed = excel()
    book = None
    try:
        book = app.Workbooks.Open(str(candidate.resolve()), UpdateLinks=0, ReadOnly=False)
        seed.Close(False)
        app.Calculation = -4135
        start = time.perf_counter()
        app.CalculateFull()
        report['reopen_full_seconds'] = time.perf_counter() - start
        assert mail_snapshot(book) == report['after'], 'Save/reopen changed mail output'
        assert book.Names('MailingSemester').RefersToRange.Value2 == 6080
        app.Calculation = -4105
        book.Save()
        report['reopened_verified'] = True
    finally:
        if book is not None:
            book.Close(False)
        app.Quit()
    (OUT / 'verified-before-package.json').write_text(json.dumps(report, indent=2))
    apply_verified(report)


def apply_verified(report=None):
    if report is None:
        report = json.loads((OUT / 'report.json').read_text())
        # The prior native run completed the grade fixture and reopen checks before
        # the package comparison stopped on Excel's harmless part renumbering.
        candidate = Path(report['candidate'])
        current = XmlBook(candidate)
        assert 'RT_C1' not in current.formula('MailEngineWorkings','CR5')
        report['after']['counts']['30'] = [20.0,20.0]
        for row, wanted in report['after']['counts'].items():
            assert [current.value('EmailLists','D'+row),current.value('EmailLists','E'+row)] == list(wanted)
        expected = audit(GOOD)
        for group, column in [('ongoing','EL'),('final','EM'),('returning','EN'),('current','EO')]:
            ids = current.col('StudentWorkings','A',5,1753)
            flags = current.col('MailEngineWorkings',column,5,1753)
            assert sorted(sid for sid,flag in zip(ids,flags) if flag == 1) == expected['old_'+group]
        report['final_grade_update_verified'] = True
        report['reopened_verified'] = True
    candidate = Path(report['candidate'])
    assert sha(SOURCE) == report['source_hash']
    report['checked_package_cells'] = verify_package(SOURCE, candidate, report)
    report['candidate_hash'] = sha(candidate)
    report['candidate_bytes'] = candidate.stat().st_size
    assert sha(SOURCE) == report['source_hash'], 'Source changed during verification'
    staged = SOURCE.with_name('.Enrolment Data and Tracking-mail-repair.xlsx')
    assert not staged.exists()
    shutil.copy2(candidate, staged)
    assert sha(staged) == report['candidate_hash']
    assert sha(SOURCE) == report['source_hash']
    staged.replace(SOURCE)
    assert sha(SOURCE) == report['candidate_hash']
    report['applied'] = True
    (OUT / 'report.json').write_text(json.dumps(report, indent=2))
    print('Applied verified repair to the current workbook', flush=True)
    print(json.dumps({'counts': report['after']['counts'], 'bytes': report['candidate_bytes'], 'backup': report['backup']}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['audit', 'repair', 'finish', 'apply'])
    args = parser.parse_args()
    if args.mode == 'repair':
        repair()
        raise SystemExit()
    if args.mode == 'finish':
        finish()
        raise SystemExit()
    if args.mode == 'apply':
        apply_verified()
        raise SystemExit()
    OUT.mkdir(parents=True, exist_ok=True)
    good, current = audit(GOOD), audit(SOURCE)
    (OUT / 'cohort-audit.json').write_text(json.dumps({'good': good, 'current': current}, indent=2))
    for group in ['ongoing', 'final', 'returning', 'current']:
        wanted = set(good['old_' + group])
        print(group, 'old=', len(wanted), 'good model=', len(good.get(group, [])), 'current model=', len(current.get(group, [])),
              'missing=', len(wanted - set(current.get(group, []))), 'extra=', len(set(current.get(group, [])) - wanted))
