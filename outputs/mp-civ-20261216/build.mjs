import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const out=new URL('./',import.meta.url),model=JSON.parse(await fs.readFile(new URL('model.json',out),'utf8'));
const civ=JSON.parse(await fs.readFile(new URL('civ.json',out),'utf8'));
const wb=Workbook.create();
const saveImage=async(sheet,range,name)=>{const png=await wb.render({sheetName:sheet.name,range,scale:1.5,format:'png'});await fs.writeFile(new URL(name,out),new Uint8Array(await png.arrayBuffer()));};
if(process.argv.includes('--baseline')){
  const sheet=wb.worksheets.add('Diploma');
  sheet.getRange('B2:H10').format.font={name:'Calibri',size:11};
  for(const [address,cell] of Object.entries(model.sheets.Diploma))if(/^[B-H](?:[2-9]|10)$/.test(address)&&cell.v)sheet.getRange(address).values=[[cell.v]];
  sheet.getRange('B2:H2').format.font.bold=true;
  sheet.getRange('B6:H6').format={fill:'#1F4E78',font:{name:'Calibri',size:11,bold:true,color:'#FFFFFF'},wrapText:true};
  sheet.getRange('B:B').format.columnWidth=13;sheet.getRange('C:E').format.columnWidth=24;sheet.getRange('F:F').format.columnWidth=38;sheet.getRange('G:H').format.columnWidth=18;sheet.getRange('B6:H6').format.rowHeight=38;
  await saveImage(sheet,'B2:H10','before.png');console.log('Baseline rendered.');
}else{
  const sheet=wb.worksheets.add('MP CIV');
  const contacts=wb.worksheets.add('ContactRegisterWorkings'),engine=wb.worksheets.add('MailEngineWorkings');
  for(const [target,source,cols] of [[contacts,'ContactRegisterWorkings',['J','L']],[engine,'MailEngineWorkings',['CD','CE']]])for(const col of cols){
    const values=Object.entries(model.sheets[source]).filter(([address,cell])=>new RegExp('^'+col+'[0-9]+$').test(address)&&Number(address.match(/[0-9]+/)[0])>=5&&cell.v).map(([,cell])=>[cell.v]);
    if(values.length)target.getRange(col+'5:'+col+(4+values.length)).values=values;
  }
  sheet.showGridLines=false;sheet.getRange('B2:N21').format.font={name:'Calibri',size:11};
  sheet.getRange('B2').values=[['MP Certificate IV in Cyber Security graduates']];sheet.getRange('B2:H2').format.font.bold=true;
  sheet.getRange('B2:H2').merge();
  sheet.getRange('B3').values=[['MP CIV']];sheet.getRange('B4').values=[['Graduates']];sheet.getRange('C4').formulas=[['=COUNTA(B7:B21)']];
  sheet.getRange('E4').values=[['Included in mail outs']];sheet.getRange('F4').formulas=[['=SUM(M7:M21)']];
  sheet.getRange('B6:H6').values=[['Student ID','Family Name','Given Name','Institute Email','Primary Email','Mobile','Do include in mail outs (YN)']];
  sheet.getRange('B7:H21').values=civ.map(([id,given,family])=>[id,family,given,'S'+id+'@student.mp.edu.au',null,null,'Y']);
  sheet.getRange('B7:B21').setNumberFormat('@');
  sheet.tables.add('B6:H21',true,'MPCIVGraduates').style='TableStyleMedium2';
  sheet.getRange('B6:H6').format={fill:'#1F4E78',font:{name:'Calibri',size:11,bold:true,color:'#FFFFFF'},wrapText:true};
  sheet.getRange('K2:N2').values=[['Mailing helpers',null,null,null]];
  sheet.getRange('K3').formulas=[['=_xlfn.TEXTJOIN("; ",TRUE,K7:L21)']];
  sheet.getRange('K4').formulas=[['=SUM(M7:M21)']];
  sheet.getRange('K5').formulas=[['=COUNTIF(K7:L21,"?*")']];
  sheet.getRange('K6:N6').values=[['Institute recipient','Primary recipient','Included student','Included student ID']];
  const eligible=(r,email)=>`=IF(OR($B${r}="",UPPER(TRIM($H${r}))="N",COUNTIF(ContactRegisterWorkings!$J$5:$J$2000,$B${r})>0,COUNTIF(MailEngineWorkings!$CD$5:$CD$2000,$B${r})>0),"",IF(OR($${email}${r}="",COUNTIF(ContactRegisterWorkings!$L$5:$L$2000,LOWER(TRIM($${email}${r})))>0,COUNTIF(MailEngineWorkings!$CE$5:$CE$2000,LOWER(TRIM($${email}${r})))>0),"",LOWER(TRIM($${email}${r}))))`;
  for(let r=7;r<=21;r++)sheet.getRange(`K${r}:N${r}`).formulas=[[eligible(r,'E'),eligible(r,'F'),`=IF(OR(K${r}<>"",L${r}<>""),1,0)`,`=IF(M${r}=1,B${r},"")`]];
  sheet.getRange('B:B').format.columnWidth=14;sheet.getRange('C:C').format.columnWidth=25;sheet.getRange('D:D').format.columnWidth=17;sheet.getRange('E:F').format.columnWidth=37;sheet.getRange('G:G').format.columnWidth=15;sheet.getRange('H:H').format.columnWidth=21;sheet.getRange('B6:H6').format.rowHeight=34;sheet.getRange('B7:H21').format.rowHeight=18;sheet.freezePanes.freezeRows(6);
  wb.recalculate();
  assert.equal(sheet.getRange('C4').values[0][0],15);assert.equal(sheet.getRange('K4').values[0][0],15);
  // An opt-out and an independent missing email change only their own participation.
  sheet.getRange('H7').values=[['N']];wb.recalculate();assert.equal(sheet.getRange('K4').values[0][0],14);assert.equal(sheet.getRange('K8').values[0][0],'s1582391@student.mp.edu.au');
  sheet.getRange('H7').values=[['Y']];sheet.getRange('E8').values=[['']];wb.recalculate();assert.equal(sheet.getRange('K4').values[0][0],14);
  sheet.getRange('E8').values=[['S1582391@student.mp.edu.au']];wb.recalculate();
  await saveImage(sheet,'B2:H21','after.png');
  await fs.writeFile(new URL('civ-calculated.json',out),JSON.stringify({values:sheet.getRange('B2:N21').values,formulas:sheet.getRange('B2:N21').formulas}));
  await (await SpreadsheetFile.exportXlsx(wb)).save(new URL('civ-component.xlsx',out).pathname.replace(/^\/(?:([A-Z]):)/,'$1:'));
  console.log('CIV component built; 15 distinct students and recipients; opt-out and missing-email checks passed.');
}
