// Author the small workbook patch with the spreadsheet artifact library.
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const input = JSON.parse(await fs.readFile(process.argv[2], 'utf8'));
const runtime = process.env.CODEX_SPREADSHEET_MODULES || path.join(process.env.USERPROFILE,
  '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules');
const require = createRequire(path.join(runtime, '__spreadsheet_loader.cjs'));
const { Workbook, SpreadsheetFile } = await import(pathToFileURL(require.resolve('@oai/artifact-tool')).href);
const book = Workbook.create();
for (const [name, cells] of Object.entries(input)) {
  const sheet = book.worksheets.add(name);
  const columns = new Map();
  for (const [address, entry] of Object.entries(cells)) {
    const [, column, number] = address.match(/^([A-Z]+)(\d+)$/);
    if (!columns.has(column)) columns.set(column, []);
    columns.get(column).push({ number: Number(number), entry });
  }
  for (const [column, entries] of columns) {
    entries.sort((a,b)=>a.number-b.number);
    const first=entries[0].number,last=entries.at(-1).number;
    const rows=new Map(entries.map(({number,entry})=>[number,entry]));
    sheet.getRange(`${column}${first}:${column}${last}`).values=Array.from({length:last-first+1},(_,index)=>[rows.get(index+first)?.value??null]);
    const formulas=entries.filter(({entry})=>entry.formula);
    if(formulas.length){
      const start=formulas[0].number,end=formulas.at(-1).number;
      sheet.getRange(`${column}${start}:${column}${end}`).formulas=Array.from({length:end-start+1},(_,index)=>[rows.get(index+start)?.formula??null]);
    }
  }
}
await (await SpreadsheetFile.exportXlsx(book)).save(process.argv[3]);
