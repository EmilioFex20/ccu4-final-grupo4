"""Receipts: the API sends each order to SQS; a Lambda writes the receipt to S3.

If RECEIPTS_QUEUE_URL or RECEIPTS_BUCKET is empty, the feature is off and the
API works without AWS (local development, CI).
"""
import json
import logging
import os
from datetime import timezone
from functools import lru_cache

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

log = logging.getLogger("uvicorn.error")

REGION = os.getenv("RECEIPTS_REGION") or "us-east-2"
QUEUE_URL = os.getenv("RECEIPTS_QUEUE_URL", "")
BUCKET = os.getenv("RECEIPTS_BUCKET", "")
PREFIX = os.getenv("RECEIPTS_PREFIX") or "receipts/"
ENABLED = bool(QUEUE_URL and BUCKET)
LINK_SECONDS = 3600


@lru_cache
def client(service: str):
    # The endpoint is set explicitly so that AWS_ENDPOINT_URL (used for Floci)
    # can't redirect these calls to the local emulator.
    options = {"connect_timeout": 2, "read_timeout": 3, "retries": {"total_max_attempts": 2}}
    if service == "s3":
        options.update(signature_version="s3v4", s3={"addressing_style": "virtual"})
    return boto3.client(
        service,
        region_name=REGION,
        endpoint_url=f"https://{service}.{REGION}.amazonaws.com",
        config=Config(**options),
    )


def receipt_key(order_id: int, created_at) -> str:
    # Order ids restart in every database (laptop, Floci...) but they all share
    # one bucket, so the exact creation time keeps the names from colliding.
    stamp = created_at.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    return f"{PREFIX}order-{order_id}-{stamp}.txt"


def publish_order(message: dict) -> None:
    """Send the order to SQS. A failure here never cancels the saved order."""
    if not ENABLED:
        return
    try:
        client("sqs").send_message(QueueUrl=QUEUE_URL, MessageBody=json.dumps(message))
        log.info("Order %s sent to the receipts queue", message["order_id"])
    except (BotoCoreError, ClientError) as exc:
        log.error("Could not send order %s to SQS: %s", message["order_id"], exc)


def find_receipt(key: str):
    """Return a temporary download link if the receipt exists, otherwise None."""
    if not ENABLED:
        return None
    try:
        s3 = client("s3")
        s3.head_object(Bucket=BUCKET, Key=key)
        # The bucket stays private: this signed link expires after one hour.
        return s3.generate_presigned_url(
            "get_object", Params={"Bucket": BUCKET, "Key": key}, ExpiresIn=LINK_SECONDS
        )
    except ClientError as exc:
        # 404 = not generated yet. Without s3:ListBucket, S3 answers 403 instead.
        if exc.response.get("Error", {}).get("Code") != "404":
            log.warning("Could not check receipt %s: %s", key, exc)
    except BotoCoreError as exc:
        log.warning("Could not check receipt %s: %s", key, exc)
    return None
