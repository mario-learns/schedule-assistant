"""Reminders originate from a one-time EventBridge schedule that calls this Lambda later.

When the schedule fires, the Lambda receives the payload below as its event
and texts the message to each phone number.
"""

import json
import uuid
from datetime import datetime

import boto3

import config

_scheduler = boto3.client("scheduler")


def schedule_reminder(send_at: str, message: str, phones: list[str], function_arn: str) -> None:
    """`send_at` is a local time like 2026-12-24T17:00 in the family time zone."""
    when = datetime.fromisoformat(send_at).replace(tzinfo=None, second=0, microsecond=0)
    payload = {"type": "reminder", "message": message, "phones": phones}
    _scheduler.create_schedule(
        Name=f"reminder-{uuid.uuid4().hex[:12]}",
        GroupName=config.SCHEDULE_GROUP,
        ScheduleExpression=f"at({when.isoformat()})",
        ScheduleExpressionTimezone=config.TIMEZONE_NAME,
        FlexibleTimeWindow={"Mode": "OFF"},
        ActionAfterCompletion="DELETE",  # tidy up after it fires
        Target={
            "Arn": function_arn,
            "RoleArn": config.SCHEDULER_ROLE_ARN,
            "Input": json.dumps(payload),
        },
    )
