# Reverse proxy con ruteo dinámico (Actividad 3.3)

Traefik v3 reparte el tráfico de la **API** entre la API local (Floci, puerto 8000
del host) y los nodos de AWS que crea el controller. El web se queda local.
Los nodos se agregan y quitan **sin reiniciar Traefik y sin cortar peticiones**.

```
navegador / Locust ──► Traefik :8088
                          ├─ sin nodos:  API Floci (host.docker.internal:8000)
                          └─ con nodos:  API Floci + nodos AWS (round-robin, health check /health)
Prometheus ──────────► Traefik :8082/metrics
Dashboard ───────────► http://127.0.0.1:8089/dashboard/
```

## Archivos

| Archivo | Para qué |
|---|---|
| `traefik.yml` | Config estática: entrypoints `web` (:8088) y `metrics` (:8082), file provider, dashboard |
| `dynamic/local.yml` | Router y servicio de la API local. El controller no lo toca |
| `dynamic/aws-nodes.yml` | **Lo genera `proxy_nodes.py`** (está en `.gitignore`). Pool: API local + nodos AWS |
| `proxy_nodes.py` | `add_node(ip)` / `remove_node(ip)` para el controller; también es CLI |
| `docker-compose.yml` | Traefik solo (lo que corre junto a Floci) |
| `docker-compose.test.yml` | Prueba local: Postgres, Redis, `api-local`, `api-node` (nodo simulado) y web |
| `test_dynamic.py` | Prueba automática: agrega y quita un nodo con tráfico corriendo |

Cómo funciona: `local.yml` tiene un router de prioridad 1 que manda todo a la API
local. Cuando hay nodos, `aws-nodes.yml` agrega un router con la misma regla y
prioridad 100 que apunta a un pool con la API local **más** los nodos. Si no hay
nodos, `aws-nodes.yml` solo tiene comentarios (o no existe), y Traefik sigue
funcionando con `local.yml`. Ojo: un `http: {}` vacío **no** sirve, porque Traefik
lo rechaza y se queda con la config anterior.

## Puertos

| Host | Qué |
|---|---|
| 8088 | API detrás del proxy. **El web (`API_URL`) y Locust deben apuntar aquí** |
| 8082 | `/metrics` de Prometheus |
| 127.0.0.1:8089 | Dashboard y API de Traefik (solo local) |

El 8000 sigue siendo la API de Floci: si el navegador o Locust lo usan directo,
el tráfico no pasa por el proxy y nunca llega a AWS.

## Arrancar (máquina de Emilio, con Floci arriba)

```bat
docker compose -f infra/proxy/docker-compose.yml up -d
curl http://localhost:8088/health
```

Traefik llega a la API de Floci por `host.docker.internal:8000`, que Docker
Desktop resuelve solo en Mac y en Windows. (En Linux sin Docker Desktop habría
que agregar `extra_hosts: ["host.docker.internal:host-gateway"]`.)

## Cómo lo usa el controller

```python
import sys, time
sys.path.insert(0, "infra/proxy")
from proxy_nodes import add_node, remove_node, DRAIN_SECONDS

# Subir: la IP es la última línea que imprime `aws_nodes.py launch`
# (si imprime "(sin IP pública)", no llamar a add_node).
# OBLIGATORIO: esperar a que http://<ip>:8000/health dé 200 ANTES de add_node.
add_node(ip)

# Bajar, SIEMPRE en este orden:
remove_node(ip)            # 1. Traefik deja de mandarle peticiones nuevas
time.sleep(DRAIN_SECONDS)  # 2. 30 s para que terminen las que estaban en curso
# 3. recién ahora: python infra/aws/aws_nodes.py terminate <instance_id>
```

- `add_node` y `remove_node` reescriben `dynamic/aws-nodes.yml` de forma atómica
  (temporal `.tmp` + `os.replace`), así que Traefik nunca lee un archivo a medias.
  Traefik ignora los `.tmp` porque solo carga `.yml`, `.yaml` y `.toml`.
- **Traefik trata a un servidor recién agregado como sano hasta su primer
  health check** (~5 s). Si el nodo todavía no está listo, en ese hueco le
  llegan peticiones que fallan con 502: en la prueba local fueron ~150 de 4 hilos
  en 5.6 s. Por eso el controller debe esperar a que `/health` dé 200 antes de
  llamar a `add_node`. Después, el health check (cada 5 s) saca solo a un nodo
  que deje de responder y lo vuelve a meter cuando se recupera.
