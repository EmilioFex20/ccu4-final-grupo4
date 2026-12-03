# Correlación Locust ↔ autoscaling híbrido (2026-12-02)

Fecha de revisión: 2026-12-02. Responsable: Johana (SRE).
Alcance: revisión documental de evidencia ya versionada por Emilio. **No se volvió a ejecutar Locust, no se crearon instancias AWS y no se tomaron capturas nuevas.**

## Fuentes reales revisadas

| Fuente | Qué contiene | Estado |
|---|---|---|
| `loadtest/results/fases.log` | Fases de Locust con timestamps UTC y resultado final | Versionado |
| `infra/controller/events.csv` | Eventos `START`, `SCALE_OUT`, `LAUNCHED`, `ADDED`, `SCALE_IN`, `DRAINING`, `TERMINATED` con hora UTC | Versionado |
| `README.md` (Milestone 4) | Hora de inicio de Locust, nodos en proxy y resumen de la corrida | Versionado |
| `loadtest/results/locust-20261202-000340*` | CSV/HTML de la corrida híbrida | **No está en el repositorio** |
| Capturas de Grafana/EC2/Budget de esa corrida | Evidencia visual solicitada en el README | **No están en el repositorio** |

> El README cita `loadtest/results/locust-20261202-000340*`, pero en `origin/main` solo existen los CSV de `2026-11-27-130704` y `fases.log`. No se reconstruyeron ni se inventaron esos archivos.

## Línea de tiempo correlacionada (UTC)

| Hora UTC | Locust (`fases.log`) | Controller (`events.csv`) | Lectura |
|---|---|---|---|
| 07:59:24 | — | `START` (0 nodos) | El controller arranca antes de la carga |
| 08:03:43 | `INICIO`, fase `normal` (10 usuarios) | — | Locust entra por `http://localhost:8088` (Traefik) |
| 08:04:13 | `ramp_up` (11 usuarios) | — | Sube la carga |
| 08:04:45 | — | `SCALE_OUT` a 77.0 rps | Primer cruce del umbral de 30 rps |
| 08:05:05 | — | `LAUNCHED` nodo 1 | `RunInstances` confirmado por el controller |
| 08:05:13 | `spike` (150 usuarios) | — | Pico de Locust |
| 08:05:44 | `sustained` (100 usuarios) | — | Carga sostenida |
| 08:06:30 | — | `ADDED` nodo 1 a 100.69.149.93 | Nodo 1 sano y agregado al proxy |
| 08:08:30 | — | `SCALE_OUT` a 62.8 rps | Segundo nodo; respeta cooldown de 120 s |
| 08:08:50 | — | `LAUNCHED` nodo 2 | `RunInstances` del segundo nodo |
| 08:10:15 | — | `ADDED` nodo 2 a 100.108.57.125 | Nodo 2 sano y agregado al proxy |
| 08:11:43 | `ramp_down` (97 usuarios) | — | Empieza la bajada de carga |
| 08:12:25 | — | `SCALE_IN` a 6.4 rps + `DRAINING` nodo 2 | Bajó de 10 rps; inicia drenado de 30 s |
| 08:13:27 | — | `TERMINATED` nodo 2 | Nodo 2 terminado |
| 08:12:44 | `recovery` (10 usuarios) | — | Locust entra en recuperación |
| 08:15:28 | — | `SCALE_IN` a 7.3 rps + `DRAINING` nodo 1 | Segundo drenado |
| 08:16:30 | — | `TERMINATED` nodo 1 | Nodo 1 terminado; 0 nodos |
| 08:17:44 | `finalizada`, 0 usuarios; `FIN` | — | Fin de la corrida |

## Resultado de Locust reportado

Del `FIN` en `fases.log` (única fuente versionada):

| Métrica | Valor |
|---|---:|
| Peticiones totales | 33,825 |
| Fallos | 21 (0.06 %) |
| Promedio | 244.0 ms |
| Máximo | 3,866 ms |

El README añade mediana 35 ms y p95 1.3 s, pero los CSV de esa corrida no están versionados: **esos percentiles no se pudieron verificar en el repositorio**.

## Correlación y hallazgos

1. **Scale-out correlacionado:** el primer `SCALE_OUT` (08:04:45) ocurre durante `ramp_up`/`spike`, y el nodo queda sano en el proxy a las 08:06:30. El segundo (08:08:30) ocurre durante `sustained` y el nodo queda sano a las 08:10:15.
2. **Scale-in correlacionado:** el primer `SCALE_IN` (08:12:25) ocurre 42 s después de iniciar `ramp_down` y antes de `recovery`; el segundo (08:15:28) ocurre ya en `recovery`. Ambos respetan el drenado de 30 s antes de `TERMINATED`.
3. **Cooldown respetado:** entre el `ADDED` del nodo 1 (08:06:30) y el segundo `SCALE_OUT` (08:08:30) pasan 120 s, consistente con `--cooldown 120`.
4. **Desviación del límite de vida:** el nodo 1 vivió de 08:05:05 a 08:16:30 = **11 min 25 s**, por encima del límite operativo de 5–10 minutos del README. El nodo 2 vivió 4 min 37 s. Esto debe corregirse antes de la demo (por ejemplo, con `-DurationSustained` menor o un límite duro en el controller) o documentarse como excepción.
5. **Evidencia visual faltante:** no hay captura de la consola EC2, de `aws_nodes.py list`, ni de Grafana con estas horas. La correlación anterior es válida como evidencia documental, no como captura visual.

## Estado

- [x] Correlación temporal `fases.log` ↔ `events.csv` revisada.
- [x] Nombres de métricas del controller confirmados en el código (`ccu4_controller_rps`, `ccu4_controller_aws_nodes`, `ccu4_controller_scale_out_total`, `ccu4_controller_scale_in_total`).
- [x] Nombres de métricas de Traefik v3 verificados localmente con `traefik:v3.7.20` (`traefik_entrypoint_requests_total`, `traefik_entrypoint_request_duration_seconds_*`, `traefik_service_server_up`).
- [ ] CSV/HTML de la corrida `2026-12-02` versionados.
- [ ] Capturas de Grafana, EC2 y Budget de la misma corrida.
- [ ] Corrección o aceptación documentada de la vida de 11 min 25 s del nodo 1.
