"""Review synced credit forms and prepare a small, lossless enrolment-workbook patch.

Default: read only, writes a private review JSON beside the requested output.
--apply: writes a NEW workbook; never overwrites the input. Run after Refresh All
to refresh the proposed-credit and amendment columns from the synced documents.
"""
import argparse
from collections import defaultdict
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile
from lxml import etree as ET

NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
CODE = re.compile(r'\b(?:BIT|USE)\s*\d{3}\b', re.I)
LEGACY_IMAGE_NOTES = {}


def describe_amendment(text, codes):
    actions=[]
    for code in codes:
        incoming=re.search(r'\b(?:add|replace\s+with|swap\s+(?:in|to))(?:\s+this\s+credit\s+transfer)?\s*:?[\s-]*'+code+r'\b|\b'+code+r'\s*\b(?:in|added)\b',text,re.I)
        outgoing=re.search(r'\b(?:remove|reverse|withdraw|swap\s+out)(?:\s+this\s+credit\s+transfer)?\s*:?[\s-]*'+code+r'\b|\b'+code+r'\s*\b(?:out|removed)\b',text,re.I)
        actions.append(code+(' in' if incoming and not outgoing else ' out' if outgoing and not incoming else ''))
    return ', '.join(actions)


def credit_document_kind(text):
    text = ' '.join(re.findall(r'[a-z0-9]+', text.lower()))
    if ('academic credit he form' in text or
            'section c credit transfer articulation block credit' in text):
        return 'credit'
    if ('enrolment strategy bachelor associate degree of information technology' in text or
            'section d credit transfer individual subjects crt' in text):
        return 'strategy'
    return None


def credit_document_priority(path):
    name = path.stem.lower()
    if re.search(r'credit[\s_-]*\(\s*he\s*\)', name):
        signed = re.search(r'(?<![a-z])signed(?![a-z])', name) and not re.search(r'not[\s_-]+signed|un[\s_-]*signed', name)
        return 0 if signed else 1
    if 'credit' in name:
        return 2
    if re.search(r'enrolment[\s_-]+strategy', name):
        return 3
    return 4 if path.suffix.lower() in {'.doc', '.docx'} else 5


def prefer_newer_update(selected, candidates, read):
    if not selected:
        return selected
    name = Path(selected['path']).stem.lower()
    if not re.search(r'(?<![a-z])signed(?![a-z])', name) or re.search(r'not[\s_-]+signed|un[\s_-]*signed', name):
        return selected
    updates = sorted((candidate for candidate in candidates
                      if re.search(r'(?<![a-z])updat(?:e|ed)(?![a-z])', candidate['file'].stem, re.I)
                      and candidate['file'].stat().st_mtime > selected['modified']),
                     key=lambda candidate: -candidate['file'].stat().st_mtime)
    for candidate in updates:
        newer = read(candidate)
        if newer and newer['kind'] == selected['kind']:
            newer['selectionReason'] = 'Newer update/updated version supersedes the signed document'
            return newer
    return selected


@lru_cache(maxsize=1)
def credit_code_aliases():
    try:
        return json.loads((Path(__file__).resolve().parent.parent / 'semester-config.json').read_text(encoding='utf-8'))['oldCodes']
    except (OSError, KeyError, ValueError):
        return {}


def credit_signature(document):
    aliases = credit_code_aliases()
    codes = {aliases.get(code, code) for code in document.get('codes', [])}
    for equivalent in ({'USE101', 'USE201', 'USE202'}, {'USE101', 'USE102', 'USE201'}):
        if codes.intersection({'USE101', 'USE102', 'USE201', 'USE202', 'USE301'}) == equivalent:
            codes.difference_update(equivalent)
            codes.add('USE:three-equivalent-credits')
            break
    return codes


