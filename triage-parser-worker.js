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
];

const COURSE_INFO_RANGES = [
  'Semester_Start_Date',
  'Price_per_CSP_Unit',
  'Price_per_Unit',
  'CensusDate',
  'Credit_Points_Earned',
  'EndOfWeekTwoDate',
  'Countries_facing_troubles',
];
const TRIAGE_MAX_COL_SCAN = 120;
const TRIAGE_MAX_PREVIEW_COLS = 12;
// Zero means no row truncation: the whole Triage roster must be read.
const TRIAGE_READ_MAX_ROWS = 0;
const SOURCE_SHEET_NAMES = ['Students', 'STUDENTS', 'students', 'Info', 'INFO', 'info', 'Email Lists', 'EMAIL LISTS', 'email lists'];
const TRIAGE_SHEET_NAMES = ['Triage', 'TRIAGE', 'triage'];

const normalizeHeader = (value) =>
  String(value ?? '')
    .toLowerCase()
    .replace(/[^a-z0-9]/g, '');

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
  const match = allowed.find((entry) => entry.toLowerCase() === normalized);
  return match || '';
};

function getRangeValues(sheet, rangeRef, columnName) {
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
    const cell = sheet[cellAddress];
    values.push(cell ? cell.v : '');
  }
  const normalized = values.map((value) => (value ?? '').toString().trim());
  const headerMarker = columnName.replace(/_/g, ' ').split(' ')[0].toLowerCase();
  if (normalized.length && headerMarker && normalized[0].toLowerCase().includes(headerMarker)) {
    normalized.shift();
  }
  while (normalized.length && normalized[0] === '') {
    normalized.shift();
  }
  return normalized;
}

function buildStudentRecordsFromWorkbook(workbook) {
  if (!workbook) return [];
  const sheetName = 'Students';
  const sheet = workbook.Sheets?.[sheetName];
  if (!sheet) return [];
  const names = workbook.Workbook?.Names || [];
  const columnMap = {};
  names.forEach((nameEntry) => {
    if (!nameEntry?.Name || !nameEntry.Ref) return;
    const nameKey = resolveNamedRangeKey(nameEntry.Name, STUDENT_COLUMNS);
    if (!nameKey) return;
    const cleanedRef = stripRangeRef(nameEntry.Ref);
    const refParts = cleanedRef.split('!');
    const refSheetName = refParts.length > 1 ? refParts[0] : '';
    if (refSheetName && refSheetName !== sheetName) return;
    columnMap[nameKey] = getRangeValues(sheet, nameEntry.Ref, nameKey);
  });
  let rowCount = Math.max(0, ...Object.values(columnMap).map((values) => values.length), 0);
  const rows = XLSX.utils.sheet_to_json(sheet, { header: 1, defval: '' });
  if (rows.length > 1 && rowCount === 0) {
    const columnKeyMap = STUDENT_COLUMNS.reduce((acc, col) => {
      acc[normalizeHeader(col)] = col;
      return acc;
    }, {});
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
    if (headerIndex >= 0) {
      const headerRow = rows[headerIndex] || [];
      const colIndexMap = {};
      headerRow.forEach((cell, idx) => {
        const key = columnKeyMap[normalizeHeader(cell)];
        if (key && colIndexMap[key] === undefined) colIndexMap[key] = idx;
      });
      const rowsToRead = rows.slice(headerIndex + 1);
      const hasStudentId = colIndexMap.Student_IDs_Unique !== undefined;
      if (hasStudentId) {
        columnMap = {};
        STUDENT_COLUMNS.forEach((columnName) => {
          const idx = colIndexMap[columnName];
          if (idx === undefined) return;
          columnMap[columnName] = rowsToRead.map((row) => {
            const cellValue = row[idx];
            return typeof cellValue === 'string' ? cellValue.trim() : cellValue ?? '';
          });
        });
        rowCount = Math.max(0, ...Object.values(columnMap).map((values) => values.length), 0);
      }
    }
  }
  const records = [];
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
    records.push(record);
  }
  return records;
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
    const values = getRangeValues(refSheet, nameEntry.Ref, nameKey);
    const value = values.find((val) => val !== '') ?? '';
    info[nameKey] = value;
  });
  return info;
}

