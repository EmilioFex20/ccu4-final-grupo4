# Guía de chaos engineering

Responsable: Johana. Script: `chaos/run_chaos.ps1`. Se ejecuta contra el stack local aislado (`docker-compose.yml`) o, con `-Hybrid`, contra el entorno Floci para validar proxy y persistencia sin detener contenedores. Nunca se ejecuta contra AWS ni ambientes compartidos sin autorización.

## Principios

- No se eliminan contenedores, volúmenes, bases de datos ni recursos de otros integrantes: solo `stop`, `start` y `restart` de `api` y `web`.
- Toda falla inyectada tiene recuperación automática en un bloque `finally`.
- El objetivo por defecto debe ser `localhost` o `127.0.0.1`; otra URL se rechaza salvo `-AllowRemoteTarget`.
- Se crea un pedido real antes del caos para comprobar persistencia en Postgres.

## Criterios de éxito

| Escenario | Acción | Criterio verificable |
|---|---|---|
| Caída de un contenedor | `docker compose stop api` | `/health` deja de responder en menos de 30 s |
| Recuperación de la API | `docker compose start api` | `/health` responde 2xx en menos de 90 s |
| Persistencia de pedidos | consultar el pedido creado antes del caos | mismo `id` y `customer_name` |
| Reinicio de la API | `docker compose restart api` | `/health` responde 2xx en menos de 90 s |
| Pérdida temporal de un nodo | `docker compose stop web` | la API sigue disponible |
| Recuperación del frontend | `docker compose start web` | `http://localhost:3000` responde 2xx |
| Proxy sin backend | detener `api` y consultar `:8088/health` | el proxy deja de reportar salud sana sin nodos AWS |
| Reverse proxy | `:8088/health` + `:8082/metrics` | ambos responden; si no hay Traefik, queda `pendiente`, no `ok` |
| Recuperación final | estado al salir | API y web activos, proxy sano si existe, informe JSON escrito |

## Ejecución

```powershell
cp .env.example .env
docker compose up -d --build

powershell -ExecutionPolicy Bypass -File .\chaos\run_chaos.ps1
```

El informe se guarda en `chaos/results/chaos-<fecha-hora>.json` con timestamp por escenario. Cualquier criterio fallido produce código de salida 1.

**Proxy integrado:** si Traefik está en el host, usar `-ProxyUrl http://localhost:8088 -ProxyMetricsUrl http://localhost:8082` (son los valores por defecto). El script detecta las métricas del proxy antes de empezar y, si no están disponibles, registra los escenarios de proxy como `pendiente` en lugar de inventar un resultado.

**Modo híbrido (Floci):** cuando la API vive en Floci, no ejecutar el script contra el stack Compose local para detener o reiniciar contenedores. Usar:

```powershell
powershell -ExecutionPolicy Bypass -File .\chaos\run_chaos.ps1 -Hybrid -ApiUrl http://localhost:8088
```

En `-Hybrid` el script crea un pedido, comprueba persistencia, valida `/health` y métricas del proxy, y ejecuta el escenario `reverse_proxy`; los escenarios que requieren `docker compose stop/start/restart` quedan `pendiente` y no se toca Floci. La caída real de un nodo AWS se verifica con `infra/controller/events.csv`, no con este script.

### Recuperación durante carga

1. Iniciar Locust en otra terminal con `docs/guia-locust.md` y anotar su PID.
2. Ejecutar `run_chaos.ps1 -LoadPid <PID>`.
3. El informe registra si el proceso de carga sigue activo en cada fase y si `/health` se recupera sin detener la prueba.
4. Crucar el JSON de chaos con `loadtest/results/fases.log` y con los graficos de Grafana.

## Pérdida de un nodo AWS

No se simula en este script: terminar una instancia real sería un cambio en infraestructura de Emilio y requeriría autorización explícita. El drenado y la terminación reales se verifican con `infra/controller/events.csv` y con la marca de tiempo de Locust, respetando el límite de 5 a 10 minutos del README. Ver `docs/evidencia/2026-12-02-correlacion-locust-autoscaling.md`.

## Estado de ejecución

- 2026-11-27: ejecutado de 13:13:36 a 13:13:50 -08:00 contra el stack local. Informe canónico: `chaos/results/chaos-20261127-131336.json`. Ocho escenarios en `ok` y `reverse_proxy` en `pendiente`, código de salida 0.
- 2026-12-02: script adaptado para Traefik (`:8088` salud, `:8082` métricas) y escenario `proxy_sin_backend_api`. **La ejecución con proxy integrado aún no se realizó**; no hay JSON de esa fecha.

La raíz de la API responde 404, por lo que el script usa `/health` para las comprobaciones de disponibilidad. Detalle: `docs/evidencia/2026-11-27-1314-stack-monitoreo-carga-chaos.md`.
