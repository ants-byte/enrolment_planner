import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const source = fs.readFileSync(new URL('../script.js', import.meta.url),'utf8');
const config = JSON.parse(fs.readFileSync(new URL('../semester-config.json', import.meta.url),'utf8'));
const context = vm.createContext({});
vm.runInContext(source.slice(source.indexOf('  function calculateDeliveryImpact('),source.indexOf('  const deliveryImpactStudent ='))+'\nthis.calculate=calculateDeliveryImpact;',context);
const passedExcept = (...codes) => Object.keys(config.subjects).filter(code=>code.startsWith('BIT')&&!codes.includes(code));
const students = [
  {id:'ready',major:'SD',completed:passedExcept('BIT217','BIT318','BIT319'),pendingBeforeStart:[]},
  {id:'needs-oop',major:'SD',completed:passedExcept('BIT235','BIT217','BIT318','BIT319'),pendingBeforeStart:[]},
  {id:'needs-db',major:'SD',completed:passedExcept('BIT231','BIT217','BIT318','BIT319'),pendingBeforeStart:[]},
  {id:'done',major:'SD',completed:passedExcept(),pendingBeforeStart:[]},
  {id:'unknown',major:'',completed:passedExcept('BIT217','BIT318','BIT319'),pendingBeforeStart:['BIT217']},
];
const proposed = {BIT217:'S1',BIT318:'S2'};
const result = context.calculate(students,config,2027*2,proposed);
assert.equal(result.length,4,'Exclude students who completed both targets.');
const ready=result.find(row=>row.id==='ready');
assert.equal(ready.before.get('BIT217'),1); assert.equal(ready.after.get('BIT217'),0);
assert.equal(ready.before.get('BIT318'),0); assert.equal(ready.after.get('BIT318'),1);
assert.equal(ready.before.get('BIT319'),3); assert.equal(ready.after.get('BIT319'),1);
assert.deepEqual([...ready.earlier],['BIT217']); assert.deepEqual([...ready.later],['BIT318']);
assert(ready.downstream.includes('BIT319'));
const oop=result.find(row=>row.id==='needs-oop');
assert.equal(oop.before.get('BIT217'),1); assert.equal(oop.after.get('BIT217'),2,'Cannot take BIT235 and its prerequisite-dependent BIT217 in the same term.');
const db=result.find(row=>row.id==='needs-db');
assert.equal(db.before.get('BIT318'),2); assert.equal(db.after.get('BIT318'),1,'Moving BIT318 to S2 can help students finishing Database Systems in S1.');
assert(db.earlier.includes('BIT318') && db.later.includes('BIT217'));
assert.equal(result.find(row=>row.id==='unknown').required.length,0,'Unknown major is not confirmed demand.');
assert.equal(context.calculate(students,config,2027*2,proposed,true).find(row=>row.id==='unknown').after.get('BIT217'),-1,'Optional pending-pass assumption.');
const same=context.calculate(students,config,2027*2,{BIT217:'S2',BIT318:'S1'});
assert(same.every(row=>row.changes.length===0),'Unchanged rotations produce no timing effects.');
const cycle=structuredClone(config); cycle.subjects.BIT235.prerequisites=['BIT217'];
assert.equal(context.calculate(students,cycle,2027*2,proposed).find(row=>row.id==='needs-oop').after.get('BIT217'),undefined,'A blocked prerequisite cycle is not invented as a feasible term.');
assert.equal(config.subjectsRunning.semester1Only.includes('BIT318'),true,'Comparison must leave live rotations unchanged.');
const adapter = vm.createContext({
  resolveLegacyCode: code=>({mapped:config.oldCodes[code.toUpperCase()]||code.toUpperCase()}),
  parseManualEntriesFromText: ()=>({resultEntries:[],currentEntries:new Map([['BIT217',{date:'2026-11-01',result:''}]])}),
  parseCurrentEntriesFromResults: ()=>new Map(),
  parseInStrataCodes: value=>(String(value||'').match(/(?:BIT|USE)\d{3}/g)||[]).map(code=>config.oldCodes[code]||code),
  getGradeStatus: result=>/^(PA|P|CR|D|HD|CRT|RPL)$/.test(result||'')?'pass':'fail',
  getGradeDateValue: value=>value,
  getStudySemesterInfoFromDate: value=>value?{index:2026*2+1}:null,
  isWithdrawGrade: ()=>false,
  studentDetailValue: record=>record.Major||'',
  getCreditValidationSemester: ()=>({index:2026*2+1}),
  isCreditValidationStudent: ()=>true,
  getStudentRecordId: record=>record.Student_IDs_Unique,
  creditReviewDetails: ()=>({unprocessed:['BIT318']}),
  staffEmails: value=>String(value || '').split(';').map(email=>email.trim()).filter(Boolean),
});
vm.runInContext(source.slice(source.indexOf('  const deliveryImpactStudent ='),source.indexOf('  let deliveryImpactReport ='))+'\nthis.adapt=deliveryImpactStudent;',adapter);
const record=adapter.adapt({Student_IDs_Unique:'1234567',Major:'Intelligent Software Development',Passed_subjects:'BIT245',Raw_History:[{'Enrolment Unit':'BIT246','Result ID':'CRT'},{'Enrolment Unit':'BIT318','Result ID':'N'}]},2027*2);
assert(record.completed.has('BIT216') && record.completed.has('BIT217'),'Map legacy passes and recorded credits.');
assert(!record.completed.has('BIT318'),'Neither failures nor unprocessed credit proposals count as completed.');
assert.equal(record.major,'SD'); assert(record.recent);
const estimates=vm.createContext({});
vm.runInContext(source.slice(source.indexOf('  const calculateEarlyGradPlans ='),source.indexOf('\n  const suggestedPlanRandomSeed ='))+
  source.slice(source.indexOf('  function deliveryImpactMajorProfile('),source.indexOf('  let deliveryImpactReport ='))+
  '\nthis.profile=deliveryImpactMajorProfile;this.finish=calculateDeliveryCompletion;this.planner=calculateEarlyGradPlans;',estimates);
