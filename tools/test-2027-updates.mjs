import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const source = fs.readFileSync(new URL('../script.js', import.meta.url), 'utf8');
const config = JSON.parse(fs.readFileSync(new URL('../semester-config.json', import.meta.url), 'utf8'));
const ctx = vm.createContext({
  normalizeHeader: value => String(value ?? '').toLowerCase().replace(/[^a-z0-9]/g, ''),
  resolveLegacyCode: code => ({ mapped: config.oldCodes[code] || code }),
  getGradeStatus: grade => /^(CRT|RPL|P|CR|D|HD)$/.test(grade || '') ? 'pass' : 'fail',
});
vm.runInContext(source.slice(source.indexOf('  const calculateEarlyGradPlans ='), source.indexOf('\n  let earlyGradCache')) + '\nthis.calculate = calculateEarlyGradPlans;', ctx);
vm.runInContext(source.slice(source.indexOf('  function creditReviewDetails('), source.indexOf('  function creditDocumentHref(')), ctx);
const history = codes => codes.map(code => ({ 'Enrolment Unit': code, 'Result ID': 'CRT' }));
for (const [proposed, credited] of [
  ['USE101 USE201 USE202', ['USE101','USE102','USE201']],
  ['USE101 USE102 USE201', ['USE101','USE201','USE202']],
]) {
  const review = ctx.creditReviewDetails({ 'Proposed credit codes': proposed, Raw_History: history(credited) });
  assert.equal(review.mismatch.length, 0);
}
assert.equal(ctx.creditReviewDetails({ 'Proposed credit codes': 'BIT245', Raw_History: history(['BIT216']) }).mismatch.length, 0);
assert.equal(ctx.creditReviewDetails({ 'Proposed credit codes': 'USE101 USE201 USE202 USE301', Raw_History: history(['USE101','USE102','USE201','USE202']) }).mismatch.length, 2);
const subjects = Object.fromEntries(['BIT106','BIT111','BIT230','BIT242','BIT371','BIT372'].map((code,index,all) => [code, {
  prerequisites: index < 2 ? [] : index === 2 ? ['BIT106','BIT111'] : [all[index-1]],
  corequisites: [], availability: 'Any',
}]));
const input = { subjects, majors: { ns: [] }, major: 'ns', core: Object.keys(subjects),
  completed: ['BIT106','BIT111'], current: [], start: { year: 2027, semester: 'S1' }, electiveLimit: 0, useCredits: 0,
  capstone: { start: 'BIT371', end: 'BIT372', minimumCompleted: 0, minimumConcurrent: 0 },
  standardLoad: 4, hasPriorHistory: true, planningModes: [] };
