# CCU4-FINAL · PaaS híbrido autoescalable · Grupo 3

Proyecto final de Cloud Computing (CETYS). Construimos una mini-PaaS que corre en local con **Floci** y, cuando sube el tráfico, crece sola hacia **AWS**. Cuando el tráfico baja, termina esos recursos de forma automática.

La aplicación de ejemplo es un **sistema de pedidos para una cafetería**: los clientes ven el menú y hacen pedidos, y cada pedido genera un recibo en segundo plano.

---

## Equipo y roles

| Integrante | Rol | Responsabilidades en todo el proyecto |
|---|---|---|
| **Emilio** | Team Leader · Controller Developer · Infrastructure Engineer (AWS) | Despliegue en Floci, scripts de AWS con boto3 (crear, configurar y terminar instancias sin usar la consola) y el auto-scaler ("The Brain": umbrales, cooldown y drenado de nodos) |
| **Jesús** | DevOps & Automation Engineer · Infrastructure Engineer (ruteo) | Pipeline de CI/CD con GitHub Actions, validación automática, registry (GHCR), rolling update en Floci y reverse proxy con ruteo dinámico |
| **Carlos** | Application & Serverless Architect | Microservicios (frontend y API stateless), Postgres y Redis, Dockerfiles, docker-compose y la función Lambda |
| **Johana** | Site Reliability Engineer · Documentación | Monitoreo (Prometheus y Grafana), prueba de carga con Locust, chaos engineering, IAM policy, Budget Alarm, reportes de milestones y PDF final |

---

## Estructura del proyecto

```
ccu4-final-grupo4/        # el nombre del repo se queda así (lo usa la etiqueta Project de AWS)
├── .github/
│   └── workflows/
│       └── ci.yml          # Pipeline: validación, prueba de humo, build y push a GHCR  → Jesús
├── api/                    # API en FastAPI: código, tests y Dockerfile                 → Carlos
├── web/                    # Frontend servido con Nginx y su Dockerfile                 → Carlos
├── infra/
│   ├── floci/              # Despliegue en Floci (ECS)                                  → Emilio
│   │   ├── compose.yaml    #   levanta Floci
│   │   ├── *-task.json     #   task definitions de postgres, redis, api y web
│   │   └── deploy.bat      #   despliega los 4 servicios
│   ├── aws/                # Scripts de boto3 e IAM policy                              → Emilio / Johana
│   │   └── aws_nodes.py    #   crea, lista y termina nodos en AWS
│   ├── lambda/             # Función que genera los recibos                             → Carlos
│   ├── controller/         # Auto-scaler ("The Brain")                     (Fase 3)     → Emilio
│   ├── proxy/              # Reverse proxy con ruteo dinámico              (Fase 3)     → Jesús
│   └── monitoring/         # Prometheus y Grafana                          (Fase 3)     → Johana
├── loadtest/               # Scripts de Locust                             (Fase 4)     → Johana
├── docs/
│   ├── api.md              # Contrato de la API (endpoints y JSON)
│   └── evidencia/          # Capturas para el reporte, con fecha y hora
├── docker-compose.yml      # Levanta todo el stack en local                             → Carlos
├── .env.example            # Valores de prueba (sí se sube; el pipeline lo usa)
└── README.md
```

Las carpetas marcadas con una fase se crean cuando llegue esa fase.

**Reglas:**
- **La API y el web son stateless.** Nada de guardar sesiones, carritos ni datos en memoria del contenedor. Todo va a Postgres o a Redis. Si un contenedor se reinicia, no se debe perder nada.
- **Nunca subir credenciales.** Las llaves de AWS y los passwords van en un `.env` (que está en el `.gitignore`), en variables de entorno de tu terminal o en los Secrets de GitHub. Las llaves de AWS se comparten por mensaje privado, nunca en el repo ni en el chat del equipo.
- **Todo cambio entra por Pull Request a `main`.** Un push a `main` dispara el pipeline.

---

## La aplicación: pedidos de cafetería

