import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import rag


def criar_pdf(*paginas):
    """PDF mínimo, com um texto por página, montado sem biblioteca extra."""
    total = len(paginas)
    filhos = " ".join(f"{4 + 2 * i} 0 R" for i in range(total))
    objetos = ["<</Type/Catalog/Pages 2 0 R>>", f"<</Type/Pages/Kids[{filhos}]/Count {total}>>",
               "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    for i, texto in enumerate(paginas):
        conteudo = f"BT /F1 12 Tf 50 700 Td ({texto}) Tj ET"
        objetos += [f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents {5 + 2 * i} 0 R"
                    "/Resources<</Font<</F1 3 0 R>>>>>>",
                    f"<</Length {len(conteudo)}>>stream\n{conteudo}\nendstream"]
    saida, posicoes = b"%PDF-1.4\n", []
    for numero, objeto in enumerate(objetos, 1):
        posicoes.append(len(saida))
        saida += f"{numero} 0 obj\n{objeto}\nendobj\n".encode()
    inicio = len(saida)
    saida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    saida += b"".join(f"{p:010d} 00000 n \n".encode() for p in posicoes)
    return saida + f"trailer<</Size {len(objetos) + 1}/Root 1 0 R>>\nstartxref\n{inicio}\n%%EOF".encode()


class BuscaDocumentos(unittest.TestCase):
    def test_fontes_atualizacao_e_ausencia(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            arquivo = raiz / "regras.md"
            arquivo.write_text("Missão diária concede 300 XP.", encoding="utf-8")
            (raiz / ".segredo.txt").write_text("senha confidencial")
            (raiz / "atalho.txt").symlink_to(arquivo)
            with patch.object(rag, "PASTA_DOCUMENTOS", raiz):
                resposta = rag.buscar_documentos("missao diaria")
                self.assertEqual(len(resposta["resultados"]), 1)
                self.assertEqual(resposta["resultados"][0]["fonte"], "regras.md")
                self.assertEqual(resposta["resultados"][0]["linha_inicio"], 1)
                self.assertFalse(rag.buscar_documentos("astronomia")["resultados"])
                self.assertFalse(rag.buscar_documentos("senha")["resultados"])
                arquivo.write_text("Missão diária concede 500 XP.", encoding="utf-8")
                self.assertIn("500", rag.buscar_documentos("missao")["resultados"][0]["texto"])
                self.assertFalse(rag.buscar_documentos("missao", 99)["resultados"])

    def test_trechos_limitados(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            (raiz / "grande.txt").write_text("missao " * 1000)
            with patch.object(rag, "PASTA_DOCUMENTOS", raiz):
                self.assertTrue(all(len(t["texto"]) <= 1800 for t in rag.indexar_documentos()))

    def test_pdf_cita_a_pagina_e_ignora_arquivo_com_defeito(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            (raiz / "manual.pdf").write_bytes(criar_pdf("Garantia de fabrica: 12 meses", "Troca em 90 dias"))
            (raiz / "quebrado.pdf").write_bytes(b"isto nao e um pdf")
            with patch.object(rag, "PASTA_DOCUMENTOS", raiz):
                achado = rag.buscar_documentos("prazo de troca")["resultados"]
                self.assertEqual([(t["fonte"], t["pagina"]) for t in achado], [("manual.pdf", 2)])
                self.assertIn("90 dias", achado[0]["texto"])
                (raiz / "manual.pdf").write_bytes(criar_pdf("Troca em 120 dias"))
                self.assertIn("120", rag.buscar_documentos("troca")["resultados"][0]["texto"])


if __name__ == "__main__":
    unittest.main()
