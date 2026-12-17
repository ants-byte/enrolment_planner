const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const headers=['Student ID','Enrolment Unit','Previous Result ID','Grade','Supplementary and Assignment Exam Marks','Comments'];
for(const file of ['script.js','workbook-parser-worker.js']){
 const source=fs.readFileSync(file,'utf8'),start=source.indexOf('function enrichStudentRecords(workbook, records) {'),end=source.indexOf('function buildStudentRecordsFromWorkbook(',start);
 const ctx={XLSX:{utils:{sheet_to_json:s=>s}},normalizeHeader:v=>String(v??'').toLowerCase().replace(/[^a-z0-9]/g,''),normalizeStudentId:v=>String(v??'').replace(/^S/i,'').padStart(7,'0'),buildStudentColumnKeyMap:()=>({})};
 vm.createContext(ctx);vm.runInContext(source.slice(start,end),ctx);
 const records=[
  {Student_IDs_Unique:'1234567',Raw_History:[{'Enrolment Unit':'BIT241','Result ID':''}]},
  {Student_IDs_Unique:'1234568',Raw_History:[{'Enrolment Unit':'BIT241','Result ID':'H'}]},
  {Student_IDs_Unique:'1234569',Raw_History:[{'Enrolment Unit':'BIT241','Result ID':'PA'}]},
  {Student_IDs_Unique:'1234570',Raw_History:[],Strata_Enrolment_Subjects:'BIT241; BIT242'},
  {Student_IDs_Unique:'1234571',Raw_History:[]},
  {Student_IDs_Unique:'1234572',Raw_History:[{'Enrolment Unit':'BIT241','Result ID':''}],SuppsAndHolds:'Existing note'},
 ];
 const rows=[['Instructions'],headers,...records.map(r=>[r.Student_IDs_Unique,'BIT241','H','',0,'Supplementary exam pending']),['1234567','BIT241','H','',0,'Supplementary exam pending'],['1234567','BIT242','H','','','Different subject']];
 ctx.enrichStudentRecords({Sheets:{'Supps&Holds':rows}},records);
 assert.match(records[0].SuppsAndHolds,/BIT241/);assert.match(records[0].SuppsAndHolds,/Previous Result ID: H/);assert.match(records[0].SuppsAndHolds,/Exam Marks: 0/);assert(!records[0].SuppsAndHolds.includes('BIT242'));
 assert.match(records[1].SuppsAndHolds,/BIT241/);assert.equal(records[2].SuppsAndHolds,undefined);assert.match(records[3].SuppsAndHolds,/BIT241/);assert.equal(records[4].SuppsAndHolds,undefined);
 assert.match(records[5].SuppsAndHolds,/^Existing note\nBIT241/);assert.equal(records[0].SuppsAndHolds.split('\n').length,1);
 assert.equal(records[0].Raw_History[0]['Result ID'],'');assert.equal(records[1].Raw_History[0]['Result ID'],'H');
 const untouched={Student_IDs_Unique:'1234567',SuppsAndHolds:'Existing warning'};ctx.enrichStudentRecords({Sheets:{}},[untouched]);assert.equal(untouched.SuppsAndHolds,'Existing warning');
 console.log(file+': passed blank-grade/H/current-Strata matching, completed/unmatched exclusions, detail/zero-mark preservation, duplicate rows, legacy merge and missing-sheet checks.');
}
