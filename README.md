# CCU4-FINAL · PaaS híbrido autoescalable · Grupo 4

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
ccu4-final-grupo4/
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
  - [ ] Probar `infra/aws/aws_nodes.py` en AWS: crear un nodo t3.micro, obtener su IP y terminarlo
  - [ ] Captura de la terminal con las horas de creación y terminación
  - [ ] Confirmar con `list` que no queda ningún nodo vivo
  - [ ] Decidir cómo se conectan los nodos de AWS con Postgres y Redis locales (propuesta: VPN con Tailscale), para el Milestone 3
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

## Fechas

| Fecha | Meta |
|---|---|
| Vie 27 nov | ✅ Milestone 1: app en Floci y pipeline en verde |
| Sáb 28 – Dom 29 nov | Milestone 2: scripts de AWS y Lambda |
| Lun 30 nov | Milestone 3: controller, monitoreo y proxy integrados |
| Mar 1 dic | Prueba de carga final y capturas |
| **Mié 2 dic, 11PM** | **Entrega del PDF** `CCU4-FinalProject-4.pdf` |
| **Vie 4 dic, 4PM** | **Presentación y demo en vivo por Zoom** (cámaras prendidas) |

---

## Monitoreo, carga y resiliencia (Johana)

Documentación: [`docs/guia-aws.md`](docs/guia-aws.md), [`docs/evidencia/2026-11-27-1440-aws-iam-budget.md`](docs/evidencia/2026-11-27-1440-aws-iam-budget.md), [`docs/guia-monitoreo.md`](docs/guia-monitoreo.md), [`docs/guia-grafana.md`](docs/guia-grafana.md), [`docs/guia-locust.md`](docs/guia-locust.md) y [`docs/guia-chaos.md`](docs/guia-chaos.md).

```bash
python infra/aws/verify.py
docker compose up -d --build
cd infra/monitoring
cp .env.example .env
# Definir GF_SECURITY_ADMIN_PASSWORD solo en .env local
docker compose -f docker-compose.monitoring.yml up -d --build
cd ../..
powershell -ExecutionPolicy Bypass -File ./loadtest/run_loadtest.ps1
powershell -ExecutionPolicy Bypass -File ./chaos/run_chaos.ps1
```

Prometheus: `http://localhost:9090` · Grafana: `http://localhost:3001`. Las instancias AWS solo se crean con autorización y viven de 5 a 10 minutos.

Verificación real del 2026-11-27: 3 targets `up` en Prometheus, 14,076 peticiones de Locust con 0 fallos, chaos con 8 escenarios `ok` (`reverse_proxy` pendiente de Jesús) y capturas reales de la política IAM y del budget en AWS. Detalle local: [`docs/evidencia/2026-11-27-1314-stack-monitoreo-carga-chaos.md`](docs/evidencia/2026-11-27-1314-stack-monitoreo-carga-chaos.md). Detalle AWS: [`docs/evidencia/2026-11-27-1440-aws-iam-budget.md`](docs/evidencia/2026-11-27-1440-aws-iam-budget.md).

## Recordatorios

- Tomen capturas de todo con **fecha y hora visibles**. Las de Locust deben coincidir con las de creación y terminación de instancias en AWS.
- Anoten los problemas que les salgan (estado, latencia, ruteo). Los vamos a necesitar para el post-mortem.
- Las instancias de AWS solo deben vivir de 5 a 10 minutos. Al terminar cualquier prueba corran `python infra/aws/aws_nodes.py list`, y si algo se queda prendido, avisen.
