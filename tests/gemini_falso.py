"""Servidor local que imita a API Gemini, para testar com o SDK real, sem chave ou cota."""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch


def texto(valor):
    return {"text": valor}


def ferramenta(nome, **argumentos):
    return {"functionCall": {"name": nome, "args": argumentos}}


class GeminiFalso:
    """Cada item de `respostas` atende um pedido: um código de erro ou uma lista de partes."""

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.pedidos = []

    def __enter__(self):
        falso = self

        class Atendente(BaseHTTPRequestHandler):
            def do_POST(self):
                falso.pedidos.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                resposta = falso.respostas.pop(0)
                if isinstance(resposta, int):
                    corpo = json.dumps({"error": {"code": resposta, "message": "falha", "status": "X"}}).encode()
                    self.send_response(resposta)
                    self.send_header("Content-Type", "application/json")
                else:
                    pedacos = [{"candidates": [{"content": {"role": "model", "parts": [p]}}]} for p in resposta]
                    # Como na API real, o último pedaço pode trazer só o motivo do fim, sem conteúdo.
                    pedacos.append({"candidates": [{"finishReason": "STOP"}]})
                    corpo = "".join(f"data: {json.dumps(p)}\r\n\r\n" for p in pedacos).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

            def log_message(self, *_):
                pass

        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Atendente)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.ambiente = patch.dict(os.environ, {
            "GEMINI_API_KEY": "teste",
            "GOOGLE_GEMINI_BASE_URL": f"http://127.0.0.1:{self.servidor.server_port}",
        })
        self.ambiente.start()
        return self

    def __exit__(self, *_):
        self.ambiente.stop()
        self.servidor.shutdown()
        self.servidor.server_close()
