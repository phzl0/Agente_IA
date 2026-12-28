export type Aviso<R>={tipo:'texto';texto:string}|{tipo:'ferramenta';nome:string}|{tipo:'erro';detail:string}|({tipo:'fim'}&R);

/** Lê a resposta ao vivo: uma linha JSON por aviso, mesmo quando a rede corta uma linha ao meio. */
export async function lerAvisos<R>(corpo:ReadableStream<Uint8Array>,receber:(aviso:Exclude<Aviso<R>,{tipo:'fim'}|{tipo:'erro'}>)=>void):Promise<R>{
 const leitor=corpo.getReader(),texto=new TextDecoder();
 let pendente='';
 while(true){
  const {value,done}=await leitor.read();
  pendente+=done?texto.decode():texto.decode(value,{stream:true});
  const linhas=pendente.split('\n');
  pendente=linhas.pop()??'';
  for(const linha of linhas){
   if(!linha.trim())continue;
   const aviso=JSON.parse(linha) as Aviso<R>;
   if(aviso.tipo==='fim')return aviso as R;
   if(aviso.tipo==='erro')throw Error(aviso.detail);
   receber(aviso as Exclude<Aviso<R>,{tipo:'fim'}|{tipo:'erro'}>);
  }
  if(done)throw Error('A resposta foi interrompida. Tente novamente.');
 }
}
