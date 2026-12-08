"""Fake fleets for the demo, the canvas template, and the checks.

None of these bots, lines, or usage figures are a real account.
"""

from __future__ import annotations

NOW = "2026-12-07T18:00:00+00:00"

# id, name, role, minutes_ago, kind, waiting, waiting_on, activity line
CORE = [
    ("research", "Research Bot", "Finds sources", 2, "chat", False, "", "Saved a reading list"),
    ("inbox", "Inbox Bot", "Sorts incoming notes", 4, "chat", True, "Which note should be pinned", "Waiting on a pin choice"),
    ("draft", "Draft Bot", "Writes first drafts", 6, "routine", False, "", "Finished a draft outline"),
    ("calendar", "Calendar Bot", "Watches the schedule", 40, "chat", False, "", "Moved a hold to Thursday"),
    ("notes", "Notes Bot", "Keeps meeting notes", 90, "routine", False, "", "Filed the Monday notes"),
    ("clip", "Clip Bot", "Saves clippings", 120, "file", False, "", "Stored three clippings"),
    ("digest", "Digest Bot", "Sends a daily digest", 200, "routine", False, "", "Morning digest went out"),
    ("travel", "Travel Bot", "Compares trip options", 240, "chat", False, "", "Listed two train times"),
    ("library", "Library Bot", "Tracks reading", 300, "file", False, "", "Shelved a finished book"),
    ("archive", "Archive Bot", "Files old threads", 800, "chat", False, "", "Archived last month"),
    ("standup", "Standup Bot", "Collects status lines", 2000, "routine", False, "", "No standup today"),
    ("ping", "Ping Bot", "Checks links", 3000, "chat", False, "", "All sample links answered"),
]


def _settings(**overrides):
    base = {
        "hosting": "static",
        "refreshMode": "ondemand",
        "timedEveryHours": 4,
        "wakingHours": {"start": "07:00", "end": "22:00"},
        "scheduleTimes": ["08:30", "13:00", "18:30"],
        "scheduleDays": ["mon", "tue", "wed", "thu", "fri"],
        "privacy": "private",
        "timezone": "UTC",
        "thresholds": {
            "workingMinutes": 10,
            "screenMaxMinutes": 180,
            "coffeeMaxMinutes": 360,
        },
        "pagePollMinutes": 5,
    }
    base.update(overrides)
    return base


def _bot(row, avatar=None):
    bid, name, role, minutes, kind, waiting, waiting_on, line = row
    return {
        "id": bid,
        "name": name,
        "role": role,
        "minutesAgo": minutes,
        "lastActivityKind": kind,
        "waiting": waiting,
        "waitingOn": waiting_on,
        "waitingAsked": "Mon Dec 7, 5:56 PM UTC" if waiting else "",
        "activityLine": line,
        "avatar": avatar,
    }


def _usage_sample():
    return {
        "available": True,
        "sample": True,
        "weeklyUsedPct": 42,
        "grokBotPct": 18,
        "sharedNote": "Weekly limit is shared with other apps on the plan",
        "resetIso": "2026-12-14T18:00:00+00:00",
        "byBot": [
            ["Research Bot", 8],
            ["Draft Bot", 4],
            ["Inbox Bot", 3],
            ["Calendar Bot", 2],
            ["Notes Bot", 1],
        ],
        "basis": "sample",
    }


def _chart_sample():
    return {
        "sample": True,
        "labels": [
            "7 AM", "8 AM", "9 AM", "10 AM", "11 AM", "12 PM",
            "1 PM", "2 PM", "3 PM", "4 PM", "5 PM", "6 PM",
        ],
        "values": [0, 1, 0, 2, 1, 3, 2, 4, 1, 0, 2, 3],
    }


def fleet(n=12, **setting_overrides):
    """A snapshot of n fake bots. n=1 and n=12 use the named core. n>12 adds Helper bots."""
    if n < 1:
        raise ValueError("n must be at least 1")
    rows = list(CORE[: min(n, len(CORE))])
    for i in range(len(CORE) + 1, n + 1):
        ages = (3, 50, 220, 900)
        age = ages[(i - len(CORE) - 1) % 4]
        rows.append(
            (
                f"helper-{i}",
                f"Helper {i}",
                "Extra sample bot",
                age,
                "chat",
                False,
                "",
                f"Sample task {i}",
            )
        )
    # The committed 12-bot demo uses sample/avatars/a01.png..a12.png in CORE order.
    # The path is avatars/<file>, which is the form _safe_avatar keeps.
    demo_avatars = n == 12
    bots = []
    for index, row in enumerate(rows[:n]):
        avatar = f"avatars/a{index + 1:02d}.png" if demo_avatars else None
        bots.append(_bot(row, avatar))
    snap = {
        "nowIso": NOW,
        "settings": _settings(**setting_overrides),
        "bots": bots,
    }
    if n == 12 and setting_overrides.get("privacy", "private") == "private" and "refreshMode" not in setting_overrides:
        snap["usage"] = _usage_sample()
        snap["chart"] = _chart_sample()
    return snap


def demo_fleet():
    """The committed demo: 12 bots, private, on demand, sample usage marked sample."""
    return fleet(12)
