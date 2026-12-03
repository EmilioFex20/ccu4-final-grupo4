# Diagrama de arquitectura

Actualizado al 2026-12-02 con controller, Traefik y monitoreo integrados. La Lambda de Carlos sigue pendiente.

```mermaid
flowchart LR
    Cliente[Cliente web / Locust] -->|:8088| Proxy[Traefik v3 · Jesús]
    Cliente -->|:3000| Web[web: Nginx]
    Web -->|API_URL :8088| Proxy

    subgraph Local[Floci / stack local]
        Proxy -->|sin nodos AWS| API[api: FastAPI :8000]
        API --> PG[(Postgres 16 · pgdata)]
        API --> Redis[(Redis 7 · cache /menu)]
    end

    subgraph AWS[AWS · Emilio]
        Controller[controller.py] -->|boto3 RunInstances t2/t3.micro| EC2[Instancias EC2 5-10 min]
        Controller -->|TerminateInstances| EC2
        IAM[IAM Policy · Johana] -.->|limita tipo y región| Controller
        Budget[Budget 1 USD · Johana] -.->|notifica| Email[Correo del equipo]
    end

    Proxy -->|pool api-pool-http| EC2
    EC2 -->|Tailscale| PG
    EC2 -->|Tailscale| Redis
    Controller -->|consulta RPS :8082| Proxy
    ProxyConfig[proxy_config_server.py · :8090] -->|lista de nodos| Proxy

    subgraph Observability[Observabilidad · Johana]
        Exporter[app-exporter + docker-exporter] -->|scrape :9101/:9102| Prom[Prometheus :9090 + 12 reglas]
        Prom --> Grafana[Grafana :3001 · 23 paneles]
        Prom -->|scrape :8082| Proxy
        Prom -->|scrape :9103| Controller
        Exporter -->|/health, /menu vía :8088| Proxy
        Exporter -->|Docker Engine API| Local
    end

    Lambda[Lambda planeada · Carlos] -.->|recibos| S3[(S3 planeado)]
    API -.->|evento pendiente| Lambda
```

## Contratos integrados

| Componente | Integrante | Contrato real |
|---|---|---|
| Controller | Emilio | Métricas en `host.docker.internal:9103`: `ccu4_controller_rps`, `ccu4_controller_aws_nodes`, `ccu4_controller_scale_out_total`, `ccu4_controller_scale_in_total` |
| Reverse proxy | Jesús | Traefik en `:8088` (salud), `:8082` (métricas) y `:8089` (dashboard); pool `api-pool-http@http` |
| Lambda | Carlos | Pendiente: evento `order created` y formato del recibo |

Las líneas punteadas (`-.->`) representan integraciones no verificadas o dependencias externas. El monitoreo corre en contenedores separados y llega al host por `host.docker.internal`; no comparte la red Compose de la aplicación.
