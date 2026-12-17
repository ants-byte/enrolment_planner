import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const root=new URL('./',import.meta.url), wb=Workbook.create(), end=56;
const roster=JSON.parse(await fs.readFile(new URL('civ.json',root),'utf8'));
const work=wb.worksheets.add('CIV'), provided=wb.worksheets.add('CIVProvided'), strata=wb.worksheets.add('CIVStrata');
const contacts=wb.worksheets.add('ContactRegisterWorkings'), mail=wb.worksheets.add('MailEngineWorkings');
const model=JSON.parse(await fs.readFile(new URL('model.json',root),'utf8'));
for(const [sheet,cols] of [[contacts,['J','L']],[mail,['CD','CE']]])for(const col of cols){
  for(const [address,cell] of Object.entries(model.sheets[sheet.name]))if(new RegExp('^'+col+'[0-9]+$').test(address)&&cell.v)sheet.getRange(address).values=[[cell.v]];
}
const headers=['Student ID','Family Name','Given Name','Institute Email','Primary Email','Mobile','Do include in mail outs (YN)'];
const explanation='CIVProvided takes priority whenever it contains student IDs. Clear its data to use CIVStrata. CIV selects one row per student and feeds all CIV email lists, with existing opt-outs and exclusions. In Strata, students with a blank Result ID and Final Mark are current. If any current students exist, use that cohort; otherwise use students whose latest result is within one calendar month of the latest result date.';
for(const sheet of [work,provided,strata]){
  sheet.showGridLines=false;
  sheet.getRange('B2:U30').format.font={name:'Calibri',size:11};
  sheet.getRange('B2').values=[[sheet===work?'CIV mailing cohort':sheet===provided?'CIV supplied graduate list':'CIV Strata results']];
  sheet.getRange(sheet===strata?'B2:Q2':'B2:I2').merge();
  sheet.getRange('B2:Q2').format.borders={bottom:{style:'thin',color:'#B8CCE4'}};
  sheet.getRange('B2').format.font={name:'Calibri',size:14,bold:true};
  sheet.getRange('B3').values=[[sheet.name]];
  const note=sheet===strata?'B5:Q5':'B5:I5';
  sheet.getRange(note).merge();sheet.getRange('B5').values=[[explanation]];
  sheet.getRange(note).format.wrapText=true;sheet.getRange(note).format.rowHeight=60;
  if(sheet!==strata)sheet.getRange('I:I').format.columnWidth=24;
  sheet.getRange('B:B').format.columnWidth=14;sheet.getRange('C:D').format.columnWidth=23;
  sheet.getRange('E:F').format.columnWidth=36;sheet.getRange('G:H').format.columnWidth=22;
  sheet.freezePanes.freezeRows(6);
}
provided.getRange('B6:H6').values=[headers];
provided.getRange('B7:H21').values=roster.map(([id,given,family])=>[id,family,given,'S'+id+'@student.mp.edu.au',null,null,'Y']);
provided.getRange(`B7:B${end}`).setNumberFormat('@');
provided.tables.add(`B6:H${end}`,true,'MPCIVProvided').style='TableStyleMedium2';
strata.getRange('B6:Q6').values=[['Student ID','Family Name','Given Name','Enrolment Unit','Result ID','Final Mark','Result Date','Year','CN','Cp','Status','FS','Credit Points Earned','Credit Points Enrolled','Enrolled Class Hours','Latest Commencement Date']];
strata.tables.add(`B6:Q${end}`,true,'CIVStrataData').style='TableStyleMedium2';
strata.getRange(`B7:B${end}`).setNumberFormat('@');
strata.getRange(`H7:H${end}`).setNumberFormat('dd-mmm-yyyy');strata.getRange(`Q7:Q${end}`).setNumberFormat('dd-mmm-yyyy');
strata.getRange('E:Q').format.columnWidth=16;
strata.getRange('B6:Q6').format.rowHeight=48;
work.getRange('B6:I6').values=[[...headers,'Cohort']];
work.tables.add(`B6:H${end}`,true,'MPCIVGraduates').style='TableStyleMedium2';
work.getRange('O2').values=[['Provided student rows']];work.getRange('P2').formulas=[[`=COUNTA(CIVProvided!B7:B${end})`]];
work.getRange('O3').values=[['Ungraded Strata rows']];work.getRange('P3').formulas=[[`=SUM(T7:T${end})`]];
work.getRange('R2').values=[['Latest result date']];work.getRange('S2').formulas=[[`=MAX(CIVStrata!H7:H${end})`]];
work.getRange('R3').values=[['Earliest recent result']];work.getRange('S3').formulas=[['=IF(S2=0,0,EDATE(S2,-1))']];work.getRange('S2:S3').setNumberFormat('dd-mmm-yyyy');
work.getRange('O6:S6').values=[['Source student ID','First occurrence','Ungraded rows','Latest result','Selected cohort']];
const rows=[],mainRows=[],mailRows=[];
for(let r=7;r<=end;r++){
  rows.push([
    `=IF($P$2>0,IF(CIVProvided!B${r}="","",CIVProvided!B${r}&""),IF(CIVStrata!B${r}="","",CIVStrata!B${r}&""))`,
    `=IF(O${r}="",0,IF(COUNTIF($O$7:O${r},O${r})=1,1,0))`,
    `=IF(O${r}="",0,SUMIF(CIVStrata!$B$7:$B$${end},O${r},$T$7:$T$${end}))`,
    `=IF(O${r}="",0,_xlfn.MAXIFS(CIVStrata!$H$7:$H$${end},CIVStrata!$B$7:$B$${end},O${r}))`,
    `=IF(P${r}=0,0,IF($P$2>0,1,IF($P$3>0,IF(Q${r}>0,1,0),IF(AND(R${r}>0,R${r}>=$S$3),1,0))))`,
    `=IF(AND(CIVStrata!B${r}<>"",TRIM(CIVStrata!F${r}&"")="",TRIM(CIVStrata!G${r}&"")=""),1,0)`
  ]);
  mainRows.push([
    `=IF(S${r}=1,O${r},"")`,
    ...['C','D'].map(c=>`=IF(B${r}="","",IF($P$2>0,CIVProvided!${c}${r},CIVStrata!${c}${r}))`),
    `=IF(B${r}="","",IF($P$2>0,CIVProvided!E${r},"S"&B${r}&"@student.mp.edu.au"))`,
    ...['F','G'].map(c=>`=IF(OR(B${r}="",$P$2=0),"",IF(CIVProvided!${c}${r}="","",CIVProvided!${c}${r}))`),
    `=IF(B${r}="","",IF($P$2>0,CIVProvided!H${r},"Y"))`,
    `=IF(B${r}="","",IF($P$2>0,"Provided graduate",IF($P$3>0,"Current","Recent graduate")))`
  ]);
  const recipient=c=>`=IF(OR(B${r}="",UPPER(TRIM(H${r}))="N",COUNTIF(ContactRegisterWorkings!$J$5:$J$2000,B${r})>0,COUNTIF(MailEngineWorkings!$CD$5:$CD$2000,B${r})>0),"",IF(OR(${c}${r}="",COUNTIF(ContactRegisterWorkings!$L$5:$L$2000,LOWER(TRIM(${c}${r})))>0,COUNTIF(MailEngineWorkings!$CE$5:$CE$2000,LOWER(TRIM(${c}${r})))>0),"",LOWER(TRIM(${c}${r}))))`;
  mailRows.push([recipient('E'),recipient('F'),`=IF(OR(K${r}<>"",L${r}<>""),1,0)`,`=IF(M${r}=1,B${r},"")`]);
}
work.getRange(`O7:T${end}`).formulas=rows;
work.getRange(`B7:I${end}`).formulas=mainRows;
work.getRange(`K7:N${end}`).formulas=mailRows;
console.log('Formula blocks written.');
work.getRange('K3').formulas=[[`=_xlfn.TEXTJOIN("; ",TRUE,K7:L${end})`]];
work.getRange('K4').formulas=[[`=SUM(M7:M${end})`]];
work.getRange(`U7:U${end}`).formulas=Array.from({length:end-6},(_,i)=>[`=IF(K${i+7}<>"",1,0)+IF(L${i+7}<>"",1,0)`]);
work.getRange('K5').formulas=[[`=SUM(U7:U${end})`]];
work.getRange('K6:N6').values=[['Institute recipient','Primary recipient','Included student','Included student ID']];
for(const s of [work,provided])s.getRange('B6:H6').format.rowHeight=36;
for(const s of [work,provided,strata])s.getRange(s===strata?'B6:Q6':'B6:I6').format={fill:'#1F4E78',font:{name:'Calibri',size:11,color:'#FFFFFF',bold:true},wrapText:true,horizontalAlignment:'center',verticalAlignment:'center'};
wb.recalculate();
console.log('Initial recalculation completed.');
assert.equal(work.getRange('K4').values[0][0],15);
assert.equal(work.getRange('K5').values[0][0],15);
// Test fallback, deduplication, zero marks and the inclusive calendar-month boundary.
provided.getRange('B7:H21').clear({applyTo:'contents'});
strata.getRange('B7:H10').values=[['a','A','One','unit','SC',0,46369],['a','A','One','other',null,null,null],['b','B','Two','unit','SC',50,46339],['c','C','Three','unit','SC',50,46338]];
wb.recalculate();assert.equal(work.getRange('B7').values[0][0],'a');assert.equal(work.getRange('B9').values[0][0],'');assert.equal(work.getRange('I7').values[0][0],'Current');
strata.getRange('F8:H8').values=[['SC',50,46369]];wb.recalculate();
assert.equal(work.getRange('B8').values[0][0],'');
const cutoff=work.getRange('S3').values[0][0];strata.getRange('H9:H10').values=[[cutoff],[cutoff-1]];wb.recalculate();assert.equal(work.getRange('B9').values[0][0],'b');assert.equal(work.getRange('B10').values[0][0],'');
strata.getRange('B7:Q10').clear({applyTo:'contents'});
provided.getRange('B7:H21').values=roster.map(([id,given,family])=>[id,family,given,'S'+id+'@student.mp.edu.au',null,null,'Y']);
wb.recalculate();assert.equal(work.getRange('K4').values[0][0],15);
for(const sheet of [work,provided,strata]){
  const image=await wb.render({sheetName:sheet.name,range:sheet===strata?'B2:Q9':'B2:I12',scale:1.2,format:'png'});
  await fs.writeFile(new URL(sheet.name+'.png',root),new Uint8Array(await image.arrayBuffer()));
}
await (await SpreadsheetFile.exportXlsx(wb)).save(new URL('revised-component.xlsx',root).pathname.replace(/^\/([A-Z]):/,'$1:'));
console.log('CIV component passed provided precedence, ungraded cohort, deduplication, zero-mark and calendar-month boundary checks.');
