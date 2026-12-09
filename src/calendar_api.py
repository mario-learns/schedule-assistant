"""This module interacts with the Google Calendar API to add events to the shared family calendar and list what's coming up.

Signs in to Google with Workload Identity Federation: no Google key is
stored anywhere. The Lambda proves who it is with its own AWS role (the
short-lived credentials Lambda puts in its environment), Google swaps that
for a short-lived token for the family service account, and the calendar is
shared with that service account's email address.
"""

from datetime import date, datetime, timedelta
from functools import lru_cache

from google.auth import aws
from google.auth.transport.requests import AuthorizedSession

import config

_API = "https://www.googleapis.com/calendar/v3/calendars"
_SCOPES = ["https://www.googleapis.com/auth/calendar.events"]


def credential_config() -> dict:
    """The Google "credential configuration" for an AWS workload.

    This is the same JSON that Google Cloud's "Download config" button gives
    you. None of it is secret, so it's built here from the template's
    parameters instead of being stored as a file.
    """
    audience = (
        f"//iam.googleapis.com/projects/{config.GOOGLE_PROJECT_NUMBER}/locations/global/"
        f"workloadIdentityPools/{config.GOOGLE_POOL_ID}/providers/{config.GOOGLE_PROVIDER_ID}"
    )
    return {
        "type": "external_account",
        "audience": audience,
        "subject_token_type": "urn:ietf:params:aws:token-type:aws4_request",
        "token_url": "https://sts.googleapis.com/v1/token",
        "service_account_impersonation_url": (
            "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/"
            f"{config.GOOGLE_SERVICE_ACCOUNT}:generateAccessToken"
        ),
        "credential_source": {
            # Lambda sets AWS_REGION and the AWS_ACCESS_KEY_ID /
            # AWS_SECRET_ACCESS_KEY / AWS_SESSION_TOKEN variables, which
            # google-auth reads directly.
            "environment_id": "aws1",
            "regional_cred_verification_url": (
                "https://sts.{region}.amazonaws.com?Action=GetCallerIdentity&Version=2011-06-15"
            ),
        },
    }


@lru_cache(maxsize=1)
def _session() -> AuthorizedSession:
    creds = aws.Credentials.from_info(credential_config(), scopes=_SCOPES)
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
    """Events from now until `days` from now, simplified for the model to read."""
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