const parseWorkbook = (buffer) => {
  const workbook = XLSX.read(buffer, {
    type: 'array',
    cellStyles: false,
    cellText: false,
    cellNF: false,
    dense: true,
    sheetRows: TRIAGE_READ_MAX_ROWS,
    sheets: SOURCE_SHEET_NAMES,
  });
  return {
    records: buildStudentRecordsFromWorkbook(workbook),
    courseInfo: buildCourseInfoFromWorkbook(workbook),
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
      const target = normalizeHeadingText(label);
      const match = Object.entries(headerMap).find(([key]) =>
        key === target || key.includes(target) || target.includes(key)
      );
      if (match) return match[1];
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
    statusLabel: getIdxAny('Int, Ongoing, FMP', 'Int Ongoing FMP', 'Int, Ongiong, FMP'),
    statusDetails: getIdx('Details - CRT, Ongoing, Domestic, etc.'),
    alteredStatus: getIdx('Altered Status'),
    onSharePoint: getIdx('On SharePoint'),
    inStrata: getIdx('In Strata (Enrolled) - subject list'),
    comments: getIdx('Comments'),
    order: getIdx('Order'),
    familyName: getIdx('Family Names'),
    givenName: getIdx('Given Names'),
    primaryEmail: getIdxAny('Primary Email', 'Personal Email', 'Email'),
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
    commentsIdx: fields.comments ?? null,
    fieldIdx: fields,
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

const decodeUtf8 = (content) => new TextDecoder('utf-8').decode(content);
const encodeUtf8 = (text) => new TextEncoder().encode(text);
const escapeXmlText = (text) =>
  String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
const unescapeXmlText = (text) =>
  String(text || '')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&apos;/g, "'")
    .replace(/&amp;/g, '&');
const getZipEntry = (cfb, path) =>
  XLSX.CFB.find(cfb, path) ||
  XLSX.CFB.find(cfb, `/${path}`) ||
  null;
const getZipEntryText = (cfb, path) => {
  const entry = getZipEntry(cfb, path);
  return entry?.content ? decodeUtf8(entry.content) : '';
};
const removeZipEntry = (cfb, path) => {
  const cleanPath = String(path || '').replace(/^\/+/, '');
  const matches = (value) => String(value || '').replace(/^Root Entry\/?/, '').replace(/^\/+/, '') === cleanPath;
  if (
    Array.isArray(cfb?.FileIndex) &&
    Array.isArray(cfb?.FullPaths) &&
    cfb.FileIndex.length === cfb.FullPaths.length
  ) {
    const nextFileIndex = [];
    const nextFullPaths = [];
    cfb.FileIndex.forEach((entry, index) => {
      if (matches(cfb.FullPaths[index]) || matches(entry?.name)) return;
      nextFileIndex.push(entry);
      nextFullPaths.push(cfb.FullPaths[index]);
    });
    cfb.FileIndex = nextFileIndex;
    cfb.FullPaths = nextFullPaths;
  }
};
const removeCalcChainFromWorkbookPackage = (cfb) => {
  removeZipEntry(cfb, 'xl/calcChain.xml');
  const relsEntry = getZipEntry(cfb, 'xl/_rels/workbook.xml.rels');
  if (relsEntry?.content) {
    const xml = decodeUtf8(relsEntry.content).replace(
      /<Relationship\b[^>]*(?:Type="[^"]*\/calcChain"|Target="calcChain\.xml")[^>]*\/>/g,
      ''
    );
    relsEntry.content = encodeUtf8(xml);
    relsEntry.size = relsEntry.content.length;
  }
  const contentTypesEntry = getZipEntry(cfb, '[Content_Types].xml');
  if (contentTypesEntry?.content) {
    const xml = decodeUtf8(contentTypesEntry.content).replace(
      /<Override\b[^>]*PartName="\/xl\/calcChain\.xml"[^>]*\/>/g,
      ''
    );
    contentTypesEntry.content = encodeUtf8(xml);
    contentTypesEntry.size = contentTypesEntry.content.length;
  }
  const workbookEntry = getZipEntry(cfb, 'xl/workbook.xml');
  if (workbookEntry?.content) {
    let xml = decodeUtf8(workbookEntry.content);
    if (/<calcPr\b[^>]*\/>/.test(xml)) {
      xml = xml.replace(/<calcPr\b[^>]*\/>/, '<calcPr calcMode="auto" fullCalcOnLoad="1" forceFullCalc="0"/>');
    } else if (/<calcPr\b[^>]*>[\s\S]*?<\/calcPr>/.test(xml)) {
      xml = xml.replace(/<calcPr\b[^>]*>[\s\S]*?<\/calcPr>/, '<calcPr calcMode="auto" fullCalcOnLoad="1" forceFullCalc="0"/>');
    } else {
      xml = xml.replace('</workbook>', '<calcPr calcMode="auto" fullCalcOnLoad="1" forceFullCalc="0"/></workbook>');
    }
    workbookEntry.content = encodeUtf8(xml);
    workbookEntry.size = workbookEntry.content.length;
  }
};
const resolveWorkbookTarget = (target) => {
  const clean = String(target || '').replace(/^\/+/, '');
  return clean.startsWith('xl/') ? clean : `xl/${clean}`;
};
const normalizeZipPath = (path) => {
  const parts = [];
  String(path || '').replace(/\\/g, '/').split('/').forEach((part) => {
    if (!part || part === '.') return;
    if (part === '..') parts.pop();
    else parts.push(part);
  });
  return parts.join('/');
};
const getXmlAttr = (xml, name) => {
  const match = String(xml || '').match(new RegExp(`\\b${name}="([^"]*)"`, 'i'));
  return match ? unescapeXmlText(match[1]) : '';
};
const colIndexFromCellRef = (ref) => {
  const letters = String(ref || '').match(/^[A-Z]+/i)?.[0] || '';
  let value = 0;
  for (let i = 0; i < letters.length; i += 1) {
    value = value * 26 + (letters.toUpperCase().charCodeAt(i) - 64);
  }
  return value - 1;
};
const readSharedStrings = (cfb) => {
  const xml = getZipEntryText(cfb, 'xl/sharedStrings.xml');
  if (!xml) return [];
  const strings = [];
  const siRegex = /<si\b[\s\S]*?<\/si>/g;
  let match = null;
  while ((match = siRegex.exec(xml))) {
    const parts = [];
    const tRegex = /<t\b[^>]*>([\s\S]*?)<\/t>/g;
    let tMatch = null;
    while ((tMatch = tRegex.exec(match[0]))) parts.push(unescapeXmlText(tMatch[1]));
    strings.push(parts.join(''));
  }
  return strings;
};
const getCellTextFromXml = (cellXml, sharedStrings) => {
  if (!cellXml) return '';
  const type = getXmlAttr(cellXml, 't');
  if (type === 'inlineStr') {
    const text = cellXml.match(/<is\b[\s\S]*?<t\b[^>]*>([\s\S]*?)<\/t>[\s\S]*?<\/is>/)?.[1] || '';
    return unescapeXmlText(text);
  }
  const rawValue = cellXml.match(/<v\b[^>]*>([\s\S]*?)<\/v>/)?.[1] || '';
  if (type === 's') return sharedStrings[Number(rawValue)] || '';
  return unescapeXmlText(rawValue);
};
const normalizeTriageRowLane = (value) => {
  if (value && typeof value === 'object') {
    const laneCount = Number.parseInt(String(value.laneCount || ''), 10);
    const laneIndex = Number.parseInt(String(value.laneIndex ?? ''), 10);
    if ([2, 3].includes(laneCount) && Number.isInteger(laneIndex) && laneIndex >= 0 && laneIndex < laneCount) {
      return { laneCount, laneIndex };
    }
  }
  const lane = String(value || '').trim().toLowerCase();
  if (lane === 'even') return { laneCount: 2, laneIndex: 0 };
  if (lane === 'odd') return { laneCount: 2, laneIndex: 1 };
  return { laneCount: 2, laneIndex: 0 };
};
const triageRowMatchesLane = (rowNumber, lane) =>
  !lane || Number(rowNumber) % lane.laneCount === lane.laneIndex;
const findTriageSheetPath = (cfb, names = TRIAGE_SHEET_NAMES) => {
  const workbookXml = getZipEntryText(cfb, 'xl/workbook.xml');
  const relsXml = getZipEntryText(cfb, 'xl/_rels/workbook.xml.rels');
  if (!workbookXml || !relsXml) return '';
  const sheetRegex = /<sheet\b[^>]*>/g;
  let sheetMatch = null;
  let relId = '';
  while ((sheetMatch = sheetRegex.exec(workbookXml))) {
    const sheetTag = sheetMatch[0];
    const name = getXmlAttr(sheetTag, 'name');
    if (!names.some((candidate) => candidate.toLowerCase() === name.toLowerCase())) continue;
    relId = getXmlAttr(sheetTag, 'r:id');
    break;
  }
  if (!relId) return '';
  const relRegex = /<Relationship\b[^>]*>/g;
  let relMatch = null;
  while ((relMatch = relRegex.exec(relsXml))) {
    const relTag = relMatch[0];
    if (getXmlAttr(relTag, 'Id') === relId) return resolveWorkbookTarget(getXmlAttr(relTag, 'Target'));
  }
  return '';
};
const expandRefEndRow = (ref, targetRow) => {
  const match = String(ref || '').match(/^([^:]+):?([A-Z]+)(\d+)$/i);
  if (!match) return ref;
  const endRow = Number(match[3] || 0);
  if (!endRow || endRow >= targetRow) return ref;
  return `${match[1]}:${match[2]}${targetRow}`;
};
const expandSheetDimensionToRow = (sheetXml, targetRow) =>
  String(sheetXml || '').replace(/<dimension\b([^>]*\bref=")([^"]+)("[^>]*\/>)/, (tag, before, ref, after) =>
    `<dimension${before}${expandRefEndRow(ref, targetRow)}${after}`
  );
const resolveRelationshipTarget = (sourcePath, target) => {
  const cleanTarget = String(target || '').replace(/^\/+/, '');
  if (!cleanTarget) return '';
  if (cleanTarget.startsWith('xl/')) return normalizeZipPath(cleanTarget);
  const sourceDir = String(sourcePath || '').replace(/[^/]+$/, '');
  return normalizeZipPath(`${sourceDir}${cleanTarget}`);
};
const expandTriageTablesToRow = (cfb, sheetPath, targetRow) => {
  if (!sheetPath || !targetRow) return;
  const sheetName = String(sheetPath).split('/').pop();
  const sheetDir = String(sheetPath).replace(/[^/]+$/, '');
  const relsPath = `${sheetDir}_rels/${sheetName}.rels`;
  const relsXml = getZipEntryText(cfb, relsPath);
  if (!relsXml) return;
  const tableRelIds = new Set();
  const sheetEntry = getZipEntry(cfb, sheetPath);
  const sheetXml = sheetEntry?.content ? decodeUtf8(sheetEntry.content) : '';
  const tablePartRegex = /<tablePart\b[^>]*>/g;
  let tablePartMatch = null;
  while ((tablePartMatch = tablePartRegex.exec(sheetXml))) {
    const relId = getXmlAttr(tablePartMatch[0], 'r:id');
    if (relId) tableRelIds.add(relId);
  }
  const relRegex = /<Relationship\b[^>]*>/g;
  let relMatch = null;
  while ((relMatch = relRegex.exec(relsXml))) {
    const relTag = relMatch[0];
    const relId = getXmlAttr(relTag, 'Id');
    const type = getXmlAttr(relTag, 'Type');
    if (tableRelIds.size && !tableRelIds.has(relId)) continue;
    if (!/\/table$/i.test(type)) continue;
    const tablePath = resolveRelationshipTarget(sheetPath, getXmlAttr(relTag, 'Target'));
    const tableEntry = getZipEntry(cfb, tablePath);
    if (!tableEntry?.content) continue;
    let tableXml = decodeUtf8(tableEntry.content);
    tableXml = tableXml.replace(/\bref="([^"]+)"/g, (attr, ref) => `ref="${expandRefEndRow(ref, targetRow)}"`);
    tableEntry.content = encodeUtf8(tableXml);
    tableEntry.size = tableEntry.content.length;
  }
};
const setWorkbookActiveSheetToTriage = (cfb) => {
  const workbookEntry = getZipEntry(cfb, 'xl/workbook.xml');
  if (!workbookEntry?.content) return;
  const workbookXml = decodeUtf8(workbookEntry.content);
  const relsXml = getZipEntryText(cfb, 'xl/_rels/workbook.xml.rels');
  const sheetTags = Array.from(workbookXml.matchAll(/<sheet\b[^>]*>/g));
  const triageIndex = sheetTags.findIndex((sheetMatch) => {
    const name = getXmlAttr(sheetMatch[0], 'name');
    return TRIAGE_SHEET_NAMES.some((candidate) => candidate.toLowerCase() === name.toLowerCase());
  });
  if (triageIndex < 0) return;
  const sheetPaths = sheetTags.map((sheetMatch) => {
    const relId = getXmlAttr(sheetMatch[0], 'r:id');
    if (!relId || !relsXml) return '';
    const relRegex = /<Relationship\b[^>]*>/g;
    let relMatch = null;
    while ((relMatch = relRegex.exec(relsXml))) {
      const relTag = relMatch[0];
      if (getXmlAttr(relTag, 'Id') === relId) return resolveWorkbookTarget(getXmlAttr(relTag, 'Target'));
    }
    return '';
  });
  let nextXml = workbookXml.replace(/\sactiveTab="\d+"/g, '');
  nextXml = nextXml.replace(/<workbookView\b([^>]*)\/?>/, (tag, attrs) => {
    const selfClosing = /\/>$/.test(tag);
    const cleanAttrs = String(attrs || '').replace(/\/\s*$/, '');
    return `<workbookView${cleanAttrs} activeTab="${triageIndex}"${selfClosing ? '/>' : '>'}`;
  });
  if (nextXml !== workbookXml) {
    workbookEntry.content = encodeUtf8(nextXml);
    workbookEntry.size = workbookEntry.content.length;
  }
  sheetPaths.forEach((sheetPath, index) => {
    const sheetEntry = sheetPath ? getZipEntry(cfb, sheetPath) : null;
    if (!sheetEntry?.content) return;
    let sheetXml = decodeUtf8(sheetEntry.content).replace(/\stabSelected="[01]"/g, '');
    if (index === triageIndex) {
      sheetXml = sheetXml.replace(/<sheetView\b([^>]*)\/?>/, (tag, attrs) => {
        const selfClosing = /\/>$/.test(tag);
        const cleanAttrs = String(attrs || '').replace(/\/\s*$/, '');
        return `<sheetView${cleanAttrs} tabSelected="1"${selfClosing ? '/>' : '>'}`;
      });
    }
    sheetEntry.content = encodeUtf8(sheetXml);
    sheetEntry.size = sheetEntry.content.length;
  });
};
const updateCellInSheetXml = (sheetXml, cellRef, nextValue) => {
  const rowNumber = Number(String(cellRef).match(/\d+$/)?.[0] || 0);
  if (!rowNumber) return { ok: false, error: 'Target row was not found.' };
  const rowRegex = new RegExp(`<row\\b[^>]*\\br="${rowNumber}"[^>]*>[\\s\\S]*?<\\/row>`);
  const rowMatch = sheetXml.match(rowRegex);
  if (!rowMatch) return { ok: false, error: 'Target row XML was not found.' };
  const rowXml = rowMatch[0];
  const cellRegex = new RegExp(`<c\\b[^>]*\\br="${cellRef}"[^>]*(?:/>|(?<!/)>[\\s\\S]*?<\\/c>)`);
  const cellMatch = rowXml.match(cellRegex);
  const styleAttr = cellMatch ? (cellMatch[0].match(/\bs="[^"]*"/)?.[0] || '') : '';
  const stylePart = styleAttr ? ` ${styleAttr}` : '';
  const newCell = `<c r="${cellRef}"${stylePart} t="inlineStr"><is><t xml:space="preserve">${escapeXmlText(nextValue)}</t></is></c>`;
  let nextRowXml = '';
  if (cellMatch) {
    nextRowXml = rowXml.replace(cellRegex, newCell);
  } else {
    const targetCol = colIndexFromCellRef(cellRef);
    const cells = Array.from(rowXml.matchAll(/<c\b[^>]*\br="([A-Z]+\d+)"[^>]*(?:\/>|(?<!\/)>[\s\S]*?<\/c>)/g));
    const insertBefore = cells.find((cell) => colIndexFromCellRef(cell[1]) > targetCol);
    nextRowXml = insertBefore
      ? rowXml.replace(insertBefore[0], `${newCell}${insertBefore[0]}`)
      : rowXml.replace('</row>', `${newCell}</row>`);
  }
  return { ok: true, xml: sheetXml.replace(rowXml, nextRowXml) };
};

const getTriageEditableColumns = (sheetXml, sharedStrings, parseInfo, requestedKeys) => {
  let idCol = Number.isFinite(Number(parseInfo?.idIdx)) ? Number(parseInfo.idIdx) : null;
  const fieldCols = {
    friendlyName: Number.isFinite(Number(parseInfo?.fieldIdx?.friendlyName)) ? Number(parseInfo.fieldIdx.friendlyName) : null,
    handledBy: Number.isFinite(Number(parseInfo?.fieldIdx?.handledBy)) ? Number(parseInfo.fieldIdx.handledBy) : null,
    alteredStatus: Number.isFinite(Number(parseInfo?.fieldIdx?.alteredStatus)) ? Number(parseInfo.fieldIdx.alteredStatus) : null,
    statusDetails: Number.isFinite(Number(parseInfo?.fieldIdx?.statusDetails)) ? Number(parseInfo.fieldIdx.statusDetails) : null,
    comments: Number.isFinite(Number(parseInfo?.commentsIdx)) ? Number(parseInfo.commentsIdx) : null,
    familyName: Number.isFinite(Number(parseInfo?.fieldIdx?.familyName)) ? Number(parseInfo.fieldIdx.familyName) : null,
    givenName: Number.isFinite(Number(parseInfo?.fieldIdx?.givenName)) ? Number(parseInfo.fieldIdx.givenName) : null,
    primaryEmail: Number.isFinite(Number(parseInfo?.fieldIdx?.primaryEmail)) ? Number(parseInfo.fieldIdx.primaryEmail) : null,
  };
  const headerRows = Array.from(sheetXml.matchAll(/<row\b[^>]*>[\s\S]*?<\/row>/g)).slice(0, 200);
  for (const rowMatch of headerRows) {
    const cells = Array.from(rowMatch[0].matchAll(/<c\b[^>]*\br="([A-Z]+\d+)"[^>]*(?:\/>|(?<!\/)>[\s\S]*?<\/c>)/g));
    const headings = cells.map((cell) => normalizeHeader(getCellTextFromXml(cell[0], sharedStrings)));
    const isHeaderRow =
      headings.includes('studentid') ||
      headings.includes('studentidasstring') ||
      headings.includes('detailscrtongoingdomesticetc');
    if (!isHeaderRow) continue;
    for (const cell of cells) {
      const c = colIndexFromCellRef(cell[1]);
      const value = normalizeHeader(getCellTextFromXml(cell[0], sharedStrings));
      if (!value) continue;
      if (['studentidasstring', 'studentid', 'student_id'].includes(value)) idCol = c;
      if (value === 'friendlyname') fieldCols.friendlyName = c;
      if (value === 'handledby') fieldCols.handledBy = c;
      if (value === 'alteredstatus') fieldCols.alteredStatus = c;
      if (value === 'detailscrtongoingdomesticetc') fieldCols.statusDetails = c;
      if (value === 'comments' || value === 'comment') fieldCols.comments = c;
      if (value === 'familynames') fieldCols.familyName = c;
      if (value === 'givennames') fieldCols.givenName = c;
      if (['primaryemail', 'personalemail'].includes(value)) fieldCols.primaryEmail = c;
    }
    break;
  }
  if (idCol === null || requestedKeys.some((key) => fieldCols[key] === null)) {
    for (const rowMatch of headerRows) {
      const cells = Array.from(rowMatch[0].matchAll(/<c\b[^>]*\br="([A-Z]+\d+)"[^>]*(?:\/>|(?<!\/)>[\s\S]*?<\/c>)/g));
      for (const cell of cells) {
        const c = colIndexFromCellRef(cell[1]);
        const value = normalizeHeader(getCellTextFromXml(cell[0], sharedStrings));
        if (!value) continue;
        if (idCol === null && ['studentidasstring', 'studentid', 'student_id'].includes(value)) idCol = c;
        if (fieldCols.friendlyName === null && value === 'friendlyname') fieldCols.friendlyName = c;
        if (fieldCols.handledBy === null && value === 'handledby') fieldCols.handledBy = c;
        if (fieldCols.alteredStatus === null && value === 'alteredstatus') fieldCols.alteredStatus = c;
        if (fieldCols.statusDetails === null && value === 'detailscrtongoingdomesticetc') fieldCols.statusDetails = c;
        if (fieldCols.comments === null && value === 'comments') fieldCols.comments = c;
        if (fieldCols.familyName === null && value === 'familynames') fieldCols.familyName = c;
        if (fieldCols.givenName === null && value === 'givennames') fieldCols.givenName = c;
        if (fieldCols.primaryEmail === null && ['primaryemail', 'personalemail'].includes(value)) fieldCols.primaryEmail = c;
      }
      if (idCol !== null && requestedKeys.every((key) => fieldCols[key] !== null)) break;
    }
  }
  return { idCol, fieldCols };
};

const getVisibleTriageStudentIdColumn = (sheetXml, sharedStrings) => {
  const headerRows = Array.from(String(sheetXml || '').matchAll(/<row\b[^>]*>[\s\S]*?<\/row>/g)).slice(0, 200);
  for (const rowMatch of headerRows) {
    const cells = Array.from(rowMatch[0].matchAll(/<c\b[^>]*\br="([A-Z]+\d+)"[^>]*(?:\/>|(?<!\/)>[\s\S]*?<\/c>)/g));
    for (const cell of cells) {
      const value = normalizeHeader(getCellTextFromXml(cell[0], sharedStrings));
      if (value === 'studentid') return colIndexFromCellRef(cell[1]);
    }
  }
  return null;
};

const getMaxUsedColInSheetXml = (sheetXml) => {
  let maxCol = 0;
  const cells = String(sheetXml || '').matchAll(/<c\b[^>]*\br="([A-Z]+\d+)"[^>]*>/g);
  for (const cell of cells) maxCol = Math.max(maxCol, colIndexFromCellRef(cell[1]));
  return maxCol;
};

const getRowValuesFromSheetXml = (sheetXml, rowNumber, sharedStrings, maxCol) => {
  const rowXml = String(sheetXml || '').match(new RegExp(`<row\\b[^>]*\\br="${rowNumber}"[^>]*>[\\s\\S]*?<\\/row>`))?.[0] || '';
  const values = Array.from({ length: Math.max(0, maxCol + 1) }, () => '');
  const cells = rowXml.matchAll(/<c\b[^>]*\br="([A-Z]+\d+)"[^>]*(?:\/>|(?<!\/)>[\s\S]*?<\/c>)/g);
  for (const cell of cells) {
    const col = colIndexFromCellRef(cell[1]);
    if (col >= 0 && col < values.length) values[col] = getCellTextFromXml(cell[0], sharedStrings);
  }
  return values;
};

const getColumnHeadingKeyFromSheetXml = (sheetXml, sharedStrings, colIndex, parseInfo = null) => {
  const colName = XLSX.utils.encode_col(colIndex);
  const headerRowIndex = Number.isFinite(Number(parseInfo?.headerRowIndex)) ? Number(parseInfo.headerRowIndex) + 1 : null;
  if (headerRowIndex) {
    const row = String(sheetXml || '').match(new RegExp(`<row\\b[^>]*\\br="${headerRowIndex}"[^>]*>[\\s\\S]*?<\\/row>`))?.[0] || '';
    const cell = row.match(new RegExp(`<c\\b[^>]*\\br="${colName}${headerRowIndex}"[^>]*(?:/>|(?<!/)>[\\s\\S]*?<\\/c>)`))?.[0] || '';
    const heading = normalizeHeader(getCellTextFromXml(cell, sharedStrings));
    if (heading) return heading;
  }
  const rows = Array.from(String(sheetXml || '').matchAll(/<row\b[^>]*>[\s\S]*?<\/row>/g)).slice(0, 200);
  for (const row of rows) {
    const rowCells = Array.from(row[0].matchAll(/<c\b[^>]*\br="([A-Z]+\d+)"[^>]*(?:\/>|(?<!\/)>[\s\S]*?<\/c>)/g));
    const rowHeadings = rowCells.map((cell) => normalizeHeader(getCellTextFromXml(cell[0], sharedStrings)));
    const isHeaderRow =
      rowHeadings.includes('studentid') ||
      rowHeadings.includes('studentidasstring') ||
      rowHeadings.includes('detailscrtongoingdomesticetc');
    if (!isHeaderRow) continue;
    const rowNumber = row[0].match(/\br="(\d+)"/)?.[1];
    if (!rowNumber) continue;
    const cell = row[0].match(new RegExp(`<c\\b[^>]*\\br="${colName}${rowNumber}"[^>]*(?:/>|(?<!/)>[\\s\\S]*?<\\/c>)`))?.[0] || '';
    const heading = normalizeHeader(getCellTextFromXml(cell, sharedStrings));
    if (heading) return heading;
  }
  return '';
};

const getProtectedTriageWriteColumns = (sheetXml, sharedStrings, parseInfo = null) => {
  const protectedColumns = new Set();
  const headerRowIndex = Number.isFinite(Number(parseInfo?.headerRowIndex)) ? Number(parseInfo.headerRowIndex) + 1 : null;
  const headerRow = headerRowIndex
    ? String(sheetXml || '').match(new RegExp(`<row\\b[^>]*\\br="${headerRowIndex}"[^>]*>[\\s\\S]*?<\\/row>`))?.[0]
    : '';
  const rows = Array.from(String(sheetXml || '').matchAll(/<row\b[^>]*>[\s\S]*?<\/row>/g)).slice(0, 200);
  for (const row of rows) {
    const rowXml = Array.isArray(row) ? row[0] : row;
    const rowCells = Array.from(rowXml.matchAll(/<c\b[^>]*\br="([A-Z]+\d+)"[^>]*(?:\/>|(?<!\/)>[\s\S]*?<\/c>)/g));
    const rowHeadings = rowCells.map((cell) => normalizeHeader(getCellTextFromXml(cell[0], sharedStrings)));
    const isHeaderRow =
      rowHeadings.includes('studentid') ||
      rowHeadings.includes('studentidasstring') ||
      rowHeadings.includes('detailscrtongoingdomesticetc');
    if (!isHeaderRow) continue;
    const cells = rowCells;
    for (const cell of cells) {
      const heading = normalizeHeader(getCellTextFromXml(cell[0], sharedStrings));
      const col = colIndexFromCellRef(cell[1]);
      if (heading === 'fullname' || heading === 'fullnames' || heading === 'email') {
        protectedColumns.add(col);
      }
      if (heading === 'comments' || heading === 'comment') {
        protectedColumns.add(col + 1);
      }
    }
  }
  protectedColumns.add(colIndexFromCellRef('W1'));
  return protectedColumns;
};

const isExpectedTriageWriteColumn = (sheetXml, sharedStrings, key, col, parseInfo = null) => {
  if (col === null || col === undefined) return false;
  const heading = getColumnHeadingKeyFromSheetXml(sheetXml, sharedStrings, col, parseInfo);
  if (heading === 'fullname' || heading === 'fullnames' || heading === 'email') return false;
  const expectedHeadings = {
    studentId: new Set(['studentid', 'studentidasstring', 'student_id']),
    familyName: new Set(['familynames']),
    givenName: new Set(['givennames']),
    handledBy: new Set(['handledby']),
    alteredStatus: new Set(['alteredstatus']),
    statusDetails: new Set(['detailscrtongoingdomesticetc']),
    comments: new Set(['comments', 'comment']),
    primaryEmail: new Set(['primaryemail', 'personalemail']),
  };
  if (expectedHeadings[key]) return expectedHeadings[key].has(heading);
  return true;
};

const getCellXmlFromSheetXml = (sheetXml, cellRef) =>
  String(sheetXml || '').match(new RegExp(`<c\\b[^>]*\\br="${cellRef}"[^>]*(?:/>|(?<!/)>[\\s\\S]*?<\\/c>)`))?.[0] || '';

const setRawCellXmlInSheetXml = (sheetXml, cellRef, rawCellXml) => {
  if (!rawCellXml) return sheetXml;
  const rowNumber = Number(String(cellRef).match(/\d+$/)?.[0] || 0);
  if (!rowNumber) return sheetXml;
  const rowRegex = new RegExp(`<row\\b[^>]*\\br="${rowNumber}"[^>]*>[\\s\\S]*?<\\/row>`);
  const rowMatch = String(sheetXml || '').match(rowRegex);
  if (!rowMatch) return sheetXml;
  const rowXml = rowMatch[0];
  const cellRegex = new RegExp(`<c\\b[^>]*\\br="${cellRef}"[^>]*(?:/>|(?<!/)>[\\s\\S]*?<\\/c>)`);
  let nextRowXml = '';
  if (cellRegex.test(rowXml)) {
    nextRowXml = rowXml.replace(cellRegex, rawCellXml);
  } else {
    const targetCol = colIndexFromCellRef(cellRef);
    const cells = Array.from(rowXml.matchAll(/<c\b[^>]*\br="([A-Z]+\d+)"[^>]*(?:\/>|(?<!\/)>[\s\S]*?<\/c>)/g));
    const insertBefore = cells.find((cell) => colIndexFromCellRef(cell[1]) > targetCol);
    nextRowXml = insertBefore
      ? rowXml.replace(insertBefore[0], `${rawCellXml}${insertBefore[0]}`)
      : rowXml.replace('</row>', `${rawCellXml}</row>`);
  }
  return String(sheetXml || '').replace(rowXml, nextRowXml);
};

const getFormulaBodyFromCellXml = (cellXml, sheetXml = '') => {
  const direct = String(cellXml || '').match(/<f\b[^>]*>([\s\S]*?)<\/f>/);
  if (direct) return direct[1] || '';
  const sharedId = String(cellXml || '').match(/<f\b[^>]*\bsi="([^"]+)"[^>]*\/>/)?.[1];
  if (!sharedId) return '';
  const shared = String(sheetXml || '').match(new RegExp(`<f\\b(?=[^>]*\\bsi="${sharedId}")[^>]*>([\\s\\S]*?)<\\/f>`));
  return shared?.[1] || '';
};

