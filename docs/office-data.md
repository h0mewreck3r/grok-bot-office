# Office data

Two JSON shapes. A fleet snapshot is the input the bot (or a test) writes. `office-data.json` is what the page reads. `scripts/build_office_data.py` turns a snapshot into office data. It does not call the network.

The page also accepts the same office data inlined in `site/index.html` between `/*OFFICE-DATA-START*/` and `/*OFFICE-DATA-END*/`, and the Library page keeps it between `/*BOT-OFFICE-DATA-START*/` and `/*BOT-OFFICE-DATA-END*/`.

## Settings block

The bot keeps this as one short memory fact, under 500 characters, and replaces the whole fact on each change. The page file still stores the full object below. Room times, privacy, refresh mode, and (on a static office) the page re-read interval are all in this one block.

| Field | Values | Default |
| --- | --- | --- |
| `hosting` | `static` or `canvas` | `static` (the 3D office). `canvas` is the Library page, used only when the user skips hosting. |
| `refreshMode` | `ondemand`, `timed`, `scheduled` | `ondemand` |
| `timedEveryHours` | whole number 1–24 | 4 |
| `wakingHours` | `{ "start": "HH:MM", "end": "HH:MM" }` or null | null is allowed; the demo stores 07:00–22:00 |
| `scheduleTimes` | list of `HH:MM` | empty |
| `scheduleDays` | `mon` … `sun` | all seven |
| `privacy` | `private` or `full` | `private` |
| `timezone` | IANA name | The account's zone. The script uses `UTC` only when the field is omitted, so tests stay stable. The bot must set the account zone before it builds. |
| `thresholds.workingMinutes` | whole minutes, at least 1 | 10 |
| `thresholds.screenMaxMinutes` | whole minutes | 180 (3 hours) |
| `thresholds.coffeeMaxMinutes` | whole minutes | 360 (6 hours) |
| `pagePollMinutes` | whole number 1–120 | 1 (the open page re-reads the file every 60 seconds) |
| `openRequestWorkingMinutes` | whole minutes 1–1440 | 30 |
| `homeHref` | site path or http(s) URL, optional | none |
| `homeLabel` | short back-link label, optional | none |

`wakingHours.start` must be earlier the same day than `wakingHours.end`. A window that crosses midnight is rejected. Use a schedule instead.

`scheduled` mode needs at least one `scheduleTimes` entry.

### Room windows

The three numbers must satisfy:

`workingMinutes < screenMaxMinutes < coffeeMaxMinutes`

That rule is what keeps the rooms from overlapping or leaving a gap.

| Room | Who is in it |
| --- | --- |
| Desks | Latest activity is within `workingMinutes`, an unanswered user message is still inside `openRequestWorkingMinutes` (working, no orange halo), or the bot is waiting on the user (any age, orange halo). |
| Screen room | Older than the working window, and at most `screenMaxMinutes`. |
| Coffee bar | Older than the screen room, and at most `coffeeMaxMinutes`. |
| Lounge | Older than the coffee bar, or no activity at all. |

The ends are inclusive. With the defaults, 10 minutes is still a desk, 180 minutes is still the screen room, and 360 minutes is still the coffee bar. One minute later, the bot is in the next room.

The page legend prints the active numbers from `rooms` (built from the saved thresholds), not a fixed sentence. With no `rooms` block the page builds the same lines from `settings.thresholds`. Change `workingMinutes` to 5 and the screen room line reads `Active 5 minutes to 3 hours ago`. Defaults read:

- Desks: Working in the last 10 minutes, an open request in the last 30 minutes, or waiting on you
- Screen room: Active 10 minutes to 3 hours ago
- Coffee bar: Active 3 hours to 6 hours ago
- Lounge: No activity for over 6 hours

## Page re-read

`pagePollMinutes` is how often an **open static page** re-reads `office-data.json`. It does that in every refresh mode, including on demand, because a rebuild may already be sitting in the file. The re-read does not spend tokens and it is not how often the bot runs.

