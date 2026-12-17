import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import '../associate-degree.js';
import {checkAssociateDegreeExit,getCourseInformation,searchEnrolmentRules} from '../mcp-information.mjs';
import worker from '../mcp-worker.mjs';

const config=JSON.parse(fs.readFileSync(new URL('../semester-config.json',import.meta.url),'utf8'));
const source=fs.readFileSync(new URL('../script.js',import.meta.url),'utf8');
const check=globalThis.SubjectPlannerAssociateDegree.check;
const core=Object.keys(config.subjects).filter(code=>config.subjects[code].core&&/^BIT[12]\d{2}$/.test(code));
const mixed=['NS','BA','SD'].flatMap(major=>Object.keys(config.subjects).filter(code=>!config.subjects[code].core&&config.subjects[code].majorStreams?.length===1&&config.subjects[code].majorStreams.includes(major)).slice(0,2));
assert.equal(mixed.length,6);
assert(check(config,{completed:[...core,...mixed]}).qualifiesNow,'Ten first/second-year cores plus six mixed-major subjects qualify');
const advancedCores=['BIT352','BIT314'];
const advancedElectives=check(config,{completed:[...core,...mixed.slice(0,4),...advancedCores]});
assert(advancedElectives.qualifiesNow&&advancedElectives.progress.core===10&&advancedElectives.progress.additional===6,'BIT352 and BIT314 can fill two further-subject places');
const missingEarlyCore=check(config,{completed:[...core.slice(0,9),...mixed.slice(0,5),...advancedCores]});
assert.equal(missingEarlyCore.progress.qualifyingSubjects,16);
assert.equal(missingEarlyCore.progress.core,9);
assert(!missingEarlyCore.qualifiesNow,'Third-year cores cannot replace a missing first/second-year core');
const seventhMajor=Object.keys(config.subjects).find(code=>config.subjects[code].majorStreams?.length&&!mixed.includes(code));
const nineCore=check(config,{completed:[...core.slice(0,9),...mixed,seventhMajor]});assert.equal(nineCore.progress.qualifyingSubjects,16);assert(!nineCore.qualifiesNow,'Sixteen subjects with only nine cores are insufficient');
const distinct=check(config,{completed:[...core.slice(0,10),...mixed,'BIT101','bit106','BIT236']});
assert.equal(distinct.progress.qualifyingSubjects,16,'Aliases and duplicate passed/credited subjects count once');
const unnamed=check(config,{completed:[...core.slice(0,10),...mixed.slice(0,4),'USE101','USE201']});
assert(unnamed.qualifiesNow&&unnamed.progress.core===10&&unnamed.progress.additional===6,'Approved USE elective credits count in the six further subjects');
assert(!check(config,{completed:[...core.slice(0,9),...mixed,'USE101']}).qualifiesNow,'Electives cannot replace a missing core');
const promote=globalThis.SubjectPlannerAssociateDegree.shouldPromote;
const credits=codes=>codes.map(code=>({'Enrolment Unit':code,'Result ID':'CRT'}));
assert(promote(config,{FMP:'FMP Diploma'}));
assert(promote(config,{FMP:'Y',Raw_History:credits(config.creditAndArticulation.codeEntryPresets.fmpDiploma)}));
assert(!promote(config,{FMP:'Y',Raw_History:credits(config.creditAndArticulation.codeEntryPresets.fmpAssociateDegree)}));
assert(!promote(config,{FMP:'FMP Associate Degree'})&&!promote(config,{FMP:'Advanced Diploma'})&&!promote(config,{FMP:'Y'})&&!promote(config,{}),'Only identified FMP Diploma students receive automatic promotion');
assert(!check(config,{completed:[],selected:[...core.slice(0,10),...mixed]}).qualifiesNow,'Selections never become completions');
assert.throws(()=>check(config,{completed:['BIT999']}),/Unknown/);
assert.throws(()=>check(config,{completed:[],selected:null}),/array/);
assert.throws(()=>check(config,{completed:[],maxLoad:null}),/Study load/);

