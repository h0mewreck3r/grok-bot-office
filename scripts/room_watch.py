#!/usr/bin/env python3
"""Bot Office room watcher: republish the static office only when a bot's room or waiting flag changes.

Optional, static office only. No LLM, no network of its own, no secrets in this file or its config.

Every intervalSeconds (default 60), inside the optional hours window:
  1. place every bot against the current clock from the last fleet snapshot
     (build_office_data.py SNAPSHOT --now now --emit-rooms; read-only)
  2. compare with the rooms it last published (its own watch-state file; before its first publish,
     the rooms in office-data.json)
  3. only if a bot's room or waiting flag changed, or a bot was added or removed:
     build_office_data.py --now now --rooms-only (rewrites office-data.json and the inline copy,
     never the bot's --state file), then run YOUR publish command, then the optional check command.
     Nothing changed: nothing is written, published or logged.

Bots move rooms over time on their own (desk -> screen room -> coffee bar -> lounge) as their last
activity ages, so the floor stays close to real time between the bot's own refreshes. Bubbles still
come from the bot's refresh; the watcher never writes bubble text except the optional placeholder.

"Needs you" placeholder (needsYou: true): when a bot moved because the snapshot shows a newer message
than the one its bubble was written for, that message is inside the working window, the bot is not
already formally waiting, and the message's last sentence asks the user something (a question mark
or an ask phrase), the bot's bubble reads "Needs you" for that publish only. It never turns on the
orange halo. Only `lastSentence` / `asksUser` fields in the snapshot are read for this; they are never
published.

  python3 scripts/room_watch.py --config office-watch.json           run the loop (use nohup)
  python3 scripts/room_watch.py --config office-watch.json --once    dry run: print what it WOULD publish
  python3 scripts/room_watch.py --config office-watch.json --stop    stop a running loop
  python3 scripts/room_watch.py --config office-watch.json --resume  clear a failure stop, then start again

Two failed publishes in a row: the watcher stops publishing, marks deployPaused in its state and exits.
See scripts/room-watch.example.json and the README "Change-triggered room publishing" section.
"""

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build_office_data.py"
PLACEHOLDER = "Needs you"
MAX_FAILS = 2
ASK_RE = re.compile(
    r"\b(want me to|should i|do you want|would you like|shall i|please approve|if you approve|your call|"
    r"let me know|which one|can you|could you|need you to|your (?:ok|okay|yes|go-ahead))\b",
    re.I,
)
SECRET_ENV = re.compile(r"(?i)(token|secret|key|password)")


def load_config(path: Path) -> dict:
    raw = json.loads(path.read_text())
    base = path.resolve().parent

    def p(key, default=None):
        value = raw.get(key, default)
        if not value:
            return None
        value = Path(value)
        return value if value.is_absolute() else base / value

    cfg = {
        "snapshot": p("snapshot"),
        "state": p("state"),
        "out": p("out"),
        "html": p("html"),
        "watchState": p("watchState", "room-watch-state.json"),
        "lock": p("lock", "office-publish.lock"),
        "log": p("log", "room-watch.log"),
        "publish": str(raw.get("publish") or "").strip(),
        "check": str(raw.get("check") or "").strip(),
        "interval": max(30, int(raw.get("intervalSeconds", 60))),
        "hours": raw.get("hours"),
        "timezone": raw.get("timezone"),
        "needsYou": bool(raw.get("needsYou", True)),
        "workdir": base,
    }
    for key in ("snapshot", "out"):
        if not cfg[key]:
            raise SystemExit(f"config needs {key!r}")
    if not cfg["publish"] or "YOUR-" in cfg["publish"]:
        raise SystemExit("config needs your own publish command in 'publish' (the example's placeholder is not a command)")
    return cfg


def read_json(path: Path | None):
    if not path:
        return None
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1))
    os.replace(tmp, path)


