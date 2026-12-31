"""Busca por significado: compara o sentido da pergunta com o dos trechos, usando vetores do Gemini.

Fica desligada até BUSCA_SEMANTICA=1 no .env, porque envia o texto de todos os documentos ao Gemini.
Cada trecho é enviado uma vez só; os vetores ficam em .data/vetores.db.
"""
import hashlib
import math
import sqlite3
from array import array
from contextlib import closing

from google.genai import types

from agente import criar_cliente
from config import MODELO_VETORES, PASTA_PROJETO, obter_chave

BANCO = PASTA_PROJETO / ".data" / "vetores.db"
DIMENSOES = 768
LOTE = 50


def _calcular(cliente, textos):
    # Um Content por texto: textos soltos na mesma lista viram um vetor só neste modelo.
    resposta = cliente.models.embed_content(
        model=MODELO_VETORES,
        contents=[types.Content(role="user", parts=[types.Part.from_text(text=t)]) for t in textos],
        config=types.EmbedContentConfig(output_dimensionality=DIMENSOES),
    )
    vetores = [_normalizar(v.values or []) for v in resposta.embeddings or []]
    if len(vetores) != len(textos) or any(len(v) != DIMENSOES for v in vetores):
        raise ValueError("O modelo de vetores devolveu uma resposta inesperada.")
    return vetores


def _normalizar(valores):
    tamanho = math.sqrt(sum(v * v for v in valores)) or 1.0
    return array("f", (v / tamanho for v in valores))


def _documento(trecho):
    return f"title: {trecho['fonte']} | text: {trecho['texto']}"


def similaridades(pergunta, trechos, cliente=None):
    """Uma nota de -1 a 1 por trecho; quanto maior, mais próximo o sentido."""
    cliente = cliente or criar_cliente(obter_chave())
    textos = [_documento(t) for t in trechos]
    chaves = [hashlib.sha256(f"{MODELO_VETORES}|{DIMENSOES}|{t}".encode()).hexdigest() for t in textos]
    BANCO.parent.mkdir(mode=0o700, exist_ok=True)
    with closing(sqlite3.connect(BANCO, timeout=10)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS vetores(chave TEXT PRIMARY KEY, valores BLOB NOT NULL)")
        prontos = dict(db.execute("SELECT chave, valores FROM vetores"))
        # Trechos apagados ou editados não ficam guardados.
        atuais = set(chaves)
        db.executemany("DELETE FROM vetores WHERE chave=?", [(c,) for c in prontos if c not in atuais])
        db.commit()
        faltam = list({c: t for c, t in zip(chaves, textos) if c not in prontos}.items())
        for i in range(0, len(faltam), LOTE):
            lote = faltam[i:i + LOTE]
            for (chave, _), vetor in zip(lote, _calcular(cliente, [t for _, t in lote])):
                prontos[chave] = vetor.tobytes()
                db.execute("INSERT OR REPLACE INTO vetores VALUES (?,?)", (chave, prontos[chave]))
            db.commit()  # Se parar no meio, a próxima busca continua daqui.
    alvo = _calcular(cliente, [f"task: search result | query: {pergunta}"])[0]
    return [math.sumprod(alvo, array("f", prontos[c])) if hasattr(math, "sumprod")
            else sum(a * b for a, b in zip(alvo, array("f", prontos[c]))) for c in chaves]
