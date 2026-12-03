# Índice de evidencias

Toda evidencia debe incluir fecha y hora. Los archivos de este directorio son registros reales obtenidos con comandos de solo lectura o ejecuciones locales; no se incluyen capturas inventadas.

| Fecha y hora (local -08:00) | Archivo | Qué demuestra | Estado |
|---|---|---|---|
| 2026-11-27 12:43 | `2026-11-27-1243-pipeline-ci.md` | Pipeline en verde, run 45953227796, cuatro checks exitosos | Obtenida |
| 2026-11-27 12:43 | `2026-11-27-1243-ghcr.md` | Push de imágenes `api` y `web` a GHCR según logs del pipeline | Obtenida (falta captura visual de Packages) |
| 2026-11-27 12:44 | `2026-11-27-1244-herramientas.md` | Herramientas disponibles y validación local de IAM/Budget | Obtenida |
| 2026-11-27 13:14 | `2026-11-27-1314-stack-monitoreo-carga-chaos.md` | Stack real, Prometheus/Grafana, Locust y chaos ejecutados | Obtenida |
| 2026-11-27 22:00 | `2026-11-27-2200-gitguardian.md` | Rotación y verificación de la credencial de Grafana tras GitGuardian 41459752 | Obtenida; historial pendiente |
| 2026-11-27 14:40 | `AWS_IAM_Policy.png` | Política IAM real `CCU4-RestrictEC2MicroInstances` creada; denegación de tipos distintos de `t2.micro`/`t3.micro` | Obtenida; copia pública redactada y etiquetada con hora de entrega |
| 2026-11-27 14:47 | `AWS_Budget_Alarm.png` | Presupuesto real `CCU4-Budget-1USD`: 1.00 USD mensual, umbral y notificación configurada | Obtenida; correo redactado, hora etiquetada y verificación pendiente |
| 2026-11-27 14:40–14:47 | `2026-11-27-1440-aws-iam-budget.md` | Descripción técnica de ambos recursos, distinción entre creación/configuración/prueba y limitaciones | Obtenida |
| 2026-12-02 | `2026-12-02-correlacion-locust-autoscaling.md` | Correlación temporal de Locust y `events.csv`; hallazgo de vida de 11 min 25 s | Obtenida (documental) |

## Evidencias pendientes

| Evidencia | Responsable | Motivo |
|---|---|---|
| Captura del dashboard de Floci con el stack desplegado | Emilio | No versionada en el repositorio |
| Captura visual de GHCR Packages | Jesús o Emilio | El token de Johana no tiene scope `read:packages`; los logs sí prueban el push |
| Capturas de EC2 creación/terminación y `aws_nodes.py list` | Emilio + Johana | `events.csv` existe, pero faltan capturas visuales |
| CSV/HTML de la corrida `2026-12-02` | Emilio/Johana | `fases.log` está versionado; los CSV/HTML citados en el README no existen |
| Capturas de Grafana con scale-out/in y horas visibles | Johana | Paneles listos; falta captura real |
| Adjuntar la política IAM y probar denegación de `t3.small` | Johana + Emilio | La captura prueba la creación, no la adjunción ni una prueba de autorización |
| Confirmar entrega del correo de alerta y gasto final del budget | Johana | Falta evidencia de entrega y captura de gasto |
| Ejecutar chaos con proxy integrado | Johana | Script adaptado; la corrida con Traefik aún no se realizó |
| Resolver GitGuardian 41459752 en el dashboard | Johana + equipo | La credencial fue rotada; el check sigue rojo por la ocurrencia antigua en `cd6ffea` |

Los resultados generados por Locust se guardan en `loadtest/results/` y los de chaos en `chaos/results/`; ambos directorios están ignorados por Git por defecto. Para esta entrega se versionan de forma selectiva `loadtest/results/fases.log`, los cuatro CSV de `locust-20261127-130704` y `chaos/results/chaos-20261127-131336.json`; se excluye el HTML derivable. El resumen de 2026-11-27 está en `2026-11-27-1314-stack-monitoreo-carga-chaos.md` y el de 2026-12-02 en `2026-12-02-correlacion-locust-autoscaling.md`. Checklist de capturas: `docs/checklist-evidencia-m4.md`.
