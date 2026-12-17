import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const root=new URL('./',import.meta.url),wb=Workbook.create(),end=56;
const work=wb.worksheets.add('CIV'),provided=wb.worksheets.add('CIVProvided'),strata=wb.worksheets.add('CIVStrata');
const config=JSON.parse(await fs.readFile(new URL('../../semester-config.json',root),'utf8'));
const input=JSON.parse(await fs.readFile(new URL('cohort-input.json',root),'utf8'));
const year=Number(config.semesterDetails.year),semester=config.semesterDetails.semester_S1_S2_SS;
assert.ok(['S1','S2'].includes(semester));
const explanation='CIVProvided student IDs override all Strata rules. Otherwise, CIV uses the enrolment year and semester in CIV row 4. ICTICT443 is recent from 1 December before S1 or 1 June in S2. When its latest result is recent, include students with ICTICT443 results in the month up to that latest date and ignore blank results. Otherwise include students with blank results. Strata students must have C in ICTCLD401. CIV feeds the email lists and applies existing exclusions.';
work.getRange('B2:I2').merge();work.getRange('B2').values=[['CIV mailing cohort']];work.getRange('B3').values=[['CIV']];
work.getRange('B4:I4').values=[['Enrolment year',year,null,'Enrolment semester',semester,'Recent from',null,null]];
work.getRange('H4').formulas=[['=DATE(C4-IF(F4="S1",1,0),IF(F4="S1",12,6),1)']];work.getRange('H4').setNumberFormat('dd-mmm-yyyy');
work.getRange('B5:I5').merge();work.getRange('B5').values=[[explanation]];
work.getRange('B6:I6').values=[['Student ID','Family Name','Given Name','Institute Email','Primary Email','Mobile','Do include in mail outs (YN)','Cohort']];
work.getRange('P2').formulas=[[`=COUNTA(CIVProvided!B7:B${end})`]];
work.getRange('R2').values=[['Latest ICTICT443 result']];work.getRange('S2').formulas=[[`=MAX(W7:W${end})`]];
work.getRange('R3').values=[['One-month window starts']];work.getRange('S3').formulas=[['=IF(S2=0,0,EDATE(S2,-1))']];
work.getRange('R4').values=[['Recent cohort cutoff']];work.getRange('S4').formulas=[['=H4']];work.getRange('S2:S4').setNumberFormat('dd-mmm-yyyy');
work.getRange('R6:X6').values=[['Student ICTICT443 date','Selected cohort','Blank result row','Recipient count','ICTCLD401 C row','ICTICT443 date','ICTCLD401 C count']];
const formulas={};
for(let r=7;r<=end;r++){
  const f={
    [`O${r}`]:`=IF($P$2>0,IF(CIVProvided!B${r}="","",CIVProvided!B${r}&""),IF(CIVStrata!B${r}="","",CIVStrata!B${r}&""))`,
    [`P${r}`]:`=IF(O${r}="",0,IF(COUNTIF($O$7:O${r},O${r})=1,1,0))`,
    [`Q${r}`]:`=IF(O${r}="",0,SUMIF(CIVStrata!$B$7:$B$${end},O${r},$T$7:$T$${end}))`,
    [`R${r}`]:`=IF(O${r}="",0,_xlfn.MAXIFS($W$7:$W$${end},CIVStrata!$B$7:$B$${end},O${r}))`,
    [`S${r}`]:`=IF(P${r}=0,0,IF($P$2>0,1,IF(X${r}=0,0,IF(AND($S$2>0,$S$2>=$S$4),IF(AND(R${r}>0,R${r}>=$S$3),1,0),IF(Q${r}>0,1,0)))))`,
    [`T${r}`]:`=IF(AND(CIVStrata!B${r}<>"",TRIM(CIVStrata!F${r}&"")="",TRIM(CIVStrata!G${r}&"")=""),1,0)`,
    [`V${r}`]:`=IF(AND(CIVStrata!B${r}<>"",UPPER(TRIM(CIVStrata!E${r}))="ICTCLD401",UPPER(TRIM(CIVStrata!F${r}))="C"),1,0)`,
    [`W${r}`]:`=IF(AND(CIVStrata!B${r}<>"",UPPER(TRIM(CIVStrata!E${r}))="ICTICT443",CIVStrata!H${r}<>""),CIVStrata!H${r},0)`,
    [`X${r}`]:`=IF(O${r}="",0,SUMIF(CIVStrata!$B$7:$B$${end},O${r},$V$7:$V$${end}))`,
    [`B${r}`]:`=IF(S${r}=1,O${r},"")`,
    [`I${r}`]:`=IF(B${r}="","",IF($P$2>0,"Provided graduate",IF(AND($S$2>0,$S$2>=$S$4),"Recent graduate","Current")))`
  };
  for(const [address,formula] of Object.entries(f)){work.getRange(address).formulas=[[formula]];formulas[address]=formula;}
}
for(const a of ['H4','S2','S3','S4'])formulas[a]=work.getRange(a).formulas[0][0];
const serial=(y,m,d)=>(Date.UTC(y,m-1,d)-Date.UTC(1899,11,30))/86400000;
// Each source student has a qualifying 401 row unless deliberately omitted.
const data=(latest)=>[
 ['a','A','One','ICTCLD401','C',null,null],['a','A','One','ICTICT443','C',null,latest],
 ['b','B','Two','ICTCLD401','C',null,null],['b','B','Two','ICTICT443',null,null,null],
 ['c','C','Three','ICTCLD401','C',null,null],['c','C','Three','ICTICT443','C',null,latest-10],
 ['d','D','Four','ICTICT443','C',null,latest],
 ['e','E','Five','ICTCLD401','NYC',null,null],['e','E','Five','ICTICT443',null,null,null],
 ['f','F','Six','ICTCLD401','C',null,null],['f','F','Six','ICTICT443','C',null,latest-60]
];
const selected=()=>work.getRange('B7:B56').values.flat().filter(Boolean).sort();
work.getRange('C4').values=[[2027]];work.getRange('F4').values=[['S1']];
strata.getRange('B7:H17').values=data(serial(2026,12,1));wb.recalculate();assert.deepEqual(selected(),['a','c']);assert.equal(work.getRange('H4').values[0][0],serial(2026,12,1));
strata.getRange('H8').values=[[serial(2026,11,30)]];strata.getRange('H12').values=[[serial(2026,11,20)]];strata.getRange('H13').values=[[serial(2026,11,30)]];wb.recalculate();assert.deepEqual(selected(),['b']);
strata.getRange('B7:H17').values=data(serial(2027,6,1));work.getRange('F4').values=[['S2']];wb.recalculate();assert.deepEqual(selected(),['a','c']);assert.equal(work.getRange('H4').values[0][0],serial(2027,6,1));
strata.getRange('B7:H17').values=data(serial(2027,5,31));wb.recalculate();assert.deepEqual(selected(),['b']);
provided.getRange('B7').values=[['e']];wb.recalculate();assert.deepEqual(selected(),['e']);
provided.getRange('B7').clear({applyTo:'contents'});strata.getRange('B7:Q17').clear({applyTo:'contents'});wb.recalculate();assert.deepEqual(selected(),[]);
// Restore actual supplied inputs for a preview; preserve all source workbook inputs during integration.
for(const [sheet,values] of [[provided,input.provided],[strata,input.strata]])for(const [a,v] of Object.entries(values))if(/^[B-Q](?:[7-9]|[1-4]\d|5[0-6])$/.test(a)&&v!=='')sheet.getRange(a).values=[[v]];
work.getRange('C4').values=[[year]];work.getRange('F4').values=[[semester]];wb.recalculate();
for(let r=7;r<=21;r++)for(const c of ['C','D','E','F','G','H'])work.getRange(c+r).values=[[input.provided[c+r]||null]];
work.getRange('B2:I21').format.font={name:'Calibri',size:11};work.getRange('B2').format.font={name:'Calibri',size:14,bold:true};
work.getRange('B:B').format.columnWidth=17;work.getRange('C:D').format.columnWidth=22;work.getRange('E:F').format.columnWidth=34;work.getRange('G:I').format.columnWidth=24;
work.getRange('B5:I5').format.wrapText=true;work.getRange('B5:I5').format.rowHeight=72;
work.getRange('B6:I6').format={fill:'#1F4E78',font:{name:'Calibri',size:11,color:'#FFFFFF',bold:true},wrapText:true,rowHeight:36};work.showGridLines=false;
wb.recalculate();
const image=await wb.render({sheetName:'CIV',range:'B2:I12',scale:1.2,format:'png'});await fs.writeFile(new URL('cohort-preview.png',root),new Uint8Array(await image.arrayBuffer()));
await fs.writeFile(new URL('cohort-formulas.json',root),JSON.stringify({formulas,explanation,year,semester,values:work.getRange('B2:X56').values}));
await (await SpreadsheetFile.exportXlsx(wb)).save(new URL('cohort-tested.xlsx',root).pathname.replace(/^\/([A-Z]):/,'$1:'));
console.log('Passed S1 December and S2 June boundaries, one-month window, blank-cohort fallback, ICTCLD401 C gate, provided override, and empty inputs.');