def credit_uncertainty(selected, candidates, read, warnings):
    verified = [document for candidate in candidates if (document := read(candidate))]
    paths = {str(candidate['file']) for candidate in candidates}
    failures = [warning for warning in warnings if warning['path'] in paths and (credit_document_priority(Path(warning['path'])) < 4 or 'image' in warning['reason'].lower())]
    reasons = []
    if selected and any(credit_signature(document) != credit_signature(selected) for document in verified):
        reasons.append('Content-verified documents contain different credit subject lists. The preferred document was selected using filename priority and modification dates; confirm which version is approved.')
    if selected and selected.get('selectionReason'):
        reasons.append('A newer update/updated document was selected instead of a signed version. Confirm that the newer credit allocation is approved.')
    if failures:
        reasons.append('One or more candidate documents could not be read or confirmed as the expected form. Check them before relying on the selected alternative.')
    if any(document.get('imageNote') for document in verified) or any('image' in failure['reason'].lower() for failure in failures):
        reasons.append('Some document images or scanned pages could not be read as text. OCR was not performed; check the original images manually.')
    if not reasons:
        return None
    documents = [{key: document.get(key) for key in ('path', 'codes', 'kind', 'modified', 'imageNote')} for document in verified]
    seen = {document['path'] for document in documents}
    for failure in failures:
        if failure['path'] not in seen:
            documents.append({'path': failure['path'], 'note': failure['reason']})
            seen.add(failure['path'])
    folder = Path(selected['path']).parent if selected else candidates[0]['file'].parent
    return {'reasons': reasons, 'selected': selected['path'] if selected else '', 'folder': str(folder.resolve()), 'documents': documents}


def document_image_note(path, text):
    if path.suffix.lower() == '.doc':
        return LEGACY_IMAGE_NOTES.get(str(path), '')
    if path.suffix.lower() == '.docx':
        with zipfile.ZipFile(path) as archive:
            root = ET.fromstring(archive.read('word/document.xml'))
            if root.findall('.//{*}blip') and not CODE.search(text):
                return 'Embedded images are present but no subject codes could be read as text. Credit details may be in unreadable images; OCR was not performed.'
    if path.suffix.lower() == '.pdf':
        from pypdf import PdfReader
        pages, image_pages = [], []
        for number, page in enumerate(PdfReader(path).pages, 1):
            if len(page.images):
                image_pages.append(str(number))
                if len(re.sub(r'\s+', '', page.extract_text() or '')) < 30:
                    pages.append(str(number))
        if pages:
            return f'PDF pages {", ".join(pages)} contain images with little or no readable text. Their image content could not be read; OCR was not performed.'
        if image_pages and not CODE.search(text):
            return f'Images occur on PDF pages {", ".join(image_pages)}, but no subject codes could be read as text. Check credit details in the images; OCR was not performed.'
    return ''


