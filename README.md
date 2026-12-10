# Bot Office

A Grok Bot that draws your own bots as a small 3D isometric office and keeps the picture up to date. The 3D page on a free static host is the default. A flat Library page is only the fallback when you skip hosting.

Each bot sits in a room based on how recently it was active. Desks mean working now, or waiting on you (orange halo). The screen room, coffee bar, and lounge are the older rooms. Bots glide between seats. Speech bubbles fade in and out. A bot list, a recent activity list, a usage screen, and an activity chart sit around the floor. The static page has a day and night toggle.

![Sample Bot Office, sample art on fake bots](docs/demo-office.png)

The picture above is the sample fleet (Research Bot, Inbox Bot, and the rest). The demo avatars are sample art, and installs use each user's own bot pictures. The usage number on that demo is fake and marked Sample. A real install reads your fleet and your plan. If usage cannot be read, the screen says so and shows no percent.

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
| Page re-read | 5 minutes, in every mode, on the static office only. The small line on the wall, not the bot's own countdown. | Stays at 5 minutes. Hidden when the office is a Library page. |
| Time zone | The account zone, shown in the defaults line. | Uses that zone. There is no separate city-time choice. |

Room windows have to stay in order: the working window ends before the screen room ends, and the screen room ends before the coffee bar ends. The legend on the page shows the numbers that are saved.

Office settings: tell the bot in its chat. For example, "set the coffee bar to 8 hours", "switch to full detail", "refresh only when I ask". On the static office you can also say "set the page re-read to 15 minutes". The same line is on the page.

## Refresh, and what it costs

On demand costs the least. The bot only reads the fleet when you ask, so a quiet day costs nothing.

Timed and scheduled cost more. Each run has to look at the fleet to see whether anything moved, and that look spends tokens even when the bot then stops and posts nothing. Reading full transcripts costs more than private mode, which only needs times and a short status.

The big type on the wall is the next bot run. In on-demand mode it says "Refreshes when you ask" and shows when the data was last updated. In timed or scheduled mode it counts down to that run. Outside waking hours it shows the next start time, such as "7:00 AM". While a run is due, a green "Checking now" line appears. The open page also re-reads its data file every few minutes in every mode, including on demand. That re-read is the small line under the sign. It does not spend tokens.

A normal refresh does not post a chat message. The bot posts if you asked it something, or if the refresh failed.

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

Checks (room rules for 1, 12, and 25 bots, privacy, room windows, and a browser render of the sample page):

```bash
python3 scripts/check_office.py
```

Preview the static page:

```bash
cd site && python3 -m http.server 8765
```

## License

MIT. See `LICENSE`. three.js is MIT as well. See `site/vendor/LICENSE`.