| Servicio | Tecnología | Qué hace |
|---|---|---|
| **web** | Nginx | Página para ver el menú, hacer un pedido y consultar su estado |
| **api** | FastAPI (Python) | Recibe los pedidos, calcula el total, los guarda en Postgres y usa Redis como cache del menú (60 s) |
| **postgres** | PostgreSQL 16 | Base de datos con el menú, los pedidos y sus productos |
| **redis** | Redis 7 | Cache |
| **lambda** *(Fase 2)* | AWS Lambda | Genera el recibo de cada pedido de forma asíncrona y lo guarda en S3 |

Endpoints principales (el detalle está en [`docs/api.md`](docs/api.md)):

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/menu` | Lista los productos del menú |
| `POST` | `/orders` | Crea un pedido |
| `GET` | `/orders/{id}` | Consulta un pedido |
| `GET` | `/health` | Revisión de salud, para el proxy y el controller |

Puertos:

| Servicio | Puerto en el host | Puerto del contenedor |
|---|---|---|
| web | 3000 | 8080 |
| api | 8000 | 8000 |
| postgres | 5432 | 5432 |
| redis | 6379 | 6379 |

Ojo para el proxy y los nodos de AWS: Nginx escucha en el **8080** dentro del contenedor, no en el 3000.

---

## Cómo correrlo

### En local con Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

- Web: http://localhost:3000
- API: http://localhost:8000/health

### En Floci (ECS)

Apaga primero el `docker compose` de arriba para que no choquen los puertos.

```cmd
docker compose -f infra/floci/compose.yaml up -d
infra\floci\deploy.bat
curl http://localhost:8000/health
```

- Consola de Floci: http://localhost:4566/_floci/ui (sección ECS → cluster `cafeteria`)
- Los paquetes de GHCR deben ser públicos para que Floci los pueda descargar.

### Scripts de AWS

```cmd
set AWS_ENDPOINT_URL=
set AWS_DEFAULT_REGION=us-east-2
set AWS_ACCESS_KEY_ID=<tu llave>
set AWS_SECRET_ACCESS_KEY=<tu llave secreta>
python infra/aws/aws_nodes.py launch
python infra/aws/aws_nodes.py list
python infra/aws/aws_nodes.py terminate
```

El `set AWS_ENDPOINT_URL=` vacío es obligatorio si antes usaste Floci en esa terminal. Si no, el script le habla a Floci y no a AWS.

### Nodos híbridos y controller

Para que los nodos de AWS se conecten a Postgres y Redis locales por Tailscale, crea `infra\aws\env.local.bat` (está en el `.gitignore`; **nunca se sube**):

```bat
set AWS_ENDPOINT_URL=
set "AWS_REGION=us-east-2"
set "AWS_ACCESS_KEY_ID=..."
set "AWS_SECRET_ACCESS_KEY=..."
set "TS_AUTHKEY=tskey-auth-..."
set "LOCAL_TAILNET_IP=100.x.x.x"
set "DB_USER=..."
set "DB_PASSWORD=..."
set "DB_NAME=..."
```

> **Importante: `DB_USER`, `DB_PASSWORD` y `DB_NAME` deben coincidir exactamente con `POSTGRES_USER`, `POSTGRES_PASSWORD` y `POSTGRES_DB` de `infra/floci/postgres-task.json`** (y con el `DATABASE_URL` de `api-task.json`). Si no coinciden, el nodo de AWS llega a Postgres por Tailscale pero falla con `password authentication failed`, su `/health` nunca da 200 y el controller lo termina a los 5 minutos. El script trae valores por defecto (`cafe` / `cafeteria`) que **no** coinciden con las task definitions, así que **siempre define `DB_USER` y `DB_NAME`** en `env.local.bat`. Si cambias el usuario o el password de Postgres en Floci, actualiza también `env.local.bat`.

Requisitos en la máquina local: Tailscale instalado y con sesión iniciada (`tailscale ip -4` da tu `LOCAL_TAILNET_IP`), y una regla de firewall que deje entrar a los puertos 5432 y 6379 solo desde la red de Tailscale (`100.64.0.0/10`).

```cmd
call infra\aws\env.local.bat
python infra\controller\controller.py
```

---

## Milestone 1 (25%): base y pipeline ✅

- **Emilio**
  - [x] Crear el repo y la estructura de carpetas
  - [x] Escribir el contrato de la API en `docs/api.md`
  - [x] Probar Floci con una imagen de ejemplo
  - [x] Desplegar el stack en Floci con las imágenes de GHCR
- **Jesús**
  - [x] Pipeline que valida el código, hace una prueba de humo, construye las imágenes de `api` y `web` y las sube a GHCR
- **Carlos**
  - [x] API stateless con Postgres y Redis, incluyendo `/health`
  - [x] Frontend que consume la API
  - [x] Dockerfiles y `docker-compose.yml`
- **Johana**
  - [x] IAM policy que solo permita instancias Free Tier (t2.micro y t3.micro) — creada en AWS como `CCU4-RestrictEC2MicroInstances`; evidencia 14:40. Falta adjuntarla a un principal y probar la denegación
  - [x] Budget Alarm de $1.00 en AWS — creado como `CCU4-Budget-1USD`; evidencia 14:47 con umbral y notificación configurada. Falta confirmar entrega del correo
  - [ ] Capturas del pipeline, de GHCR y del dashboard de Floci en `docs/evidencia/` — pipeline, GHCR por logs y AWS obtenidos; falta el dashboard de Floci
  - [x] Reporte del Milestone 1 — `docs/reporte-milestone-1.md`
  - [x] Borrador del diagrama de arquitectura — `docs/arquitectura.md`

---

## Milestone 2 (50%): APIs de AWS y serverless

**Qué piden:**
1. Una función serverless (Lambda) desplegada y disparada por un evento de la app, dentro del Free Tier.
2. Un script que cree una VM en AWS, obtenga su IP pública y la termine por API, **sin usar la consola web**.
3. Capturas de la terminal con las llamadas a AWS y de los logs de la Lambda.

**Tareas:**

- **Johana** *(va primero: los demás necesitan sus credenciales)*
  - [ ] IAM policy para el usuario de los scripts: `ec2:RunInstances` solo con `t2.micro` y `t3.micro`, más `ec2:Describe*`, `ec2:TerminateInstances`, `ec2:CreateTags`, `ec2:CreateSecurityGroup`, `ec2:AuthorizeSecurityGroupIngress` y `ssm:GetParameter`. Bloquear RDS, Redshift y ElastiCache
  - [ ] Usuario para la Lambda con permisos de Lambda, SQS, S3 y CloudWatch Logs
  - [ ] Budget Alarm de $1.00 con aviso por correo (captura para la Fase 4)
  - [ ] Repartir las llaves de acceso por mensaje privado
  - [ ] Guardar la policy en `infra/aws/iam-policy.json`
  - [ ] Capturas en `docs/evidencia/` y reporte del Milestone 2
- **Emilio**
  - [x] Probar `infra/aws/aws_nodes.py` en AWS: crear un nodo t3.micro, obtener su IP y terminarlo
  - [x] Captura de la terminal con las horas de creación y terminación
  - [x] Confirmar con `list` que no queda ningún nodo vivo
  - [x] Decidir cómo se conectan los nodos de AWS con Postgres y Redis locales (decidido: Tailscale), para el Milestone 3
- **Carlos**
  - [ ] Cola SQS y bucket S3 para los recibos
  - [ ] Lambda en `infra/lambda/` que lee la cola, genera el recibo y lo guarda en S3
  - [ ] `POST /orders` manda un mensaje a la cola con los datos del pedido
  - [ ] `GET /orders/{id}` revisa en S3 si el recibo ya existe y regresa `receipt_status` y `receipt_url`
  - [ ] Captura de los logs de la Lambda en CloudWatch tras crear un pedido
- **Jesús**
  - [ ] Rolling update automático en Floci al hacer push a `main` (pendiente de la Actividad 1.3). Requiere un self-hosted runner en la máquina donde corre Floci (la de Emilio) y un paso con `aws ecs update-service --force-new-deployment`
  - [ ] Empezar el diseño del reverse proxy con ruteo dinámico (`infra/proxy/`)

**Nota sobre la Lambda:** corre en AWS y la base de datos vive en la red local, así que la Lambda no puede escribir en Postgres. Por eso guarda el recibo en S3, y la API es la que consulta S3 para saber si ya está listo.

---

## Milestone 3 (75%): el controller ("The Brain")

**Qué piden:**
1. El controller lee telemetría (peticiones, CPU) y, al pasar el umbral, llama a los scripts de AWS para crear nodos.
2. El load balancer agrega los nodos nuevos a su pool sin cortar conexiones.
3. Evidencia: capturas de Grafana/Prometheus y de la tabla de ruteo del proxy actualizándose.

**Estado:** el controller, el proxy y la conexión híbrida ya funcionan (prueba del 2 de diciembre: scale-out a 2 nodos y scale-in a 0). Falta conectar el monitoreo al despliegue de Floci y tomar las capturas.

- **Emilio**
  - [x] `infra/controller/controller.py`: lee las peticiones/s de Traefik; scale-out > 30 rps, scale-in < 10 rps, 3 lecturas seguidas, cooldown de 120 s, drenado de 30 s
  - [x] Conexión híbrida con Tailscale: los nodos de AWS usan Postgres y Redis locales
  - [x] Plan B del proxy (`proxy_config_server.py`): en Windows Traefik no detectaba cambios de archivo
  - [x] El frontend de Floci usa el proxy (`API_URL=http://localhost:8088`)
  - [ ] PR `feat/controller` fusionado
