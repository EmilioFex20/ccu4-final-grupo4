# Lambda de recibos (`ccu4-receipts`)

Flujo: `POST /orders` → SQS `ccu4-orders` → Lambda → S3 `receipts/` → `GET /orders/{id}`.

| Configuración | Valor |
|---|---|
| Región | `us-east-2` |
| Runtime | Python 3.13 |
| Handler | `lambda_function.lambda_handler` |
| Timeout | 30 s |
| Variables | `RECEIPTS_BUCKET`, `RECEIPTS_PREFIX=receipts/` |

La Lambda solo usa `boto3`, que ya viene en el runtime, así que el paquete es un solo archivo.
La cola, el bucket, los logs y el rol de ejecución ya existen y no se crean desde aquí.
La conexión SQS → Lambda se configura después de desplegar la función.
