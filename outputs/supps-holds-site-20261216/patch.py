from pathlib import Path
block='''    const suppSheet = workbook.Sheets?.['Supps&Holds'];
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
          const enrolled = String(record.Strata_Enrolment_Subjects || '').split(/[,;\\s]+/).includes(code) ||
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
          record.SuppsAndHolds = [...new Set([...(existing && existing !== '0' ? existing.split(/\\r?\\n/) : []),...entries])].join('\\n');
        }
      }
    }
'''
for name in ['script.js','workbook-parser-worker.js']:
    path=Path(name);source=path.read_text(encoding='utf-8')
    begin=source.index('function enrichStudentRecords(workbook, records) {')
    end=source.index('return records;',begin)
    indent='  ' if name=='script.js' else ''
    insert='\n'.join(indent+line[2:] if line.startswith('  ') else line for line in block.rstrip().split('\n'))+'\n'
    # The generated block follows the surrounding function body's two-space indentation.
    source=source[:end]+insert.lstrip(' ')+('    ' if name=='script.js' else '  ')+source[end:]
    source=source.replace("'InternationalOffice', 'CRT',", "'InternationalOffice', 'Supps&Holds', 'CRT',",1)
    if name=='script.js':
        source=source.replace('source-20261213-staff-dates','source-20261216-supps-holds')
        marker=source.index('  const formatSuppsAndHoldsItems =')
        pos=source.index(".split(',')",marker);source=source[:pos]+source[pos:].replace(".split(',')",r'.split(/\r?\n|,/)',1)
    path.write_text(source,encoding='utf-8',newline='')