const retargetFormulaCellXmlToRow = (cellXml, targetRow, sheetXml = '') => {
  const sourceParts = String(cellXml || '').match(/\br="([A-Z]+)(\d+)"/);
  if (!sourceParts) return '';
  const sourceCol = sourceParts[1];
  const sourceRow = sourceParts[2];
  const targetRef = `${sourceCol}${targetRow}`;
  const formulaBody = getFormulaBodyFromCellXml(cellXml, sheetXml);
  if (!formulaBody) return '';
  const styleAttr = String(cellXml || '').match(/\bs="[^"]*"/)?.[0] || '';
  const stylePart = styleAttr ? ` ${styleAttr}` : '';
  const targetFormula = String(formulaBody || '')
    .replace(new RegExp(`(\\$?[A-Z]{1,3}\\$?)${sourceRow}\\b`, 'g'), `$1${targetRow}`);
  return `<c r="${targetRef}"${stylePart}><f>${targetFormula}</f></c>`;
};

// Keep SheetJS's ZIP metadata and CRCs, but compress each unchanged part with
// the browser's native DEFLATE implementation instead of its larger JS output.
const writeCompressedTriagePackage = async (cfb) => {
  const zip = new Uint8Array(XLSX.CFB.write(cfb, { fileType: 'zip', type: 'array', compression: true }));
  const view = new DataView(zip.buffer, zip.byteOffset, zip.byteLength);
  const endOffset = zip.length - 22;
  if (endOffset < 0 || view.getUint32(endOffset, true) !== 0x06054b50) {
    throw new Error('Unexpected workbook ZIP directory. Nothing was saved.');
  }
  const count = view.getUint16(endOffset + 10, true);
  let directoryOffset = view.getUint32(endOffset + 16, true);
  let outputOffset = 0;
  const parts = [];
  const directory = [];
  for (let i = 0; i < count; i += 1) {
    if (view.getUint32(directoryOffset, true) !== 0x02014b50) {
      throw new Error('Invalid workbook ZIP entry. Nothing was saved.');
    }
    const nameLength = view.getUint16(directoryOffset + 28, true);
    const entryLength = 46 + nameLength + view.getUint16(directoryOffset + 30, true) +
      view.getUint16(directoryOffset + 32, true);
    const name = decodeUtf8(zip.subarray(directoryOffset + 46, directoryOffset + 46 + nameLength));
    const entry = getZipEntry(cfb, name);
    if (!entry?.content || entry.content.length !== view.getUint32(directoryOffset + 24, true)) {
      throw new Error('Workbook ZIP content mismatch. Nothing was saved.');
    }
    const stream = new Blob([entry.content]).stream().pipeThrough(new CompressionStream('deflate-raw'));
    const compressed = new Uint8Array(await new Response(stream).arrayBuffer());
    const localOffset = view.getUint32(directoryOffset + 42, true);
    if (view.getUint32(localOffset, true) !== 0x04034b50 ||
        (view.getUint16(localOffset + 6, true) & 8)) {
      throw new Error('Unsupported workbook ZIP header. Nothing was saved.');
    }
    const headerLength = 30 + view.getUint16(localOffset + 26, true) + view.getUint16(localOffset + 28, true);
    const header = zip.slice(localOffset, localOffset + headerLength);
    const headerView = new DataView(header.buffer);
    headerView.setUint16(8, 8, true);
    headerView.setUint32(18, compressed.length, true);
    const central = zip.slice(directoryOffset, directoryOffset + entryLength);
    const centralView = new DataView(central.buffer);
    centralView.setUint16(10, 8, true);
    centralView.setUint32(20, compressed.length, true);
    centralView.setUint32(42, outputOffset, true);
    parts.push(header, compressed);
    directory.push(central);
    outputOffset += header.length + compressed.length;
    directoryOffset += entryLength;
  }
  const end = zip.slice(endOffset);
  const endView = new DataView(end.buffer);
  endView.setUint32(12, directory.reduce((size, entry) => size + entry.length, 0), true);
  endView.setUint32(16, outputOffset, true);
  return new Uint8Array(await new Blob([...parts, ...directory, end]).arrayBuffer());
};

