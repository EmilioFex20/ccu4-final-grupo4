# Checklist de evidencia · Milestone 4

Responsable de la recolección: Johana (SRE), con Emilio para controller/AWS y Jesús para proxy/Floci.
Regla: **no se marca una casilla si la captura o el archivo no existe en el repositorio o no fue verificado en vivo.** Las validaciones locales no sustituyen una corrida de integración.

## 1. Scale-out

- [x] `infra/controller/events.csv` con `SCALE_OUT` (77.0 rps a 08:04:45 UTC y 62.8 rps a 08:08:30 UTC).
- [x] `SCALE_OUT` → `LAUNCHED` → `ADDED` documentado en `docs/evidencia/2026-12-02-correlacion-locust-autoscaling.md`.
- [ ] Captura de la terminal del controller con `SCALE_OUT`, `LAUNCHED` y `ADDED` (Emilio).
- [ ] Captura de Grafana con peticiones/s subiendo y `ccu4_controller_aws_nodes` pasando de 0 a 1 y 2 (Johana).
- [ ] Captura de la tabla de Traefik mostrando `api-pool-http@http` con el nodo nuevo (Jesús).

## 2. Scale-in

- [x] `infra/controller/events.csv` con `SCALE_IN` → `DRAINING` → `TERMINATED` para ambos nodos.
- [x] Drenado de 30 s verificado entre `DRAINING` y `TERMINATED`.
- [ ] Captura de la terminal del controller con `SCALE_IN`, `DRAINING` y `TERMINATED` (Emilio).
- [ ] Captura de Grafana con `ccu4_controller_aws_nodes` bajando a 0 y servidores sanos del pool reduciéndose (Johana).
- [ ] Captura de Traefik sin nodos AWS en el pool al final (Jesús).

## 3. EC2 / AWS

- [ ] `python infra/aws/aws_nodes.py list` antes de la corrida: 0 nodos (Emilio).
- [ ] `python infra/aws/aws_nodes.py list` durante el pico: 1–2 nodos con `instance_id` y `public_ip` (Emilio).
- [ ] `python infra/aws/aws_nodes.py list` al final: 0 nodos (Emilio).
- [ ] Captura de la consola EC2 en `us-east-2` con creación y terminación, número de cuenta tapado (Johana).
- [ ] Tabla de vida por instancia con `launch_time` y `termination_time` ≤ 10 minutos.
- [!] **Hallazgo:** en la corrida del 2026-12-02 el nodo 1 vivió 11 min 25 s (`08:05:05` → `08:16:30`). Requiere corrección o excepción documentada.

## 4. Grafana

- [ ] Captura con hora visible de los paneles 14–23:
  - peticiones/s reales de Traefik,
  - nodos AWS activos,
  - servidores sanos del pool,
  - latencia p50/p95/p99,
  - errores 4xx/5xx.
- [ ] La captura debe cubrir el pico y la bajada, no solo un instante aislado.
- [ ] Verificar que los targets `reverse-proxy` y `controller` estén `up` en `http://localhost:9090/targets`.
- [ ] Guardar como `docs/evidencia/2026-12-02-grafana-scale-out-in.png` (nombre sugerido, con hora visible).

## 5. AWS Budget

- [x] Presupuesto `CCU4-Budget-1USD` creado (1.00 USD mensual, regla `Costo real > 100%`); ver `docs/evidencia/2026-11-27-1440-aws-iam-budget.md` y `docs/evidencia/AWS_Budget_Alarm.png`.
- [x] Destinatario de notificación configurado y verificado como activo (`docs/evidencia/2026-11-28-budget-recipient-active.png`).
- [ ] Captura del Budget al final de la corrida mostrando el gasto real del mes (aunque sea 0.00 USD).
- [ ] Confirmación de entrega del correo de alerta (captura del buzón o registro de notificación).
- [ ] Nota explícita: el Budget **solo avisa**, no detiene instancias; la terminación depende del controller.

## 6. Locust

- [x] `loadtest/results/fases.log` con la corrida del 2026-12-02 (33,825 peticiones, 21 fallos).
- [ ] CSV/HTML `loadtest/results/locust-20261202-000340*` versionados. **No están en el repositorio.**
- [ ] Percentiles p50/p95/p99 verificables desde CSV. El README cita p95 1.3 s, pero no hay CSV versionado que lo respalde.
- [ ] Confirmar que el destino fue `http://localhost:8088` (incluido en `fases.log`).

## 7. Chaos con proxy integrado

- [ ] Ejecutar `chaos/run_chaos.ps1` con Traefik activo y guardar el JSON resultante.
- [ ] Confirmar `reverse_proxy` en `ok` (health en `:8088` + métricas en `:8082`).
- [ ] Confirmar `proxy_sin_backend_api` en `ok` al detener la API local sin nodos AWS.
- [ ] Versionar selectivamente el JSON de evidencia si el resultado es `ok`.

## 8. Documento final

- [ ] PDF final en inglés, 13–21 páginas sin portada, con las 7 secciones, post-mortem, topología y presentación.
- [x] Correlación documental Locust ↔ autoscaling (`docs/evidencia/2026-12-02-correlacion-locust-autoscaling.md`).
- [ ] Integrar capturas reales de las secciones 1–5 en el PDF.
- [ ] Actualizar `docs/reportes-milestones.md` y `docs/matriz-pruebas.md` con el estado final.
