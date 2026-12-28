import {useState, type FormEvent} from 'react';

type Props = {pronta: boolean; primeira: boolean; erroInicial: string; entrar: (cadastro: boolean, usuario: string, senha: string) => Promise<void>};

export default function Entrada({pronta, primeira, erroInicial, entrar}: Props) {
  const [modo, setModo] = useState<'entrar' | 'cadastro' | null>(null);
  const [usuario, setUsuario] = useState(''), [senha, setSenha] = useState('');
  const [erro, setErro] = useState(''), [ocupado, setOcupado] = useState(false);
  const cadastrando = modo === 'cadastro' || (modo === null && primeira);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setOcupado(true);
    setErro('');
    try {
      await entrar(cadastrando, usuario.trim(), senha);
    } catch (falha) {
      setErro(falha instanceof Error ? falha.message : 'Não foi possível acessar a conta.');
      setOcupado(false);
    }
  }

  return <div className="entrada">
    <div className="cena" aria-hidden="true"/>
    <main className="entrada-lado"><form onSubmit={enviar}>
      <h1>Um pouco triste.<br/>Muito inteligente.</h1>
      <p>{cadastrando ? 'Crie sua conta neste computador. Cada conta tem as próprias conversas.' : 'Entre para continuar suas conversas.'}</p>
      <label>Usuário<input autoComplete="username" value={usuario} onChange={e => setUsuario(e.target.value)} required maxLength={60}/></label>
      <label>Senha<input type="password" autoComplete={cadastrando ? 'new-password' : 'current-password'} value={senha} onChange={e => setSenha(e.target.value)} required minLength={8} maxLength={128}/></label>
      {cadastrando && <small>Pelo menos 8 caracteres. Não é a senha do Google nem a chave da API.</small>}
      {(erro || erroInicial) && <p role="alert" className="erro">{erro || erroInicial}</p>}
      <button className="principal" disabled={!pronta || ocupado}>{ocupado ? 'Aguarde…' : cadastrando ? 'Criar conta' : 'Entrar'}</button>
      <button type="button" className="discreto" disabled={!pronta || ocupado} onClick={() => { setModo(cadastrando ? 'entrar' : 'cadastro'); setSenha(''); setErro(''); }}>
        {cadastrando ? 'Já tenho uma conta' : 'Cadastrar nova conta'}
      </button>
    </form></main>
  </div>;
}