const prependTriageCommentToWorkbook = (buffer, studentId, comment, parseInfo = null) => {
  const values = updateTriageFieldValuesInWorkbook(buffer, studentId, { comments: comment }, parseInfo, {
    prependComment: true,
  });
  return values;
};

const updateTriageFieldValuesInWorkbook = async (buffer, studentId, values = {}, parseInfo = null, options = {}) => {
  const cleanStudentId = normalizeStudentId(studentId);
  const lookupEmail = String(values.lookupEmail || '').trim().toLowerCase();
  const cleanValues = {};
  const canWriteFamilyName = values.familyNameEdited === true;
  const canWriteGivenName = values.givenNameEdited === true;
  ['familyName', 'givenName', 'primaryEmail', 'handledBy', 'alteredStatus', 'statusDetails', 'comments'].forEach((key) => {
    if (Object.prototype.hasOwnProperty.call(values, key)) {
      if (key === 'familyName' && !canWriteFamilyName) return;
      if (key === 'givenName' && !canWriteGivenName) return;
      if (key === 'primaryEmail' && values.primaryEmailEdited !== true) return;
      const cleanValue = String(values[key] ?? '').trim();
      if (['familyName', 'givenName'].includes(key) && !cleanValue) return;
      cleanValues[key] = cleanValue;
    }
  });
  console.info('[Triage save worker] start', {
    bufferBytes: buffer?.byteLength || null,
    studentId: cleanStudentId,
    commentLength: cleanValues.comments?.length || 0,
    parseInfo,
  });
  if (!buffer || (!cleanStudentId && !lookupEmail)) {
    return { ok: false, error: 'Missing student/comment data.' };
  }
  const packageBytes = buffer instanceof Uint8Array ? buffer : new Uint8Array(buffer);
  const cfb = options.packageCfb || XLSX.CFB.read(packageBytes, { type: 'buffer' });
  const sheetCount = (getZipEntryText(cfb, 'xl/workbook.xml').match(/<sheet\b/g) || []).length;
  const sheetPath = findTriageSheetPath(cfb);
  const sheetEntry = sheetPath ? getZipEntry(cfb, sheetPath) : null;
  if (!sheetPath || !sheetEntry?.content) return { ok: false, error: 'Triage sheet XML was not found.', sheetCount };
  let sheetXml = decodeUtf8(sheetEntry.content);
  const sharedStrings = options.sharedStrings || readSharedStrings(cfb);
  console.info('[Triage save worker] package read', { sheetCount, sheetPath, sharedStringCount: sharedStrings.length });

  const requestedKeys = Object.keys(cleanValues);
  const { idCol, fieldCols } = getTriageEditableColumns(sheetXml, sharedStrings, parseInfo, requestedKeys);
  if (idCol === null || requestedKeys.some((key) => fieldCols[key] === null)) {
    return { ok: false, error: 'One or more editable Triage columns were not found.' };
  }
  console.info('[Triage save worker] columns found', { idCol, fieldCols });

  let targetRow = -1;
  const idColName = XLSX.utils.encode_col(getVisibleTriageStudentIdColumn(sheetXml, sharedStrings) ?? idCol);
  const idCellRegex = new RegExp(`<c\\b[^>]*\\br="${idColName}(\\d+)"[^>]*(?:/>|(?<!/)>[\\s\\S]*?<\\/c>)`, 'g');
  let idMatch = null;
  while (cleanStudentId && (idMatch = idCellRegex.exec(sheetXml))) {
    if (normalizeStudentId(getCellTextFromXml(idMatch[0], sharedStrings)) === cleanStudentId) {
      targetRow = Number(idMatch[1]);
      break;
    }
  }
  if (!cleanStudentId && lookupEmail) {
    const emailCol = getTriageEditableColumns(sheetXml, sharedStrings, parseInfo, ['primaryEmail']).fieldCols.primaryEmail;
    if (emailCol === null) return { ok: false, error: 'Primary email column was not found.' };
    const emailCells = sheetXml.matchAll(new RegExp(`<c\\b[^>]*\\br="${XLSX.utils.encode_col(emailCol)}(\\d+)"[^>]*(?:/>|(?<!/)>[\\s\\S]*?<\\/c>)`, 'g'));
    const matches = [...emailCells].filter(cell => getCellTextFromXml(cell[0], sharedStrings).trim().toLowerCase() === lookupEmail);
    if (matches.length > 1) return { ok: false, error: 'This email matches more than one Triage row. Use the student ID.' };
    targetRow = matches.length ? Number(matches[0][1]) : -1;
  }
  if (targetRow < 0) return { ok: false, error: 'This student was not found in Triage.' };
  console.info('[Triage save worker] row found', { targetRow });
  const maxCol = getMaxUsedColInSheetXml(sheetXml);
  const oldRow = getRowValuesFromSheetXml(sheetXml, targetRow, sharedStrings, maxCol);

  const nextValues = { ...cleanValues };
  if (options.prependComment) {
    const commentAddress = `${XLSX.utils.encode_col(fieldCols.comments)}${targetRow}`;
    const existingCell = sheetXml.match(new RegExp(`<c\\b[^>]*\\br="${commentAddress}"[^>]*(?:/>|(?<!/)>[\\s\\S]*?<\\/c>)`))?.[0] || '';
    const existing = getCellTextFromXml(existingCell, sharedStrings).trim();
    nextValues.comments = existing ? `${cleanValues.comments}\n${existing}` : cleanValues.comments;
  }
  for (const [key, value] of Object.entries(nextValues)) {
    const col = fieldCols[key];
    if (!isExpectedTriageWriteColumn(sheetXml, sharedStrings, key, col, parseInfo)) {
      return { ok: false, error: `Triage column mismatch for ${key}.`, sheetCount };
    }
    const updated = updateCellInSheetXml(sheetXml, `${XLSX.utils.encode_col(col)}${targetRow}`, value);
    if (!updated.ok) return { ok: false, error: updated.error || 'Could not update Triage sheet XML.', sheetCount };
    sheetXml = updated.xml;
  }
  const newRow = getRowValuesFromSheetXml(sheetXml, targetRow, sharedStrings, maxCol);
  sheetEntry.content = encodeUtf8(sheetXml);
  sheetEntry.size = sheetEntry.content.length;
  removeCalcChainFromWorkbookPackage(cfb);
  setWorkbookActiveSheetToTriage(cfb);
  const output = options.deferWrite ? null : await writeCompressedTriagePackage(cfb);
  console.info('[Triage save worker] package written', { outputBytes: output?.byteLength || null, sheetCount });
  return { ok: true, output, next: nextValues.comments, values: nextValues, oldRow, newRow, sheetCount, targetRow };
};

