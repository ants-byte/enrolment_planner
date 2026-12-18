/* global XLSX */

const STUDENT_COLUMNS = [
  'Student_IDs_Unique',
  'In_AllResults',
  'In_CurrentStudents',
  'In_Deferred',
  'In_StrataApplications',
  'In_InternationalsAccepted',
  'In_AllInternationals',
  'In_Diploma',
  'Full_Name',
  'Family_Name',
  'Given_Name',
  'Primary_Email',
  'Institute_Email',
  'Secondary_Email',
  'Mobile',
  'DOB',
  'Nationality',
  'Visa_Type',
  'Funding_Source',
  'Accepted_Offered',
  'Intake_Start_Date',
  'Application_Status',
  'Application_Type',
  'International_Office_Notes',
  'FMP',
  'Suspended',
  'Suspended_Names',
  'Passed_subjects',
  'Results_List',
  'Failed_Count',
  'Credit_Points_Earned',
  'CRT_Location',
  'SharePoint_StudentForms',
  'SuppsAndHolds',
  'APR_APP',
  'APR_APP_Condition',
  'APR_APP_Attended',
  'Student_Flag',
  'Allow_Enrol?', 'Gender', 'USI', 'Landline', 'Residency', 'Country_of_Birth',
  'Passport', 'Term_Address', 'Credit_Points_Enrolled', 'Expected_Graduation_Date',
  'Proposed_Credit_Codes', 'Credit_Document', 'Amendment_Codes', 'Amendment_Document',
];
const STUDENT_COLUMN_ALIASES = {
  Student_IDs_Unique: ['Student ID', 'Student ID as String', 'Student IDs Unique', 'StudentID', 'Student_ID', 'Student Number'],
  Full_Name: ['Full Name', 'Full Names'],
  Family_Name: ['Family', 'Family Name', 'Family Names', 'Surname', 'Last Name'],
  Given_Name: ['Given', 'Given Name', 'Given Names', 'First Name'],
  USI: ['Verified USI'],
  Residency: ['Citizen/Residency Status (E358)'],
  DOB: ['Birth Date', 'Date of Birth'],
  Institute_Email: ['Institute Email Address'],
  Suspended: ['Suspension Flag'],
  Suspended_Names: ['Suspension Names'],
  Landline: ['Home Phone', 'Landline Phone'],
  Student_Flag: ['Student Flags'],
};

const COURSE_INFO_RANGES = [
  'Semester_Start_Date',
  'Census_Date',
  'Price_per_CSP_Unit',
  'Price_per_Unit',
  'CensusDate',
  'Credit_Points_Earned',
  'EndOfWeekTwoDate',
  'Countries_facing_troubles',
  'studentPool',
  'StudentPool',
  'Student_Pool',
];
const TRIAGE_MAX_COL_SCAN = 120;
const TRIAGE_MAX_PREVIEW_COLS = 12;
// Zero means no row truncation: the whole Triage roster must be read.
const TRIAGE_READ_MAX_ROWS = 0;
const SOURCE_READ_MAX_ROWS = 0;
const SOURCE_SHEET_NAMES = [
  'Results', 'StrataEnrolments', 'StudentsWebWorkings', 'Students', 'STUDENTS', 'students',
  'Info', 'INFO', 'info', 'Email Lists', 'EMAIL LISTS', 'email lists',
  'StudentFlags', 'STUDENTFLAGS', 'studentflags',
  'Student Flags', 'STUDENT FLAGS', 'student flags',
  'Student_Flags', 'STUDENT_FLAGS', 'student_flags',
  'Student notes', 'Student notes ts',
  'Applications', 'APP APR', 'APP APR History', 'EmailsAdd', 'EmailExclusions', 'InternationalOffice', 'Supps&Holds', 'CRT',
  'EmailLists', 'Email&PhoneChaser', 'Stats', 'Triage',
];
const TRIAGE_SHEET_NAMES = ['Triage', 'TRIAGE', 'triage'];

const normalizeHeader = (value) =>
  String(value ?? '')
    .toLowerCase()
    .replace(/[^a-z0-9]/g, '');

const buildStudentColumnKeyMap = () =>
  STUDENT_COLUMNS.reduce((acc, col) => {
    acc[normalizeHeader(col)] = col;
    (STUDENT_COLUMN_ALIASES[col] || []).forEach((alias) => {
      acc[normalizeHeader(alias)] = col;
    });
    return acc;
  }, {});

const splitStudentFullName = (value = '') => {
  const fullName = String(value || '').replace(/\s+/g, ' ').trim();
  if (!fullName) return { family: '', given: '' };
  if (fullName.includes(',')) {
    const [family, ...givenParts] = fullName.split(',');
    return { family: String(family || '').trim(), given: givenParts.join(',').trim() };
  }
  const parts = fullName.split(' ').filter(Boolean);
  if (parts.length < 2) return { family: fullName, given: '' };
  return { family: parts[parts.length - 1], given: parts.slice(0, -1).join(' ') };
};

const normalizeStudentRecordNameFields = (record) => {
  if (!record) return record;
  const fullName = String(record.Full_Name || '').trim();
  if (!fullName) return record;
  const split = splitStudentFullName(fullName);
  if (!String(record.Family_Name || '').trim() && split.family) record.Family_Name = split.family;
  if (!String(record.Given_Name || '').trim() && split.given) record.Given_Name = split.given;
  return record;
};

const normalizeHeadingText = (value) =>
  String(value || '')
    .replace(/[–—]/g, '-')
    .replace(/\s+/g, ' ')
    .trim()
    .toLowerCase();

const normalizeStudentId = (value) => {
  if (value === null || value === undefined) return '';
  if (typeof value === 'number' && Number.isFinite(value)) {
    return String(Math.trunc(value)).padStart(7, '0');
  }
  const raw = String(value).trim();
  const digits = (raw.match(/\d+/g) || []).join('');
  if (!digits) return '';
  if (digits.length >= 7) return digits.slice(-7);
  return digits.padStart(7, '0');
};

