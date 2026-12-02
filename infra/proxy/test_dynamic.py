"""
Prueba del ruteo dinámico: agrega y quita un nodo con proxy_nodes.py mientras
hay tráfico continuo, y comprueba que Traefik lo detecta sin reiniciarse y sin
respuestas fallidas. Al final mide (sin hacer fallar la prueba) cuántas
peticiones fallan si se agrega un nodo que todavía no está listo.

Requiere el stack de prueba arriba (desde infra/proxy):
    docker compose -f docker-compose.yml -f docker-compose.test.yml up -d --build
    python test_dynamic.py
"""

import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import proxy_nodes  # noqa: E402

PROXY = os.getenv("PROXY_URL", "http://localhost:8088")
TRAEFIK_API = os.getenv("TRAEFIK_API", "http://127.0.0.1:8089/api")
NODE = "api-node"                                   # contenedor que simula el nodo de AWS
NODE_URL = f"http://{NODE}:{proxy_nodes.NODE_PORT}"
DRAIN = int(os.getenv("DRAIN_SECONDS", proxy_nodes.DRAIN_SECONDS))
COMPOSE = ["docker", "compose", "-f", "docker-compose.yml", "-f", "docker-compose.test.yml"]
phase = "inicio"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def sh(*args):
    return subprocess.run(args, cwd=HERE, check=True, capture_output=True, text=True).stdout.strip()


def traefik_state():
    cid = sh(*COMPOSE, "ps", "-q", "traefik")
    return sh("docker", "inspect", "-f", "StartedAt={{.State.StartedAt}} RestartCount={{.RestartCount}}", cid)


def node_status():
    """None si el nodo no está en el pool de Traefik; si está, 'UP' o 'DOWN'."""
    try:
        with urllib.request.urlopen(f"{TRAEFIK_API}/http/services/api-pool@file", timeout=3) as r:
            svc = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    urls = [s["url"] for s in svc.get("loadBalancer", {}).get("servers", [])]
    if NODE_URL not in urls:
        return None
    return svc.get("serverStatus", {}).get(NODE_URL, "SIN-ESTADO")


def node_hits():
    """Peticiones a /menu que llegaron al nodo, según los logs de uvicorn."""
    cid = sh(*COMPOSE, "ps", "-aq", NODE)
    out = subprocess.run(["docker", "logs", cid], capture_output=True, text=True)
    return (out.stdout + out.stderr).count('"GET /menu ')


def wait_for(desc, cond, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            log(f"OK: {desc}")
            return
        time.sleep(0.5)
    raise SystemExit(f"FALLÓ: {desc} (esperé {timeout} s)")


class Load(threading.Thread):
    """Pide /menu al proxy sin parar; guarda cada respuesta que no sea 2xx."""

    def __init__(self):
        super().__init__(daemon=True)
        self.ok, self.failed, self.stop = 0, [], threading.Event()

    def run(self):
        while not self.stop.is_set():
            try:
                with urllib.request.urlopen(f"{PROXY}/menu", timeout=5):
                    self.ok += 1
            except Exception as e:  # HTTPError (no 2xx) o error de conexión
                self.failed.append(f"{time.strftime('%H:%M:%S')} [{phase}] {e}")
            time.sleep(0.05)


def main():
    global phase
    before = traefik_state()
    log(f"Traefik antes: {before}")

    for ip in proxy_nodes.list_nodes():
        proxy_nodes.remove_node(ip)
    wait_for("pool de AWS vacío", lambda: node_status() is None)

    sh(*COMPOSE, "start", NODE)
    wait_for("api-node responde /health (como lo comprobaría el controller)",
             lambda: "healthy" in sh("docker", "inspect", "-f", "{{.State.Health.Status}}",
                                     sh(*COMPOSE, "ps", "-q", NODE)), timeout=60)

    loads = [Load() for _ in range(4)]
    for t in loads:
        t.start()
    log("Tráfico continuo hacia el proxy (4 hilos)")
    time.sleep(3)

    # 1) Flujo recomendado: el nodo ya está sano cuando se llama a add_node.
    phase = "agregar-nodo"
    proxy_nodes.add_node(NODE)
    wait_for("Traefik detectó el nodo nuevo (UP)", lambda: node_status() == "UP")
    h0 = node_hits(); time.sleep(5); h1 = node_hits()
    log(f"El nodo recibió {h1 - h0} peticiones en 5 s")
    got_traffic = h1 > h0

    # 2) Quitar el nodo, drenar y "terminar la instancia".
    phase = "quitar-nodo"
    proxy_nodes.remove_node(NODE)
    wait_for("Traefik quitó el nodo del pool", lambda: node_status() is None)
    log(f"Drenado: espero {DRAIN} s antes de 'terminar' el nodo")
    time.sleep(DRAIN)
    h0 = node_hits(); time.sleep(5); h1 = node_hits()
    no_traffic_after = h1 == h0
    log(f"Peticiones al nodo después de quitarlo: {h1 - h0}")
    sh(*COMPOSE, "stop", NODE)  # equivale a terminar la instancia
    time.sleep(3)

    # 3) Informativo: agregar un nodo que todavía NO está listo (nadie escucha).
    #    Traefik lo trata como UP hasta su primer health check; se mide ese hueco.
    phase = "nodo-no-listo"
    t0 = time.time()
    proxy_nodes.add_node(NODE)
    wait_for("el health check marca DOWN el nodo que no está listo", lambda: node_status() == "DOWN")
    window = time.time() - t0
    time.sleep(6)  # un ciclo más con el nodo caído: ya no debe fallar nada
    phase = "nodo-arranca"
    sh(*COMPOSE, "start", NODE)
    wait_for("el nodo arranca y el health check lo da de alta solo (UP)",
             lambda: node_status() == "UP", timeout=60)
    time.sleep(3)
    phase = "limpieza"
    proxy_nodes.remove_node(NODE)
    wait_for("pool de AWS vacío otra vez", lambda: node_status() is None)
    time.sleep(2)

    for t in loads:
        t.stop.set()
    for t in loads:
        t.join()
    after = traefik_state()

    ok = sum(t.ok for t in loads)
    failed = [f for t in loads for f in t.failed]
    not_ready = [f for f in failed if "[nodo-no-listo]" in f]
    real = [f for f in failed if f not in not_ready]
    log(f"Traefik después: {after}")
    log(f"Peticiones OK: {ok}  fallidas: {len(failed)} "
        f"({len(not_ready)} en la fase informativa 'nodo-no-listo')")
    for f in failed[:20]:
        log(f"  {f}")
    log(f"Hueco hasta que Traefik marcó DOWN el nodo no listo: {window:.1f} s")

    checks = {
        "Traefik no se reinició": before == after,
        "el nodo recibió tráfico mientras estuvo UP": got_traffic,
        "el nodo no recibió tráfico después de quitarlo": no_traffic_after,
        "0 peticiones fallidas al agregar/quitar con el flujo recomendado": not real,
    }
    for name, passed in checks.items():
        log(f"{'PASA ' if passed else 'FALLA'} {name}")
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
