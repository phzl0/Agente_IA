import {useEffect, useRef, useState, type FormEvent} from 'react';
import {ArrowUp, BookOpen, LoaderCircle, LogOut, Menu, Plus, Settings, X} from 'lucide-react';
import Resposta from './Resposta';
import Entrada from './Entrada';
import Contexto, {type Evento, type Fonte} from './Contexto';
import {lerAvisos} from './fluxo';

type Mensagem={role:'user'|'model';text:string};
type Resultado={conversa_id:string;resposta:string;eventos:Evento[];fontes:Fonte[]};
const SUGESTOES=['Consulte os documentos: quanto XP uma missão diária concede?','Consulte os documentos: como funcionam as temporadas?','O que é uma API?'];
export default function App(){
 const [mensagens,setMensagens]=useState<Mensagem[]>([]),[entrada,setEntrada]=useState(''),[ocupado,setOcupado]=useState(false),[andamento,setAndamento]=useState(''),[erro,setErro]=useState('');
 const [eventos,setEventos]=useState<Evento[]>([]),[fontes,setFontes]=useState<Fonte[]>([]),[painelAberto,setPainelAberto]=useState(false);
 const [status,setStatus]=useState<{configurado:boolean;modelo:string;busca_semantica?:boolean}|null>(null),[ajuda,setAjuda]=useState(false);
 const [conta,setConta]=useState<{configurada:boolean;autenticado:boolean;nome:string;usuario?:string}|null>(null),[nome,setNome]=useState(''),[authErro,setAuthErro]=useState(''),[authOcupado,setAuthOcupado]=useState(false);
 const [conversas,setConversas]=useState<{id:string;titulo:string}[]>([]),[conversaId,setConversaId]=useState<string|null>(null),[perfilAberto,setPerfilAberto]=useState(false),[senhaAtual,setSenhaAtual]=useState(''),[novaSenha,setNovaSenha]=useState(''),[avisoPerfil,setAvisoPerfil]=useState(''),[menuAberto,setMenuAberto]=useState(false);
 async function requisitar(url:string,opcoes:RequestInit={}){const r=await fetch(url,opcoes);const d=await r.json();if(r.status===401)setConta({configurada:true,autenticado:false,nome:''});if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:'Não foi possível concluir.');return d}
 async function atualizarLista(){setConversas(await requisitar('/api/conversas'))}
 useEffect(()=>{fetch('/api/conta').then(r=>r.json()).then(d=>{setConta(d);if(d.nome)setNome(d.nome)}).catch(()=>setAuthErro('Backend indisponível. Inicie o Python na porta 8005.'))},[]);
 useEffect(()=>{if(conta?.autenticado)void atualizarLista().catch(()=>setErro('Não foi possível carregar as conversas.'))},[conta?.autenticado]);
 async function autenticar(cadastro:boolean,usuario:string,senha:string){
  await requisitar(cadastro?'/api/conta/configurar':'/api/conta/entrar',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({nome:usuario,senha})});
  window.location.reload();
 }
 async function abrirConversa(id:string){if(ocupado)return;try{const d=await requisitar('/api/conversas/'+id);setMenuAberto(false);setConversaId(id);setMensagens(d.mensagens);setEventos(d.eventos);setFontes(d.fontes);setErro('');setEntrada('')}catch(e){setErro(e instanceof Error?e.message:'Falha ao abrir conversa.')}}
 async function salvarPerfil(e:FormEvent){e.preventDefault();setAuthOcupado(true);setAvisoPerfil('');try{const d=await requisitar('/api/perfil',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({nome,senha_atual:senhaAtual,nova_senha:novaSenha})});setConta({configurada:true,autenticado:true,nome:d.nome,usuario:d.usuario});setSenhaAtual('');setNovaSenha('');setAvisoPerfil('Configurações salvas.')}catch(e){setAvisoPerfil(e instanceof Error?e.message:'Falha ao salvar.')}finally{setAuthOcupado(false)}}
 async function sair() {
  await requisitar('/api/conta/sair', {method: 'POST'});
  window.location.reload();
 }
 const fim=useRef<HTMLDivElement>(null);
 useEffect(()=>{const controle=new AbortController();fetch('/api/status',{signal:controle.signal}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(setStatus).catch(()=>{});return()=>controle.abort()},[]);
 useEffect(()=>{fim.current?.scrollIntoView({behavior:'smooth'})},[mensagens,ocupado]);
 async function enviar(texto=entrada){
  if(!texto.trim()||ocupado)return;
  const historico=mensagens;setEntrada('');setErro('');setOcupado(true);setAndamento('');setEventos([]);setFontes([]);setMensagens([...historico,{role:'user',text:texto}]);
  try{const r=await fetch('/api/chat/ao-vivo',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mensagem:texto,conversa_id:conversaId}),signal:AbortSignal.timeout(95000)});if(r.status===401)setConta({configurada:true,autenticado:false,nome:''});if(!r.ok||!r.body){const dados=await r.json().catch(()=>({}));throw Error(typeof dados.detail==='string'?dados.detail:'Não foi possível processar a mensagem.')}
   let parcial='';
   const resultado=await lerAvisos<Resultado>(r.body,aviso=>{
    // O que o modelo escreveu antes de usar uma ferramenta não faz parte da resposta final.
    if(aviso.tipo==='ferramenta'){parcial='';setAndamento(aviso.nome==='buscar_documentos'?'Consultando os documentos…':'Usando a ferramenta '+aviso.nome+'…')}
    else{parcial+=aviso.texto;setAndamento('')}
    setMensagens([...historico,{role:'user',text:texto},...(parcial?[{role:'model' as const,text:parcial}]:[])]);
   });
   setMensagens([...historico,{role:'user',text:texto},{role:'model',text:resultado.resposta}]);setEventos(resultado.eventos);setFontes(resultado.fontes);setConversaId(resultado.conversa_id);void atualizarLista().catch(()=>setErro("Resposta salva, mas a lista de conversas não foi atualizada."))}catch(e){setMensagens(historico);setEntrada(texto);setErro(e instanceof Error?e.message:'Falha na conexão.')}finally{setOcupado(false)}
 }
 function nova(){if(ocupado)return;setMenuAberto(false);setConversaId(null);setMensagens([]);setEventos([]);setFontes([]);setErro('');setEntrada('')}
 function submeter(e:FormEvent){e.preventDefault();void enviar()}
 useEffect(()=>{const fechar=(e:KeyboardEvent)=>{if(e.key==='Escape'){setPerfilAberto(false);setMenuAberto(false);setAjuda(false)}};window.addEventListener('keydown',fechar);return()=>window.removeEventListener('keydown',fechar)},[]);
 if(!conta?.autenticado)return <Entrada pronta={Boolean(conta)} primeira={conta?.configurada===false} erroInicial={authErro} entrar={autenticar}/>;
 const semChave=status&&!status.configurado;
 return <div className="app">
  <aside className={'lateral'+(menuAberto?' aberta':'')} id="lateral">
   <div className="marca"><img src="/robo.svg" alt="" width={40} height={40}/><strong>Agente IA</strong><button className="icone so-celular" aria-label="Fechar menu" onClick={()=>setMenuAberto(false)}><X size={22}/></button></div>
   <button className="nova" onClick={nova} disabled={ocupado}><Plus size={19}/> Nova conversa</button>
   <nav aria-label="Conversas salvas">{conversas.length?conversas.map(c=><button key={c.id} disabled={ocupado} aria-current={c.id===conversaId?'true':undefined} title={c.titulo} onClick={()=>void abrirConversa(c.id)}>{c.titulo}</button>):<p>Suas conversas ficam guardadas aqui.</p>}</nav>
   <button className="ajuda-botao" onClick={()=>{setAjuda(true);setMenuAberto(false)}}>Como funciona</button>
   <button className="perfil-botao" onClick={()=>{setNome(conta.nome);setPerfilAberto(true);setMenuAberto(false);setAvisoPerfil('')}}><span>{conta.nome.slice(0,2).toUpperCase()}</span>{conta.nome}<Settings size={18}/></button>
  </aside>
  {menuAberto?<div className="fundo-menu" onClick={()=>setMenuAberto(false)}/>:null}
  <main>
   <header><button className="icone so-celular" aria-label="Abrir menu" aria-expanded={menuAberto} aria-controls="lateral" onClick={()=>setMenuAberto(true)}><Menu size={22}/></button>
    <h1>{conversas.find(c=>c.id===conversaId)?.titulo??'Nova conversa'}</h1>
    <button className="contexto-botao" onClick={()=>setPainelAberto(!painelAberto)} aria-expanded={painelAberto}><BookOpen size={18}/> Contexto{fontes.length?` (${fontes.length})`:''}</button></header>
   {semChave?<p className="faixa-aviso" role="status">Falta a chave do Gemini. Preencha GEMINI_API_KEY no arquivo .env e reinicie o backend.</p>:null}
   <div className="corpo"><section className="conversa" aria-label="Conversa">
    <div className="mensagens" role="log" aria-label="Mensagens" aria-live="polite" aria-busy={ocupado}>
     {mensagens.length===0?<div className="boas-vindas"><img src="/robo.svg" alt="" width={104} height={104}/><h2>Dia cinza? Pergunte mesmo assim.</h2><p>Respondo perguntas gerais e procuro nos documentos da pasta do projeto, mostrando o trecho de onde tirei.</p><ul>{SUGESTOES.map(t=><li key={t}><button disabled={ocupado} onClick={()=>void enviar(t)}>{t}</button></li>)}</ul></div>
     :mensagens.map((m,i)=><article key={i} className={`message ${m.role}`}>{m.role==='model'?<img src="/robo.svg" alt="Agente IA" width={34} height={34}/>:null}<div>{m.role==='model'?<Resposta texto={m.text}/>:<p>{m.text}</p>}</div></article>)}
     {ocupado&&(andamento||mensagens.at(-1)?.role!=='model')?<div className="thinking" role="status"><LoaderCircle size={19} className="gira"/> {andamento||'Pensando na resposta…'}</div>:null}<div ref={fim}/></div>
    <div className="escrever">{erro?<p className="erro" role="alert">{erro}</p>:null}
     <form onSubmit={submeter}><label className="so-leitor" htmlFor="message">Sua mensagem</label><textarea id="message" rows={1} maxLength={2000} value={entrada} onChange={e=>setEntrada(e.target.value)} placeholder="Escreva sua pergunta" disabled={ocupado} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();void enviar()}}}/><button disabled={ocupado||!entrada.trim()} aria-label="Enviar mensagem">{ocupado?<LoaderCircle size={21} className="gira"/>:<ArrowUp size={23}/>}</button></form>
     <p className="rodape">A IA pode errar: confira os trechos. {status?`${status.modelo}, busca ${status.busca_semantica?'por palavras e significado':'por palavras'}.`:'Backend indisponível.'}</p></div></section>
   {painelAberto?<Contexto fontes={fontes} eventos={eventos} ocupado={ocupado} fechar={()=>setPainelAberto(false)}/>:null}</div>
  </main>
  {ajuda?<div className="modal-fundo" onClick={e=>{if(e.target===e.currentTarget)setAjuda(false)}}><section className="modal" role="dialog" aria-modal="true" aria-labelledby="ajuda-titulo"><button className="icone fechar" aria-label="Fechar explicação" autoFocus onClick={()=>setAjuda(false)}><X size={20}/></button><h2 id="ajuda-titulo">Como funciona</h2><ol><li><strong>Você pergunta.</strong> O Gemini decide se precisa de uma ferramenta.</li><li><strong>O servidor MCP procura.</strong> Ele roda neste computador e busca nos seus documentos.</li><li><strong>Os trechos voltam ao Gemini</strong>, que escreve a resposta com base neles. Isso é RAG.</li></ol><p>A chave fica no backend. Conversas e perfil ficam no banco local. {status?.busca_semantica?'Com a busca por significado ligada, o texto de todos os documentos é enviado ao Gemini uma vez.':'Só os trechos encontrados são enviados ao Gemini.'}</p></section></div>:null}
  {perfilAberto?<div className="modal-fundo" onClick={e=>{if(e.target===e.currentTarget)setPerfilAberto(false)}}><section className="modal" role="dialog" aria-modal="true" aria-labelledby="perfil-titulo"><button className="icone fechar" aria-label="Fechar configurações" onClick={()=>setPerfilAberto(false)}><X size={20}/></button><h2 id="perfil-titulo">Seu perfil</h2><p>Usuário de acesso: {conta.usuario}</p><form onSubmit={salvarPerfil}><label>Nome<input value={nome} onChange={e=>setNome(e.target.value)} required maxLength={60}/></label><h3>Trocar a senha</h3><label>Senha atual<input type="password" autoComplete="current-password" value={senhaAtual} onChange={e=>setSenhaAtual(e.target.value)}/></label><label>Nova senha<input type="password" autoComplete="new-password" value={novaSenha} onChange={e=>setNovaSenha(e.target.value)} minLength={8} maxLength={128}/></label><small>Deixe as senhas vazias para mudar só o nome.</small>{avisoPerfil?<p role="status">{avisoPerfil}</p>:null}<button className="principal" disabled={authOcupado}>Salvar</button></form><button className="discreto" onClick={()=>void sair().catch(()=>setAvisoPerfil('Não foi possível sair.'))}><LogOut size={17}/> Sair da conta</button></section></div>:null}
 </div>;
}
