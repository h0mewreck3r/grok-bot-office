#!/usr/bin/env python3
"""Build office-data.json from a fleet snapshot. No network. No secrets.

  python3 scripts/build_office_data.py sample/fleet-12.json --out site/office-data.json --html site/index.html --canvas page/BotOffice.canvas.tsx
  python3 scripts/build_office_data.py snapshot.json --state /tmp/office-state.json

Room-watcher flags (used by scripts/room_watch.py, never by the bot's own refresh):
  --now now|ISO        place bots against this clock instead of the snapshot's nowIso
  --emit-rooms         print one JSON line {"bots": {id: {name, room, waiting, lastMs}}} and write nothing
  --rooms-only         write --out/--html/--canvas even when nothing changed, but never --state,
                       so the bot's next refresh still sees every change as CHANGED
  --bubble-override F  only with --rooms-only: JSON {"bubbles": {id: text}} replaces those bubbles
                       for this write only (the "Needs you" placeholder)

Prints CHANGED: no | CHANGED: usage-only | CHANGED: yes
Exit 0 on a valid snapshot. Exit 2 when the snapshot or settings are invalid.
A normal refresh that prints CHANGED: no does not rewrite the outputs.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

FLOOR_LIMIT = 20
SLOT_CAP = {"desk": 14, "screen": 10, "coffee": 9, "lounge": 7}
PALETTE = [
    "#22d3ee", "#f472b6", "#facc15", "#4ade80", "#a78bfa",
    "#60a5fa", "#2dd4bf", "#a3e635", "#e879f9", "#38bdf8",
    "#fda4af", "#c4b5fd", "#86efac", "#67e8f9", "#f9a8d4",
    "#bef264", "#93c5fd", "#5eead4", "#d8b4fe", "#fde68a",
]
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
SECRETISH = re.compile(
    r"(?i)(\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|\$\s?\d|\bapi[_-]?key\b|\bbearer\s+\S|sk-[a-z0-9]{8,}|ghp_[a-z0-9]|xox[baprs]-)"
)


class SnapshotError(ValueError):
    pass


def human_span(minutes: int) -> str:
    minutes = int(minutes)
    if minutes < 60:
        return "1 minute" if minutes == 1 else f"{minutes} minutes"
    if minutes % 60 == 0:
        hours = minutes // 60
        return "1 hour" if hours == 1 else f"{hours} hours"
    hours, mins = divmod(minutes, 60)
    return f"{hours} h {mins} min"


def room_rules(th: dict, open_minutes: int = 30) -> dict:
    w, s, c = th["workingMinutes"], th["screenMaxMinutes"], th["coffeeMaxMinutes"]
    return {
        "desk": {
            "name": "Desks",
            "color": "#38bdf8",
            "rule": (
                f"Working in the last {human_span(w)}, an open request in the last {human_span(open_minutes)}, "
                "or waiting on you"
            ),
        },
        "screen": {
            "name": "Screen room",
            "color": "#22d3ee",
            "rule": f"Active {human_span(w)} to {human_span(s)} ago",
        },
        "coffee": {
            "name": "Coffee bar",
            "color": "#fbbf24",
            "rule": f"Active {human_span(s)} to {human_span(c)} ago",
        },
        "lounge": {
            "name": "Lounge",
            "color": "#a78bfa",
            "rule": f"No activity for over {human_span(c)}",
        },
    }


def _hhmm(value: str, label: str) -> str:
    match = re.fullmatch(r"(\d{2}):(\d{2})", str(value).strip())
    if not match:
        raise SnapshotError(f"{label} must be HH:MM (24 hour), got {value!r}")
    hour, minute = int(match.group(1)), int(match.group(2))
    if hour > 23 or minute > 59:
        raise SnapshotError(f"{label} is not a real time: {value}")
    return f"{hour:02d}:{minute:02d}"


def _minutes(hhmm: str) -> int:
    hour, minute = hhmm.split(":")
    return int(hour) * 60 + int(minute)


def _req_int(value, label: str, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value:
        raise SnapshotError(f"{label} must be a whole number")
    number = int(value)
    if number < lo or number > hi:
        raise SnapshotError(f"{label} must be from {lo} to {hi}")
    return number


def validate_thresholds(raw) -> dict:
    if not isinstance(raw, dict):
        raise SnapshotError("thresholds must be an object")
    working = _req_int(raw.get("workingMinutes", 10), "workingMinutes", 1, 24 * 60)
    screen = _req_int(raw.get("screenMaxMinutes", 180), "screenMaxMinutes", 2, 14 * 24 * 60)
    coffee = _req_int(raw.get("coffeeMaxMinutes", 360), "coffeeMaxMinutes", 3, 14 * 24 * 60)
    if not (working < screen < coffee):
        raise SnapshotError(
            "Room windows must be strictly increasing so they do not overlap or leave a gap: "
            "workingMinutes < screenMaxMinutes < coffeeMaxMinutes. "
            "Desks use the working window (and anyone waiting on you). "
            "The screen room starts the moment the working window ends. "
            "The coffee bar starts the moment the screen room ends. "
            "The lounge is everything after the coffee bar."
        )
    return {
        "workingMinutes": working,
        "screenMaxMinutes": screen,
        "coffeeMaxMinutes": coffee,
    }


def validate_settings(raw) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    hosting = raw.get("hosting", "static")
    if hosting not in ("canvas", "static"):
        raise SnapshotError("hosting must be canvas or static")
    mode = raw.get("refreshMode", "ondemand")
    if mode not in ("ondemand", "timed", "scheduled"):
        raise SnapshotError("refreshMode must be ondemand, timed, or scheduled")
    privacy = raw.get("privacy", "private")
    if privacy not in ("private", "full"):
        raise SnapshotError("privacy must be private or full")
    timezone = raw.get("timezone") or "UTC"
    try:
        ZoneInfo(timezone)
    except Exception as exc:
        raise SnapshotError(f"Unknown time zone: {timezone}") from exc
    every = _req_int(raw.get("timedEveryHours", 4), "timedEveryHours", 1, 24)
    poll = _req_int(raw.get("pagePollMinutes", 1), "pagePollMinutes", 1, 120)
    open_request = _req_int(raw.get("openRequestWorkingMinutes", 30), "openRequestWorkingMinutes", 1, 24 * 60)
    waking = raw.get("wakingHours", None)
    if waking is not None:
        if not isinstance(waking, dict):
            raise SnapshotError("wakingHours must be an object with start and end, or null")
        start = _hhmm(waking.get("start", ""), "wakingHours.start")
        end = _hhmm(waking.get("end", ""), "wakingHours.end")
        if _minutes(start) >= _minutes(end):
            raise SnapshotError(
                "wakingHours must start before they end on the same day. "
                "A window that passes midnight is not supported. Use a schedule instead."
            )
        waking = {"start": start, "end": end}
    times = raw.get("scheduleTimes", [])
    if times is None:
        times = []
    if not isinstance(times, list):
        raise SnapshotError("scheduleTimes must be a list of HH:MM strings")
    times = [_hhmm(item, "scheduleTimes") for item in times]
    if len(set(times)) != len(times):
        raise SnapshotError("scheduleTimes has a duplicate")
    if mode == "scheduled" and not times:
        raise SnapshotError("scheduled refresh needs at least one scheduleTimes entry")
    days = raw.get("scheduleDays", DAYS)
    if not isinstance(days, list) or not days:
        raise SnapshotError("scheduleDays must be a non-empty list")
    bad = [d for d in days if d not in DAYS]
    if bad:
        raise SnapshotError(f"scheduleDays has unknown days: {bad}")
    home = raw.get("homeHref") or None
    if home is not None:
        home = str(home).strip()
        if not (home.startswith("/") or home.startswith("https://") or home.startswith("http://")):
            raise SnapshotError("homeHref must be a site path or an http(s) URL")
        if home.startswith("//") or "\\" in home:
            raise SnapshotError("homeHref is not allowed")
    return {
        "hosting": hosting,
        "refreshMode": mode,
        "timedEveryHours": every,
        "wakingHours": waking,
        "scheduleTimes": times,
        "scheduleDays": list(dict.fromkeys(days)),
        "privacy": privacy,
        "timezone": timezone,
        "thresholds": validate_thresholds(raw.get("thresholds") or {}),
        "pagePollMinutes": poll,
        "openRequestWorkingMinutes": open_request,
        "homeHref": home,
        "homeLabel": (str(raw.get("homeLabel")).strip()[:40] if raw.get("homeLabel") and home else None),
    }


def _parse_time(value: str) -> dt.datetime:
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception as exc:
        raise SnapshotError(f"Bad timestamp: {value!r}") from exc
    if parsed.tzinfo is None:
        raise SnapshotError(f"Timestamp needs a time zone offset: {value!r}")
    return parsed


def _initials(name: str) -> str:
    parts = re.findall(r"[A-Za-z0-9]+", name)
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[1][0]).upper()


def _clean_text(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", (text or "").strip())
    if SECRETISH.search(text):
        return ""
    if "*/" in text or "<" in text or ">" in text:
        return ""
    return text[:limit]


def _safe_avatar(value) -> str | None:
    if not value or not isinstance(value, str):
        return None
    if value.startswith("avatars/") and re.fullmatch(r"avatars/[A-Za-z0-9._-]+", value):
        return value
    if value.startswith("https://") and " " not in value and len(value) < 500:
        return value
    if value.startswith("data:image/") and len(value) < 200_000:
        return value
    return None


def _fmt(moment: dt.datetime, zone: ZoneInfo) -> str:
    local = moment.astimezone(zone)
    hour = local.strftime("%I").lstrip("0") or "12"
    tz = local.tzname() or ""
    return f"{local.strftime('%a %b')} {local.day}, {local.year}, {hour}:{local.strftime('%M %p')} {tz}".strip()


def _clock(moment: dt.datetime, zone: ZoneInfo) -> str:
    local = moment.astimezone(zone)
    hour = local.strftime("%I").lstrip("0") or "12"
    return f"{hour}:{local.strftime('%M %p')}"


def _generic_bubble(room: str, waiting: bool) -> str:
    if waiting:
        return "Waiting on you"
    return {"desk": "Working", "screen": "Recently active", "coffee": "Taking a break", "lounge": "Quiet"}[room]


# A whole-string timestamp. Anything else in private mode is request text and is dropped.
_ASKED_TIME = re.compile(
    r"^(?:"
    r"\d{4}-\d{2}-\d{2}[T ][0-2]\d:[0-5]\d(?::[0-5]\d)?(?:\.\d+)?(?:Z|[+-][0-2]\d:?[0-5]\d)?"
    r"|"
    r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun),? (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) "
    r"\d{1,2}(?:, \d{4})?, \d{1,2}:\d{2} [AP]M(?: [A-Za-z]{2,9})?"
    r"|"
    r"\d{1,2}:\d{2} [AP]M"
    r")$"
)


def _asked_label(raw_text: str, privacy: str, last_at: dt.datetime | None, zone: ZoneInfo) -> str:
    """Private mode keeps a timestamp or a generic label, never the request text."""
    cleaned = _clean_text(raw_text, 80)
    if privacy == "full":
        return cleaned
    if cleaned and _ASKED_TIME.fullmatch(cleaned):
        return cleaned
    if last_at:
        return _fmt(last_at, zone)
    return "Waiting on you"


def _normalize_usage(raw, names: set[str], zone: ZoneInfo) -> dict:
    reason = "Usage could not be read. No figures are shown."
    if not isinstance(raw, dict) or raw.get("available") is False:
        if isinstance(raw, dict) and raw.get("reason"):
            cleaned = _clean_text(str(raw.get("reason")), 180)
            if cleaned:
                reason = cleaned
        return {"available": False, "reason": reason}
    try:
        pct = float(raw["weeklyUsedPct"])
    except (KeyError, TypeError, ValueError):
        return {"available": False, "reason": reason}
    if pct != pct or pct < 0 or pct > 100:  # NaN check
        return {"available": False, "reason": reason}
    out = {
        "available": True,
        "sample": bool(raw.get("sample")),
        "weeklyUsedPct": round(pct, 1),
        "sharedNote": _clean_text(str(raw.get("sharedNote") or "Weekly limit is shared with other apps on the plan"), 120)
        or "Weekly limit is shared with other apps on the plan",
        "basis": "sample" if raw.get("sample") else "verified",
    }
    if raw.get("grokBotPct") is not None:
        try:
            bot_pct = float(raw["grokBotPct"])
        except (TypeError, ValueError):
            return {"available": False, "reason": reason}
        if bot_pct == bot_pct and 0 <= bot_pct <= 100:
            out["grokBotPct"] = round(bot_pct, 1)
    reset = raw.get("resetIso")
    if reset:
        try:
            reset_at = _parse_time(str(reset))
        except SnapshotError:
            return {"available": False, "reason": reason}
        out["resetIso"] = reset_at.isoformat()
        out["resets"] = _fmt(reset_at, zone)
    checked = raw.get("checkedAt")
    if checked:
        try:
            checked_at = _parse_time(str(checked))
        except SnapshotError:
            checked_at = None
        if checked_at:
            out["checkedAt"] = checked_at.isoformat()
            out["checkedLabel"] = _fmt(checked_at, zone)
    fleet: dict[str, float] = {}
    other = 0.0
    for row in raw.get("byBot") or []:
        if not isinstance(row, (list, tuple)) or len(row) < 2:
            continue
        name = str(row[0]).strip()
        if not name or name == "Other bots":
            try:
                other += float(row[1])
            except (TypeError, ValueError):
                continue
            continue
        try:
            share = float(row[1])
        except (TypeError, ValueError):
            continue
        if share != share or share < 0 or share > 100:
            continue
        if name in names:
            fleet[name] = fleet.get(name, 0.0) + share
        else:
            other += share
    ranked = sorted(([name, round(share, 1)] for name, share in fleet.items()), key=lambda item: -item[1])
    keep = 4 if other > 0 else 5
    if len(ranked) > keep:
        for _name, share in ranked[keep:]:
            other += share
        ranked = ranked[:keep]
    if other > 0:
        ranked.append(["Other bots", round(other, 1)])
    ranked.sort(key=lambda item: -item[1])
    if ranked:
        out["byBot"] = ranked
    return out


def _chart(raw) -> dict:
    title = "Chat messages per hour"
    if not isinstance(raw, dict):
        return {"title": title, "labels": [], "values": [], "sample": False}
    labels = raw.get("labels") or []
    values = raw.get("values") or []
    if not isinstance(labels, list) or not isinstance(values, list) or len(labels) != len(values) or not values:
        return {"title": title, "labels": [], "values": [], "sample": bool(raw.get("sample"))}
    clean_labels = []
    clean_values = []
    for label, value in zip(labels, values):
        try:
            number = int(value)
        except (TypeError, ValueError):
            return {"title": title, "labels": [], "values": [], "sample": False}
        if number < 0:
            return {"title": title, "labels": [], "values": [], "sample": False}
        text = _clean_text(str(label), 16)
        if not text:
            return {"title": title, "labels": [], "values": [], "sample": False}
        clean_labels.append(text)
        clean_values.append(number)
    return {
        "title": title,
        "labels": clean_labels,
        "values": clean_values,
        "sample": bool(raw.get("sample")),
    }


def _chart_from_stamps(raw, now: dt.datetime, zone: ZoneInfo) -> dict | None:
    """Hourly counts from timestamps the bot already read. No extra transcript read."""
    if not isinstance(raw, list) or not raw:
        return None
    local_now = now.astimezone(zone).replace(minute=0, second=0, microsecond=0)
    start = local_now - dt.timedelta(hours=11)
    buckets = [0] * 12
    labels = []
    for i in range(12):
        hour = start + dt.timedelta(hours=i)
        clock = hour.hour % 12 or 12
        labels.append(f"{clock} {'AM' if hour.hour < 12 else 'PM'}")
    for item in raw:
        try:
            stamp = _parse_time(str(item))
        except SnapshotError:
            continue
        local = stamp.astimezone(zone).replace(minute=0, second=0, microsecond=0)
        slot = int((local - start).total_seconds() // 3600)
        if 0 <= slot < 12:
            buckets[slot] += 1
    if not any(buckets):
        return None
    return {"title": "Activity per hour", "labels": labels, "values": buckets, "sample": False}


def _roster_change(previous: dict | None, bots: list[dict]) -> tuple[dict, dict]:
    current = {bot["id"]: bot["name"] for bot in bots}
    added: list[str] = []
    removed: list[str] = []
    if isinstance(previous, dict) and isinstance(previous.get("roster"), dict):
        old = {str(key): str(value) for key, value in previous["roster"].items()}
        added = sorted(current[key] for key in current if key not in old)
        removed = sorted(old[key] for key in old if key not in current)
    parts = []
    if added:
        parts.append("Added: " + ", ".join(added))
    if removed:
        parts.append("Removed: " + ", ".join(removed))
    line = " / ".join(parts) if parts else None
    return {"added": added, "removed": removed, "line": line}, current


def _at_local(day: dt.date, hhmm: str, zone: ZoneInfo) -> dt.datetime:
    hour, minute = (int(part) for part in hhmm.split(":"))
    return dt.datetime(day.year, day.month, day.day, hour, minute, tzinfo=zone)


def next_bot_refresh(now: dt.datetime, settings: dict) -> dt.datetime | None:
    """The next timed or scheduled run strictly after `now`. On demand has none."""
    mode = settings["refreshMode"]
    if mode == "ondemand":
        return None
    zone = ZoneInfo(settings["timezone"])
    local = now.astimezone(zone)
    waking = settings["wakingHours"]
    start_min = _minutes(waking["start"]) if waking else 0
    end_min = _minutes(waking["end"]) if waking else 24 * 60
    if mode == "timed":
        step = settings["timedEveryHours"] * 60
        for offset in range(0, 8):
            day = local.date() + dt.timedelta(days=offset)
            minute = start_min
            while minute < end_min:
                stamp = _at_local(day, f"{minute // 60:02d}:{minute % 60:02d}", zone)
                if stamp > now:
                    return stamp
                minute += step
        return None
    allowed = set(settings["scheduleDays"])
    for offset in range(0, 8):
        day = local.date() + dt.timedelta(days=offset)
        if DAYS[day.weekday()] not in allowed:
            continue
        for hhmm in sorted(settings["scheduleTimes"]):
            minute = _minutes(hhmm)
            if minute < start_min or minute >= end_min:
                continue
            stamp = _at_local(day, hhmm, zone)
            if stamp > now:
                return stamp
    return None


def build_office(
    snapshot: dict,
    previous: dict | None = None,
    now_override: dt.datetime | None = None,
    bubble_override: dict | None = None,
) -> tuple[dict, str]:
    if not isinstance(snapshot, dict):
        raise SnapshotError("Snapshot must be a JSON object")
    if not snapshot.get("nowIso"):
        raise SnapshotError("nowIso is required")
    now = now_override or _parse_time(str(snapshot["nowIso"]))
    settings = validate_settings(snapshot.get("settings") or {})
    zone = ZoneInfo(settings["timezone"])
    thresholds = settings["thresholds"]
    privacy = settings["privacy"]
    raw_bots = snapshot.get("bots")
    if not isinstance(raw_bots, list):
        raise SnapshotError("bots must be a list")
    seen = set()
    built = []
    for raw in raw_bots:
        if not isinstance(raw, dict):
            raise SnapshotError("each bot must be an object")
        bid = str(raw.get("id") or "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", bid):
            raise SnapshotError(f"Bad bot id: {bid!r}")
        if bid in seen:
            raise SnapshotError(f"Duplicate bot id: {bid}")
        seen.add(bid)
        name = _clean_text(str(raw.get("name") or ""), 60)
        if not name:
            raise SnapshotError(f"Bot {bid} needs a name")
        role = _clean_text(str(raw.get("role") or ""), 80)
        explicit_waiting = bool(raw.get("waiting"))
        open_request = bool(raw.get("openRequest"))
        last_iso = raw.get("lastActivityIso")
        minutes_ago = raw.get("minutesAgo")
        last_at = None
        if last_iso:
            last_at = _parse_time(str(last_iso))
        elif minutes_ago is not None and minutes_ago != "":
            mins = float(minutes_ago)
            if mins < 0:
                raise SnapshotError(f"{name}: minutesAgo cannot be negative")
            last_at = now - dt.timedelta(minutes=mins)
        age_min = None
        if last_at is not None:
            age_min = (now - last_at).total_seconds() / 60
            if age_min < 0:
                age_min = 0
        window = settings["openRequestWorkingMinutes"]
        fresh_request = open_request and (age_min is None or age_min <= window)
        stale_request = open_request and age_min is not None and age_min > window
        # A fresh unanswered message is work at the desk, with no orange halo.
        # After the window it becomes waiting on the user. An explicit waiting flag
        # still halos, unless this message is still inside that working window.
        waiting = stale_request or (explicit_waiting and not fresh_request)
        active = fresh_request or (age_min is not None and age_min <= thresholds["workingMinutes"])
        if active or waiting:
            room = "desk"
        elif age_min is None:
            room = "lounge"
        elif age_min <= thresholds["screenMaxMinutes"]:
            room = "screen"
        elif age_min <= thresholds["coffeeMaxMinutes"]:
            room = "coffee"
        else:
            room = "lounge"
        kind = raw.get("lastActivityKind") or ("chat" if last_at else "none")
        if kind not in ("chat", "routine", "file", "none"):
            kind = "chat"
        kind_label = {"chat": "Chat message", "routine": "Routine run", "file": "File activity"}.get(kind, "Activity")
        if fresh_request and last_at:
            why = f"Open request. {kind_label} at {_clock(last_at, zone)}"
        elif fresh_request:
            why = "Open request"
        elif waiting and not active:
            why = "Waiting on you" + (f". Last activity {_fmt(last_at, zone)}" if last_at else "")
        elif active and waiting:
            why = f"Waiting on you. {kind_label} at {_clock(last_at, zone)}"
        elif active and last_at:
            why = f"{kind_label} at {_clock(last_at, zone)}"
        elif last_at:
            why = "Last activity " + _fmt(last_at, zone)
        else:
            why = "No activity found"
        line = _clean_text(str(raw.get("activityLine") or ""), 80)
        ask = _clean_text(str(raw.get("waitingOn") or ""), 80)
        if privacy == "full":
            source = ask if waiting and ask else line
            if source and waiting and not source.lower().startswith("waiting on you"):
                bubble = ("Waiting on you: " + source)[:80]
            elif source:
                bubble = source[:80]
            else:
                bubble = _generic_bubble(room, waiting)
        else:
            bubble = _generic_bubble(room, waiting)
        if bubble_override and bubble_override.get(bid):
            override = _clean_text(str(bubble_override[bid]), 40)
            if override:
                bubble = override
        basis = raw.get("basis") if raw.get("basis") in ("verified", "inferred", "unknown") else None
        if basis is None:
            basis = "verified" if last_at else "unknown"
        built.append({
            "id": bid,
            "name": name,
            "role": role,
            "initials": _initials(name),
            "room": room,
            "onFloor": True,
            "waiting": waiting,
            "active": bool(active),
            "why": why,
            "bubble": bubble,
            "last": _fmt(last_at, zone) if last_at else "none",
            "lastIso": last_at.isoformat() if last_at else "",
            "lastMs": int(last_at.timestamp() * 1000) if last_at else 0,
            "basis": basis,
            "avatar": _safe_avatar(raw.get("avatar")),
            "_waitingOn": _clean_text(str(raw.get("waitingOn") or ""), 80) if privacy == "full" else "",
            "_asked": _asked_label(str(raw.get("waitingAsked") or ""), privacy, last_at, zone),
        })
    built.sort(key=lambda bot: bot["id"])
    for index, bot in enumerate(built):
        bot["home"] = index
        bot["color"] = PALETTE[index % len(PALETTE)]
    # Floor seats: stable home order, never more than the room has, never more than 20.
    used = {key: 0 for key in SLOT_CAP}
    on_floor = 0
    for bot in sorted(built, key=lambda item: (item["home"], item["name"])):
        room = bot["room"]
        if on_floor < FLOOR_LIMIT and used[room] < SLOT_CAP[room]:
            bot["onFloor"] = True
            used[room] += 1
            on_floor += 1
        else:
            bot["onFloor"] = False
    listed = sum(1 for bot in built if not bot["onFloor"])
    waiting = []
    for bot in built:
        if not bot["waiting"]:
            continue
        if privacy == "full" and bot["_waitingOn"]:
            item = bot["_waitingOn"]
        else:
            item = "Waiting on you"
        entry = {"bot": bot["name"], "item": item, "asked": bot["_asked"], "basis": bot["basis"]}
        waiting.append(entry)
    activity_src = sorted((b for b in built if b["lastMs"]), key=lambda b: -b["lastMs"])[:8]
    activity = [
        {"t": _clock(dt.datetime.fromtimestamp(b["lastMs"] / 1000, dt.timezone.utc), zone), "bot": b["name"], "color": b["color"], "text": b["bubble"]}
        for b in activity_src
    ]
    public_bots = []
    for bot in built:
        public = {k: v for k, v in bot.items() if not k.startswith("_")}
        public_bots.append(public)
    names = {bot["name"] for bot in public_bots}
    usage = _normalize_usage(snapshot.get("usage"), names, zone)
    if "checkedAt" not in usage and usage.get("available"):
        usage["checkedAt"] = now.isoformat()
        usage["checkedLabel"] = _fmt(now, zone)
    chart = _chart(snapshot.get("chart"))
    if not chart["values"]:
        derived = _chart_from_stamps(snapshot.get("activityStamps"), now, zone)
        if derived:
            chart = derived
    rules = room_rules(thresholds, settings["openRequestWorkingMinutes"])
    upcoming = next_bot_refresh(now, settings)
    wall = "Refreshes when you ask" if settings["refreshMode"] == "ondemand" else "Next bot refresh"
    data = {
        "schemaVersion": 1,
        "refreshedAt": _fmt(now, zone),
        "refreshedIso": now.isoformat(),
        "settings": settings,
        "scale": {
            "floorLimit": FLOOR_LIMIT,
            "designedFor": "fewer than 20 bots",
            "onFloor": on_floor,
            "listedOnly": listed,
            "slotCap": SLOT_CAP,
            "note": None if listed == 0 else (
                f"{listed} {'bot is' if listed == 1 else 'bots are'} listed in the side panel only. "
                "This office is a single floor built for fewer than 20 bots."
            ),
        },
        "rooms": rules,
        "bots": public_bots,
        "waiting": waiting,
        "activity": activity,
        "chart": chart,
        "usage": usage,
        "rosterChange": _roster_change(previous, public_bots)[0],
        "page": {
            "pollMinutes": settings["pagePollMinutes"],
            "refreshMode": settings["refreshMode"],
            "countdown": settings["refreshMode"] != "ondemand",
            "nextDataRefreshIso": upcoming.isoformat() if upcoming else None,
            "wallHint": wall,
        },
    }
    fingerprint = {bot["id"]: {"room": bot["room"], "waiting": bot["waiting"], "lastMs": bot["lastMs"]} for bot in public_bots}
    if usage.get("available"):
        usage_fp = {"weeklyUsedPct": usage.get("weeklyUsedPct"), "resetIso": usage.get("resetIso")}
    else:
        usage_fp = {"available": False}
    roster_line = data["rosterChange"]["line"]
    status = "yes"
    if previous:
        same_floor = previous.get("fingerprint") == fingerprint
        same_usage = previous.get("usageFingerprint") == usage_fp
        same_note = previous.get("rosterNote") == roster_line
        if same_floor and same_usage and same_note:
            status = "no"
        elif same_floor and same_usage:
            status = "yes"
        elif same_floor:
            status = "usage-only"
    data["_state"] = {
        "schemaVersion": 1,
        "fingerprint": fingerprint,
        "usageFingerprint": usage_fp,
        "refreshedIso": data["refreshedIso"],
        "roster": {bot["id"]: bot["name"] for bot in public_bots},
        "rosterNote": roster_line,
    }
    return data, status


def _strip_state(data: dict) -> dict:
    return {k: v for k, v in data.items() if k != "_state"}


def write_html(path: Path, data: dict) -> None:
    text = path.read_text()
    pat = re.compile(r"/\*OFFICE-DATA-START\*/.*?/\*OFFICE-DATA-END\*/", re.S)
    payload = "/*OFFICE-DATA-START*/" + json.dumps(_strip_state(data), separators=(",", ":")) + "/*OFFICE-DATA-END*/"
    if not pat.search(text):
        raise SnapshotError(f"No OFFICE-DATA markers in {path}")
    path.write_text(pat.sub(lambda _m: payload, text, count=1))


def write_canvas(path: Path, data: dict) -> None:
    text = path.read_text()
    pat = re.compile(r"/\*BOT-OFFICE-DATA-START\*/.*?/\*BOT-OFFICE-DATA-END\*/", re.S)
    payload = "/*BOT-OFFICE-DATA-START*/\n" + json.dumps(_strip_state(data), indent=2) + "\n/*BOT-OFFICE-DATA-END*/"
    if not pat.search(text):
        raise SnapshotError(f"No BOT-OFFICE-DATA markers in {path}")
    path.write_text(pat.sub(lambda _m: payload, text, count=1))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build Bot Office data from a fleet snapshot")
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--html", type=Path)
    parser.add_argument("--canvas", type=Path)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--now", help="now or an ISO time with an offset; overrides the snapshot's nowIso")
    parser.add_argument("--emit-rooms", action="store_true", help="print rooms as one JSON line and write nothing")
    parser.add_argument("--rooms-only", action="store_true", help="write the outputs but never the --state file")
    parser.add_argument("--bubble-override", type=Path, help="with --rooms-only: JSON {\"bubbles\": {id: text}}")
    args = parser.parse_args(argv)
    if args.bubble_override and not args.rooms_only:
        print("ERROR: --bubble-override only works with --rooms-only", file=sys.stderr)
        return 2
    try:
        snapshot = json.loads(args.snapshot.read_text())
        previous = None
        if args.state and args.state.exists():
            previous = json.loads(args.state.read_text())
        now_override = None
        if args.now:
            now_override = dt.datetime.now(dt.timezone.utc) if args.now == "now" else _parse_time(args.now)
        overrides = None
        if args.bubble_override:
            raw_override = json.loads(args.bubble_override.read_text())
            overrides = {str(k): str(v) for k, v in ((raw_override or {}).get("bubbles") or {}).items()}
        data, status = build_office(snapshot, previous, now_override, overrides)
    except SnapshotError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"ERROR: snapshot is not JSON ({exc})", file=sys.stderr)
        return 2
    if args.emit_rooms:
        rooms = {
            bot["id"]: {"name": bot["name"], "room": bot["room"], "waiting": bot["waiting"], "lastMs": bot["lastMs"]}
            for bot in data["bots"]
        }
        print(json.dumps({"bots": rooms}, separators=(",", ":")))
        return 0
    if args.rooms_only:
        status = "yes"
    print(f"CHANGED: {status if status != 'yes' else 'yes'}")
    if status == "no":
        print("stop early, post nothing")
    elif status == "usage-only":
        print("usage changed, post nothing")
    else:
        print("data changed, post nothing unless this run was a direct request")
    for bot in data["bots"]:
        flag = " WAITING" if bot["waiting"] else ""
        floor = "" if bot["onFloor"] else " LISTED-ONLY"
        print(f"{bot['name']}: {bot['room']}{flag}{floor}")
    print(f"on floor {data['scale']['onFloor']} listed only {data['scale']['listedOnly']}")
    if status == "no" and not args.force:
        return 0
    public = _strip_state(data)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(public, indent=2) + "\n")
        print(f"wrote {args.out}")
    if args.html:
        write_html(args.html, data)
        print(f"updated {args.html}")
    if args.canvas:
        write_canvas(args.canvas, data)
        print(f"updated {args.canvas}")
    if args.state and args.rooms_only:
        print("rooms-only: state file not touched")
    elif args.state:
        args.state.parent.mkdir(parents=True, exist_ok=True)
        args.state.write_text(json.dumps(data["_state"], indent=2) + "\n")
        print(f"wrote {args.state}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