const fixture={creditAndArticulation:{hebsitadRequirements:{total:16,core:10,additional:6}},semesterDetails:{year:2027,semester_S1_S2_SS:'S1'},subjectsRunning:{semester1Only:[],semester2Only:[]},subjects:{},timetable:{},oldCodes:{},capstone:{subjects:['BIT371','BIT372']},summerSchool:{notOfferedSubjects:['BIT371','BIT372']}};
const cores=Array.from({length:12},(_,i)=>`BIT${100+i}`),majors=Array.from({length:9},(_,i)=>`BIT${200+i}`);
cores.forEach(code=>fixture.subjects[code]={name:`Core ${code}`,core:true,prerequisites:[]});
majors.forEach((code,i)=>fixture.subjects[code]={name:`Major ${code}`,majorStreams:[['NS','BA','SD'][i%3]],prerequisites:[]});
const completed=[...cores.slice(0,8),...majors.slice(0,4)],target=['BIT108','BIT109','BIT204','BIT205'];
target.forEach((code,i)=>fixture.timetable[code]={day:['Monday','Tuesday','Wednesday','Thursday'][i],time:'AM',staffId:'T'+i});
let result=check(fixture,{completed});assert(result.possibleThisSemester&&!result.qualifiesNow);assert.deepEqual(new Set(result.recommended),new Set(target));
assert(check(fixture,{completed,selected:target}).selectedWouldQualify);
const replacement=check(fixture,{completed,selected:['BIT108','BIT109','BIT204','BIT208']});
assert.deepEqual(replacement.selectionChanges,{add:['BIT205'],remove:['BIT208']});assert.equal(replacement.recommended.length,4,'Recommend a replacement within the load, not a fifth subject');
const clash=structuredClone(fixture);clash.timetable.BIT109.day='Monday';assert(!check(clash,{completed}).possibleThisSemester);
const corequisite=structuredClone(fixture);corequisite.subjects.BIT204.corequisites=['BIT205'];assert(check(corequisite,{completed}).possibleThisSemester);
corequisite.timetable.BIT205.day='Wednesday';assert(!check(corequisite,{completed}).possibleThisSemester,'Concurrent subjects must not clash');
const prerequisite=structuredClone(fixture);prerequisite.subjects.BIT204.prerequisites=['BIT205'];assert(!check(prerequisite,{completed}).possibleThisSemester,'A selected subject cannot satisfy a prerequisite in the same semester');
const invalidTime=structuredClone(fixture);invalidTime.timetable.BIT205.time='UNKNOWN';assert(!check(invalidTime,{completed}).possibleThisSemester);
const notRunning=structuredClone(fixture);notRunning.subjectsRunning.semester2Only=['BIT205'];assert(!check(notRunning,{completed}).possibleThisSemester);
const five=structuredClone(fixture);five.timetable.BIT107={day:'Friday',time:'AM',staffId:'T5'};
const eleven=[...cores.slice(0,7),...majors.slice(0,4)];assert(!check(five,{completed:eleven}).possibleThisSemester);assert(check(five,{completed:eleven,maxLoad:5}).approvalRequired);
const summer=structuredClone(fixture);summer.semesterDetails.semester_S1_S2_SS='SS';assert(!check(summer,{completed}).possibleThisSemester);assert.throws(()=>check(summer,{completed,maxLoad:3}),/Summer/);
const capstone=structuredClone(fixture);capstone.subjects.BIT371={name:'Capstone',core:true,prerequisites:[],majorSubjectRequirement:{minimumCompletedMajorSubjects:3,minimumCompletedOrConcurrentMajorSubjects:5}};capstone.timetable={BIT371:{day:'Monday',time:'AM'}};
assert(!check(capstone,{completed:[...cores.slice(0,9),...majors.slice(0,6)]}).possibleThisSemester,'A core count cannot bypass capstone entry requirements');

