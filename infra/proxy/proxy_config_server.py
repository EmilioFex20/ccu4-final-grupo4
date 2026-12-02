"""
Plan B del ruteo dinámico (HTTP provider de Traefik).

En Windows, Docker Desktop no avisa a los contenedores cuando cambia un archivo
montado desde el host, así que el file provider de Traefik no ve los cambios
que hace proxy_nodes.py. Con este servidor, Traefik pregunta la configuración
cada pocos segundos (providers.http en traefik.yml) en lugar de esperar el aviso.

La lista de nodos sigue siendo la que escriben add_node() y remove_node() en
dynamic/aws-nodes.yml: este servidor solo la lee y la entrega como JSON.

Uso (en la máquina de Emilio, en una terminal aparte, mientras dure la demo):
    python infra/proxy/proxy_config_server.py
Prueba:
    curl http://localhost:8090/aws-nodes
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import proxy_nodes  # noqa: E402

PORT = int(os.getenv("PROXY_CONFIG_PORT", "8090"))
# Prioridad mayor que la del pool del file provider (100) y la del router local (1).
# Si Traefik se reinicia y vuelve a leer aws-nodes.yml del disco, gana este router.
PRIORITY = 200


def build_config() -> dict:
    """Pool = API local + nodos de AWS. Siempre es una configuración válida,
    aunque no haya nodos (en ese caso el pool solo tiene la API local)."""
    servers = [{"url": proxy_nodes.LOCAL_API_URL}] + [
        {"url": f"http://{n}:{proxy_nodes.NODE_PORT}"} for n in proxy_nodes.list_nodes()
    ]
    return {
        "http": {
            "routers": {
                "api-pool-http": {
                    "rule": "PathPrefix(`/`)",
                    "entryPoints": ["web"],
                    "priority": PRIORITY,
                    "service": "api-pool-http",
                }
            },
            "services": {
                "api-pool-http": {
                    "loadBalancer": {
                        "healthCheck": {"path": "/health", "interval": "5s", "timeout": "3s"},
                        "servers": servers,
                    }
                }
            },
        }
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.rstrip("/") != "/aws-nodes":
            self.send_error(404)
            return
        body = json.dumps(build_config()).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):  # Traefik pregunta cada 5 s: sin ruido en la consola
        pass


if __name__ == "__main__":
    print(f"Sirviendo la config de nodos en http://0.0.0.0:{PORT}/aws-nodes "
          f"(nodos actuales: {proxy_nodes.list_nodes()})", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()