- **Johana**
  - [x] Conectar el monitoreo al despliegue de Floci (ya no apunta al stack de docker compose):
    - `app_exporter`: `PROBE_TARGETS=health=http://host.docker.internal:8088/health,menu=http://host.docker.internal:8088/menu`
    - Se quitó la dependencia de la red `ccu4-final-grupo4_default` (no existe si solo corre Floci) y se usa `host.docker.internal` + `host-gateway`
    - `targets.d/reverse-proxy.json`: `[{"targets": ["host.docker.internal:8082"], "labels": {"componente": "reverse-proxy"}}]`
    - `targets.d/controller.json`: `[{"targets": ["host.docker.internal:9103"], "labels": {"componente": "controller"}}]`
  - [x] Paneles en Grafana: peticiones/s del proxy (`sum(rate(traefik_entrypoint_requests_total{entrypoint="web"}[1m]))`), nodos de AWS (`ccu4_controller_aws_nodes`), servidores del pool sanos (`traefik_service_server_up`) y latencia (23 paneles)
  - [ ] Capturas de Grafana durante una corrida con scale-out y scale-in
- **Jesús**
  - [ ] **Revisar el rolling update.** El 2 de diciembre, al cambiar el `API_URL` del web, `aws ecs update-service --force-new-deployment` registró la revisión nueva pero **Floci no reemplazó el contenedor** (siguió el de hace 2 horas). Solo funcionó borrando y volviendo a crear el servicio:
    ```cmd
    aws ecs delete-service --cluster cafeteria --service web --force
    aws ecs create-service --cluster cafeteria --service-name web --task-definition cafeteria-web --desired-count 1
    ```
    El job `deploy-floci` usa `update-service`, así que probablemente tampoco reemplaza nada. Ajustarlo para que borre y recree los servicios `api` y `web` (antes de recrear, el contenedor viejo debe haberse ido para liberar el puerto), o documentar la limitación en el reporte. La Actividad 1.3 pide el rolling update
  - [x] Plan B del proxy activado por Emilio: en Windows, Traefik **no detectaba** los cambios de `dynamic/aws-nodes.yml` (Docker Desktop no avisa de cambios en archivos montados). Se agregó el HTTP provider en `traefik.yml` y `infra/proxy/proxy_config_server.py`, que entrega la lista de nodos en `:8090/aws-nodes`; Traefik la consulta cada 5 s. `proxy_nodes.py` no cambió. El pool activo ahora se llama `api-pool-http@http` (prioridad 200)
  - [ ] Captura del dashboard de Traefik (`http://127.0.0.1:8089/dashboard/`) con `api-pool-http@http` mostrando un nodo de AWS en el pool, y de la respuesta de `http://127.0.0.1:8089/api/http/services`
  - [ ] Sección del reporte sobre el proxy, incluyendo por qué se usó el plan B
