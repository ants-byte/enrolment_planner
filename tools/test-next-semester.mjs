import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const source=fs.readFileSync(new URL('../script.js',import.meta.url),'utf8');
const config=JSON.parse(fs.readFileSync(new URL('../semester-config.json',import.meta.url),'utf8'));
const section=(start,end)=>source.slice(source.indexOf(start),source.indexOf(end,source.indexOf(start)));
const context=vm.createContext({});
vm.runInContext(section('  function verifyGraduationPlan(','  const suggestedPlanRandomSeed =')+
  section('  function deliveryImpactMajorProfile(','  function vetTimetablePlan(')+
  section('  function analyseNextSemesterStudent(','  // Pure, worker-owned Summer analysis')+
  'this.analyse=analyseNextSemesterStudent;',context);
const core=Object.keys(config.subjects).filter(code=>config.subjects[code].core);
const major=Object.keys(config.subjects).filter(code=>config.subjects[code].majorStreams?.includes('SD'));
const electives=Object.keys(config.subjects).filter(code=>/^BIT[0-9]{3}$/.test(code)&&!core.includes(code)&&!major.includes(code)).slice(0,4);
const student=missing=>({id:'1234567',major:'SD',given:'A',family:'Student',completed:new Set([...core,...major,...electives].filter(code=>!missing.includes(code))),pendingBeforeStart:[],current:[],history:[{mark:80,date:'2026-11-01'}]});
const analyse=(record,cfg=config,options={},semester='S1')=>context.analyse(record,cfg,{year:2027,semester},{deadline:Date.now()+5000,...options});
let row=analyse(student(['BIT352']));
assert.equal(row.variants[0].remaining,1);
assert.deepEqual(Array.from(row.variants[0].offers),['BIT352'],'Do not recommend extra electives when all elective places are filled');
assert(row.variants[0].target.best&&!row.variants[0].targetRisk);
row=analyse(student(['BIT371','BIT372']));
assert(!row.variants[0].target.best&&row.variants[0].targetRisk,'Two capstones cannot be compressed into one semester');
row=analyse(student(['BIT318']),config,{},'S2');
assert(row.variants[0].targetRisk&&row.variants[0].target.offeringChanges.includes('BIT318'),'Preplanning identifies a needed offering outside the saved rotation');
const pending=student(['BIT352']);pending.pendingBeforeStart=['BIT352'];
assert.equal(analyse(pending).variants[0].remaining,1);
assert.equal(analyse(pending,config,{assumePass:true}).variants[0].remaining,0,'Pending results count only under the explicit assumption');
const unknown=analyse({id:'unknown',major:'',completed:new Set(core.slice(0,8)),current:[],pendingBeforeStart:[],history:[]});
assert(!unknown.majorConfirmed&&unknown.possibleMajors.length>1,'Do not silently select a major');