The big type on the wall sign is the **bot** refresh:

- `refreshMode: "ondemand"`: the sign says **When you ask** / **Refreshes when you ask**. It does not count down. The file re-read is a small line under that.
- `timed` or `scheduled`: the big type counts down to `page.nextDataRefreshIso`, the next bot run. While that run is due and the file is still older than the slot, a green **Checking now** line shows. Outside `wakingHours`, the big type is the next start clock time in `timezone` (for example `7:00 AM`) instead of a long countdown.
- The small line under the sign is the file re-read (`Re-reads the data file every 1 min` with the default).
- The static refresh sign, once pinned, can change that file interval for **this browser** (1–120). That override is stored in `localStorage` under `bot-office-page-poll-minutes`. Tell the bot if you want the saved settings block changed too.
- A Library page cannot write the setting back and cannot re-read a file. Hide the page re-read control and the file-re-read line when `hosting` is `canvas`. Change rooms, privacy, and refresh by telling the bot.
- `?poll=` is a test override in **seconds**. `?data=some-file.json` loads another JSON file in the same folder. The file name may only contain letters, digits, dots, underscores, and hyphens.

The open page re-reading a file does not spend bot tokens.

## Snapshot (input)

```json
{
  "nowIso": "2026-12-07T18:00:00+00:00",
  "settings": {},
  "nextDataRefreshIso": null,
  "usage": { "available": false, "reason": "Usage could not be read. No figures are shown." },
  "chart": { "labels": ["9 AM", "10 AM"], "values": [1, 2], "sample": false },
  "bots": [
    {
      "id": "example-bot",
      "name": "Example Bot",
      "role": "A short role",
      "minutesAgo": 4,
      "lastActivityIso": "2026-12-07T17:56:00+00:00",
      "lastActivityKind": "chat",
      "waiting": false,
      "openRequest": false,
      "waitingOn": "",
      "waitingAsked": "",
      "activityLine": "",
      "avatar": null,
      "basis": "verified",
      "lastSentence": "",
      "asksUser": false
    }
  ]
}
```

`minutesAgo` and `lastActivityIso` are alternatives. If both are set, `lastActivityIso` wins. Timestamps need an offset.

`lastActivityKind` is `chat`, `routine`, `file`, or `none`.

`openRequest` means the latest message is from the user and the bot has not answered. For the first `openRequestWorkingMinutes` (default 30) that bot is working at a desk, with no orange halo. After that it is waiting on the user. `waiting` still means waiting on the user immediately, unless a fresh open request is inside that window.

`activityLine` and `waitingOn` are kept only when privacy is `full`, and only after a scrub that drops emails, dollar amounts, and token-shaped strings. Private mode stores none of that text.

`waitingAsked` is the note for the waiting row. In full detail it is kept after the same scrub. In private mode it is kept only when the whole value is a timestamp (`2026-12-07T17:56:00+00:00`, `Mon Dec 7, 5:56 PM UTC`, or `5:56 PM`). Any other text is dropped. The row then shows the last activity time, or `Waiting on you` when there is no time.

`lastSentence` and `asksUser` are optional and only read by the room watcher's "Needs you" check (see below). `lastSentence` is the last sentence of the bot's newest message; `asksUser: true` says outright that it asks the user something. Neither is ever copied into `office-data.json`, the inline copy, or the Library page.

`avatar` may be `avatars/<file>`, an `https://` URL, a small `data:image/` URL, or null.

`chart.values` must be the same length as `labels`, all zero or positive integers. An empty chart is valid. The page then says there is no activity chart. Do not invent values. `sample: true` stamps the chart as demo data.

`activityStamps` is an optional list of ISO timestamps the bot already read. When `chart.values` is empty, the script bins those stamps into the 12 hours ending at `now` and titles the chart "Activity per hour". It does not read transcripts.