- **Carlos**
  - [ ] Captura de los logs de la Lambda en CloudWatch tras crear un pedido (task 5)
  - [ ] Opcional para la demo: recibos desde Floci. La API necesita `RECEIPTS_QUEUE_URL`, `RECEIPTS_BUCKET` y llaves mínimas sin subirlas al repo (por ejemplo, que `deploy.bat` las tome de variables de la terminal)

---

## Milestone 4 (100%): prueba de carga, resiliencia y documentación

**Qué piden:**
1. Burst test: un pico de tráfico hace que el controller cree nodos en AWS y actualice el proxy solo.
2. Scale-in test: al parar el tráfico, el controller termina los nodos.
3. Evidencia: gráficas de Locust alineadas con las horas de creación y terminación en AWS, y captura de la Budget Alarm.
4. El PDF final `CCU4-FinalProject-3.pdf` (en inglés), de 13 a 21 páginas sin la portada, con las 7 secciones, el post-mortem y el diagrama de topología. La presentación va al final del mismo PDF.

**Corrida de referencia (2 de diciembre, hora UTC):**

| Hora | Evento |
|---|---|
| 08:03:40 | Empieza Locust (hacia el proxy, `localhost:8088`) |
| 08:04:45 | SCALE_OUT (77 rps) |
| 08:06:30 | Nodo 1 en el proxy |
| 08:08:30 | SCALE_OUT (63 rps) |
| 08:10:15 | Nodo 2 en el proxy |
| 08:12:25 → 08:13:27 | SCALE_IN: nodo 2 drenado y terminado |
| 08:15:28 → 08:16:30 | SCALE_IN: nodo 1 drenado y terminado |

