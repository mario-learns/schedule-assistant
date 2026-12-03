"""Lambda entry point. Two kinds of events arrive here:

1. An incoming text, delivered by SNS from AWS End User Messaging SMS.
2. A reminder that is due, delivered by EventBridge Scheduler.
"""

import json
import logging
from datetime import datetime

import assistant
import calendar_api
import config
import family
import reminders
import texting

logging.getLogger().setLevel(logging.INFO)
log = logging.getLogger(__name__)

YES_WORDS = {"yes", "y", "yep", "yeah", "yup", "ok", "okay", "confirm", "send", "do it", "👍"}
NO_WORDS = {"no", "n", "nope", "cancel", "nevermind", "never mind"}


def handler(event, context):
    if event.get("type") == "reminder":
        return handle_reminder(event)
    for record in event.get("Records", []):
        sms = json.loads(record["Sns"]["Message"])
        handle_text(sms["originationNumber"], sms["messageBody"], context)


def handle_reminder(event: dict) -> None:
    for phone in event["phones"]:
        texting.send_text(phone, event["message"])


def handle_text(phone: str, body: str, context) -> None:
    sender = family.get_member(phone)
    if sender is None:
        # Not on the family list: ignore quietly (no reply costs, no spam).
        log.warning("Ignoring text from unknown number %s", phone)
        return

    try:
        reply = _respond(sender, body.strip(), context)
    except Exception:
        log.exception("Failed to handle text from %s", sender["name"])
        reply = "Sorry, something went wrong on my end. Please try again in a minute."
    texting.send_text(phone, reply)


def _respond(sender: dict, body: str, context) -> str:
    phone = sender["phone"]
    pending = family.get_pending(phone)
    word = body.lower().strip(" .!")

    # A quick YES / NO answers the waiting question without needing the AI.
    if pending and word in YES_WORDS:
        family.clear_pending(phone)
        return _carry_out(sender, pending, context)
    if pending and word in NO_WORDS:
        family.clear_pending(phone)
        return "OK, cancelled."

    members = family.all_members()
    result = assistant.run(sender, body, members, pending)
    log.info("Tools used: %s", result.tool_log)
    if result.queued_action:
        family.save_pending(phone, result.queued_action)
    return result.reply


def _carry_out(sender: dict, action: dict, context) -> str:
    """Do the thing the sender just said YES to."""
    others = [m for m in family.all_members() if m["phone"] != sender["phone"]]

    if action["type"] == "create_event":
        calendar_api.create_event(
            title=action["title"], start=action["start"], end=action.get("end"),
            all_day=action.get("all_day", False),
            location=action.get("location"), notes=action.get("notes"),
        )
        when = _friendly_time(action["start"], action.get("all_day", False))
        where = f" at {action['location']}" if action.get("location") else ""
        note = f"📅 {sender['name']} added {action['title']}, {when}{where}. It's on the family calendar."
        for member in others:
            texting.send_text(member["phone"], note)
        return f"Done! {action['title']} is on the family calendar and I texted {_count(others)}."

    if action["type"] == "send_reminder":
        if action["recipients"] == "everyone":
            phones = [sender["phone"]] + [m["phone"] for m in others]
        else:
            phones = [sender["phone"]]
        reminders.schedule_reminder(
            action["send_at"], action["message"], phones, context.invoked_function_arn
        )
        who = "everyone" if action["recipients"] == "everyone" else "you"
        return f"Got it. I'll text {who} {_friendly_time(action['send_at'], False)}."

    return "Hmm, I lost track of what that was. Could you ask again?"


def _friendly_time(value: str, all_day: bool) -> str:
    when = datetime.fromisoformat(value)
    if all_day or len(value) <= 10:
        return f"{when:%a %b %-d}"
    return f"{when:%a %b %-d at %-I:%M %p}"


def _count(people: list) -> str:
    return "1 person" if len(people) == 1 else f"{len(people)} people"
