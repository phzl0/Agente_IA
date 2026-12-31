import {useState} from 'react';
import {X} from 'lucide-react';

export type Fonte = {fonte: string; linha_inicio: number; linha_fim: number; pagina?: number; similaridade?: number; texto: string};
export type Evento = {ferramenta: string; argumentos: Record<string, unknown>; resultado: unknown};
const NOMES: Record<string, string> = {buscar_documentos: 'Buscou nos documentos', listar_arquivos: 'Listou os arquivos do projeto'};

/** O que sustentou a última resposta: trechos lidos e ferramentas usadas. */
export default function Contexto({fontes, eventos, ocupado, fechar}: {fontes: Fonte[]; eventos: Evento[]; ocupado: boolean; fechar: () => void}) {
  const [aba, setAba] = useState<'fontes' | 'atividade'>('fontes');
  return <aside className="contexto" aria-label="Contexto da resposta">
    <div className="contexto-topo"><h2>De onde veio a resposta</h2><button className="icone" aria-label="Fechar contexto" onClick={fechar}><X size={20}/></button></div>
    <div className="abas">
      <button aria-pressed={aba === 'fontes'} onClick={() => setAba('fontes')}>Trechos ({fontes.length})</button>
      <button aria-pressed={aba === 'atividade'} onClick={() => setAba('atividade')}>Ferramentas ({eventos.length})</button>
    </div>
    {ocupado ? <p className="vazio">Aparece aqui quando a resposta terminar.</p>
      : aba === 'fontes' ? (fontes.length ? fontes.map((f, i) => <details className="trecho" key={i} open={i === 0}>
          <summary>{f.fonte}<small>{f.pagina ? `Página ${f.pagina}` : `Linhas ${f.linha_inicio} a ${f.linha_fim}`}{f.similaridade !== undefined ? `, semelhança ${f.similaridade.toLocaleString('pt-BR', {maximumFractionDigits: 2})}` : ''}</small></summary>
          <p>{f.texto}</p></details>)
        : <p className="vazio">Esta resposta não usou documentos. Peça para consultar os documentos e os trechos lidos aparecem aqui.</p>)
      : (eventos.length ? eventos.map((e, i) => <details className="trecho" key={i}>
          <summary>{NOMES[e.ferramenta] ?? e.ferramenta}<small>{String(e.argumentos.pergunta ?? '')}</small></summary>
          <pre>{JSON.stringify(e, null, 2)}</pre></details>)
        : <p className="vazio">Nenhuma ferramenta usada nesta resposta.</p>)}
  </aside>;
}