const addTriageRowToWorkbook = async (buffer, studentId, values = {}, parseInfo = null, rowLane = '', options = {}) => {
  const cleanStudentId = normalizeStudentId(studentId || values.studentId);
  const cleanValues = {};
  const canWriteFamilyName = values.familyNameEdited === true;
  const canWriteGivenName = values.givenNameEdited === true;
  ['familyName', 'givenName', 'primaryEmail', 'handledBy', 'alteredStatus', 'statusDetails', 'comments'].forEach((key) => {
    if (Object.prototype.hasOwnProperty.call(values, key)) {
      if (key === 'familyName' && !canWriteFamilyName) return;
      if (key === 'givenName' && !canWriteGivenName) return;
      if (key === 'primaryEmail' && values.primaryEmailEdited !== true) return;
      const cleanValue = String(values[key] ?? '').trim();
      if (['familyName', 'givenName'].includes(key) && !cleanValue) return;
      cleanValues[key] = cleanValue;
    }
  });
  if (!buffer || (!cleanStudentId && !cleanValues.primaryEmail)) return { ok: false, error: 'Enter a student ID or primary email.' };
  const packageBytes = buffer instanceof Uint8Array ? buffer : new Uint8Array(buffer);
  const cfb = options.packageCfb || XLSX.CFB.read(packageBytes, { type: 'buffer' });
  const sheetCount = (getZipEntryText(cfb, 'xl/workbook.xml').match(/<sheet\b/g) || []).length;
  const sheetPath = findTriageSheetPath(cfb);
  const sheetEntry = sheetPath ? getZipEntry(cfb, sheetPath) : null;
  if (!sheetPath || !sheetEntry?.content) return { ok: false, error: 'Triage sheet XML was not found.', sheetCount };
  let sheetXml = decodeUtf8(sheetEntry.content);
  const sharedStrings = options.sharedStrings || readSharedStrings(cfb);
  const requestedKeys = Object.keys(cleanValues);
  const { idCol, fieldCols } = getTriageEditableColumns(sheetXml, sharedStrings, parseInfo, requestedKeys);
  if (idCol === null || requestedKeys.some((key) => fieldCols[key] === null)) {
    return { ok: false, error: 'One or more editable Triage columns were not found.', sheetCount };
  }

  const idColName = XLSX.utils.encode_col(getVisibleTriageStudentIdColumn(sheetXml, sharedStrings) ?? idCol);
  const idCellRegex = new RegExp(`<c\\b[^>]*\\br="${idColName}(\\d+)"[^>]*(?:/>|(?<!/)>[\\s\\S]*?<\\/c>)`, 'g');
  let idMatch = null;
  while (cleanStudentId && (idMatch = idCellRegex.exec(sheetXml))) {
    if (normalizeStudentId(getCellTextFromXml(idMatch[0], sharedStrings)) === cleanStudentId) {
      return { ok: false, error: 'This student is already in Triage.', sheetCount };
    }
  }
  if (cleanValues.primaryEmail && fieldCols.primaryEmail !== null) {
    const column = XLSX.utils.encode_col(fieldCols.primaryEmail);
    const cells = sheetXml.matchAll(new RegExp(`<c\\b[^>]*\\br="${column}\\d+"[^>]*(?:/>|(?<!/)>[\\s\\S]*?<\\/c>)`, 'g'));
    if ([...cells].some(cell => getCellTextFromXml(cell[0], sharedStrings).trim().toLowerCase() === cleanValues.primaryEmail.toLowerCase())) return { ok: false, error: 'This email is already in Triage. Edit the existing row.' };
  }

  const lane = normalizeTriageRowLane(rowLane);
  const freeColName = 'D';
  let targetRow = -1;
  const rows = Array.from(sheetXml.matchAll(/<row\b[^>]*\br="(\d+)"[^>]*>[\s\S]*?<\/row>/g));
  const rowEntries = rows
    .map((rowMatch) => ({ rowNumber: Number(rowMatch[1]), xml: rowMatch[0] }))
    .filter((row) => row.rowNumber > 4)
    .sort((a, b) => a.rowNumber - b.rowNumber);
  const isFreeRow = (row) => {
    // Formula-backed names may have no cached value until Excel recalculates.
    // An ID already written by a previous add still makes this row occupied.
    const idCell = row.xml.match(new RegExp(`<c\\b[^>]*\\br="${idColName}${row.rowNumber}"[^>]*(?:/>|(?<!/)>[\\s\\S]*?<\\/c>)`))?.[0] || '';
    if (getCellTextFromXml(idCell, sharedStrings).trim()) return false;
    if (['familyName','givenName','primaryEmail','comments'].some(key => {
      const column = fieldCols[key];
      return column !== null && getCellTextFromXml(getCellXmlFromSheetXml(row.xml, `${XLSX.utils.encode_col(column)}${row.rowNumber}`), sharedStrings).trim();
    })) return false;
    const freeCell = row.xml.match(new RegExp(`<c\\b[^>]*\\br="${freeColName}${row.rowNumber}"[^>]*(?:/>|(?<!/)>[\\s\\S]*?<\\/c>)`))?.[0] || '';
    return !getCellTextFromXml(freeCell, sharedStrings).trim();
  };
  const freeRows = rowEntries.filter(isFreeRow);
  if (rowLane && typeof rowLane === 'object' && rowLane.mode === 'solo') {
    targetRow = freeRows[0]?.rowNumber || -1;
  }
  if (rowLane && typeof rowLane === 'object' && rowLane.mode === 'oneUsing') {
    targetRow = freeRows[1]?.rowNumber || -1;
  }
  if (targetRow < 0 && rowLane && typeof rowLane === 'object' && rowLane.mode === 'solo') {
    return { ok: false, error: 'No blank Triage row was found in column D below row 4.', sheetCount };
  }
  if (targetRow < 0 && rowLane && typeof rowLane === 'object' && rowLane.mode === 'oneUsing') {
    return { ok: false, error: 'No second blank Triage row was found in column D below row 4.', sheetCount };
  }
  const frontierIndex = targetRow >= 0 ? -1 : rowEntries.findIndex((row, index) => {
    for (let offset = 0; offset < lane.laneCount; offset += 1) {
      const candidate = rowEntries[index + offset];
      if (!candidate || candidate.rowNumber !== row.rowNumber + offset || !isFreeRow(candidate)) return false;
    }
    return true;
  });
  const frontierRow = frontierIndex >= 0 ? rowEntries[frontierIndex] : null;
  const gaps = frontierRow ? freeRows.filter((row) => row.rowNumber < frontierRow.rowNumber) : [];
  const firstGap = gaps[0] || null;
  const secondGap = gaps[1] || null;
  if (targetRow >= 0) {
    // A special row-picking mode already selected the row.
  } else if (firstGap && triageRowMatchesLane(firstGap.rowNumber, lane)) {
    targetRow = firstGap.rowNumber;
  } else if (secondGap) {
    targetRow = secondGap.rowNumber;
  } else if (frontierRow) {
    const frontierRows = Array.from({ length: lane.laneCount }, (_, offset) => rowEntries[frontierIndex + offset]).filter(Boolean);
    targetRow = (frontierRows.find((row) => triageRowMatchesLane(row.rowNumber, lane)) || frontierRow).rowNumber;
  } else {
    const fallbackRow = freeRows.find((row) => triageRowMatchesLane(row.rowNumber, lane)) || freeRows[0];
    targetRow = fallbackRow?.rowNumber || -1;
  }
  if (targetRow < 0) {
    return { ok: false, error: 'No existing blank Triage row was found in column D below row 4.', sheetCount };
  }

  const rowValues = {
    ...cleanValues,
    studentId: cleanStudentId,
  };
  const visibleStudentIdCol = getVisibleTriageStudentIdColumn(sheetXml, sharedStrings);
  const columns = { ...fieldCols, studentId: visibleStudentIdCol ?? idCol };
  const protectedColumns = getProtectedTriageWriteColumns(sheetXml, sharedStrings, parseInfo);
  if (Number.isFinite(Number(columns.comments))) {
    protectedColumns.add(Number(columns.comments) + 1);
  }
  const maxCol = getMaxUsedColInSheetXml(sheetXml);
  const oldRow = getRowValuesFromSheetXml(sheetXml, targetRow, sharedStrings, maxCol);
  const allowedWriteColumns = new Set(Object.keys(rowValues).map((key) => columns[key]).filter((col) => col !== null && col !== undefined));
  const formulaCellsToPreserve = new Map();
  const targetRowXml = String(sheetXml || '').match(new RegExp(`<row\\b[^>]*\\br="${targetRow}"[^>]*>[\\s\\S]*?<\\/row>`))?.[0] || '';
  for (const cell of targetRowXml.matchAll(/<c\b[^>]*\br="([A-Z]+\d+)"[^>]*(?:\/>|(?<!\/)>[\s\S]*?<\/c>)/g)) {
    const col = colIndexFromCellRef(cell[1]);
    if (!allowedWriteColumns.has(col) && /<f\b/.test(cell[0])) {
      formulaCellsToPreserve.set(cell[1], cell[0]);
    }
  }
  const formulaCopyColumns = new Set();
  if (Number.isFinite(Number(fieldCols.familyName))) formulaCopyColumns.add(Number(fieldCols.familyName));
  if (Number.isFinite(Number(fieldCols.givenName))) formulaCopyColumns.add(Number(fieldCols.givenName));
  for (let col = 0; col <= maxCol; col += 1) {
    const heading = getColumnHeadingKeyFromSheetXml(sheetXml, sharedStrings, col, parseInfo);
    if (heading === 'fullname' || heading === 'fullnames') formulaCopyColumns.add(col);
  }
  const formulaSourceRows = Array.from(String(sheetXml || '').matchAll(/<row\b[^>]*\br="(\d+)"[^>]*>[\s\S]*?<\/row>/g))
    .filter((rowMatch) => Number(rowMatch[1]) !== targetRow && /<f\b/.test(rowMatch[0]))
    .sort((a, b) => {
      const aRow = Number(a[1]);
      const bRow = Number(b[1]);
      const aAbove = aRow < targetRow;
      const bAbove = bRow < targetRow;
      if (aAbove !== bAbove) return aAbove ? -1 : 1;
      return Math.abs(targetRow - aRow) - Math.abs(targetRow - bRow);
    });
  for (const sourceRow of formulaSourceRows) {
    for (const cell of sourceRow[0].matchAll(/<c\b[^>]*\br="([A-Z]+)(\d+)"[^>]*(?:\/>|(?<!\/)>[\s\S]*?<\/c>)/g)) {
      const col = colIndexFromCellRef(cell[1]);
      if (!formulaCopyColumns.has(col)) continue;
      const targetCellRef = `${cell[1]}${targetRow}`;
      if (allowedWriteColumns.has(col) || formulaCellsToPreserve.has(targetCellRef) || !/<f\b/.test(cell[0])) continue;
      const copiedCell = retargetFormulaCellXmlToRow(cell[0], targetRow, sheetXml);
      if (copiedCell) formulaCellsToPreserve.set(targetCellRef, copiedCell);
    }
  }
  let writtenCount = 0;
  const skippedFields = [];
  for (const [key, value] of Object.entries(rowValues)) {
    const col = columns[key];
    if (['alteredStatus', 'comments'].includes(key) && !String(value || '').trim()) continue;
    if (col === null || col === undefined) {
      skippedFields.push(`${key}: no column`);
      continue;
    }
    if (!isExpectedTriageWriteColumn(sheetXml, sharedStrings, key, col, parseInfo)) {
      skippedFields.push(`${key}: column mismatch`);
      continue;
    }
    const cellRef = `${XLSX.utils.encode_col(col)}${targetRow}`;
    if (protectedColumns.has(col)) {
      skippedFields.push(`${key}: protected column`);
      continue;
    }
    const updated = updateCellInSheetXml(sheetXml, cellRef, value);
    if (!updated.ok) return { ok: false, error: updated.error || 'Could not add Triage row.', sheetCount };
    sheetXml = updated.xml;
    writtenCount += 1;
  }
  formulaCellsToPreserve.forEach((cellXml, cellRef) => {
    sheetXml = setRawCellXmlInSheetXml(sheetXml, cellRef, cellXml);
  });
  if (!writtenCount) {
    console.warn('[Triage save worker] no new-row cells written', { targetRow, columns, skippedFields });
    return { ok: false, error: 'No Triage cells were written for the new student row.', sheetCount };
  }
  const newRow = getRowValuesFromSheetXml(sheetXml, targetRow, sharedStrings, maxCol);
  sheetEntry.content = encodeUtf8(sheetXml);
  sheetEntry.size = sheetEntry.content.length;
  removeCalcChainFromWorkbookPackage(cfb);
  setWorkbookActiveSheetToTriage(cfb);
  const output = options.deferWrite ? null : await writeCompressedTriagePackage(cfb);
  return { ok: true, output, values: rowValues, oldRow, newRow, targetRow, sheetCount };
};

