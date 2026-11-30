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

# Lo que corre el nodo al arrancar: instala Docker y levanta la API.
# En el Milestone 3 hay que cambiar DATABASE_URL y REDIS_URL por direcciones
# que el nodo de AWS pueda alcanzar (la base de datos vive en la red local).
USER_DATA = f"""#!/bin/bash
dnf install -y docker
systemctl enable --now docker
docker run -d --restart unless-stopped -p {APP_PORT}:8000 \\
  -e DATABASE_URL="postgresql://USUARIO:PASSWORD@HOST_DB:5432/NOMBRE_DB" \\
  -e REDIS_URL="redis://HOST_REDIS:6379" \\
  ghcr.io/emiliofex20/ccu4-final-grupo4/api:latest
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


def launch(instance_type: str = INSTANCE_TYPE) -> None:
    log(f"Creando nodo {instance_type} en {REGION}...")
    instance = ec2.run_instances(
        ImageId=latest_ami(),
        InstanceType=instance_type,
        MinCount=1,
        MaxCount=1,
        SecurityGroupIds=[ensure_security_group()],
        UserData=USER_DATA,
        TagSpecifications=[
            {"ResourceType": "instance", "Tags": [PROJECT_TAG, {"Key": "Name", "Value": "ccu4-burst-node"}]},
            {"ResourceType": "volume", "Tags": [PROJECT_TAG]},
        ],
    )["Instances"][0]
    instance_id = instance["InstanceId"]
    log(f"Instancia solicitada: {instance_id}. Esperando a que esté en running...")

    ec2.get_waiter("instance_running").wait(InstanceIds=[instance_id])
    desc = ec2.describe_instances(InstanceIds=[instance_id])["Reservations"][0]["Instances"][0]
    ip = desc.get("PublicIpAddress", "(sin IP pública)")
    log(f"Nodo listo: {instance_id}  IP pública: {ip}")
    print(ip)  # última línea = la IP, para que el controller la pueda leer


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
        log(f"{n['InstanceId']}  {n['InstanceType']}  {n['State']['Name']}  "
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
            launch(args.type)
        elif args.cmd == "list":
            list_nodes()
        else:
            terminate(args.instance_id)
    except Exception as e:  # muestra errores de permisos de forma legible
        log(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
