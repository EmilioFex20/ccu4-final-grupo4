# Matriz de pruebas

Leyenda: **Ejecutada** significa que se corrió el comando y se registró su resultado real. **Pendiente** significa que el entorno o un componente de otro integrante no estaba disponible. Las validaciones locales del 2026-12-02 no sustituyen una corrida de integración con AWS.

| ID | Prueba | Comando | Resultado | Evidencia |
|---|---|---|---|---|
| T01 | Validación JSON/YAML de IAM, Budget, Prometheus y Grafana | `python -c "import json,pathlib,yaml; ..."` | Ejecutada: 10 archivos válidos | `docs/evidencia/2026-11-27-1244-herramientas.md` |
| T02 | Validación IAM/Budget offline | `python infra/aws/verify.py` | Ejecutada: `RESULTADO: OK` | `docs/evidencia/2026-11-27-1244-herramientas.md` |
| T03 | Simulación de creación IAM | `python infra/aws/setup_iam.py` | Ejecutada: modo simulación, sin AWS | índice de evidencias |
| T04 | Simulación de creación Budget | `python infra/aws/setup_budget.py` | Ejecutada: modo simulación, sin AWS | índice de evidencias |
| T05 | Validación remota IAM/Budget | `python infra/aws/verify.py --live` | Pendiente: requiere autorización y credenciales | — |
| T06 | Validación Compose principal | `docker compose -f docker-compose.yml config --quiet` | Ejecutada: código 0 | evidencia de herramientas |
| T07 | Validación Compose de monitoreo (sin red de la app) | `docker compose -f infra/monitoring/docker-compose.monitoring.yml --env-file infra/monitoring/.env.example config --quiet` | Ejecutada 2026-12-02: código 0 | esta sesión |
| T08 | Validación Prometheus config | `docker run --rm --entrypoint promtool -v ... prom/prometheus:v2.55.0 check config ...` | Ejecutada 2026-12-02: SUCCESS, 1 rule file | esta sesión |
| T09 | Validación de reglas | `docker run --rm --entrypoint promtool -v ... prom/prometheus:v2.55.0 check rules ...` | Ejecutada 2026-12-02: SUCCESS, **12 reglas** | esta sesión |
| T10 | Compilación Python de exportadores | `python -m py_compile infra/monitoring/exporters/*.py` | Ejecutada: código 0 | QA |
| T11 | Compilación Python de Locust | `python -m py_compile loadtest/locustfile.py` | Ejecutada en QA; revalidada 2026-12-02 vía `compile()` | QA / esta sesión |
| T12 | Arranque de exporters y exposición de métricas | `docker compose -f infra/monitoring/docker-compose.monitoring.yml up -d --build` | Ejecutada: 2 series de sondas y 9 contenedores; errores del exporter en 0 | evidencia 13:14 |
| T13 | Levantar stack con Docker | `docker compose up -d --build` | Ejecutada: `api`, `web`, `postgres` y `redis` activos; `/health` ok | evidencia 13:14 |
| T14 | Scrape real de Prometheus y visualización en Grafana | `docker compose -f infra/monitoring/docker-compose.monitoring.yml up -d` | Ejecutada: 3 targets `up`, 8 reglas cargadas, 1 datasource y 1 dashboard | evidencia 13:14 |
| T15 | Prueba de carga real (solo local) | `powershell -ExecutionPolicy Bypass -File ./loadtest/run_loadtest.ps1` | Ejecutada 2026-11-27: 14,076 peticiones, 0 fallos, p95 84 ms, código 0 | evidencia 13:14 |
| T16 | Chaos engineering real (sin proxy) | `powershell -ExecutionPolicy Bypass -File ./chaos/run_chaos.ps1` | Ejecutada 2026-11-27: 8 escenarios `ok`, proxy `pendiente`, código 0 | evidencia 13:14 |
| T17 | Correlación Locust ↔ AWS | `fases.log` + `infra/controller/events.csv` | **Ejecutada documentalmente 2026-12-02**: scale-out/in correlacionados; hallazgo de nodo con 11 min 25 s | `docs/evidencia/2026-12-02-correlacion-locust-autoscaling.md` |
| T18 | Verificación de credenciales expuestas | escaneo de `git diff` y archivos | Ejecutada en QA; revalidar antes del PR | QA / esta sesión |
| T19 | Creación real de la política IAM | Consola AWS, captura `AWS_IAM_Policy.png` | Ejecutada por el usuario: `CCU4-RestrictEC2MicroInstances` creada; sin adjunción ni prueba de denegación | `docs/evidencia/2026-11-27-1440-aws-iam-budget.md` |
| T20 | Creación real del presupuesto | Consola AWS, captura `AWS_Budget_Alarm.png` | Ejecutada por el usuario: `CCU4-Budget-1USD`, 1.00 USD mensuales; entrega de correo y gasto final pendientes | `docs/evidencia/2026-11-27-1440-aws-iam-budget.md` |
| T21 | Revisión y redacción de capturas AWS | OCR local sobre copias públicas | Ejecutada: ID/alias de cuenta, nombres y correo ya no aparecen | `docs/evidencia/2026-11-27-1440-aws-iam-budget.md` |
| T22 | Validación JSON del dashboard y targets | `python -c "import json ..."` | Ejecutada 2026-12-02: dashboard con 23 paneles, targets válidos | esta sesión |
| T23 | Parseo del script de chaos | `Parser::ParseFile('chaos/run_chaos.ps1')` | Ejecutada 2026-12-02: 0 errores | esta sesión |
| T24 | Corrida híbrida real | `loadtest/results/fases.log` | Ejecutada 2026-12-02 por el equipo: 33,825 peticiones, 21 fallos (0.06 %), 244 ms promedio | `fases.log` |
| T25 | Chaos con proxy integrado | `./chaos/run_chaos.ps1 -ProxyUrl ... -ProxyMetricsUrl ...` | **Pendiente**: script adaptado, ejecución real no realizada | `docs/guia-chaos.md` |
| T26 | Capturas visuales M4 | Grafana, EC2, Budget | Pendiente | `docs/checklist-evidencia-m4.md` |

T08/T09 se ejecutaron con `promtool` oficial v2.55.0 vía `docker run --entrypoint promtool` (el entrypoint por defecto de la imagen es `prometheus`). T12–T16 están detallados en `docs/evidencia/2026-11-27-1314-stack-monitoreo-carga-chaos.md`.
