"""The AI part: ask Claude .

How it works:
1. Send Claude the text plus a list of tools it may use.
2. Claude either answers, or asks us to run a tool (e.g. list_upcoming).
3. We run the tool, send the result back, and repeat until Claude answers.

Tools that would message other people (create_event, send_reminder) do NOT
act right away. They only *queue* the action; app.py carries it out after the
sender replies YES.
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache

from anthropic import AnthropicBedrockMantle, BetaFallbackState, BetaRefusalFallbackMiddleware

import calendar_api
import config

log = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 6

TOOLS = [
    {
        "name": "create_event",
        "description": (
            "Queue a new event for the shared family calendar. Everyone in the family is texted "
            "about it once the sender confirms. Does not create anything until the sender replies "
            "YES. Calling it again replaces the queued event."
        ),
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Short event name, e.g. 'Grandma's birthday dinner'."},
                "start": {"type": "string", "description": "Local start time, ISO format: 2026-12-24T18:00. For all-day events just the date: 2026-12-24."},
                "end": {"type": "string", "description": "Local end time or last date, same format. Omit to default to 1 hour (or a single day)."},
                "all_day": {"type": "boolean", "description": "True for all-day events like birthdays or trips."},
                "location": {"type": "string"},
                "notes": {"type": "string", "description": "Extra details for the event description."},
            },
            "required": ["title", "start", "all_day"],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_upcoming",
        "description": "List events on the family calendar from now until a number of days ahead.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "days": {"type": "integer", "description": "How many days ahead to look, 1 to 60. Use 7 if unsure."},
            },
            "required": ["days"],
            "additionalProperties": False,
        },
    },
    {
        "name": "send_reminder",
        "description": (
            "Queue a reminder text to be sent later, to the whole family or just the sender. "
            "Does not schedule anything until the sender replies YES."
        ),
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "The reminder text, written to the recipients."},
                "send_at": {"type": "string", "description": "Local time to send, ISO format: 2026-12-24T17:00."},
                "recipients": {"type": "string", "enum": ["everyone", "me"]},
            },
            "required": ["message", "send_at", "recipients"],
            "additionalProperties": False,
        },
    },
]


@dataclass
class Result:
    reply: str
    queued_action: dict | None = None  # set when Claude queued something needing YES
    tool_log: list = field(default_factory=list)


@lru_cache(maxsize=1)
def _client() -> AnthropicBedrockMantle:
    # If the main model declines a request, the SDK retries it on the fallback model.
    return AnthropicBedrockMantle(
        aws_region=config.AWS_REGION,
        middleware=[BetaRefusalFallbackMiddleware([{"model": config.FALLBACK_MODEL_ID}])],
    )


def _system_prompt(sender: dict, members: list[dict], pending: dict | None) -> str:
    now = datetime.now(config.TIMEZONE)
    names = ", ".join(sorted(m["name"] for m in members))
    prompt = f"""You are the {config.FAMILY_NAME} family assistant. Family members reach you by text message (SMS).

Right now it is {now:%A, %B %-d, %Y, %-I:%M %p} ({config.TIMEZONE_NAME}).
You are texting with {sender['name']}. The family: {names}.

What you can do:
- Put events on the shared family calendar (create_event). Everyone gets a text about it.
- Say what's coming up on the calendar (list_upcoming).
- Schedule reminder texts for the family or the sender (send_reminder).

How to reply:
- Plain text only, no markdown. Keep it short: one to three sentences, under 300 characters when you can.
- Work out relative dates ("next Friday", "tomorrow night") from today's date. Use the family time zone.
- If something important is missing, like the day or time of an event, ask one short question instead of guessing.
- create_event and send_reminder only queue the action. After queuing, repeat the key details back
  (what, when, who gets texted) and ask them to reply YES to confirm or NO to cancel. Never say it is already done.
- If they ask for something you can't do, say so briefly and mention what you can do."""
    if pending:
        prompt += f"""

{sender['name']} has an action waiting for their YES: {json.dumps(pending)}
If their new message changes it (a different time, say), call the same tool again with the updated details."""
    return prompt


def _check_time(value: str, field_name: str) -> datetime:
    when = datetime.fromisoformat(value)
    if when.tzinfo is None:
        when = when.replace(tzinfo=config.TIMEZONE)
    if len(value) > 10 and when < datetime.now(config.TIMEZONE):
        raise ValueError(f"{field_name} {value} is in the past")
    return when


def _run_tool(name: str, args: dict, result: Result) -> str:
    """Run one tool and return a short text result for Claude."""
    if name == "list_upcoming":
        days = max(1, min(int(args.get("days", 7)), 60))
        events = calendar_api.list_upcoming(days)
        return json.dumps(events) if events else f"No events in the next {days} days."

    if name == "create_event":
        _check_time(args["start"], "start")
        if args.get("end"):
            datetime.fromisoformat(args["end"])
        result.queued_action = {"type": "create_event", **args}
        return "Queued. Ask the sender to reply YES to add it and text the family, or NO to cancel."

    if name == "send_reminder":
        _check_time(args["send_at"], "send_at")
        result.queued_action = {"type": "send_reminder", **args}
        return "Queued. Ask the sender to reply YES to schedule it, or NO to cancel."

    raise ValueError(f"Unknown tool {name}")


def run(sender: dict, text: str, members: list[dict], pending: dict | None = None) -> Result:
    """Turn one incoming text into a reply (and maybe a queued action)."""
    result = Result(reply="")
    messages = [{"role": "user", "content": text}]

    # One fallback state per conversation keeps follow-up turns on whichever
    # model accepted the first one.
    with BetaFallbackState():
        for _ in range(MAX_TOOL_ROUNDS):
            response = _client().beta.messages.create(
                model=config.MODEL_ID,
                max_tokens=4000,
                # Thinking is on automatically; low effort keeps texts fast and cheap.
                output_config={"effort": "low"},
                system=_system_prompt(sender, members, pending),
                tools=TOOLS,
                messages=messages,
            )

            if response.stop_reason == "refusal":
                result.reply = "Sorry, I can't help with that one."
                return result

            if response.stop_reason != "tool_use":
                result.reply = " ".join(b.text for b in response.content if b.type == "text").strip()
                break

            # Keep Claude's whole turn (including thinking) in the history.
            messages.append({"role": "assistant", "content": response.content})
            tool_results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                try:
                    output, is_error = _run_tool(block.name, block.input, result), False
                except Exception as exc:  # tell Claude what went wrong so it can fix it
                    log.warning("Tool %s failed: %s", block.name, exc)
                    output, is_error = f"Error: {exc}", True
                result.tool_log.append({"tool": block.name, "input": block.input, "error": is_error})
                tool_results.append({
                    "type": "tool_result", "tool_use_id": block.id,
                    "content": output, "is_error": is_error,
                })
            # All results for one turn go back together in one message.
            messages.append({"role": "user", "content": tool_results})
        else:
            result.reply = "Sorry, that took me too many steps. Could you try saying it a simpler way?"

    if not result.reply:
        result.reply = "Sorry, I didn't catch that. Could you say it another way?"
    if result.queued_action and "YES" not in result.reply.upper():
        result.reply += " Reply YES to confirm or NO to cancel."
    return result
