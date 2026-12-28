"""CLI → Gemini → cliente MCP → servidor local → Gemini → resposta."""
import asyncio
import sys

from google.genai import errors
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agente import Conversa, criar_cliente, explicar_erro, processar_mensagem
from config import MODELO, PASTA_PROJETO, SERVIDOR_MCP, obter_chave


async def mostrar(texto):
    print(texto, end="", flush=True)


async def executar():
    chave = obter_chave()
    # Usa o mesmo Python da CLI, incluindo as bibliotecas da .venv.
    parametros = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVIDOR_MCP)],
        cwd=str(PASTA_PROJETO),
    )

    async with stdio_client(parametros) as (leitura, escrita):
        async with ClientSession(leitura, escrita) as sessao:
            await sessao.initialize()
            catalogo = await sessao.list_tools()
            nomes = {ferramenta.name for ferramenta in catalogo.tools}
            print(f"[MCP] Conectado. Ferramentas: {', '.join(sorted(nomes))}")

            with criar_cliente(chave) as cliente:
                async with cliente.aio as cliente_async:
                    conversa = Conversa(cliente_async, catalogo.tools)
                    print(f"Assistente de Projetos | modelo: {MODELO}")
                    print("Digite 'sair' para encerrar.")
                    while True:
                        try:
                            mensagem = input("\nVocê: ").strip()
                        except EOFError:
                            break
                        if mensagem.lower() == "sair":
                            break
                        if not mensagem:
                            continue
                        print("\nAssistente: ", end="", flush=True)
                        recebido = []

                        async def ao_receber(texto):
                            recebido.append(texto)
                            await mostrar(texto)

                        try:
                            resposta = await processar_mensagem(
                                conversa, sessao, nomes, mensagem, ao_receber=ao_receber)
                        except errors.APIError as erro:
                            print(f"\n{explicar_erro(erro)}", file=sys.stderr)
                            continue
                        print("" if recebido else resposta)
    print("Assistente: Até mais!")


if __name__ == "__main__":
    try:
        asyncio.run(executar())
    except KeyboardInterrupt:
        print("\nAssistente encerrado.")
    except Exception as erro:
        print(f"Falha ao executar o assistente: {erro}", file=sys.stderr)
        sys.exit(1)
