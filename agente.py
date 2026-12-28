"""Ciclo do agente compartilhado pela CLI e pela API web."""
from google import genai
from google.genai import types

from config import LIMITE_RODADAS, MODELO, TENTATIVAS
from instrucoes import INSTRUCOES

AVISO_LIMITE = (
    "Limite de consultas desta pergunta atingido. Responda agora com o que já foi encontrado "
    "e diga claramente o que não foi possível verificar."
)


def declarar_ferramentas(ferramentas):
    """Converte o catálogo MCP em declarações que o Gemini entende."""
    return types.Tool(function_declarations=[
        types.FunctionDeclaration(
            name=ferramenta.name,
            description=ferramenta.description or "",
            parameters_json_schema=ferramenta.inputSchema,
        )
        for ferramenta in ferramentas
    ])


def criar_cliente(chave):
    """Cliente que repete sozinho o pedido em falhas passageiras (408, 429 e 5xx)."""
    return genai.Client(api_key=chave, http_options=types.HttpOptions(
        retry_options=types.HttpRetryOptions(attempts=TENTATIVAS, initial_delay=1, max_delay=8),
    ))


def explicar_erro(erro):
    """Traduz a falha do Gemini para uma orientação que a pessoa consiga seguir."""
    if erro.code == 429:
        return "O limite de uso da API Gemini foi atingido. Aguarde um pouco ou confira a cota no Google AI Studio."
    if erro.code in (401, 403):
        return "O Gemini recusou a chave. Confira GEMINI_API_KEY no .env e reinicie o backend."
    if erro.code == 404:
        return "O modelo configurado não está disponível. Ajuste GEMINI_MODEL no .env e reinicie o backend."
    if erro.code and erro.code >= 500:
        return "O Gemini está instável agora. Tente novamente em alguns instantes."
    return "Não foi possível consultar o Gemini. Veja o erro no terminal do backend."


class Conversa:
    """Histórico e envio em partes.

    O chat do SDK descarta o turno quando um pedaço da resposta chega sem conteúdo, o que
    separaria o pedido de ferramenta do seu resultado. Por isso o histórico fica aqui.
    """

    def __init__(self, cliente, ferramentas, historico=(), modelo=MODELO):
        self.cliente = cliente
        self.modelo = modelo
        self.ferramentas = declarar_ferramentas(ferramentas)
        self.historico = list(historico)

    def _configuracao(self, com_ferramentas):
        modo = types.FunctionCallingConfigMode.AUTO if com_ferramentas else types.FunctionCallingConfigMode.NONE
        return types.GenerateContentConfig(
            tools=[self.ferramentas],
            tool_config=types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode=modo)),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            system_instruction=INSTRUCOES,
        )

    async def enviar(self, partes, com_ferramentas, ao_receber):
        """Envia as partes, avisa cada pedaço de texto e devolve (texto, pedidos de ferramenta)."""
        self.historico.append(types.Content(role="user", parts=partes))
        recebidas = []
        async for pedaco in await self.cliente.models.generate_content_stream(
            model=self.modelo, contents=self.historico, config=self._configuracao(com_ferramentas),
        ):
            conteudo = pedaco.candidates[0].content if pedaco.candidates else None
            for parte in (conteudo.parts or []) if conteudo else []:
                if parte == types.Part():
                    continue
                recebidas.append(parte)
                if parte.text and not parte.thought:
                    await ao_receber(parte.text)
        if recebidas:
            self.historico.append(types.Content(role="model", parts=recebidas))
        texto = "".join(p.text for p in recebidas if p.text and not p.thought)
        return texto, [p.function_call for p in recebidas if p.function_call]


async def _ignorar(*_):
    pass


async def executar_ferramenta(sessao, nomes_permitidos, chamada):
    if chamada.name not in nomes_permitidos:
        return {"erro": "Ferramenta não disponibilizada pelo servidor."}
    retorno = await sessao.call_tool(chamada.name, arguments=chamada.args or {})
    return {
        "erro": retorno.isError,
        "dados": retorno.structuredContent,
        "conteudo": [item.model_dump(mode="json") for item in retorno.content],
    }


async def processar_mensagem(conversa, sessao, nomes_permitidos, mensagem, eventos=None,
                             ao_receber=_ignorar, ao_usar_ferramenta=_ignorar):
    """Responde a uma pergunta, usando ferramentas por até LIMITE_RODADAS rodadas.

    Depois do limite, a última resposta sai sem ferramentas, com o que já foi encontrado.
    Se algo falhar, o histórico volta ao ponto anterior e a conversa pode continuar.
    """
    inicio = len(conversa.historico)
    partes = [types.Part.from_text(text=mensagem)]
    try:
        for rodada in range(LIMITE_RODADAS + 1):
            com_ferramentas = rodada < LIMITE_RODADAS
            texto, chamadas = await conversa.enviar(partes, com_ferramentas, ao_receber)
            if not chamadas or not com_ferramentas:
                break
            partes = []
            for chamada in chamadas:
                print(f"\n[MCP] Pedido: {chamada.name} | argumentos: {chamada.args or {}}")
                await ao_usar_ferramenta(chamada.name)
                resultado = await executar_ferramenta(sessao, nomes_permitidos, chamada)
                print(f"[MCP] Resultado: {resultado}")
                if eventos is not None:
                    eventos.append({"ferramenta": chamada.name, "argumentos": chamada.args or {},
                                    "resultado": resultado})
                parte = types.Part.from_function_response(name=chamada.name, response=resultado)
                parte.function_response.id = chamada.id
                partes.append(parte)
            if rodada + 1 == LIMITE_RODADAS:
                partes.append(types.Part.from_text(text=AVISO_LIMITE))
    except BaseException:
        del conversa.historico[inicio:]
        raise
    if not texto:
        # Um turno vazio do modelo não pode ficar no histórico das próximas perguntas.
        del conversa.historico[inicio:]
        return "O modelo não retornou texto."
    return texto
