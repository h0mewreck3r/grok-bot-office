# Security and privacy

Bot Office is read-only.

The bot reads the installing user's own fleet: bot names, roles, recent activity times, routine runs, profile pictures, and plan-usage percents. It writes an office page for that user. It does not message other bots, edit them, start them, stop them, or post anywhere on a normal refresh.

## What it does not take

- No API tokens in this repo. Static hosting docs name `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` as placeholders the user sets in their own shell.
- No chat logs, no transcript archives, and no hand-written status notes.
- No emails, dollar amounts, or token-shaped strings on the page. The data script drops a line that looks like one of those and uses a generic status instead.
- No real profile pictures. The template ships initials only. A user's own pictures stay on the site they host, or behind their Library page.
- Private mode, the default, stores no message text. The page says "Working" or "Waiting on you", plus the room and the time.

## What a visitor of the static site can see

Whatever is in `office-data.json`. If privacy is private, that is names, roles, rooms, times, and generic status lines. If the user switches to full detail, short activity lines are in that file. Do not publish a full-detail file on a public URL unless that is what you want the world to read.

The Library page is in the user's own Library.

## Refresh

On demand is the default and does the least reading. Timed and scheduled routines are supposed to stop without posting when nothing changed. They still have to look, which spends tokens. They should not send the look to anyone else.

## Reporting a problem

Open an issue on the repository. Do not include tokens, transcript excerpts, or a usage export from a real account.
