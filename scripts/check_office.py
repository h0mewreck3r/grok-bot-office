#!/usr/bin/env python3
"""Check the office script, the sample fleets, and (when Chrome is present) the page.

  python3 scripts/check_office.py

Optional leak scan, skipped when neither source is set:
  BOT_OFFICE_LEAK_TERMS   newline-separated Python regexes
  .leakscan-terms.txt     same format, gitignored, one regex per line
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_office_data import SnapshotError, _safe_avatar, build_office, room_rules  # noqa: E402
from sample_data import fleet  # noqa: E402

TEXT_SUFFIXES = {".md", ".py", ".tsx", ".ts", ".html", ".json", ".js", ".txt", ".css", ".gitignore"}
LEAK_ENV = "BOT_OFFICE_LEAK_TERMS"
LEAK_FILE = ROOT / ".leakscan-terms.txt"


def fail(message: str) -> None:
    print("FAIL", message)
    raise SystemExit(1)


def public(data: dict) -> dict:
    return {k: v for k, v in data.items() if not k.startswith("_")}


def rooms_of(data: dict) -> dict:
    return {bot["name"]: bot["room"] for bot in data["bots"]}


def test_defaults_and_scale() -> None:
    one, _ = build_office(fleet(1))
    twelve, _ = build_office(fleet(12))
    twenty_five, _ = build_office(fleet(25))
    if len(one["bots"]) != 1 or one["scale"]["listedOnly"] != 0:
        fail("1-bot fleet should sit on the floor")
    if one["bots"][0]["room"] != "desk" or not one["bots"][0]["active"]:
        fail("a bot active 2 minutes ago should be at a desk")
    if len(twelve["bots"]) != 12 or twelve["scale"]["onFloor"] != 12 or twelve["scale"]["listedOnly"] != 0:
        fail(f"12-bot fleet scale unexpected: {twelve['scale']}")
    counts = {}
    for bot in twelve["bots"]:
        counts[bot["room"]] = counts.get(bot["room"], 0) + 1
    if counts != {"desk": 3, "screen": 3, "coffee": 3, "lounge": 3}:
        fail(f"12-bot rooms unexpected: {counts}")
    if twenty_five["scale"]["onFloor"] != 20 or twenty_five["scale"]["listedOnly"] != 5:
        fail(f"25-bot floor should keep 20 and list 5, got {twenty_five['scale']}")
    listed = [bot["name"] for bot in twenty_five["bots"] if not bot["onFloor"]]
    if listed != ["Notes Bot", "Ping Bot", "Research Bot", "Standup Bot", "Travel Bot"]:
        fail(f"unexpected listed-only bots: {listed}")
    if "fewer than 20" not in (twenty_five["scale"]["note"] or ""):
        fail("scale note should mention the floor limit")
    # Everyone in the lounge: room cap, not only the floor cap.
    crowded = fleet(25)
    for bot in crowded["bots"]:
        bot["minutesAgo"] = 5000
        bot["waiting"] = False
    packed, _ = build_office(crowded)
    if packed["scale"]["onFloor"] != 7 or packed["scale"]["listedOnly"] != 18:
        fail(f"lounge cap should keep 7 of 25, got {packed['scale']}")
    rules = twelve["rooms"]
    expect = room_rules({"workingMinutes": 10, "screenMaxMinutes": 180, "coffeeMaxMinutes": 360})
    if rules != expect:
        fail(f"legend rules drifted: {rules}")
    shown = json.dumps({
        "bubbles": [bot["bubble"] for bot in twelve["bots"]],
        "why": [bot["why"] for bot in twelve["bots"]],
        "activity": twelve["activity"],
        "waiting": twelve["waiting"],
    })
    for leaked in ("reading list", "pinned", "Thursday", "clippings", "train times"):
        if leaked in shown:
            fail(f"private mode leaked {leaked!r}")
    if twelve["usage"].get("available") is not True or twelve["usage"].get("sample") is not True:
        fail("demo usage should be marked sample")
    if twelve["usage"].get("weeklyUsedPct") != 42:
        fail("demo sample percent changed")
    if twelve["page"]["countdown"] is not False or "Refreshes when you ask" not in twelve["page"]["wallHint"]:
        fail("on-demand wall should not count down")
    bare, _ = build_office(fleet(1))
    if bare["usage"].get("available") is not False or "weeklyUsedPct" in bare["usage"]:
        fail("missing usage must not invent a percent")
    if "could not be read" not in bare["usage"].get("reason", ""):
        fail("missing usage needs a reason")
    if bare["chart"]["values"]:
        fail("1-bot demo should not invent a chart")


def test_thresholds_privacy_and_changes() -> None:
    custom = fleet(4)
    custom["settings"]["thresholds"] = {
        "workingMinutes": 30,
        "screenMaxMinutes": 120,
        "coffeeMaxMinutes": 240,
    }
    custom["bots"] = [
        {"id": "a", "name": "Alpha Bot", "role": "A", "minutesAgo": 20, "lastActivityKind": "chat"},
        {"id": "b", "name": "Bravo Bot", "role": "B", "minutesAgo": 60, "lastActivityKind": "routine"},
        {"id": "c", "name": "Cedar Bot", "role": "C", "minutesAgo": 180, "lastActivityKind": "file"},
        {"id": "d", "name": "Delta Bot", "role": "D", "minutesAgo": 300, "lastActivityKind": "chat", "waiting": True, "waitingOn": "Pick a color"},
    ]
    data, _ = build_office(custom)
    got = rooms_of(data)
    if got != {"Alpha Bot": "desk", "Bravo Bot": "screen", "Cedar Bot": "coffee", "Delta Bot": "desk"}:
        fail(f"custom thresholds placed bots wrong: {got}")
    if "30 minutes" not in data["rooms"]["desk"]["rule"] or "2 hours" not in data["rooms"]["screen"]["rule"]:
        fail(f"legend did not pick up custom windows: {data['rooms']}")
    if "4 hours" not in data["rooms"]["coffee"]["rule"] or "4 hours" not in data["rooms"]["lounge"]["rule"]:
        fail("coffee and lounge legend should name 4 hours")
    edges = fleet(1)
    edges["bots"] = [
        {"id": "e10", "name": "Edge Ten", "minutesAgo": 10},
        {"id": "e11", "name": "Edge Eleven", "minutesAgo": 11},
        {"id": "e180", "name": "Edge Screen", "minutesAgo": 180},
        {"id": "e181", "name": "Edge Coffee", "minutesAgo": 181},
        {"id": "e360", "name": "Edge Bar", "minutesAgo": 360},
        {"id": "e361", "name": "Edge Lounge", "minutesAgo": 361},
    ]
    edge_data, _ = build_office(edges)
    edge_rooms = rooms_of(edge_data)
    expect_edges = {
        "Edge Ten": "desk",
        "Edge Eleven": "screen",
        "Edge Screen": "screen",
        "Edge Coffee": "coffee",
        "Edge Bar": "coffee",
        "Edge Lounge": "lounge",
    }
    if edge_rooms != expect_edges:
        fail(f"inclusive edges drifted: {edge_rooms}")
    for bad in (
        {"workingMinutes": 10, "screenMaxMinutes": 10, "coffeeMaxMinutes": 30},
        {"workingMinutes": 200, "screenMaxMinutes": 100, "coffeeMaxMinutes": 300},
        {"workingMinutes": 10, "screenMaxMinutes": 180, "coffeeMaxMinutes": 180},
    ):
        snap = fleet(1)
        snap["settings"]["thresholds"] = bad
        try:
            build_office(snap)
        except SnapshotError:
            pass
        else:
            fail(f"accepted overlapping thresholds {bad}")
    snap = fleet(1)
    snap["settings"]["pagePollMinutes"] = 0
    try:
        build_office(snap)
    except SnapshotError:
        pass
    else:
        fail("pagePollMinutes 0 should be rejected")
    snap = fleet(1)
    snap["settings"]["wakingHours"] = {"start": "22:00", "end": "07:00"}
    try:
        build_office(snap)
    except SnapshotError:
        pass
    else:
        fail("overnight waking hours should be rejected")
    full = fleet(12, privacy="full")
    # fleet() adds sample usage only for the private 12-bot demo. Full still has activity lines.
    full["usage"] = {"available": False, "reason": "Usage could not be read. No figures are shown."}
    detailed, _ = build_office(full)
    by_name = {bot["name"]: bot for bot in detailed["bots"]}
    if by_name["Research Bot"]["bubble"] != "Saved a reading list":
        fail("full detail should keep the short activity line")
    if not by_name["Inbox Bot"]["bubble"].startswith("Waiting on you:"):
        fail("full detail should name what the bot is waiting on")
    if "reading list" in json.dumps(public(build_office(fleet(12))[0])):
        fail("private output still contains a full-detail line")
    secret = fleet(1, privacy="full")
    secret["bots"][0]["activityLine"] = "mail me at someone@example.com"
    redacted, _ = build_office(secret)
    if "example.com" in redacted["bots"][0]["bubble"] or "@" in redacted["bots"][0]["bubble"]:
        fail("an email should not survive onto the bubble")
    stranger = fleet(1)
    stranger["usage"] = {
        "available": True,
        "weeklyUsedPct": 10,
        "resetIso": "2026-12-14T18:00:00+00:00",
        "byBot": [["Not In This Fleet", 6], ["Also Missing", 3], ["Research Bot", 4]],
    }
    kept, _ = build_office(stranger)
    rows = kept["usage"].get("byBot", [])
    names = [row[0] for row in rows]
    if names != ["Other bots", "Research Bot"]:
        fail(f"non-fleet usage should group as Other bots, got {names}")
    if abs(sum(row[1] for row in rows) - 13) > 0.01:
        fail(f"grouped usage should still add up, got {rows}")
    phrase = "approve the riverside booth layout"
    leak = fleet(1)
    leak["bots"][0]["waiting"] = True
    leak["bots"][0]["waitingOn"] = phrase
    leak["bots"][0]["waitingAsked"] = phrase
    hidden, _ = build_office(leak)
    if phrase in json.dumps(public(hidden)):
        fail("private mode kept request text from waitingAsked")
    asked = hidden["waiting"][0]["asked"]
    if asked != "Waiting on you" and not re.search(r"\d:\d\d", asked):
        fail("private asked should be a timestamp or a generic label")
    leak["settings"]["privacy"] = "full"
    shown, _ = build_office(leak)
    if shown["waiting"][0]["asked"] != phrase:
        fail("full detail should keep waitingAsked")
    fresh = fleet(1)
    fresh["bots"][0]["waiting"] = False
    fresh["bots"][0]["openRequest"] = True
    fresh["bots"][0]["minutesAgo"] = 20
    working, _ = build_office(fresh)
    bot = working["bots"][0]
    if bot["room"] != "desk" or bot["waiting"] or not bot["active"]:
        fail(f"a 20 minute open request should be working at a desk, got {bot['room']} waiting={bot['waiting']}")
    fresh["bots"][0]["minutesAgo"] = 31
    later, _ = build_office(fresh)
    if later["bots"][0]["room"] != "desk" or not later["bots"][0]["waiting"]:
        fail("an open request older than 30 minutes should be waiting on you")
    fresh["settings"]["openRequestWorkingMinutes"] = 15
    fresh["bots"][0]["minutesAgo"] = 16
    custom_open, _ = build_office(fresh)
    if not custom_open["bots"][0]["waiting"]:
        fail("openRequestWorkingMinutes should move the bot to waiting after that window")
    fresh["bots"][0]["minutesAgo"] = 15
    still, _ = build_office(fresh)
    if still["bots"][0]["waiting"] or still["bots"][0]["room"] != "desk":
        fail("the open-request window is inclusive at its end")
    first, status = build_office(fleet(12))
    again, status2 = build_office(fleet(12), first["_state"])
    if status2 != "no":
        fail(f"second build should be unchanged, got {status2}")
    moved = fleet(12)
    moved["bots"][0]["minutesAgo"] = 400
    _, status3 = build_office(moved, first["_state"])
    if status3 != "yes":
        fail(f"a room change should be CHANGED: yes, got {status3}")
    priced = fleet(12)
    priced["usage"] = dict(priced["usage"])
    priced["usage"]["weeklyUsedPct"] = 43
    _, status4 = build_office(priced, first["_state"])
    if status4 != "usage-only":
        fail(f"usage-only change got {status4}")
    timed = fleet(12, refreshMode="timed")
    timed_data, _ = build_office(timed)
    page = timed_data["page"]
    if page["countdown"] is not True or page["wallHint"] != "Next bot refresh":
        fail(f"timed wall hint unexpected: {page}")
    if page["nextDataRefreshIso"] != "2026-12-07T19:00:00+00:00":
        fail(f"timed next refresh unexpected: {page['nextDataRefreshIso']}")
    asleep = fleet(1, refreshMode="timed")
    asleep["nowIso"] = "2026-12-07T23:30:00+00:00"
    asleep_data, _ = build_office(asleep)
    if asleep_data["page"]["nextDataRefreshIso"] != "2026-12-08T07:00:00+00:00":
        fail(f"outside waking hours the next refresh should be the window start, got {asleep_data['page']['nextDataRefreshIso']}")
    if build_office(fleet(1))[0]["page"]["nextDataRefreshIso"] is not None:
        fail("on demand should not schedule a next bot refresh")
    omitted = fleet(1)
    del omitted["settings"]["hosting"]
    if build_office(omitted)[0]["settings"]["hosting"] != "static":
        fail("the 3D static office should be the default host")
    stamped = fleet(1)
    stamped["activityStamps"] = ["2026-12-07T17:00:00+00:00", "2026-12-07T17:10:00+00:00"]
    charted, _ = build_office(stamped)
    if charted["chart"]["title"] != "Activity per hour" or sum(charted["chart"]["values"]) != 2:
        fail(f"activity stamps should fill the chart, got {charted['chart']}")
    base, _ = build_office(fleet(2))
    if base["rosterChange"]["line"] is not None:
        fail("the first build should not mark the whole fleet as added")
    grown, grew = build_office(fleet(3), base["_state"])
    if grew != "yes" or grown["rosterChange"]["line"] != "Added: Draft Bot":
        fail(f"a new bot should be announced once, got {grew} {grown['rosterChange']}")
    cleared, clear_status = build_office(fleet(3), grown["_state"])
    if clear_status != "yes" or cleared["rosterChange"]["line"] is not None:
        fail("the added line should leave on the next refresh")
    quiet, quiet_status = build_office(fleet(3), cleared["_state"])
    if quiet_status != "no":
        fail("a stable fleet should stop after the roster line clears")
    shrunk, _ = build_office(fleet(2), cleared["_state"])
    if shrunk["rosterChange"]["line"] != "Removed: Draft Bot":
        fail(f"a retired bot should be announced once, got {shrunk['rosterChange']}")
    if status != "yes":
        fail("first build should report a change")
    del again


def test_files_and_phrases() -> None:
    persona = (ROOT / "bot/persona.md").read_text()
    readme = (ROOT / "README.md").read_text()
    schema = (ROOT / "docs/office-data.md").read_text()
    routine = (ROOT / "bot/routines/refresh.txt").read_text()
    for label, text in ("persona", persona), ("readme", readme), ("schema", schema):
        if "fewer than 20" not in text:
            fail(f"{label} is missing the floor limit")
    if "workingMinutes < screenMaxMinutes < coffeeMaxMinutes" not in persona:
        fail("persona should state the no-overlap rule")
    if "pagePollMinutes" not in persona or "Refreshes when you ask" not in persona:
        fail("persona should document the page re-read and the on-demand wall")
    if not routine.startswith("stop early and post nothing if nothing changed since the last run"):
        fail("routine prompt must start with the stop-early line")
    if routine.splitlines()[0] not in persona:
        fail("persona should quote the stop-early line")
    for needle in ("ondemand", "private", "10 minutes", "3 hours", "6 hours", "1 minute"):
        if needle not in persona:
            fail(f"persona missing setup default {needle!r}")
    if "read-only" not in persona.lower() and "Read-only" not in persona:
        fail("persona should say it is read-only")
    for needle in (
        "Pick the defaults below or change any of them.",
        "I can see all",
        "GitHub Pages",
        "Cloudflare Pages",
        "GetMcpServerStatus",
        "secret-request",
        "/home/box/agent-data/agents/<agent-id>/avatar.png",
        "Office settings",
    ):
        if needle not in persona:
            fail(f"persona missing {needle!r}")
    joined = persona + (ROOT / "bot/skills/build-office/SKILL.md").read_text() + (ROOT / "bot/skills/refresh-office/SKILL.md").read_text() + (ROOT / "site/HOSTING.md").read_text() + readme
    if "my computer" in joined.lower() or "your computer" in joined.lower() or "steps above" in joined.lower():
        fail("hosting copy should not point at this box as the user's computer or at an earlier message")
    if "teammates" in joined.lower() or "I don't have a tool that lists" in joined:
        fail("setup copy should not talk about teammates or a missing bot list")
    if "Added: " not in (ROOT / "site/index.html").read_text() and "rosterNote" not in (ROOT / "site/index.html").read_text():
        fail("the page should have a place for the added and removed line")
    for count, name in ((1, "fleet-1.json"), (12, "fleet-12.json"), (25, "fleet-25.json")):
        on_disk = json.loads((ROOT / "sample" / name).read_text())
        if on_disk != fleet(count):
            fail(f"sample/{name} does not match the generator")
    demo_snap = fleet(12)
    if demo_snap["usage"].get("sample") is not True:
        fail("demo usage flag should stay sample")
    for index, bot in enumerate(demo_snap["bots"]):
        path = f"avatars/a{index + 1:02d}.png"
        if bot["avatar"] != path or _safe_avatar(bot["avatar"]) != path:
            fail(f"{bot['name']} avatar should be the safe sample path {path}")
        if not (ROOT / "sample" / "avatars" / f"a{index + 1:02d}.png").is_file():
            fail(f"missing sample avatar file for {path}")
    built_avatars = {bot["id"]: bot["avatar"] for bot in public(build_office(demo_snap)[0])["bots"]}
    for bot in demo_snap["bots"]:
        if built_avatars[bot["id"]] != bot["avatar"]:
            fail(f"build dropped the avatar for {bot['name']}")
    office = json.loads((ROOT / "site/office-data.json").read_text())
    fresh = public(build_office(fleet(12))[0])
    if office != fresh:
        fail("site/office-data.json does not match a fresh 12-bot build")
    html = (ROOT / "site/index.html").read_text()
    match = re.search(r"/\*OFFICE-DATA-START\*/(.*)/\*OFFICE-DATA-END\*/", html)
    if not match:
        fail("index.html is missing office data markers")
    inlined = json.loads(match.group(1))
    if inlined != fresh:
        fail("inlined office data does not match the demo")
    canvas = (ROOT / "page/BotOffice.canvas.tsx").read_text()
    cmatch = re.search(r"/\*BOT-OFFICE-DATA-START\*/\s*(.*?)\s*/\*BOT-OFFICE-DATA-END\*/", canvas, re.S)
    if not cmatch:
        fail("canvas is missing data markers")
    if json.loads(cmatch.group(1)) != fresh:
        fail("canvas data block does not match the demo")
    for needle in ("Refreshes when you ask", "fewer than 20", "Usage could not be read", "page re-read"):
        if needle not in canvas:
            fail(f"canvas copy missing {needle!r}")
    if "three.module.min.js" not in html or "three.core.min.js" not in (ROOT / "site/vendor/three.module.min.js").read_text():
        fail("three.js is not vendored for offline use")
    license_text = (ROOT / "site/vendor/LICENSE").read_text()
    if "MIT License" not in license_text and "MIT" not in license_text:
        fail("three.js MIT license notice is missing")


def leak_patterns() -> list[re.Pattern[str]]:
    """Optional deny-list. Quiet when neither the env var nor the local file is set."""
    chunks: list[str] = []
    env = os.environ.get(LEAK_ENV, "")
    if env.strip():
        chunks.append(env)
    if LEAK_FILE.is_file():
        chunks.append(LEAK_FILE.read_text(errors="replace"))
    patterns: list[re.Pattern[str]] = []
    seen: set[str] = set()
    for chunk in chunks:
        for raw in chunk.splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or line in seen:
                continue
            seen.add(line)
            try:
                patterns.append(re.compile(line, re.I))
            except re.error:
                fail("leak scan has a pattern that is not valid regex")
    return patterns


def test_forbidden() -> None:
    patterns = leak_patterns()
    if not patterns:
        return
    hits = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if ".git" in path.parts or path.suffix.lower() not in TEXT_SUFFIXES and path.name != "LICENSE":
            continue
        if path.name == LEAK_FILE.name or path.resolve() == LEAK_FILE.resolve():
            continue
        rel = path.relative_to(ROOT).as_posix()
        # Vendored renderer. Its identifiers are the library, not a fleet.
        if rel.startswith("site/vendor/"):
            continue
        text = path.read_text(errors="replace")
        if any(pattern.search(text) for pattern in patterns):
            hits.append(f"{rel}: denied term")
    if hits:
        fail("owner-specific text:\n  " + "\n  ".join(hits))


DEMO_ACTIVITIES = (
    "(()=>{const O=window.__office; O.ACT.next=1e9;"
    " const free=Object.values(O.orbs).filter(o=>o.room!=='desk'&&!o.data.waiting);"
    " if(free.length<4) throw new Error('demo needs 4 idle bots');"
    " O.startAct(free[0],'tread',0); O.startAct(free[1],'dart',0); O.startAct(free[2],'pong',0); O.startAct(free[3],'pong',1);"
    " return free.length;})()"
)


def render_page() -> None:
    chrome = shutil.which("google-chrome") or shutil.which("google-chrome-stable")
    if not chrome:
        print("SKIP browser render: chrome is not installed")
        return
    demo = public(build_office(fleet(12))[0])
    one = public(build_office(fleet(1))[0])
    many = public(build_office(fleet(25))[0])
    timed = fleet(12, refreshMode="timed")
    timed_data = public(build_office(timed)[0])
    nousage = public(build_office(fleet(3))[0])
    work = Path(tempfile.mkdtemp(prefix="office-render-"))
    site = work / "site"
    shutil.copytree(ROOT / "site", site)
    # The page loads avatars/<file>. Sample art lives in sample/avatars, so the
    # demo render copies a01.png..a12.png into the temporary site.
    avatar_dir = site / "avatars"
    avatar_dir.mkdir(exist_ok=True)
    for index in range(1, 13):
        name = f"a{index:02d}.png"
        src = ROOT / "sample" / "avatars" / name
        if not src.is_file():
            fail(f"demo render is missing sample/avatars/{name}")
        shutil.copyfile(src, avatar_dir / name)
    (site / "preview-1.json").write_text(json.dumps(one))
    (site / "preview-25.json").write_text(json.dumps(many))
    (site / "preview-timed.json").write_text(json.dumps(timed_data))
    (site / "preview-nousage.json").write_text(json.dumps(nousage))
    # The copied office-data.json is the 12-bot demo.
    del demo
    server = subprocess.Popen(
        [sys.executable, "-m", "http.server", "8765", "--bind", "127.0.0.1"],
        cwd=site,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    import time
    import urllib.request
    ready = False
    for _ in range(50):
        try:
            urllib.request.urlopen("http://127.0.0.1:8765/office-data.json", timeout=1).read(20)
            ready = True
            break
        except Exception:
            time.sleep(0.1)
    if not ready:
        fail("static server did not start")
    try:
        cases = {
            "demo": ("http://127.0.0.1:8765/", ["Research Bot", "Refreshes when you ask", "Active 10 minutes to 3 hours ago", "fewer than 20", "Sample usage 42"]),
            "one": ("http://127.0.0.1:8765/?data=preview-1.json", ["Research Bot", "Usage could not be read"]),
            "many": ("http://127.0.0.1:8765/?data=preview-25.json", ["Listed only", "fewer than 20", "Helper 25"]),
            "timed": ("http://127.0.0.1:8765/?data=preview-timed.json", ["Re-reads the data file every 1 min"]),
            "nousage": ("http://127.0.0.1:8765/?data=preview-nousage.json", ["Usage could not be read", "No figures are shown"]),
        }
        shot = ROOT / "docs/demo-office.png"
        for name, (url, needles) in cases.items():
            cmd = ["node", str(ROOT / "scripts/render_office.mjs"), url]
            if name == "demo":
                # The README picture shows all four activity spots in use at once.
                cmd += [str(shot), "--after=" + DEMO_ACTIVITIES, "--wait=12000"]
            dom = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=40)
            html = dom.stdout or ""
            if dom.returncode == 3:
                fail(f"render {name} had console errors: {dom.stderr[-500:]}")
            if dom.returncode != 0 or "--after failed" in (dom.stderr or ""):
                fail(f"render {name} failed: {dom.stderr[-500:]}")
            for needle in needles:
                if needle not in html:
                    fail(f"render {name} missing {needle!r}\n---\n{html[:800]}")
            print(f"render {name}: ok")
        if not shot.exists() or shot.stat().st_size < 10000:
            fail("demo screenshot was not written")
        print(f"screenshot {shot} ({shot.stat().st_size} bytes)")
    finally:
        server.terminate()
        server.wait(timeout=10)


def test_room_watch() -> None:
    """The change-triggered watcher publishes only on a room or waiting change, never touches the bot's
    state file, shows the "Needs you" placeholder only for a fresh moved bot whose message asks something,
    and stops after two failed publishes."""
    import datetime as dt
    import importlib
    import time as _time
    rw = importlib.import_module("room_watch")
    if not rw.asks_user("Done.\n\nWant me to ship it?") or rw.asks_user("Shipped the fix."):
        fail("room_watch.asks_user wording check drifted")
    work = Path(tempfile.mkdtemp(prefix="office-watch-"))
    shutil.copyfile(ROOT / "site/index.html", work / "index.html")
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    iso = lambda minutes: (now - dt.timedelta(minutes=minutes)).isoformat()
    snap = fleet(1)
    snap["nowIso"] = iso(5)
    snap["bots"] = [
        {"id": "alpha", "name": "Alpha Bot", "lastActivityIso": iso(11), "activityLine": "Sample task A"},
        {"id": "beta", "name": "Beta Bot", "lastActivityIso": iso(60), "activityLine": "Sample task B"},
    ]
    (work / "snapshot.json").write_text(json.dumps(snap))
    first = subprocess.run([sys.executable, str(ROOT / "scripts/build_office_data.py"), str(work / "snapshot.json"),
                            "--out", str(work / "office-data.json"), "--html", str(work / "index.html"),
                            "--state", str(work / "state.json")], capture_output=True, text=True)
    if first.returncode != 0:
        fail(f"watch test build failed: {first.stderr}")
    state_before = (work / "state.json").read_text()
    # a feeder updates Beta's newest message: 2 minutes ago, and it asks the user something
    snap["bots"][1].update({"lastActivityIso": iso(2), "lastSentence": "Should I merge the sample branch?"})
    (work / "snapshot.json").write_text(json.dumps(snap))
    conf = {"snapshot": "snapshot.json", "state": "state.json", "out": "office-data.json", "html": "index.html",
            "publish": "touch published.flag", "intervalSeconds": 60, "hours": None}
    (work / "watch.json").write_text(json.dumps(conf))
    cfg = rw.load_config(work / "watch.json")
    if rw.check(cfg, once=True) != "ok" or (work / "published.flag").exists():
        fail("--once must not publish")
    if rw.check(cfg, once=False) != "published" or not (work / "published.flag").exists():
        fail("a room change should publish")
    data = json.loads((work / "office-data.json").read_text())
    got = {b["id"]: (b["room"], b["waiting"], b["bubble"]) for b in data["bots"]}
    if got["alpha"][0] != "screen" or got["beta"][0] != "desk":
        fail(f"watcher placed bots against the snapshot clock instead of now: {got}")
    if got["beta"][2] != "Needs you" or got["beta"][1]:
        fail(f"Needs-you placeholder should show without the halo: {got['beta']}")
    if got["alpha"][2] == "Needs you":
        fail("a bot that only aged out of the desk must keep its bubble")
    if (work / "state.json").read_text() != state_before:
        fail("the watcher must never write the bot's state file")
    (work / "published.flag").unlink()
    _time.sleep(1.1)
    if rw.check(cfg, once=False) != "ok" or (work / "published.flag").exists():
        fail("no room change should publish nothing")
    conf["publish"] = "exit 3"
    (work / "watch.json").write_text(json.dumps(conf))
    cfg = rw.load_config(work / "watch.json")
    st = json.loads((work / "room-watch-state.json").read_text())
    st["publishedRooms"]["alpha"]["room"] = "lounge"
    (work / "room-watch-state.json").write_text(json.dumps(st))
    results = [rw.check(cfg, once=False), rw.check(cfg, once=False)]
    if results != ["failed", "paused"]:
        fail(f"two failed publishes should pause the watcher, got {results}")
    if "STOPPED publishing" not in (work / "room-watch.log").read_text():
        fail("the failure stop should be logged")
    conf["publish"] = "YOUR-PUBLISH-COMMAND"
    (work / "watch.json").write_text(json.dumps(conf))
    try:
        rw.load_config(work / "watch.json")
        fail("the example publish placeholder must be refused")
    except SystemExit as exc:
        if "publish" not in str(exc):
            raise
    shutil.rmtree(work, ignore_errors=True)
    print("room watcher: ok")


def test_docs_cover_changes() -> None:
    """Every doc names the activities, the 1-minute page re-read, the room watcher and the Needs-you bubble where it applies."""
    docs = {name: (ROOT / name).read_text() for name in (
        "README.md", "SECURITY.md", "docs/office-data.md", "site/HOSTING.md", "bot/persona.md",
        "bot/skills/build-office/SKILL.md", "bot/skills/refresh-office/SKILL.md", "bot/routines/refresh.txt")}
    need = {
        "README.md": ["treadmill", "dart board", "ping-pong", "At most 4", "prefers-reduced-motion", "every minute", "room_watch.py", "--once", "--stop", "--resume", "STOPPED publishing", "Needs you", "never turns on the orange halo", "never fixed text"],
        "SECURITY.md": ["treadmill", "room_watch.py", "Needs you", "never a token"],
        "docs/office-data.md": ["| 1 (the open page", "--emit-rooms", "--rooms-only", "--bubble-override", "lastSentence", "Needs you", "deployPaused", "prefers-reduced-motion", "at most 4"],
        "site/HOSTING.md": ["every minute", "treadmill", "room_watch.py", "--resume", "flock"],
        "bot/persona.md": ["treadmill", "at most 4", "reduced motion", "every minute", "room_watch.py", "Needs you", "STOPPED publishing", "poll=1"],
        "bot/skills/build-office/SKILL.md": ["1 minute", "treadmill", "at most 4", "room_watch.py", "--once", "STOPPED publishing"],
        "bot/skills/refresh-office/SKILL.md": ["default 1", "room_watch.py", "Needs you", "flock", "treadmill", "saved numbers"],
        "bot/routines/refresh.txt": ["room watcher", "flock", "1-minute"],
    }
    for name, needles in need.items():
        for needle in needles:
            if needle not in docs[name]:
                fail(f"{name} does not cover {needle!r}")
    stale = ["every 5 min", "re-reads every 5", "5 minute page re-read", "poll=5", "Page re-read: 5", "every few minutes", "no activities on the static"]
    for name, text in docs.items():
        for phrase in stale:
            if phrase in text:
                fail(f"{name} still says {phrase!r}")


def test_activities_and_poll() -> None:
    html = (ROOT / "site/index.html").read_text()
    for needle in ("MAX_BOTS:4", "GAP_MIN:20, GAP_MAX:60, DUR:60", "if(RM.matches) return;", "function abortAct(",
                   "b.room==='desk'||b.waiting||b.room!==o.room", "dartBoard", "pongBall", "TREAD_C",
                   "if(!isFinite(mins)) mins = 1;"):
        if needle not in html:
            fail(f"site/index.html is missing {needle!r}")
    snap = fleet(12)
    snap["settings"].pop("pagePollMinutes", None)
    data, _ = build_office(snap)
    if data["settings"]["pagePollMinutes"] != 1:
        fail("the default page re-read should be 1 minute")
    snap = fleet(12)
    snap["settings"]["thresholds"] = {"workingMinutes": 5, "screenMaxMinutes": 180, "coffeeMaxMinutes": 360}
    data, _ = build_office(snap)
    if data["rooms"]["screen"]["rule"] != "Active 5 minutes to 3 hours ago":
        fail(f"legend should show the saved windows: {data['rooms']['screen']}")


def main() -> int:
    test_defaults_and_scale()
    test_thresholds_privacy_and_changes()
    test_files_and_phrases()
    test_activities_and_poll()
    test_docs_cover_changes()
    test_room_watch()
    test_forbidden()
    print("checks passed")
    render_page()
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
