"""Busca por significado com o SDK real e um servidor local no lugar do Gemini."""
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import rag
import semantica

SENTIDOS = [("devolver", "arrependimento", "dinheiro de volta"), ("garantia", "defeito"), ("frete", "entrega")]


def vetor(texto):
    texto = texto.lower()
    return [float(any(p in texto for p in grupo)) for grupo in SENTIDOS] + [0.1] + [0.0] * (semantica.DIMENSOES - 4)


class VetoresFalsos(unittest.TestCase):
    def setUp(self):
        teste = self
        self.recebidos, self.codigo = [], 200

        class Atendente(BaseHTTPRequestHandler):
            def do_POST(self):
                pedido = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                textos = ["".join(p["text"] for p in r["content"]["parts"]) for r in pedido["requests"]]
                teste.recebidos.append(textos)
                corpo = json.dumps({"embeddings": [{"values": vetor(t)} for t in textos]} if teste.codigo == 200
                                   else {"error": {"code": teste.codigo, "message": "x"}}).encode()
                self.send_response(teste.codigo)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

            def log_message(self, *_):
                pass

        servidor = ThreadingHTTPServer(("127.0.0.1", 0), Atendente)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        self.addCleanup(servidor.server_close)
        self.addCleanup(servidor.shutdown)
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.docs = Path(pasta.name) / "docs"
        self.docs.mkdir()
        for alvo in (patch.dict(os.environ, {"GEMINI_API_KEY": "teste",
                                             "GOOGLE_GEMINI_BASE_URL": f"http://127.0.0.1:{servidor.server_port}"}),
                     patch.object(rag, "PASTA_DOCUMENTOS", self.docs), patch.object(rag, "BUSCA_SEMANTICA", True),
                     patch.object(semantica, "BANCO", Path(pasta.name) / ".data" / "vetores.db")):
            alvo.start()
            self.addCleanup(alvo.stop)
        (self.docs / "troca.md").write_text("Arrependimento: prazo de sete dias.", encoding="utf-8")
        (self.docs / "garantia.md").write_text("Defeito: noventa dias.", encoding="utf-8")

    def test_acha_pelo_sentido_e_envia_cada_trecho_uma_vez(self):
        achado = rag.buscar_documentos("posso devolver?")
        self.assertEqual(achado["resultados"][0]["fonte"], "troca.md")
        self.assertEqual(achado["metodo"], "BM25 + significado")
        self.assertEqual([len(r) for r in self.recebidos], [2, 1])
        self.assertTrue(self.recebidos[0][0].startswith("title: garantia.md | text: "))
        self.assertEqual(self.recebidos[1], ["task: search result | query: posso devolver?"])
        (self.docs / "garantia.md").write_text("Defeito: cem dias.", encoding="utf-8")
        rag.buscar_documentos("devolver")
        self.assertEqual([len(r) for r in self.recebidos[2:]], [1, 1])

    def test_falha_do_gemini_mantem_a_busca_por_palavras(self):
        self.codigo = 403
        achado = rag.buscar_documentos("prazo de arrependimento")
        self.assertEqual([r["fonte"] for r in achado["resultados"]], ["troca.md"])
        self.assertIn("indisponível", achado["metodo"])
        self.assertNotIn("similaridade", achado["resultados"][0])

    def test_desligada_nao_envia_documentos(self):
        with patch.object(rag, "BUSCA_SEMANTICA", False):
            self.assertFalse(rag.buscar_documentos("posso devolver?")["resultados"])
        self.assertEqual(self.recebidos, [])


if __name__ == "__main__":
    unittest.main()
