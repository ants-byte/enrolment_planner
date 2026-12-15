"""Preview or apply next-semester dates to the planner and enrolment correspondence.

Preview (does not modify sources):
  python tools/update-semester-dates.py --enrolment-system ".../Enrolment System"
Apply, supplying BIT orientation details when requested by the preview:
  python tools/update-semester-dates.py --enrolment-system ".../Enrolment System" \
    --orientation-date 2027-02-18 --orientation-start "11:00 am" \
    --orientation-end "1:00 pm" --orientation-room PF341 --enrolment-open 2027-01-20 \
    --timetable ".../new-timetable.tsv" --apply

Dates above are usage examples, not confirmed orientation arrangements.
Word must be installed for --apply. Site settings are written only to JSON;
JavaScript, CSS and site HTML are never rewritten. Document/PDF outputs are staged
before replacing sources; originals are backed up. Course schedules/fees are never inferred from
the academic calendar. AM/PM times come from semester-config.json.
Copies under workspaces only require that the selected enrolment folder exists.
Other copies must be inside Enrol YY_S1, Enrol YY_S2 or Enrol YY_SS as selected.
"""

import argparse
import csv
import datetime as dt
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import hashlib
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request
import uuid
import zipfile
from xml.sax.saxutils import escape

CALENDAR_URL = 'https://www.melbournepolytechnic.edu.au/students/academic-calendars/higher-education-calendar/'
MONTHS = 'January February March April May June July August September October November December'.split()
WEEKDAYS = 'Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split()
MONTH = '(?:' + '|'.join(MONTHS) + ')'
WEEKDAY = '(?:' + '|'.join(WEEKDAYS) + ')'
DATE = re.compile(rf'(?<![\d/])(?:{WEEKDAY},?\s+(?:the\s+)?)?(?:\d{{1,2}}\s*(?:st|nd|rd|th)?\s+{MONTH}\s*,?\s*20\d{{2}}|{MONTH}\s+\d{{1,2}},?\s+20\d{{2}}|\d{{1,2}}/\d{{1,2}}/(?:20)?\d{{2}}(?:,\s*{WEEKDAY})?)(?![\d/])', re.I)
LOCAL_DATE = re.compile(DATE.pattern + rf'|\b(?:{WEEKDAY},?\s+(?:the\s+)?)?\d{{1,2}}\s*(?:st|nd|rd|th)?\s+{MONTH}\b', re.I)
TIME = re.compile(r'\b(?:1[0-2]|[1-9])(?::[0-5]\d)?\s*[ap]m\b', re.I)
LABELS = {
    'census': r'census(?:\s+(?:day|date))?',
    'break': r'mid[ -]?semester\s+break',
    'exams': r'(?:exam(?:ination)?\s+period|final assessments\s*/?\s*exam(?:ination)?\s+period)',
    'results': r'release\s+of\s+results|results?\s+release(?:\s+date)?',
    'end': r'(?:semester|classes?|course)\s+end(?:\s+date)?|end\s+(?:of\s+)?classes|end\s+date',
    'start': r'start\s+date|semester\s+start(?:\s+date)?|classes?\s+(?:are\s+)?(?:begin|start|commence)\w*|(?:semester|which)\s+begins?|beginning|starts?\s+(?:this\s+)?Monday',
    'orientation': r'orientation(?:\s+(?:session|date))?|the\s+time',
}


def parse_date(value):
    clean = re.sub(rf'^{WEEKDAY},?\s*(?:the\s+)?', '', value.strip(), flags=re.I)
    clean = re.sub(rf',\s*{WEEKDAY}$', '', clean, flags=re.I)
    clean = re.sub(r'(?<=\d)\s*(st|nd|rd|th)\b', '', clean, flags=re.I)
    clean = re.sub(r'\s+', ' ', clean).strip()
    for fmt in ('%d %B %Y', '%B %d, %Y', '%B %d %Y', '%d/%m/%Y', '%d/%m/%y'):
        try:
            return dt.datetime.strptime(clean, fmt).date()
        except ValueError:
            pass
    raise ValueError('Cannot parse calendar date: ' + value)


def display_date(date):
    return f'{WEEKDAYS[date.weekday()]}, {date.day} {MONTHS[date.month - 1]} {date.year}'


def clock(value):
    match = re.fullmatch(r'(1[0-2]|0?[1-9])(?::([0-5]\d))?\s*([ap]m)', value, re.I)
    if not match:
        raise ValueError('Invalid time: ' + value)
    return f'{int(match[1])}:{match[2] or "00"} {match[3].lower()}'


def clock_minutes(value):
    match = re.fullmatch(r'(\d+):(\d+) ([ap]m)', clock(value))
    return (int(match[1]) % 12 + (12 if match[3] == 'pm' else 0)) * 60 + int(match[2])


