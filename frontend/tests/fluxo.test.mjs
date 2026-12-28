import assert from 'node:assert/strict';
import {mkdtemp, rm} from 'node:fs/promises';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {build} from 'esbuild';

const pasta = await mkdtemp(join(process.cwd(), '.teste-fluxo-'));
const corpo = (bytes, corte) => new ReadableStream({start(c){for(let i=0;i<bytes.length;i+=corte)c.enqueue(bytes.slice(i,i+corte));c.close()}});
const linhas = (...avisos) => new TextEncoder().encode(avisos.map(a => JSON.stringify(a) + '\n').join(''));
try {
  const arquivo = join(pasta, 'fluxo.mjs');
  await build({entryPoints:['src/fluxo.ts'],outfile:arquivo,format:'esm'});
  const {lerAvisos} = await import(pathToFileURL(arquivo).href);

  // Um byte por vez: corta linhas e também letras acentuadas.
  const recebidos = [];
  const fim = await lerAvisos(corpo(linhas({tipo:'ferramenta',nome:'buscar_documentos'},{tipo:'texto',texto:'Missão '},{tipo:'texto',texto:'diária'},{tipo:'fim',resposta:'Missão diária'}),1), a => recebidos.push(a));
  assert.equal(fim.resposta, 'Missão diária');
  assert.deepEqual(recebidos.map(a => a.texto ?? a.nome), ['buscar_documentos','Missão ','diária']);

  await assert.rejects(lerAvisos(corpo(linhas({tipo:'texto',texto:'a'},{tipo:'erro',detail:'Cota atingida'}),7), () => {}), /Cota atingida/);
  await assert.rejects(lerAvisos(corpo(linhas({tipo:'texto',texto:'a'}),7), () => {}), /interrompida/);
  console.log('OK: resposta ao vivo, erro e interrupção.');
} finally {
  await rm(pasta,{recursive:true,force:true});
}
