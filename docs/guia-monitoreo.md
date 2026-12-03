# Guía de monitoreo · Prometheus

Responsable: Johana. Los archivos viven en `infra/monitoring/` y se levantan con un Compose complementario, sin modificar `docker-compose.yml` de Carlos ni el pipeline de Jesús.

## Qué se mide hoy

| Requisito | Métrica real disponible | Origen |
|---|---|---|
| Estado de servicios | `cafeteria_probe_up`, `cafeteria_container_running`, `up` | app-exporter, docker-exporter, Prometheus |
| Disponibilidad de la API/proxy | `avg_over_time(cafeteria_probe_up{endpoint="health"}[5m])` | sonda real a `GET /health` por Traefik |
| Peticiones/s reales | `sum(rate(traefik_entrypoint_requests_total{entrypoint="web"}[1m]))` | Traefik v3 |
| Latencia real p50/p95/p99 | `traefik_entrypoint_request_duration_seconds_bucket` | Traefik v3 |
| Errores HTTP reales | `traefik_entrypoint_requests_total{code=~"[45].."}` | Traefik v3 |
| Servidores sanos del pool | `traefik_service_server_up{service=~"api-pool.*"}` | Traefik v3 |
| Nodos AWS y escalamiento | `ccu4_controller_aws_nodes`, `ccu4_controller_rps`, `ccu4_controller_scale_out_total`, `ccu4_controller_scale_in_total` | controller en `:9103` |
| Sondas de disponibilidad | `cafeteria_probe_requests_total`, `cafeteria_probe_errors_total`, `cafeteria_probe_duration_seconds_*` | app-exporter (**no** son tráfico de clientes) |
| CPU y memoria | `cafeteria_container_cpu_seconds_total`, `cafeteria_container_memory_bytes` | Docker Engine API de contenedores reales |
| Estado de contenedores | `cafeteria_container_running`, `cafeteria_container_restart_count` | Docker Engine API |

La API actual (`api/app/main.py`) solo expone `/health`, `/menu`, `POST /orders` y `/orders/{id}`. No se le agregó `/metrics` porque eso modificaría código de Carlos: el tráfico real se mide en Traefik, sin tocar la API. Las sondas del exportador siguen midiendo disponibilidad de `/health` y `/menu` a través del proxy en `:8088`.

## Arquitectura de monitoreo

- `prometheus/prometheus.yml`: scrapea Prometheus, app-exporter, docker-exporter y dos jobs `file_sd_configs` (`controller` y `reverse-proxy`).
- `prometheus/rules/cafeteria-alerts.yml`: doce alertas; incluye targets caídos, pool sin servidores sanos y límite de nodos AWS.
- `prometheus/targets.d/*.json`: descubrimiento versionado con `host.docker.internal:9103` (controller) y `host.docker.internal:8082` (Traefik).
- `exporters/app_exporter.py`: sondea el proxy en `host.docker.internal:8088` y expone en `:9101`.
- `exporters/docker_exporter.py`: consulta `/containers/json` y `/containers/{id}/stats` por el socket de Docker y expone en `:9102`.
- `docker-compose.monitoring.yml`: Prometheus, ambos exportadores y Grafana, **solo** en la red `monitoring`. Ya no depende de la red Compose de la aplicación.
- Volúmenes `prometheus-data` (TSDB con retención de 15 días) y `grafana-data` (SQLite y configuración).

## Conectividad con el host

El monitoreo corre en contenedores, pero Floci, Traefik y el controller viven en el host. Por eso:

- `prometheus` y `app-exporter` declaran `extra_hosts: host.docker.internal:host-gateway`.
- Prometheus scrapea `host.docker.internal:8082` (Traefik) y `host.docker.internal:9103` (controller).
- `app-exporter` sondea `http://host.docker.internal:8088/health` y `/menu`.
- En Docker Desktop `host.docker.internal` ya existe; `host-gateway` permite el mismo Compose en Linux.

## Seguridad del socket de Docker

- `/var/run/docker.sock` se monta solo en `docker-exporter` con `:ro` y sin mapping `ports`.
- `docker-exporter` pertenece únicamente a la red interna `monitoring`; Prometheus lo consulta en `:9102` dentro de Compose.
- El código usa solo `GET` versionados `/v1.41/...` y rechaza `DOCKER_HOST` con esquema distinto de `unix`; no existe fallback TCP.
- Riesgo residual: el socket de Docker equivale a acceso al daemon. Cualquier código ejecutado dentro de ese contenedor podría abusar de él; por eso no debe exponerse ni ejecutar código de terceros.

## Puesta en marcha