def zone(cfg) -> ZoneInfo:
    tz = cfg["timezone"] or ((read_json(cfg["snapshot"]) or {}).get("settings") or {}).get("timezone") or "UTC"
    try:
        return ZoneInfo(tz)
    except Exception:
        return ZoneInfo("UTC")


def stamp(cfg) -> str:
    return dt.datetime.now(zone(cfg)).strftime("%Y-%m-%d %H:%M:%S %Z")


def log(cfg, msg: str) -> None:
    cfg["log"].parent.mkdir(parents=True, exist_ok=True)
    with cfg["log"].open("a") as fh:
        fh.write(f"{stamp(cfg)} {scrub(msg)}\n")


def scrub(text: str) -> str:
    """Drop the value of any secret-looking environment variable from text before it is printed or logged."""
    for name, value in os.environ.items():
        if value and len(value) >= 8 and SECRET_ENV.search(name):
            text = text.replace(value, "[hidden]")
    return text


def minutes(hhmm: str) -> int:
    h, m = str(hhmm).split(":")
    return int(h) * 60 + int(m)


def in_hours(cfg) -> bool:
    hours = cfg["hours"]
    if not hours:
        return True
    now = dt.datetime.now(zone(cfg))
    cur = now.hour * 60 + now.minute
    return minutes(hours["start"]) <= cur < minutes(hours["end"])


def build_cmd(cfg, *extra: str) -> list[str]:
    return [sys.executable, str(BUILD), str(cfg["snapshot"]), "--now", "now", *extra]


def computed_rooms(cfg) -> dict:
    r = subprocess.run(build_cmd(cfg, "--emit-rooms"), capture_output=True, text=True, timeout=120)
    for line in reversed(r.stdout.splitlines()):
        if line.startswith("{"):
            return json.loads(line)["bots"]
    raise RuntimeError(f"build_office_data.py --emit-rooms gave no rooms (exit {r.returncode}): {r.stderr.strip()[-160:]}")


def published_rooms(cfg) -> dict | None:
    data = read_json(cfg["out"])
    if not data or not isinstance(data.get("bots"), list):
        return None
    return {b["id"]: {"name": b.get("name"), "room": b.get("room"), "waiting": bool(b.get("waiting"))} for b in data["bots"]}


def diff_rooms(base: dict, cur: dict) -> list[str]:
    out = []
    for bid, c in cur.items():
        b = base.get(bid)
        if b is None:
            out.append(f"{c['name']} added ({c['room']})")
            continue
        if b.get("room") != c["room"]:
            out.append(f"{c['name']} room {b.get('room')} -> {c['room']}")
        if bool(b.get("waiting")) != bool(c["waiting"]):
            out.append(f"{c['name']} waiting {bool(b.get('waiting'))} -> {bool(c['waiting'])}")
    for bid, b in base.items():
        if bid not in cur:
            out.append(f"{b.get('name', bid)} removed")
    return out


def baseline(cfg, st: dict):
    base = st.get("publishedRooms")
    pub = published_rooms(cfg)
    if base is not None and st.get("pending"):
        return base, "watch state (last publish failed)"
    if base is not None and st.get("everPublished"):
        try:  # the bot's own refresh rewrote office-data.json after our last publish: that is the new baseline
            if cfg["out"].stat().st_mtime > float(st.get("publishedEpoch", 0)) + 1 and pub is not None:
                return pub, "office-data.json (republished by the bot)"
        except OSError:
            pass
        return base, "watch state"
    if pub is not None:
        return pub, "office-data.json"
    return base, "watch state"