- Las peticiones que ya estaban en curso cuando se quita un nodo terminan
  normalmente: por eso se espera `DRAIN_SECONDS` antes de terminar la instancia.
- Solo un proceso (el controller) debe escribir el archivo.
- `terminate` recibe el instance_id, no la IP: el controller debe guardar la
  relación IP ↔ instance_id (`aws_nodes.project_instances()` tiene ambos).
- Se monta la **carpeta** `dynamic/`, no el archivo: `os.replace` cambia el
  inodo y un bind mount de un solo archivo se quedaría con la versión vieja.

## Probar en local (Mac)

```bash
cd infra/proxy
docker compose -f docker-compose.yml -f docker-compose.test.yml up -d --build
curl -i http://localhost:8088/health           # 200
python3 test_dynamic.py                        # agrega y quita api-node con tráfico
docker compose -f docker-compose.yml -f docker-compose.test.yml down -v
```

`test_dynamic.py` manda tráfico continuo a `/menu` (4 hilos) y:

1. Con `api-node` ya sano, lo agrega con `add_node`: Traefik lo detecta y le reparte peticiones.
2. `remove_node`: sale del pool; tras el drenado (30 s) ya no recibe nada y se detiene ("terminar instancia").
3. Informativo: agrega `api-node` detenido (como un nodo que aún no arranca), mide cuánto
   tarda Traefik en marcarlo DOWN y cuántas peticiones fallan en ese hueco; luego lo
   arranca y comprueba que el health check lo da de alta solo.
4. Pasa si Traefik no se reinició (`StartedAt` y `RestartCount`), el nodo recibió
   tráfico solo mientras estuvo en el pool y no falló ninguna petición en los pasos 1–2.

El stack de prueba ocupa los puertos 8000, 8088, 8082, 8089 y 3000. El frontend
en http://localhost:3000 apunta al proxy (8088).

## Comprobar en Windows (máquina de Emilio)

El file provider depende de que Docker Desktop avise de los cambios en archivos
montados desde Windows, y eso **no siempre pasa**. Para comprobarlo:

1. Con Traefik arriba: `python infra\proxy\proxy_nodes.py add 203.0.113.10`
   (IP de documentación, no existe). Hazlo sin tráfico real: durante los
   primeros ~8 s algunas peticiones pueden ir a ese nodo y fallar con 504.
2. En 2–3 s, `curl http://127.0.0.1:8089/api/http/services` debe mostrar
   `api-pool@file` con `http://203.0.113.10:8000`.
3. `python infra\proxy\proxy_nodes.py remove 203.0.113.10` → `api-pool@file` desaparece.
4. `docker inspect -f "{{.State.StartedAt}}" ccu4-proxy-traefik-1` no cambia.

Si en el paso 2 no aparece después de ~10 s, el file provider no ve los cambios.
Primero prueba con el repo dentro del filesystem de WSL2 (`\\wsl$\...`). Si
tampoco funciona, usa el plan B.

## Plan B: HTTP provider (si el file provider no detecta cambios en Windows)

No está implementado ni probado. En este modo, Traefik **pregunta** la config
cada pocos segundos en lugar de esperar un aviso del sistema de archivos:

1. En `traefik.yml`, agregar junto al file provider:
   ```yaml
   providers:
     http:
       endpoint: "http://host.docker.internal:8090/aws-nodes"
       pollInterval: "5s"
   ```
2. En el host de Windows, un servidor mínimo (librería estándar, `http.server`)
   que en cada GET responda el contenido actual de `aws-nodes.yml`, es decir,
   `proxy_nodes._render(proxy_nodes.list_nodes())`. El HTTP provider acepta la
   misma config que el file provider en YAML o JSON. El controller sigue
   llamando a `add_node` y `remove_node` igual. El archivo se lee en Windows,
   sin pasar por el montaje de Docker.
3. `local.yml` se queda en el file provider: solo se lee al arrancar, y eso sí funciona.
4. Los nombres pasan a `api-pool@http`: hay que ajustar la URL en `test_dynamic.py`
   y en el paso 2 de la comprobación de arriba.

El cambio cuesta hasta 5 s de retraso (el `pollInterval`).

## Métricas

Traefik expone `/metrics` en el 8082 (`traefik_service_requests_total`,
`traefik_service_server_up`, …). Para que Prometheus lo lea,
`infra/monitoring/prometheus/targets.d/reverse-proxy.json` (archivo de Johana) debe contener:

```json
[{"targets": ["host.docker.internal:8082"], "labels": {"componente": "reverse-proxy"}}]
```