const fixture={subjects:{},programRequirements:{elective:4},subjectsRunning:{semester1Only:[],semester2Only:[]},capstone:{subjects:['BIT371','BIT372']},planningGuidance:{earlyCompletion:{minimumGrade:{minimumPercent:70}}}};
const fc=['BIT101','BIT102','BIT103','BIT104','BIT105','BIT106','BIT241','BIT352','BIT371','BIT372'];
const fm=['BIT211','BIT212','BIT213','BIT214','BIT215','BIT216'],fe=['BIT201','BIT202','BIT203','BIT204'];
fc.forEach(code=>fixture.subjects[code]={name:code,core:true});
fm.forEach(code=>fixture.subjects[code]={name:code,majorStreams:['SD']});
fe.forEach(code=>fixture.subjects[code]={name:code});
fixture.subjects.BIT241.prerequisites=['BIT101'];fixture.subjects.BIT352.prerequisites=['BIT241'];
fixture.subjects.BIT371.prerequisites=['BIT241'];fixture.subjects.BIT371.majorSubjectRequirement={minimumCompletedMajorSubjects:2,minimumCompletedOrConcurrentMajorSubjects:4};
fixture.subjects.BIT372.prerequisites=['BIT371'];
const sample=completed=>({id:'fixture',major:'SD',completed:new Set(completed),current:[],pendingBeforeStart:[],history:[{mark:80,date:'2026-11-01'}]});
const five=sample([...fc,...fm,...fe].filter(code=>!fc.slice(0,5).includes(code)));
assert(analyse(five,fixture).variants[0].target.best.overload,'A five-subject finish needs positive CR evidence');
five.history=[{mark:50,date:'2026-11-01'}];row=analyse(five,fixture);
assert(!row.variants[0].target.best&&row.variants[0].window.best,'The two adjacent checks answer different questions');
const chain=sample([...fc,...fm,...fe].filter(code=>!['BIT241','BIT352','BIT371','BIT372','BIT211'].includes(code)));
row=analyse(chain,fixture);assert(row.variants[0].risk&&!row.variants[0].window.best,'Prerequisite/capstone chains can prevent a two-semester finish');
const summer=sample([...fc.slice(0,6),...fm.slice(0,2),...fe.slice(0,2)]);
row=analyse(summer,fixture,{summer:true});let variant=row.variants[0];
assert.equal(variant.remaining,10);assert(variant.summerEligible&&variant.withSummer.best);
assert.equal(variant.withSummer.best.plan.find(period=>period.semester==='SS').codes.length,2);
const done=new Set(summer.completed);
for(const period of variant.withSummer.best.plan){
  assert(period.codes.length<=(period.semester==='SS'?2:5));
  period.codes.forEach(code=>assert((fixture.subjects[code].prerequisites||[]).every(pre=>done.has(pre)),'Summer cannot bypass prerequisites'));
  period.codes.forEach(code=>done.add(code));
}
const oneElective=sample([...fc.slice(0,5),...fm.slice(0,2),...fe.slice(0,3)]);
variant=analyse(oneElective,fixture,{summer:true}).variants[0];
assert(variant.summerEligible&&variant.withSummer.best);
const pair=variant.withSummer.best.plan.find(period=>period.semester==='SS').codes;
assert(pair.some(code=>['BIT241','BIT352'].includes(code))&&pair.some(code=>fe.includes(code)),'One elective place requires a permitted special core plus an elective');
const threeSlots=sample([...fc.slice(0,6),...fm.slice(0,3),fe[0]]);
assert(!analyse(threeSlots,fixture,{summer:true}).variants[0].summerEligible,'The special cohort requires exactly two elective places, or one plus the named core');
const blocked=structuredClone(fixture);blocked.subjects.BIT203.prerequisites=['BIT372'];blocked.subjects.BIT204.prerequisites=['BIT372'];
assert(!analyse(summer,blocked,{summer:true}).variants[0].withSummer.best,'Do not invent a pair when both elective prerequisites finish after Summer');
row=analyse(student(['BIT352']),config,{deadline:0});assert(!row.variants[0].target.complete&&row.variants[0].targetProblems.includes('Unverified'),'A time limit must not become proof of impossibility');
// Exercise the actual serialized worker and table builder used by the new Tools page.
let workerSource='',workerInstance,received=[],finished=false;
context.Blob=class {constructor(parts){this.source=parts.join('');}};
context.URL={createObjectURL:blob=>{workerSource=blob.source;return 'test-worker';},revokeObjectURL(){}};
context.Worker=class {constructor(){workerInstance=this;}postMessage(request){this.request=request;}terminate(){this.terminated=true;}};
context.document={};context.staffToolsContent=null;context.semesterConfig=config;
context.getConfiguredSemesterIdentity=()=>({year:2027,semester:'S1'});
context.escapeHtml=value=>String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll(String.fromCharCode(39),'&#39;');
const uiStart=source.indexOf('  let nextSemesterRows='),uiEnd=source.indexOf('  staffToolsContent?.addEventListener',uiStart);
vm.runInContext(source.slice(uiStart,uiEnd)+'this.startWorker=startNextSemesterWorker;this.table=buildNextSemesterPlannerTable;this.stop=stopNextSemesterPlanner;this.term=nextSemesterTerm;',context);
context.startWorker({students:[student(['BIT352'])],config,term:{year:2027,semester:'S1'},assumePass:false},false,result=>received.push(result),()=>{finished=true;},message=>assert.fail(message));
const worker=vm.createContext({postMessage:data=>workerInstance.onmessage({data})});vm.runInContext(workerSource,worker);worker.onmessage({data:workerInstance.request});
assert(finished&&workerInstance.terminated&&received.length===1);
assert.equal(received[0].variants[0].remaining,1);
const table=context.table([{row:received[0],variants:received[0].variants}],{year:2027,semester:'S1'});
assert(table.indexOf('Semester 1 problems')<table.indexOf('Semester 2 problems'));
assert(table.includes('data-next-details')&&table.includes('BIT352'));
assert.equal(context.term().year,2027);assert.equal(context.term().semester,'S1');
context.startWorker({students:[],config,term:{year:2027,semester:'S1'}},false,()=>{},()=>{},()=>{});context.stop();assert(workerInstance.terminated,'Leaving Tools terminates background work');
assert(source.includes('next: renderStaffNextSemester')&&fs.readFileSync(new URL('../index.html',import.meta.url),'utf8').includes('data-staff-tool='+String.fromCharCode(34)+'next'));
console.log('Next Semester passed: majors, pending results, offering changes, adjacent completion windows, overload evidence, capstone chains and constrained two-subject Summer pathways.');