Locust: 33,825 peticiones, 21 fallos (0.06%), mediana 35 ms, p95 1.3 s. Archivos: `infra/controller/events.csv` y `loadtest/results/fases.log`. **Ojo:** los CSV/HTML `loadtest/results/locust-20261202-000340*` no están versionados; la mediana y p95 no se pueden verificar desde el repositorio. Correlación y hallazgos: [`docs/evidencia/2026-12-02-correlacion-locust-autoscaling.md`](docs/evidencia/2026-12-02-correlacion-locust-autoscaling.md). Checklist de capturas: [`docs/checklist-evidencia-m4.md`](docs/checklist-evidencia-m4.md).

### Plan del miércoles 2 de diciembre

| Hora | Qué | Quién |
|---|---|---|
| Antes de las 3PM | Grafana conectado al despliegue de Floci (ver Milestone 3) | Johana |
| 3PM | **Corrida de evidencia** (todos conectados): Emilio corre el controller y Locust; cada quien toma sus capturas (tabla de abajo) | Todos |
| 6PM | Cada quien entrega su sección del reporte, en inglés, a Johana | Todos |
| 6PM – 9PM | Integrar el PDF y las diapositivas | Johana y Carlos |
| 9PM – 10:30PM | Revisión final | Emilio |
| Antes de las 11PM | Entrega de `CCU4-FinalProject-3.pdf` | Johana |

### Capturas de la corrida de evidencia

Con `-DurationSustained 240` para que ningún nodo pase de 10 minutos. Todas con la hora visible.

| Captura | Quién |
|---|---|
| Terminal del controller con `SCALE_OUT`, `ADDED`, `SCALE_IN` y `TERMINATED` | Emilio |
| `python infra\aws\aws_nodes.py list` con los nodos vivos y al final sin nodos | Emilio |
| Grafana: peticiones/s, nodos de AWS y servidores sanos del pool durante el pico y la bajada | Johana |
| Consola de EC2 (us-east-2) con las instancias creándose y terminando (tapar el número de cuenta) | Johana |
| Dashboard de Traefik con `api-pool-http@http` mostrando los nodos de AWS, y luego sin ellos | Jesús |
| Frontend haciendo un pedido durante el pico (F12 → Network, peticiones a `localhost:8088`) | Carlos |

