# Post-mortem · Limitaciones de verificación

Fecha: 2026-11-27, actualizado 2026-12-02. Autor: Johana. Estado: stack local, monitoreo integrado, Locust híbrido, correlación con el controller y capturas IAM/Budget revisadas; faltan capturas visuales y corregir la vida de un nodo.

## Qué pasó

- 2026-11-27: se verificó el stack local, Prometheus/Grafana, Locust (14,076 peticiones, 0 fallos) y chaos (8 escenarios `ok`), sin controller ni proxy.
- 2026-12-02: el equipo ejecutó la prueba híbrida con controlador y Traefik reales. Locust hizo 33,825 peticiones con 21 fallos (0.06 %), y `events.csv` registró dos scale-out y dos scale-in con drenado.
- El monitoreo se desacopló de la red Compose de la app y ahora usa `host.docker.internal` para proxy (`:8082`) y controller (`:9103`).

## Impacto

- Sí hay correlación documental Locust ↔ AWS: `docs/evidencia/2026-12-02-correlacion-locust-autoscaling.md`.
- Sí hay métricas reales de tráfico y pool en Traefik, además de nodos/RPS/scale events del controller.
- No se versionaron los CSV/HTML de la corrida 2026-12-02; solo `fases.log`. Los percentiles p95 citados en el README no se pueden verificar desde el repositorio.
- El nodo `i-0b52d902a28ea3c35` vivió 11 min 25 s, por encima del límite de 10 minutos.
- Faltan capturas de Grafana, EC2, Floci, GHCR y gasto final del Budget.
- Chaos con proxy integrado está adaptado pero aún no ejecutado.

## Causa raíz

1. Acoplamiento inicial del Compose de monitoreo a la red de la aplicación: impedía levantar observabilidad si el stack principal no estaba activo. Se corrigió con `host-gateway`.
2. Suposición inicial de nombres de métricas de Traefik v2/v3: se verificaron empíricamente con `traefik:v3.7.20`; `traefik_service_requests_total` no existe y se descartó.
3. Dependencias entre integrantes: durante M3 el controller y el proxy no estaban en `main`; en M4 ya existen, pero las capturas visuales no se versionaron.
4. Decisión deliberada de no modificar código ajeno: no se agregó `/metrics` a la API; el tráfico real se mide en Traefik.
5. El controller termina nodos tras el drenado, pero el tiempo total puede superar 10 minutos si el scale-in llega tarde. El nodo 1 lo evidencia.
6. Configuración de Grafana con un valor de contraseña de ejemplo detectada por GitGuardian (INC-12); credencial rotada y verificada.

## Acciones correctivas

| Acción | Responsable | Estado |
|---|---|---|
| Desacoplar monitoreo de la red de la app y usar `host.docker.internal` | Johana | Completada; Compose válido |
| Verificar nombres reales de métricas de Traefik | Johana | Completada con `traefik:v3.7.20` |
| Registrar targets reales de controller y proxy | Johana + Emilio/Jesús | Completada; `:9103` y `:8082` |
| Correlacionar `fases.log` con `events.csv` | Johana | Completada (documental) |
| Versionar CSV/HTML de la corrida 2026-12-02 | Emilio/Johana | Pendiente |
| Corregir o documentar la vida de 11 min 25 s del nodo 1 | Emilio + Johana | Pendiente |
| Capturar Grafana/EC2/Budget y ejecutar chaos con proxy | Johana | Pendiente |
| Aportar captura de Floci y GHCR Packages | Emilio/Jesús | Pendiente |
| Resolver GitGuardian 41459752 en el dashboard | Johana + equipo | Pendiente: check rojo por `cd6ffea` |

## Lecciones aprendidas

- Medir el tráfico real en el proxy evita instrumentar la API de otro integrante.
- Los nombres de métricas deben verificarse contra la versión real desplegada, no asumirse.
- Un Compose complementario con `host-gateway` es más robusto que compartir redes entre repos.
- La correlación temporal debe guardar CSV y capturas en el mismo momento de la corrida; reconstruirla después deja huecos.
- El límite de vida de instancias debe probarse con el peor caso de scale-in, no solo con la duración de Locust.
