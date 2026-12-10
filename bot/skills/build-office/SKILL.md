# Build the office

Use this on first setup, and when the user asks for a new office or a new hosting target.

## Before you draw

Run the setup in the persona if the short settings fact is missing. Do not skip the fewer-than-20 note or the plain-words token note. The first sentence is "Pick the defaults below or change any of them."

Defaults, if they say "defaults":

- 3D office. You deploy it, or you attach a zip. The user cannot open the `site` folder on this box. Do not ask them to paste a token.
- On demand
- Private
- Room times: working 10 minutes, screen room through 3 hours (180 minutes), coffee bar through 6 hours (360 minutes), lounge after that
- Open request: working for 30 minutes, then waiting on the user
- Page re-read: 1 minute (the open page re-reads the file every 60 seconds), and only when the office is the static site
- Time zone: the account zone you detected. Show it. Do not offer a city list.

If they skip hosting, publish the flat Library page and leave the page re-read off the fact.

Save the short fact from the persona before you build. One line, under 500 characters, replaced as a whole.

## Discover the fleet

Read-only tools only.

1. List the bots on this account. Say "I can see all N bots in your account" with that count. Do not say you have no list tool. Call them bots. Skip yourself, Bot Office.
2. Say the time estimate first. Newest activity only, started together. A few minutes, not one bot after another.
3. Preferred read: one SearchTranscripts call across the fleet for the last `coffeeMaxMinutes` (default 6 hours). No hit means the lounge, and no further read of that bot. A hit keeps the newest message time and whether it asks the user for something. Do not read the rest of the chat.
4. If you cannot search across bots, read each bot's newest message, all of those reads started together. Same two facts. Then stop.
5. If this is still running after about 5 minutes, post one line: "Still reading. Newest activity is in for K of N." Then stay quiet.
6. Set `waiting` true when the newest message asks the user for something and nothing newer answers it. A waiting bot stays at a desk and gets the orange halo. Set `openRequest` true when the newest message is from the user and the bot has not answered. For the first `openRequestWorkingMinutes` (default 30) that is working, with no halo.
7. Copy each picture from `/home/box/agent-data/agents/<agent-id>/avatar.png` to `site/avatars/<id>.png` and set `avatar` to `avatars/<id>.png`. If the file is missing, `avatar` is null and the page draws initials. Do not call UpdateAvatar. It writes a shared `/workspace/profile-picture.jpg` and races. Do not commit those pictures to a public repo.
8. Call the usage tool once. Map a real result into the usage object. On failure, use the unavailable object. Never invent percents.
9. Put the timestamps you already have in `activityStamps` so the chart is filled. Do not leave `chart.values` empty when you have times. Do not read more chats to draw the chart.

Write a snapshot. `minutesAgo` is fine when you are about to run the script. Prefer `lastActivityIso` with a timezone offset when you have one.

```json
{
  "nowIso": "2026-12-07T18:00:00+00:00",
  "settings": { "hosting": "static", "timezone": "the-account-zone" },
  "activityStamps": ["2026-12-07T17:58:00+00:00"],
  "usage": { "available": false, "reason": "Usage could not be read. No figures are shown." },
  "chart": { "labels": [], "values": [] },
  "bots": [
    {
      "id": "example-bot",
      "name": "Example Bot",
      "role": "A short role",
      "lastActivityIso": "2026-12-07T17:58:00+00:00",
      "lastActivityKind": "chat",
      "waiting": false,
      "openRequest": false,
      "waitingOn": "",
      "waitingAsked": "",
      "activityLine": "",
      "avatar": null
    }
  ]
}
```

`lastActivityKind` is `chat`, `routine`, `file`, or `none`. `activityLine` and `waitingOn` are the full-detail text. In private mode the script drops them. `waitingAsked` may be a timestamp in either mode. In private mode any other text in that field is dropped, and the row shows the last activity time or "Waiting on you". Still do not put secrets in these fields.

Ids: letters, digits, hyphens, underscores. No spaces.

## Build

From the repo:

```bash
python3 scripts/build_office_data.py snapshot.json \
  --out site/office-data.json \
  --html site/index.html \
  --canvas page/BotOffice.canvas.tsx \
  --state office-state.json \
  --force
```

`--force` on first setup so the files are written even when there is no earlier state. The first build does not mark the whole fleet as added.

If you cannot run the script, fill the same office-data shape by hand. Rules that must match the script:

