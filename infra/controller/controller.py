"""
Controller de auto-escalado ("The Brain", Actividad 3.2).

Cada INTERVAL segundos:
  1. Lee la telemetría del reverse proxy (Traefik, /metrics) y calcula las
     peticiones por segundo que entran al sistema.
  2. Scale-out: si las peticiones/s superan SCALE_OUT_RPS durante SUSTAIN
     lecturas seguidas, crea un nodo en AWS (aws_nodes.launch), espera a que su
     /health dé 200 y lo agrega al proxy (proxy_nodes.add_node).
  3. Scale-in: si bajan de SCALE_IN_RPS durante SUSTAIN lecturas seguidas,
     saca el nodo más reciente del proxy, espera el drenado y lo termina.
  4. Después de cualquier acción espera COOLDOWN segundos antes de decidir otra,
     para no crear y destruir nodos en ciclo (flapping).

Uso (desde la raíz del repo, con las variables de AWS y Tailscale definidas):
    python infra/controller/controller.py
    python infra/controller/controller.py --scale-out 30 --scale-in 10 --max-nodes 2

Ctrl+C detiene el controller y termina los nodos que haya creado
(usa --keep-nodes para dejarlos vivos).

Eventos: cada decisión se escribe con hora UTC en la consola y en
infra/controller/events.csv, para cruzarla con las gráficas de Locust.
Métricas propias para Prometheus en http://localhost:9103/metrics.
"""

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "infra" / "aws"))
sys.path.insert(0, str(ROOT / "infra" / "proxy"))
import aws_nodes  # noqa: E402
import proxy_nodes  # noqa: E402

HERE = Path(__file__).resolve().parent
STATE_FILE = HERE / "state.json"
EVENTS_FILE = HERE / "events.csv"
_METRIC = re.compile(r'^traefik_entrypoint_requests_total\{([^}]*)\}\s+([0-9.eE+-]+)$')

# Estado compartido con el endpoint /metrics
stats = {"rps": 0.0, "nodes": 0, "scale_out_total": 0, "scale_in_total": 0, "last_action": 0.0}


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def event(kind: str, detail: str = "", rps: float | None = None) -> None:
    """Registra una decisión en la consola y en events.csv."""
    ts = now_utc()
    rps_txt = f"{rps:.1f}" if rps is not None else ""
    print(f"[{ts} UTC] {kind:<12} rps={rps_txt:<6} {detail}", flush=True)
    new = not EVENTS_FILE.exists()
    with EVENTS_FILE.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["utc", "event", "rps", "nodes", "detail"])
        w.writerow([ts, kind, rps_txt, stats["nodes"], detail])


# --- Telemetría ----------------------------------------------------------------

def read_requests_total(metrics_url: str, entrypoint: str) -> float:
    """Suma traefik_entrypoint_requests_total del entrypoint de la API."""
    with urllib.request.urlopen(metrics_url, timeout=5) as r:
        text = r.read().decode("utf-8")
    total = 0.0
    for line in text.splitlines():
        m = _METRIC.match(line)
        if m and f'entrypoint="{entrypoint}"' in m.group(1):
            total += float(m.group(2))
    return total


class RateMeter:
    """Convierte el contador acumulado de Traefik en peticiones por segundo."""

    def __init__(self, metrics_url: str, entrypoint: str):
        self.url, self.entrypoint = metrics_url, entrypoint
        self.prev: tuple[float, float] | None = None

    def sample(self) -> float | None:
        value, t = read_requests_total(self.url, self.entrypoint), time.monotonic()
        prev, self.prev = self.prev, (value, t)
        if prev is None or value < prev[0]:      # primera lectura o Traefik reiniciado
            return None
        return (value - prev[0]) / max(t - prev[1], 1e-6)


# --- Estado de los nodos (IP ↔ instance_id) --------------------------------------

def load_state() -> list[dict]:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_state(nodes: list[dict]) -> None:
    STATE_FILE.write_text(json.dumps(nodes, indent=2), encoding="utf-8")
    stats["nodes"] = len(nodes)


# --- Acciones ------------------------------------------------------------------

def tailnet_ip(name: str, timeout: int) -> str | None:
    """Espera a que el nodo aparezca en Tailscale y regresa su IP 100.x."""
    exe = shutil.which("tailscale")
    if not exe:
        raise RuntimeError("No se encontró el comando 'tailscale' en esta máquina")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = subprocess.run([exe, "ip", "-4", name], capture_output=True, text=True)
        ip = r.stdout.strip().splitlines()[0] if r.returncode == 0 and r.stdout.strip() else ""
        if ip.startswith("100."):
            return ip
        time.sleep(5)
    return None


def wait_healthy(ip: str, timeout: int) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"http://{ip}:{proxy_nodes.NODE_PORT}/health", timeout=4) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(5)
    return False