def document_text(path, identify=False):
    if path.suffix.lower() == '.doc':
        # Convert a read-only legacy Word document to a disposable DOCX copy.
        with tempfile.TemporaryDirectory() as directory:
            converted = Path(directory) / 'credit.docx'
            script = '''$ErrorActionPreference='Stop'; $word=$null; $doc=$null
try {
  $word=New-Object -ComObject Word.Application
  $word.Visible=$false; $word.DisplayAlerts=0; $word.AutomationSecurity=3
  $doc=$word.Documents.Open($env:CT_READ_SOURCE,$false,$true,$false)
  $doc.SaveAs2($env:CT_READ_COPY,16)
} finally { if($doc){$doc.Close(0)}; if($word){$word.Quit()} }'''
            subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script],
                           env={**os.environ, 'CT_READ_SOURCE': str(path.resolve()), 'CT_READ_COPY': str(converted)},
                           check=True, capture_output=True, timeout=60,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            text = document_text(converted, identify=identify)
            if identify:
                LEGACY_IMAGE_NOTES[str(path)] = document_image_note(converted, text)
            return text
    if path.suffix.lower() == '.docx':
        with zipfile.ZipFile(path) as archive:
            root = ET.fromstring(archive.read('word/document.xml'))
            if identify:
                parts = [root] + [ET.fromstring(archive.read(name)) for name in archive.namelist()
                                  if re.fullmatch(r'word/header\d+\.xml', name)]
                return '\n'.join(''.join(node.itertext()) for part in parts for node in part.findall('.//{*}p'))
            # Word formatting runs may split a code (e.g. BIT10 + 6); do not add spaces.
            # Credit tables have eight cells. Ignore merged comment rows that
            # mention codes without proposing those subjects for credit.
            for table in root.findall('.//{*}tbl'):
                if any(len(row.findall('./{*}tc')) == 8 for row in table.findall('./{*}tr')):
                    for row in list(table.findall('./{*}tr')):
                        if len(row.findall('./{*}tc')) != 8:
                            table.remove(row)
            return '\n'.join(''.join(text.text or '' for text in node.findall('.//{*}t')) for node in root.findall('.//{*}p'))
    if path.suffix.lower() == '.pdf':
        from pypdf import PdfReader
        reader = PdfReader(path)
        if identify:
            return '\n'.join(page.extract_text() or '' for page in reader.pages)
        import pdfplumber
        pages = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                ignored = []
                for table in page.find_tables():
                    if any(len([cell for cell in row.cells if cell]) == 8 for row in table.rows):
                        ignored.extend(row.bbox for row in table.rows if len([cell for cell in row.cells if cell]) != 8)
                filtered = page.filter(lambda obj: not any(
                    box[0] <= (obj.get('x0', -1) + obj.get('x1', -1)) / 2 <= box[2]
                    and box[1] <= (obj.get('top', -1) + obj.get('bottom', -1)) / 2 <= box[3]
                    for box in ignored))
                pages.append(filtered.extract_text() or '')
        text = '\n'.join(pages)
        # Some forms keep entered values in fields rather than page text.
        return text + '\n' + '\n'.join(str(field.get('/V', '')) for field in (reader.get_fields() or {}).values())
    return path.read_text(encoding='utf-8-sig', errors='replace')


def scan(roots):
    import logging
    logging.getLogger('pypdf').setLevel(logging.ERROR)
    candidates, warnings = defaultdict(list), []
    for root in roots:
        if not root.exists():
            warnings.append({'path': str(root), 'reason': 'Folder not found'})
            continue
        for path in root.rglob('*'):
            if not path.is_file() or path.name.startswith('~$') or path.suffix.lower() not in {'.doc', '.docx', '.pdf', '.txt'}:
                continue
            name = path.stem.lower()
            amendment = bool(re.search(r'amend\s+or\s+reverse\s+credit', name))
            rank = credit_document_priority(path)
            if not amendment and path.suffix.lower() == '.txt':
                continue
            parts = [*reversed(path.parent.parts), path.name]
            identity = next((re.match(r'^([sS]?\d{7})(?:\D|$)', part) for part in parts if re.match(r'^([sS]?\d{7})(?:\D|$)', part)), None)
            if identity:
                candidates[identity[1].lstrip('sS')].append({'file': path, 'rank': rank, 'amendment': amendment})
    review = {}
    def read_uncached(candidate):
        path=candidate['file']
        try:
            kind = None
            image_note = ''
            if not candidate['amendment']:
                identity_text = document_text(path, identify=True)
                image_note = document_image_note(path, identity_text)
                kind = credit_document_kind(identity_text)
                expected = 'credit' if candidate['rank'] < 3 else 'strategy' if candidate['rank'] == 3 else None
                if not kind or expected and kind != expected:
                    if candidate['rank'] < 4:
                        warnings.append({'path':str(path),'reason':'Filename suggests a credit form or strategy, but its required content identifiers were not found; trying another document. '+image_note})
                    elif image_note:
                        warnings.append({'path':str(path),'reason':image_note})
                    return None
            text=document_text(path)
            codes=sorted({re.sub(r'\s+', '', code.upper()) for code in CODE.findall(text)})
            if not codes:
                warnings.append({'path':str(path),'reason':'No readable subject codes; may be a blank form or scanned document. '+image_note})
                return None
            description=describe_amendment(text,codes) if candidate['amendment'] else ''
            return {'path':str(path),'codes':codes,'amendment':candidate['amendment'],'description':description,'rank':candidate['rank'],'kind':kind,'modified':path.stat().st_mtime,'imageNote':image_note}
        except Exception as error:
            warnings.append({'path':str(path),'reason':str(error)})
            return None
    read_cache = {}
    def read(candidate):
        key = str(candidate['file'])
        if key not in read_cache:
            read_cache[key] = read_uncached(candidate)
        return read_cache[key]
    for student_id, documents in candidates.items():
        normal=sorted((doc for doc in documents if not doc['amendment']),key=lambda doc:(doc['rank'],-doc['file'].stat().st_mtime))
        proposed=None
        for candidate in normal:
            proposed=read(candidate)
            if proposed:break
        proposed=prefer_newer_update(proposed, normal, read)
        uncertainty=credit_uncertainty(proposed, normal, read, warnings)
        amendments=[result for candidate in sorted((doc for doc in documents if doc['amendment']),key=lambda doc:doc['file'].stat().st_mtime) if (result:=read(candidate))]
        if proposed or amendments or uncertainty:review[student_id]={'proposed':proposed,'amendments':amendments,'uncertainty':uncertainty}
    return review,warnings