### Secciones del reporte (en inglés)

| # | Sección | Páginas | Quién | Qué lleva |
|---|---|---|---|---|
| 1 | Cover | 1 | Johana | Curso, CCU4-FINAL, título, nombres completos, matrículas, profesor y fecha |
| 2 | Executive Summary & Topology | 2-3 | Emilio (resumen) y Johana (diagrama) | Visión general y decisiones de arquitectura. **Diagrama corregido** en tres zonas (GitHub, local/Floci y AWS), con el proxy como entrada, el túnel de Tailscale, el controller, el monitoreo y Lambda/SQS/S3 |
| 3 | Phase 1: Baseline & CI/CD | 3-4 | Carlos (app) y Jesús (CI/CD) | Microservicios stateless, Docker, pipeline, GHCR y rolling update. Capturas del pipeline, del registry y del dashboard de Floci |
| 4 | Phase 2: AWS APIs & Serverless | 2-3 | Emilio (scripts) y Carlos (Lambda) | `aws_nodes.py`, IAM que rechaza t3.small, y la Lambda con SQS y S3. Capturas de la terminal y de los logs de CloudWatch |
| 5 | Phase 3: Scaling Algorithm & Telemetry | 3-4 | Emilio (controller), Jesús (proxy) y Johana (monitoreo) | Umbrales, lecturas seguidas, cooldown y drenado, con **fragmentos de código del control loop**; conexión híbrida; proxy y plan B; capturas de Grafana y de la tabla de ruteo |
| 6 | Phase 4: Load Testing & Cost Management | 2-4 | Johana | **Gráfica de Locust con líneas verticales en las horas de `events.csv`**, captura de la Budget Alarm, chaos test y costo de la prueba |
| 7 | Technical Post-Mortem & References | 2-3 | Emilio, con 3 o 4 notas de cada quien | Latencia híbrida, retrasos del ruteo dinámico y manejo de estado. Referencias en APA 7: cada quien agrega las fuentes que usó (documentación de Traefik, AWS, Tailscale, Locust, Prometheus, etc.) |
| — | Presentación (al final del PDF) | 10-12 diapositivas | Carlos, con 1 o 2 diapositivas de cada quien | Problema, arquitectura, una por fase, resultados de la prueba y cierre con la demo |

**Puntos del post-mortem que ya salieron:**
- Latencia híbrida: ~64 ms de ida y vuelta Ohio–Mexicali por consulta a la base de datos; la mediana fue 35 ms, pero desde el p75 sube a cientos de ms.
- Estado: la Lambda y los nodos de AWS no pueden llegar a la base de datos local; se resolvió con S3 para los recibos y Tailscale para los nodos.
- Ruteo dinámico: Traefik no detectaba cambios de archivo en Windows; se pasó a consultar la config por HTTP cada 5 s (hasta 5 s de retraso al agregar o quitar un nodo).
- Métrica de escalado: con usuarios fijos en Locust, más nodos no suben las peticiones/s, por eso se creó un segundo nodo; una métrica por nodo o por latencia sería mejor.
- Arranque de un nodo: ~1.5 min hasta estar sano.
- Floci pierde su estado al reiniciarse y `update-service` no reemplaza tareas.
- Región: us-east-1 bloqueada por AWS Organizations; se usó us-east-2.

---

## Demo (viernes 4 de diciembre, 4PM)

