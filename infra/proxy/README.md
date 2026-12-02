# Reverse proxy con ruteo dinámico (Actividad 3.3)

Traefik v3 reparte el tráfico de la **API** entre la API local (Floci, puerto 8000
del host) y los nodos de AWS que crea el controller. El web se queda local.
Los nodos se agregan y quitan **sin reiniciar Traefik y sin cortar peticiones**.

```
navegador / Locust ──► Traefik :8088
                          └─ api-pool-http@http (prioridad 200): API Floci + nodos AWS
                             (round-robin, health check /health; sin nodos, solo la API Floci)
Traefik ── cada 5 s ──► proxy_config_server.py :8090/aws-nodes (lee dynamic/aws-nodes.yml)
Prometheus ──────────► Traefik :8082/metrics
Dashboard ───────────► http://127.0.0.1:8089/dashboard/
```

## Archivos

| Archivo | Para qué |
|---|---|
| `traefik.yml` | Config estática: entrypoints `web` (:8088) y `metrics` (:8082), file provider (`dynamic/`), HTTP provider (`:8090/aws-nodes` cada 5 s), dashboard |
| `dynamic/local.yml` | Router y servicio de la API local. El controller no lo toca |
| `dynamic/aws-nodes.yml` | **Lo genera `proxy_nodes.py`** (está en `.gitignore`). Pool: API local + nodos AWS. De aquí lee la lista de nodos `proxy_config_server.py` |
| `proxy_nodes.py` | `add_node(ip)` / `remove_node(ip)` para el controller; también es CLI |
| `proxy_config_server.py` | Plan B (activo): entrega el pool como JSON en `:8090/aws-nodes` para el HTTP provider de Traefik |
| `docker-compose.yml` | Traefik solo (lo que corre junto a Floci) |
| `docker-compose.test.yml` | Prueba local: Postgres, Redis, `api-local`, `api-node` (nodo simulado) y web |
| `test_dynamic.py` | Prueba automática: agrega y quita un nodo con tráfico corriendo |

Cómo funciona: hay tres routers con la misma regla (`PathPrefix(/)`) y gana el de
mayor prioridad:

| Router | Proveedor | Prioridad | Cuándo existe |
|---|---|---|---|
| `api-pool-http@http` | HTTP (`proxy_config_server.py`) | 200 | Mientras el servidor de config responda. Pool = API local + nodos (sin nodos, solo la API local) |
| `api-pool@file` | file (`aws-nodes.yml`) | 100 | Si `aws-nodes.yml` tiene nodos y Traefik lo leyó. En Windows se queda desactualizado: no se usa |
| `api-local@file` | file (`local.yml`) | 1 | Siempre. Respaldo si el servidor de config no corre |

Con el servidor de config arriba, todo el tráfico pasa por `api-pool-http@http`.

Si no hay nodos, `aws-nodes.yml` solo tiene comentarios (o no existe). Ojo: un
`http: {}` vacío **no** sirve en el file provider, porque Traefik lo rechaza y se
queda con la config anterior.

## Puertos

| Host | Qué |
|---|---|
| 8088 | API detrás del proxy. **El web (`API_URL`) y Locust deben apuntar aquí** |
| 8082 | `/metrics` de Prometheus |
| 127.0.0.1:8089 | Dashboard y API de Traefik (solo local) |
| 8090 | `proxy_config_server.py` (proceso de Python en el host, no es un contenedor). Traefik lee `/aws-nodes`. Se cambia con `PROXY_CONFIG_PORT`, pero entonces también hay que cambiar `endpoint` en `traefik.yml` |

El 8000 sigue siendo la API de Floci: si el navegador o Locust lo usan directo,
el tráfico no pasa por el proxy y nunca llega a AWS.

## Arrancar (máquina de Emilio, con Floci arriba)

```bat
:: 1. Servidor de configuración, en una terminal aparte (dejarlo corriendo toda la demo)
python infra\proxy\proxy_config_server.py
:: 2. Traefik
docker compose -f infra/proxy/docker-compose.yml up -d
curl http://localhost:8090/aws-nodes
curl http://localhost:8088/health
```

- Si el servidor de config no está corriendo, Traefik escribe errores del HTTP
  provider en su log, sigue con `local.yml` y reintenta cada 5 s. Los nodos nuevos
  no entran al pool hasta que el servidor vuelva.
- El servidor escucha en `0.0.0.0`: si el firewall de Windows pregunta, permite
  redes privadas (Traefik llega por `host.docker.internal`).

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
  (temporal `.tmp` + `os.replace`), así que ni Traefik ni `proxy_config_server.py`
  (que lee el mismo archivo) leen nunca un archivo a medias.
  Traefik ignora los `.tmp` porque solo carga `.yml`, `.yaml` y `.toml`.
- Con el plan B, el cambio llega a Traefik en el siguiente poll: hasta 5 s después
  de `add_node`/`remove_node`.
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

`test_dynamic.py` prueba el file provider: consulta `api-pool@file`, no
`api-pool-http@http`. Córrelo sin `proxy_config_server.py`; en Mac el file provider
sí detecta los cambios.

## Comprobar en Windows (máquina de Emilio)

1. Servidor de config y Traefik arriba (ver "Arrancar").
2. `python infra\proxy\proxy_nodes.py add 203.0.113.10` (IP de documentación, no
   existe). Hazlo sin tráfico real: durante los primeros ~8 s algunas peticiones
   pueden ir a ese nodo y fallar con 504.
3. `curl http://localhost:8090/aws-nodes` ya muestra `http://203.0.113.10:8000`.
   En 5 s o menos, `curl http://127.0.0.1:8089/api/http/services/api-pool-http@http`
   también lo muestra.
4. `python infra\proxy\proxy_nodes.py remove 203.0.113.10`: en 5 s o menos el nodo
   sale de `api-pool-http@http` (el servicio sigue, solo con la API local).
5. `docker inspect -f "{{.State.StartedAt}}" ccu4-proxy-traefik-1` no cambia.

## Plan B: HTTP provider (activo)

- **Por qué se activó:** en Windows, el file provider no detectaba los cambios de
  `aws-nodes.yml`, porque Docker Desktop no avisa a los contenedores cuando cambia
  un archivo montado desde el host. Con el HTTP provider, Traefik **pregunta** la
  config cada 5 s en lugar de esperar ese aviso.
- **Qué cambió:** `traefik.yml` (bloque `providers.http`) y `proxy_config_server.py`
  (nuevo). `proxy_nodes.py` y `local.yml` no cambiaron; el controller sigue llamando
  a `add_node` y `remove_node` igual.
- **Nombre y prioridad:** `api-pool-http@http`, prioridad 200, por encima de
  `api-pool@file` (100), por si Traefik se reinicia y vuelve a leer un
  `aws-nodes.yml` viejo del disco.
- **Costo:** hasta 5 s de retraso (el `pollInterval`).
- **Pendiente:** `test_dynamic.py` sigue consultando `api-pool@file`.

## Métricas

Traefik expone `/metrics` en el 8082 (`traefik_service_requests_total`,
`traefik_service_server_up`, …). En Prometheus, el pool aparece como
`service="api-pool-http@http"` (por ejemplo, en `traefik_service_requests_total`).
Para que Prometheus lo lea,
`infra/monitoring/prometheus/targets.d/reverse-proxy.json` (archivo de Johana) debe contener:

```json
[{"targets": ["host.docker.internal:8082"], "labels": {"componente": "reverse-proxy"}}]
```
