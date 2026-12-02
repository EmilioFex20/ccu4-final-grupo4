"""
Aprovisionamiento de nodos en AWS por API (Actividad 2.1).

Uso:
    python aws_nodes.py launch            # crea un nodo t3.micro y muestra su IP pública
    python aws_nodes.py launch --type t3.small   # prueba: la IAM policy debe rechazarlo
    python aws_nodes.py list              # lista los nodos del proyecto que siguen vivos
    python aws_nodes.py terminate         # termina todos los nodos del proyecto
    python aws_nodes.py terminate i-0abc  # termina un nodo específico

Credenciales: se leen de las variables de entorno AWS_ACCESS_KEY_ID y
AWS_SECRET_ACCESS_KEY (nunca se guardan en el repo).
IMPORTANTE: si en esa terminal definiste AWS_ENDPOINT_URL para Floci, bórrala
antes (en cmd: `set AWS_ENDPOINT_URL=`), o boto3 le hablará a Floci y no a AWS.
"""

import argparse
import os
import sys
from datetime import datetime, timezone

import boto3

REGION = os.getenv("AWS_REGION", "us-east-2")  # Ohio: us-east-1 está bloqueada en la cuenta
INSTANCE_TYPE = "t3.micro"            # Free Tier; la IAM policy rechaza cualquier otro tipo
PROJECT_TAG = {"Key": "Project", "Value": "ccu4-final-grupo4"}  # debe coincidir con la IAM policy
SG_NAME = "ccu4-final-nodes"
APP_PORT = 8000
AMI_PARAM = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"

# --- Conexión híbrida (Milestone 3) -----------------------------------------
# Los nodos de AWS entran a la red privada de Tailscale del equipo y desde ahí
# alcanzan Postgres y Redis, que siguen corriendo en la máquina local (Floci).
# Todo se lee de variables de entorno; nada de esto se guarda en el repo.
#   TS_AUTHKEY        auth key de Tailscale (reutilizable + efímera)
#   LOCAL_TAILNET_IP  IP de Tailscale de la máquina local (tailscale ip -4)
#   DB_PASSWORD       password de Postgres (el mismo del despliegue en Floci)
#   DB_USER, DB_NAME  opcionales; por defecto cafe / cafeteria
#   RECEIPTS_QUEUE_URL, RECEIPTS_BUCKET, RECEIPTS_REGION y
#   RECEIPTS_AWS_ACCESS_KEY_ID / RECEIPTS_AWS_SECRET_ACCESS_KEY (opcionales):
#   llaves mínimas de la API para los recibos (NO son las de ccu4-scripts).
# Si falta TS_AUTHKEY, el nodo se crea sin conexión híbrida (como en el Milestone 2).
API_IMAGE = "ghcr.io/emiliofex20/ccu4-final-grupo4/api:latest"


def build_user_data(node_name: str) -> str:
    """Script que corre el nodo al arrancar: Docker, Tailscale y la API."""
    base = "#!/bin/bash\nset -e\ndnf install -y docker\nsystemctl enable --now docker\n"
    ts_key = os.getenv("TS_AUTHKEY")
    if not ts_key:
        return base + f"docker run -d --restart unless-stopped -p {APP_PORT}:8000 {API_IMAGE}\n"

    local_ip = os.environ["LOCAL_TAILNET_IP"]
    receipts_env = "".join(
        f'  -e {dst}="{os.environ[src]}" \\\n'
        for src, dst in [
            ("RECEIPTS_QUEUE_URL", "RECEIPTS_QUEUE_URL"),
            ("RECEIPTS_BUCKET", "RECEIPTS_BUCKET"),
            ("RECEIPTS_REGION", "RECEIPTS_REGION"),
            ("RECEIPTS_AWS_ACCESS_KEY_ID", "AWS_ACCESS_KEY_ID"),
            ("RECEIPTS_AWS_SECRET_ACCESS_KEY", "AWS_SECRET_ACCESS_KEY"),
        ]
        if os.getenv(src)
    )
    db_user = os.getenv("DB_USER", "cafe")
    db_name = os.getenv("DB_NAME", "cafeteria")
    db_pass = os.environ["DB_PASSWORD"]
    return base + f"""curl -fsSL https://tailscale.com/install.sh | sh
systemctl enable --now tailscaled
tailscale up --authkey={ts_key} --hostname={node_name}
docker run -d --restart unless-stopped --network host \\
  -e DATABASE_URL="postgresql://{db_user}:{db_pass}@{local_ip}:5432/{db_name}" \\
  -e REDIS_URL="redis://{local_ip}:6379" \\
{receipts_env}  {API_IMAGE}
"""


ec2 = boto3.client("ec2", region_name=REGION)
ssm = boto3.client("ssm", region_name=REGION)


def log(msg: str) -> None:
    """Imprime con hora UTC, para correlacionar después con las gráficas de Locust."""
    print(f"[{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC] {msg}", flush=True)


def latest_ami() -> str:
    return ssm.get_parameter(Name=AMI_PARAM)["Parameter"]["Value"]


