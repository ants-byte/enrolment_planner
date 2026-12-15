import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const source=fs.readFileSync(new URL('../script.js',import.meta.url),'utf8');
const workerSource=fs.readFileSync(new URL('../workbook-parser-worker.js',import.meta.url),'utf8');
const config=JSON.parse(fs.readFileSync(new URL('../semester-config.json',import.meta.url),'utf8'));
const section=(text,start,end)=>{const a=text.indexOf(start),b=text.indexOf(end,a);assert(a>=0&&b>a,`Missing section: ${start}`);return text.slice(a,b);};
const code=(start,end)=>section(source,start,end);
const context=vm.createContext({structuredClone});
vm.runInContext(code('  const calculateEarlyGradPlans =','  const suggestedPlanRandomSeed =')+
  code('  function deliveryImpactMajorProfile(','  let deliveryImpactReport =')+
  code('  function createSummerPlannerEngine(','  const summerPlannerGroups='),context);
const codes=Object.keys(config.subjects).filter(code=>/^BIT\d{3}$/.test(code));
const core=codes.filter(code=>config.subjects[code].core),major=codes.filter(code=>(config.subjects[code].majorStreams||[]).includes('SD'));
const electives=codes.filter(code=>!core.includes(code)&&!major.includes(code)).slice(0,4);
const student=(id,missing,marks=[65])=>({id,given:'Test',family:'Student',major:'SD',completed:[...core,...major,...electives].filter(code=>!missing.includes(code)),current:[],pending:[],failed:0,history:marks.map(mark=>({code:'BIT105',mark,grade:mark>=60?'CR':'N',date:'2026-11-01'}))});
const base={config,year:2026,threshold:60,method:'mean',today:new Date('2026-12-13').getTime(),cutoff:new Date('2025-12-13').getTime()};
const analyse=(students,selection,extra={})=>context.createSummerPlannerEngine({...base,students,...extra}).report(selection);
const chainInput={subjects:Object.fromEntries(['A','B','C','D'].map((c,i)=>[c,{prerequisites:i?['ABCD'[i-1]]:[],availability:i%2?'S2':'S1'}])),core:['A','B','C','D'],majors:{SD:[]},major:'SD',completed:[],current:[],start:{year:2026,semester:'SS'},electiveLimit:0,useCredits:0,capstone:{start:'C',end:'D',minimumCompleted:0,minimumConcurrent:0},deadline:Date.now()+1000};
const exactChain=context.verifyGraduationPlan(chainInput);assert(exactChain.complete);assert.equal(exactChain.best.finish,5,'Prerequisites, rotations and consecutive capstones determine the earliest date');
const shortHorizon=context.verifyGraduationPlan({...chainInput,horizon:5});assert(shortHorizon.complete&&!shortHorizon.best);assert(shortHorizon.reason.includes('horizon'));
assert(!context.verifyGraduationPlan({...chainInput,deadline:0}).complete,'A deadline never proves infeasibility');
const impossibleChain=structuredClone(chainInput);impossibleChain.subjects.D.availability='S1';impossibleChain.deadline=Date.now()+1000;assert.equal(context.verifyGraduationPlan(impossibleChain).best,null,'Capstone cannot be postponed beyond the next regular semester');
const missedCapstone={...chainInput,completed:['A','B','C'],standardLoad:4,finalOverloadOnly:true,concurrentRetry:true,planningModes:[],deadline:Date.now()+1000};
assert.equal(vm.runInContext('calculateEarlyGradPlans',context)(missedCapstone).baseline,null);assert.equal(context.verifyGraduationPlan(missedCapstone).best,null,'An already-started capstone must finish in the next regular semester in both searches');
const [one,two,blocked]=analyse([student('one',['BIT352']),student('two',['BIT352','BIT241']),student('chain',['BIT317','BIT371','BIT372'])],['BIT241','BIT352']);
assert(one.categories.r1&&!one.categories.r2);assert(two.categories.r2&&!two.categories.r1);
assert(two.best.chosen.length===2&&two.early);assert(!blocked.early&&blocked.blocked.includes('BIT317 From:'));
assert(!analyse([student('pre',['BIT242','BIT352'])],['BIT352'])[0].eligible.length);
const pending={...student('pending',['BIT242','BIT352']),pending:['BIT242']};
assert(analyse([pending],['BIT352'],{assumePass:true})[0].eligible.includes('BIT352'));assert(!pending.completed.includes('BIT242'));
const low=analyse([student('low',['BIT108','BIT112','BIT241','BIT314','BIT352'],Array(8).fill(20))],['BIT241','BIT352'])[0];
assert(low.categories.low56);assert.equal(low.high.mean,36);assert.equal(low.low.mean,18);
const overload=analyse([student('six',['BIT105','BIT106','BIT108','BIT111','BIT112','BIT121'],[65])],['BIT112'])[0];
assert(overload.early&&overload.best.overload&&overload.best.conditional,'A Summer mark below the current average can affect CR approval');
const cycle=structuredClone(config);cycle.subjects.BIT352.prerequisites=['BIT352'];
const unresolved=analyse([student('cycle',['BIT108','BIT352'])],['BIT108'],{config:cycle})[0];
assert(unresolved.eligible.includes('BIT108'));assert.equal(unresolved.best,null);
assert(!unresolved.blocked.includes('No selected subject is prerequisite-ready'));assert(unresolved.blocked.includes('No complete sequence found'));
assert(!unresolved.blocked.includes('BIT317 is still needed'));
const onlyMath=context.createSummerPlannerEngine({...base,students:[student('math',['BIT112'])]}).options();
assert.equal(onlyMath.steps[0].code,'BIT112','Do not recommend already completed zero-demand subjects');
const verified=context.createSummerPlannerEngine({...base,students:[student('one',['BIT352']),student('two',['BIT352','BIT241']),student('blocked',['BIT317','BIT371','BIT372'])]}).report(['BIT241','BIT352'],null,true);
assert.equal(verified[0].verification.status,'verified-earlier');assert(verified[0].best.verified&&verified[0].baseline.verified);
assert.equal(verified[2].verification.status,'verified-no-earlier');
const verifiedDates=context.calculateDeliveryCompletion({major:'SD',completed:new Set(student('dated',['BIT352']).completed),current:[],hasHistory:true},config,2027*2,{},true);assert(verifiedDates.after.SD.verified);
const timed=context.createSummerPlannerEngine({...base,students:[student('timed',['BIT352'])]});const preview=timed.report(['BIT352'])[0];
const interrupted=timed.report(['BIT352'],null,true,-1)[0];assert.equal(interrupted.verification.status,'unverified');assert.equal(interrupted.best.finish,preview.best.finish);
const extraGroups=analyse([student('seven',core.filter(c=>!['BIT371','BIT372'].includes(c)).slice(0,7)),student('eleven',core.filter(c=>!['BIT371','BIT372'].includes(c)).slice(0,11))],[]);
assert(extraGroups[0].categories.r7&&extraGroups[1].categories.r11);
// Neither single offering advances this student; the pair does. Check whole sets, not greedy additions.
const pairConfig=structuredClone(config),pairMissing=['BIT105','BIT106','BIT108','BIT111','BIT112','BIT121'];
pairMissing.forEach(c=>{pairConfig.subjects[c].prerequisites=[];pairConfig.subjects[c].corequisites=[];});
const paired=context.createSummerPlannerEngine({...base,config:pairConfig,students:[student('pair',pairMissing,Array(20).fill(20))]}).options();
assert(paired.complete);assert.equal(paired.sets[0].total,0);assert.equal(paired.sets[1].total,1);assert.equal(paired.steps[0].total,0);assert.equal(paired.steps[1].total,1);assert.equal(paired.steps[1].verifiedTotal,1);
const cancelledOptions=context.createSummerPlannerEngine({...base,students:[student('one',['BIT352'])]}).options(null,0);assert(!cancelledOptions.complete&&!cancelledOptions.setsComplete);
const warnings=analyse([student('unsure',['BIT371','BIT372'])],['BIT352'])[0];
assert(!warnings.early);assert(warnings.blocked.includes('BIT372 From:'));