const applyStaffTriageCells = (packageCfb, update, targetRow) => {
  const sheetPath = findTriageSheetPath(packageCfb);
  const sheetEntry = sheetPath ? getZipEntry(packageCfb, sheetPath) : null;
  if (!sheetEntry?.content) throw new Error('Triage sheet XML was not found.');
  let sheetXml = decodeUtf8(sheetEntry.content);
  const sharedStrings = readSharedStrings(packageCfb);
  const layout = update.layout;
  if (!layout || !Number.isInteger(targetRow) || targetRow <= layout.headerRow || !Number.isInteger(layout.startColumn) || layout.startColumn < 0) throw new Error('Invalid Triage row or column metadata. Reload the workbook.');
  const maxCol = getMaxUsedColInSheetXml(sheetXml);
  const headers = getRowValuesFromSheetXml(sheetXml, layout.headerRow, sharedStrings, maxCol);
  if (!layout.headers?.length || layout.headers.some((header, index) => normalizeHeader(header) !== normalizeHeader(headers[layout.startColumn + index]))) throw new Error('Triage headers changed. Reload the workbook before saving.');
  const oldRow = getRowValuesFromSheetXml(sheetXml, targetRow, sharedStrings, maxCol);
  if (!update.isNew) {
    const idIndex = layout.headers.findIndex(header => normalizeHeader(header) === 'studentid');
    const emailIndex = layout.headers.findIndex(header => normalizeHeader(header) === 'primaryemail');
    const matches = update.originalId ? normalizeStudentId(oldRow[layout.startColumn + idIndex]) === normalizeStudentId(update.originalId)
      : emailIndex >= 0 && String(oldRow[layout.startColumn + emailIndex] || '').trim().toLowerCase() === String(update.originalEmail || '').trim().toLowerCase();
    if (!matches) throw new Error('The Triage student row changed. Reload before saving.');
  }
  if (update.deleted) {
    // Clear only this Triage table entry. Keep formulas and independent tables
    // on the same worksheet in place, so other row references do not shift.
    for (let index = 0; index < layout.headers.length; index++) {
      const address = `${XLSX.utils.encode_col(layout.startColumn + index)}${targetRow}`;
      const pattern = new RegExp(`<c\\b[^>]*\\br="${address}"[^>]*(?:/>|(?<!/)>[\\s\\S]*?<\\/c>)`);
      const cell = sheetXml.match(pattern)?.[0];
      if (cell && /<f\b/.test(cell)) {
        sheetXml = sheetXml.replace(pattern, cell.replace(/<v\b[^>]*>[\s\S]*?<\/v>/g, '').replace(/<is\b[^>]*>[\s\S]*?<\/is>/g, ''));
      } else {
        const cleared = updateCellInSheetXml(sheetXml, address, '');
        if (!cleared.ok) throw new Error(cleared.error || 'Could not delete the Triage entry.');
        sheetXml = cleared.xml;
      }
    }
    const newRow = getRowValuesFromSheetXml(sheetXml, targetRow, sharedStrings, maxCol);
    sheetEntry.content = encodeUtf8(sheetXml);
    sheetEntry.size = sheetEntry.content.length;
    removeCalcChainFromWorkbookPackage(packageCfb);
    setWorkbookActiveSheetToTriage(packageCfb);
    return { ok: true, values: { deleted: true }, oldRow, newRow, targetRow };
  }
  const formulaColumns = new Set();
  for (const cell of sheetXml.matchAll(/<c\b[^>]*\br="([A-Z]+)\d+"[^>]*(?<!\/)>[\s\S]*?<\/c>/g)) {
    if (/<f\b/.test(cell[0])) formulaColumns.add(XLSX.utils.decode_col(cell[1]));
  }
  const values = {};
  const fieldNames = { familynames: 'familyName', givennames: 'givenName', primaryemail: 'primaryEmail', comments: 'comments', handledby: 'handledBy', alteredstate: 'alteredStatus', alteredstatus: 'alteredStatus', detailscrtongoingdomesticetc: 'statusDetails' };
  for (const change of update.cells) {
    const index = change.index;
    if (!Number.isInteger(index) || index < 0 || index >= layout.headers.length) throw new Error('Invalid Triage cell column.');
    const col = layout.startColumn + index;
    const heading = normalizeHeader(layout.headers[index]);
    if (!['primaryemail','familynames','givennames','comments','friendlyname','alteredstate','alteredstatus','handledby'].includes(heading)) throw new Error(`The ${layout.headers[index]} column is read only.`);
    if (formulaColumns.has(col) && !['primaryemail','familynames','givennames','comments','alteredstate','alteredstatus','handledby'].includes(heading)) throw new Error(`The ${layout.headers[index]} column contains formulas and cannot be edited.`);
    const updated = updateCellInSheetXml(sheetXml, `${XLSX.utils.encode_col(col)}${targetRow}`, String(change.value ?? ''));
    if (!updated.ok) throw new Error(updated.error || 'Could not update Triage cell.');
    sheetXml = updated.xml;
    values[fieldNames[heading] || layout.headers[index]] = String(change.value ?? '');
  }
  const newRow = getRowValuesFromSheetXml(sheetXml, targetRow, sharedStrings, maxCol);
  sheetEntry.content = encodeUtf8(sheetXml);
  sheetEntry.size = sheetEntry.content.length;
  removeCalcChainFromWorkbookPackage(packageCfb);
  setWorkbookActiveSheetToTriage(packageCfb);
  return { ok: true, values, oldRow, newRow, targetRow };
};