Orden para levantar todo en la máquina de Emilio:
1. Docker Desktop abierto
2. `docker compose -f infra/floci/compose.yaml up -d` y, si Floci se reinició, `infra\floci\deploy.bat`
3. `docker compose -f infra/proxy/docker-compose.yml up -d`
4. Terminal 1: `python infra\proxy\proxy_config_server.py`
5. Verificar: `curl http://localhost:8000/health` y `curl http://localhost:8088/health`
6. Terminal 2: `call infra\aws\env.local.bat` (no está en el repo; los datos de Postgres deben coincidir con `postgres-task.json`) y `python infra\controller\controller.py`
7. Terminal 3 (PowerShell): `.\loadtest\run_loadtest.ps1 -TargetHost http://localhost:8088 -DurationSustained 240 -DurationRecovery 300`
8. Mostrar en vivo: Grafana, el dashboard de Traefik y la consola de EC2 en us-east-2
9. Al final: `python infra\aws\aws_nodes.py list` debe decir que no hay nodos activos

## Fechas

| Fecha | Meta |
|---|---|
| Vie 27 nov | ✅ Milestone 1: app en Floci y pipeline en verde |
| Sáb 28 – Dom 29 nov | ✅ Milestone 2: scripts de AWS y Lambda |
| Lun 30 nov – Mar 1 dic | Milestone 3: controller y proxy ✅ (falta monitoreo conectado a Floci) |
| Mié 2 dic, 3PM | Corrida de evidencia y capturas |
| **Mié 2 dic, 11PM** | **Entrega del PDF** `CCU4-FinalProject-3.pdf` |
| **Vie 4 dic, 4PM** | **Presentación y demo en vivo por Zoom** (cámaras prendidas) |

---

## Monitoreo, carga y resiliencia (Johana)

Documentación: [`docs/guia-aws.md`](docs/guia-aws.md), [`docs/evidencia/2026-11-27-1440-aws-iam-budget.md`](docs/evidencia/2026-11-27-1440-aws-iam-budget.md), [`docs/guia-monitoreo.md`](docs/guia-monitoreo.md), [`docs/guia-grafana.md`](docs/guia-grafana.md), [`docs/guia-locust.md`](docs/guia-locust.md) y [`docs/guia-chaos.md`](docs/guia-chaos.md).

```bash
python infra/aws/verify.py
cd infra/monitoring
cp .env.example .env
# Definir GF_SECURITY_ADMIN_PASSWORD solo en .env local
docker compose -f docker-compose.monitoring.yml up -d --build
cd ../..
powershell -ExecutionPolicy Bypass -File ./loadtest/run_loadtest.ps1
powershell -ExecutionPolicy Bypass -File ./chaos/run_chaos.ps1
```

El monitoreo ya no necesita `docker compose up` en la raíz: usa `host.docker.internal` para Traefik (`:8082` métricas, `:8088` salud) y el controller (`:9103`). Prometheus: `http://localhost:9090` · Grafana: `http://localhost:3001`. Las instancias AWS solo se crean con autorización y deben vivir de 5 a 10 minutos.

Verificación real del 2026-11-27: 3 targets `up`, 14,076 peticiones de Locust con 0 fallos, 8 escenarios `ok` (`reverse_proxy` pendiente entonces) y capturas IAM/Budget. Detalle: [`docs/evidencia/2026-11-27-1314-stack-monitoreo-carga-chaos.md`](docs/evidencia/2026-11-27-1314-stack-monitoreo-carga-chaos.md) y [`docs/evidencia/2026-11-27-1440-aws-iam-budget.md`](docs/evidencia/2026-11-27-1440-aws-iam-budget.md).

Corrida híbrida del 2026-12-02: 33,825 peticiones, 21 fallos (0.06 %), dos scale-out y dos scale-in correlacionados; el nodo 1 vivió 11 min 25 s (excede el límite). Detalle: [`docs/evidencia/2026-12-02-correlacion-locust-autoscaling.md`](docs/evidencia/2026-12-02-correlacion-locust-autoscaling.md).

## Recordatorios

- Tomen capturas de todo con **fecha y hora visibles**. Las de Locust deben coincidir con las de creación y terminación de instancias en AWS.
- Anoten los problemas que les salgan (estado, latencia, ruteo). Los vamos a necesitar para el post-mortem.
- Las instancias de AWS solo deben vivir de 5 a 10 minutos. Al terminar cualquier prueba corran `python infra/aws/aws_nodes.py list`, y si algo se queda prendido, avisen.