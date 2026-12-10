import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Workbook, SpreadsheetFile, FileBlob } from '@oai/artifact-tool';

const support = path.dirname(fileURLToPath(import.meta.url));
const tables = JSON.parse(await fs.readFile(path.join(support,'tabelas.json'),'utf8'));
if(process.argv.includes('--revisar')){
  const saved=await SpreadsheetFile.importXlsx(await FileBlob.load(path.join(support,'..','Base_Thesium.xlsx')));
  for(const [i,t] of tables.entries()){
    const range=t.name==='Resumo'?'A1:C27':t.name==='Propostas'?'D1:G3':t.name==='Grupos'?'B1:D3':t.name==='Detalhes TCC'?'A1:F3':`A1:${col(Math.min(t.headers.length,5)-1)}${Math.min(t.rows.length+1,4)}`;
    const preview=await saved.render({sheetName:t.name,range,scale:1.25,format:'png'});
    await fs.writeFile(path.join(support,`preview_${String(i).padStart(2,'0')}.png`),new Uint8Array(await preview.arrayBuffer()));
  }
  console.log(`Revisão visual do XLSX salvo: ${tables.length} abas renderizadas.`);
  process.exit(0);
}
const wb = Workbook.create();
const blue = '#203E60', ink = '#23364A', pale = '#F1F5FA', accent='#476F9A';
function col(n) { let s=''; for(n++;n;n=Math.floor((n-1)/26))s=String.fromCharCode(65+(n-1)%26)+s;return s; }
function lines(text,width){
  if(text===null || typeof text!=='string')return 1;
  return text.split('\n').reduce((total,line)=>total+Math.max(1,Math.ceil(line.length/Math.max(8,width*.8))),0);
}

// Largura derivada do conteúdo com limite para textos extensos.
// Campos longos quebram em linhas, em vez de ampliar indefinidamente a planilha.
function widthFor(t,j){
  if(t.name==='Resumo')return t.widths[j];
  const lengths=[t.headers[j],...t.rows.map(r=>r[j])].flatMap(v=>String(v??'').split('\n').map(s=>s.length));
  const needed=Math.ceil(Math.max(...lengths)*1.08+3);
  return Math.max(12,Math.min(70,needed));
}

for(const [index,t] of tables.entries()){
  const s=wb.worksheets.add(t.name);
  const summary=t.name==='Resumo';
  const start=summary?7:1, end=start+t.rows.length, last=col(t.headers.length-1);
  s.showGridLines=false;
  s.tabColor=summary?blue:(index<=8?accent:'#95A4B5');
  const grid=s.getRange(`A${start}:${last}${end}`);
  grid.values=[t.headers,...t.rows];
  grid.format.font={name:'Arial',size:10,color:ink};
  grid.format.verticalAlignment='top';
  grid.format.wrapText=true;
  grid.format.autofitColumns();
  const widths=t.headers.map((_,j)=>widthFor(t,j));
  for(let j=0;j<t.headers.length;j++)s.getRange(`${col(j)}${start}:${col(j)}${end}`).format.columnWidth=widths[j];
  const header=s.getRange(`A${start}:${last}${start}`);
  header.format.fill=blue;
  header.format.font={name:'Arial',size:10,bold:true,color:'#FFFFFF'};
  header.format.horizontalAlignment='center';
  header.format.verticalAlignment='center';
  header.format.rowHeight=36;
  header.format.borders={insideVertical:{style:'thin',color:'#FFFFFF'}};
  t.rows.forEach((r,i)=>{
    const n=start+1+i;
    const row=s.getRange(`A${n}:${last}${n}`);
    row.format.fill=i%2===0?'#FFFFFF':pale;
    const lineCount=Math.max(...r.map((v,j)=>lines(v,widths[j])));
    row.format.rowHeight=Math.max(24,Math.ceil(lineCount*15+10));
  });
  for(let j=0;j<t.headers.length;j++){
    const vals=t.rows.map(r=>r[j]).filter(v=>v!==null);
    if(vals.length && vals.every(v=>typeof v==='number')){
      const range=s.getRange(`${col(j)}${start+1}:${col(j)}${end}`);
      range.setNumberFormat('0');range.format.horizontalAlignment='right';
    }
  }
  const table=s.tables.add(`A${start}:${last}${end}`,true,`BaseTabela${index+1}`);
  table.showBandedColumns=false;
  table.showFilterButton=true;
  if(!summary){s.freezePanes.freezeRows(1);s.freezePanes.freezeColumns(t.name==='Professores'||t.name==='Alunos'?2:1);}
  if(summary){
    s.getRange('A2').values=[['Base de dados Thesium']];
    s.getRange('A2').format.font={name:'Arial',size:14,bold:true,color:blue};
    s.getRange('A4:C5').values=[['Origem','Sintética','Pessoas, trajetórias, propostas e vínculos fictícios.'],['Versão','1.0','15/10/2026. Revisão humana dos conteúdos pendente.']];
    s.getRange('A4:C5').format.font={name:'Arial',size:10,color:ink};
    s.getRange('A4:C5').format.wrapText=true;
    s.getRange('A4:C5').format.rowHeight=30;
    s.getRange('A23').values=[['Organização']];
    s.getRange('A23').format.font={name:'Arial',size:10,bold:true,color:blue};
    s.getRange('A24:C26').values=[
      ['Cadastros',null,'Professores, competências, alunos, grupos, membros, convites e usuários.'],
      ['Propostas',null,'Problema, objetivo e resumo em Propostas. Método, dados, tecnologias e escopo em Detalhes TCC.'],
      ['Catálogos',null,'Acadêmico, áreas e linhas, tecnologias e cenários planejados para a massa.']
    ];
    s.getRange('A24:C26').format.font={name:'Arial',size:10,color:ink};
    s.getRange('A24:C26').format.wrapText=true;
    s.getRange('A24:C26').format.rowHeight=34;
  }
}

wb.recalculate();
console.log((await wb.inspect({kind:'region',sheetId:'Resumo',range:'A7:C20',maxChars:2500,tableMaxRows:14,tableMaxCols:3})).ndjson);
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A',options:{useRegex:true,maxResults:20},maxChars:1000})).ndjson);
const output=await SpreadsheetFile.exportXlsx(wb);
await output.save(path.join(support,'base_intermediaria.xlsx'));
await output.save(path.join(support,'..','Base_Thesium.xlsx'));
for(const [i,t] of tables.entries()){
  const range=t.name==='Resumo'?'A1:C27':`A1:${col(Math.min(t.headers.length,5)-1)}${Math.min(t.rows.length+1,t.name==='Convites'?7:4)}`;
  const preview=await wb.render({sheetName:t.name,range,scale:1.25,format:'png'});
  await fs.writeFile(path.join(support,`preview_${String(i).padStart(2,'0')}.png`),new Uint8Array(await preview.arrayBuffer()));
}
console.log(`Planilha intermediária e ${tables.length} prévias geradas.`);