// Merits and freshness use academic results; credits and pending grades do not become zero marks.
const academic=vm.createContext({
  semesterConfig:config,studentDetailValue:record=>record.Major||'',getCreditValidationSemester:()=>({index:4053}),isCreditValidationStudent:()=>true,
  getStudentRecordId:record=>record.id,isGraduatedStudentRecord:record=>!!record.graduated,getMajorNameFromKey:key=>({ns:'Cyber Security',ba:'AI Data Analytics',sd:'Intelligent Software Development'})[key],
  resolveLegacyCode:code=>({mapped:config.oldCodes[code]||code}),parseManualEntriesFromText:()=>({resultEntries:[],currentEntries:[]}),parseCurrentEntriesFromResults:()=>new Map(),parseInStrataCodes:value=>String(value||'').match(/BIT\d{3}/g)||[],
  staffEmails:value=>String(value||'').split(';').map(value=>value.trim()).filter(Boolean),staffChaserPhone:value=>value||'',creditReviewDetails:()=>({unprocessed:[]}),
  toDateValue:value=>value?new Date(value):null,
});
for(const name of ['passGrades','failGrades','currentEnrolmentGradeTokens'])vm.runInContext(source.match(new RegExp(`  const ${name} = .*;`))[0],academic);
vm.runInContext(code('  const getGradeStatus =','  const hasAnyWithdrawalGradesInHistory =')+code('  const getGradeDateValue =','  const getMedianGradeLabel =')+
  code('  const isWithdrawGrade =','  const getLatestDateFromResults =')+code('  const deliveryImpactStudent =','  function vetTimetablePlan(')+
  code('  const staffAcademicResultGrade=','  const renderStaffGraduateRows =')+'\nthis.build=buildStaffGraduateRows;this.top=topStaffGraduates;this.filter=filterStaffGraduateRows;this.dates=staffRecordResultDates;this.adapt=deliveryImpactStudent;',academic);
