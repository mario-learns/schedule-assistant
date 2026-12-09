"""Settings, read once from the Lambda's environment variables (set in template.yaml)."""

import os
from zoneinfo import ZoneInfo

FAMILY_TABLE = os.environ.get("FAMILY_TABLE", "family-members")
PENDING_TABLE = os.environ.get("PENDING_TABLE", "pending-actions")
GOOGLE_PROJECT_NUMBER = os.environ.get("GOOGLE_PROJECT_NUMBER", "")
GOOGLE_POOL_ID = os.environ.get("GOOGLE_POOL_ID", "family-assistant")
GOOGLE_PROVIDER_ID = os.environ.get("GOOGLE_PROVIDER_ID", "aws")
GOOGLE_SERVICE_ACCOUNT = os.environ.get("GOOGLE_SERVICE_ACCOUNT", "")
GOOGLE_CALENDAR_ID = os.environ.get("GOOGLE_CALENDAR_ID", "")
FAMILY_NAME = os.environ.get("FAMILY_NAME", "Family")
TIMEZONE_NAME = os.environ.get("FAMILY_TIMEZONE", "America/New_York")
TIMEZONE = ZoneInfo(TIMEZONE_NAME)
ORIGINATION_IDENTITY = os.environ.get("ORIGINATION_IDENTITY", "")
MODEL_ID = os.environ.get("MODEL_ID", "us.amazon.nova-2-lite-v1:0")
FALLBACK_MODEL_ID = os.environ.get("FALLBACK_MODEL_ID", "anthropic.claude-opus-4-8")
SCHEDULE_GROUP = os.environ.get("SCHEDULE_GROUP", "")
SCHEDULER_ROLE_ARN = os.environ.get("SCHEDULER_ROLE_ARN", "")
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")

# How long a "Reply YES" question stays open.
PENDING_MINUTES = 30