def subject_prices(request):
    prices = []
    for key, label, setting in (('domestic', 'Domestic', 'price_per_CSP_Unit'), ('international', 'International', 'price_per_Unit')):
        if 'fee-' + key not in request:
            continue
        try:
            amount = Decimal(str(request['fee-' + key]).replace('$', '').replace(',', '').strip())
        except InvalidOperation:
            raise ValueError('Enter a valid ' + label.lower() + ' subject price.')
        if not amount.is_finite() or amount <= 0:
            raise ValueError('The ' + label.lower() + ' price must be greater than zero.')
        annual = request.get('fee-' + key + '-annual') is True
        per_subject = (amount / (8 if annual else 1)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        if per_subject <= 0:
            raise ValueError('The calculated subject price must be at least one cent.')
        prices.append({'label': label, 'setting': setting, 'annual': annual, 'perSubject': f'${per_subject:,.2f}'})
    return prices


class CalendarParser(HTMLParser):
    """Read general HE tables; exclude the separately labelled partner calendars."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.rows, self.row, self.cell = [], None, None, None
        self.heading, self.in_heading, self.general = '', False, False

    def handle_starttag(self, tag, attrs):
        if tag == 'h2':
            self.heading, self.in_heading = '', True
        if tag == 'table' and self.general:
            self.rows = []
        if self.rows is not None:
            if tag == 'tr':
                self.row = []
            elif tag in ('td', 'th'):
                self.cell = ''
            elif tag in ('p', 'br') and self.cell is not None:
                self.cell += ' '

    def handle_data(self, data):
        if self.in_heading:
            self.heading += data
        if self.cell is not None:
            self.cell += data
        elif self.rows is None and re.search(r'20\d\d\s+(?:Bachelor|La Trobe|Fuzhou)', data, re.I):
            self.general = False

    def handle_endtag(self, tag):
        if tag == 'h2':
            self.in_heading = False
            self.general = bool(re.fullmatch(r'\s*20\d\d Higher Education Calend[ae]rs?\s*', self.heading, re.I))
        if tag in ('td', 'th') and self.cell is not None:
            if self.row is not None:
                self.row.append(re.sub(r'\s+', ' ', self.cell).strip())
            self.cell = None
        elif tag == 'tr' and self.rows is not None:
            if self.row:
                self.rows.append(self.row)
            self.row = None
        elif tag == 'table' and self.rows is not None:
            self.tables.append(self.rows)
            self.rows, self.row, self.cell = None, None, None


def calendar_semesters(source):
    parser = CalendarParser()
    parser.feed(source)
    records = []
    for table in parser.tables:
        current = None
        for row in table:
            title = re.fullmatch(r'(?:Summer Semester (20\d\d)/(20\d\d)|Semester ([12]),? (20\d\d))', ' '.join(row).strip(), re.I)
            if title:
                current = {'year': int(title[1] or title[4]), 'semester': 'SS' if title[1] else 'S' + title[3], 'dates': {}}
                records.append(current)
                continue
            if not current or len(row) < 2:
                continue
            key = {'start': 'start', 'census': 'census', 'end': 'end', 'mid semester break': 'break', 'examination period': 'exams', 'release of results': 'results'}.get(row[0].lower())
            if key:
                dates = [parse_date(m.group()) for m in DATE.finditer(row[1])]
                if dates:
                    current['dates'][key] = dates
    return records


def next_semester(records, today):
    future = [r for r in records if r['dates'].get('start', [dt.date.min])[0] > today]
    if not future:
        raise ValueError('The calendar has no published semester starting after ' + today.isoformat())
    earliest = min(r['dates']['start'][0] for r in future)
    candidates = [r for r in future if r['dates']['start'][0] == earliest]
    chosen = candidates[0]
    if any(r != chosen for r in candidates[1:]):
        raise ValueError('The calendar contains conflicting entries for the next semester. Resolve them before updating.')
    dates = chosen['dates']
    if not all(dates.get(key) for key in ('start', 'census', 'end')):
        raise ValueError('The next semester is missing a start, census or end date.')
    if not earliest < dates['census'][0] < dates['end'][0]:
        raise ValueError('The published semester dates are out of order.')
    return chosen


def semester_options(records, today):
    unique = {(r['year'], r['semester']): r for r in records if r['dates'].get('start')}
    ordered = sorted(unique.values(), key=lambda r: r['dates']['start'][0])
    past = [r for r in ordered if r['dates']['start'][0] <= today]
    future = [r for r in ordered if r['dates']['start'][0] > today]
    choices = ([('Current', past[-1])] if past else []) + list(zip(('Next', 'After next'), future[:2]))
    return [{'key': f"{r['year']}-{r['semester']}", 'role': role, 'year': r['year'], 'semester': r['semester'],
             'label': f"{role}: {'Summer Semester' if r['semester'] == 'SS' else 'Semester ' + r['semester'][1]} {r['year']}"} for role, r in choices]


def semester_scope(site, semester, base=None):
    expected = f"Enrol {str(semester['year'])[-2:]}_{semester['semester']}"
    workspace = any(p.name.casefold() == 'workspaces' for p in (site, *site.parents))
    if workspace:
        ancestors = (*((base, *base.parents) if base else ()), site, *site.parents)
        source = next((p for p in ancestors if re.fullmatch(r'Enrol (?:\d{2}|\d{4})_(?:0[12]|S[12S])', p.name, re.I)), None)
        target = source.parent/expected if source else None
        ok = target is not None and target.is_dir() and site.is_dir()
        return {'ok': ok, 'workspace': True, 'expected': expected, 'site': str(site), 'container': str(target) if target else '',
                'enrolmentSystem': str(target/'Enrolment System') if target else '',
                'message': '' if ok else f"You are running this site from 'workspaces' not the enrolment folder. That's OK.\n\nThe selected semester folder '{expected}' was not found though. Create or duplicate last semester's enrolment folder first."}
    container = next((p for p in (site, *site.parents) if re.fullmatch(r'Enrol \d{2}_S[12S]', p.name, re.I)), None)
    ok = container is not None and container.is_dir() and site.is_dir() and container.name.casefold() == expected.casefold()
    return {'ok': ok, 'expected': expected, 'site': str(site), 'container': str(container) if container else '',
            'enrolmentSystem': str(container/'Enrolment System') if container else '',
            'message': '' if ok else f"This site is at {site}, outside the selected semester folder {expected}. Perhaps this site and the entire enrolment folder should first be duplicated into a new folder named {expected}. Open that copy and register its local helper before continuing."}


def semester_email_settings(config):
    settings = config.get('semesterStartEmails', {})
    if not isinstance(settings, dict):
        raise ValueError('Configure semesterStartEmails in semester-config.json.')
    folder, groups = settings.get('attachmentsFolder'), settings.get('attachmentsByGroup')
    if not isinstance(folder, str) or not folder.strip() or not isinstance(groups, dict):
        raise ValueError('Configure semesterStartEmails.attachmentsFolder and attachmentsByGroup in semester-config.json.')
    for group in ('diploma', 'fmp', 'new') + (('certIV',) if 'certIV' in groups else ()):
        files = groups.get(group)
        if not isinstance(files, list) or not files or any(not isinstance(name, str) or not name.strip() or Path(name).name != name or '\\' in name or '/' in name or Path(name).suffix.lower() not in ('.docx', '.pdf') for name in files):
            raise ValueError('Configure document/PDF filenames in semesterStartEmails.attachmentsByGroup.' + group)
    return settings


def attachment_folder(config, base):
    folder = Path(semester_email_settings(config)['attachmentsFolder'])
    return (folder if folder.is_absolute() else base.parent/folder).resolve()


def email_script_sources(base):
    return [base/name for name in ('Email Scripts.htm', 'Email Scripts.html', 'Email Scripts.docx') if (base/name).is_file()]


def ensure_update_target(path, config_path, base, pack):
    """Fail closed if a future change accidentally adds executable/site code to the batch."""
    target = path.resolve()
    if target == config_path.resolve() and target.name.casefold() == 'semester-config.json':
        return
    if target.parent == base.resolve() and target.name.casefold() in ('email scripts.htm', 'email scripts.html', 'email scripts.docx'):
        return
    if target.parent == pack.resolve() and target.suffix.lower() in ('.docx', '.pdf'):
        return
    raise ValueError('The semester updater cannot rewrite site code or unrelated files: ' + str(path))


def semester_inventory(site, base, semester):
    config_path = site/'semester-config.json'
    config = json.loads(config_path.read_text(encoding='utf-8-sig')) if config_path.is_file() else None
    pack = attachment_folder(config, base) if config else None
    required = [site/name for name in ('index.html', 'script.js', 'styles.css', 'semester-config.json', 'mcp-worker.mjs', 'mcp-information.mjs',
                'tools/update-semester-dates.py', 'tools/enrol-protocol/enrol-protocol-launcher.ps1')]
    required += [base/'Enrolment Data and Tracking.xlsx', base.parent/'Supporting Documents'/'Important Points_HEBSIT.pdf']
    scripts = email_script_sources(base)
    required += scripts or [base/'Email Scripts.htm']
    if pack:
        groups = semester_email_settings(config)['attachmentsByGroup']
        names = [Path(name).stem for group in ('diploma', 'fmp', 'new') + (('certIV',) if 'certIV' in groups else ()) for name in groups[group]]
        names += [path.stem for path in pack.glob('*.docx') if semester['semester'] == 'SS' or ' - Summer' not in path.stem]
        names = list(dict.fromkeys(names))
        required += [pack/(name + '.docx') for name in names]
    files = [{'path': str(path), 'exists': path.is_file(), 'required': True, 'generated': False,
              'readOnly': path.is_relative_to(site) and path != config_path} for path in required]
    if pack:
        files += [{'path': str(pack/(name + '.pdf')), 'exists': (pack/(name + '.pdf')).is_file(), 'required': False, 'generated': True} for name in names]
    return files


class DateUpdater:
    def __init__(self, semester, config, orientation, class_ranges=False, allocations=None, fee_review=False):
        self.semester, self.dates = semester, semester['dates']
        self.times = config['timeSlots']
        self.orientation = orientation
        self.class_ranges = class_ranges
        self.allocations = allocations
        self.staff = config.get('staff', {})
        self.fee_review = fee_review
        self.reading_codes = set(config.get('readingUnits', {}))
        self.changes, self.review = [], []
        self.previous_label = None
        self.orientation_section = False

    def update(self, text):
        edits = []
        short = re.sub(r'\s+', ' ', text).strip()
        if self.fee_review and re.search(r'\$\s*[\d,]+', text) and re.search(r'per subject|\bCSP\b|HECS|FEE.HELP|full price|to pay that', text, re.I):
            self.review.append({'text': short, 'reason': 'Review the fee example; domestic full-fee/CSP comparisons are not inferred from international tuition'})
        if re.fullmatch(r'Orientation\s*', short, re.I):
            self.orientation_section = True
        elif re.fullmatch(r'(?:Fees\s*\$?|Scholarships|Internships|Accessibility.*|Next steps\??)', short, re.I):
            self.orientation_section = False
        if self.orientation_section or re.search(r'\borientation\b', text, re.I):
            for match in re.finditer(r'\b(?:the place|room|location)\s*:?\s+([A-Z]{1,3}\d{2,4})\b', text, re.I):
                room = self.orientation.get('room')
                if room:
                    if room != match[1]:
                        edits.append((match.start(1), match.end(1), room))
                else:
                    self.review.append({'text': short, 'reason': 'Missing orientation room'})
        label_hits = [(m.start(), key) for key, pattern in LABELS.items() for m in re.finditer(pattern, text, re.I)]
        counters = {}
        changed_date = False
        for match in LOCAL_DATE.finditer(text):
            preceding = [(pos, key) for pos, key in label_hits if pos < match.start()]
            role = max(preceding)[1] if preceding else self.previous_label if not text[:match.start()].strip() else None
            if role == 'orientation' and not self.orientation_section and not re.search('orientation', text, re.I):
                role = None
            if role == 'orientation':
                target = [self.orientation['date']] if self.orientation.get('date') else []
            else:
                target = self.dates.get(role, [])
            index = counters.get(role, 0)
            counters[role] = index + 1
            if not target or index >= len(target):
                self.review.append({'text': short, 'reason': 'Missing orientation details' if role == 'orientation' else 'Date needs contextual review'})
                continue
            value = target[index]
            replacement = value.strftime('%d/%m/%Y') if '/' in match.group() else display_date(value)
            if '/' in match.group() and re.search(WEEKDAY, match.group(), re.I):
                replacement += ', ' + WEEKDAYS[value.weekday()]
            if replacement != match.group():
                edits.append((match.start(), match.end(), replacement))
                changed_date = True
        for match in re.finditer(rf'\b{MONTH}\s+20\d\d\b', text, re.I):
            if not any(date.start() <= match.start() < date.end() for date in LOCAL_DATE.finditer(text)):
                self.review.append({'text': short, 'reason': 'Month/year reference needs review'})
        clock_matches = list(TIME.finditer(text))
        slot = 'AM' if re.search(r'\b(?:morning|AM\s*:)', text, re.I) else 'PM' if re.search(r'\b(?:afternoon|PM\s*:)', text, re.I) else None
        if len(clock_matches) == 2:
            is_orientation = bool(re.search('orientation', text, re.I) or self.orientation_section and re.search('the time', text, re.I))
            if not slot and self.class_ranges and not is_orientation:
                slot = 'AM' if re.search('am$', clock_matches[0].group(), re.I) else 'PM'
            times = self.orientation if is_orientation else self.times.get(slot, {})
            if times.get('start') and times.get('end'):
                for m, key in zip(clock_matches, ('start', 'end')):
                    if m.group() != times[key]:
                        edits.append((m.start(), m.end(), times[key]))
            elif is_orientation:
                self.review.append({'text': short, 'reason': 'Missing orientation times'})
        # Only semester labels in current enrolment instructions, never historical results.
        if changed_date or re.search(r'enrolments are beginning|subjects you have chosen for', text, re.I) or self.class_ranges and re.fullmatch(r'\s*(?:Semester [12]|Summer Semester)\s+20\d\d\s*', text, re.I):
            label = 'Summer Semester' if self.semester['semester'] == 'SS' else 'Semester ' + self.semester['semester'][1]
            pattern = r'\b(?:Semester [12]|Summer Semester)(?:\s+20\d\d)?'
            for m in re.finditer(pattern, text, re.I):
                if any(a <= m.start() < b for a, b, _ in edits):
                    continue
                replacement = label + (' ' + str(self.semester['year']) if re.search(r'20\d\d', m.group()) else '')
                if replacement != m.group():
                    edits.append((m.start(), m.end(), replacement))
        if short:
            self.previous_label = next((key for _, key in label_hits), None) if not DATE.search(text) and len(short) < 100 else None
        for a, b, replacement in edits:
            self.changes.append({'from': text[a:b], 'to': replacement, 'context': short[:300]})
        return edits


def update_text_nodes(block, pattern, updater, xml=False):
    """Replace visible text across split formatting runs without rebuilding the markup."""
    nodes = list(pattern.finditer(block))
    values = [html.unescape(m.group(1)) for m in nodes]
    text = ''.join(values)
    edits = updater.update(text)
    if not edits:
        return block
    starts, offset = [], 0
    for value in values:
        starts.append(offset)
        offset += len(value)
    for a, b, replacement in sorted(edits, reverse=True):
        first = next((i for i, start in enumerate(starts) if start <= a < start + len(html.unescape(nodes[i].group(1)))), None)
        last = next((i for i, start in enumerate(starts) if start < b <= start + len(html.unescape(nodes[i].group(1)))), None)
        if first is None or last is None:
            raise ValueError('Cannot locate a date within its formatted text runs.')
        if first == last:
            values[first] = values[first][:a-starts[first]] + replacement + values[first][b-starts[first]:]
        else:
            values[first] = values[first][:a-starts[first]] + replacement
            values[last] = values[last][b-starts[last]:]
            for i in range(first + 1, last):
                values[i] = ''
    for m, value in reversed(list(zip(nodes, values))):
        encoded = escape(value) if xml else html.escape(value, quote=False)
        block = block[:m.start(1)] + encoded + block[m.end(1):]
    return block


def update_docx(data, updater):
    import io
    source, output = io.BytesIO(data), io.BytesIO()
    with zipfile.ZipFile(source) as book, zipfile.ZipFile(output, 'w') as result:
        for info in book.infolist():
            value = book.read(info.filename)
            if re.fullmatch(r'word/(?:document|header\d+|footer\d+|footnotes|endnotes)\.xml', info.filename):
                xml = value.decode('utf-8')
                if updater.allocations is not None:
                    xml = update_word_timetables(xml, updater)
                nodes = re.compile(r'<w:t(?:\s[^>]*)?>(.*?)</w:t>', re.S)
                xml = re.sub(r'<w:p(?:\s[^>]*)?>.*?</w:p>', lambda m: update_text_nodes(m.group(), nodes, updater, True), xml, flags=re.S)
                value = xml.encode('utf-8')
            result.writestr(info, value)
    return output.getvalue()


def update_word_timetables(xml, updater):
    text_nodes = re.compile(r'<w:t(?:\s[^>]*)?>(.*?)</w:t>', re.S)
    visible = lambda cell: ''.join(html.unescape(m[1]) for m in text_nodes.finditer(cell)).strip()
    def table_edit(match):
        table = match.group()
        rows = list(re.finditer(r'<w:tr(?:\s[^>]*)?>.*?</w:tr>', table, re.S))
        if not rows:
            return table
        cells = re.compile(r'<w:tc(?:\s[^>]*)?>.*?</w:tc>', re.S)
        headers = [visible(cell.group()).lower() for cell in cells.finditer(rows[0].group())]
        if not all(key in headers for key in ('code', 'day', 'time')):
            return table
        seen = set()
        for row in reversed(rows[1:]):
            row_text = row.group()
            row_cells = list(cells.finditer(row_text))
            if len(row_cells) < len(headers):
                continue
            code = visible(row_cells[headers.index('code')].group()).upper()
            if not re.fullmatch(r'BIT\d{3}', code):
                continue
            seen.add(code)
            if code in updater.reading_codes:
                table = table[:row.start()] + table[row.end():]
                updater.changes.append({'from': code, 'to': 'Excluded from student timetable', 'context': 'Reading unit'})
                continue
            allocation = updater.allocations.get(code)
            if allocation:
                slot = updater.times[allocation['time']]
                old_time = visible(row_cells[headers.index('time')].group())
                values = {'day': allocation['day'][:3], 'time': allocation['time'] if old_time.upper() in ('AM','PM') else f"{slot['start']} - {slot['end']}",
                          'room': allocation['room'], 'lecturer': updater.staff[allocation['staffId']]['displayName']}
            else:
                values = {'day': 'Not offered', 'time': '', 'room': '', 'lecturer': ''}
            for index in reversed(range(len(row_cells))):
                key = headers[index] if index < len(headers) else ''
                if key not in values:
                    continue
                cell = row_cells[index]
                before = visible(cell.group())
                after = values[key]
                if before == after:
                    continue
                parts = list(text_nodes.finditer(cell.group()))
                if not parts:
                    if after:
                        updater.review.append({'text': code + ': ' + key, 'reason': 'Empty Word cell requires manual allocation entry'})
                    continue
                updated = cell.group()
                for pos, part in reversed(list(enumerate(parts))):
                    updated = updated[:part.start(1)] + (escape(after) if pos == 0 else '') + updated[part.end(1):]
                row_text = row_text[:cell.start()] + updated + row_text[cell.end():]
                updater.changes.append({'from': before, 'to': after, 'context': code + ' selection-guide timetable: ' + key})
            table = table[:row.start()] + row_text + table[row.end():]
        missing = set(updater.allocations) - seen
        if missing:
            updater.review.append({'text': ', '.join(sorted(missing)), 'reason': 'New timetable subjects absent from this cohort-specific selection guide; review whether to add them'})
        return table
    return re.sub(r'<w:tbl(?:\s[^>]*)?>.*?</w:tbl>', table_edit, xml, flags=re.S)


def update_html(data, updater):
    charset = re.search(rb'charset\s*=\s*["\']?([\w-]+)', data[:10000], re.I)
    encoding = charset[1].decode('ascii') if charset else 'utf-8-sig'
    text = data.decode(encoding)
    # Word HTML paragraphs retain inline styles, highlights and image markup.
    nodes = re.compile(r'(?<=>)([^<]+)(?=<)', re.S)
    text = re.sub(r'<p\b[^>]*>.*?</p>', lambda m: update_text_nodes(m.group(), nodes, updater), text, flags=re.S | re.I)
    return text.encode(encoding)


def update_config(data, semester):
    config = json.loads(data.decode('utf-8-sig'))
    details, dates = config['semesterDetails'], semester['dates']
    replacements = {'year': str(semester['year']), 'semester_S1_S2_SS': semester['semester'],
                    'semester_Start_Date': dates['start'][0].strftime('%d/%m/%Y'),
                    'census_Date': dates['census'][0].strftime('%d/%m/%Y'),
                    'semester_End_Date': dates['end'][0].strftime('%d/%m/%Y'),
                    'end_of_2nd_week_Date': (dates['start'][0] + dt.timedelta(days=11)).strftime('%d/%m/%Y')}
    text = data.decode('utf-8-sig')
    changes = []
    for key, value in replacements.items():
        if str(details.get(key)) != value:
            changes.append({'from': details.get(key), 'to': value, 'context': 'semesterDetails.' + key})
        text, count = re.subn(r'("' + re.escape(key) + r'"\s*:\s*)"[^"]*"', lambda m: m[1] + json.dumps(value), text, count=1)
        if count != 1:
            raise ValueError('Configuration field missing: ' + key)
    return text.encode('utf-8'), changes


CAPSTONE_TEACHERS = 'Tony Wang and Sita Venkat'
RESTRICTION = re.compile(r"do\s+not\s+enrol|don['’]?t\s+enrol|\brestricted\b|enrol\w*\s+restriction", re.I)


def timetable_teacher(config, code, value):
    config['staff']['TBA'] = {'displayName': 'TBA'}
    if code in ('BIT371', 'BIT372'):
        config['staff']['CAPSTONE'] = {'displayName': CAPSTONE_TEACHERS, 'isTeam': True}
        return 'CAPSTONE'
    value = str(value or '').strip() or 'TBA'
    if value.upper() in config['staff']:
        return value.upper()
    clean = lambda text: re.sub(r'[^a-z]', '', re.sub(r'^(?:Dr|Mr|Ms|Mrs|Prof)\.?\s+', '', text, flags=re.I).lower())
    found = next((key for key, person in config['staff'].items() if clean(person['displayName']) == clean(value)), None)
    if found:
        return found
    key = ''.join(word[0] for word in re.findall(r'[A-Za-z]+', value)).upper() or 'TEACHER'
    candidate, index = key, 2
    while candidate in config['staff']:
        candidate = key + str(index); index += 1
    config['staff'][candidate] = {'displayName': value}
    return candidate


def reading_unit(config, code, values):
    if code not in config['subjects']:
        raise ValueError('Unknown reading-unit subject: ' + code)
    day = values.get('day') or 'TBA'
    if day != 'TBA' and day not in WEEKDAYS:
        raise ValueError('Invalid reading-unit weekday: ' + code)
    times = {key: clock(values[key]) if values.get(key) and values[key] != 'TBA' else 'TBA' for key in ('start', 'end')}
    if all(value != 'TBA' for value in times.values()) and clock_minutes(times['end']) <= clock_minutes(times['start']):
        raise ValueError('Reading-unit end time must follow its start time: ' + code)
    return {'day': day, **times, 'staffId': timetable_teacher(config, code, values.get('staffId') or values.get('teacher')),
            'room': str(values.get('room') or 'TBA').strip() or 'TBA', 'restricted': bool(values.get('restricted'))}


def update_timetable(config, request, semester):
    """Import allocations for existing subjects without changing their identities or rules."""
    text = request.get('timetable', '').strip()
    notes = []
    codes = set('BIT' + match for match in re.findall(r'(?:BIT\s*)?(\d{3})', request.get('readingCodes', ''), re.I))
    manual = request.get('readingUnits', {})
    readings = {code: reading_unit(config, code, {**config.get('readingUnits', {}).get(code, {}), **manual.get(code, {})}) for code in codes}
    if 'readingCodes' not in request and not text:
        readings = {code: reading_unit(config, code, unit) for code, unit in config.get('readingUnits', {}).items()}
    if text:
        lines = text.splitlines()
        delimiter = '\t' if '\t' in lines[0] else ','
        rows = list(csv.reader(lines, delimiter=delimiter))
        normalize = lambda value: re.sub(r'[^a-z0-9]', '', value.lower())
        headers = [normalize(value) for value in rows.pop(0)]
        aliases = {'code': ('code', 'subjectcode', 'subject', 'moduleuocid'), 'day': ('day', 'weekday'),
                   'time': ('time', 'timeslot', 'session'), 'room': ('room', 'location'),
                   'staff': ('staff', 'staffid', 'lecturer', 'teacher')}
        columns = {key: next((i for i, h in enumerate(headers) if h in names), None) for key, names in aliases.items()}
        if any(columns[key] is None for key in ('code', 'day', 'time')):
            raise ValueError('Timetable needs Code, Day and Time headers; Room and Lecturer are optional.')
        timetable, imported_slots, rooms = {}, {}, set()
        for row in rows:
            if not any(value.strip() for value in row):
                continue
            value = lambda key: row[columns[key]].strip() if columns[key] is not None and columns[key] < len(row) else ''
            code = value('code').upper()
            if code not in config['subjects']:
                raise ValueError('Unknown subject code in timetable: ' + code)
            restricted = bool(RESTRICTION.search(' '.join(row))) and not re.search(r'\bunrestricted\b|\bnot restricted\b|\bno (?:enrol\w* )?restriction', ' '.join(row), re.I)
            if restricted or code in readings or re.search(r'\breading\s+unit\b', ' '.join(row), re.I):
                if code not in readings:
                    day = next((day for day in WEEKDAYS if value('day').lower() in (day.lower(), day[:3].lower())), 'TBA')
                    times = [clock(match.group()) for match in TIME.finditer(value('time'))]
                    slot = config['timeSlots'].get(value('time').upper(), {})
                    readings[code] = reading_unit(config, code, {'day': day, 'start': times[0] if len(times) == 2 else slot.get('start'), 'end': times[1] if len(times) == 2 else slot.get('end'), 'teacher': value('staff'), 'room': value('room'), 'restricted': restricted})
                elif restricted:
                    readings[code]['restricted'] = True
                if restricted:
                    notes.append(f'{code} is restricted; it is assumed to be a reading unit and will not be included in the timetable students see.')
                continue
            if code in timetable:
                raise ValueError('More than one timetable row for ' + code + '. The planner supports one allocation per subject.')
            day = next((day for day in WEEKDAYS[:5] if value('day').lower() in (day.lower(), day[:3].lower())), None)
            if not day:
                raise ValueError('Invalid weekday for ' + code + ': ' + value('day'))
            time = {'morning':'AM','afternoon':'PM'}.get(value('time').lower(),value('time'))
            if time.upper() in config['timeSlots']:
                time = time.upper()
            elif len(list(TIME.finditer(time))) == 2:
                clocks = [clock(m.group()) for m in TIME.finditer(time)]
                if clock_minutes(clocks[1]) <= clock_minutes(clocks[0]):
                    raise ValueError('Class end time must follow its start time: ' + code)
                slot = 'AM' if clocks[0].endswith('am') else 'PM'
                if slot in imported_slots and imported_slots[slot] != clocks:
                    raise ValueError('The planner supports one morning and one afternoon time range. Conflicting ranges for ' + slot)
                imported_slots[slot] = clocks
                config['timeSlots'][slot] = dict(zip(('start', 'end'), clocks))
                time = slot
            else:
                raise ValueError('Use AM, PM, or a start/end time such as 9:00 am - 4:00 pm for ' + code)
            teacher = value('staff')
            staff = timetable_teacher(config, code, teacher)
            timetable[code] = {'day': day, 'time': time, 'room': value('room') or 'TBA', 'staffId': staff}
            room_key = (day, time, timetable[code]['room'].upper())
            if room_key[2] != 'TBA' and room_key in rooms:
                raise ValueError('Room is double-booked: ' + ' / '.join(room_key))
            rooms.add(room_key)
        if not timetable and not readings:
            raise ValueError('The timetable contains no subject allocations.')
        config['timetable'] = timetable
        notes.append(f'Timetable replaced with {len(timetable)} subject allocations.')
    for code in readings:
        config['timetable'].pop(code, None)
    config['readingUnits'] = readings
    following = sorted(set(re.findall(r'[A-Z]{3,5}\d{3}', request.get('followingSubjects', '').upper())))
    leftovers = re.sub(r'[A-Z]{3,5}\d{3}|[\s,;]+', '', request.get('followingSubjects', '').upper())
    if leftovers:
        raise ValueError('Enter subject codes separated by spaces, commas or new lines in the following-semester box.')
    for code in following:
        if code not in config['subjects']:
            raise ValueError('Unknown following-semester subject: ' + code)
        if text and code in config['timetable']:
            raise ValueError(code + ' is in both the imported timetable and the following-semester-only list.')
        config['timetable'].pop(code, None)
        if semester['semester'] != 'SS':
            target = 'semester1Only' if semester['semester'] == 'S1' else 'semester2Only'
            other = 'semester2Only' if semester['semester'] == 'S1' else 'semester1Only'
            config['subjectsRunning'][target] = [v for v in config['subjectsRunning'][target] if v != code]
            config['subjectsRunning'][other] = sorted(set(config['subjectsRunning'][other] + [code]))
    if following:
        config['semesterDetails']['followingSemester_Subjects'] = following
        notes.append('Following semester only; excluded from this timetable: ' + ', '.join(following))
    return notes


def export_pdfs(documents):
    """Use Word's own layout engine; no changes to the user's open documents."""
    script = r'''
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$paths = ConvertFrom-Json ([Console]::In.ReadToEnd())
foreach ($path in $paths) {
  $doc = $null; $word = $null
  try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $doc = $word.Documents.Open([string]$path,$false,$true,$false)
    $doc.ExportAsFixedFormat([IO.Path]::ChangeExtension([string]$path,'.pdf'),17)
  } catch {
    [Console]::Error.WriteLine(([string]$path) + ': ' + $_.Exception.Message)
    exit 1
  } finally {
    if ($doc) { try { $doc.Close() } catch {} }
    if ($word) { try { $word.Quit() } catch {} }
  }
}
'''
    import base64
    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-OutputFormat', 'Text', '-EncodedCommand', encoded],
                            input=json.dumps([str(p) for p in documents]), text=True, capture_output=True, timeout=300)
    if result.returncode:
        raise RuntimeError('Word could not export the attachment PDFs: ' + (result.stderr or result.stdout).strip()[:2000])


def sydney_today():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo('Australia/Sydney')).date()
    except (ImportError, KeyError):
        result = subprocess.check_output(['powershell.exe', '-NoProfile', '-Command', "[TimeZoneInfo]::ConvertTimeBySystemTimeZoneId([datetime]::UtcNow,'AUS Eastern Standard Time').ToString('yyyy-MM-dd')"], text=True)
        return dt.date.fromisoformat(result.strip())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--enrolment-system', type=Path, required=True)
    parser.add_argument('--site', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--calendar-url', default=CALENDAR_URL)
    parser.add_argument('--calendar-html', type=Path, help='Use a saved calendar for repeatable/offline checks')
    parser.add_argument('--today', type=dt.date.fromisoformat)
    parser.add_argument('--orientation-date', type=dt.date.fromisoformat)
    parser.add_argument('--orientation-start')
    parser.add_argument('--orientation-end')
    parser.add_argument('--orientation-room')
    parser.add_argument('--enrolment-open', type=dt.date.fromisoformat, help='Not supplied by the academic calendar')
    parser.add_argument('--timetable', type=Path, help='TSV or CSV allocations, with Code, Day and Time headers')
    parser.add_argument('--following-subjects', help='Subject codes running the following semester only')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--inspect', action='store_true', help='Offer semesters and verify the site folder and expected files')
    parser.add_argument('--request-json', type=Path, help='Input fields from the Tools Update page')
    parser.add_argument('--expected-report', type=Path, help='Require the previously previewed source files and calendar')
    args = parser.parse_args()
    request = json.loads(args.request_json.read_text(encoding='utf-8-sig')) if args.request_json else {}
    if args.timetable:
        request['timetable'] = args.timetable.read_text(encoding='utf-8-sig')
    if args.following_subjects is not None:
        request['followingSubjects'] = args.following_subjects
    if request.get('orientation-time'):
        times = list(TIME.finditer(request['orientation-time']))
        if len(times) != 2:
            parser.error('Orientation time must include a start and end, for example 11:00 am - 1:00 pm.')
        request['orientation-start'], request['orientation-end'] = (clock(match.group()) for match in times)
    for field in ('orientation-date', 'orientation-start', 'orientation-end', 'orientation-room', 'enrolment-open'):
        value = request.get(field)
        if value:
            setattr(args, field.replace('-', '_'), dt.date.fromisoformat(value) if field.endswith('date') or field == 'enrolment-open' else value)
    base, site = args.enrolment_system.resolve(), args.site.resolve()
    source = args.calendar_html.read_text(encoding='utf-8') if args.calendar_html else urllib.request.urlopen(args.calendar_url, timeout=30).read().decode('utf-8')
    today = args.today or sydney_today()
    records = calendar_semesters(source)
    choices = semester_options(records, today)
    selected = request.get('semester') or next((c['key'] for c in choices if c['role'] == 'Next'), '')
    if selected not in [c['key'] for c in choices]:
        raise ValueError('Choose the current, next, or after-next published semester.')
    candidates = [r for r in records if f"{r['year']}-{r['semester']}" == selected]
    semester = candidates[0]
    scope = semester_scope(site, semester, base)
    scope['configuredEnrolmentSystem'] = str(base)
    scope['settingsMatch'] = scope['ok'] and base == Path(scope['enrolmentSystem'])
    if scope['ok']:
        base = Path(scope['enrolmentSystem'])
    inventory = semester_inventory(site, base, semester) if scope['ok'] else []
    if args.inspect:
        output = (args.output or site/'tmp'/'semester-dates'/uuid.uuid4().hex).resolve()
        output.mkdir(parents=True, exist_ok=False)
        report = {'semesters': choices, 'selected': selected, 'semester': semester, 'folder': scope, 'inventory': inventory,
                  'calendarWarning': 'The calendar has conflicting entries for this semester. Resolve those dates before updating.' if any(candidate != semester for candidate in candidates[1:]) else ''}
        (output/'report.json').write_text(json.dumps(report, indent=2, default=lambda value: value.isoformat()), encoding='utf-8')
        print('Semester folder and file inspection complete: ' + str(output/'report.json'))
        return
    if not scope['ok']:
        raise ValueError(scope['message'])
    missing = [item['path'] for item in inventory if item['required'] and not item['exists']]
    if missing:
        raise ValueError('Expected files are missing: ' + '; '.join(missing))
    if any(candidate != semester for candidate in candidates[1:]):
        raise ValueError('The calendar has conflicting entries for the selected semester. Resolve the dates before updating.')
    # Validate the selected semester, including the current one when explicitly chosen.
    semester = next_semester([semester], semester['dates']['start'][0] - dt.timedelta(days=1))
    config_path = site / 'semester-config.json'
    config = json.loads(config_path.read_text(encoding='utf-8-sig'))
    pack = attachment_folder(config, base)
    for slot, times in request.get('timeSlots', {}).items():
        if slot not in config['timeSlots'] or not all(TIME.fullmatch(str(times.get(key, ''))) for key in ('start', 'end')):
            raise ValueError('Invalid teaching hours for slot ' + slot)
        config['timeSlots'][slot] = {key: clock(times[key]) for key in ('start', 'end')}
        if clock_minutes(times['end']) <= clock_minutes(times['start']):
            raise ValueError('Teaching hours must end after they start: ' + slot)
    orientation = {'date': args.orientation_date, 'start': args.orientation_start, 'end': args.orientation_end, 'room': args.orientation_room}
    if args.orientation_room and re.search(r'[\r\n<>]', args.orientation_room):
        parser.error('Orientation room must be a single line of text.')
    prices = subject_prices(request)
    for key in ('start', 'end'):
        if orientation[key] and not TIME.fullmatch(orientation[key]):
            parser.error('Orientation times must use a form such as "11:00 am".')
    if args.orientation_date and not args.orientation_date < semester['dates']['start'][0]:
        parser.error('Orientation date must precede the next semester start.')
    if args.enrolment_open and args.enrolment_open >= semester['dates']['start'][0]:
        parser.error('Enrolment must open before semester starts.')
    if args.orientation_start and args.orientation_end and clock_minutes(args.orientation_end) <= clock_minutes(args.orientation_start):
        parser.error('Orientation must end after it starts.')
    semester['dates']['weekTwoEnd'] = [semester['dates']['start'][0] + dt.timedelta(days=11)]
    if args.enrolment_open:
        semester['dates']['enrolmentOpen'] = [args.enrolment_open]
    if args.orientation_date:
        semester['dates']['orientation'] = [args.orientation_date]
    files = [config_path]
    files += email_script_sources(base)
    files += [p for p in sorted(pack.glob('*.docx')) if semester['semester'] == 'SS' or ' - Summer' not in p.stem]
    if not any(path.name.startswith('Email Scripts.') for path in files):
        parser.error('No Email Scripts HTML or DOCX found in the Enrolment System folder.')
    report = {'calendar': args.calendar_url, 'asOf': today.isoformat(), 'semester': semester,
              'notes': ['End of week 2 is calculated as the second Friday (start + 11 days).',
                        'Class times use semester-config.json timeSlots; the academic calendar does not publish them.',
                        'Enrolment-open date, fees, timetable offerings and operational folder paths require separate review.'], 'files': [], 'blockers': [], 'request': request, 'fees': prices}
    rollover = config['semesterDetails']['year'] != str(semester['year']) or config['semesterDetails']['semester_S1_S2_SS'] != semester['semester']
    if rollover and not request.get('timetable', '').strip():
        report['blockers'].append('Add the timetable for the semester being prepared before updating. The existing timetable belongs to a different semester.')
    if rollover and not args.enrolment_open:
        report['blockers'].append('Enter the new enrolment-open date; the academic calendar does not provide it.')
    outputs, hashes = {}, {}
    for path in files:
        ensure_update_target(path, config_path, base, pack)
        data = path.read_bytes()
        hashes[path] = hashlib.sha256(data).hexdigest()
        updater = DateUpdater(semester, config, orientation, path.name.startswith(('1 ', '2 ')), config['timetable'] if request.get('timetable') and path.name.startswith('2 ') else None, bool(prices))
        if path == config_path:
            updated, updater.changes = update_config(data, semester)
            if args.enrolment_open:
                value = args.enrolment_open.strftime('%d/%m/%Y')
                text = updated.decode('utf-8')
                text = re.sub(r'("enrolment_Open_Date"\s*:\s*)"[^"]*"', lambda m: m[1] + json.dumps(value), text, count=1)
                updated = text.encode('utf-8')
                updater.changes.append({'from': config['semesterDetails'].get('enrolment_Open_Date'), 'to': value, 'context': 'semesterDetails.enrolment_Open_Date'})
            proposed = json.loads(updated)
            # Attachment choices are data, not edits to the site's JavaScript.
            for group, names in semester_email_settings(proposed)['attachmentsByGroup'].items():
                for index, name in enumerate(names):
                    source_doc = pack/Path(name).with_suffix('.docx')
                    if Path(name).suffix.lower() == '.docx' and source_doc in files:
                        pdf_name = Path(name).with_suffix('.pdf').name
                        names[index] = pdf_name
                        updater.changes.append({'from': name, 'to': pdf_name, 'context': f'semesterStartEmails.attachmentsByGroup.{group}[{index}]'})
            for price in prices:
                key, value = price['setting'], price['perSubject']
                before_price = proposed['semesterDetails'].get(key)
                proposed['semesterDetails'][key] = value
                if before_price != value:
                    updater.changes.append({'from': before_price, 'to': value, 'context': 'semesterDetails.' + key + (' (annual amount divided by 8 subjects)' if price['annual'] else '')})
            for key, value in (('orientation_Room', args.orientation_room), ('orientation_Date', args.orientation_date.strftime('%d/%m/%Y') if args.orientation_date else None), ('orientation_Time', f'{args.orientation_start} - {args.orientation_end}' if args.orientation_start and args.orientation_end else None)):
                if value:
                    before_value = proposed['semesterDetails'].get(key)
                    proposed['semesterDetails'][key] = value
                    if before_value != value:
                        updater.changes.append({'from': before_value, 'to': value, 'context': 'semesterDetails.' + key})
            proposed['timeSlots'] = config['timeSlots']
            before = json.dumps({key: proposed.get(key) for key in ('timetable', 'subjectsRunning', 'timeSlots', 'staff', 'readingUnits')}, sort_keys=True)
            report['notes'] += update_timetable(proposed, request, semester)
            config['timetable'] = proposed['timetable']
            config['staff'] = proposed['staff']
            config['readingUnits'] = proposed.get('readingUnits', {})
            report['timetable'] = [{'code': code, 'name': config['subjects'][code]['name'], **allocation,
                                    'hours': f"{config['timeSlots'][allocation['time']]['start']} - {config['timeSlots'][allocation['time']]['end']}",
                                    'lecturer': config['staff'][allocation['staffId']]['displayName']} for code, allocation in proposed['timetable'].items()]
            report['followingSubjects'] = proposed['semesterDetails'].get('followingSemester_Subjects', [])
            if semester['semester'] in ('S1', 'S2'):
                other = 'semester2Only' if semester['semester'] == 'S1' else 'semester1Only'
                expected = {code for code in config['subjects'] if re.fullmatch(r'BIT\d{3}', code)} - set(proposed['subjectsRunning'][other]) - set(config['readingUnits'])
                missing = sorted(expected - set(proposed['timetable']))
                if missing:
                    report['blockers'].append('Timetable is incomplete. Add allocations for these subjects, or identify them as following-semester-only or reading units: ' + ', '.join(missing))
            report['readingUnits'] = {code: {**unit, 'name': config['subjects'][code]['name'], 'teacher': config['staff'][unit['staffId']]['displayName']} for code, unit in config['readingUnits'].items()}
            report['staff'] = config['staff']
            report['warnings'] = [f'{code} is restricted; it is assumed to be a reading unit and will not be included in the timetable students see.' for code, unit in config['readingUnits'].items() if unit.get('restricted')]
            after = json.dumps({key: proposed.get(key) for key in ('timetable', 'subjectsRunning', 'timeSlots', 'staff', 'readingUnits')}, sort_keys=True)
            if before != after or request.get('timeSlots'):
                updater.changes.append({'from': 'Current timetable / offering settings', 'to': 'Imported timetable / following-semester subjects / teaching hours', 'context': 'semester-config.json'})
            updated = (json.dumps(proposed, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
        elif path.suffix == '.docx':
            updated = update_docx(data, updater)
        elif path.suffix.lower() in ('.htm', '.html'):
            updated = update_html(data, updater)
        else:
            raise ValueError('Unsupported semester document: ' + str(path))
        report['files'].append({'path': str(path), 'sha256': hashes[path], 'changes': updater.changes, 'review': updater.review, 'pdf': str(path.with_suffix('.pdf')) if path.suffix == '.docx' and path.parent == pack else None})
        outputs[path] = updated
    missing_orientation = [r for f in report['files'] for r in f['review'] if r['reason'].startswith('Missing orientation')]
    if missing_orientation:
        report['blockers'].append('Enter the BIT orientation room, date and time range; these are not published in the academic calendar.')
    if args.expected_report:
        previous = json.loads(args.expected_report.read_text(encoding='utf-8'))
        comparable = json.loads(json.dumps(report, default=lambda value: value.isoformat()))
        if any(previous.get(key) != comparable[key] for key in ('semester', 'request', 'files')):
            raise ValueError('The inputs, source files or calendar have changed since the preview. Check dates and preview again.')
    output = (args.output or site/'tmp'/'semester-dates'/(dt.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])).resolve()
    output.mkdir(parents=True, exist_ok=False)
    report_path = output/'report.json'
    report_path.write_text(json.dumps(report, indent=2, default=lambda x: x.isoformat()), encoding='utf-8')
    print(f"Next semester: {semester['semester']} {semester['year']}; start {display_date(semester['dates']['start'][0])}; census {display_date(semester['dates']['census'][0])}")
    print('Change report: ' + str(report_path))
    reviews = sum(len(item['review']) for item in report['files'])
    print(f"Proposed changes: {sum(len(item['changes']) for item in report['files'])}; items needing review: {reviews}")
    if not args.apply:
        print('Preview only. Source files have not been changed. Use --apply after reviewing the report.')
        return
    if report['blockers']:
        raise ValueError(' '.join(report['blockers']))
    # Stage the entire batch, including PDF exports, before touching any source.
    staged, documents = {}, []
    for index, (path, data) in enumerate(outputs.items()):
        dest = output/'staged'/str(index)/path.name
        dest.parent.mkdir(parents=True)
        dest.write_bytes(data)
        staged[path] = dest
        if path.suffix == '.docx' and path.parent == pack:
            documents.append(dest)
    export_pdfs(documents)
    for path, digest in hashes.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Source changed during preparation; nothing applied: ' + str(path))
    for index, (path, stage) in enumerate(list(staged.items())):
        if path.suffix == '.docx' and path.parent == pack:
            pdf = stage.with_suffix('.pdf')
            if not pdf.is_file() or pdf.stat().st_size < 100:
                raise ValueError('Word did not produce a PDF for ' + path.name)
            staged[path.with_suffix('.pdf')] = pdf
    json.loads(staged[config_path].read_text(encoding='utf-8'))
    for path in staged:
        ensure_update_target(path, config_path, base, pack)
    backups = {}
    for index, path in enumerate(staged):
        if path.exists():
            backup = output/'backup'/str(index)/path.name
            backup.parent.mkdir(parents=True)
            shutil.copy2(path, backup)
            backups[path] = backup
        else:
            backups[path] = None
    written = []
    try:
        for path, stage in staged.items():
            written.append(path)
            shutil.copy2(stage, path)
    except Exception:
        for path in reversed(written):
            if backups[path]:
                shutil.copy2(backups[path], path)
            elif path.exists():
                path.unlink()
        raise
    print('Applied updates and regenerated attachment PDFs. Backups: ' + str(output/'backup'))
    print('Review the Word/PDF layout before emailing. Reload the website files to load the updated configuration and scripts.')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('Semester update stopped: ' + str(error), file=sys.stderr)
        sys.exit(1)