const core=Object.keys(config.subjects).filter(code=>config.subjects[code].core);
const software=Object.keys(config.subjects).filter(code=>config.subjects[code].majorStreams?.includes('SD'));
const use=['USE101','USE102','USE201','USE202'];
const readyToFinish={id:'finish',major:'SD',completed:new Set([...core,...software.filter(code=>!['BIT217','BIT318','BIT319'].includes(code)),...use]),current:[],currentAtStart:[],hasHistory:true};
const profile=estimates.profile(readyToFinish,config);
assert.equal(profile.locked,'SD'); assert.equal(profile.remaining.SD,3); assert.equal(profile.completeCount,21);
const dates=estimates.finish(readyToFinish,config,2027*2,proposed);
assert.equal(dates.before.SD.index,2028*2+1); assert.equal(dates.after.SD.index,2027*2+1,'Load-aware completion includes the BIT319 chain.');
const workerDates=vm.runInNewContext(`const calculateEarlyGradPlans=${estimates.planner.toString()};const deliveryImpactMajorProfile=${estimates.profile.toString()};(${estimates.finish.toString()})(student,config,start,proposed);`,{student:readyToFinish,config,start:2027*2,proposed});
assert.equal(workerDates.after.SD.index,dates.after.SD.index,'The background-worker version preserves all completion dependencies.');
const flexible={major:'',completed:new Set(['BIT216','USE101']),current:[]};
const shared=estimates.profile(flexible,config);
assert.equal(shared.counts.BA,1);assert.equal(shared.counts.SD,1,'BIT245/BIT216 counts in both BA and SD.');
assert.deepEqual([...shared.possible],['NS','BA','SD']);assert.equal(shared.locked,'');
const currentLock=estimates.profile({major:'',completed:new Set(use),current:['BIT233']},config);
assert.equal(currentLock.locked,'NS','Current study participates in elective-capacity locking.');
const recordedLock=estimates.profile({major:'BA',completed:new Set(['BIT371']),current:[]},config);
assert.equal(recordedLock.locked,'BA','A known major is locked once Capstone has started.');
const noRelaxation={...readyToFinish,completed:new Set([...readyToFinish.completed].filter(code=>!['BIT371','BIT372'].includes(code)))};
const capstoneDates=estimates.finish(noRelaxation,config,2027*2,proposed);
assert.equal(capstoneDates.after.SD.index,2028*2,'Capstone waits for its major threshold and its second part stays sequential.');
const general=context.calculate(students,config,2027*2,{BIT111:'S2',BIT231:'S2',BIT217:'S1',BIT318:'Any'});
assert.equal(general.find(row=>row.id==='ready').after.get('BIT318'),0,'Any means both regular semesters.');
assert.equal(config.subjectsRunning.semester1Only.includes('BIT318'),true);
const ui=vm.createContext({semesterConfig:config,staffToolsContent:null,document:{getElementById:id=>({value:id==='impact-show'?'all':'',getAttribute:()=>null})}});
vm.runInContext(source.slice(source.indexOf('  function deliveryImpactMajorProfile('),source.indexOf('  const staffGraduateColumns ='))+
  '\nthis.columns=deliveryImpactColumns;this.cell=deliveryImpactCell;this.sortValue=deliveryImpactSortValue;this.visible=visibleDeliveryImpact;this.setTargets=values=>deliveryImpactTargets=values;this.setRows=values=>deliveryImpactReport=values;this.setSort=key=>deliveryImpactSort={key,descending:false};',ui);