def last_sentence(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text or "", flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paras:
        return ""
    last = " ".join(paras[-1].split())
    parts = [x for x in re.split(r"(?<=[.!?])\s+", last) if x.strip()]
    return parts[-1] if parts else last


def asks_user(text: str) -> bool:
    """Cheap wording check, no LLM: the last sentence ends in a question mark or carries an ask phrase."""
    sent = last_sentence(text)
    bare = re.sub(r'"[^"]*"|\u201c[^\u201d]*\u201d', " ", sent)  # ignore quoted phrases
    return bare.rstrip("\"')]*_ ").endswith("?") or bool(ASK_RE.search(bare))


def placeholders(cfg, base: dict | None, cur: dict) -> dict:
    """{bot id: reason} for bots whose bubble should read "Needs you" on this publish."""
    snap = read_json(cfg["snapshot"]) or {}
    raw = {str(b.get("id")): b for b in snap.get("bots") or [] if isinstance(b, dict)}
    state = read_json(cfg["state"]) or {}
    written = (state.get("fingerprint") or {})
    th = ((snap.get("settings") or {}).get("thresholds") or {})
    working_ms = int(th.get("workingMinutes", 10)) * 60 * 1000
    now_ms = int(time.time() * 1000)
    out = {}
    for bid, c in cur.items():
        b = (base or {}).get(bid)
        moved = b is not None and b.get("room") != c["room"]
        ref = (written.get(bid) or {}).get("lastMs")
        last_ms = int(c.get("lastMs") or 0)
        new_msg = bool(last_ms) and ref is not None and last_ms > int(ref)
        fresh = bool(last_ms) and now_ms - last_ms <= working_ms
        bot = raw.get(bid) or {}
        asks = bool(bot.get("asksUser")) or asks_user(str(bot.get("lastSentence") or ""))
        if moved and new_msg and fresh and asks and not c["waiting"]:
            out[bid] = f"{c['name']} moved {b.get('room')} -> {c['room']} on a new message that asks you something"
    return out


def run(cmd: str, cfg) -> tuple[bool, str]:
    try:
        r = subprocess.run(cmd, shell=True, cwd=str(cfg["workdir"]), capture_output=True, text=True, timeout=600)
    except subprocess.TimeoutExpired:
        return False, "timed out"
    if r.returncode != 0:
        lines = [l.strip() for l in scrub((r.stdout or "") + "\n" + (r.stderr or "")).splitlines() if l.strip()]
        return False, f"exit {r.returncode}" + (f": {lines[-1][:160]}" if lines else "")
    return True, "ok"


class Lock:
    def __init__(self, path: Path, wait_s: float):
        self.path, self.wait_s, self.fh = path, wait_s, None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fh = open(self.path, "a+")
        end = time.time() + self.wait_s
        while True:
            try:
                fcntl.flock(self.fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except BlockingIOError:
                if time.time() >= end:
                    self.fh.close()
                    self.fh = None
                    raise TimeoutError("publish lock busy")
                time.sleep(2)

    def __exit__(self, *_):
        if self.fh:
            fcntl.flock(self.fh, fcntl.LOCK_UN)
            self.fh.close()


def check(cfg, once: bool) -> str:
    st = read_json(cfg["watchState"]) or {}
    base, source = baseline(cfg, st)
    cur = computed_rooms(cfg)
    changes = diff_rooms(base, cur) if base is not None else ["no baseline yet"]
    if st.get("pending") and not changes:
        changes = ["retry: last publish failed"]
    ph = placeholders(cfg, base, cur) if (cfg["needsYou"] and changes) else {}
    if once:
        print("baseline:", source)
        print("hours:", "inside" if in_hours(cfg) else "outside (the loop would sleep)")
        for bid, c in cur.items():
            b = (base or {}).get(bid)
            was = f"{b.get('room')} waiting={bool(b.get('waiting'))}" if b else "-"
            print(f"  {c['name'][:24]:24} {c['room']:7} waiting={c['waiting']!s:5} | published: {was}")
        if st.get("deployPaused"):
            print("NOTE: publishing is paused after 2 failures in a row (run --resume after fixing it)")
        print("WOULD PUBLISH:", "yes" if changes else "no")
        for line in changes:
            print("  -", line)
        for reason in ph.values():
            print('  "Needs you":', reason)
        return "ok"
    if not changes:
        return "ok"
    if st.get("deployPaused"):
        return "paused"
    extra = ["--rooms-only", "--out", str(cfg["out"])]
    if cfg["html"]:
        extra += ["--html", str(cfg["html"])]
    override = cfg["watchState"].with_name("room-watch-bubbles.json")
    if ph:
        write_json(override, {"bubbles": {bid: PLACEHOLDER for bid in ph}})
        extra += ["--bubble-override", str(override)]
    w = subprocess.run(build_cmd(cfg, *extra), capture_output=True, text=True, timeout=120)
    if w.returncode != 0 or "wrote" not in w.stdout:
        ok, detail = False, f"writing office data failed (exit {w.returncode})"
    else:
        ok, detail = run(cfg["publish"], cfg)
        if ok and cfg["check"]:
            ok, detail = run(cfg["check"], cfg)
            detail = "check " + detail
    if ok:
        st.pop("pending", None)
        st.update({"publishedRooms": {k: {"name": v["name"], "room": v["room"], "waiting": v["waiting"]} for k, v in cur.items()},
                   "everPublished": True, "publishedEpoch": time.time(), "lastPublish": stamp(cfg), "failuresInARow": 0})
        write_json(cfg["watchState"], st)
        log(cfg, "PUBLISH " + "; ".join(changes) + (" | Needs you: " + ", ".join(cur[b]["name"] for b in ph) if ph else ""))
        return "published"
    fails = int(st.get("failuresInARow", 0)) + 1
    st["failuresInARow"] = fails
    st["pending"] = {"at": stamp(cfg)}
    log(cfg, f"ERROR {detail} | failures in a row: {fails}")
    if fails >= MAX_FAILS:
        st["deployPaused"] = True
        log(cfg, f"STOPPED publishing after {MAX_FAILS} failures in a row; fix the cause, then run --resume")
    write_json(cfg["watchState"], st)
    return "paused" if st.get("deployPaused") else "failed"


def pid_file(cfg) -> Path:
    return cfg["watchState"].with_name("room-watch.pid")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Republish the Bot Office only when a room or waiting flag changes")
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--once", action="store_true", help="dry run: print what would be published, change nothing")
    ap.add_argument("--stop", action="store_true", help="stop a running watcher")
    ap.add_argument("--resume", action="store_true", help="clear the failure stop")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    if args.stop:
        try:
            pid = int(pid_file(cfg).read_text().strip())
            os.kill(pid, signal.SIGTERM)
            print(f"stopped room watcher pid {pid}")
        except (OSError, ValueError):
            print("no running room watcher found")
        return 0
    if args.resume:
        st = read_json(cfg["watchState"]) or {}
        st.update({"deployPaused": False, "failuresInARow": 0})
        write_json(cfg["watchState"], st)
        print("publishing resumed; start the loop again")
        return 0
    if args.once:
        try:
            with Lock(cfg["lock"], 60):
                check(cfg, once=True)
        except TimeoutError as exc:
            print(f"WOULD PUBLISH: unknown ({exc}, try again)")
        return 0
    pid_file(cfg).parent.mkdir(parents=True, exist_ok=True)
    pid_file(cfg).write_text(str(os.getpid()))
    log(cfg, f"START room watcher pid {os.getpid()} every {cfg['interval']} s")
    while True:
        t0 = time.time()
        if in_hours(cfg):
            try:
                with Lock(cfg["lock"], cfg["interval"] * 0.8):
                    if check(cfg, once=False) == "paused":
                        log(cfg, "EXIT room watcher (publishing paused)")
                        return 1
            except TimeoutError:
                pass  # a manual publish holds the lock; try again next time
            except Exception as exc:  # one bad check never ends the loop
                log(cfg, f"ERROR check failed: {type(exc).__name__}: {str(exc)[:160]}")
        time.sleep(max(5, cfg["interval"] - (time.time() - t0)))


if __name__ == "__main__":
    sys.exit(main())
