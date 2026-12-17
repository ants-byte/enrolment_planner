import fs from 'node:fs/promises';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const root=new URL('./',import.meta.url),wb=Workbook.create(),sheet=wb.worksheets.add('Heading styles');
sheet.showGridLines=false;sheet.getRange('B2:F8').format.font={name:'Calibri',size:11};
sheet.getRange('B2:F2').merge();sheet.getRange('B2').values=[['Table-heading reference colours']];
sheet.getRange('B2').format.font.bold=true;
sheet.getRange('B4:F4').values=[['Current heading','Site only','Site and workbook','Working sheets only','Other sheets']];
sheet.getRange('B5:F5').values=[['Student ID','Student ID','Student ID','Student ID','Student ID']];
sheet.getRange('B6:F6').values=[['Dark header','Student ID','Student ID','Student ID','Student ID']];
sheet.getRange('B6:F6').format.fill='#17365D';sheet.getRange('B6').format.font.color='#FFFFFF';
for(const row of [5,6]){
 sheet.getRange(`C${row}`).format.font.color='#00FF00';
 sheet.getRange(`D${row}`).format.font={color:'#00FF00',italic:true};
 sheet.getRange(`E${row}`).format.font.color='#66B2FF';
 sheet.getRange(`F${row}`).format.font.color='#D9A0FF';
}
sheet.getRange('B:F').format.columnWidth=27;sheet.getRange('B4:F4').format.wrapText=true;sheet.getRange('B4:F4').format.rowHeight=32;
wb.recalculate();
const png=await wb.render({sheetName:sheet.name,range:'B2:F6',scale:1.5,format:'png'});await fs.writeFile(new URL('heading-colours.png',root),new Uint8Array(await png.arrayBuffer()));
await(await SpreadsheetFile.exportXlsx(wb)).save(new URL('heading-format-component.xlsx',root).pathname.replace(/^\/([A-Z]):/,'$1:'));
console.log('Authored heading colours and italic style.');