def classify_folder(folder):
    """Choose content-verified documents for the local Open/Move helper, including blank forms."""
    result = {'creditDocument': '', 'strategyDocument': '', 'warnings': []}
    documents = sorted((path for path in folder.iterdir() if path.is_file() and
                        not path.name.startswith('~$') and path.suffix.lower() in {'.doc', '.docx', '.pdf'} and
                        not re.search(r'amend\s+or\s+reverse\s+credit', path.stem, re.I)),
                       key=lambda path: (credit_document_priority(path), -path.stat().st_mtime))
    candidates = [{'file': path, 'rank': credit_document_priority(path)} for path in documents]
    selected = {'creditDocument': None, 'strategyDocument': None}
    def read_uncached(candidate):
        path = candidate['file']
        try:
            rank = candidate['rank']
            identity_text = document_text(path, identify=True)
            image_note = document_image_note(path, identity_text)
            kind = credit_document_kind(identity_text)
            if not kind or rank < 3 and kind != 'credit' or rank == 3 and kind != 'strategy':
                if rank < 4:
                    result['warnings'].append({'path':str(path),'reason':'Filename suggests a credit form or strategy, but its required content identifiers were not found; trying another document. '+image_note})
                elif image_note:
                    result['warnings'].append({'path':str(path),'reason':image_note})
                return None
            return {'path': str(path.resolve()), 'kind': kind, 'modified': path.stat().st_mtime, 'imageNote': image_note,
                    'codes': sorted({re.sub(r'\s+', '', code.upper()) for code in CODE.findall(document_text(path))})}
        except Exception as error:
            result['warnings'].append({'path': str(path), 'reason': str(error)})
            return None
    cache = {}
    def read(candidate):
        key = str(candidate['file'])
        if key not in cache:
            cache[key] = read_uncached(candidate)
        return cache[key]
    for candidate in candidates:
        verified = read(candidate)
        if not verified:
            continue
        key = 'creditDocument' if verified['kind'] == 'credit' else 'strategyDocument'
        if not selected[key]:
            selected[key] = verified
        if all(selected.values()):
            break
    for key, document in selected.items():
        document = prefer_newer_update(document, candidates, read)
        selected[key] = document
        if document:
            result[key] = document['path']
    result['uncertainty'] = credit_uncertainty(selected['creditDocument'] or selected['strategyDocument'], candidates, read, result['warnings'])
    return result


def xml_value(cell, strings):
    if cell is None:
        return ''
    value = cell.findtext('m:v', '', NS)
    if cell.get('t') == 's':
        return strings[int(value)] if value else ''
    if cell.get('t') == 'inlineStr':
        return ''.join(cell.find('m:is', NS).itertext())
    return value


