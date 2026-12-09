"""Check semester file-write boundaries without Word, network access or live documents."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

WORKSPACE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('semester_updater', WORKSPACE/'tools/update-semester-dates.py')
updater = importlib.util.module_from_spec(spec)
spec.loader.exec_module(updater)


class SemesterJsonSettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = (WORKSPACE/'tmp').resolve()
        self.tmp.mkdir(exist_ok=True)
        self.root = Path(tempfile.mkdtemp(prefix='semester-json-check-', dir=self.tmp)).resolve()
        self.base = self.root/'Enrol 27_S1'/'Enrolment System'
        self.site = self.base/'site'
        self.site.mkdir(parents=True)
        self.config = json.loads((WORKSPACE/'semester-config.json').read_text(encoding='utf-8-sig'))
        self.config['semesterStartEmails'] = {
            'attachmentsFolder': 'Enrolment System/Custom welcome pack',
            'attachmentsByGroup': {'diploma': ['Guide.pdf'], 'fmp': ['FMP.docx'], 'new': ['Guide.pdf']},
        }
        (self.site/'semester-config.json').write_text(json.dumps(self.config), encoding='utf-8')
        for name in ('index.html', 'script.js', 'styles.css', 'mcp-worker.mjs', 'mcp-information.mjs',
                     'tools/update-semester-dates.py', 'tools/enrol-protocol/enrol-protocol-launcher.ps1'):
            path = self.site/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('<p>Classes begin Monday, 20 July 2026.</p>', encoding='utf-8')
        (self.base/'Enrolment Data and Tracking.xlsx').write_bytes(b'Existence-check fixture, not opened.')
        supporting = self.base.parent/'Supporting Documents'
        supporting.mkdir()
        (supporting/'Important Points_HEBSIT.pdf').write_bytes(b'Existence-check fixture, not opened.')
        self.email = self.base/'Email Scripts.htm'
        self.email.write_text('<html><p>Classes begin Monday, 20 July 2026.</p></html>', encoding='utf-8')
        (self.base/'Email Scripts.htm.bak').write_bytes(self.email.read_bytes())
        self.pack = updater.attachment_folder(self.config, self.base)
        self.pack.mkdir()
        for name in ('Guide.docx', 'FMP.docx'):
            with zipfile.ZipFile(self.pack/name, 'w') as document:
                document.writestr('word/document.xml', '<w:document xmlns:w="urn:fixture"><w:body><w:p><w:r><w:t>Start date: Monday, 20 July 2026</w:t></w:r></w:p></w:body></w:document>')
        self.calendar = self.root/'calendar.html'
        self.calendar.write_text('<h2>2027 Higher Education Calendar</h2><table><tr><th>Semester 1, 2027</th></tr><tr><td>Start</td><td>Monday, 22 February 2027</td></tr><tr><td>Census</td><td>Friday, 19 March 2027</td></tr><tr><td>End</td><td>Friday, 28 May 2027</td></tr></table>', encoding='utf-8')
        codes = [code for code in self.config['subjects'] if code.startswith('BIT') and code not in self.config['subjectsRunning']['semester2Only']]
        request = {'semester': '2027-S1', 'enrolment-open': '2027-01-20',
                   'timetable': 'Code\tDay\tTime\tRoom\tLecturer\n' + '\n'.join(code+'\tMonday\tAM\tTBA\tTBA' for code in codes)}
        self.request = self.root/'request.json'
        self.request.write_text(json.dumps(request), encoding='utf-8')
        self.code_hashes = {p: self.digest(p) for p in self.site.rglob('*') if p.is_file() and p.name != 'semester-config.json'}

    def tearDown(self):
        self.root.relative_to(self.tmp)
        self.assertNotEqual(self.root, self.tmp)
        shutil.rmtree(self.root)

    @staticmethod
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def run_update(self, output, apply=False, expected=None, exporter=None):
        args = ['update-semester-dates.py', '--site', str(self.site), '--enrolment-system', str(self.base),
                '--calendar-html', str(self.calendar), '--today', '2026-12-08', '--request-json', str(self.request), '--output', str(output)]
        if apply:
            args.append('--apply')
        if expected:
            args += ['--expected-report', str(expected)]
        with patch.object(sys, 'argv', args), patch.object(updater, 'export_pdfs', exporter):
            updater.main()
        return json.loads((output/'report.json').read_text(encoding='utf-8'))

    def test_only_json_and_correspondence_change(self):
        preview = self.run_update(self.root/'preview')
        changed = {Path(item['path']) for item in preview['files']}
        self.assertEqual(changed, {self.site/'semester-config.json', self.email, self.pack/'Guide.docx', self.pack/'FMP.docx'})
        self.assertFalse(preview['blockers'])

        def export_mock(documents):
            for document in documents:
                document.with_suffix('.pdf').write_bytes(b'%PDF-rendering-is-mocked\n' + b'x'*128)

        self.run_update(self.root/'apply', True, self.root/'preview'/'report.json', export_mock)
        config = json.loads((self.site/'semester-config.json').read_text(encoding='utf-8'))
        self.assertEqual(config['semesterDetails']['semester_Start_Date'], '22/02/2027')
        self.assertEqual(config['semesterDetails']['census_Date'], '19/03/2027')
        self.assertEqual(config['semesterStartEmails']['attachmentsByGroup']['fmp'], ['FMP.pdf'])
        self.assertIn('22 February 2027', self.email.read_text(encoding='utf-8-sig'))
        self.assertIn('20 July 2026', (self.base/'Email Scripts.htm.bak').read_text())
        for path, digest in self.code_hashes.items():
            self.assertEqual(self.digest(path), digest, str(path))
        self.assertTrue((self.pack/'FMP.pdf').is_file())
        with zipfile.ZipFile(self.pack/'FMP.docx') as document:
            self.assertIn(b'22 February 2027', document.read('word/document.xml'))

    def test_failed_export_does_not_commit_json_or_documents(self):
        before = {p: self.digest(p) for p in self.base.rglob('*') if p.is_file()}
        def fail_export(_):
            raise RuntimeError('Simulated Word export failure')
        with self.assertRaisesRegex(RuntimeError, 'Simulated Word export failure'):
            self.run_update(self.root/'failed', apply=True, exporter=fail_export)
        for path, digest in before.items():
            self.assertEqual(self.digest(path), digest, str(path))
        self.assertFalse((self.pack/'FMP.pdf').exists())

    def test_write_guard_rejects_site_code(self):
        for name in ('script.js', 'index.html', 'styles.css', 'mcp-worker.mjs', 'tools/update-semester-dates.py'):
            with self.assertRaisesRegex(ValueError, 'cannot rewrite site code'):
                updater.ensure_update_target(self.site/name, self.site/'semester-config.json', self.base, self.pack)


if __name__ == '__main__':
    unittest.main()
