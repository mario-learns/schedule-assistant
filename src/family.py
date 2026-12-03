"""DynamoDB contains who is in the family, and which actions are waiting for a YES."""

import json
import time

import boto3

import config

_dynamodb = boto3.resource("dynamodb")
_members = _dynamodb.Table(config.FAMILY_TABLE)
_pending = _dynamodb.Table(config.PENDING_TABLE)


def get_member(phone: str) -> dict | None:
    """Return {"phone", "name", "email"?} for a family phone number, or None."""
    return _members.get_item(Key={"phone": phone}).get("Item")


def all_members() -> list[dict]:
    """Everyone in the family. A family is small, so a scan is fine."""
    return _members.scan().get("Items", [])


def save_pending(phone: str, action: dict) -> None:
    """Remember an action until the sender replies YES (or it expires)."""
    expires_at = int(time.time()) + config.PENDING_MINUTES * 60
    _pending.put_item(Item={"phone": phone, "action": json.dumps(action), "expires_at": expires_at})


def get_pending(phone: str) -> dict | None:
    item = _pending.get_item(Key={"phone": phone}).get("Item")
    # DynamoDB deletes expired items lazily, so check the time ourselves too.
    if not item or int(item["expires_at"]) < time.time():
        return None
    return json.loads(item["action"])


def clear_pending(phone: str) -> None:
    _pending.delete_item(Key={"phone": phone})