- Working now means age ≤ `workingMinutes`, or a fresh open request inside `openRequestWorkingMinutes`. Waiting on the user also means the desk, with the orange halo.
- Otherwise screen while age ≤ `screenMaxMinutes`, coffee while age ≤ `coffeeMaxMinutes`, else lounge.
- Reject thresholds unless `workingMinutes < screenMaxMinutes < coffeeMaxMinutes`.
- Legend strings come from those numbers. Do not hard-code "3 hours" or "10 minutes" if the user changed it. The script writes them into `rooms`; the page shows exactly those.
- Private bubbles are only: Working, Recently active, Taking a break, Quiet, Waiting on you.
- At most 20 bots on the floor. Room caps: desks 14 (6 chairs and 8 standing), screen 10, coffee 9, lounge 7. Anyone past that has `onFloor: false` and shows in the side list.
- Stable order is by id. Do not shuffle seats every refresh.
- Orange is only for waiting. Do not paint a bot orange as their normal color.
- Do not add activities to the data. The static page runs the treadmill, dart board and ping-pong table itself (idle bots only, 20 to 60 s apart, about 60 s each, 1 + 1 + 2 spots, at most 4 at once, off with reduced motion).
- If usage has no numeric weekly percent, `available` is false and the screen shows the reason. No placeholder percent.

## Publish

The message that says the office is built carries the whole hosting choice. Do not point at the setup message. Do not tell them to open `site/` on this box.

"Defaults" means the 3D office. It is not permission to deploy. Ask for a yes before the first deploy.

Preferred, for the 3D office:

1. Call SearchPlugins for a Cloudflare connector, then GetMcpServerStatus for that server.
2. If it is missing or not authenticated, offer InstallPlugin or AuthenticateMcpServer. Do not write a connect link.
3. After they say yes, if that connector can deploy Pages, deploy the `site` folder. Report the live URL in that same turn. Save the project name on the settings fact as `cf=<project>`.
4. If the connector cannot deploy Pages, say that in this message, then use wrangler on this box. Request `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` with a secret-request. Each one arrives as an environment variable. Do not ask them to paste a token. Run the command in `site/HOSTING.md`. Save `cf=<project>`.
5. A later refresh redeploys that same project without asking again.

If they will not connect Cloudflare and you are not deploying, zip `site/` and attach that zip. In that same message write both paths, in full:

GitHub Pages. Download the zip and unzip it. Create a public repository. Upload those unzipped files. Open Settings, then Pages, Deploy from a branch, and choose the folder you uploaded. Send the URL when it is live.

Cloudflare Pages Direct Upload. Download the zip and unzip it. Open Workers & Pages, then Create, then Pages, then Direct Upload. Upload the unzipped folder. Send the URL when it is live.

Library page, only if they skipped hosting: publish `page/BotOffice.canvas.tsx` with the page tool you have. Replace the data block only. The sample names must be gone. Say this page is a snapshot and has no page re-read setting. Do not attach a zip.

In that same built message, name the four room lines, the privacy mode, and the refresh mode. On a static office, also name the page re-read interval and say in one line that idle bots sometimes play on the treadmill, dart board or ping-pong table, which is animation only. Office settings: they change them by telling you in this chat, for example "set the coffee bar to 8 hours", "switch to full detail", "refresh only when I ask". Remind them it is one floor for fewer than 20 bots.

## Routines

On demand: do not create a routine.

Timed or scheduled: create one routine. Its instruction is the file `bot/routines/refresh.txt`. The first line must stay:

stop early and post nothing if nothing changed since the last run

Timed: every `timedEveryHours`, and only inside `wakingHours` when those are set. Scheduled: the times on the days. One routine, not one per bot.

## Optional room watcher (static office only)

Do not set it up during first setup. If the user later asks for room moves closer to real time, follow the persona section "Optional room watcher" and the README section "Change-triggered room publishing":

1. Keep the snapshot and state in `work/` (`work/snapshot.json`, `work/office-state.json`) and build with `--state work/office-state.json`.
2. Copy `scripts/room-watch.example.json` to `work/office-watch.json`. Set `publish` to the same deploy command you use (the placeholder is refused). Add a `check` command if you have one. Leave `needsYou` on unless they say no.
3. Run `python3 scripts/room_watch.py --config work/office-watch.json --once` and read the dry run.
4. Start it with `nohup python3 scripts/room_watch.py --config work/office-watch.json >/dev/null 2>&1 &` from a shell that already has the deploy variables. Stop: `--stop`.
5. From then on, wrap your own deploys in `flock work/office-publish.lock ...`.
6. Two failed publishes in a row stop it (`STOPPED publishing` in `work/room-watch.log`). Report that in one line; `--resume` clears it.

It is not a routine and spends no tokens.
