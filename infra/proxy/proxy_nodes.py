"""
Nodos de AWS en el reverse proxy (Actividad 3.3).

El controller importa add_node(ip) y remove_node(ip). Cada llamada reescribe
dynamic/aws-nodes.yml de forma atómica (temporal + os.replace) y Traefik lo
detecta solo, sin reiniciarse.

Orden para quitar un nodo sin cortar peticiones:
    remove_node(ip)            # Traefik deja de mandarle peticiones nuevas
    time.sleep(DRAIN_SECONDS)  # terminan las que estaban en curso
    # recién aquí: terminar la instancia (aws_nodes.py terminate <instance_id>)

Uso manual:
    python proxy_nodes.py add 3.15.1.2
    python proxy_nodes.py remove 3.15.1.2
    python proxy_nodes.py list
"""

import ipaddress
import os
import re
import sys
import tempfile
import threading
from pathlib import Path

DYNAMIC_DIR = Path(os.getenv("PROXY_DYNAMIC_DIR", Path(__file__).resolve().parent / "dynamic"))
NODES_FILE = DYNAMIC_DIR / "aws-nodes.yml"
# Debe ser la misma URL que dynamic/local.yml: la API local también entra al pool.
LOCAL_API_URL = os.getenv("PROXY_LOCAL_API_URL", "http://host.docker.internal:8000")
NODE_PORT = 8000        # puerto de la API en los nodos (aws_nodes.APP_PORT)
DRAIN_SECONDS = 30      # espera entre remove_node() y terminar la instancia

_HOSTNAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$")
_NODE_LINE = re.compile(r'url: "http://([^":]+):\d+"\s+# aws-node')
_lock = threading.Lock()

_HEADER = "# GENERADO por proxy_nodes.py. No editar a mano.\n"

_TEMPLATE = """http:
  routers:
    api-pool:
      rule: "PathPrefix(`/`)"
      entryPoints: [web]
      priority: 100
      service: api-pool
  services:
    api-pool:
      loadBalancer:
        healthCheck:
          path: /health
          interval: 5s
          timeout: 3s
        servers:
          - url: "{local}"  # local
{nodes}
"""


def _check(host: str) -> str:
    """Acepta una IPv4 (nodos de AWS) o un hostname (contenedor de prueba)."""
    host = host.strip()
    try:
        return str(ipaddress.IPv4Address(host))
    except ValueError:
        if _HOSTNAME.match(host):
            return host
    raise ValueError(f"IP o hostname inválido: {host!r}")


def list_nodes() -> list[str]:
    try:
        return _NODE_LINE.findall(NODES_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []


def _render(nodes: list[str]) -> str:
    if not nodes:
        # Solo comentarios: Traefik rechaza "http: {}" ("http cannot be a standalone
        # element") y se queda con la config anterior, sin quitar el último nodo.
        return _HEADER + "# Sin nodos de AWS: todo el tráfico va por local.yml.\n"
    lines = "\n".join(f'          - url: "http://{n}:{NODE_PORT}"  # aws-node' for n in nodes)
    return _HEADER + _TEMPLATE.format(local=LOCAL_API_URL, nodes=lines)


def _write(nodes: list[str]) -> None:
    """Escribe a un temporal en la misma carpeta y lo cambia de nombre (atómico).
    El sufijo .tmp hace que Traefik lo ignore (solo carga .yml/.yaml/.toml)."""
    DYNAMIC_DIR.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=DYNAMIC_DIR, prefix=".aws-nodes-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(_render(nodes))
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o644)
        os.replace(tmp, NODES_FILE)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def add_node(ip: str) -> list[str]:
    """Agrega el nodo al pool. Traefik solo le manda tráfico cuando /health da 200."""
    host = _check(ip)
    with _lock:
        nodes = list_nodes()
        if host not in nodes:
            nodes.append(host)
            _write(nodes)
        return nodes


def remove_node(ip: str) -> list[str]:
    """Quita el nodo del pool. Espera DRAIN_SECONDS antes de terminar la instancia."""
    host = _check(ip)
    with _lock:
        nodes = list_nodes()
        if host in nodes:
            nodes.remove(host)
            _write(nodes)
        return nodes


if __name__ == "__main__":
    cmd, *rest = sys.argv[1:] or ["list"]
    if cmd == "add" and rest:
        print(add_node(rest[0]))
    elif cmd == "remove" and rest:
        print(remove_node(rest[0]))
    elif cmd == "list":
        print(list_nodes())
    else:
        sys.exit("Uso: python proxy_nodes.py add|remove <ip> | list")
