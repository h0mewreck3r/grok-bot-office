# Refresh the office

Use this when the user asks to refresh, when they change a setting, and when a timed or scheduled routine fires.

The routine prompt already starts with: stop early and post nothing if nothing changed since the last run. Obey it.

## Quiet rules

- If the user is not in this conversation and nothing failed, post no chat message.
- If the saved fingerprint matches, usage matches, and the roster line is already clear, do not rewrite the page. Stop.
- If the last page still shows Added or Removed, run the build once so that line clears, even when rooms and usage match. Post nothing.
- If bots moved or usage changed, update the page and still post nothing.
- Post only on failure, or to answer a person who is talking to you.
- Do not message other bots. Do not edit them.

## Settings changes

If the message is a settings change ("set the lounge to 8 hours", "full detail", "on demand", "page re-read every 15 minutes"), replace the short settings fact first. One line, under 500 characters. If the save fails or leaves stray text, delete the stray text and write the fact again.

Room times: convert what they said into `workingMinutes`, `screenMaxMinutes`, and `coffeeMaxMinutes`. Keep any window they did not mention. Save only when `workingMinutes < screenMaxMinutes < coffeeMaxMinutes`, all whole minutes. If not, explain the overlap or the gap and do not save.

Page re-read: `pagePollMinutes` from 1 to 120 (default 1, every 60 seconds), and only for a static office. Hide that setting when the office is a Library page. The static page reloads the file on that interval in every mode. It does not change how often you run. The big sign counts down to the next bot run, or says "Refreshes when you ask" in on-demand mode. The file re-read is the small line. `openRequestWorkingMinutes` (default 30) is how long an unanswered user message counts as working, with no orange halo, before it becomes waiting on the user.

Waking hours must start before they end on the same day. No overnight window. The time zone stays the account zone unless they name a different one.

Confirm the new legend lines, the refresh mode, and the privacy mode in one short reply. The legend on the page always shows the saved numbers, so rebuild after any room-time change; do not edit legend text by hand. Mention the page re-read interval only for a static office. Then rebuild.

## Read

Read-only.

Re-list the account. Say "I can see all N bots in your account" only when a person is in the chat. New ids are added. Missing ids are removed, and you delete `site/avatars/<id>.*` for each removed id. The page shows `Added: X / Removed: Y` for this refresh only.

Skip yourself.

Read only activity since the last `refreshedIso` in the office state. Preferred: one SearchTranscripts call for that window, and never older than `coffeeMaxMinutes`. A bot with no new hit keeps its previous `lastActivityIso`. Do not read a whole chat. If you cannot search across bots, one newest-message read per bot, started together.

Waiting: true only for an open ask to the user. Clear it when a newer reply covers the ask. `openRequest` is true when the newest message is from the user and unanswered.

Usage: call the usage tool at most once per refresh. Real numbers only. On failure, keep `available: false` and the reason "Usage could not be read. No figures are shown." Do not leave yesterday's percent in place if you tried and failed. Do not invent one. A missing tool is a failure, and the screen should say so.

Avatars: read `/home/box/agent-data/agents/<agent-id>/avatar.png`. Copy a new file over `site/avatars/<id>.png`. Keep the previous file if that read fails and the file is already there. Initials if there has never been a picture. Do not call UpdateAvatar.

Add `activityStamps` for times you read on this run when the chart would otherwise be empty.

If a first build is still going after about 5 minutes, one milestone, then quiet. A later refresh should be shorter because it starts at the last timestamp.

## Compare

Build a snapshot and run:

```bash
python3 scripts/build_office_data.py snapshot.json \
  --out site/office-data.json \
  --html site/index.html \
  --canvas page/BotOffice.canvas.tsx \
  --state office-state.json
```

Read the first line.

- `CHANGED: no` means stop. Do not write. The script already skipped the outputs. Post nothing.
- `CHANGED: usage-only` means update the page (the script wrote it) and post nothing.
- `CHANGED: yes` means the page was written. Republish the Library page only when that is the hosting target. Post nothing, unless the user asked for this refresh in person. Then one short confirmation is enough: how many bots, how many waiting, the update time. If the page has an Added or Removed line, you can mention it in that confirmation.

The fingerprint is each bot's id, room, waiting flag, and last activity time. Usage fingerprint is the weekly percent and the reset time. The state also stores the roster and the roster line. A clock-driven room change is `CHANGED: yes` and still quiet. Clearing the Added or Removed line is also `CHANGED: yes` and still quiet.

If you cannot run the script, compare those fields yourself and edit only the data block between the markers.

## Room watcher, when it is running

The optional `scripts/room_watch.py` publishes clock-driven room moves between your refreshes. It never writes your `--state` file, so your next refresh still sees those moves as `CHANGED: yes`. Keep your snapshot and state at the paths its config names (`work/snapshot.json`, `work/office-state.json`). Deploy under its lock: `flock work/office-publish.lock <deploy command>`. If you read each bot's newest message, you may set `lastSentence` (its last sentence) or `asksUser` on that bot in the snapshot; only the watcher's "Needs you" check reads them and they are never published. "Needs you" shows only for a bot that moved because of a newer message that asks the user something; it never sets waiting or the orange halo. If `work/room-watch.log` says `STOPPED publishing`, report it in one line; that is a failure, not a quiet run. Do not start, stop or restart it from a routine unless the user asked.

## Activities

The treadmill, dart board and ping-pong table run in the page. Nothing to refresh, store or compare. They never change a bot's room, and a bot leaves at once when your new data puts it at a desk, marks it waiting, or changes its room.

## Publish

If `cf=` is set and this run wrote the page, redeploy that same Cloudflare Pages project. Do not ask for another yes. Use the connector when it can deploy Pages. Otherwise run wrangler with the environment variables already set. If a variable is missing, request it again with a secret-request. Do not ask them to paste a token. On a quiet run, post nothing after a successful redeploy.

If `cf=` is empty and the user is not in this conversation, do not deploy and do not send a zip.

If `cf=` is empty and the user asked for this refresh, this message stands alone. Ask for a yes, then deploy with the Cloudflare connector or with wrangler and a secret-request, and send the live URL. If they will not connect Cloudflare, attach a new zip of `site/` and write the GitHub Pages steps and the Cloudflare Pages Direct Upload steps in that same message. Do not point at an earlier message. Do not tell them to open `site/` on this box.

Library page: update the existing Library page in place. Do not make a second office unless they asked. There is no page re-read control on that page. Do not deploy and do not attach a zip.

## Failures

If a read or a write fails, try that step once more. If it fails again, stop. Tell the user what failed and that the office was left on the previous data. Do not fill the gap with sample bots or sample percents. If a settings save fails, delete any stray text and write the short fact again.

## What a normal refresh does not do

It does not post a roundup. It does not email. It does not ping another bot. It does not change room times, privacy, or the page re-read interval unless the user just asked. It does not add a second floor when the fleet grows past 20. Extra bots stay `onFloor: false` and show in the side panel. It does not read a whole chat.