Requisitos: Docker daemon activo, Floci desplegado, Traefik escuchando en `:8088`/`:8082` y el controller en `:9103`. El monitoreo **no** necesita que el Compose de la aplicación esté levantado ni la red `ccu4-final-grupo4_default`.

```powershell
cd infra/monitoring
cp .env.example .env
# Definir GF_SECURITY_ADMIN_PASSWORD solo en .env local
docker compose -f docker-compose.monitoring.yml up -d --build
```

- Prometheus: http://localhost:9090
- Grafana: http://localhost:3001 (usuario por defecto `admin`, password de `.env`)
- Estado de targets: http://localhost:9090/targets
- Alertas: http://localhost:9090/alerts

Para bajar solo monitoreo: `docker compose -f docker-compose.monitoring.yml down` (sin `-v`, para conservar datos).

## Configuración

Variables en `infra/monitoring/.env`:

| Variable | Descripción | Valor por defecto |
|---|---|---|
| `GF_SECURITY_ADMIN_USER` | usuario admin de Grafana | `admin` |
| `GF_SECURITY_ADMIN_PASSWORD` | obligatoria; se define solo en `.env` local, sin valor en `.env.example` | — |
| `GRAFANA_PORT` | puerto host de Grafana | `3001` |
| `PROMETHEUS_PORT` | puerto host de Prometheus | `9090` |
| `PROBE_TARGETS` | lista `nombre=url` separada por comas | `health=http://host.docker.internal:8088/health,menu=http://host.docker.internal:8088/menu` |
| `PROBE_INTERVAL_SECONDS` | intervalo de sondas | `15` |
| `PROBE_TIMEOUT_SECONDS` | timeout por sonda | `3` |
| `COLLECT_INTERVAL_SECONDS` | intervalo del exporter de Docker | `15` |

Si se prueba la API sin Traefik, sobreescribir `PROBE_TARGETS` con `http://host.docker.internal:8000/...` y ajustar `reverse-proxy.json`; esa variante es solo para diagnóstico.

## Integración del controller y el proxy

Los targets ya están versionados con los puertos confirmados:

```json
[{"targets": ["host.docker.internal:9103"], "labels": {"componente": "controller"}}]
```

```json
[{"targets": ["host.docker.internal:8082"], "labels": {"componente": "reverse-proxy"}}]
```

Prometheus recarga cada 30 s. Métricas esperadas:

- Controller: `ccu4_controller_rps`, `ccu4_controller_aws_nodes`, `ccu4_controller_scale_out_total`, `ccu4_controller_scale_in_total`.
- Traefik: `traefik_entrypoint_requests_total`, `traefik_entrypoint_request_duration_seconds_bucket/count/sum`, `traefik_service_server_up`, `traefik_router_requests_total`.
- Traefik v3 **no** expone `traefik_service_requests_total`; no usar ese nombre en paneles ni alertas.

## Validación

```powershell
python -c "import json,pathlib; [json.loads(pathlib.Path(p).read_text(encoding='utf-8')) for p in ['infra/monitoring/grafana/dashboards/ccu4-overview.json','infra/monitoring/prometheus/targets.d/reverse-proxy.json','infra/monitoring/prometheus/targets.d/controller.json']]; print('JSON OK')"
docker compose -f infra/monitoring/docker-compose.monitoring.yml config --quiet
docker run --rm --entrypoint promtool -v "${PWD}/infra/monitoring/prometheus:/etc/prometheus" prom/prometheus:v2.55.0 check config /etc/prometheus/prometheus.yml
docker run --rm --entrypoint promtool -v "${PWD}/infra/monitoring/prometheus/rules:/rules" prom/prometheus:v2.55.0 check rules /rules/cafeteria-alerts.yml
```

La última validación requiere Docker daemon y se reportará como pendiente si no está disponible. Las alertas no tienen Alertmanager configurado: se visualizan en `/alerts` de Prometheus; integrar Alertmanager queda como mejora futura y no se simularon notificaciones.

## Seguridad

El exporter de Docker monta `/var/run/docker.sock` en modo solo lectura. El socket equivale a acceso root sobre el daemon: usarlo solo en entorno local de pruebas, sin exponer sus puertos fuera del host y con el Compose complementario desactivado en producción hasta revisar permisos.

La credencial administrativa de Grafana se carga desde `.env` local ignorado y no tiene valor por defecto en `.env.example`. Si el volumen `grafana-data` ya existe, rotar la contraseña requiere actualizar también la base de Grafana con su CLI; cambiar solo la variable no basta. Detalle: [`incidente-gitguardian-41459752.md`](incidente-gitguardian-41459752.md).
