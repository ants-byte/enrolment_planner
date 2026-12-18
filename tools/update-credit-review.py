"""Review synced credit forms and prepare a small, lossless enrolment-workbook patch.

Default: read only, writes a private review JSON beside the requested output.
--apply: writes a NEW workbook; never overwrites the input. Run after Refresh All
to refresh the proposed-credit and amendment columns from the synced documents.
"""
import argparse
from collections import defaultdict
from copy import deepcopy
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
            return document_text(converted, identify=identify)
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
    def read(candidate):
        path=candidate['file']
        try:
            kind = None
            if not candidate['amendment']:
                kind = credit_document_kind(document_text(path, identify=True))
                expected = 'credit' if candidate['rank'] < 3 else 'strategy' if candidate['rank'] == 3 else None
                if not kind or expected and kind != expected:
                    if candidate['rank'] < 4:
                        warnings.append({'path':str(path),'reason':'Filename suggests a credit form or strategy, but its required content identifiers were not found; trying another document'})
                    return None
            text=document_text(path)
            codes=sorted({re.sub(r'\s+', '', code.upper()) for code in CODE.findall(text)})
            if not codes:
                warnings.append({'path':str(path),'reason':'No readable subject codes; may be a blank form or scanned PDF'})
                return None
            description=describe_amendment(text,codes) if candidate['amendment'] else ''
            return {'path':str(path),'codes':codes,'amendment':candidate['amendment'],'description':description,'rank':candidate['rank'],'kind':kind,'modified':path.stat().st_mtime}
        except Exception as error:
            warnings.append({'path':str(path),'reason':str(error)})
            return None
    for student_id, documents in candidates.items():
        normal=sorted((doc for doc in documents if not doc['amendment']),key=lambda doc:(doc['rank'],-doc['file'].stat().st_mtime))
        proposed=None
        for candidate in normal:
            proposed=read(candidate)
            if proposed:break
        amendments=[result for candidate in sorted((doc for doc in documents if doc['amendment']),key=lambda doc:doc['file'].stat().st_mtime) if (result:=read(candidate))]
        if proposed or amendments:review[student_id]={'proposed':proposed,'amendments':amendments}
    return review,warnings


def classify_folder(folder):
    """Choose content-verified documents for the local Open/Move helper, including blank forms."""
    result = {'creditDocument': '', 'strategyDocument': '', 'warnings': []}
    documents = sorted((path for path in folder.iterdir() if path.is_file() and
                        not path.name.startswith('~$') and path.suffix.lower() in {'.doc', '.docx', '.pdf'} and
                        not re.search(r'amend\s+or\s+reverse\s+credit', path.stem, re.I)),
                       key=lambda path: (credit_document_priority(path), -path.stat().st_mtime))
    for path in documents:
        try:
            rank = credit_document_priority(path)
            kind = credit_document_kind(document_text(path, identify=True))
            if not kind or rank < 3 and kind != 'credit' or rank == 3 and kind != 'strategy':
                continue
            key = 'creditDocument' if kind == 'credit' else 'strategyDocument'
            if not result[key]:
                result[key] = str(path.resolve())
            if result['creditDocument'] and result['strategyDocument']:
                break
        except Exception as error:
            result['warnings'].append({'path': str(path), 'reason': str(error)})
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
        for column, label in zip('RSTU', ['Proposed credit codes', 'Credit document', 'Amendment codes', 'Amendment document']):
            cells['CRT'][column + '7'] = {'value': label}
        matched = set()
        # Store scan data by ID outside the Power Query table. Lookups stay aligned
        # if Refresh All reorders its rows; proposed credits are never approved here.
        for column, label in zip(['W','X','Y','Z','AA'], ['Review Student ID','Proposed credit codes','Credit document','Amendment codes','Amendment document']):
            cells['CRT'][column+'7']={'value':label}
        for number, (student_id, entry) in enumerate(sorted(review.items()), 8):
            proposed=entry['proposed'];amendments=entry['amendments']
            for column, value in zip(['W','X','Y','Z','AA'], [student_id, ', '.join(proposed['codes']) if proposed else '', proposed['path'] if proposed else '', '\n'.join(doc['description'] for doc in amendments), '\n'.join(doc['path'] for doc in amendments)]):
                cells['CRT'][column+str(number)]={'value':value}
        lookup_end=max(8,len(review)+7)
        for row in crt.findall('m:sheetData/m:row', NS):
            number=int(row.get('r'))
            if number>lookup_end and row.find(f"m:c[@r='W{number}']",NS) is not None:
                for column in ['W','X','Y','Z','AA']:
                    cells['CRT'][column+str(number)]={'value':''}
        for row in crt.findall('m:sheetData/m:row', NS):
            number = int(row.get('r'))
            if number < 8:
                continue
            student_id = xml_value(row.find(f"m:c[@r='D{number}']", NS), strings).lstrip('sS').zfill(7)
            data = review.get(student_id)
            proposed = data.get('proposed') if data else None
            amendments = data.get('amendments', []) if data else []
            if data:
                matched.add(student_id)
            if re.fullmatch(r'\d{7}',student_id) and student_id!='0000000':
                for column, source_column in zip('RSTU',['X','Y','Z','AA']):
                    cells['CRT'][column+str(number)]={'formula':f'=IF(D{number}="","",_xlfn.XLOOKUP(TEXT(IFERROR(--D{number},0),"0000000"),$W$8:$W${lookup_end},${source_column}$8:${source_column}${lookup_end},"",0))'}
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
                    root.find('m:dimension', NS).set('ref', 'A1:AA'+str(max(max(rows,default=7),lookup_end)))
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