def ensure_security_group() -> str:
    """Busca el security group del proyecto o lo crea en la VPC por defecto."""
    found = ec2.describe_security_groups(
        Filters=[{"Name": "group-name", "Values": [SG_NAME]}]
    )["SecurityGroups"]
    if found:
        return found[0]["GroupId"]

    vpc_id = ec2.describe_vpcs(Filters=[{"Name": "isDefault", "Values": ["true"]}])["Vpcs"][0]["VpcId"]
    sg_id = ec2.create_security_group(
        GroupName=SG_NAME,
        Description="Nodos de burst del proyecto CCU4-FINAL",
        VpcId=vpc_id,
            TagSpecifications=[{"ResourceType": "security-group", "Tags": [PROJECT_TAG]}],
    )["GroupId"]
    ec2.authorize_security_group_ingress(
        GroupId=sg_id,
        IpPermissions=[{
            "IpProtocol": "tcp", "FromPort": APP_PORT, "ToPort": APP_PORT,
            "IpRanges": [{"CidrIp": "0.0.0.0/0", "Description": "API"}],
        }],
    )
    log(f"Security group creado: {sg_id}")
    return sg_id


def launch(instance_type: str = INSTANCE_TYPE) -> dict:
    hybrid = bool(os.getenv("TS_AUTHKEY"))
    if hybrid and not (os.getenv("LOCAL_TAILNET_IP") and os.getenv("DB_PASSWORD")):
        raise RuntimeError("Con TS_AUTHKEY también hay que definir LOCAL_TAILNET_IP y DB_PASSWORD")
    node_name = f"ccu4-node-{datetime.now(timezone.utc):%m%d-%H%M%S}"
    log(f"Creando nodo {instance_type} en {REGION} ({'con' if hybrid else 'sin'} conexión híbrida)...")
    instance = ec2.run_instances(
        ImageId=latest_ami(),
        InstanceType=instance_type,
        MinCount=1,
        MaxCount=1,
        SecurityGroupIds=[ensure_security_group()],
        UserData=build_user_data(node_name),
        TagSpecifications=[
            {"ResourceType": "instance", "Tags": [PROJECT_TAG, {"Key": "Name", "Value": node_name}]},
            {"ResourceType": "volume", "Tags": [PROJECT_TAG]},
        ],
    )["Instances"][0]
    instance_id = instance["InstanceId"]
    log(f"Instancia solicitada: {instance_id}. Esperando a que esté en running...")

    ec2.get_waiter("instance_running").wait(InstanceIds=[instance_id])
    desc = ec2.describe_instances(InstanceIds=[instance_id])["Reservations"][0]["Instances"][0]
    ip = desc.get("PublicIpAddress", "(sin IP pública)")
    log(f"Nodo listo: {instance_id}  IP pública: {ip}")
    if hybrid:
        log(f"En 1-2 minutos aparecerá en Tailscale como '{node_name}'. "
            f"Prueba: curl http://{node_name}:{APP_PORT}/health")
    return {"instance_id": instance_id, "name": node_name, "public_ip": ip, "hybrid": hybrid}


def project_instances() -> list[dict]:
    reservations = ec2.describe_instances(Filters=[
        {"Name": f"tag:{PROJECT_TAG['Key']}", "Values": [PROJECT_TAG["Value"]]},
        {"Name": "instance-state-name", "Values": ["pending", "running", "stopping", "stopped"]},
    ])["Reservations"]
    return [i for r in reservations for i in r["Instances"]]


def list_nodes() -> None:
    nodes = project_instances()
    if not nodes:
        log("No hay nodos activos del proyecto.")
        return
    for n in nodes:
        name = next((t["Value"] for t in n.get("Tags", []) if t["Key"] == "Name"), "-")
        log(f"{n['InstanceId']}  {name}  {n['InstanceType']}  {n['State']['Name']}  "
            f"IP: {n.get('PublicIpAddress', '-')}  creado: {n['LaunchTime']:%H:%M:%S}")


def terminate(instance_id: str | None) -> None:
    ids = [instance_id] if instance_id else [n["InstanceId"] for n in project_instances()]
    if not ids:
        log("No hay nodos que terminar.")
        return
    log(f"Terminando: {', '.join(ids)}")
    ec2.terminate_instances(InstanceIds=ids)
    ec2.get_waiter("instance_terminated").wait(InstanceIds=ids)
    log("Nodos terminados.")


def main() -> None:
    if os.getenv("AWS_ENDPOINT_URL"):
        log(f"Aviso: AWS_ENDPOINT_URL={os.environ['AWS_ENDPOINT_URL']} (se usará ese endpoint, no AWS real)")

    parser = argparse.ArgumentParser(description="Nodos de burst en AWS")
    sub = parser.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("launch")
    l.add_argument("--type", default=INSTANCE_TYPE, help="tipo de instancia (default t3.micro)")
    sub.add_parser("list")
    t = sub.add_parser("terminate")
    t.add_argument("instance_id", nargs="?")
    args = parser.parse_args()

    try:
        if args.cmd == "launch":
            node = launch(args.type)
            print(node["name"] if node["hybrid"] else node["public_ip"])  # última línea
        elif args.cmd == "list":
            list_nodes()
        else:
            terminate(args.instance_id)
    except Exception as e:  # muestra errores de permisos de forma legible
        log(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()