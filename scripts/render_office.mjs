// Headless render of the static office. Prints the visible text and can save a PNG.
// Usage: node scripts/render_office.mjs URL [screenshot.png]
import { spawn } from "node:child_process";
import { writeFileSync } from "node:fs";

const url = process.argv[2];
const shot = process.argv[3] || "";
if (!url) {
  console.error("need a url");
  process.exit(2);
}

const profile = `/tmp/chrome-office-${process.pid}`;
const chrome = spawn(
  "google-chrome",
  [
    "--headless=new",
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--hide-scrollbars",
    "--window-size=1440,900",
    "--remote-debugging-port=0",
    `--user-data-dir=${profile}`,
    "about:blank",
  ],
  { stdio: ["ignore", "ignore", "pipe"] },
);

let stderr = "";
chrome.stderr.on("data", (buf) => {
  stderr += buf.toString();
});

function portFrom(text) {
  const match = text.match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)\//);
  return match ? match[1] : "";
}

async function waitPort() {
  for (let i = 0; i < 50; i++) {
    const found = portFrom(stderr);
    if (found) return found;
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error("devtools port missing");
}

process.on("exit", () => {
  try { chrome.kill(); } catch { /* already gone */ }
});
const port = await waitPort();
const version = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json();
const browser = new WebSocket(version.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  browser.addEventListener("open", resolve);
  browser.addEventListener("error", reject);
});

let next = 0;
const pending = new Map();
browser.addEventListener("message", (event) => {
  const msg = JSON.parse(event.data);
  if (msg.id && pending.has(msg.id)) {
    pending.get(msg.id)(msg);
    pending.delete(msg.id);
  }
});
function send(method, params = {}) {
  const id = ++next;
  return new Promise((resolve) => {
    pending.set(id, resolve);
    browser.send(JSON.stringify({ id, method, params }));
  });
}

const created = await send("Target.createTarget", { url: "about:blank" });
const targetId = created.result.targetId;
const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
const page = list.find((item) => item.id === targetId);
const pageWs = new WebSocket(page.webSocketDebuggerUrl);
const pagePending = new Map();
const pageEvents = [];
pageWs.addEventListener("message", (event) => {
  const msg = JSON.parse(event.data);
  if (msg.id && pagePending.has(msg.id)) {
    pagePending.get(msg.id)(msg);
    pagePending.delete(msg.id);
  } else if (msg.method) pageEvents.push(msg);
});
await new Promise((resolve) => pageWs.addEventListener("open", resolve));
let pageId = 0;
function call(method, params = {}) {
  const id = ++pageId;
  return new Promise((resolve) => {
    pagePending.set(id, resolve);
    pageWs.send(JSON.stringify({ id, method, params }));
  });
}

await call("Page.enable");
await call("Runtime.enable");
await call("Emulation.setDeviceMetricsOverride", {
  width: 1440,
  height: 900,
  deviceScaleFactor: 1,
  mobile: false,
});
await call("Page.navigate", { url });

const started = Date.now();
let ready = false;
while (Date.now() - started < 20000) {
  const result = await call("Runtime.evaluate", {
    expression: "document.documentElement.dataset.officeReady || ''",
    returnByValue: true,
  });
  if ((result.result?.result?.value || "") === "1") {
    ready = true;
    break;
  }
  await new Promise((r) => setTimeout(r, 200));
}
// One extra beat so the first frame of the floor can draw.
await new Promise((r) => setTimeout(r, 800));
const textResult = await call("Runtime.evaluate", {
  expression: "(() => { const extra = ['usageText','refreshNote','scaleNote','rooms'].map(id => document.getElementById(id)?.textContent || '').join('\\n'); return (document.body ? document.body.innerText : '') + '\\n' + extra; })()",
  returnByValue: true,
});
const text = textResult.result?.result?.value || "";
if (shot) {
  const image = await call("Page.captureScreenshot", { format: "png" });
  writeFileSync(shot, Buffer.from(image.result.data, "base64"));
}
const notes = pageEvents
  .filter((msg) => msg.method === "Runtime.exceptionThrown" || msg.method === "Runtime.consoleAPICalled")
  .slice(0, 8)
  .map((msg) => JSON.stringify(msg.params).slice(0, 500));
if (notes.length) console.error(notes.join("\n"));
process.stdout.write(text);
browser.close();
pageWs.close();
chrome.kill();
process.exit(ready ? 0 : 1);
