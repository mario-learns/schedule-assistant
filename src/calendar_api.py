"""This module interacts with the Google Calendar API to add events to the shared family calendar and list what's coming up.

Signs in as a Google *service account* whose key JSON is stored in AWS
Secrets Manager. The family calendar must be shared with that service
account's email address.
"""

import json
from datetime import date, datetime, timedelta
from functools import lru_cache

import boto3
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

import config

_API = "https://www.googleapis.com/calendar/v3/calendars"
_SCOPES = ["https://www.googleapis.com/auth/calendar.events"]


@lru_cache(maxsize=1)
def _session() -> AuthorizedSession:
    secret = boto3.client("secretsmanager").get_secret_value(SecretId=config.GOOGLE_SECRET_ARN)
    info = json.loads(secret["SecretString"])
    creds = service_account.Credentials.from_service_account_info(info, scopes=_SCOPES)
    return AuthorizedSession(creds)


def _events_url() -> str:
    return f"{_API}/{config.GOOGLE_CALENDAR_ID}/events"


def create_event(title: str, start: str, end: str | None = None, all_day: bool = False,
                 location: str | None = None, notes: str | None = None) -> dict:
    """Create an event. `start`/`end` are local ISO times like 2026-12-24T18:00
    (or dates like 2026-12-24 when all_day is true). Returns Google's event JSON."""
    body: dict = {"summary": title}
    if location:
        body["location"] = location
    if notes:
        body["description"] = notes

    if all_day:
        first = date.fromisoformat(start[:10])
        last = date.fromisoformat(end[:10]) if end else first
        # Google's end date for all-day events is exclusive, hence +1 day.
        body["start"] = {"date": first.isoformat()}
        body["end"] = {"date": (last + timedelta(days=1)).isoformat()}
    else:
        begins = datetime.fromisoformat(start)
        ends = datetime.fromisoformat(end) if end else begins + timedelta(hours=1)
        tz = config.TIMEZONE_NAME
        body["start"] = {"dateTime": begins.replace(tzinfo=None).isoformat(), "timeZone": tz}
        body["end"] = {"dateTime": ends.replace(tzinfo=None).isoformat(), "timeZone": tz}

    resp = _session().post(_events_url(), json=body, timeout=15)
    resp.raise_for_status()
    return resp.json()


def list_upcoming(days: int = 7) -> list[dict]:
    """Events from now until `days` from now, simplified for Claude to read."""
    now = datetime.now(config.TIMEZONE)
    params = {
        "timeMin": now.isoformat(),
        "timeMax": (now + timedelta(days=days)).isoformat(),
        "singleEvents": "true",
        "orderBy": "startTime",
        "maxResults": "25",
        "timeZone": config.TIMEZONE_NAME,
    }
    resp = _session().get(_events_url(), params=params, timeout=15)
    resp.raise_for_status()
    events = []
    for item in resp.json().get("items", []):
        events.append({
            "title": item.get("summary", "(no title)"),
            "start": item["start"].get("dateTime") or item["start"].get("date"),
            "end": item["end"].get("dateTime") or item["end"].get("date"),
            "location": item.get("location"),
        })
    return events
