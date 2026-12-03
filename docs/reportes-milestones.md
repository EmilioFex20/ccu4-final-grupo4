# Reportes de milestones posteriores

Estado: actualizado al 2026-12-02. Solo se afirma lo ejecutado o versionado; las entregas de otros integrantes se marcan como pendientes cuando no están en el repositorio o no pudieron verificarse.

## Milestone 2 · Scripts de AWS y Lambda

| Responsable | Entrega esperada | Estado observable |
|---|---|---|
| Emilio | Scripts boto3 para crear, configurar y terminar instancias | Implementados en `infra/controller/` e `infra/aws/` y usados en la corrida del 2026-12-02 (`events.csv`) |
| Carlos | Lambda que genera recibos en S3 | Pendiente: `infra/lambda/` no existe |
| Johana | Política IAM y Budget que limiten el costo de esos scripts | Creados en AWS como `CCU4-RestrictEC2MicroInstances` y `CCU4-Budget-1USD`; capturas 14:40/14:47; falta adjunción/prueba de denegación y gasto final |

Dependencia: el controller crea instancias con `InstanceType` explícito para que la política IAM no bloquee la prueba.

## Milestone 3 · Controller, monitoreo y proxy

| Responsable | Entrega esperada | Estado observable |
|---|---|---|
| Emilio | Auto-scaler con umbrales, cooldown y drenado | Implementado en `infra/controller/`; `events.csv` muestra `SCALE_OUT`/`SCALE_IN` y drenado de 30 s |
| Jesús | Reverse proxy con ruteo dinámico | Implementado en `infra/proxy/` (Traefik v3); métricas en `:8082`, salud en `:8088` |
| Johana | Prometheus y Grafana integrados | Implementados en `infra/monitoring/`: exporters propios, 12 alertas, 23 paneles, datasource aprovisionado y targets reales de proxy/controller |

Dependencia: los targets usan `host.docker.internal:8082` y `:9103`; el monitoreo ya no depende de la red Compose de la app. Validación local con `promtool` y Compose se reporta por separado de la corrida real.

## Milestone 4 · Prueba de carga final y capturas

| Responsable | Entrega esperada | Estado observable |
|---|---|---|
| Johana | Locust, chaos, capturas y PDF | Locust 2026-12-02: 33,825 peticiones, 21 fallos (0.06 %), 244 ms promedio; correlación documentada; chaos adaptado al proxy pero **aún no ejecutado con proxy**; faltan CSV/HTML de la corrida y capturas de Grafana/EC2/Budget |
| Emilio | Logs de creación y terminación de instancias de 5 a 10 minutos | `events.csv` muestra ambos nodos, pero el nodo 1 vivió **11 min 25 s**: requiere corrección o excepción documentada |
| Jesús y Emilio | Capturas de Floci y GHCR | GHCR por logs obtenido; captura visual pendiente. Floci pendiente |
| Carlos | API estable durante la carga | Pipeline en verde; corrida híbrida con 0.06 % de fallos |

La correlación se documentó en `docs/evidencia/2026-12-02-correlacion-locust-autoscaling.md` usando `loadtest/results/fases.log` e `infra/controller/events.csv`. Checklist de capturas faltantes: `docs/checklist-evidencia-m4.md`.