const result=(grade,mark,date='2026-11-01')=>({'Enrolment Unit':'BIT105','Result ID':grade,'Final Mark':mark,'Result Date':date});
const rows=academic.build([{id:'a',graduated:true,Passed_subjects:'',Raw_History:[result('PA',80),result('CRT',0),result('H',0,'2027-12-01')]},
  {id:'b',graduated:true,Raw_History:[result('PA',70),result('PA',200)]},{id:'c',graduated:true,Raw_History:[result('HD',100),result('WN/0',0)]}]);
assert.equal(rows[0].id,'a');assert.equal(rows[0].score,80);assert.equal(rows[0].values[8],new Date('2026-11-01').toLocaleDateString('en-AU'),'Pending future results do not become the last result date');assert.equal(rows[1].score,70);assert.equal(rows[2].score,50);
assert.equal(academic.dates([{Raw_History:[result('PA',80),result('H',0,'2027-12-01'),result('CRT',0)]}]).length,1);
assert.equal(academic.top([{score:90},{score:80},{score:70},{score:70}]).length,4);
const awardRows=academic.build([{id:'old',graduated:true,Intake_Start_Date:'2022-02-01',Raw_History:[result('HD',100,'2025-11-01')]},{id:'new',graduated:true,Intake_Start_Date:'2023-08-01',Raw_History:[result('HD',80)]},{id:'unknown',graduated:true,Raw_History:[]}]);
assert.equal(academic.top(academic.filter(awardRows,'2026','2023 S2'))[0].id,'new','Apply cohort/year filters before ranking');assert.equal(academic.filter(awardRows,'Unknown','Unknown')[0].id,'unknown');
assert(academic.adapt({id:'strata',Strata_Enrolment_Subjects:'BIT112',Raw_History:[]},4054).current.includes('BIT112'));

// Verify the actual worker's readStaffData entry point, not just the unused main-thread fallback.
const fixture={Sheets:{Results:{'!ref':'A1:C5',rows:[['Student ID','Result ID','Result Date'],['1','PA','01/11/2026'],['2','H','01/12/2027'],['3','CRT','01/12/2026'],['4','WN/0','02/11/2026']]}}};
let response;
const XLSX={utils:{sheet_to_json:sheet=>sheet.rows,decode_range:()=>({e:{r:4,c:2}}),encode_cell:()=>''},read:(_,options)=>({Sheets:Object.fromEntries(Object.entries(fixture.Sheets).filter(([name])=>options.sheets.includes(name)))})};
const metadata=vm.createContext({XLSX,normalizeHeader:value=>String(value).toLowerCase().replace(/[^a-z0-9]/g,''),self:{postMessage:value=>response=value}});
vm.runInContext(section(workerSource,'function buildStaffWorkbookData(','const parseWorkbook =')+workerSource.slice(workerSource.indexOf('self.onmessage =')),metadata);
metadata.self.onmessage({data:{type:'readStaffData',buffer:new ArrayBuffer(0)}});
assert(response.ok);assert.deepEqual(Array.from(response.staffData.gradedResultDates),['01/11/2026','02/11/2026']);
const fallback=vm.createContext({XLSX,normalizeHeader:metadata.normalizeHeader});
vm.runInContext(code('  function buildStaffWorkbookData(','  function enrichStudentRecords('),fallback);
assert.deepEqual(Array.from(fallback.buildStaffWorkbookData(fixture).gradedResultDates),Array.from(response.staffData.gradedResultDates));