`rosterChange` on the output is `{ "added": [], "removed": [], "line": null }`. `line` is `Added: A, B / Removed: C` when the previous state file has a roster and this fleet differs. The first build, with no previous roster, leaves `line` null. The next build stores the new roster and a null line, so the banner lasts one refresh. Hide the page re-read control when `hosting` is `canvas`.

### Usage object

Real refresh, success:

```json
{
  "available": true,
  "sample": false,
  "weeklyUsedPct": 42,
  "grokBotPct": 18,
  "sharedNote": "Weekly limit is shared with other apps on the plan",
  "resetIso": "2026-12-14T18:00:00+00:00",
  "checkedAt": "2026-12-07T18:00:00+00:00",
  "byBot": [["Example Bot", 8]],
  "basis": "verified"
}
```

Failure, or anything without a numeric `weeklyUsedPct` between 0 and 100:

```json
{
  "available": false,
  "reason": "Usage could not be read. No figures are shown."
}
```

The page must show that reason and no percent. `byBot` rows whose names are not in this fleet are summed into one `Other bots` row, so the shares still add up. The wall keeps at most five rows, folding any extras into that same row. `sample: true` is only for the repo demo. A real refresh must not set it, and must not reuse the demo's 42.

## Office data (output)

`schemaVersion` is 1.

Top-level keys: `refreshedAt`, `refreshedIso`, `settings`, `scale`, `rooms`, `bots`, `waiting`, `activity`, `chart`, `usage`, `rosterChange`, `page`.

`rooms.desk|screen|coffee|lounge` each have `name`, `color`, and `rule`. The rule is the legend line, with the active thresholds.

`scale`:

| Field | Meaning |
| --- | --- |
| `floorLimit` | 20 |
| `designedFor` | `fewer than 20 bots` |
| `onFloor` | how many are drawn |
| `listedOnly` | how many are list-only |
| `slotCap` | desks 14, screen 10, coffee 9, lounge 7 |
| `note` | null, or a sentence when someone is list-only |

Seats are handed out in `home` order (sorted by id). A bot is on the floor only while the floor is under 20 and that room still has a free slot. Everyone else has `onFloor: false`. The side panel still lists them, marked "Listed only". The page also refuses to draw a 21st bot if a file forgets the flag.

Each bot:

| Field | Meaning |
| --- | --- |
| `id`, `name`, `role`, `initials` | Identity. Initials are generated. |
| `home` | Stable seat order. |
| `color` | Orb color. Orange is not used. Orange means waiting. |
| `room` | `desk`, `screen`, `coffee`, or `lounge`. |
| `onFloor` | Drawn on the floor or listed only. |
| `waiting`, `active` | Waiting flag, and whether the working window applies. |
| `why` | Time-based reason. No message text. |
| `bubble` | Generic line, or a short full-detail line. |
| `last`, `lastIso`, `lastMs` | Latest activity. `last` is `none` when unknown. |
| `basis` | `verified`, `inferred`, or `unknown`. |
| `avatar` | URL or path, or null. |

`waiting[]`: `{ bot, item, asked, basis }`. In private mode `item` is `Waiting on you`, and `asked` is only a timestamp or `Waiting on you`. Request text never lands in either field.

`activity[]`: up to 8 rows, `{ t, bot, color, text }`, newest first. `text` follows the privacy mode.

`page`:

| Field | Meaning |
| --- | --- |
| `pollMinutes` | Copy of `pagePollMinutes`. |
| `refreshMode` | Copy of the mode. |
| `countdown` | false for on demand, true otherwise. |
| `nextDataRefreshIso` | Optional. When the bot expects to rebuild. The page does not require it. |
| `wallHint` | `Refreshes when you ask`, or `Next bot refresh`. The file re-read is a separate small line on the sign. |

## Change detection

The state file the script writes (not served to the page) is:

```json
{
  "schemaVersion": 1,
  "fingerprint": { "example-bot": { "room": "desk", "waiting": false, "lastMs": 0 } },
  "usageFingerprint": { "available": false },
  "refreshedIso": "2026-12-07T18:00:00+00:00"
}
```