assert.deepEqual(config.subjects.BIT215.prerequisites,['BIT106']);
assert.deepEqual(config.subjects.BIT215.corequisites,['BIT231']);
const bit215Input={...input,subjects:{...subjects,BIT231:{...config.subjects.BIT231,availability:'Any'},BIT215:{...config.subjects.BIT215,availability:'Any'}},core:[...input.core,'BIT231','BIT215'],current:['BIT231','BIT215'],concurrentRetry:true};
assert(ctx.calculate(bit215Input).baseline.plan[0].codes.includes('BIT215'),'BIT231 and BIT215 can be studied together');
const afterDatabase=ctx.calculate({...bit215Input,completed:[...input.completed,'BIT231'],current:['BIT215']}).baseline;
assert(afterDatabase.plan[0].codes.includes('BIT215')&&!afterDatabase.plan[0].codes.includes('BIT231'),'A prior BIT231 pass satisfies the corequisite without repeating it');
assert.equal(ctx.calculate({...bit215Input,completed:['BIT111']}).baseline,null,'BIT106 must still be completed before BIT215');
assert.equal(ctx.calculate({...bit215Input,completed:['BIT106']}).baseline,null,'BIT231 retains its own prerequisite');
const requisiteContext=vm.createContext({prerequisites:{BIT215:config.subjects.BIT215.prerequisites},corequisites:{BIT215:config.subjects.BIT215.corequisites}});
vm.runInContext(source.slice(source.indexOf('  const getRequisiteStatus ='),source.indexOf('  const getCapstoneRequirement ='))+'\nthis.status=getRequisiteStatus;',requisiteContext);
assert(!requisiteContext.status({id:'BIT215',completedSet:new Set(['BIT106']),plannedSet:new Set(),usePlanned:false}).coreqMetPlanned,'BIT215 alone still requires BIT231 to be passed or selected');
const result = ctx.calculate(input);
const workerResult = vm.runInNewContext(`(${ctx.calculate.toString()})(${JSON.stringify(input)})`);
assert.equal(workerResult.baseline.concurrentGroups[0].join(','), 'BIT230,BIT242', 'recursive search survives worker serialization');
assert.equal(result.baseline.concurrentGroups[0].join(','), 'BIT230,BIT242', 'first feasible preference');
assert.equal(result.baseline.plan.filter(term => term.semester !== 'SS').length, 3, 'remove the extra capstone semester');
assert.ok(result.baseline.plan.some(term => term.codes.includes('BIT230') && term.codes.includes('BIT242')));
const done = new Set(input.completed);
for (const term of result.baseline.plan) {
  const concurrent = new Set([...done, ...term.codes]);
  for (const code of term.codes) {
    assert.ok(!done.has(code));
    for (const pre of subjects[code].prerequisites) assert.ok(done.has(pre) ||
      result.baseline.concurrentGroups.some(group => group.includes(code) && group.includes(pre) && concurrent.has(pre)));
  }
  term.codes.forEach(code => done.add(code));
}
assert.equal(done.size, input.core.length);
const later = ctx.calculate({ ...input, completed: ['BIT106','BIT111','BIT230'] });
assert.equal(later.baseline.concurrentGroups[0].join(','), 'BIT242,BIT371', 'exclude completed subjects');
assert.equal(config.creditAndArticulation.codeEntryPresets.melbournePolytechnicCertificateIVCyberSecurity.join(','), 'BIT121,BIT106');
const warningContext = vm.createContext({ staffFacing: true,
  staffWorkbookState: { getStudentRecord: () => ({ Passed_subjects: 'passed', Results_List: 'results' }) },
  parseManualEntriesFromText: text => text === 'passed' ? { resolvedSubjectCodes: ['BIT242'] }
    : { resolvedSubjectCodes: ['BIT242'], resultEntries: [{ id: 'BIT242', result: warningContext.grade }] },
  validSubjectCodes: new Set(['BIT230','BIT242']), prerequisites: { BIT242: ['BIT230'] },
  getGradeStatus: ctx.getGradeStatus, normalizeGradeToken: grade => grade,
  creditGradeTokens: new Set(['CRT','RPL']), subjectState: new Map(), workbookCurrent: new Map(),
  getSubjectName: code => config.subjects[code]?.name || code, escapeHtml: value => value,
});
vm.runInContext('let creditTransferWarning, creditTransferWarningActive;'+source.slice(source.indexOf('  const updateCreditTransferWarning ='), source.indexOf('  const canSelectPlanned ='))+
  '\nthis.warning = () => { updateCreditTransferWarning(); return creditTransferWarning; };', warningContext);
for (const grade of ['CRT','RPL']) { warningContext.grade = grade; assert.equal(warningContext.warning(), null); }
for (const grade of ['P','CR']) { warningContext.grade = grade; assert.ok(warningContext.warning(), 'an actual passing grade still identifies missing prerequisite history'); }
vm.runInContext(source.slice(source.indexOf('  function studentDetailValue('), source.indexOf('  function isProposedCredit(')) + '\nthis.funding = getStudentFunding;', ctx);
assert.equal(ctx.funding({ Funding_Source: 'FH', Nationality: 'Australian' }), 'FH', 'explicit funding takes priority');
assert.equal(ctx.funding({ Residency: 'Australian Citizen' }), 'SHD');
assert.equal(ctx.funding({ Residency: 'Temporary Entry Prmt' }), '', 'do not infer a country from visa status');
console.log('2027 checks passed: USE equivalence, legacy credits, ordered corequisite plans, no duplicate completions, Certificate IV preset.');