// Room conflicts are advisory; teacher/team clashes remain solver constraints.
const roomConfig=structuredClone(config);roomConfig.timetable.BIT233.room='CHECK';roomConfig.timetable.BIT216.room='CHECK';
const roomAudit=context.vetTimetablePlan(roomConfig,{},'S1');const room=roomAudit.rules.find(rule=>rule.key==='rooms');
assert(room.advisory&&room.weight===0&&room.issues.length);assert(!roomAudit.unmet.includes(room.label));
const teacherAudit=context.vetTimetablePlan(config,{BIT108:{day:'Tuesday',time:'AM'}},'S1');
assert(teacherAudit.rules.find(rule=>rule.key==='teachers').issues.some(issue=>issue.includes('BIT105')&&issue.includes('BIT108')));
const solution=context.suggestTimetablePlan(config,{BIT108:{day:'Tuesday',time:'AM'}},'S1');
assert(solution.implementable);assert(!solution.audit.rules.find(rule=>rule.key==='teachers').issues.length);
assert.equal(solution.search.status,'best-found');assert(solution.teacherSafe);
const moveContext=vm.createContext({structuredClone,analyseTimetableStudent:()=>({streams:[]}),vetTimetablePlan:(cfg,changes)=>{
  const all=Object.fromEntries(Object.entries(cfg.timetable).map(([c,u])=>[c,{code:c,rotation:'Any',...u,...changes[c]}]));
  const days=Object.values(all).map(u=>u.day),base=days.join(',')==='Monday,Tuesday,Wednesday',goal=days.join(',')==='Tuesday,Wednesday,Monday';
  return {all,active:Object.values(all),days:['Monday','Tuesday','Wednesday','Thursday','Friday'],score:goal?0:base?100:1000,rules:[{key:'teachers',issues:cfg.teacherConflict||cfg.teacherClashOnGoal&&goal?['clash']:[]}]};
}});
vm.runInContext(code('  function suggestTimetablePlan(','  function calculateDeliveryCompletion('),moveContext);
const moveConfig={subjects:Object.fromEntries(['BIT105','BIT106','BIT108'].map(c=>[c,{}])),timetable:Object.fromEntries(['BIT105','BIT106','BIT108'].map((c,i)=>[c,{day:['Monday','Tuesday','Wednesday'][i],time:'AM'}]))};
const cycleMove=moveContext.suggestTimetablePlan(moveConfig,{},'S1',[],1000);assert(cycleMove.improved);assert.equal(cycleMove.audit.all.BIT105.day,'Tuesday');assert.equal(cycleMove.audit.all.BIT108.day,'Monday','Grouped cycles cross a barrier single moves cannot cross');
const lastAlternative=moveContext.suggestTimetablePlan({...moveConfig,teacherConflict:true},{},'S1',[],0);
assert(lastAlternative.implementable&&!lastAlternative.teacherSafe,'Teacher clashes remain available as a last alternative');
const clashFreeFirst=moveContext.suggestTimetablePlan({...moveConfig,teacherClashOnGoal:true},{},'S1',[],1000);
assert(clashFreeFirst.teacherSafe&&!clashFreeFirst.improved,'Prefer a clash-free result even when the clashing result has a better soft score');
const alerts=vm.createContext({escapeHtml:value=>String(value).replaceAll('<','&lt;').replaceAll('>','&gt;')});
vm.runInContext(code('  const timetableTeacherClashAlert=','  const timetableRuleDetails=')+'\nthis.render=timetableTeacherClashAlert;',alerts);
assert.equal(alerts.render({rules:[{key:'teachers',issues:[]}]}), '');
const alert=alerts.render({rules:[{key:'teachers',issues:['BIT105 / BIT108 (Tuesday AM) <teacher>']}]},true);
assert(alert.includes('role="alert"')&&alert.includes('Last alternative: teacher clashes remain.')&&alert.includes('BIT105 / BIT108')&&alert.includes('&lt;teacher&gt;'));

// Parent click delegation must preserve a child control's own disabled state.
let delegated;
const buttons=vm.createContext({staffToolsModal:{addEventListener:(_,handler)=>delegated=handler},staffToolsContent:{contains:()=>true},staffToolsBusy:false,staffTool:'impact'});
vm.runInContext(code("  staffToolsModal?.addEventListener('click',async event => {",'  const deliveryImpactTopAligned ='),buttons);
const button={disabled:true,dataset:{},matches:()=>false,hasAttribute:()=>false};
await delegated({target:{closest:()=>button}});assert(button.disabled,'Add-change cap must remain disabled after event bubbles');
console.log('Staff planners passed: complete verification, interrupted searches, paired offering sets, award year/cohort filters, 7/11 remaining, grouped timetable moves, teacher constraints, advisory rooms and existing planner checks.');