def scale_out(args, rps: float) -> None:
    event("SCALE_OUT", f"umbral {args.scale_out} rps superado; creando nodo en AWS", rps)
    node = aws_nodes.launch()
    nodes = load_state()
    nodes.append({**node, "ip": None, "in_proxy": False})
    save_state(nodes)
    event("LAUNCHED", f"{node['instance_id']} {node['name']} ip_publica={node['public_ip']}", rps)

    ip = tailnet_ip(node["name"], args.boot_timeout) if node["hybrid"] else node["public_ip"]
    if not ip or not wait_healthy(ip, args.boot_timeout):
        event("FAILED", f"{node['instance_id']} no quedó sano en {args.boot_timeout}s; se termina", rps)
        aws_nodes.terminate(node["instance_id"])
        save_state([n for n in load_state() if n["instance_id"] != node["instance_id"]])
        stats["nodes"] = len(load_state())
        return

    proxy_nodes.add_node(ip)
    nodes = load_state()
    for n in nodes:
        if n["instance_id"] == node["instance_id"]:
            n.update(ip=ip, in_proxy=True)
    save_state(nodes)
    stats["scale_out_total"] += 1
    event("ADDED", f"{node['instance_id']} agregado al proxy como {ip}", rps)


def scale_in(args, rps: float | None, reason: str) -> None:
    nodes = load_state()
    if not nodes:
        return
    node = nodes[-1]                                   # el más reciente primero
    event("SCALE_IN", f"{reason}; drenando {node['instance_id']}", rps)
    if node.get("in_proxy") and node.get("ip"):
        proxy_nodes.remove_node(node["ip"])
        event("DRAINING", f"{node['ip']} fuera del proxy; esperando {proxy_nodes.DRAIN_SECONDS}s", rps)
        time.sleep(proxy_nodes.DRAIN_SECONDS)
    aws_nodes.terminate(node["instance_id"])
    save_state(nodes[:-1])
    stats["scale_in_total"] += 1
    event("TERMINATED", f"{node['instance_id']} terminado", rps)


# --- Métricas propias para Prometheus ------------------------------------------

class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404)
            return
        body = (
            "# TYPE ccu4_controller_rps gauge\n"
            f"ccu4_controller_rps {stats['rps']:.3f}\n"
            "# TYPE ccu4_controller_aws_nodes gauge\n"
            f"ccu4_controller_aws_nodes {stats['nodes']}\n"
            "# TYPE ccu4_controller_scale_out_total counter\n"
            f"ccu4_controller_scale_out_total {stats['scale_out_total']}\n"
            "# TYPE ccu4_controller_scale_in_total counter\n"
            f"ccu4_controller_scale_in_total {stats['scale_in_total']}\n"
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):  # sin ruido en la consola
        pass


# --- Ciclo principal -----------------------------------------------------------

def main() -> None:
    p = argparse.ArgumentParser(description="Controller de auto-escalado híbrido Floci → AWS")
    p.add_argument("--metrics-url", default=os.getenv("TRAEFIK_METRICS_URL", "http://localhost:8082/metrics"))
    p.add_argument("--entrypoint", default="web")
    p.add_argument("--interval", type=int, default=10, help="segundos entre lecturas")
    p.add_argument("--scale-out", type=float, default=30, help="rps para crear un nodo")
    p.add_argument("--scale-in", type=float, default=10, help="rps para quitar un nodo")
    p.add_argument("--sustain", type=int, default=3, help="lecturas seguidas que deben cumplir el umbral")
    p.add_argument("--cooldown", type=int, default=120, help="segundos de espera tras cada acción")
    p.add_argument("--max-nodes", type=int, default=2)
    p.add_argument("--boot-timeout", type=int, default=300, help="segundos máximos para que un nodo quede sano")
    p.add_argument("--metrics-port", type=int, default=9103)
    p.add_argument("--keep-nodes", action="store_true", help="no terminar los nodos al salir")
    args = p.parse_args()
    if args.scale_in >= args.scale_out:
        sys.exit("--scale-in debe ser menor que --scale-out (si no, el sistema oscila)")

    server = ThreadingHTTPServer(("0.0.0.0", args.metrics_port), MetricsHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    meter = RateMeter(args.metrics_url, args.entrypoint)
    stats["nodes"] = len(load_state())
    above = below = 0
    event("START", f"out>{args.scale_out} in<{args.scale_in} sustain={args.sustain} "
                   f"cooldown={args.cooldown}s max={args.max_nodes} nodos_previos={stats['nodes']}")
    try:
        while True:
            try:
                rps = meter.sample()
            except Exception as e:
                event("METRICS_ERR", str(e))
                time.sleep(args.interval)
                continue
            if rps is None:
                time.sleep(args.interval)
                continue

            stats["rps"] = rps
            above = above + 1 if rps > args.scale_out else 0
            below = below + 1 if rps < args.scale_in else 0
            nodes = stats["nodes"]
            cooling = time.monotonic() - stats["last_action"] < args.cooldown
            print(f"[{now_utc()} UTC] rps={rps:6.1f} nodos={nodes} arriba={above} abajo={below}"
                  f"{' (cooldown)' if cooling else ''}", flush=True)

            if not cooling and above >= args.sustain and nodes < args.max_nodes:
                scale_out(args, rps)
                stats["last_action"], above, below = time.monotonic(), 0, 0
            elif not cooling and below >= args.sustain and nodes > 0:
                scale_in(args, rps, f"debajo de {args.scale_in} rps")
                stats["last_action"], above, below = time.monotonic(), 0, 0

            time.sleep(args.interval)
    except KeyboardInterrupt:
        if args.keep_nodes:
            event("STOP", "Ctrl+C; los nodos siguen vivos (--keep-nodes)")
        else:
            event("STOP", "Ctrl+C; terminando los nodos creados")
            while load_state():
                scale_in(args, None, "apagado del controller")
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()