ui.setTargets(['BIT111','BIT235','BIT317','BIT318']);
const columns=ui.columns();
assert.equal(columns.filter(column=>/^BIT/.test(column.key)).length,4);
assert.ok(columns.some(column=>column.key==='email'));
assert.ok(columns.some(column=>column.key==='clashes'));
assert.equal(columns[0].key,'problem');assert(columns.some(column=>column.label==='Semester Options'));
const frozen=vm.createContext({});vm.runInContext(source.slice(source.indexOf('  const syncDeliveryImpactFrozenOffset ='),source.indexOf('  const sizeStaffTableColumn ='))+'\nthis.sync=syncDeliveryImpactFrozenOffset;',frozen);
const offsets={},frozenTable={classList:{contains:name=>name==='delivery-impact-table'},style:{setProperty:(key,value)=>offsets[key]=value},dataset:{}};
const freeze=(keys,widths)=>frozen.sync(frozenTable,{headers:keys.map(key=>({querySelector:()=>({dataset:{impactSort:key}})})),widths});
freeze(['problem','id','name'],[85,90,150]);assert.equal(offsets['--impact-id-left'],'85px');assert.equal(offsets['--impact-name-left'],'175px');
freeze(['id','name'],[90,150]);assert.equal(offsets['--impact-id-left'],'0px');assert.equal(offsets['--impact-name-left'],'90px','Frozen identity offsets follow visible columns');
const simpleConfig={subjects:Object.fromEntries(['BIT101','BIT102','BIT103','BIT104'].map(code=>[code,{name:code,core:true,prerequisites:[],corequisites:[]}])) ,programRequirements:{elective:0},capstone:{subjects:['BIT371','BIT372']},subjectsRunning:{semester1Only:[],semester2Only:[]},staff:{},oldCodes:{},timetable:Object.fromEntries(['BIT101','BIT102','BIT103','BIT104'].map((code,i)=>[code,{day:['Monday','Tuesday','Wednesday','Thursday'][i],time:'AM',staffId:'T'+i,room:'R'+i}]))};
const simpleStudent={id:'simple',major:'SD',completed:new Set(),current:[],currentAtStart:[]};
const inspect=cfg=>estimates.analyseTimetableStudent(simpleStudent,cfg,estimates.vetTimetablePlan(cfg,{},'S1'),'S1');
const healthy=inspect(simpleConfig);assert.equal(healthy.semesterOptions,4);assert.equal(healthy.maxLoad,4);assert.equal(healthy.problems.length,0);
const missingClass=structuredClone(simpleConfig);missingClass.timetable.BIT104.day='';const missingMetrics=inspect(missingClass);assert.equal(missingMetrics.semesterOptions,3);assert(missingMetrics.problems.some(reason=>reason.includes('fewer than four')));
const overlap=structuredClone(simpleConfig);overlap.timetable.BIT102.day='Monday';const overlapping=inspect(overlap);assert.equal(overlapping.semesterOptions,4);assert.equal(overlapping.maxLoad,3);assert(overlapping.problems.some(reason=>reason.includes('largest valid clash-free selection')));
const corequisiteClash=structuredClone(overlap);corequisiteClash.subjects.BIT101.corequisites=['BIT102'];corequisiteClash.subjects.BIT102.corequisites=['BIT101'];const pairedMetrics=inspect(corequisiteClash);assert(!pairedMetrics.options.includes('BIT101')&&!pairedMetrics.options.includes('BIT102'),'Corequisites must fit the same clash-free selection');
assert(pairedMetrics.clashes.some(issue=>issue.includes('BIT101 / BIT102')),'A forced corequisite clash stays visible even when neither subject is selectable');
const teachingClash=structuredClone(simpleConfig);teachingClash.subjects.BIT299={core:false,prerequisites:[],corequisites:[]};teachingClash.timetable.BIT299={day:'Monday',time:'AM',staffId:'T0',room:'R9'};const teachingMetrics=inspect(teachingClash);assert.equal(teachingMetrics.maxLoad,4);assert(teachingMetrics.problems.some(reason=>reason.includes('teacher clashes')));
const unknownTeacher=structuredClone(simpleConfig);unknownTeacher.timetable.BIT104.staffId='TBA';assert(inspect(unknownTeacher).problems.some(reason=>reason.includes('unconfirmed teachers')));
const roomOnly=structuredClone(teachingClash);roomOnly.timetable.BIT299.staffId='Other';roomOnly.timetable.BIT299.room='R0';assert(estimates.vetTimetablePlan(roomOnly,{},'S1').rules.find(rule=>rule.key==='rooms').issues.length);assert.equal(inspect(roomOnly).problems.length,0,'Room arrangements alone do not create a student problem');
const annual=structuredClone(simpleConfig);annual.subjectsRunning.semester1Only=['BIT104'];delete annual.timetable.BIT104;assert(inspect(annual).problems.some(reason=>reason.includes('annual required subject')));
const malformed=structuredClone(simpleConfig);malformed.subjects.BIT101.prerequisites=['BIT101'];assert(inspect(malformed).problems.some(reason=>reason.includes('Prerequisite cycle')));
const invalidTime=structuredClone(simpleConfig);invalidTime.timetable.BIT104.time='MIDNIGHT';assert.equal(inspect(invalidTime).semesterOptions,3);assert(estimates.vetTimetablePlan(invalidTime,{},'S1').rules.find(rule=>rule.key==='assignments').issues.some(reason=>reason.includes('invalid day/time')));
const capstoneConcurrent=structuredClone(simpleConfig);capstoneConcurrent.capstone.subjects=['BIT103','BIT104'];capstoneConcurrent.subjects.BIT103.majorSubjectRequirement={minimumCompletedMajorSubjects:0,minimumCompletedOrConcurrentMajorSubjects:2};capstoneConcurrent.subjects.BIT104.prerequisites=['BIT103'];
for(const c of ['BIT101','BIT102']){capstoneConcurrent.subjects[c].core=false;capstoneConcurrent.subjects[c].majorStreams=['SD'];}capstoneConcurrent.timetable.BIT102.day='Monday';
assert(!inspect(capstoneConcurrent).options.includes('BIT103'),'Concurrent major thresholds must be reachable in one clash-free selection');
const capstoneOnly={...simpleStudent,completed:new Set(['BIT101','BIT102'])};const normalCapstoneMetrics=estimates.analyseTimetableStudent(capstoneOnly,capstoneConcurrent,estimates.vetTimetablePlan(capstoneConcurrent,{},'S1'),'S1');assert.equal(normalCapstoneMetrics.semesterOptions,1);assert.equal(normalCapstoneMetrics.problems.length,0,'Two remaining consecutive capstones naturally span two semesters; one current option alone is not a timetable fault');
const limitedElectives={...readyToFinish,completed:new Set([...core,...software,...use.slice(0,3)].filter(c=>c!=='BIT352'))};
const electiveMetrics=estimates.analyseTimetableStudent(limitedElectives,config,estimates.vetTimetablePlan(config,{},'S1'),'S1');assert(electiveMetrics.streams[0].electives.length>1);assert(electiveMetrics.maxLoad<=2,'Alternative electives cannot consume more than the one remaining elective slot');
const problemRow={...simpleStudent,profile:estimates.profile(simpleStudent,simpleConfig),validation:healthy};
assert.equal(ui.cell(problemRow,'problem'),'No');assert.equal(ui.cell({...problemRow,validation:missingMetrics},'problem'),'Yes');assert.equal(ui.cell(problemRow,'semesterOptions'),4);
const failedRow={...problemRow,completion:{before:{},after:{},error:'Could not analyse record'}};
assert.equal(ui.cell(failedRow,'problem'),'Yes');assert.equal(ui.cell(failedRow,'finishAfter'),'Check failed; review required');assert.equal(ui.cell(failedRow,'timetableDelay'),'Unverified');
let problemPopup;ui.escapeHtml=value=>String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');ui.summerPlannerPopup=(title,html)=>problemPopup=html;
vm.runInContext('showDeliveryTimetableProblem',ui)({...problemRow,validation:pairedMetrics});assert(problemPopup.includes('Subject time clashes')&&problemPopup.includes('BIT101 / BIT102 (Monday AM)'));
const workerSection=source.slice(source.indexOf('  const startDeliveryCompletion ='),source.indexOf('  let timetableChangeRows='));
const workerLiteral=workerSection.slice(workerSection.indexOf('      const code=`'),workerSection.indexOf('      const url='));
const workerFactory=vm.createContext({calculateEarlyGradPlans:estimates.planner,verifyGraduationPlan:estimates.verifyGraduationPlan,deliveryImpactMajorProfile:estimates.profile,calculateDeliveryCompletion:estimates.finish});
vm.runInContext(workerLiteral+'\nthis.code=code;',workerFactory);const workerMessages=[],failureWorker=vm.createContext({postMessage:message=>workerMessages.push(message)});vm.runInContext(workerFactory.code,failureWorker);
const brokenConfig=structuredClone(config);delete brokenConfig.capstone;failureWorker.onmessage({data:{students:[readyToFinish],config:brokenConfig,start:2027*2,proposed:{},verify:false}});
assert(workerMessages[0].completion.error&&workerMessages.at(-1).done,'The actual worker reports calculation failures and still completes its batch');
const summary={innerHTML:''},originalGetElement=ui.document.getElementById;ui.document.getElementById=id=>id==='impact-summary'?summary:originalGetElement(id);ui.setRows([{...problemRow,completion:dates},failedRow]);vm.runInContext('renderDeliveryImpactSummary',ui)(2);ui.document.getElementById=originalGetElement;
assert(summary.innerHTML.includes('1 estimate calculated')&&summary.innerHTML.includes('1 graduation pathway check failed')&&!summary.innerHTML.includes(' update-in-progress'),'Failed checks are counted separately without leaving the updating animation stuck');
const bottleneckRow={...problemRow,completion:{before:{},after:{SD:{index:4058}},semesterReference:{SD:{index:4056,firstSubjects:['BIT101']}}}};
assert.equal(ui.cell(bottleneckRow,'problem'),'Yes','Current-semester restrictions can delay a later prerequisite chain even with four present options');
const referenceConfig=structuredClone(config);referenceConfig.validator={before:estimates.vetTimetablePlan(config,{},'S1').all,after:estimates.vetTimetablePlan(config,{},'S1').all};
const referenceDates=estimates.finish(readyToFinish,referenceConfig,2027*2,{});
assert(referenceDates.semesterReference.SD.index!=null,'Future rotations are retained in the current-semester reference');
const invalidDateConfig=structuredClone(config);invalidDateConfig.timetable.BIT352.day='Funday';invalidDateConfig.validator={before:referenceConfig.validator.before,after:estimates.vetTimetablePlan(invalidDateConfig,{},'S1').all};
const oneRequired={...readyToFinish,completed:new Set([...core,...software,...use].filter(c=>c!=='BIT352'))};const invalidDate=estimates.finish(oneRequired,invalidDateConfig,2027*2,{});
assert(invalidDate.after.SD.index>invalidDate.semesterReference.SD.index,'An invalid class time cannot be used to promise current-semester graduation');
const futureTrap=structuredClone(simpleConfig);futureTrap.capstone.subjects=['BIT108','BIT109'];
for(let i=5;i<=9;i++){const c='BIT10'+i;futureTrap.subjects[c]={name:c,core:true,prerequisites:[],corequisites:[]};futureTrap.timetable[c]={day:'Friday',time:i%2?'AM':'PM',staffId:'T'+i,room:'R'+i};}
futureTrap.subjects.BIT106.prerequisites=['BIT101'];futureTrap.subjects.BIT107.prerequisites=['BIT102'];futureTrap.subjects.BIT108.prerequisites=['BIT106','BIT107'];futureTrap.subjects.BIT109.prerequisites=['BIT108'];futureTrap.subjects.BIT108.majorSubjectRequirement={minimumCompletedMajorSubjects:0,minimumCompletedOrConcurrentMajorSubjects:0};
futureTrap.subjectsRunning={semester1Only:['BIT108'],semester2Only:['BIT106','BIT107','BIT109']};
futureTrap.timetable.BIT102.day='Monday';
const trapAudit=estimates.vetTimetablePlan(futureTrap,{},'S1'),trapMetrics=estimates.analyseTimetableStudent(simpleStudent,futureTrap,trapAudit,'S1');
assert.equal(trapMetrics.semesterOptions,5);assert.equal(trapMetrics.maxLoad,4);assert.equal(trapMetrics.problems.length,0);
futureTrap.validator={before:trapAudit.all,after:trapAudit.all};const trapDates=estimates.finish(simpleStudent,futureTrap,2027*2,{});
assert(trapDates.after.SD.index>trapDates.semesterReference.SD.index,'Two clashing gateways delay annual prerequisite chains despite a full current load');
assert.equal(ui.cell({...simpleStudent,profile:estimates.profile(simpleStudent,futureTrap),validation:trapMetrics,completion:trapDates},'problem'),'Yes');
const displayRow={...readyToFinish,profile,completion:dates,rawMajor:'Software Development',email:'institute@example.edu.au; personal@example.com',start:2027*2};
assert.equal(ui.cell(displayRow,'complete'),21);assert.equal(ui.cell(displayRow,'remaining'),3);
assert.equal(ui.cell(displayRow,'possible'),'','Locked majors leave the possible-major cell blank.');
assert.equal(ui.cell(displayRow,'email'),'institute@example.edu.au; personal@example.com');
assert.equal(ui.cell(displayRow,'finishAfter'),'2027 S2 (best found)');
assert.equal(ui.cell(displayRow,'delayed'),'Unverified');
assert.equal(ui.cell(displayRow,'quicker'),'Y');
const delayedRow={...displayRow,completion:{before:dates.after,after:dates.before}};
assert.equal(ui.cell(delayedRow,'delayed'),'Y');assert.equal(ui.cell(delayedRow,'quicker'),'Unverified');
const unchangedRow={...displayRow,completion:{before:dates.before,after:dates.before}};
assert.equal(ui.cell(unchangedRow,'delayed'),'Unverified');assert.equal(ui.cell(unchangedRow,'quicker'),'Unverified');
assert.equal(ui.cell({...displayRow,completion:null},'delayed'),'');
assert.equal(ui.cell({...displayRow,completion:{before:{SD:{unresolved:true}},after:dates.after}},'quicker'),'');
const mixedRow={...displayRow,profile:{...profile,possible:['BA','SD'],locked:''},completion:{before:{BA:{index:4054},SD:{index:4056}},after:{BA:{index:4056},SD:{index:4054}}}};
assert.equal(ui.cell(mixedRow,'delayed'),'Y');assert.equal(ui.cell(mixedRow,'quicker'),'Y','Compare like-for-like majors rather than unrelated fastest dates.');
assert.equal(ui.sortValue(displayRow,'finishBefore'),2028*2+1);
ui.setRows([{...displayRow,id:'2',profile:{...profile,completeCount:9}},{...displayRow,id:'1',profile:{...profile,completeCount:21}}]);
ui.setSort('complete');assert.equal(ui.visible()[0].id,'2','Counts sort numerically.');
let opened=0,closed=0;
const grid={},container={},electives={};
const popoutStart=source.indexOf('  const toggleMainGridPopout = event => {');
const popout=vm.createContext({plannerContainer:container,mainGrid:grid,electivesGrid:electives,mainGridPopoutPlaceholder:null,showMainGridPopout:()=>opened++,hideMainGridPopout:()=>closed++});
const backgroundSource=source.slice(source.indexOf('  const isMainGridPopoutBackground ='),source.indexOf('  let mainGridPopoutAdjusted ='));
vm.runInContext(backgroundSource,popout);
vm.runInContext(source.slice(popoutStart,source.indexOf("  mainGrid?.addEventListener('dblclick'",popoutStart))+'\nthis.toggle=toggleMainGridPopout;',popout);
const onDoubleClick=popout.toggle;
onDoubleClick({target:{},preventDefault:()=>{throw new Error('A subject card must not open the popout.');}});
assert.equal(opened,0);
onDoubleClick({target:grid,preventDefault:()=>{},stopPropagation:()=>{}});assert.equal(opened,1);
onDoubleClick({target:electives,preventDefault:()=>{},stopPropagation:()=>{}});assert.equal(opened,2,'Elective-grid background also opens the popout.');
const spacer={closest:selector=>selector==='.electives-grid'?electives:null};
onDoubleClick({target:spacer,preventDefault:()=>{},stopPropagation:()=>{}});assert.equal(opened,3,'Invisible elective spacer cells count as grey background.');
const card={closest:()=>electives};
onDoubleClick({target:card,preventDefault:()=>{throw new Error('A real elective card must not open the popout.');}});
popout.mainGridPopoutPlaceholder={};onDoubleClick({target:container,preventDefault:()=>{},stopPropagation:()=>{}});assert.equal(closed,1);
const listeners={},dimensions={};
const floating={getBoundingClientRect:()=>({left:20,top:20,width:800,height:600}),style:{setProperty:(key,value)=>dimensions[key]=value}};
const gesture=vm.createContext({mainGridPopoutPlaceholder:{},plannerContainer:floating,mainGrid:grid,electivesGrid:electives,mainGridPopoutGestureCleanup:null,mainGridPopoutAdjusted:false,suppressOutsideClickUntil:0,activePanelWidthPx:{},updateBookmarkableSettingsUrl(){},
  document:{body:{classList:{add(){},remove(){}}},addEventListener:(type,fn)=>listeners[type]=fn,removeEventListener:type=>delete listeners[type]},
  window:{innerWidth:1200,innerHeight:900,scrollX:0,scrollY:0,dispatchEvent(){}},syncMainGridPopoutHandles(){},Event});
