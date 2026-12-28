"""Ciclo do agente com o SDK real do Gemini falando com um servidor local."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from google.genai import errors

import armazenamento as db
from agente import AVISO_LIMITE, Conversa, criar_cliente, processar_mensagem
from api import app, exigir_sessao
from tests.gemini_falso import GeminiFalso, ferramenta, texto


def sessao_falsa():
    retorno = SimpleNamespace(isError=False, structuredContent={"xp": 300}, content=[])
    return SimpleNamespace(call_tool=AsyncMock(return_value=retorno))


class Ciclo(unittest.IsolatedAsyncioTestCase):
    async def perguntar(self, sessao, pergunta="Quanto XP?", conversa=None, **avisos):
        async with criar_cliente("teste").aio as cliente:
            conversa = conversa or Conversa(cliente, [])
            conversa.cliente = cliente
            try:
                return await processar_mensagem(conversa, sessao, {"buscar"}, pergunta, [], **avisos), conversa
            finally:
                self.conversa = conversa

    async def test_texto_aos_poucos_e_ferramenta_seguida_do_resultado(self):
        pedacos, usadas = [], []
        with GeminiFalso([ferramenta("buscar", pergunta="xp")], [texto("São "), texto("300 XP")]) as gemini:
            resposta, _ = await self.perguntar(
                sessao_falsa(), ao_receber=AsyncMock(side_effect=pedacos.append),
                ao_usar_ferramenta=AsyncMock(side_effect=usadas.append))
        self.assertEqual(resposta, "São 300 XP")
        self.assertEqual(pedacos, ["São ", "300 XP"])
        self.assertEqual(usadas, ["buscar"])
        enviado = gemini.pedidos[1]["contents"]
        self.assertEqual([c["role"] for c in enviado], ["user", "model", "user"])
        self.assertIn("functionCall", enviado[1]["parts"][0])
        self.assertIn("300", json.dumps(enviado[2]["parts"][0]["functionResponse"]))

    async def test_limite_de_rodadas_responde_com_o_que_encontrou(self):
        sessao = sessao_falsa()
        rodada = [ferramenta("buscar", pergunta="xp")]
        with GeminiFalso(rodada, rodada, rodada, [texto("Achei 300 XP; o resto não verifiquei.")]) as gemini:
            resposta, _ = await self.perguntar(sessao)
        self.assertIn("300 XP", resposta)
        self.assertEqual(sessao.call_tool.await_count, 3)
        modos = [p["toolConfig"]["functionCallingConfig"]["mode"] for p in gemini.pedidos]
        self.assertEqual(modos, ["AUTO", "AUTO", "AUTO", "NONE"])
        self.assertEqual(gemini.pedidos[3]["contents"][-1]["parts"][-1]["text"], AVISO_LIMITE)

    async def test_falha_passageira_tenta_de_novo(self):
        with GeminiFalso(503, [texto("Pronto")]) as gemini:
            resposta, _ = await self.perguntar(sessao_falsa())
        self.assertEqual(resposta, "Pronto")
        self.assertEqual(len(gemini.pedidos), 2)

    async def test_falha_definitiva_nao_repete_e_preserva_a_conversa(self):
        with GeminiFalso([ferramenta("buscar")], 400, [texto("Agora sim")]) as gemini:
            with self.assertRaises(errors.APIError):
                await self.perguntar(sessao_falsa())
            self.assertEqual(self.conversa.historico, [])
            resposta, _ = await self.perguntar(sessao_falsa(), conversa=self.conversa)
        self.assertEqual(resposta, "Agora sim")
        self.assertEqual(len(gemini.pedidos[-1]["contents"]), 1)

    async def test_resposta_vazia_nao_fica_no_historico(self):
        with GeminiFalso([]):
            resposta, conversa = await self.perguntar(sessao_falsa())
        self.assertIn("não retornou texto", resposta)
        self.assertEqual(conversa.historico, [])


class AoVivo(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        banco = patch.object(db, "BANCO", Path(pasta.name) / "teste.db")
        banco.start()
        self.addCleanup(banco.stop)
        app.dependency_overrides[exigir_sessao] = lambda: 1
        self.addCleanup(app.dependency_overrides.clear)
        self.cliente = TestClient(app)

    def pedir(self, **dados):
        r = self.cliente.post("/api/chat/ao-vivo", json={"mensagem": "Quanto XP?"} | dados)
        return r, [json.loads(linha) for linha in r.text.splitlines()] if r.status_code == 200 else []

    def test_mcp_real_avisos_na_ordem_e_conversa_salva(self):
        with GeminiFalso([ferramenta("buscar_documentos", pergunta="missão diária XP")],
                         [texto("São "), texto("300 XP")]):
            _, avisos = self.pedir()
        self.assertEqual([a["tipo"] for a in avisos], ["ferramenta", "texto", "texto", "fim"])
        fim = avisos[-1]
        self.assertEqual(fim["resposta"], "São 300 XP")
        self.assertEqual(fim["fontes"][0]["fonte"], "exemplo_progress_hub.md")
        salva = self.cliente.get("/api/conversas/" + fim["conversa_id"]).json()
        self.assertEqual(salva["mensagens"][-1]["text"], "São 300 XP")

    def test_erros_do_gemini_chegam_explicados_e_nao_salvam(self):
        with GeminiFalso(403):
            _, avisos = self.pedir()
        self.assertEqual(avisos[-1]["tipo"], "erro")
        self.assertIn("GEMINI_API_KEY", avisos[-1]["detail"])
        self.assertEqual(self.cliente.get("/api/conversas").json(), [])

    def test_validacao_acontece_antes_da_resposta(self):
        with GeminiFalso():
            self.assertEqual(self.pedir(mensagem="  ")[0].status_code, 422)
            self.assertEqual(self.pedir(conversa_id="de-outra-conta")[0].status_code, 404)
        app.dependency_overrides.clear()
        self.assertEqual(self.pedir()[0].status_code, 401)


if __name__ == "__main__":
    unittest.main()
