// Shared by the website and the read-only AI tools.
(() => {
  'use strict';
  const shouldPromote = (config, record) => {
    const fmp=String(record?.FMP||'').trim();
    if(!fmp||/^(false|no|n|0)$/i.test(fmp)||/associate|advanced/i.test(fmp))return false;
    if(/diploma/i.test(fmp))return true;
    // For a generic FMP marker, distinguish the recorded articulation credit patterns.
    const normalise=code=>{
      const seen=new Set();code=String(code||'').trim().toUpperCase();
      while(config.oldCodes?.[code]&&!seen.has(code)){seen.add(code);code=config.oldCodes[code];}
      return code;
    };
    const credits=new Set((record.Raw_History||[]).filter(row=>/^(CRT|RPL)$/i.test(String(row['Result ID']||'').trim())).flatMap(row=>String(row['Enrolment Unit']||'').match(/\b(?:BIT|USE)\d{3}\b/gi)||[]).map(normalise));
    const presets=config.creditAndArticulation.codeEntryPresets||{};
    const matches=codes=>Array.isArray(codes)&&codes.length>0&&codes.every(code=>credits.has(normalise(code)));
    return matches(presets.fmpDiploma)&&!matches(presets.fmpAssociateDegree);
  };
  const check = (config, input = {}) => {
    if (!input || typeof input !== 'object' || Array.isArray(input) || Object.keys(input).some(key => !['completed','selected','maxLoad'].includes(key))) throw new Error('Provide completed subjects, optional selected subjects and an optional study load.');
    const requirements = config.creditAndArticulation.hebsitadRequirements;
    if (![requirements.total,requirements.core,requirements.additional].every(n => Number.isInteger(n) && n > 0) || requirements.core + requirements.additional !== requirements.total) throw new Error('Invalid Associate Degree requirements.');
    const subjects = config.subjects;
    const isExitCore = code => subjects[code]?.core && /^BIT[12]\d{2}$/.test(code);
    const normalise = (values, label) => {
      if (!Array.isArray(values) || values.length > 100 || values.some(code => typeof code !== 'string')) throw new Error(`${label} must be an array of subject codes.`);
      return [...new Set(values.map(value => {
        let code = value.trim().toUpperCase();const seen = new Set();
        while (config.oldCodes?.[code] && !seen.has(code)) { seen.add(code);code = config.oldCodes[code]; }
        if (!subjects[code] && !/^USE\d{3}$/.test(code)) throw new Error(`Unknown subject code: ${code}.`);
        return code;
      }))];
    };
    const completed = new Set(normalise(input.completed === undefined ? [] : input.completed,'Completed'));
    const selected = normalise(input.selected === undefined ? [] : input.selected,'Selected').filter(code => !completed.has(code));
    if (selected.some(code => !subjects[code])) throw new Error('Selected subjects must be named BIT subjects.');
    const semester = config.semesterDetails.semester_S1_S2_SS;
    const maxLoad = input.maxLoad === undefined ? (semester === 'SS' ? 2 : 4) : input.maxLoad;
    if (!Number.isInteger(maxLoad) || maxLoad < 1 || maxLoad > (semester === 'SS' ? 2 : 5)) throw new Error('Study load must be 1 to 4 subjects, or 5 with approval; Summer permits at most 2.');
    const counts = codes => {
      const eligible = [...codes].filter(code => subjects[code] || /^USE\d{3}$/.test(code));
      const core = eligible.filter(isExitCore).length;
      const additional = eligible.length - Math.min(core,requirements.core);
      return {core,additional,qualifyingSubjects:eligible.length,coreRemaining:Math.max(0,requirements.core-core),additionalRemaining:Math.max(0,requirements.additional-additional),qualifies:core>=requirements.core && eligible.length>=requirements.total};
    };
    const progress = counts(completed);
    const result = {award:'HEBSITAD',requirements:{total:requirements.total,core:requirements.core,additional:requirements.additional},semester:{year:config.semesterDetails.year,semester},progress,subjectsNeeded:Math.max(progress.coreRemaining,requirements.total-progress.qualifyingSubjects,0),qualifiesNow:progress.qualifies,possibleThisSemester:false,selectedWouldQualify:false,recommended:[],alternatives:[],qualifyingOptions:[],selectionChanges:{add:[],remove:[]},maxLoad,approvalRequired:false,conditional:true,timetableProvisional:!!config.semesterPreparation?.provisionalTimetable,ignoredCompleted:[...completed].filter(code=>!subjects[code]&&!/^USE\d{3}$/.test(code))};
    if (progress.qualifies) return {...result,status:'requirements-met',selectedWouldQualify:true};
    if (result.subjectsNeeded > maxLoad) return {...result,status:'more-than-one-semester-needed'};
    const offered = code => {
      const unit = config.timetable[code];
      if (!unit || config.readingUnits?.[code] || !['Monday','Tuesday','Wednesday','Thursday','Friday'].includes(unit.day) || !['AM','PM'].includes(unit.time)) return false;
      if (semester === 'SS') return !config.capstone.subjects.includes(code) && !(config.summerSchool?.notOfferedSubjects || []).includes(code);
      return !(config.subjectsRunning.semester1Only.includes(code) && semester !== 'S1' || config.subjectsRunning.semester2Only.includes(code) && semester !== 'S2');
    };
    const candidates = Object.keys(subjects).filter(code => !completed.has(code) && offered(code) && (subjects[code].prerequisites || []).every(pre => completed.has(pre))).sort((a,b) => Number(!!isExitCore(b))-Number(!!isExitCore(a)) || a.localeCompare(b));
    const valid = chosen => {
      if(chosen.length>maxLoad || chosen.some(code=>!candidates.includes(code)))return false;
      const after = new Set([...completed,...chosen]);
      return chosen.length<=maxLoad && chosen.every((code,i) => candidates.includes(code) &&
        !chosen.slice(i+1).some(other => config.timetable[code].day===config.timetable[other].day && config.timetable[code].time===config.timetable[other].time) &&
        (subjects[code].corequisites || []).every(pre => after.has(pre)) &&
        (!subjects[code].majorSubjectRequirement || ['NS','BA','SD'].some(major => {
          const majors = Object.keys(subjects).filter(c=>subjects[c].majorStreams?.includes(major));
          const rule = subjects[code].majorSubjectRequirement;
          return majors.filter(c=>completed.has(c)).length>=rule.minimumCompletedMajorSubjects && majors.filter(c=>after.has(c)).length>=rule.minimumCompletedOrConcurrentMajorSubjects;
        })));
    };
    const chosenQualifies = chosen => valid(chosen) && counts(new Set([...completed,...chosen])).qualifies;
    result.selectedWouldQualify = chosenQualifies(selected);
    const options = new Set(),examples = [];
    const score = chosen => [selected.filter(code=>!chosen.includes(code)).length,chosen.length,chosen.filter(code=>!selected.includes(code)).length];
    const compare = (a,b) => {const x=score(a),y=score(b);return x[0]-y[0] || x[1]-y[1] || x[2]-y[2] || a.join(',').localeCompare(b.join(','));};
    const walk = (at,chosen) => {
      if (chosen.length>=result.subjectsNeeded && chosenQualifies(chosen)) {
        chosen.forEach(code=>options.add(code));examples.push([...chosen]);examples.sort(compare);if(examples.length>3)examples.pop();
      }
      if(chosen.length===maxLoad)return;
      for(let i=at;i<candidates.length;i++) {
        const code=candidates[i];
        if(chosen.some(other=>config.timetable[code].day===config.timetable[other].day && config.timetable[code].time===config.timetable[other].time))continue;
        walk(i+1,[...chosen,code]);
      }
    };
    walk(0,[]);
    if (!examples.length) return {...result,status:'no-confirmed-combination-this-semester'};
    result.possibleThisSemester = true;result.status = 'possible-this-semester';result.recommended = examples[0];result.alternatives = examples.slice(1);result.qualifyingOptions = [...options].sort();
    result.selectionChanges = {add:result.recommended.filter(code=>!selected.includes(code)),remove:selected.filter(code=>!result.recommended.includes(code))};
    result.approvalRequired = result.recommended.length>4;
    return result;
  };
  globalThis.SubjectPlannerAssociateDegree = Object.freeze({check,shouldPromote});
})();
