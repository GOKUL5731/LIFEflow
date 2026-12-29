import re
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo


WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "ten": 10,
}


@dataclass
class TemporalResult:
    due_at: datetime | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    recurrence: str | None = None
    dependency: dict | None = None
    ambiguities: list[str] = field(default_factory=list)
    confidence: dict = field(default_factory=lambda: {"date": 0.0, "time": 0.0, "recurrence": 0.0})


def next_weekday(now: datetime, weekday: int) -> datetime:
    days = (weekday - now.weekday()) % 7
    if days == 0:
        days = 7
    return now + timedelta(days=days)


def local_now(timezone: str = "Asia/Kolkata") -> datetime:
    try:
        return datetime.now(ZoneInfo(timezone)).replace(tzinfo=None)
    except:
        # Fallback to UTC if timezone not available
        return datetime.utcnow()


def parse_number(value: str) -> int:
    if value.isdigit():
        return int(value)
    lowered = value.lower()
    if lowered in NUMBER_WORDS:
        return NUMBER_WORDS[lowered]
    # Handle small numbers that might not be in the dictionary
    if lowered == "ten":
        return 10
    raise ValueError(f"Unknown number word: {value}")


def parse_time(lowered: str) -> tuple[time | None, list[str], float]:
    if "evening" in lowered:
        return time(18, 0), [], 0.65
    if "morning" in lowered:
        return time(9, 0), [], 0.65
    if "afternoon" in lowered:
        return time(15, 0), [], 0.65
    match = re.search(r"\b(?:at|before|by)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b|\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", lowered)
    if not match:
        return None, ["Time was not specified."] if any(day in lowered for day in WEEKDAYS) else [], 0.0
    hour = int(match.group(1) or match.group(4))
    minute = int(match.group(2) or match.group(5) or 0)
    meridiem = match.group(3) or match.group(6)
    if meridiem == "pm" and hour < 12:
        hour += 12
    if meridiem == "am" and hour == 12:
        hour = 0
    if meridiem is None:
        return time(hour, minute), ["Time has no AM/PM marker; interpretation may be ambiguous."], 0.55
    return time(hour, minute), [], 0.85 if meridiem else 0.7


def understand_time(text: str, now: datetime | None = None, timezone: str = "Asia/Calcutta") -> TemporalResult:
    now = now or local_now(timezone)
    lowered = text.lower()
    result = TemporalResult()
    base: datetime | None = None

    every_match = re.search(r"\bevery\s+(?:(second)\s+)?(monday|tuesday|wednesday|thursday|friday|saturday|sunday|month|year|annually)\b", lowered)
    if every_match:
        if every_match.group(1):
            result.recurrence = f"EVERY_SECOND_{every_match.group(2).upper()}"
        else:
            unit = every_match.group(2)
            result.recurrence = "YEARLY" if unit in {"year", "annually"} else ("MONTHLY" if unit == "month" else f"WEEKLY:{unit.upper()}")
        result.confidence["recurrence"] = 0.9

    dep_match = re.search(r"\b(\d+|one|two|three|four|five|six|seven)\s+days?\s+(before|after)\s+(?:the\s+)?([a-z0-9 ]+?)(?:\.|$)", lowered)
    if dep_match and not any(day in dep_match.group(3) for day in WEEKDAYS):
        offset = parse_number(dep_match.group(1))
        if dep_match.group(2) == "before":
            offset = -offset
        result.dependency = {"target": dep_match.group(3).strip(), "offset_days": offset}
        result.ambiguities.append("Reminder depends on a future known deadline and was not assigned an independent date.")
        return result

    relative_match = re.search(r"\b(?:in|after)\s+(\d+|one|two|three|four|five|six|seven|ten)\s+(second|seconds|minute|minutes|day|days|week|weeks)\b", lowered)
    if relative_match:
        amount = parse_number(relative_match.group(1))
        unit = relative_match.group(2)
        if unit.startswith("second"):
            base = now + timedelta(seconds=amount)
        elif unit.startswith("minute"):
            base = now + timedelta(minutes=amount)
        elif unit.startswith("week"):
            base = now + timedelta(weeks=amount)
        else:  # days
            base = now + timedelta(days=amount)
    elif "tomorrow" in lowered:
        base = now + timedelta(days=1)
    elif "yesterday" in lowered:
        base = now - timedelta(days=1)
    elif "today" in lowered:
        base = now
    elif "next month" in lowered:
        base = now + timedelta(days=30)
    elif "next week" in lowered:
        base = now + timedelta(days=7)
    else:
        for name, index in WEEKDAYS.items():
            if re.search(rf"\bnext\s+{name}\b", lowered):
                first = next_weekday(now, index)
                base = first + timedelta(days=7) if first.date() == (now + timedelta(days=1)).date() else first
                result.ambiguities.append(f"'next {name.title()}' interpreted as {base.date().isoformat()}.")
                break
            if re.search(rf"\b(this\s+)?{name}\b", lowered):
                days = (index - now.weekday()) % 7
                base = now + timedelta(days=days)
                if days == 0 and "next" not in lowered:
                    result.ambiguities.append(f"'{name.title()}' is today in the configured timezone.")
                break

    if base is None:
        return result

    parsed_time, warnings, confidence = parse_time(lowered)
    result.ambiguities.extend(warnings)
    result.confidence["date"] = 0.85
    result.confidence["time"] = confidence
    if parsed_time is None:
        result.due_at = base.replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        result.due_at = base.replace(hour=parsed_time.hour, minute=parsed_time.minute, second=0, microsecond=0)
    return result


def extract_due_at(text: str, now: datetime | None = None) -> tuple[datetime | None, list[str]]:
    result = understand_time(text, now)
    return result.due_at, result.ambiguities
