"""ccu4-receipts: reads orders from SQS and writes one receipt per order to S3."""
import json
import os
from decimal import Decimal

import boto3

BUCKET = os.environ["RECEIPTS_BUCKET"]
PREFIX = os.environ.get("RECEIPTS_PREFIX", "receipts/")
s3 = boto3.client("s3")


def build_receipt(order: dict) -> str:
    lines = [
        "CAFETERIA - RECIBO",
        "",
        f"Pedido:  #{order['order_id']}",
        f"Cliente: {order['customer_name']}",
        f"Fecha:   {order['created_at']} (UTC)",
        "",
    ]
    for item in order["items"]:
        price = Decimal(item["unit_price"])
        subtotal = price * item["quantity"]
        lines.append(f"{item['quantity']} x {item['name']} @ ${price:.2f} = ${subtotal:.2f}")
    lines += ["", f"TOTAL: ${Decimal(order['total']):.2f} MXN", ""]
    return "\n".join(lines)


def lambda_handler(event, context):
    # If anything fails we let the error out: SQS then delivers the batch again.
    # Writing the same key twice is harmless.
    for record in event["Records"]:
        order = json.loads(record["body"])
        key = order["receipt_key"]
        if not key.startswith(PREFIX):
            raise ValueError("receipt_key is outside the receipts prefix")
        s3.put_object(
            Bucket=BUCKET,
            Key=key,
            Body=build_receipt(order).encode("utf-8"),
            ContentType="text/plain; charset=utf-8",
        )
        # The customer's name is deliberately left out of the logs.
        print(f"Receipt generated: order={order['order_id']} message={record['messageId']} s3://{BUCKET}/{key}")
    return {"processed": len(event["Records"])}
