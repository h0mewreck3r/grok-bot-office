# Bot Office

A Grok Bot that draws your own bots as a small 3D isometric office and keeps the picture up to date. The 3D page on a free static host is the default. A flat Library page is only the fallback when you skip hosting.

Each bot sits in a room based on how recently it was active. Desks mean working now, or waiting on you (orange halo). The screen room, coffee bar, and lounge are the older rooms. Bots glide between seats. Speech bubbles fade in and out. Bots that are not at a desk and not waiting sometimes walk over to an activity for about a minute: a compact treadmill and a wall dart board in the gap between the lounge and the coffee bar, and a ping-pong table in the gap between the desks and the screen room. A bot list, a recent activity list, a usage screen, and an activity chart sit around the floor. The static page has a day and night toggle.

![Sample Bot Office, sample art on fake bots, with all four activity spots in use](docs/demo-office.png)

The picture above is the sample fleet (Research Bot, Inbox Bot, and the rest), with the treadmill, the dart board and both ping-pong spots in use. The check script starts those four on purpose for the picture; a live page rarely fills all four at once. The demo avatars are sample art, and installs use each user's own bot pictures. The usage number on that demo is fake and marked Sample. A real install reads your fleet and your plan. If usage cannot be read, the screen says so and shows no percent.

This office is one floor, built for **fewer than 20 bots**. Past that, extra bots stay in the side list instead of breaking the layout. There is no second floor.

## Install