vm.runInContext(backgroundSource+source.slice(source.indexOf('  const startMainGridPopoutGesture ='),source.indexOf('  const hideMainGridPopout ='))+'this.start=startMainGridPopoutGesture;',gesture);
const event={button:0,target:floating,clientX:100,clientY:100,preventDefault(){},stopPropagation(){}};
gesture.start(event);listeners.mousemove({clientX:150,clientY:130});
assert.equal(dimensions['--grid-popout-left'],'70px');assert.equal(dimensions['--grid-popout-top'],'50px');listeners.mouseup();
assert(!listeners.mousemove,'Mouse handlers are cleaned up.');
gesture.start(event,'e');listeners.mousemove({clientX:200,clientY:100});assert.equal(dimensions['--grid-popout-width'],'900px');listeners.mouseup();
gesture.start(event,'nw');listeners.mousemove({clientX:200,clientY:200});assert.equal(dimensions['--grid-popout-width'],'700px');assert.equal(dimensions['--grid-popout-left'],'120px');listeners.mouseup();
gesture.start({...event,target:{}});assert(!listeners.mousemove,'Subject-card clicks must not drag the grid.');
console.log('Passed delivery impact: four-subject/Any rotations, legacy credits, shared BA/SD counts, major locking/options, remaining subjects, normal load and sequential Capstone completion.');
