const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const XLSX = require('../vendor/xlsx.full.min.js');

const main = fs.readFileSync(path.join(__dirname, '../script.js'), 'utf8');
const columns = ['Proposed_Credit_Codes', 'Credit_Document', 'Amendment_Codes', 'Amendment_Document'];
const normalizeHeader = value => String(value ?? '').toLowerCase().replace(/[^a-z0-9]/g, '');
const headers = [];
headers[3] = 'StudentID as String';
headers[17] = headers[23] = 'Proposed credit codes';
headers[18] = headers[24] = 'Credit document';
headers[19] = headers[25] = 'Amendment codes';
headers[20] = headers[26] = 'Amendment document';
headers[22] = 'Review Student ID';
const row = (leftId, rightId, leftCode, rightCode) => {
  const values = [];
  values[3] = leftId;
  values[17] = leftCode;
  values[18] = `${leftId} Credit (HE).docx`;
  values[19] = values[20] = 0;
  values[22] = rightId;
  values[23] = rightCode;
  values[24] = `${rightId} Credit Signed.docx`;
  values[25] = values[26] = 0;
  return values;
};
const workbook = { Sheets: { CRT: XLSX.utils.aoa_to_sheet([
  [], [], [], [], [], [], headers,
  row('1551312', '1560337', 'BIT112', 'BIT121'),
  row('1560337', '1551312', 'BIT121', 'BIT112'),
]) } };

for (const file of ['script.js', 'workbook-parser-worker.js']) {
  const source = fs.readFileSync(path.join(__dirname, '..', file), 'utf8');
  const context = vm.createContext({ XLSX, normalizeHeader,
    normalizeStudentId: value => String(value ?? '').replace(/^s/i, ''),
    buildStudentColumnKeyMap: () => Object.fromEntries(columns.map(key => [normalizeHeader(key), key])),
    getCellHyperlink: () => '', getGradeStatus: () => 'pass',
  });
  vm.runInContext(source.slice(source.indexOf('function enrichStudentRecords('), source.indexOf('function buildStudentRecordsFromWorkbook(')), context);
  vm.runInContext(main.slice(main.indexOf('function creditReviewDetails('), main.indexOf('function creditDocumentHref(')), context);
  const records = context.enrichStudentRecords(workbook, [
    { Student_IDs_Unique: '1560337', Given_Name: 'Elvis' },
    { Student_IDs_Unique: '1551312', Given_Name: 'Other' },
  ]);
  for (const [index, code] of ['BIT121', 'BIT112'].entries()) {
    const record = records[index], review = context.creditReviewDetails(record);
    assert.equal(review.proposed.join(','), code, `${file}: join proposed codes by review ID`);
    assert.equal(review.document, `${record.Student_IDs_Unique} Credit Signed.docx`);
    assert.equal(review.amendments, '', 'zero placeholders must not create amendment alerts');
    assert.equal(review.amendmentDocument, '');
    assert.equal(record.Detail_Sources.CRT['StudentID as String'], undefined, 'do not attach the neighbouring table identity');
  }
  assert.equal(context.creditReviewDetails({ Amendment_Codes: '0, 0', Credit_Document: '0' }).amendments, '');
}
console.log('Credit records stay aligned by student ID in both workbook readers; zero placeholders are ignored.');