def column_number(name):
    value = 0
    for letter in name:
        value = value * 26 + ord(letter) - 64
    return value


def column_name(number):
    result = ''
    while number:
        number, remainder = divmod(number - 1, 26)
        result = chr(65 + remainder) + result
    return result


def prepare(source, roots, output, apply=False, review_path=None, credits_only=False):
    if review_path:
        previous=json.loads(review_path.read_text(encoding='utf-8'))
        review,warnings=previous['review'],previous['warnings']
        for entry in review.values():
            for document in ([entry['proposed']] if entry['proposed'] else []) + entry['amendments']:
                path=Path(document['path'])
                if not path.exists() or path.stat().st_mtime!=document['modified']:
                    raise RuntimeError('A reviewed document changed; rerun the scan without --review')
                if document['amendment']:
                    document['description']=describe_amendment(document_text(path),document['codes'])
    else:
        review, warnings = scan(roots)
    original_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    with zipfile.ZipFile(source) as archive:
        workbook = ET.fromstring(archive.read('xl/workbook.xml'))
        rels = {entry.get('Id'): entry.get('Target') for entry in ET.fromstring(archive.read('xl/_rels/workbook.xml.rels'))}
        paths = {entry.get('name'): 'xl/' + rels[entry.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')].removeprefix('/xl/').lstrip('/') for entry in workbook.find('m:sheets', NS)}
        strings = [''.join(node.itertext()) for node in ET.fromstring(archive.read('xl/sharedStrings.xml'))]
        crt = ET.fromstring(archive.read(paths['CRT']))
        cells = {'CRT': {}, 'EmailLists': {}}
        labels = ['Proposed credit codes', 'Credit document', 'Amendment codes', 'Amendment document', 'Credits uncertainty']
        header = crt.find("m:sheetData/m:row[@r='7']", NS)
        headers = {column_number(re.sub(r'\d+', '', cell.get('r'))): xml_value(cell, strings).strip() for cell in header} if header is not None else {}
        occupied = {number for number, value in headers.items() if value}
        review_number = next((number for number, value in headers.items() if value == 'Review Student ID'), None)
        existing_outputs = {label: next((number for number, value in headers.items() if value == label and (review_number is None or number < review_number)), None) for label in labels}
        cursor = max(18, max((number for number in occupied if review_number is None or number < review_number), default=17) + 1)
        outputs = []
        for label in labels:
            number = existing_outputs[label]
            if number is None:
                while cursor in occupied:
                    cursor += 1
                if review_number is not None and cursor >= review_number:
                    raise RuntimeError('No free credit-review output column before the by-ID lookup data; review the CRT sheet layout.')
                number = cursor
                occupied.add(number)
                cursor += 1
            outputs.append(column_name(number))
        if review_number is None:
            review_number = max(column_number(column) for column in outputs) + 1
        lookup = [column_name(review_number)]
        occupied.add(review_number)
        cursor = review_number + 1
        for label in labels:
            number = next((number for number, value in headers.items() if number > review_number and value == label), None)
            if number is None:
                while cursor in occupied:
                    cursor += 1
                number = cursor
                occupied.add(number)
                cursor += 1
            lookup.append(column_name(number))
        for column, label in zip(outputs, labels):
            cells['CRT'][column + '7'] = {'value': label}
        matched = set()
        # Discover columns by header so an inserted Links column cannot shift histories or destroy links.
        for column, label in zip(lookup, ['Review Student ID'] + labels):
            cells['CRT'][column+'7']={'value':label}
        review_values = {}
        for number, (student_id, entry) in enumerate(sorted(review.items()), 8):
            proposed=entry['proposed'];amendments=entry['amendments']
            values = [student_id, ', '.join(proposed['codes']) if proposed else '', proposed['path'] if proposed else '', '\n'.join(doc['description'] for doc in amendments), '\n'.join(doc['path'] for doc in amendments), json.dumps(entry['uncertainty']) if entry.get('uncertainty') else '']
            review_values[student_id] = values[1:]
            for column, value in zip(lookup, values):
                cells['CRT'][column+str(number)]={'value':value}
        lookup_end=max(8,len(review)+7)
        for row in crt.findall('m:sheetData/m:row', NS):
            number=int(row.get('r'))
            if (number>lookup_end or not review) and row.find(f"m:c[@r='{lookup[0]}{number}']",NS) is not None:
                for column in lookup:
                    cells['CRT'][column+str(number)]={'value':''}
        for row in crt.findall('m:sheetData/m:row', NS):
            number = int(row.get('r'))
            if number < 8:
                continue
            student_id = xml_value(row.find(f"m:c[@r='D{number}']", NS), strings).lstrip('sS').zfill(7)
            data = review.get(student_id)
            if data:
                matched.add(student_id)
            # Populate every student-ID row, including blank/uncached ID formulas.
            if row.find(f"m:c[@r='D{number}']", NS) is not None:
                for column, source_column, cached_value in zip(outputs,lookup[1:],review_values.get(student_id,['']*len(labels))):
                    cells['CRT'][column+str(number)]={'formula':f'=IF(D{number}="","",_xlfn.XLOOKUP(TEXT(IFERROR(--D{number},0),"0000000"),${lookup[0]}$8:${lookup[0]}${lookup_end},${source_column}$8:${source_column}${lookup_end},"",0))', 'value':cached_value}
        # Use the existing mailing semester: it already points to the previous regular term.
        graduate = 'RB_Mail_GraduatedLastSemester'
        recipient_formula = '=_xlfn.LET(_xlpm.keep,(ST_ID<>"")*(IFERROR(--ST_CPEarned,0)>=288)*(ST_LastSemester=MailingSemester)*ISNA(_xlfn.XMATCH(ST_ID,RB_ExcludedIDs,0)),_xlpm.raw,_xlfn.VSTACK(_xlfn._xlws.FILTER(_xlfn.ANCHORARRAY(StudentWorkings!$K$5),_xlpm.keep,""),_xlfn._xlws.FILTER(_xlfn.ANCHORARRAY(StudentWorkings!$J$5),_xlpm.keep,"")),_xlpm.mail,_xlfn.UNIQUE(UN_NormalizeMail(_xlpm.raw)),_xlfn._xlws.FILTER(_xlpm.mail,(_xlpm.mail<>"")*ISNUMBER(SEARCH("@",_xlpm.mail))*ISNA(_xlfn.XMATCH(_xlpm.mail,RB_ExcludedEmails,0)),""))'
        cells['EmailLists'].update({
            'B34': {'value': 'Graduated last regular semester – institute + primary emails'},
            'C34': {'formula': f'=IF(SUM(--({graduate}<>""))=0,"",_xlfn.TEXTJOIN("; ",TRUE,{graduate})&";")'},
            'D34': {'formula': f'=_xlfn.LET(_xlpm.keys,_xlfn.UNIQUE(UN_RecipientKeys({graduate})),SUM(--(_xlfn._xlws.FILTER(_xlpm.keys,_xlpm.keys<>"","")<>"")))'},
            'E34': {'formula': f'=IF(C34="",0,ROWS({graduate}))'},
            'F34': {'formula': f'=_xlfn.LET(_xlpm.keys,_xlfn.UNIQUE(UN_RecipientKeys({graduate})),_xlfn.TEXTJOIN(", ",TRUE,UN_DisplayKeys(_xlfn._xlws.FILTER(_xlpm.keys,_xlpm.keys<>"",""))))'},
            'G34': {'value': 'At least 288 earned credit points; latest study semester equals the previous regular mailing semester. Course status need not be C: many completers still show E. Includes students who needed a final core subject despite already having 288 points. Excludes mail opt-outs; confirm award conferral separately.'},
            'AD33': {'value': 'Graduated last regular semester recipient addresses'},
            'AD34': {'formula': recipient_formula},
            'AA5': {'formula': '="Graduated: "&B34&" ("&D34&" students)"'}, 'AB5': {'formula': '=ROW(B34)'},
            'AA58': {'formula': '="Checks: "&B6&" ("&D6&" students)"'}, 'AB58': {'formula': '=ROW(B6)'},
        })
        if credits_only:
            cells.pop('EmailLists')
        report = {'input': str(source), 'sha256': original_hash, 'matched_students': len(matched),
                  'unmatched_students': sorted(set(review) - matched), 'review': review, 'warnings': warnings}
        output.parent.mkdir(parents=True, exist_ok=True)
        output.with_suffix('.review.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        if not apply:
            return report
        if source.resolve() == output.resolve():
            raise ValueError('Output must differ from the source workbook')
        if source.with_name('~$' + source.name).exists():
            raise RuntimeError('Save and close the workbook before preparing an updated copy')
        scratch = Path(tempfile.mkdtemp(prefix='credit-review-cells-'))
        payload, fragment = scratch / 'cells.json', scratch / 'cells.xlsx'
        payload.write_text(json.dumps(cells), encoding='utf-8')
        runtime_node = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
        if credits_only:
            # The refresh helper needs only a sparse cell patch, without a Node
            # or artifact-runtime installation on the enrolment officer's PC.
            with zipfile.ZipFile(fragment, 'w') as patch_zip:
                for index, (name, patch) in enumerate(cells.items(), 1):
                    sheet_patch = ET.Element('{'+NS['m']+'}worksheet', nsmap={None: NS['m']})
                    data = ET.SubElement(sheet_patch, '{'+NS['m']+'}sheetData')
                    patch_rows = {}
                    for address, entry in patch.items():
                        number = int(re.search(r'\d+', address)[0])
                        if number not in patch_rows:
                            patch_rows[number] = ET.SubElement(data, '{'+NS['m']+'}row', r=str(number))
                        cell = ET.SubElement(patch_rows[number], '{'+NS['m']+'}c', r=address)
                        if entry.get('formula'):
                            ET.SubElement(cell, '{'+NS['m']+'}f').text = entry['formula'].lstrip('=')
                        else:
                            cell.set('t', 'inlineStr')
                            ET.SubElement(ET.SubElement(cell, '{'+NS['m']+'}is'), '{'+NS['m']+'}t').text = str(entry.get('value', ''))
                    patch_zip.writestr(f'xl/worksheets/sheet{index}.xml', ET.tostring(sheet_patch))
        else:
            subprocess.run([str(runtime_node), str(Path(__file__).with_name('credit-review-cells.mjs')), str(payload), str(fragment)], check=True, capture_output=True, text=True)
        changes = {}
        with zipfile.ZipFile(fragment) as authored:
            new_strings = [''.join(node.itertext()) for node in ET.fromstring(authored.read('xl/sharedStrings.xml'))] if 'xl/sharedStrings.xml' in authored.namelist() else []
            for index, (name, patch) in enumerate(cells.items(), 1):
                root = ET.fromstring(archive.read(paths[name]))
                data = root.find('m:sheetData', NS)
                rows = {int(row.get('r')): row for row in data}
                additions = ET.fromstring(authored.read(f'xl/worksheets/sheet{index}.xml'))
                for new in additions.findall('m:sheetData/m:row/m:c', NS):
                    address = new.get('r')
                    if address not in patch:
                        continue
                    number = int(re.search(r'\d+', address)[0])
                    row = rows.get(number)
                    if row is None:
                        row = ET.SubElement(data, '{' + NS['m'] + '}row', r=str(number)); rows[number] = row
                    old = row.find(f"m:c[@r='{address}']", NS)
                    fallback=row.find(f"m:c[@r='{'Q' if number==7 else 'B'}{number}']",NS) if name=='CRT' else root.find(f"m:sheetData/m:row[@r='10']/m:c[@r='{re.sub(r'[0-9]','',address)}10']",NS)
                    style = old.get('s') if old is not None else fallback.get('s') if fallback is not None else None
                    if old is not None:
                        row.remove(old)
                    new = deepcopy(new)
                    # Browsers read cached values without running Excel formulas.
                    # Refresh calculates before this patch, so cache the scanned lookup result now.
                    if name == 'CRT' and patch[address].get('formula'):
                        new.set('t', 'str')
                        for value_node in list(new.findall('m:v', NS)):
                            new.remove(value_node)
                        ET.SubElement(new, '{'+NS['m']+'}v').text = str(patch[address].get('value', ''))
                    # Reuse this workbook's existing dynamic-array metadata. Without
                    # it Excel treats the new recipient spill as a legacy formula.
                    if name=='EmailLists' and address in {'AD34','C34','D34','E34','F34'} and 'xl/metadata.xml' in archive.namelist():
                        new.set('cm','1')
                        new.find('m:f',NS).attrib.update({'t':'array','aca':'1','ref':address+':'+address})
                    if new.get('t') == 's':
                        value = xml_value(new, new_strings)
                        for child in list(new): new.remove(child)
                        new.set('t', 'inlineStr'); ET.SubElement(ET.SubElement(new, '{'+NS['m']+'}is'), '{'+NS['m']+'}t').text = value
                    if style:
                        new.set('s', style)
                    else:
                        new.attrib.pop('s', None)
                    row.append(new)
                    row[:] = sorted(row, key=lambda cell: (len(re.sub(r'\d','',cell.get('r',''))), re.sub(r'\d','',cell.get('r',''))))
                data[:] = sorted(data, key=lambda row: int(row.get('r')))
                if name == 'EmailLists':
                    root.find('m:dimension', NS).set('ref', 'B1:AD663')
                else:
                    last_column=column_name(max(max(headers,default=1),column_number(re.sub(r'\d+', '', root.find('m:dimension', NS).get('ref').split(':')[-1])),*(column_number(column) for column in lookup)))
                    root.find('m:dimension', NS).set('ref', 'A1:'+last_column+str(max(max(rows,default=7),lookup_end)))
                changes[paths[name]] = ET.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
        names = workbook.find('m:definedNames', NS)
        for name, target in ([] if credits_only else [(graduate, '_xlfn.ANCHORARRAY(EmailLists!$AD$34)'), ('ChaserBatchLabels', 'EmailLists!$AA$4:$AA$58'), ('ChaserBatchRows', 'EmailLists!$AB$4:$AB$58')]):
            entry = names.find(f"m:definedName[@name='{name}']", NS)
            if entry is None: entry = ET.SubElement(names, '{'+NS['m']+'}definedName', name=name)
            entry.text = target
        calc = workbook.find('m:calcPr', NS)
        if calc is not None: calc.set('fullCalcOnLoad', '1'); calc.set('forceFullCalc','1')
        changes['xl/workbook.xml'] = ET.tostring(workbook, xml_declaration=True, encoding='UTF-8', standalone=True)
        # Keep every untouched ZIP part verbatim, including queries, table definitions and formulas.
        with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as destination:
            for entry in archive.infolist():
                destination.writestr(entry.filename, changes.get(entry.filename, archive.read(entry.filename)))
        if hashlib.sha256(source.read_bytes()).hexdigest() != original_hash:
            output.unlink()
            raise RuntimeError('The source workbook changed during preparation; retry from the latest saved version')
    return report


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--classify-folder':
        print(json.dumps(classify_folder(Path(sys.argv[2]))))
        sys.exit(0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workbook', type=Path)
    parser.add_argument('--root', type=Path, action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--review', type=Path, help='Reuse an unchanged review report instead of rescanning')
    parser.add_argument('--credits-only', action='store_true', help='Refresh only the proposed-credit and amendment cells')
    args = parser.parse_args()
    report = prepare(args.workbook, args.root, args.output, args.apply, args.review, args.credits_only)
    print(json.dumps({'matched_students': report['matched_students'], 'unmatched_students': len(report['unmatched_students']), 'warnings': len(report['warnings']), 'updated_copy': str(args.output) if args.apply else None}))