The [grok-bot.directory](https://grok-bot.directory) listing is being re-published. Meanwhile, build the bot from this repo. This repo does not include anyone else's logins or chat history.

### Build it from this repo

Paste this into a brand-new Grok Bot:

```text
Set yourself up as Bot Office from https://github.com/h0mewreck3r/grok-bot-office: use bot/persona.md as your description, save bot/skills/build-office and bot/skills/refresh-office as skills, then run build-office. Only add the timed refresh from bot/routines/refresh.txt if I ask.
```

Source: https://github.com/h0mewreck3r/grok-bot-office

If you are creating the bot by hand, paste `bot/persona.md` as the description and add the two skills:

- `bot/skills/build-office` for first setup
- `bot/skills/refresh-office` for later refreshes and setting changes

The timed and scheduled routine text is `bot/routines/refresh.txt`. Its first line is `stop early and post nothing if nothing changed since the last run`.

## Setup choices

The bot asks once. Reply `defaults` for the easy path.

The bot opens with "Pick the defaults below or change any of them." and one line of the actual defaults, including the time zone it detected on the account. Skipping a choice keeps that default. Skipping hosting publishes the flat Library page, which is a snapshot and has no page re-read setting.

| Choice | Default | What skipping does |
| --- | --- | --- |
| Where it lives | 3D office. The bot deploys it to Cloudflare Pages after you say yes, or attaches a zip with the GitHub Pages and Cloudflare Pages Direct Upload steps in that same message. You do not paste a token into the chat. | Flat Library page. A snapshot. No page re-read setting. |
| When it refreshes | On demand, only when you ask. | Stays on demand. |
| How much it says | Private. Names, roles, room, times, and "working" or "waiting on you". | Stays private. Full detail is the other option: short real activity lines, and what each bot is waiting on. |
| Room times | Desks: last 10 minutes, an open request in the last 30 minutes, or waiting on you. Screen room: 10 minutes to 3 hours. Coffee bar: 3 to 6 hours. Lounge: over 6 hours. | Keeps those windows. |
| Page re-read | 1 minute, in every mode, on the static office only. The small line on the wall, not the bot's own countdown. | Stays at 1 minute. Hidden when the office is a Library page. |
| Time zone | The account zone, shown in the defaults line. | Uses that zone. There is no separate city-time choice. |

Room windows have to stay in order: the working window ends before the screen room ends, and the screen room ends before the coffee bar ends. The legend on the page always shows the numbers that are saved, never fixed text: set the desks to 5 minutes and the screen room line reads "Active 5 minutes to 3 hours ago".

Office settings: tell the bot in its chat. For example, "set the coffee bar to 8 hours", "switch to full detail", "refresh only when I ask". On the static office you can also say "set the page re-read to 15 minutes". The same line is on the page.

## Refresh, and what it costs

On demand costs the least. The bot only reads the fleet when you ask, so a quiet day costs nothing.

Timed and scheduled cost more. Each run has to look at the fleet to see whether anything moved, and that look spends tokens even when the bot then stops and posts nothing. Reading full transcripts costs more than private mode, which only needs times and a short status.

The big type on the wall is the next bot run. In on-demand mode it says "Refreshes when you ask" and shows when the data was last updated. In timed or scheduled mode it counts down to that run. Outside waking hours it shows the next start time, such as "7:00 AM". While a run is due, a green "Checking now" line appears. The open page also re-reads its data file every minute by default (`pagePollMinutes`, 1 to 120), in every mode, including on demand. That re-read is the small line under the sign. It does not spend tokens. So a new `office-data.json` shows up on an open page within about a minute of being published, without a reload.

A normal refresh does not post a chat message. The bot posts if you asked it something, or if the refresh failed.

## Activities

The static 3D office has three small activity spots, drawn compact so the gaps still feel open:

| Spot | Where | Bots at once |
| --- | --- | --- |
| Treadmill | Gap between the lounge and the coffee bar, set out from the left wall, runner centered on the belt | 1 |
| Dart board | On the left wall beside the treadmill; the thrower stands a short way out and three darts stick per round | 1 |
| Ping-pong table | Gap between the desks and the screen room; a ball bounces between the two players | 2 (it only starts when two bots are free) |

How it behaves:

- Every 20 to 60 seconds the page may send one idle bot (or two, for ping-pong) to a free spot for about 60 seconds, then walk it back to its seat. At most 4 bots are at activities at once, so every spot can be in use together.
- Only bots that are not at a desk, not waiting on you, not mid-walk and not selected are picked.
- A bot leaves its activity at once when new data moves it to a desk, marks it waiting, or changes its room. If one ping-pong player leaves, the other leaves too.
- Activities are off when the browser asks for reduced motion (`prefers-reduced-motion`).
- They run only in the browser. They are not in `office-data.json`, they never change a bot's room, and they cost no tokens.
- The flat Library page has no activities. It is a snapshot with no animation loop.

## Change-triggered room publishing (optional, static office only)

Between the bot's own refreshes, bots still age out of rooms (desk to screen room after the working window, and so on). `scripts/room_watch.py` is a small box-side watcher, with no LLM and no tokens, that keeps the floor close to real time:

1. Every 60 seconds (inside optional hours) it places every bot against the current clock from the last fleet snapshot (`build_office_data.py --now now --emit-rooms`, read-only).
2. It compares that with the rooms it last published (its own state file; before its first publish, `office-data.json`).
3. Only when a bot's room or waiting flag changed, or a bot was added or removed, it rewrites `office-data.json` and the inline copy with `--rooms-only` (never the bot's `--state` file, so the bot's next refresh still sees every change), runs **your** publish command, then your optional check command. Nothing changed: nothing is written, published or logged.

Setup: copy `scripts/room-watch.example.json` to `work/office-watch.json` (a `work/` folder beside `site/`, ignored by git), have the bot's refresh keep its snapshot and state in `work/` as well, point `snapshot`, `state`, `out` and `html` at the files the bot's refresh uses (paths are relative to the config file), and replace the `publish` placeholder with your own deploy command. The watcher refuses to start while the placeholder is still there. Tokens never go in the config: start the watcher from a shell where they are already environment variables (for Cloudflare, `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`, as in `site/HOSTING.md`). The bot's own deploys should take the same lock: `flock <lock> <deploy command>`.

```bash
python3 scripts/room_watch.py --config work/office-watch.json --once     # dry run: what it would publish
nohup python3 scripts/room_watch.py --config work/office-watch.json >/dev/null 2>&1 &   # run
python3 scripts/room_watch.py --config work/office-watch.json --stop     # stop
python3 scripts/room_watch.py --config work/office-watch.json --resume   # after a failure stop, then run again
```

Failure stop: two failed publishes (or checks) in a row and the watcher stops publishing, logs `STOPPED publishing`, sets `deployPaused` in its state file and exits. Fix the cause, run `--resume`, then start it again. Its log has one short line per publish or error, with secret-looking environment values hidden.

**"Needs you" bubble (optional, `needsYou: true`).** When the watcher publishes because a bot moved, and the snapshot shows a newer message for that bot than the one its bubble was written for, inside the working window, and that message's last sentence asks you something (ends in a question mark, or says "want me to", "should I", "let me know" and similar), that bot's bubble reads "Needs you" for that publish only. A bot that is simply moving keeps its normal bubble. It never turns on the orange halo; only a real waiting flag does that. The check reads only two optional snapshot fields, `lastSentence` and `asksUser`, and neither is ever published. Something has to update the snapshot between the bot's refreshes for this to fire (a feeder script you run); without one the watcher only makes the clock-driven moves.

The watcher's minimum interval is 30 seconds. The bot's own refresh still writes the bubbles; the watcher only moves bots and, optionally, sets the placeholder.

## Hosting

**3D office (default).** `site/` is a self-contained page: `index.html`, `office-data.json`, and three.js 0.187.0 under `site/vendor/` (MIT, no CDN). That folder stays with the bot. You do not upload it from the bot's files.

The bot prefers a Cloudflare connector. It checks with SearchPlugins and GetMcpServerStatus, and offers InstallPlugin or AuthenticateMcpServer. It does not send a connect link. After you say yes, it deploys the site folder to Cloudflare Pages and sends the live URL. If the connector cannot deploy Pages, it runs wrangler and asks for the token through a secret-request, which sets an environment variable. You do not paste the token into the chat. Later refreshes redeploy the same project.

If you do not connect Cloudflare, the bot attaches a zip of `site/`. That same message has the GitHub Pages steps and the Cloudflare Pages Direct Upload steps. Details and the placeholder variable names are in `site/HOSTING.md`. This repo does not contain a real token, account id, or project name.

**Library page (only if you skip hosting).** The bot fills `page/BotOffice.canvas.tsx` and publishes it to your Library. The page is a snapshot. It updates when the bot republishes it. It cannot re-read a file, so the page re-read setting is hidden. Tell the bot to change the rooms, the privacy mode, or the refresh. If a picture cannot be loaded, you get initials. The page draws a flat isometric floor of the same rooms, with speech bubbles and a back wall for usage and the activity chart. A Library page cannot run the WebGL office. The page follows your Grok theme.

## What it reads, and what it never touches

It may list the bots on your account, read each bot's newest activity (or one search across the fleet), read routine run times, copy each bot's picture from your own box, and read plan-usage percents (limit used, reset time, top bots or routines). It works out who is waiting on you from the newest message. There is no hand-written status file. Every refresh adds new bots and removes retired ones. The page shows Added and Removed for that one refresh.

It does not message, edit, start, or stop other bots. It does not post anywhere on a normal refresh. It does not invent a usage percent. If the usage tool fails, the screen says usage could not be read.

Private mode is the default. Full detail is opt-in, and switching back to private rebuilds the page so the old lines are gone.

Details: `SECURITY.md` and `docs/office-data.md`.

## Sample data and checks

`sample/fleet-1.json`, `sample/fleet-12.json`, and `sample/fleet-25.json` are fake fleets. Rebuild the page data with:

```bash
python3 scripts/build_office_data.py sample/fleet-12.json \
  --out site/office-data.json \
  --html site/index.html \
  --canvas page/BotOffice.canvas.tsx \
  --force
```

Checks (room rules for 1, 12, and 25 bots, privacy, room windows, the legend following saved windows, the 1-minute page re-read default, the activity limits in the page, the room watcher's publish-only-on-change, Needs-you and failure-stop rules, and a browser render of the sample page that fails on any console error). The demo render starts all four activity spots and rewrites `docs/demo-office.png`:

```bash
python3 scripts/check_office.py
```

Preview the static page:

```bash
cd site && python3 -m http.server 8765
```

## License

MIT. See `LICENSE`. three.js is MIT as well. See `site/vendor/LICENSE`.
