/* Shared by the website, calculation workers and AI eligibility service. */
function createAcademicProgress() {
  const field = (row, ...names) => {
    const key = value => String(value || '').toLowerCase().replace(/[^a-z0-9]/g, '');
    for (const name of names) {
      const found = Object.keys(row || {}).find(value => key(value) === key(name));
      if (found !== undefined && String(row[found] ?? '').trim()) return String(row[found]).trim();
    }
    return '';
  };
  const number = value => {
    const words = {zero:0,one:1,two:2,three:3,four:4,five:5,six:6};
    const text = String(value).trim().toLowerCase();
    return Object.hasOwn(words,text) ? words[text] : /^\d+$/.test(text) ? Number(text) : null;
  };
  const parse = (row, fallback, source = 'APP APR') => {
    const type = field(row,'APP or APR','APR APP','APR_APP','APP APR').toUpperCase().match(/\b(APP|APR)\b/)?.[1];
    if (!type) return null;
    const comment = field(row,'Conditions Set','APR_APP_Condition','Condition','Conditions');
    const excluded = /^(yes|y|true|1)$/i.test(field(row,'Excluded')) || /\bexcluded\b/i.test(comment) && !/\bnot excluded\b/i.test(comment);
    const explicit = number(field(row,'Subject Limit'));
    const tokens = [...comment.matchAll(/\b(?:\d+|zero|one|two|three|four|five|six)\b/gi)].map(match=>number(match[0]));
    const match = comment.match(/\b(?:enrol(?:l)?(?:ment)?\s+(?:in\s+)?|restrict(?:ed)?\s+(?:to\s+)?|(?:maximum|max|only|limit(?:ed)?)\s*(?:of|to)?\s*)(\d+|zero|one|two|three|four|five|six)\s*(?:subjects?|units?)\b/i)
      || comment.match(/\b(\d+|zero|one|two|three|four|five|six)\s*(?:subjects?|units?)\s*(?:maximum|max|only)\b/i);
    const inferred = match ? number(match[1]) : null;
    const notes = [];
    if (!excluded && explicit !== null && !tokens.includes(explicit)) notes.push(`Subject Limit ${explicit} is not confirmed in Conditions Set; staff must reconcile the two fields.`);
    if (explicit === null && inferred !== null) notes.push(`Subject limit ${inferred} interpreted from Conditions Set: “${comment}”.`);
    const year = Number(field(row,'Year')) || fallback.year;
    const rawSemester = field(row,'Semester','Sem','Period');
    const semester = /^(?:S|SEM(?:ESTER)?\s*)?([12])$/i.exec(rawSemester)?.[1];
    const dateText = field(row,'Date','Meeting Date','Review Date');
    const dateParts = dateText.match(/^(\d{1,2})[/-](\d{1,2})[/-](\d{4})/);
    const date = dateParts ? new Date(+dateParts[3],+dateParts[2]-1,+dateParts[1]) : dateText ? new Date(dateText) : null;
    const dated = date && Number.isFinite(date.getTime());
    const term = source==='APP APR'?{...fallback}:{year:field(row,'Year') ? year : dated ? date.getFullYear() : 0,semester:semester ? `S${semester}` : dated ? date.getMonth()<6?'S1':'S2' : fallback.semester};
    if(!term.year)notes.push('History entry has no valid year/date; confirm its semester before applying it.');
    const limit = excluded ? 0 : explicit ?? inferred;
    const required = [], forbidden = [];
    for (const sentence of comment.split(/[.;\n]/)) {
      const codes = sentence.toUpperCase().match(/\bBIT\s*\d{3}\b/g)?.map(code=>code.replace(/\s/g,'')) || [];
      if (/\b(?:must not|cannot|do not|not permitted|not allowed)\b/i.test(sentence)) forbidden.push(...codes);
      else if (/\b(?:must|enrol(?:l)?\s+in|repeat|retake)\b/i.test(sentence)) required.push(...codes);
    }
    const unresolved = !comment || !term.year || /meeting outcome\s*\?/i.test(comment) || !excluded && explicit !== null && !tokens.includes(explicit)
      || limit === null && !required.length && !forbidden.length;
    if (unresolved) notes.push('Conditions need staff interpretation; a calculated plan is provisional, not approval to enrol.');
    if (source === 'APP APR') notes.push(`Current-sheet entry assigned to ${term.year} Semester ${term.semester.slice(1)}; Summer enrolments do not determine this period.`);
    return {type,source,...term,limit,excluded,required:[...new Set(required)],forbidden:[...new Set(forbidden)],comment,inferred:explicit===null&&inferred!==null,notes,unresolved};
  };
  const forTerm = (rules = [], term, followApr = true) => {
    const active = rules.filter(rule=>term.semester!=='SS'&&rule.year===term.year&&rule.semester===term.semester);
    const applied = active.filter(rule=>rule.type==='APP'||followApr);
    const limits = applied.map(rule=>rule.limit).filter(value=>Number.isInteger(value)&&value>=0);
    return {active,limit:limits.length?Math.min(...limits):null,required:[...new Set(applied.flatMap(rule=>rule.required||[]))],forbidden:[...new Set(applied.flatMap(rule=>rule.forbidden||[]))],review:active.some(rule=>rule.unresolved),mandatory:active.some(rule=>rule.type==='APP')};
  };
  const check = (rules, term, chosen, completed = [], followApr = false) => {
    const progress = forTerm(rules,term,followApr), done = new Set(completed), issues = [];
    if (progress.limit !== null && chosen.length>progress.limit) issues.push(`Academic progress subject limit: ${progress.limit}; selected ${chosen.length}.`);
    for (const code of progress.forbidden) if(chosen.includes(code)) issues.push(`Academic progress directions prohibit ${code} in this semester.`);
    for (const code of progress.required) if(!done.has(code)&&!chosen.includes(code)) issues.push(`Academic progress directions require ${code} in this semester.`);
    return issues;
  };
  const minimumSemesters = (rules, start, remaining, load = 4) => {
    let term={...start},count=0;
    while(remaining>0&&count<100){
      if(term.semester!=='SS'){
        remaining-=Math.min(load,forTerm(rules,term,true).limit??load);
        count++;
      }
      term=term.semester==='S1'?{year:term.year,semester:'S2'}:{year:term.year+1,semester:'S1'};
    }
    return count;
  };
  const valid = (rules, subjects) => Array.isArray(rules)&&rules.length<=50&&rules.every(rule=>
    rule&&['APP','APR'].includes(rule.type)&&Number.isInteger(rule.year)&&rule.year>=1900&&rule.year<=2100&&['S1','S2'].includes(rule.semester)&&
    (rule.limit===null||Number.isInteger(rule.limit)&&rule.limit>=0&&rule.limit<=6)&&
    ['required','forbidden'].every(key=>Array.isArray(rule[key])&&rule[key].length<=40&&rule[key].every(code=>Object.hasOwn(subjects,code))));
  return {field,parse,forTerm,check,minimumSemesters,valid};
}
globalThis.SubjectPlannerProgress = createAcademicProgress();
globalThis.SubjectPlannerProgress.create = createAcademicProgress;