const saveStaffTriageRows = async (buffer, updates, parseInfo, rowLane) => {
  if (!Array.isArray(updates) || !updates.length) throw new Error('There are no Triage changes to save.');
  const packageCfb = XLSX.CFB.read(new Uint8Array(buffer), { type: 'buffer' });
  const options = { packageCfb, sharedStrings: readSharedStrings(packageCfb), deferWrite: true, prependComment: true };
  const changes = [];
  for (const update of updates) {
    let result;
    if (Array.isArray(update.cells)) {
      let added;
      if (update.isNew) {
        added = await addTriageRowToWorkbook(buffer, update.studentId, update.values, parseInfo, rowLane, options);
        if (!added.ok) throw new Error(added.error);
      }
      result = applyStaffTriageCells(packageCfb, update, added?.targetRow ?? update.rowNumber);
      if (added) result.oldRow = added.oldRow;
    } else {
      result = update.isNew
        ? await addTriageRowToWorkbook(buffer, update.studentId, update.values, parseInfo, rowLane, options)
        : await updateTriageFieldValuesInWorkbook(buffer, update.studentId, update.values, parseInfo, options);
    }
    if (!result.ok) throw new Error(result.error);
    changes.push({ studentId: update.studentId, deleted: !!update.deleted, email: result.values.primaryEmail || update.values.lookupEmail || update.values.primaryEmail || update.originalEmail || '', values: result.values, targetRow: result.targetRow, oldRow: result.oldRow, newRow: result.newRow });
  }
  return { ok: true, output: await writeCompressedTriagePackage(packageCfb), sheetCount: (getZipEntryText(packageCfb, 'xl/workbook.xml').match(/<sheet\b/g) || []).length, changes };
};

