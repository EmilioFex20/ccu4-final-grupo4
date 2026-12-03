# Contratos de integración con el equipo

Responsable: Johana. Este documento evita que el monitoreo, la carga o el chaos modifiquen responsabilidades de Emilio, Jesús o Carlos.

| Componente | Responsable | Estado en el repositorio | Contrato que necesita Johana | Efecto hoy |
|---|---|---|---|---|
| API y endpoints `/health`, `/menu`, `/orders` | Carlos | Implementados y verificados por el pipeline | Ninguno para sondas; el tráfico real se mide en Traefik, no en la API | Se miden sondas de disponibilidad y tráfico real del proxy |
| `docker-compose.yml` y Dockerfiles | Carlos | Implementados y estables | Ninguno; el monitoreo ya no usa la red de la app | Compose de monitoreo es independiente y no se editó el original |
| Reverse proxy | Jesús | Implementado (Traefik v3) | Métricas en `host.docker.internal:8082` y salud en `:8088` | Job `reverse-proxy` apunta a `host.docker.internal:8082` |
| Pipeline y GHCR | Jesús | Implementado y en verde | Ninguno; no se tocó `ci.yml` | Evidencia de pipeline y push obtenida de logs |
| Floci | Emilio | Desplegado para la corrida híbrida | Mantener Traefik y controller accesibles desde el host | Monitoreo corre aparte y usa `host.docker.internal` |
| Scripts AWS boto3 y controller | Emilio | Implementados (`infra/controller/`, `infra/aws/`) | Métricas en `host.docker.internal:9103` | Paneles y alertas de nodos/RPS/scale-out/scale-in disponibles |
| IAM policy del auto-scaler | Johana + Emilio | Creada en AWS como `CCU4-RestrictEC2MicroInstances`/`CCU4-Milestone2-Script-Policy`; no adjuntada | El controller debe pasar `InstanceType` explícito y operar en `us-east-2`; además debe adjuntarse la política | Si Emilio necesita otro tipo/región, se coordina cambio de política |
| Budget de 1 USD | Johana | Creado en AWS como `CCU4-Budget-1USD`; 1.00 USD mensuales y alerta configurada | Emilio debe terminar instancias; el budget solo avisa | Falta captura de gasto final y confirmación de correo entregado |
| Lambda y recibos | Carlos | Aún no existe | Definir el evento `order created` para extender Locust con esa ruta | No se simula el evento |

## Reglas que se respetaron

- No se agregó `/metrics` a `api/app/main.py`: sería una modificación directa de Carlos. El tráfico real se obtiene de Traefik.
- No se creó un proxy propio ni se cambió el flujo HTTP: pertenece a Jesús.
- No se escribieron scripts boto3 ni se crearon instancias: pertenece a Emilio y requiere autorización.
- No se eliminaron archivos, volúmenes ni contenedores de los demás integrantes.
- Los `targets.d/*.json` usan solo los puertos confirmados (`8082` proxy, `9103` controller); no hay destinos inventados.
- Las validaciones locales (Compose, JSON, promtool) se reportan separadas de la corrida de integración real con AWS.