// The latest BIT215 corequisite is also respected by Associate Degree combinations.
const both={completed:[...core.slice(0,10).filter(code=>code!=='BIT231'),...mixed.filter(code=>code!=='BIT215')],selected:['BIT231','BIT215']};
assert(checkAssociateDegreeExit(both).selectedWouldQualify);
const ui=vm.createContext({SubjectPlannerAssociateDegree:globalThis.SubjectPlannerAssociateDegree,semesterConfig:fixture,planningSemesterOffset:0,currentSemesterKey:'S1',
  subjectState:new Map(Object.keys(fixture.subjects).map(code=>[code,{completed:completed.includes(code),toggled:target.includes(code)}])),
  currentEnrolmentStudentRecord:new Set(),passForEnrolmentsOverrides:new Set(),withdrawnCurrentEnrolments:new Set(),electivePlaceholderState:[],fullLoadCap:4,summerLoadCap:2,
  getCurrentStudyCodes:()=>new Set(target),isOptionalSummerSemester:()=>false,isGraduatedStudentRecord:()=>false,
  getSubjectName:code=>fixture.subjects[code].name,getSemesterLabel:()=> 'Semester 1',escapeHtml:value=>String(value).replaceAll('<','&lt;'),
});
vm.runInContext(source.slice(source.indexOf('  const HEBSITAD_REQUIREMENTS ='),source.indexOf('  const buildInfoMessages ='))+'\nObject.assign(HEBSITAD_REQUIREMENTS,semesterConfig.creditAndArticulation.hebsitadRequirements);this.info=getAssociateDegreeInfoAlert;this.context=getAssociateDegreePlannerContext;',ui);
assert.equal(ui.info({}),null,'Other students can request an exit check but do not receive automatic promotion');
assert.equal(ui.info({FMP:'Associate Degree'}),null,'Do not promote this pathway to FMP Associate Degree graduates');
assert(ui.info({FMP:'Diploma'}).html.includes('10 first- and second-year core subjects plus 6 subjects'));assert(ui.info({FMP:'Diploma'}).html.includes('BIT108'));
ui.currentEnrolmentStudentRecord.add('BIT108');ui.passForEnrolmentsOverrides.add('BIT108');ui.subjectState.get('BIT108').completed=true;
assert.equal(ui.context().progress.qualifyingSubjects,12,'A planning pass override is not evidence that the exit award is already completed');
ui.currentEnrolmentStudentRecord.add('USE101');ui.fullLoadCap=6;assert.equal(ui.context().maxLoad,5,'Unexpected load and current-credit markers cannot break the Info panel');
ui.currentSemesterKey='S2';assert.equal(ui.info({FMP:'Diploma'}),null,'A configured-semester timetable must not become a future-semester promise');ui.currentSemesterKey='S1';
assert(source.includes('associateDegree: getAssociateDegreePlannerContext()'),'The same calculation is supplied to AI query context');
assert.deepEqual(getCourseInformation({codes:[]}).creditAndArticulation.hebsitadRequirements,{total:16,core:10,additional:6});
const rule=searchEnrolmentRules({sectionId:'rule-72d1af611f42'});assert(JSON.stringify(rule).includes('10 first- and second-year core subjects')&&!JSON.stringify(rule).includes('3 subjects from one'));
const call=async(method,params)=>{
  const response=await worker.fetch(new Request('https://planner.test/mcp',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:1,method,params})}),{});assert(response.ok);return response.json();
};
assert((await call('tools/list',{})).result.tools.some(tool=>tool.name==='check_associate_degree_exit'));
const answer=(await call('tools/call',{name:'check_associate_degree_exit',arguments:{completed:[...core.slice(-10),...mixed]}})).result;
assert(!answer.isError&&JSON.parse(answer.content[0].text).qualifiesNow,'The registered AI/MCP tool uses the shared exit-award calculation');
const chatSource=fs.readFileSync(new URL('../planner-chat.mjs',import.meta.url),'utf8');
const goalCode=chatSource.slice(chatSource.indexOf('  const latestText ='),chatSource.indexOf('  const requestedCodes ='))+'\nthis.associate=associateRequest;';
const metadata='Main planner context (student-entered):\n{"associateDegree":{"award":"HEBSITAD"}}\n\n';
const goal=messages=>{const context=vm.createContext({history:messages});vm.runInContext(goalCode,context);return context.associate;};
assert(!goal([{role:'user',content:metadata+'What can I study?'},{role:'assistant',content:'An Associate Degree exit may also be an option.'},{role:'user',content:metadata+'What about BIT215?'}]),'Incidental assistant advice and website metadata do not change the student goal');
assert(goal([{role:'user',content:metadata+'Can I exit with HEBSITAD?'},{role:'assistant',content:'Here are the options.'},{role:'user',content:metadata+'Which subjects should I choose?'}]),'Associate Degree follow-ups do not require an unrelated Bachelor major');
assert(!goal([{role:'user',content:'I want the Associate Degree exit'},{role:'assistant',content:'Here are the options.'},{role:'user',content:'I will continue with the Bachelor instead'}]));
console.log('Associate Degree passed: any-core/mixed-major counts, credits, swaps, timetable/corequisite/load constraints, Info message, AI context and live MCP handler.');