const importStaffStrataRows = async (buffer, rows, headers) => {
  if (!Array.isArray(headers) || headers.length !== 25) throw new Error('Include the matching 25-column table header. Nothing was saved.');
  if (!Array.isArray(rows) || !rows.length || rows.some(row => !Array.isArray(row) || row.length !== 25)) throw new Error('Paste the complete 25-column Strata export.');
  if (rows.some(row => !/^S?\d{7}$/i.test(String(row[0]).trim()) || !/^[A-Z]{3,5}\d{3}$/i.test(String(row[6]).trim()))) throw new Error('Each Strata row needs a seven-digit student ID and a subject code in column G.');
  const cfb = XLSX.CFB.read(new Uint8Array(buffer), { type: 'buffer' });
  const path = findTriageSheetPath(cfb, ['StrataEnrolments']);
  const entry = path && getZipEntry(cfb, path);
  if (!entry?.content) throw new Error('The workbook has no StrataEnrolments sheet.');
  let xml = decodeUtf8(entry.content);
  const strings = readSharedStrings(cfb);
  const header = getRowValuesFromSheetXml(xml, 5, strings, 24);
  const normalize = value => String(value ?? '').trim().replace(/\s+/g,' ').toLowerCase();
  const mismatches = header.flatMap((expected,index) => normalize(expected) === normalize(headers[index]) ? [] : [`${XLSX.utils.encode_col(index)} (expected "${expected}", received "${headers[index]}")`]);
  if (mismatches.length) throw new Error(`Column headers do not match the saved workbook: ${mismatches.join('; ')}. Nothing was saved.`);
  if (normalizeHeader(header[0]) !== 'studentid' || normalizeHeader(header[6]) !== 'moduleuocid' || normalizeHeader(header[23]) !== 'academicyear') throw new Error('The Strata source columns do not match the 25-column export. Nothing was saved.');
  const styles = Array.from({ length: 25 }, (_, c) => getCellXmlFromSheetXml(xml, `${XLSX.utils.encode_col(c)}6`).match(/\bs="[^"]*"/)?.[0] || '');
  const lastRow = rows.length + 5;
  const seen = new Set();
  const cellsFor = number => (rows[number - 6] || []).map((value, column) => {
    const ref = `${XLSX.utils.encode_col(column)}${number}`, style = styles[column] ? ` ${styles[column]}` : '';
    const text = String(value ?? '');
    return [8,17,18,23].includes(column) && /^-?\d+(?:\.\d+)?$/.test(text.trim())
      ? `<c r="${ref}"${style}><v>${Number(text)}</v></c>`
      : `<c r="${ref}"${style} t="inlineStr"><is><t xml:space="preserve">${escapeXmlText(text)}</t></is></c>`;
  }).join('');
  xml = xml.replace(/<row\b[^>]*\br="(\d+)"[^>]*(?:\/>|(?<!\/)>[\s\S]*?<\/row>)/g, (row, numberText) => {
    const number = Number(numberText);
    if (number < 6) return row;
    seen.add(number);
    const start = row.match(/^<row\b[^>]*>/)[0].replace(/\/>$/, '>');
    const retained = [...row.matchAll(/<c\b[^>]*\br="([A-Z]+\d+)"[^>]*(?:\/>|(?<!\/)>[\s\S]*?<\/c>)/g)].filter(cell => colIndexFromCellRef(cell[1]) > 24).map(cell => cell[0]).join('');
    return `${start}${cellsFor(number)}${retained}</row>`;
  });
  for (let number = 6; number <= lastRow; number++) {
    if (seen.has(number)) continue;
    const row = `<row r="${number}">${cellsFor(number)}</row>`;
    const next = [...xml.matchAll(/<row\b[^>]*\br="(\d+)"[^>]*>/g)].find(match => Number(match[1]) > number);
    xml = next ? xml.slice(0,next.index) + row + xml.slice(next.index) : xml.replace('</sheetData>',row+'</sheetData>');
  }
  xml = expandSheetDimensionToRow(xml, lastRow);
  entry.content = encodeUtf8(xml); entry.size = entry.content.length;
  const relPath = path.replace(/([^/]+)$/, '_rels/$1.rels');
  for (const rel of getZipEntryText(cfb, relPath).matchAll(/<Relationship\b[^>]*>/g)) {
    if (!/\/table$/.test(getXmlAttr(rel[0],'Type'))) continue;
    const table = getZipEntry(cfb, resolveRelationshipTarget(path,getXmlAttr(rel[0],'Target')));
    if (!table?.content) continue;
    let tableXml = decodeUtf8(table.content);
    const tag = tableXml.match(/<table\b[^>]*>/)?.[0] || '';
    if (!/^StrataEnrolments$/i.test(getXmlAttr(tag,'displayName')) && !/^A5:Y\d+$/.test(getXmlAttr(tag,'ref'))) continue;
    tableXml = tableXml.replace(/(<(?:table|autoFilter)\b[^>]*\bref=")[^"]+("[^>]*>)/g, `$1A5:Y${lastRow}$2`);
    table.content = encodeUtf8(tableXml); table.size = table.content.length;
  }
  removeCalcChainFromWorkbookPackage(cfb);
  return { ok: true, output: await writeCompressedTriagePackage(cfb), sheetCount: (getZipEntryText(cfb,'xl/workbook.xml').match(/<sheet\b/g) || []).length, importedRows: rows.length };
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

self.onmessage = async (event) => {
  const data = event?.data || {};
  if (['saveStaffTriageRows','importStaffStrataRows'].includes(data.type)) {
    try {
      const result = data.type === 'saveStaffTriageRows' ? await saveStaffTriageRows(data.buffer,data.updates,data.parseInfo,data.rowLane) : await importStaffStrataRows(data.buffer,data.rows,data.headers);
      self.postMessage({ type: 'staffWorkbookUpdated', ...result });
    } catch (error) { self.postMessage({ type: 'staffWorkbookUpdated', ok: false, error: error.message }); }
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
      const result = await prependTriageCommentToWorkbook(data.buffer, data.studentId, data.comment, data.parseInfo);
      const transfer = result.output instanceof ArrayBuffer ? [result.output] : [];
      self.postMessage({
        type: 'triageCommentPrepended',
        ok: !!result.ok,
        output: result.output || null,
        next: result.next || '',
        oldRow: result.oldRow || null,
        newRow: result.newRow || null,
        error: result.error || '',
        sheetCount: result.sheetCount || null,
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
      const result = await updateTriageFieldValuesInWorkbook(data.buffer, data.studentId, data.values || {}, data.parseInfo);
      const transfer = result.output instanceof ArrayBuffer ? [result.output] : [];
      self.postMessage({
        type: 'triageFieldsUpdated',
        ok: !!result.ok,
        output: result.output || null,
        values: result.values || null,
        oldRow: result.oldRow || null,
        newRow: result.newRow || null,
        error: result.error || '',
        sheetCount: result.sheetCount || null,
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
      const result = await addTriageRowToWorkbook(data.buffer, data.studentId, data.values || {}, data.parseInfo, data.rowLane);
      const transfer = result.output instanceof ArrayBuffer ? [result.output] : [];
      self.postMessage({
        type: 'triageRowAdded',
        ok: !!result.ok,
        output: result.output || null,
        values: result.values || null,
        oldRow: result.oldRow || null,
        newRow: result.newRow || null,
        targetRow: result.targetRow || null,
        error: result.error || '',
        sheetCount: result.sheetCount || null,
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