const getCellHyperlink = (cell, sheet = null, workbook = null) => {
  if (!cell) return '';
  const normalizeCandidate = (value) => {
    if (value === null || value === undefined) return '';
    let candidate = String(value).trim();
    if (!candidate) return '';
    candidate = candidate.replace(/&amp;/gi, '&').trim();
    if (
      (candidate.startsWith('"') && candidate.endsWith('"')) ||
      (candidate.startsWith("'") && candidate.endsWith("'"))
    ) {
      candidate = candidate.slice(1, -1).trim();
    }
    if (!candidate) return '';
    if (/^%2F/i.test(candidate)) {
      try {
        const decoded = decodeURIComponent(candidate);
        if (decoded) candidate = decoded;
      } catch {
        // keep original encoded value
      }
    }
    if (/^https?:\/\//i.test(candidate)) return candidate;
    if (/^file:\/\//i.test(candidate)) return candidate;
    if (/^\/\//.test(candidate)) return `https:${candidate}`;
    if (/^\/sites\//i.test(candidate)) return candidate;
    if (/^sites\//i.test(candidate)) return `/${candidate}`;
    if (/^\.\.?\//.test(candidate)) return candidate;
    if (/sharepoint\.com/i.test(candidate)) {
      return /^https?:\/\//i.test(candidate)
        ? candidate
        : `https://${candidate.replace(/^\/+/, '')}`;
    }
    return '';
  };
  const getCellAt = (targetSheet, address) => {
    if (!targetSheet || !address) return null;
    try {
      const decoded = XLSX?.utils?.decode_cell ? XLSX.utils.decode_cell(address) : null;
      if (decoded) {
        const denseRow = Array.isArray(targetSheet)
          ? targetSheet[decoded.r]
          : Array.isArray(targetSheet?.['!data'])
            ? targetSheet['!data'][decoded.r]
            : null;
        const denseCell = denseRow ? denseRow[decoded.c] : null;
        if (denseCell) return denseCell;
      }
    } catch {
      // fall back to sparse lookup
    }
    return targetSheet[address] || null;
  };
  const getFirstFormulaArg = (text) => {
    if (!text) return '';
    let depth = 0;
    let inQuotes = false;
    let arg = '';
    for (let i = 0; i < text.length; i += 1) {
      const ch = text[i];
      if (ch === '"') {
        if (inQuotes && text[i + 1] === '"') {
          arg += '""';
          i += 1;
          continue;
        }
        inQuotes = !inQuotes;
        arg += ch;
        continue;
      }
      if (!inQuotes) {
        if (ch === '(') depth += 1;
        else if (ch === ')' && depth > 0) depth -= 1;
        else if ((ch === ',' || ch === ';') && depth === 0) break;
      }
      arg += ch;
    }
    return arg.trim();
  };

  const directCandidates = [
    cell?.l?.Target,
    cell?.l?.target,
    cell?.l?.Href,
    cell?.l?.href,
    cell?.l?.Location,
    cell?.l?.location,
    cell?.Target,
    cell?.target,
    typeof cell?.v === 'object' ? cell.v?.Target : '',
    typeof cell?.v === 'object' ? cell.v?.target : '',
  ];
  for (const candidate of directCandidates) {
    const normalized = normalizeCandidate(candidate);
    if (normalized) return normalized;
  }

  const html = String(cell?.h || '');
  const htmlMatch = html.match(/href\s*=\s*["']([^"']+)["']/i);
  if (htmlMatch?.[1]) {
    const normalized = normalizeCandidate(htmlMatch[1]);
    if (normalized) return normalized;
  }

  const rawValue = normalizeCandidate(cell?.v);
  if (rawValue) return rawValue;

  const formula = String(cell?.f || '').trim();
  if (!formula) return '';
  const urlInFormula = formula.match(/https?:\/\/[^"'\\s)]+/i);
  if (urlInFormula?.[0]) {
    const normalized = normalizeCandidate(urlInFormula[0]);
    if (normalized) return normalized;
  }
  const hyperlinkCall = formula.match(/(?:_xlfn\.)?HYPERLINK\s*\(([\s\S]*)\)\s*$/i);
  if (!hyperlinkCall?.[1]) return '';

  const firstArg = getFirstFormulaArg(hyperlinkCall[1]);
  if (!firstArg) return '';
  const normalizedFirstArg = normalizeCandidate(firstArg);
  if (normalizedFirstArg) return normalizedFirstArg;

  const refToken = firstArg.replace(/\$/g, '').trim();
  if (!refToken || !sheet) return '';
  const token = refToken.startsWith("'") && refToken.endsWith("'")
    ? refToken.slice(1, -1).replace(/''/g, "'")
    : refToken;
  const refMatch = token.match(/^(?:(.+)!)?([A-Z]{1,3}\d+)$/i);
  if (!refMatch) return '';
  const targetSheetRaw = String(refMatch[1] || '').trim();
  const targetSheetName = targetSheetRaw
    ? targetSheetRaw.replace(/^'|'$/g, '').replace(/''/g, "'")
    : '';
  const refAddress = String(refMatch[2] || '').toUpperCase();
  const targetSheet =
    targetSheetName && workbook?.Sheets?.[targetSheetName]
      ? workbook.Sheets[targetSheetName]
      : sheet;
  const refCell = getCellAt(targetSheet, refAddress);
  if (!refCell) return '';
  const refCandidates = [
    refCell?.l?.Target,
    refCell?.l?.target,
    refCell?.w,
    refCell?.v,
  ];
  for (const candidate of refCandidates) {
    const normalized = normalizeCandidate(candidate);
    if (normalized) return normalized;
  }
  return '';
};

const stripRangeRef = (ref) => String(ref || '').replace(/\$|'/g, '');

const getNamedRangeKey = (name) => {
  if (!name) return '';
  const raw = String(name);
  const parts = raw.split('!');
  return parts[parts.length - 1];
};

const normalizeNamedRangeKey = (name) =>
  String(name || '')
    .replace(/[^a-z0-9]+/gi, '_')
    .replace(/^_+|_+$/g, '')
    .replace(/_+/g, '_');

const resolveNamedRangeKey = (name, allowed) => {
  const rawKey = getNamedRangeKey(name);
  if (allowed.includes(rawKey)) return rawKey;
  const normalized = normalizeNamedRangeKey(rawKey).toLowerCase();
  const aliasMatch = Object.entries(STUDENT_COLUMN_ALIASES).find(([key, aliases]) =>
    allowed.includes(key) &&
    aliases.some((alias) => normalizeNamedRangeKey(alias).toLowerCase() === normalized)
  );
  if (aliasMatch) return aliasMatch[0];
  const match = allowed.find((entry) => entry.toLowerCase() === normalized);
  return match || '';
};

function getRangeValues(sheet, rangeRef, columnName, workbook = null) {
  if (!sheet || !rangeRef) return [];
  const cleaned = stripRangeRef(rangeRef);
  const parts = cleaned.split('!');
  if (!parts.length) return [];
  const range = parts[parts.length - 1];
  const sheetRef = sheet['!ref'] || '';
  let decoded = null;
  try {
    decoded = XLSX.utils.decode_range(range);
  } catch {
    const hashMatch = range.match(/^([A-Z]+)(\d+)#$/i);
    if (hashMatch && sheetRef) {
      const sheetBounds = XLSX.utils.decode_range(sheetRef);
      const expandedRange = `${hashMatch[1]}${hashMatch[2]}:${hashMatch[1]}${sheetBounds.e.r}`;
      try {
        decoded = XLSX.utils.decode_range(expandedRange);
      } catch {
        return [];
      }
    } else {
      return [];
    }
  }
  if (
    decoded &&
    decoded.s.c === decoded.e.c &&
    decoded.s.r === decoded.e.r &&
    sheetRef
  ) {
    try {
      const sheetBounds = XLSX.utils.decode_range(sheetRef);
      decoded = XLSX.utils.decode_range(
        `${XLSX.utils.encode_col(decoded.s.c)}${decoded.s.r + 1}:${XLSX.utils.encode_col(decoded.e.c)}${sheetBounds.e.r + 1}`
      );
    } catch {
      return [];
    }
  }
  const values = [];
  for (let row = decoded.s.r; row <= decoded.e.r; row += 1) {
    const cellAddress = XLSX.utils.encode_cell({ c: decoded.s.c, r: row });
    const denseRow = Array.isArray(sheet)
      ? sheet[row]
      : Array.isArray(sheet?.['!data'])
        ? sheet['!data'][row]
        : null;
    const cell = denseRow ? denseRow[decoded.s.c] : sheet[cellAddress];
    if (!cell) {
      values.push('');
      continue;
    }
    if (columnName === 'SharePoint_StudentForms') {
      const link = getCellHyperlink(cell, sheet, workbook);
      if (link) {
        values.push(link);
        continue;
      }
    }
    values.push(cell.w ?? cell.v ?? '');
  }
  const normalized = values.map((value) => (value ?? '').toString().trim());
  const expectedHeader = normalizeHeader(columnName);
  const firstValueHeader = normalizeHeader(normalized[0] || '');
  if (normalized.length && firstValueHeader && firstValueHeader === expectedHeader) {
    normalized.shift();
  }
  return normalized;
}

function getNamedSingleCellValue(sheet, rangeRef) {
  if (!sheet || !rangeRef) return '';
  const cleaned = stripRangeRef(rangeRef);
  const parts = cleaned.split('!');
  const range = parts[parts.length - 1] || '';
  let decoded = null;
  try {
    decoded = XLSX.utils.decode_range(range);
  } catch {
    return '';
  }
  if (!decoded || decoded.s.c !== decoded.e.c || decoded.s.r !== decoded.e.r) return '';
  const cellAddress = XLSX.utils.encode_cell({ c: decoded.s.c, r: decoded.s.r });
  const denseRow = Array.isArray(sheet)
    ? sheet[decoded.s.r]
    : Array.isArray(sheet?.['!data'])
      ? sheet['!data'][decoded.s.r]
      : null;
  const cell = denseRow ? denseRow[decoded.s.c] : sheet[cellAddress];
  return cell ? (cell.w ?? cell.v ?? '') : '';
}

function buildRawResultsHistory(workbook) {
  const sheet = workbook.Sheets?.Results;
  const histories = new Map();
  if (!sheet) return histories;
  const rows = XLSX.utils.sheet_to_json(sheet, { header: 1, defval: '', raw: true });
  const start = rows.findIndex(row => row.some(v => normalizeHeader(v) === 'studentid') && row.some(v => normalizeHeader(v) === 'enrolmentunit'));
  if (start < 0) return histories;
  const headers = rows[start].map(normalizeHeader);
  const idCol = headers.indexOf('studentid'), codeCol = headers.indexOf('enrolmentunit');
  const gradeCol = headers.indexOf('resultid'), dateCol = headers.indexOf('resultdate');
  for (const row of rows.slice(start + 1)) {
    const id = normalizeStudentId(row[idCol]), code = String(row[codeCol] || '').trim().toUpperCase();
    if (!id || !code) continue;
    const grade = String(row[gradeCol] ?? '').trim();
    const rawDate = row[dateCol];
    let date = '';
    if (typeof rawDate === 'number' && rawDate > 0) {
      const parsed = XLSX.SSF.parse_date_code(rawDate);
      if (parsed) date = `${parsed.y} ${String(parsed.m).padStart(2, '0')} ${String(parsed.d).padStart(2, '0')}`;
    } else if (rawDate) {
      const parsed = new Date(rawDate);
      if (!Number.isNaN(parsed.getTime())) date = `${parsed.getFullYear()} ${String(parsed.getMonth()+1).padStart(2,'0')} ${String(parsed.getDate()).padStart(2,'0')}`;
    }
    const entries = histories.get(id) || [];
    entries.push([code, grade, date].filter(Boolean).join(' '));
    histories.set(id, entries);
  }
  return new Map([...histories].map(([id, entries]) => [id, entries.join(', ')]));
}

function buildRawStrataEnrolments(workbook) {
  const sheet = workbook.Sheets?.StrataEnrolments;
  if (!sheet) return null;
  const rows = XLSX.utils.sheet_to_json(sheet, { header: 1, defval: '', raw: true });
  const idNames = ['studentid', 'studentidsunique', 'studentnumber'];
  const codeNames = ['enrolmentunit', 'enrolmentunitid', 'unitid', 'unitcode', 'subjectcode'];
  const start = rows.findIndex(row => {
    const headers = row.map(normalizeHeader);
    return headers.some(value => idNames.includes(value)) && headers.some(value => codeNames.includes(value));
  });
  if (start < 0) return null;
  const headers = rows[start].map(normalizeHeader);
  const idCol = headers.findIndex(value => idNames.includes(value));
  const codeCol = headers.findIndex(value => codeNames.includes(value));
  const enrolments = new Map();
  rows.slice(start + 1).forEach(row => {
    const id = normalizeStudentId(row[idCol]);
    const code = String(row[codeCol] || '').trim().toUpperCase();
    if (!id || !/^BIT\d{3}$/.test(code)) return;
    if (!enrolments.has(id)) enrolments.set(id, new Set());
    enrolments.get(id).add(code);
  });
  return enrolments;
}

function enrichStudentRecords(workbook, records) {
  const byId = new Map(records.map(record => [normalizeStudentId(record.Student_IDs_Unique), record]));
  const byEmail = new Map(records.flatMap(record => [record.Institute_Email,record.Primary_Email,record.Secondary_Email].filter(Boolean).map(email => [email.trim().toLowerCase(),record])));
  const keyMap = buildStudentColumnKeyMap();
  const idHeaders = new Set(['studentid', 'studentnumber', 'studentidsunique', 'studentidasstring', 'reviewstudentid']);
  for (const name of ['StudentsWebWorkings', 'Students', 'InternationalOffice', 'Applications', 'StrataEnrolments', 'Results', 'CRT', 'APP APR', 'APP APR History', 'EmailExclusions', 'EmailsAdd']) {
    const sheet = workbook.Sheets?.[name];
    if (!sheet) continue;
    const rows = XLSX.utils.sheet_to_json(sheet, { header: 1, defval: '', raw: false, range: { s: { r: 0, c: 0 }, e: XLSX.utils.decode_range(sheet['!ref']).e } });
    const emailHeaders = new Set(['email', 'emailaddress', 'enteremailaddresshere', 'primaryemail']);
    const headerIndex = rows.slice(0, 50).findIndex(row => row.some(value => idHeaders.has(normalizeHeader(value)))
      || (['EmailExclusions','EmailsAdd'].includes(name) && row.some(value => emailHeaders.has(normalizeHeader(value)))));
    if (headerIndex < 0) continue;
    const headers = rows[headerIndex].map(value => String(value).trim());
    const reviewIdIndex = headers.findIndex(value => normalizeHeader(value) === 'reviewstudentid');
    const idIndex = reviewIdIndex >= 0 ? reviewIdIndex : headers.findIndex(value => idHeaders.has(normalizeHeader(value)));
    const emailIndex = headers.findIndex(value => emailHeaders.has(normalizeHeader(value)));
    rows.slice(headerIndex + 1).forEach((row, offset) => {
      const record = byId.get(normalizeStudentId(row[idIndex])) || byEmail.get(String(row[emailIndex] || '').trim().toLowerCase());
      if (!record) return;
      const fields = {};
      headers.forEach((header, column) => {
        // The review table is independent of the Power Query table to its left.
        if (name === 'CRT' && reviewIdIndex >= 0 && column < reviewIdIndex) return;
        if (!header || row[column] === '' || row[column] == null) return;
        const cell = Array.isArray(sheet) ? sheet[headerIndex + 1 + offset]?.[column]
          : sheet['!data']?.[headerIndex + 1 + offset]?.[column] || sheet[XLSX.utils.encode_cell({ r: headerIndex + 1 + offset, c: column })];
        let value = getCellHyperlink(cell, sheet, workbook) || String(row[column]).trim();
        if (/date|birth|expiry/i.test(header) && typeof cell?.v === 'number' && cell.v > 0) {
          const date = XLSX.SSF.parse_date_code(cell.v);
          if (date) value = `${String(date.d).padStart(2,'0')}/${String(date.m).padStart(2,'0')}/${date.y}`;
        }
        fields[header] = value;
        const key = keyMap[normalizeHeader(header)];
        if (key && !record[key]) record[key] = value;
      });
      record.Detail_Sources ||= {};
      // Repeated Results and Strata rows belong in tables, not flattened personal data.
      if (name === 'Results' || name === 'StrataEnrolments') {
        const key = name === 'Results' ? 'Raw_History' : 'Raw_Enrolments';
        (record[key] ||= []).push(fields);
      } else {
        if (name === 'APP APR History') Object.keys(fields).forEach(key => {
          const previous = record.Detail_Sources[name]?.[key];
          if (previous && previous !== fields[key]) fields[key] = `${previous}; ${fields[key]}`;
        });
        record.Detail_Sources[name] = { ...record.Detail_Sources[name], ...fields };
      }
      if (name === 'InternationalOffice') {
        record.International_Office_Location_Label = headers[10];
        record.International_Office_Location = row[10] || '';
      }
    });
  }
  const suppSheet = workbook.Sheets?.['Supps&Holds'];
  if (suppSheet) {
    const rows = XLSX.utils.sheet_to_json(suppSheet, { header: 1, defval: '', raw: false });
    const header = rows.findIndex(row => row.some(value => normalizeHeader(value) === 'studentid') && row.some(value => normalizeHeader(value) === 'enrolmentunit'));
    if (header >= 0) {
      const headers = rows[header].map(normalizeHeader), at = label => headers.indexOf(normalizeHeader(label));
      const details = ['Previous Result ID','Grade','Supplementary and Assignment Exam Marks','Comments'];
      const pending = new Map();
      for (const row of rows.slice(header + 1)) {
        const record = byId.get(normalizeStudentId(row[at('Student ID')]));
        const code = String(row[at('Enrolment Unit')] || '').trim().toUpperCase();
        if (!record || !code) continue;
        const history = (record.Raw_History || []).filter(entry => String(entry['Enrolment Unit'] || '').trim().toUpperCase() === code);
        const ungraded = history.some(entry => !String(entry['Result ID'] || '').trim() || /^(?:X?H)$/i.test(String(entry['Result ID']).trim()));
        const enrolled = String(record.Strata_Enrolment_Subjects || '').split(/[,;\s]+/).includes(code) ||
          (record.Raw_Enrolments || []).some(entry => String(entry['Enrolment Unit'] || entry['Module/UoC ID'] || '').trim().toUpperCase() === code && !/^W/i.test(String(entry.Status || '').trim()));
        if (!ungraded && !(enrolled && !history.length)) continue;
        const supplied = details.flatMap(label => {
          const value = String(row[at(label)] ?? '').trim();
          return value ? [`${label}: ${value}`] : [];
        });
        if (!supplied.length) continue;
        if (!pending.has(record)) pending.set(record,new Set());
        pending.get(record).add(`${code} — ${supplied.join('; ')}`);
      }
      for (const [record,entries] of pending) {
        const existing = String(record.SuppsAndHolds || '').trim();
        record.SuppsAndHolds = [...new Set([...(existing && existing !== '0' ? existing.split(/\r?\n/) : []),...entries])].join('\n');
      }
    }
  }
  return records;
}

function buildStudentRecordsFromWorkbook(workbook) {
  if (!workbook) return [];
  const sheetName = workbook.Sheets?.StudentsWebWorkings ? 'StudentsWebWorkings' : 'Students';
  const sheet = workbook.Sheets?.[sheetName];
  if (!sheet) return [];
  const names = workbook.Workbook?.Names || [];
  const rawResultHistories = buildRawResultsHistory(workbook);
  const rawStrataEnrolments = buildRawStrataEnrolments(workbook);
  let columnMap = {};
  names.forEach((nameEntry) => {
    if (!nameEntry?.Name || !nameEntry.Ref) return;
    const nameKey = resolveNamedRangeKey(nameEntry.Name, STUDENT_COLUMNS);
    if (!nameKey) return;
    const cleanedRef = stripRangeRef(nameEntry.Ref);
    const refParts = cleanedRef.split('!');
    const refSheetName = refParts.length > 1 ? refParts[0] : '';
    if (refSheetName && refSheetName !== sheetName) return;
    columnMap[nameKey] = getRangeValues(sheet, nameEntry.Ref, nameKey, workbook);
  });
  const sharePointByStudentId = new Map();
  const collectSharePointByStudentId = () => {
    const rows = XLSX.utils.sheet_to_json(sheet, { header: 1, defval: '' });
    if (!rows.length) return;
    const columnKeyMap = buildStudentColumnKeyMap();
    const scanLimit = Math.min(rows.length, 50);
    let headerIndex = -1;
    const studentIdHeaderKeys = new Set(
      [
        'Student_IDs_Unique',
        'Student IDs Unique',
        'Student ID',
        'StudentID',
        'Student_ID',
      ].map((label) => normalizeHeader(label))
    );
    for (let i = 0; i < scanLimit; i += 1) {
      const row = rows[i] || [];
      const hasStudentIdHeader = row.some(
        (cell) => studentIdHeaderKeys.has(normalizeHeader(cell))
      );
      if (hasStudentIdHeader) {
        headerIndex = i;
        break;
      }
    }
    if (headerIndex < 0) return;
    const headerRow = rows[headerIndex] || [];
    let idCol = -1;
    let shareCol = -1;
    headerRow.forEach((cell, idx) => {
      const key = columnKeyMap[normalizeHeader(cell)];
      if (key === 'Student_IDs_Unique' && idCol < 0) idCol = idx;
      if (key === 'SharePoint_StudentForms' && shareCol < 0) shareCol = idx;
    });
    if (idCol < 0 || shareCol < 0) return;
    for (let offset = 0; offset < rows.length - (headerIndex + 1); offset += 1) {
      const rowIndex = headerIndex + 1 + offset;
      const row = rows[rowIndex] || [];
      const studentId = normalizeStudentId(row[idCol]);
      if (!studentId) continue;
      const denseRow = Array.isArray(sheet)
        ? sheet[rowIndex]
        : Array.isArray(sheet?.['!data'])
          ? sheet['!data'][rowIndex]
          : null;
      const cellAddress = XLSX.utils.encode_cell({ c: shareCol, r: rowIndex });
      const cell = denseRow ? denseRow[shareCol] : sheet[cellAddress];
      const link = cell ? getCellHyperlink(cell, sheet, workbook) : '';
      const valueRaw = link || (cell?.w ?? cell?.v ?? row[shareCol] ?? '');
      const value = String(valueRaw || '').trim();
      if (!value) continue;
      if (!sharePointByStudentId.has(studentId)) {
        sharePointByStudentId.set(studentId, value);
      }
    }
  };
  collectSharePointByStudentId();
  let rowCount = Math.max(0, ...Object.values(columnMap).map((values) => values.length), 0);
  const buildColumnMapFromRows = () => {
    const rows = XLSX.utils.sheet_to_json(sheet, { header: 1, defval: '' });
    if (rows.length <= 1) {
      return { columnMapFromRows: null, rowCountFromRows: 0 };
    }
    const columnKeyMap = buildStudentColumnKeyMap();
    const scanLimit = Math.min(rows.length, 50);
    let headerIndex = -1;
    const studentIdHeaderKeys = new Set(
      [
        'Student_IDs_Unique',
        'Student IDs Unique',
        'Student ID',
        'StudentID',
        'Student_ID',
      ].map((label) => normalizeHeader(label))
    );
    for (let i = 0; i < scanLimit; i += 1) {
      const row = rows[i] || [];
      const hasStudentIdHeader = row.some(
        (cell) => studentIdHeaderKeys.has(normalizeHeader(cell))
      );
      if (hasStudentIdHeader) {
        headerIndex = i;
        break;
      }
    }
    if (headerIndex < 0) {
      let bestHeaderIndex = -1;
      let bestHeaderMatches = 0;
      for (let i = 0; i < scanLimit; i += 1) {
        const row = rows[i] || [];
        let matches = 0;
        row.forEach((cell) => {
          if (columnKeyMap[normalizeHeader(cell)]) matches += 1;
        });
        if (matches > bestHeaderMatches) {
          bestHeaderMatches = matches;
          bestHeaderIndex = i;
        }
      }
      if (bestHeaderIndex >= 0 && bestHeaderMatches > 0) {
        headerIndex = bestHeaderIndex;
      }
    }
    if (headerIndex < 0) return { columnMapFromRows: null, rowCountFromRows: 0 };
    const headerRow = rows[headerIndex] || [];
    const colIndexMap = {};
    headerRow.forEach((cell, idx) => {
      const key = columnKeyMap[normalizeHeader(cell)];
      if (key && colIndexMap[key] === undefined) colIndexMap[key] = idx;
    });
    const rowsToRead = rows.slice(headerIndex + 1);
    const hasStudentId = colIndexMap.Student_IDs_Unique !== undefined;
    if (!hasStudentId) return { columnMapFromRows: null, rowCountFromRows: 0 };
    const columnMapFromRows = {};
    STUDENT_COLUMNS.forEach((columnName) => {
      const idx = colIndexMap[columnName];
      if (idx === undefined) return;
      columnMapFromRows[columnName] = rowsToRead.map((row) => {
        const cellValue = row[idx];
        return typeof cellValue === 'string' ? cellValue.trim() : cellValue ?? '';
      });
    });
    const rowCountFromRows = Math.max(
      0,
      ...Object.values(columnMapFromRows).map((values) => values.length),
      0
    );
    return { columnMapFromRows, rowCountFromRows };
  };
  const rowMapResult = buildColumnMapFromRows();
  // Prefer explicit header-row parsing when available; named ranges can be offset per column.
  if (rowMapResult.columnMapFromRows && rowMapResult.rowCountFromRows > 0) {
    columnMap = rowMapResult.columnMapFromRows;
    rowCount = rowMapResult.rowCountFromRows;
  }
  const records = [];
  const studentFlagsById = new Map();
  const studentFlagsSheetName = Object.keys(workbook.Sheets || {}).find(
    (name) => ['studentflags', 'studentnotests'].includes(normalizeHeader(name))
  );
  const studentFlagsSheet = studentFlagsSheetName ? workbook.Sheets[studentFlagsSheetName] : null;
  if (studentFlagsSheet) {
    const flagRows = XLSX.utils.sheet_to_json(studentFlagsSheet, { header: 1, defval: '' });
    // Read the merged NotesOnStudents table; retain support for legacy flags.
    const idHeaders = new Set(['studentnumber', 'studentid', 'studentidasstring', 'studentidsunique']);
    const flagHeaders = new Set(['note', 'notes', 'studentflag', 'studentflags']);
    const headerIndex = flagRows.findIndex((row) =>
      row.some((cell) => idHeaders.has(normalizeHeader(cell))) &&
      row.some((cell) => flagHeaders.has(normalizeHeader(cell)))
    );
    if (headerIndex >= 0) {
      const headers = flagRows[headerIndex].map((cell) => normalizeHeader(cell));
      const idIndex = headers.findIndex((header) => idHeaders.has(header));
      const flagIndex = headers.findIndex((header) => flagHeaders.has(header));
      flagRows.slice(headerIndex + 1).forEach((row) => {
        const studentId = normalizeStudentId(row[idIndex]);
        const flag = String(row[flagIndex] ?? '').trim();
        if (!studentId || !flag) return;
        const flags = studentFlagsById.get(studentId) || [];
        flags.push(flag);
        studentFlagsById.set(studentId, flags);
      });
    }
  }
  for (let rowIndex = 0; rowIndex < rowCount; rowIndex += 1) {
    const record = {};
    let hasValue = false;
    STUDENT_COLUMNS.forEach((columnName) => {
      const value = columnMap[columnName]?.[rowIndex] ?? '';
      if (value) hasValue = true;
      record[columnName] = value;
    });
    const studentId = normalizeStudentId(record.Student_IDs_Unique);
    if (!studentId || !hasValue) continue;
    record.Student_IDs_Unique = studentId;
    if (rawStrataEnrolments) record.Strata_Enrolment_Subjects = [...(rawStrataEnrolments.get(studentId) || [])].join(', ');
    if (!String(record.Results_List || '').trim() && rawResultHistories.has(studentId)) record.Results_List = rawResultHistories.get(studentId);
    if (studentFlagsById.has(studentId)) {
      record.Student_Flags = studentFlagsById.get(studentId);
    }
    normalizeStudentRecordNameFields(record);
    if (!String(record.SharePoint_StudentForms || '').trim() && sharePointByStudentId.has(studentId)) {
      record.SharePoint_StudentForms = sharePointByStudentId.get(studentId) || '';
    }
    records.push(record);
  }
  return enrichStudentRecords(workbook, records);
}

function buildCourseInfoFromWorkbook(workbook) {
  if (!workbook) return null;
  const defaultSheetName = 'Info';
  const defaultSheet = workbook.Sheets?.[defaultSheetName];
  const names = workbook.Workbook?.Names || [];
  const info = {};
  names.forEach((nameEntry) => {
    if (!nameEntry?.Name || !nameEntry.Ref) return;
    const nameKey = resolveNamedRangeKey(nameEntry.Name, COURSE_INFO_RANGES);
    if (!nameKey) return;
    const cleanedRef = stripRangeRef(nameEntry.Ref);
    const parts = cleanedRef.split('!');
    const refSheetName = parts.length > 1 ? parts[0] : '';
    const refSheet =
      (refSheetName && workbook.Sheets?.[refSheetName]) || defaultSheet;
    if (!refSheet) return;
    const values = normalizeNamedRangeKey(nameKey).toLowerCase() === 'studentpool'
      ? [getNamedSingleCellValue(refSheet, nameEntry.Ref)]
      : getRangeValues(refSheet, nameEntry.Ref, nameKey, workbook);
    const value = values.find((val) => val !== '') ?? '';
    info[nameKey] = value;
  });
  return info;
}

function buildStaffWorkbookData(workbook) {
  const result = { sheets: {}, emailLists: [], exclusions: [] };
  const cellAt = (sheet, r, c) => Array.isArray(sheet) ? sheet[r]?.[c]
    : sheet?.['!data']?.[r]?.[c] || sheet?.[XLSX.utils.encode_cell({ r, c })];
  const findSheet = label => Object.keys(workbook.Sheets || {}).find(name => normalizeHeader(name) === normalizeHeader(label));
  for (const label of ['Triage', 'EmailLists', 'Stats', 'EmailExclusions', 'EmailsAdd', 'Results']) {
    const name = findSheet(label), sheet = workbook.Sheets?.[name];
    if (!sheet?.['!ref']) continue;
    const raw = XLSX.utils.sheet_to_json(sheet, { header: 1, defval: '', raw: false, range: { s: { r: 0, c: 0 }, e: label === 'Stats' ? { r: 30, c: 8 } : XLSX.utils.decode_range(sheet['!ref']).e } });
    if (label === 'Stats') {
      result.sheets.stats = { name, headers: [], rows: Array.from({ length: 27 }, (_, offset) => ({
        number: offset + 5, values: Array.from({ length: 8 }, (_, c) => {
          const cell = cellAt(sheet, offset + 4, c + 1); return cell?.w ?? cell?.v ?? '';
        }),
      })) };
    } else if (label === 'Results') {
      const header = raw.slice(0,50).findIndex(row => row.some(value => normalizeHeader(value) === 'resultdate'));
      if (header >= 0) {
        const dateColumn = raw[header].findIndex(value => normalizeHeader(value) === 'resultdate');
        result.resultDates = [...new Set(raw.slice(header+1).map(row => row[dateColumn]).filter(Boolean))];
        const gradeColumn=raw[header].findIndex(value=>normalizeHeader(value)==='resultid');
        result.gradedResultDates=[...new Set(raw.slice(header+1).filter(row=>{const grade=String(row[gradeColumn]||'').trim().toUpperCase().replace(/^X/,'');return /^(?:PA|CR|D|HD|PS|SP|UP|N|W|WNA|WE|SC|SAH|CNI|WN(?:\/.*)?)$/.test(grade);}).map(row=>row[dateColumn]).filter(Boolean))];
      }
    } else if (label === 'EmailLists') {
      result.emailLists = raw.slice(0, 100).flatMap((row, r) => {
        const title = String(row[1] || '').trim();
        if (!title || r < 3) return [];
        return [{ number: r + 1, title, recipients: String(row[2] || ''), students: row[3] ?? '', addresses: row[4] ?? '', details: String(row[5] || ''), notes: String(row[6] || '') }];
      });
    } else if (label === 'Triage') {
      const header = raw.slice(0, 50).findIndex(row => row.some(value => normalizeHeader(value) === 'comments') && row.some(value => normalizeHeader(value) === 'studentid'));
      if (header < 0) continue;
      const start = raw[header].findIndex(value => normalizeHeader(value) === 'studentid');
      const end = raw[header].findIndex(value => normalizeHeader(value) === 'comments');
      const formulaColumns = Array.from({ length: end - start + 1 }, (_, index) =>
        raw.slice(header + 1).some((_, offset) => {
          const cell = cellAt(sheet, header + offset + 1, start + index);
          return !!(cell?.f || cell?.F);
        }));
      result.sheets.triage = { name, headerRow: header + 1, startColumn: start, formulaColumns, headers: raw[header].slice(start, end + 1), rows: raw.slice(header + 1).flatMap((row, offset) => {
        const values = row.slice(start, end + 1);
        // Ignore spare formula rows and retain people identified only by email.
        if (![values[0], values[1], values[2], ...values.slice(4, 7)].some(value => String(value || '').trim())) return [];
        return [{ number: header + offset + 2, values }];
      }) };
    } else if (label === 'EmailExclusions') {
      result.exclusions = [...new Set(raw.flatMap(row => row.flatMap(value => String(value).match(/[A-Z0-9.!#$%&'*+\/=?^_`{|}~-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi) || [])).map(value => value.toLowerCase()))];
    }
  }
  const strataName = findSheet('StrataEnrolments'), strata = workbook.Sheets?.[strataName];
  if (strata) result.sheets.strata = { name: strataName, headers: Array.from({length:25},(_,column) => {
    const cell = cellAt(strata,4,column); return String(cell?.w ?? cell?.v ?? '').trim();
  }) };
  // Keep a small identity lookup for Email List applicants who are absent from the main student query.
  const neededIds=new Set();
  for(const list of result.emailLists){
    const details=String(list.details||'').replace(/[A-Z0-9.!#$%&'*+\/=?^_`{|}~-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,'');
    for(const match of details.matchAll(/\bS?(\d{7})\b/gi))neededIds.add(match[1]);
    for(const match of String(list.recipients||'').matchAll(/\bs?(\d{7})@student\.mp\.edu\.au\b/gi))neededIds.add(match[1]);
  }
  const identities=new Map(),idHeaders=new Set(['studentid','studentnumber','studentidsunique','studentidasstring']);
  const names=[...new Set(['StudentsWebWorkings','Students','Applications','InternationalOffice','StrataEnrolments','Results',...Object.keys(workbook.Sheets||{})])];
  for(const name of names){
    if(!neededIds.size)break;
    const sheet=workbook.Sheets?.[name];if(!sheet?.['!ref'])continue;
    const range=XLSX.utils.decode_range(sheet['!ref']);
    const value=(r,c)=>{const cell=cellAt(sheet,r,c);return String(cell?.w??cell?.v??cell??'').trim();};
    let header=null;
    for(let r=range.s.r;r<=Math.min(range.e.r,range.s.r+49);r++){
      const fields=Array.from({length:range.e.c+1},(_,c)=>normalizeHeader(value(r,c)));
      const id=fields.findIndex(field=>idHeaders.has(field)),family=fields.findIndex(field=>['familyname','familynames','surname','lastname'].includes(field)),given=fields.findIndex(field=>['givenname','givennames','firstname','firstnames'].includes(field)),full=fields.findIndex(field=>['fullname','studentname','name'].includes(field));
      if(id>=0&&(family>=0||given>=0||full>=0)){header={r,id,family,given,full};break;}
    }
    if(!header)continue;
    for(let r=header.r+1;r<=range.e.r;r++){
      const id=normalizeStudentId(value(r,header.id));if(!neededIds.has(id))continue;
      const family=header.family<0?'':value(r,header.family),given=header.given<0?'':value(r,header.given),full=header.full<0?'':value(r,header.full);
      if(!family&&!given&&!full)continue;
      const record=identities.get(id)||{Student_IDs_Unique:id};
      if(family)record.Family_Name ||= family;if(given)record.Given_Name ||= given;if(full)record.Full_Name ||= full;
      identities.set(id,record);if(record.Family_Name&&record.Given_Name)neededIds.delete(id);
    }
  }
  result.planningContacts=[...identities.values()];
  return result;
}

const parseWorkbook = (buffer) => {
  const workbook = XLSX.read(buffer, {
    type: 'array',
    cellStyles: false,
    cellText: true,
    cellFormula: true,
    cellHTML: true,
    cellNF: false,
    dense: false,
    sheetRows: SOURCE_READ_MAX_ROWS,
    sheets: SOURCE_SHEET_NAMES,
  });
  return {
    records: buildStudentRecordsFromWorkbook(workbook),
    courseInfo: buildCourseInfoFromWorkbook(workbook),
    staffData: buildStaffWorkbookData(workbook),
  };
};

const parseTriageWorkbookFromSheet = (sheet, ref, mode, workbook = null) => {
  const records = [];
  const previewRows = [];
  let parseInfo = { status: 'not parsed', headerFound: false, idIdx: null, total: 0, preview: 0 };
  if (!sheet || !ref) return { records, previewRows, parseInfo };
  const range = XLSX.utils.decode_range(ref);
  const maxScanCol =
    mode === 'full' ? range.e.c : Math.min(range.e.c, range.s.c + TRIAGE_MAX_COL_SCAN);
  const getCellObject = (r, c) => {
    const row = Array.isArray(sheet) ? sheet[r] : Array.isArray(sheet?.['!data']) ? sheet['!data'][r] : null;
    return row ? row[c] : sheet[XLSX.utils.encode_cell({ r, c })];
  };
  const getCellText = (r, c) => {
    const cell = getCellObject(r, c);
    if (!cell) return '';
    const value = cell.w ?? cell.v ?? '';
    return String(value).trim();
  };
  const headerTargets = [
    normalizeHeadingText('Student ID as String'),
    normalizeHeadingText('Student ID'),
    normalizeHeadingText('StudentID'),
    normalizeHeadingText('Student_ID'),
  ];
  const maxScanRow = Math.min(range.e.r, range.s.r + 200);
  let headerRowIndex = -1;
  let headerMap = null;
  let headerKeyByCol = {};
  for (let r = range.s.r; r <= maxScanRow; r += 1) {
    const normalized = [];
    for (let c = range.s.c; c <= maxScanCol; c += 1) {
      normalized.push(normalizeHeadingText(getCellText(r, c)));
    }
    let idIdx = normalized.findIndex((value) =>
      headerTargets.some((target) => value === target || value.includes(target))
    );
    if (idIdx >= 0) {
      headerRowIndex = r;
      const byKey = {};
      const byCol = {};
      normalized.forEach((key, idx) => {
        if (!key) return;
        const col = idx + range.s.c;
        byKey[key] = col;
        byCol[col] = key;
      });
      headerMap = byKey;
      headerKeyByCol = byCol;
      break;
    }
  }
  if (headerRowIndex < 0 || !headerMap) {
    parseInfo = { status: 'header not found', headerFound: false, idIdx: null, total: 0, preview: 0 };
    return { records, previewRows, parseInfo };
  }
  const getIdx = (label) => headerMap[normalizeHeadingText(label)];
  const getIdxAny = (...labels) => {
    for (const label of labels) {
      const idx = getIdx(label);
      if (idx !== undefined) return idx;
    }
    return undefined;
  };
  let idIdx = getIdx('Student ID as String');
  if (idIdx === undefined) idIdx = getIdx('Student ID');
  if (idIdx === undefined) {
    parseInfo = { status: 'id column not found', headerFound: true, idIdx: null, total: 0, preview: 0 };
    return { records, previewRows, parseInfo };
  }
  const fields = {
    friendlyName: getIdx('Friendly name'),
    handledBy: getIdx('Handled By'),
    statusLabel: getIdx('Int, Ongoing, FMP'),
    statusDetails: getIdx('Details - CRT, Ongoing, Domestic, etc.'),
    alteredStatus: getIdx('Altered Status'),
    onSharePoint: getIdx('On SharePoint'),
    inStrata: getIdx('In Strata (Enrolled) - subject list'),
    comments: getIdx('Comments'),
    order: getIdx('Order'),
  };
  const sharePointPathIdx = getIdxAny('SharePoint Path', 'Sharepoint Path');
  const fullNameIdx = getIdxAny('Full Names', 'Full Name');
  const familyIdx = getIdx('Family Names');
  const givenIdx = getIdx('Given Names');
  const normalizeLinkCandidate = (value) => {
    if (value === null || value === undefined) return '';
    let candidate = String(value).trim();
    if (!candidate) return '';
    candidate = candidate.replace(/&amp;/gi, '&').trim();
    if (
      (candidate.startsWith('"') && candidate.endsWith('"')) ||
      (candidate.startsWith("'") && candidate.endsWith("'"))
    ) {
      candidate = candidate.slice(1, -1).trim();
    }
    if (!candidate) return '';
    if (/^%2F/i.test(candidate)) {
      try {
        const decoded = decodeURIComponent(candidate);
        if (decoded) candidate = decoded;
      } catch {
        // keep encoded value
      }
    }
    return candidate;
  };
  const isStudentFormsUrl = (value) =>
    /student(?:%20|\s)+forms/i.test(String(value || ''));
  const isCreditTransferUrl = (value) =>
    /credit(?:%20|\s)+(transfer|transfers)/i.test(String(value || ''));
  const isSharePointLikeUrl = (value) =>
    /sharepoint\.com/i.test(String(value || '')) || /^\/?sites\//i.test(String(value || ''));
  const pickTriageOnSharePointLink = (rowIndex, primaryLinks = []) => {
    const candidates = [];
    const seen = new Set();
    const pushCandidate = (rawUrl, colIndex, source) => {
      const url = normalizeLinkCandidate(rawUrl);
      if (!url) return;
      if (!isSharePointLikeUrl(url) && !/^https?:\/\//i.test(url) && !/^file:\/\//i.test(url)) {
        return;
      }
      const key = url.toLowerCase();
      if (seen.has(key)) return;
      seen.add(key);
      const headerKey = headerKeyByCol[colIndex] || '';
      const headerStudentForms = headerKey.includes('student') && headerKey.includes('forms');
      const headerOnSharePoint =
        headerKey.includes('onsharepoint') ||
        (headerKey.includes('sharepoint') && !headerKey.includes('credit'));
      const headerSharePointPath = headerKey.includes('sharepointpath');
      const headerCredit =
        headerKey.includes('credit') && (headerKey.includes('transfer') || headerKey.includes('crt'));
      let score = 0;
      if (isStudentFormsUrl(url)) score += 100;
      if (headerStudentForms) score += 35;
      if (headerOnSharePoint) score += 12;
      if (headerSharePointPath) score += 24;
      if (isSharePointLikeUrl(url)) score += 6;
      if (source === 'onSharePointCell') score += 4;
      if (source === 'sharePointPathCell') score += 10;
      if (source === 'sharePointPathText') score += 8;
      if (isCreditTransferUrl(url)) score -= 80;
      if (headerCredit) score -= 40;
      candidates.push({ url, score });
    };
    const onSharePointCol = fields.onSharePoint === undefined ? -1 : fields.onSharePoint;
    const primaryList = Array.isArray(primaryLinks) ? primaryLinks : [primaryLinks];
    primaryList.forEach((entry) => {
      if (entry && typeof entry === 'object') {
        const colIndex =
          Number.isInteger(entry.colIndex) && entry.colIndex >= 0
            ? entry.colIndex
            : onSharePointCol;
        pushCandidate(entry.url, colIndex, entry.source || 'primary');
      } else {
        pushCandidate(entry, onSharePointCol, 'onSharePointCell');
      }
    });
    for (let c = range.s.c; c <= maxScanCol; c += 1) {
      const cell = getCellObject(rowIndex, c);
      if (!cell) continue;
      pushCandidate(getCellHyperlink(cell, sheet, workbook), c, 'rowLink');
      const raw = String(cell.w ?? cell.v ?? '').trim();
      if (
        raw &&
        (/^(https?:\/\/|file:\/\/|\/sites\/|sites\/)/i.test(raw) ||
          /^%2Fsites%2F/i.test(raw) ||
          /sharepoint\.com/i.test(raw))
      ) {
        pushCandidate(raw, c, 'rowText');
      }
    }
    const studentFormsCandidates = candidates.filter((item) => isStudentFormsUrl(item.url));
    if (studentFormsCandidates.length) {
      studentFormsCandidates.sort((a, b) => b.score - a.score);
      return studentFormsCandidates[0].url;
    }
    const nonCreditCandidates = candidates.filter((item) => !isCreditTransferUrl(item.url));
    if (nonCreditCandidates.length) {
      nonCreditCandidates.sort((a, b) => b.score - a.score);
      return nonCreditCandidates[0].url;
    }
    return '';
  };

  const buildPreviewRow = (r) => {
    const idVal = idIdx !== undefined ? getCellText(r, idIdx) : '';
    const fullNameVal = fullNameIdx !== undefined ? getCellText(r, fullNameIdx) : '';
    const familyVal = familyIdx !== undefined ? getCellText(r, familyIdx) : '';
    const givenVal = givenIdx !== undefined ? getCellText(r, givenIdx) : '';
    const parts = [idVal, fullNameVal || familyVal, fullNameVal ? '' : givenVal].filter(Boolean);
    if (parts.length) return parts.join(' | ');
    const fallback = [];
    for (let c = range.s.c; c <= maxScanCol; c += 1) {
      const value = getCellText(r, c);
      if (value) fallback.push(value);
      if (fallback.length >= TRIAGE_MAX_PREVIEW_COLS) break;
    }
    return fallback.join(' | ');
  };

  const maxRow = range.e.r;
  for (let r = headerRowIndex + 1; r <= maxRow; r += 1) {
    if (previewRows.length < 10) {
      const preview = buildPreviewRow(r);
      if (preview) previewRows.push(preview);
    }
    // New rows may not have a calculated helper cache until Excel opens.
    // Only accept an ID-shaped visible fallback, never dates/day separators.
    const helperId = getCellText(r, idIdx);
    const visibleIdIdx = getIdx('Student ID');
    const visibleId = visibleIdIdx === undefined ? '' : getCellText(r, visibleIdIdx);
    const rawId = helperId || (/^S?\d{6,7}$/i.test(visibleId.trim()) ? visibleId : '');
    const normalizedId = normalizeStudentId(rawId);
    if (!normalizedId) continue;
    const result = {};
    Object.entries(fields).forEach(([key, idx]) => {
      if (idx === undefined) return;
      const value = getCellText(r, idx);
      if (!value) return;
      result[key] = value;
    });
    if (fields.onSharePoint !== undefined) {
      const cell = getCellObject(r, fields.onSharePoint);
      const display = cell?.w ? String(cell.w).trim() : '';
      if (display) {
        result.onSharePoint = display;
      }
      const sharePointPathCell =
        sharePointPathIdx !== undefined ? getCellObject(r, sharePointPathIdx) : null;
      const sharePointPathRaw =
        sharePointPathIdx !== undefined ? getCellText(r, sharePointPathIdx) : '';
      const link = pickTriageOnSharePointLink(
        r,
        [
          {
            url: getCellHyperlink(cell, sheet, workbook),
            colIndex: fields.onSharePoint,
            source: 'onSharePointCell',
          },
          {
            url: getCellHyperlink(sharePointPathCell, sheet, workbook),
            colIndex: sharePointPathIdx,
            source: 'sharePointPathCell',
          },
          {
            url: sharePointPathRaw,
            colIndex: sharePointPathIdx,
            source: 'sharePointPathText',
          },
        ]
      );
      if (link) {
        result.onSharePointLink = link;
      }
    }
    if (Object.keys(result).length) {
      const existingEntry = records.find((entry) => entry?.[0] === normalizedId);
      if (existingEntry) {
        const existing = existingEntry[1] || {};
        const merged = { ...existing, ...result };
        if (
          !result.onSharePointLink &&
          existing.onSharePointLink &&
          result.onSharePoint &&
          existing.onSharePoint &&
          result.onSharePoint !== existing.onSharePoint
        ) {
          delete merged.onSharePointLink;
        }
        existingEntry[1] = merged;
      } else {
        records.push([normalizedId, result]);
      }
    }
  }
  parseInfo = {
    status: 'ok',
    headerFound: true,
    idIdx,
    total: records.length,
    preview: previewRows.length,
  };
  return { records, previewRows, parseInfo };
};

const parseTriageWorkbookBuffer = (buffer, mode) => {
  const records = [];
  const previewRows = [];
  let parseInfo = { status: 'not parsed', headerFound: false, idIdx: null, total: 0, preview: 0 };
  if (!buffer) return { records, previewRows, parseInfo };
  const readAndParse = (options) => {
    const workbook = XLSX.read(buffer, options);
    const sheet =
      workbook.Sheets?.Triage ||
      workbook.Sheets?.TRIAGE ||
      workbook.Sheets?.triage ||
      null;
    const ref = sheet?.['!ref'];
    return parseTriageWorkbookFromSheet(sheet, ref, mode, workbook);
  };
  const fastResult = readAndParse({
    type: 'array',
    cellStyles: false,
    cellText: true,
    cellFormula: true,
    cellHTML: true,
    cellNF: false,
    dense: false,
    sheetRows: TRIAGE_READ_MAX_ROWS,
    sheets: TRIAGE_SHEET_NAMES,
  });
  if (fastResult?.parseInfo?.headerFound && fastResult?.parseInfo?.total === 0) {
    return readAndParse({
      type: 'array',
      cellStyles: false,
      cellText: true,
      cellNF: false,
      dense: false,
      sheetRows: TRIAGE_READ_MAX_ROWS,
      sheets: TRIAGE_SHEET_NAMES,
    });
  }
  return fastResult;
};

const prependTriageCommentToWorkbook = (buffer, studentId, comment, parseInfo = null) => {
  const cleanStudentId = normalizeStudentId(studentId);
  const cleanComment = String(comment || '').trim();
  if (!buffer || !cleanStudentId || !cleanComment) {
    return { ok: false, error: 'Missing student/comment data.' };
  }
  const workbook = XLSX.read(buffer, { type: 'array' });
  const sheetName =
    TRIAGE_SHEET_NAMES.find((name) => workbook.Sheets?.[name]) ||
    workbook.SheetNames.find((name) => /^triage$/i.test(name)) ||
    workbook.SheetNames[0];
  const sheet = workbook.Sheets?.[sheetName];
  const ref = sheet?.['!ref'];
  if (!sheet || !ref) return { ok: false, error: 'Triage sheet was not found.' };

  const range = XLSX.utils.decode_range(ref);
  let idCol = Number.isFinite(Number(parseInfo?.idIdx)) ? Number(parseInfo.idIdx) : null;
  let commentsCol = Number.isFinite(Number(parseInfo?.commentsIdx)) ? Number(parseInfo.commentsIdx) : null;
  if (idCol === null || commentsCol === null) {
    const maxScanRow = Math.min(range.e.r, range.s.r + 200);
    for (let r = range.s.r; r <= maxScanRow; r += 1) {
      for (let c = range.s.c; c <= range.e.c; c += 1) {
        const value = normalizeHeadingText(sheet[XLSX.utils.encode_cell({ r, c })]?.w ?? sheet[XLSX.utils.encode_cell({ r, c })]?.v ?? '');
        if (!value) continue;
        if (idCol === null && ['studentidasstring', 'studentid', 'student_id'].includes(value)) idCol = c;
        if (commentsCol === null && value === 'comments') commentsCol = c;
      }
      if (idCol !== null && commentsCol !== null) break;
    }
  }
  if (idCol === null || commentsCol === null) {
    return { ok: false, error: 'The Student ID or Comments column was not found.' };
  }

  let targetRow = -1;
  for (let r = range.s.r; r <= range.e.r; r += 1) {
    const cell = sheet[XLSX.utils.encode_cell({ r, c: idCol })];
    if (normalizeStudentId(cell?.w ?? cell?.v ?? '') === cleanStudentId) {
      targetRow = r;
      break;
    }
  }
  if (targetRow < 0) return { ok: false, error: 'This student was not found in Triage.' };

  const address = XLSX.utils.encode_cell({ r: targetRow, c: commentsCol });
  const existing = String(sheet[address]?.w ?? sheet[address]?.v ?? '').trim();
  const next = existing ? `${cleanComment}\n\n${existing}` : `${cleanComment}\n`;
  sheet[address] = { t: 's', v: next, w: next };
  const output = XLSX.write(workbook, { bookType: 'xlsx', type: 'array' });
  return { ok: true, output, next, sheetCount: workbook.SheetNames.length };
};

const findTriageWorkbookSheetInfo = (workbook) => {
  const sheetName =
    TRIAGE_SHEET_NAMES.find((name) => workbook.Sheets?.[name]) ||
    workbook.SheetNames.find((name) => /^triage$/i.test(name)) ||
    workbook.SheetNames[0];
  const sheet = workbook.Sheets?.[sheetName];
  const ref = sheet?.['!ref'];
  if (!sheet || !ref) return null;
  const range = XLSX.utils.decode_range(ref);
  const getCellText = (r, c) => {
    const cell = sheet[XLSX.utils.encode_cell({ r, c })];
    return String(cell?.w ?? cell?.v ?? '').trim();
  };
  const headerTargets = [
    normalizeHeadingText('Student ID as String'),
    normalizeHeadingText('Student ID'),
    normalizeHeadingText('StudentID'),
    normalizeHeadingText('Student_ID'),
  ];
  let headerRowIndex = -1;
  let headerMap = null;
  const maxScanRow = Math.min(range.e.r, range.s.r + 200);
  for (let r = range.s.r; r <= maxScanRow; r += 1) {
    const byKey = {};
    for (let c = range.s.c; c <= range.e.c; c += 1) {
      const key = normalizeHeadingText(getCellText(r, c));
      if (key) byKey[key] = c;
    }
    if (Object.keys(byKey).some((key) => headerTargets.includes(key))) {
      headerRowIndex = r;
      headerMap = byKey;
      break;
    }
  }
  if (headerRowIndex < 0 || !headerMap) return null;
  const getIdx = (label) => headerMap[normalizeHeadingText(label)];
  const getIdxAny = (...labels) => {
    for (const label of labels) {
      const idx = getIdx(label);
      if (idx !== undefined) return idx;
      const target = normalizeHeadingText(label);
      const match = Object.entries(headerMap).find(([key]) =>
        key === target || key.includes(target) || target.includes(key)
      );
      if (match) return match[1];
    }
    return undefined;
  };
  const idCol =
    getIdx('Student ID as String') ??
    getIdx('Student ID') ??
    getIdx('StudentID') ??
    getIdx('Student_ID');
  return {
    sheetName,
    sheet,
    range,
    headerRowIndex,
    idCol,
    columns: {
      studentId: idCol,
      familyName: getIdx('Family Names'),
      givenName: getIdx('Given Names'),
      primaryEmail: getIdxAny('Primary Email', 'Personal Email', 'Email'),
      friendlyName: getIdx('Friendly name'),
      handledBy: getIdx('Handled By'),
      statusLabel: getIdxAny('Int, Ongoing, FMP', 'Int Ongoing FMP', 'Int, Ongiong, FMP'),
      statusDetails: getIdx('Details - CRT, Ongoing, Domestic, etc.'),
      alteredStatus: getIdx('Altered Status'),
      comments: getIdx('Comments'),
      order: getIdx('Order'),
    },
  };
};

const writeCellValue = (sheet, row, col, value) => {
  if (col === undefined || col === null) return false;
  const text = String(value ?? '');
  sheet[XLSX.utils.encode_cell({ r: row, c: col })] = { t: 's', v: text, w: text };
  return true;
};

const shouldSkipTriageWriteValue = (key, value, values = {}) =>
  key === 'fullName' ||
  key === 'familyNameEdited' ||
  (key === 'familyName' && values.familyNameEdited !== true) ||
  (['familyName', 'givenName'].includes(key) && !String(value ?? '').trim());

const findTriageStudentRow = (sheet, range, idCol, studentId) => {
  if (idCol === undefined || idCol === null) return -1;
  const cleanStudentId = normalizeStudentId(studentId);
  for (let r = range.s.r; r <= range.e.r; r += 1) {
    const cell = sheet[XLSX.utils.encode_cell({ r, c: idCol })];
    if (normalizeStudentId(cell?.w ?? cell?.v ?? '') === cleanStudentId) return r;
  }
  return -1;
};

const getLastTriageDataRow = (sheet, range, headerRowIndex, columns) => {
  const dataCols = Object.values(columns || {}).filter((col) => col !== undefined && col !== null);
  let lastRow = headerRowIndex;
  for (let r = headerRowIndex + 1; r <= range.e.r; r += 1) {
    const hasData = dataCols.some((c) => {
      const cell = sheet[XLSX.utils.encode_cell({ r, c })];
      return String(cell?.w ?? cell?.v ?? '').trim();
    });
    if (hasData) lastRow = r;
  }
  return lastRow;
};

const updateTriageFieldsInWorkbook = (buffer, studentId, values) => {
  const workbook = XLSX.read(buffer, { type: 'array' });
  const info = findTriageWorkbookSheetInfo(workbook);
  if (!info) return { ok: false, error: 'Triage sheet or header row was not found.' };
  const targetRow = findTriageStudentRow(info.sheet, info.range, info.idCol, studentId);
  if (targetRow < 0) return { ok: false, error: 'This student was not found in Triage.' };
  let updated = 0;
  Object.entries(values || {}).forEach(([key, value]) => {
    if (key === 'studentId') return;
    if (shouldSkipTriageWriteValue(key, value, values)) return;
    if (writeCellValue(info.sheet, targetRow, info.columns[key], value)) updated += 1;
  });
  if (!updated) return { ok: false, error: 'No matching Triage columns were found for this update.' };
  const output = XLSX.write(workbook, { bookType: 'xlsx', type: 'array' });
  return { ok: true, output, values, sheetCount: workbook.SheetNames.length };
};

const addTriageRowToWorkbook = (buffer, studentId, values) => {
  const workbook = XLSX.read(buffer, { type: 'array' });
  const info = findTriageWorkbookSheetInfo(workbook);
  if (!info) return { ok: false, error: 'Triage sheet or header row was not found.' };
  const cleanStudentId = normalizeStudentId(studentId || values?.studentId);
  if (!cleanStudentId) return { ok: false, error: 'Missing student ID.' };
  if (findTriageStudentRow(info.sheet, info.range, info.idCol, cleanStudentId) >= 0) {
    return { ok: false, error: 'This student is already in Triage.' };
  }
  const targetRow = getLastTriageDataRow(info.sheet, info.range, info.headerRowIndex, info.columns) + 1;
  const nextValues = { ...(values || {}), studentId: cleanStudentId };
  let updated = 0;
  Object.entries(nextValues).forEach(([key, value]) => {
    if (shouldSkipTriageWriteValue(key, value, nextValues)) return;
    if (writeCellValue(info.sheet, targetRow, info.columns[key], value)) updated += 1;
  });
  if (!updated) return { ok: false, error: 'No matching Triage columns were found for this new row.' };
  info.sheet['!ref'] = XLSX.utils.encode_range({
    s: info.range.s,
    e: { r: Math.max(targetRow, info.range.e.r), c: info.range.e.c },
  });
  const newRow = [];
  for (let c = info.range.s.c; c <= info.range.e.c; c += 1) {
    const cell = info.sheet[XLSX.utils.encode_cell({ r: targetRow, c })];
    newRow.push(cell?.w ?? cell?.v ?? '');
  }
  const output = XLSX.write(workbook, { bookType: 'xlsx', type: 'array' });
  return { ok: true, output, values: nextValues, newRow, sheetCount: workbook.SheetNames.length };
};

try {
  importScripts('vendor/xlsx.full.min.js');
} catch (error) {
  self.postMessage({
    type: 'workbookParsed',
    ok: false,
    error: error?.message || 'Worker failed to load workbook parser.',
  });
}

self.onmessage = (event) => {
  const data = event?.data || {};
  if (data.type === 'readStaffData') {
    try {
      const workbook = XLSX.read(data.buffer, { type: 'array', cellText: true, sheets: ['Triage','EmailLists','Email Lists','Stats','EmailExclusions','EmailsAdd','StrataEnrolments','Results'] });
      self.postMessage({ type: 'staffDataRead', ok: true, staffData: buildStaffWorkbookData(workbook) });
    } catch (error) { self.postMessage({ type: 'staffDataRead', ok: false, error: error.message }); }
    return;
  }
  if (data.type === 'parseWorkbook') {
    try {
      const result = parseWorkbook(data.buffer);
      self.postMessage({
        type: 'workbookParsed',
        ok: true,
        records: result.records,
        courseInfo: result.courseInfo,
        staffData: result.staffData,
      });
    } catch (error) {
      self.postMessage({
        type: 'workbookParsed',
        ok: false,
        error: error?.message || 'Workbook parse failed.',
      });
    }
  }
  if (data.type === 'parseTriage') {
    try {
      const mode = data.mode === 'full' ? 'full' : 'fast';
      const result = parseTriageWorkbookBuffer(data.buffer, mode);
      self.postMessage({
        type: 'triageParsed',
        ok: true,
        records: result.records,
        previewRows: result.previewRows,
        parseInfo: result.parseInfo,
      });
    } catch (error) {
      self.postMessage({
        type: 'triageParsed',
        ok: false,
        error: error?.message || 'Triage parse failed.',
      });
    }
  }
  if (data.type === 'prependTriageComment') {
    try {
      const result = prependTriageCommentToWorkbook(data.buffer, data.studentId, data.comment, data.parseInfo);
      const transfer = result.output instanceof ArrayBuffer ? [result.output] : [];
      self.postMessage({
        type: 'triageCommentPrepended',
        ok: !!result.ok,
        output: result.output || null,
        next: result.next || '',
        sheetCount: result.sheetCount || 0,
        error: result.error || '',
      }, transfer);
    } catch (error) {
      self.postMessage({
        type: 'triageCommentPrepended',
        ok: false,
        error: error?.message || 'Triage comment update failed.',
      });
    }
  }
  if (data.type === 'updateTriageFields') {
    try {
      const result = updateTriageFieldsInWorkbook(data.buffer, data.studentId, data.values);
      const transfer = result.output instanceof ArrayBuffer ? [result.output] : [];
      self.postMessage({
        type: 'triageFieldsUpdated',
        ok: !!result.ok,
        output: result.output || null,
        values: result.values || data.values || {},
        sheetCount: result.sheetCount || 0,
        error: result.error || '',
      }, transfer);
    } catch (error) {
      self.postMessage({
        type: 'triageFieldsUpdated',
        ok: false,
        error: error?.message || 'Triage field update failed.',
      });
    }
  }
  if (data.type === 'addTriageRow') {
    try {
      const result = addTriageRowToWorkbook(data.buffer, data.studentId, data.values);
      const transfer = result.output instanceof ArrayBuffer ? [result.output] : [];
      self.postMessage({
        type: 'triageRowAdded',
        ok: !!result.ok,
        output: result.output || null,
        values: result.values || data.values || {},
        newRow: result.newRow || null,
        sheetCount: result.sheetCount || 0,
        error: result.error || '',
      }, transfer);
    } catch (error) {
      self.postMessage({
        type: 'triageRowAdded',
        ok: false,
        error: error?.message || 'Triage row add failed.',
      });
    }
  }
};