- Same fingerprint and same usage: `CHANGED: no`. Outputs are not rewritten.
- Same fingerprint, different usage: `CHANGED: usage-only`. Outputs are rewritten. Post nothing.
- Anything else: `CHANGED: yes`. Outputs are rewritten. Post nothing unless the user asked.

## Room-watcher flags

`build_office_data.py` has four flags used only by the optional `scripts/room_watch.py`. The bot's own refresh does not use them.

| Flag | What it does |
| --- | --- |
| `--now now` or `--now <ISO>` | Places bots against this clock instead of the snapshot's `nowIso`, so rooms follow the time that has passed since the last refresh. |
| `--emit-rooms` | Prints one JSON line, `{"bots": {id: {name, room, waiting, lastMs}}}`, and writes nothing. |
| `--rooms-only` | Writes `--out`, `--html` and `--canvas` even when nothing changed, and never writes `--state`, so the bot's next refresh still sees every move as `CHANGED: yes`. |
| `--bubble-override FILE` | Only together with `--rooms-only`. `FILE` is `{"bubbles": {id: text}}`; those bots' bubbles use that text (scrubbed, at most 40 characters) for this write only. The watcher uses it for the "Needs you" placeholder. The next normal build restores the usual bubble. |

## Room watcher

`scripts/room_watch.py --config <file>` republishes the static office only when a bot's room or waiting flag changes. Config keys (paths are relative to the config file; see `scripts/room-watch.example.json`):

| Key | Meaning |
| --- | --- |
| `snapshot` | The fleet snapshot the bot's last refresh wrote. Required. |
| `state` | The bot's build state file (`--state`). Read-only here; used for the "Needs you" check. |
| `out`, `html` | `site/office-data.json` and `site/index.html`. `out` is required. |
| `publish` | Your own publish command, run by the shell from the config's folder. Required. The example placeholder is refused. Tokens come from environment variables, never this file. |
| `check` | Optional command run after a publish; it must exit 0. |
| `intervalSeconds` | Default 60, minimum 30. |
| `hours` | `{"start": "HH:MM", "end": "HH:MM"}` in `timezone` (or the snapshot's zone), or null for all day. |
| `needsYou` | Default true. The "Needs you" placeholder bubble. |
| `watchState`, `lock`, `log` | Its own state file, the publish lock (`flock`), and its log. |

Baseline: the rooms it last published; before its first publish, or after the bot republished `office-data.json` itself, the rooms in that file.

"Needs you": on a publish that a room or waiting change already triggered, a bot gets the bubble "Needs you" when it moved rooms, its `lastMs` is newer than the `lastMs` in the bot's state file (a newer message than the one its bubble was written for), that message is inside `workingMinutes`, it is not already waiting, and `asksUser` is true or `lastSentence` ends in a question mark or carries an ask phrase ("want me to", "should I", "do you want", "would you like", "let me know", "can you", "could you", "your call" and similar; quoted phrases are ignored). It does not set `waiting` and does not turn on the orange halo.

Failure stop: after two failed publishes or checks in a row it sets `deployPaused`, logs `STOPPED publishing` and exits. `--resume` clears it. `--once` is a dry run that changes nothing. `--stop` stops a running loop.

## Activities (page only)

The static page's treadmill, dart board and ping-pong table are not in this data. The page picks idle bots itself: `room` not `desk`, `waiting` false, seated, not selected. Every 20–60 s, for about 60 s; 1 on the treadmill, 1 at darts, 2 at the table, at most 4 at once. A new file that moves a bot to a desk, sets `waiting`, or changes its `room` ends its activity at once. Nothing runs under `prefers-reduced-motion`.

## Scale

Designed for fewer than 20 bots. The caps above are how a larger fleet degrades: the floor stays one floor, and the rest of the names stay in the list. The layout does not add rooms or a second floor.
