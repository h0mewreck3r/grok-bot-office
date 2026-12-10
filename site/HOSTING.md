# Hosting the 3D office

The 3D office is the default. The folder to publish is `site/`:

- `index.html` reads `office-data.json` and falls back to the copy inlined in the page
- `office-data.json` is the fleet the bot last wrote
- `vendor/` is three.js 0.187.0, MIT, loaded from this folder. There is no CDN
- `avatars/` is optional. The template ships none. The bot copies each picture from your own box into this folder. `avatar` on each bot is a relative path such as `avatars/example.png`

That folder stays with the bot. A chat user cannot open it. The bot deploys it, or the bot attaches a zip. The first setup message only names that choice. The message that says the office is built carries the deploy or the full upload steps.

A flat Library page is only the fallback when you skip hosting. The bot does not deploy and does not attach a zip in that case.

## Cloudflare Pages, deployed by the bot

This is the preferred path.

1. The bot calls SearchPlugins for a Cloudflare connector, then GetMcpServerStatus.
2. If the connector is missing or not authenticated, the bot offers InstallPlugin or AuthenticateMcpServer. It does not write a connect link.
3. The bot asks for a yes before the first deploy. Choosing the 3D office is not that yes.
4. After the yes, the bot deploys the `site` folder and sends the live URL. It saves the project name. Later refreshes redeploy that same project without asking again.
5. If the connector cannot deploy Pages, the bot says so and runs wrangler on its own box. It requests `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` with a secret-request. Each value arrives as an environment variable. The user does not paste either one into the chat.

```bash
npx wrangler pages deploy site --project-name YOUR_PROJECT_NAME
```

`YOUR_PROJECT_NAME` is a placeholder. The bot picks a project name, saves it, and reuses it. This repo has no project name and no account id.

## Zip, when Cloudflare is not connected

The bot zips `site/` and attaches that zip. The same message includes both of the following. The user downloads the zip. They do not fetch the folder from the bot.

### GitHub Pages

1. Download the zip and unzip it.
2. Create a public repository.
3. Upload the unzipped files (the page files themselves, not a nested folder the site cannot see, unless that folder is the pages root).
4. Open Settings, then Pages. Choose Deploy from a branch, and choose the folder you uploaded.
5. When the site is live, send the URL to the bot.

### Cloudflare Pages Direct Upload

1. Download the zip and unzip it.
2. In the dashboard, open Workers & Pages, then Create, then Pages, then Direct Upload.
3. Upload the unzipped folder.
4. When the site is live, send the URL to the bot.

If the user asks for a refresh in chat and the bot has not deployed a project, it attaches a new zip and writes these steps again in that message.

## Local preview

Open the page through a static server. A `file://` URL often blocks the module script that loads three.js.

```bash
cd site
python3 -m http.server 8765
```

Then visit `http://127.0.0.1:8765/`.

## Netlify

Publish directory `site`. No build command. The bot does not deploy to Netlify. Use this only if you are hosting the folder yourself.

## Day, night, and the re-read timer

The Night / Day button is stored in this browser only.

The open page re-reads `office-data.json` every minute by default (`pagePollMinutes: 1`), so a fresh publish shows up within about a minute without reloading. Pin the refresh sign (on the left wall, over the coffee bar) to change how often this browser re-reads it. The page re-reads on that interval in every mode. That does not change the bot's saved settings until you tell the bot. The big type is the next bot run. In on-demand mode it says "Refreshes when you ask" and does not count down. The usage monitor is on the back wall, left of the activity chart. That chart is filled from activity times the bot already read.

Office settings: tell the bot in its chat. For example, "set the coffee bar to 8 hours", "switch to full detail", "refresh only when I ask".

## Activities

The page itself runs the treadmill, the dart board (both in the gap between the lounge and the coffee bar) and the ping-pong table (between the desks and the screen room). Idle bots drop by for about a minute, at most 4 at once, and head back as soon as new data puts them at a desk, marks them waiting, or changes their room. Nothing to host or configure, no bot tokens. Browsers set to reduce motion show no activities.

## Change-triggered publishing (optional)

To publish room moves as they happen instead of only on the bot's refresh, run `scripts/room_watch.py` on the same box that deploys. Copy `scripts/room-watch.example.json`, set the paths, and set `publish` to your own deploy command, for example `npx --yes wrangler pages deploy ../site --project-name YOUR_PROJECT_NAME --branch main` with `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` already in the environment of the shell that starts it. A `check` command such as a `curl` of the live URL is optional. Wrap the bot's own deploys in the same lock: `flock <lock> <deploy command>`. Dry run with `--once`, start with `nohup ... &`, stop with `--stop`. Two failed publishes in a row stop it until you run `--resume`. Details and the optional "Needs you" bubble: README, "Change-triggered room publishing".

## What not to publish

Do not publish a full-detail `office-data.json` on a public URL if the activity lines are private. Do not add a token file next to the page. Profile pictures in `avatars/` are yours. Keep them out of a public git repo if you do not want them public.
