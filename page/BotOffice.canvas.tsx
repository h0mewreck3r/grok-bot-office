import { Page, Section, Text, Rows, Table, Callout, Properties, Button, useGrokTheme, useState, useEffect } from "grok/canvas";
import type { CSSProperties } from "grok/canvas";

// Library page template. The refresh replaces only the JSON between the markers.
// Sample bots live in that block until setup. Do not leave them on a real user's page.

type RoomName = "desk" | "screen" | "coffee" | "lounge";

type OfficeData = {
  schemaVersion: number;
  refreshedAt: string;
  refreshedIso: string;
  settings: {
    hosting: "canvas" | "static";
    refreshMode: "ondemand" | "timed" | "scheduled";
    timedEveryHours: number;
    wakingHours: { start: string; end: string } | null;
    scheduleTimes: string[];
    scheduleDays: string[];
    privacy: "private" | "full";
    timezone: string;
    thresholds: { workingMinutes: number; screenMaxMinutes: number; coffeeMaxMinutes: number };
    pagePollMinutes: number;
    openRequestWorkingMinutes: number;
    homeHref: string | null;
    homeLabel: string | null;
  };
  scale: {
    floorLimit: number;
    designedFor: string;
    onFloor: number;
    listedOnly: number;
    note: string | null;
  };
  rooms: Record<RoomName, { name: string; color: string; rule: string }>;
  bots: Array<{
    id: string;
    name: string;
    role: string;
    initials: string;
    home: number;
    color: string;
    room: RoomName;
    onFloor: boolean;
    waiting: boolean;
    active: boolean;
    why: string;
    bubble: string;
    last: string;
    lastIso: string;
    lastMs: number;
    basis: string;
    avatar: string | null;
  }>;
  waiting: Array<{ bot: string; item: string; asked: string; basis: string }>;
  activity: Array<{ t: string; bot: string; color: string; text: string }>;
  chart: { title: string; labels: string[]; values: number[]; sample: boolean };
  usage: {
    available: boolean;
    reason?: string;
    sample?: boolean;
    weeklyUsedPct?: number;
    grokBotPct?: number;
    sharedNote?: string;
    resets?: string;
    resetIso?: string;
    checkedLabel?: string;
    byBot?: Array<[string, number]>;
    basis?: string;
  };
  page: {
    pollMinutes: number;
    refreshMode: string;
    countdown: boolean;
    nextDataRefreshIso: string | null;
    wallHint: string;
  };
  rosterChange?: { added: string[]; removed: string[]; line: string | null };
};

const OFFICE = (
/*BOT-OFFICE-DATA-START*/
{
  "schemaVersion": 1,
  "refreshedAt": "Mon Dec 7, 2026, 6:00 PM UTC",
  "refreshedIso": "2026-12-07T18:00:00+00:00",
  "settings": {
    "hosting": "static",
    "refreshMode": "ondemand",
    "timedEveryHours": 4,
    "wakingHours": {
      "start": "07:00",
      "end": "22:00"
    },
    "scheduleTimes": [
      "08:30",
      "13:00",
      "18:30"
    ],
    "scheduleDays": [
      "mon",
      "tue",
      "wed",
      "thu",
      "fri"
    ],
    "privacy": "private",
    "timezone": "UTC",
    "thresholds": {
      "workingMinutes": 10,
      "screenMaxMinutes": 180,
      "coffeeMaxMinutes": 360
    },
    "pagePollMinutes": 1,
    "openRequestWorkingMinutes": 30,
    "homeHref": null,
    "homeLabel": null
  },
  "scale": {
    "floorLimit": 20,
    "designedFor": "fewer than 20 bots",
    "onFloor": 12,
    "listedOnly": 0,
    "slotCap": {
      "desk": 14,
      "screen": 10,
      "coffee": 9,
      "lounge": 7
    },
    "note": null
  },
  "rooms": {
    "desk": {
      "name": "Desks",
      "color": "#38bdf8",
      "rule": "Working in the last 10 minutes, an open request in the last 30 minutes, or waiting on you"
    },
    "screen": {
      "name": "Screen room",
      "color": "#22d3ee",
      "rule": "Active 10 minutes to 3 hours ago"
    },
    "coffee": {
      "name": "Coffee bar",
      "color": "#fbbf24",
      "rule": "Active 3 hours to 6 hours ago"
    },
    "lounge": {
      "name": "Lounge",
      "color": "#a78bfa",
      "rule": "No activity for over 6 hours"
    }
  },
  "bots": [
    {
      "id": "archive",
      "name": "Archive Bot",
      "role": "Files old threads",
      "initials": "AB",
      "room": "lounge",
      "onFloor": true,
      "waiting": false,
      "active": false,
      "why": "Last activity Mon Dec 7, 2026, 4:40 AM UTC",
      "bubble": "Quiet",
      "last": "Mon Dec 7, 2026, 4:40 AM UTC",
      "lastIso": "2026-12-07T04:40:00+00:00",
      "lastMs": 1796618400000,
      "basis": "verified",
      "avatar": "avatars/a10.png",
      "home": 0,
      "color": "#22d3ee"
    },
    {
      "id": "calendar",
      "name": "Calendar Bot",
      "role": "Watches the schedule",
      "initials": "CB",
      "room": "screen",
      "onFloor": true,
      "waiting": false,
      "active": false,
      "why": "Last activity Mon Dec 7, 2026, 5:20 PM UTC",
      "bubble": "Recently active",
      "last": "Mon Dec 7, 2026, 5:20 PM UTC",
      "lastIso": "2026-12-07T17:20:00+00:00",
      "lastMs": 1796664000000,
      "basis": "verified",
      "avatar": "avatars/a04.png",
      "home": 1,
      "color": "#f472b6"
    },
    {
      "id": "clip",
      "name": "Clip Bot",
      "role": "Saves clippings",
      "initials": "CB",
      "room": "screen",
      "onFloor": true,
      "waiting": false,
      "active": false,
      "why": "Last activity Mon Dec 7, 2026, 4:00 PM UTC",
      "bubble": "Recently active",
      "last": "Mon Dec 7, 2026, 4:00 PM UTC",
      "lastIso": "2026-12-07T16:00:00+00:00",
      "lastMs": 1796659200000,
      "basis": "verified",
      "avatar": "avatars/a06.png",
      "home": 2,
      "color": "#facc15"
    },
    {
      "id": "digest",
      "name": "Digest Bot",
      "role": "Sends a daily digest",
      "initials": "DB",
      "room": "coffee",
      "onFloor": true,
      "waiting": false,
      "active": false,
      "why": "Last activity Mon Dec 7, 2026, 2:40 PM UTC",
      "bubble": "Taking a break",
      "last": "Mon Dec 7, 2026, 2:40 PM UTC",
      "lastIso": "2026-12-07T14:40:00+00:00",
      "lastMs": 1796654400000,
      "basis": "verified",
      "avatar": "avatars/a07.png",
      "home": 3,
      "color": "#4ade80"
    },
    {
      "id": "draft",
      "name": "Draft Bot",
      "role": "Writes first drafts",
      "initials": "DB",
      "room": "desk",
      "onFloor": true,
      "waiting": false,
      "active": true,
      "why": "Routine run at 5:54 PM",
      "bubble": "Working",
      "last": "Mon Dec 7, 2026, 5:54 PM UTC",
      "lastIso": "2026-12-07T17:54:00+00:00",
      "lastMs": 1796666040000,
      "basis": "verified",
      "avatar": "avatars/a03.png",
      "home": 4,
      "color": "#a78bfa"
    },
    {
      "id": "inbox",
      "name": "Inbox Bot",
      "role": "Sorts incoming notes",
      "initials": "IB",
      "room": "desk",
      "onFloor": true,
      "waiting": true,
      "active": true,
      "why": "Waiting on you. Chat message at 5:56 PM",
      "bubble": "Waiting on you",
      "last": "Mon Dec 7, 2026, 5:56 PM UTC",
      "lastIso": "2026-12-07T17:56:00+00:00",
      "lastMs": 1796666160000,
      "basis": "verified",
      "avatar": "avatars/a02.png",
      "home": 5,
      "color": "#60a5fa"
    },
    {
      "id": "library",
      "name": "Library Bot",
      "role": "Tracks reading",
      "initials": "LB",
      "room": "coffee",
      "onFloor": true,
      "waiting": false,
      "active": false,
      "why": "Last activity Mon Dec 7, 2026, 1:00 PM UTC",
      "bubble": "Taking a break",
      "last": "Mon Dec 7, 2026, 1:00 PM UTC",
      "lastIso": "2026-12-07T13:00:00+00:00",
      "lastMs": 1796648400000,
      "basis": "verified",
      "avatar": "avatars/a09.png",
      "home": 6,
      "color": "#2dd4bf"
    },
    {
      "id": "notes",
      "name": "Notes Bot",
      "role": "Keeps meeting notes",
      "initials": "NB",
      "room": "screen",
      "onFloor": true,
      "waiting": false,
      "active": false,
      "why": "Last activity Mon Dec 7, 2026, 4:30 PM UTC",
      "bubble": "Recently active",
      "last": "Mon Dec 7, 2026, 4:30 PM UTC",
      "lastIso": "2026-12-07T16:30:00+00:00",
      "lastMs": 1796661000000,
      "basis": "verified",
      "avatar": "avatars/a05.png",
      "home": 7,
      "color": "#a3e635"
    },
    {
      "id": "ping",
      "name": "Ping Bot",
      "role": "Checks links",
      "initials": "PB",
      "room": "lounge",
      "onFloor": true,
      "waiting": false,
      "active": false,
      "why": "Last activity Sat Dec 5, 2026, 4:00 PM UTC",
      "bubble": "Quiet",
      "last": "Sat Dec 5, 2026, 4:00 PM UTC",
      "lastIso": "2026-12-05T16:00:00+00:00",
      "lastMs": 1796486400000,
      "basis": "verified",
      "avatar": "avatars/a12.png",
      "home": 8,
      "color": "#e879f9"
    },
    {
      "id": "research",
      "name": "Research Bot",
      "role": "Finds sources",
      "initials": "RB",
      "room": "desk",
      "onFloor": true,
      "waiting": false,
      "active": true,
      "why": "Chat message at 5:58 PM",
      "bubble": "Working",
      "last": "Mon Dec 7, 2026, 5:58 PM UTC",
      "lastIso": "2026-12-07T17:58:00+00:00",
      "lastMs": 1796666280000,
      "basis": "verified",
      "avatar": "avatars/a01.png",
      "home": 9,
      "color": "#38bdf8"
    },
    {
      "id": "standup",
      "name": "Standup Bot",
      "role": "Collects status lines",
      "initials": "SB",
      "room": "lounge",
      "onFloor": true,
      "waiting": false,
      "active": false,
      "why": "Last activity Sun Dec 6, 2026, 8:40 AM UTC",
      "bubble": "Quiet",
      "last": "Sun Dec 6, 2026, 8:40 AM UTC",
      "lastIso": "2026-12-06T08:40:00+00:00",
      "lastMs": 1796546400000,
      "basis": "verified",
      "avatar": "avatars/a11.png",
      "home": 10,
      "color": "#fda4af"
    },
    {
      "id": "travel",
      "name": "Travel Bot",
      "role": "Compares trip options",
      "initials": "TB",
      "room": "coffee",
      "onFloor": true,
      "waiting": false,
      "active": false,
      "why": "Last activity Mon Dec 7, 2026, 2:00 PM UTC",
      "bubble": "Taking a break",
      "last": "Mon Dec 7, 2026, 2:00 PM UTC",
      "lastIso": "2026-12-07T14:00:00+00:00",
      "lastMs": 1796652000000,
      "basis": "verified",
      "avatar": "avatars/a08.png",
      "home": 11,
      "color": "#c4b5fd"
    }
  ],
  "waiting": [
    {
      "bot": "Inbox Bot",
      "item": "Waiting on you",
      "asked": "Mon Dec 7, 5:56 PM UTC",
      "basis": "verified"
    }
  ],
  "activity": [
    {
      "t": "5:58 PM",
      "bot": "Research Bot",
      "color": "#38bdf8",
      "text": "Working"
    },
    {
      "t": "5:56 PM",
      "bot": "Inbox Bot",
      "color": "#60a5fa",
      "text": "Waiting on you"
    },
    {
      "t": "5:54 PM",
      "bot": "Draft Bot",
      "color": "#a78bfa",
      "text": "Working"
    },
    {
      "t": "5:20 PM",
      "bot": "Calendar Bot",
      "color": "#f472b6",
      "text": "Recently active"
    },
    {
      "t": "4:30 PM",
      "bot": "Notes Bot",
      "color": "#a3e635",
      "text": "Recently active"
    },
    {
      "t": "4:00 PM",
      "bot": "Clip Bot",
      "color": "#facc15",
      "text": "Recently active"
    },
    {
      "t": "2:40 PM",
      "bot": "Digest Bot",
      "color": "#4ade80",
      "text": "Taking a break"
    },
    {
      "t": "2:00 PM",
      "bot": "Travel Bot",
      "color": "#c4b5fd",
      "text": "Taking a break"
    }
  ],
  "chart": {
    "title": "Chat messages per hour",
    "labels": [
      "7 AM",
      "8 AM",
      "9 AM",
      "10 AM",
      "11 AM",
      "12 PM",
      "1 PM",
      "2 PM",
      "3 PM",
      "4 PM",
      "5 PM",
      "6 PM"
    ],
    "values": [
      0,
      1,
      0,
      2,
      1,
      3,
      2,
      4,
      1,
      0,
      2,
      3
    ],
    "sample": true
  },
  "usage": {
    "available": true,
    "sample": true,
    "weeklyUsedPct": 42.0,
    "sharedNote": "Weekly limit is shared with other apps on the plan",
    "basis": "sample",
    "grokBotPct": 18.0,
    "resetIso": "2026-12-14T18:00:00+00:00",
    "resets": "Mon Dec 14, 2026, 6:00 PM UTC",
    "byBot": [
      [
        "Research Bot",
        8.0
      ],
      [
        "Draft Bot",
        4.0
      ],
      [
        "Inbox Bot",
        3.0
      ],
      [
        "Calendar Bot",
        2.0
      ],
      [
        "Notes Bot",
        1.0
      ]
    ],
    "checkedAt": "2026-12-07T18:00:00+00:00",
    "checkedLabel": "Mon Dec 7, 2026, 6:00 PM UTC"
  },
  "rosterChange": {
    "added": [],
    "removed": [],
    "line": null
  },
  "page": {
    "pollMinutes": 1,
    "refreshMode": "ondemand",
    "countdown": false,
    "nextDataRefreshIso": null,
    "wallHint": "Refreshes when you ask"
  }
}
/*BOT-OFFICE-DATA-END*/
) as OfficeData;

const ORDER: RoomName[] = ["screen", "desk", "coffee", "lounge"];
const ORANGE = "#f97316";

const GRID: Record<RoomName, { x: number; y: number; w: number; h: number; cols: number; rows: number }> = {
  screen: { x: 8, y: 4, w: 84, h: 28, cols: 5, rows: 2 },
  coffee: { x: 4, y: 36, w: 30, h: 34, cols: 3, rows: 3 },
  desk: { x: 36, y: 36, w: 60, h: 34, cols: 5, rows: 3 },
  lounge: { x: 8, y: 74, w: 84, h: 22, cols: 4, rows: 2 },
};
const ISO = "rotateX(56deg) rotateZ(-28deg)";
const UPRIGHT = "rotateZ(28deg) rotateX(-56deg)";

function slot(room: RoomName, index: number) {
  const grid = GRID[room];
  const col = index % grid.cols;
  const row = Math.floor(index / grid.cols);
  return {
    left: grid.x + (grid.w * (col + 0.5)) / grid.cols,
    top: grid.y + grid.h * (0.42 + 0.5 * ((row + 0.5) / grid.rows)),
  };
}

function WallScreens() {
  const usage = OFFICE.usage;
  const chart = OFFICE.chart;
  const known = usage && usage.available && usage.weeklyUsedPct != null;
  const max = Math.max(1, ...(chart.values.length ? chart.values : [1]));
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const onDemand = OFFICE.settings.refreshMode === "ondemand";
  const target = OFFICE.page.nextDataRefreshIso ? Date.parse(OFFICE.page.nextDataRefreshIso) : NaN;
  let big = "When you ask";
  let sub = "Refreshes when you ask";
  let checking = false;
  if (!onDemand && Number.isFinite(target)) {
    const left = target - now;
    if (left > 0) {
      const total = Math.ceil(left / 1000);
      const h = Math.floor(total / 3600);
      const m = Math.floor((total % 3600) / 60);
      const s = total % 60;
      const pad = (n: number) => String(n).padStart(2, "0");
      big = h > 0 ? `in ${h}:${pad(m)}:${pad(s)}` : `in ${m}:${pad(s)}`;
      sub = "Next bot refresh";
    } else {
      big = "in 0:00";
      sub = "Next bot refresh";
      checking = Date.parse(OFFICE.refreshedIso) < target;
    }
  }
  const panel: CSSProperties = { flex: 1, borderRadius: 14, background: "#0b3b8f", color: "#e0f2fe", padding: "12px 14px", minHeight: 118, boxSizing: "border-box" };
  return (
    <div style={{ display: "flex", gap: 10, marginBottom: 14, alignItems: "stretch" }}>
      <div style={panel}>
        <div style={{ fontSize: 12, letterSpacing: 0.3, color: "#cfe3ff" }}>Usage this week</div>
        {known ? (
          <div style={{ fontSize: 40, fontWeight: 800, lineHeight: "44px" }}>{usage.weeklyUsedPct}%</div>
        ) : (
          <div style={{ fontSize: 13, color: "#fde68a", marginTop: 8 }}>{usage.reason || "Usage could not be read. No figures are shown."}</div>
        )}
        {usage.sample ? <div style={{ color: "#fde68a", fontSize: 11 }}>Sample</div> : null}
      </div>
      <div style={{ ...panel, flex: 1.4, background: "#0a2a66" }}>
        <div style={{ fontSize: 12, color: "#cfe3ff" }}>{chart.title || "Activity"}{chart.sample ? " · sample" : ""}</div>
        {chart.values.length ? (
          <div style={{ display: "flex", alignItems: "flex-end", gap: 3, height: 64, marginTop: 8 }}>
            {chart.values.map((value, index) => (
              <div key={index} title={chart.labels[index] || ""} style={{ flex: 1, height: `${Math.max(6, (value / max) * 100)}%`, background: "#7dd3fc", borderRadius: 2 }} />
            ))}
          </div>
        ) : (
          <div style={{ fontSize: 13, color: "#8fb4ee", marginTop: 16 }}>No activity chart for this refresh.</div>
        )}
      </div>
      <div style={{ ...panel, flex: 0.9, textAlign: "center" }}>
        <div style={{ fontSize: 12, color: "#cfe3ff" }}>{onDemand ? "Office refresh" : "Next refresh"}</div>
        <div style={{ fontSize: onDemand ? 22 : 28, fontWeight: 800, lineHeight: "32px", marginTop: 8 }}>{big}</div>
        {checking ? <div style={{ color: "#86efac", fontWeight: 700, fontSize: 13 }}>Checking now</div> : null}
        <div style={{ fontSize: 11, color: "#8fb4ee", marginTop: 6 }}>{sub}</div>
        {OFFICE.settings.hosting === "canvas" ? null : (
          <div style={{ fontSize: 11, color: "#8fb4ee" }}>Re-reads the data file every {OFFICE.settings.pagePollMinutes} min</div>
        )}
      </div>
    </div>
  );
}

function Floor({ placed }: { placed: boolean }) {
  const theme = useGrokTheme();
  const counts: Partial<Record<RoomName, number>> = {};
  const onFloor = OFFICE.bots.filter((bot) => bot.onFloor);
  return (
    <div>
      <WallScreens />
      <div style={{ overflowX: "auto", perspective: "1100px" }}>
      <div style={{ position: "relative", minWidth: 880, height: 520, width: "100%", transform: ISO, transformStyle: "preserve-3d", transformOrigin: "center 42%" }}>
        {ORDER.map((key) => {
          const grid = GRID[key];
          const room = OFFICE.rooms[key];
          const count = OFFICE.bots.filter((bot) => bot.room === key).length;
          const box: CSSProperties = {
            position: "absolute",
            left: `${grid.x}%`,
            top: `${grid.y}%`,
            width: `${grid.w}%`,
            height: `${grid.h}%`,
            boxSizing: "border-box",
            background: theme.bg.subtle,
            border: `1px solid ${theme.border.default}`,
            borderRadius: 16,
          };
          return (
            <div key={key} style={box}>
              <div style={{ position: "absolute", left: 8, top: 8, transform: UPRIGHT, transformOrigin: "left top" }}>
                <div style={{ fontSize: 16, fontWeight: theme.weight.semibold, color: theme.text.primary, whiteSpace: "nowrap" }}>
                  {room.name} · {count}
                </div>
              </div>
            </div>
          );
        })}
        {onFloor.map((bot, index) => {
          const n = counts[bot.room] ?? 0;
          counts[bot.room] = n + 1;
          const at = placed ? slot(bot.room, n) : slot("desk", Math.min(bot.home, 14));
          const picture = bot.avatar ? `url("${bot.avatar}")` : undefined;
          return (
            <div
              key={bot.id}
              title={`${bot.name}: ${bot.bubble}`}
              style={{
                position: "absolute",
                left: `${at.left}%`,
                top: `${at.top}%`,
                transform: "translate(-50%, -50%)",
                width: 92,
                transition: `left 900ms ${theme.motion.easing} ${index * 40}ms, top 900ms ${theme.motion.easing} ${index * 40}ms`,
              }}
            >
              <div style={{ transform: UPRIGHT, transformOrigin: "center bottom", display: "flex", flexDirection: "column", alignItems: "center", gap: 4, textAlign: "center" }}>
                <div style={{ maxWidth: 110, background: theme.bg.base, color: theme.text.primary, borderRadius: 10, padding: "4px 6px", fontSize: 10, lineHeight: "12px", boxShadow: bot.waiting ? `0 0 0 2px ${ORANGE}` : `0 0 0 1px ${theme.border.default}` }}>
                  {bot.bubble}
                </div>
                <div
                  style={{
                    width: 36,
                    height: 36,
                    borderRadius: 18,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 12,
                    fontWeight: theme.weight.semibold,
                    color: "#06101f",
                    background: picture ? theme.bg.base : bot.waiting ? ORANGE : bot.color,
                    backgroundImage: picture,
                    backgroundSize: "cover",
                    backgroundPosition: "center",
                    border: bot.waiting ? `2px solid ${ORANGE}` : `2px solid ${theme.bg.base}`,
                    boxShadow: bot.waiting ? `0 0 0 3px rgba(249,115,22,0.35)` : undefined,
                  }}
                >
                  {picture ? "" : bot.initials}
                </div>
                <div style={{ fontSize: 15, lineHeight: "18px", color: theme.text.primary, fontWeight: theme.weight.semibold }}>{bot.name}</div>
              </div>
            </div>
          );
        })}
      </div>
      </div>
    </div>
  );
}

function isAskedTime(value: string): boolean {
  return /^(?:\d{4}-\d{2}-\d{2}[T ][0-2]\d:[0-5]\d(?::[0-5]\d)?(?:\.\d+)?(?:Z|[+-][0-2]\d:?[0-5]\d)?|(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun),? (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d{1,2}(?:, \d{4})?, \d{1,2}:\d{2} [AP]M(?: [A-Za-z]{2,9})?|\d{1,2}:\d{2} [AP]M)$/.test(value);
}

function askedLine(text: string): string {
  const value = (text || "").trim();
  if (OFFICE.settings.privacy !== "private") return value;
  if (value === "Waiting on you" || isAskedTime(value)) return value;
  return "Waiting on you";
}

export default function App() {
  const theme = useGrokTheme();
  const [placed, setPlaced] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setPlaced(true), 400);
    return () => clearTimeout(timer);
  }, []);
  const settings = OFFICE.settings;
  const onDemand = settings.refreshMode === "ondemand";
  const waitingCount = OFFICE.bots.filter((bot) => bot.waiting).length;
  const usage = OFFICE.usage;
  const usageKnown = usage && usage.available && usage.weeklyUsedPct != null;
  const listed = OFFICE.bots.filter((bot) => !bot.onFloor);
  const modeLabel = onDemand ? "On demand" : settings.refreshMode === "timed" ? `Every ${settings.timedEveryHours} hours` : "Scheduled";
  return (
    <Page
      title="Bot Office"
      summary={`${OFFICE.bots.length} bots, ${waitingCount} waiting on you. Updated ${OFFICE.refreshedAt}. One floor, built for fewer than 20 bots.`}
      width="wide"
    >
      <Section heading="Floor" actions={<Button label="Replay moves" icon="refresh" onClick={() => { setPlaced(false); setTimeout(() => setPlaced(true), 300); }} />}>
        <Floor placed={placed} />
        <div style={{ marginTop: 8, fontSize: theme.font.caption.fontSize, color: theme.text.tertiary }}>
          This page is the fallback when hosting was skipped. It is an isometric drawing of the same rooms. The back wall shows usage and the activity chart. Orange means waiting on you. Speech bubbles use the privacy mode. A Library page cannot run the WebGL office, so the treadmill, dart board and ping-pong activities and the 1-minute file re-read are only on the 3D office. The 3D office on a free static host is the default.
        </div>
      </Section>
      <Section heading="Refresh">
        <Properties
          items={[
            { label: "Wall", value: OFFICE.page.wallHint },
            { label: "Last updated", value: OFFICE.refreshedAt },
            { label: "Bot refresh", value: modeLabel },
            ...(settings.hosting === "canvas"
              ? []
              : [{ label: "Page re-read", value: onDemand ? `${settings.pagePollMinutes} min, saved for timed or scheduled mode` : `${settings.pagePollMinutes} min` }]),
            { label: "Privacy", value: settings.privacy === "private" ? "Private" : "Full detail" },
            { label: "Time zone", value: settings.timezone },
          ]}
        />
        <Callout lead="Office settings" tone="info">
          {settings.hosting === "canvas"
            ? 'Tell this bot in its chat. For example: "set the coffee bar to 8 hours", "switch to full detail", "refresh only when I ask". This Library page is a snapshot, so it has no page re-read setting.'
            : 'Tell this bot in its chat. For example: "set the coffee bar to 8 hours", "switch to full detail", "refresh only when I ask", "set the page re-read to 15 minutes".'}
        </Callout>
        {OFFICE.rosterChange && OFFICE.rosterChange.line ? (
          <Callout lead="Fleet" tone="warning">{OFFICE.rosterChange.line}</Callout>
        ) : null}
      </Section>
      {OFFICE.scale.note ? (
        <Section heading="Floor limit">
          <Callout lead="Listed only" tone="warning">{OFFICE.scale.note}</Callout>
        </Section>
      ) : null}
      <Section heading="Waiting on you">
        {OFFICE.waiting.length ? (
          <Rows
            rows={OFFICE.waiting.map((item) => ({
              lead: item.bot,
              title: item.item,
              meta: askedLine(item.asked),
              status: { label: "Waiting on you", tone: "warning" as const },
            }))}
          />
        ) : (
          <Text>Nobody is waiting on you.</Text>
        )}
      </Section>
      <Section heading="Bots">
        <Table
          columns={["Bot", "Role", "Room", "Status", "Last active"]}
          rows={OFFICE.bots.map((bot) => [
            bot.name,
            bot.role || "",
            OFFICE.rooms[bot.room].name + (bot.onFloor ? "" : " · listed only"),
            { text: bot.waiting ? "Waiting on you" : bot.bubble, tone: bot.waiting ? ("warning" as const) : undefined },
            bot.last,
          ])}
        />
      </Section>
      {listed.length ? (
        <Section heading="Listed only">
          <Text>These bots are in the table above and not drawn on the floor. The office is one floor, built for fewer than 20 bots.</Text>
        </Section>
      ) : null}
      <Section heading="Recent activity">
        {OFFICE.activity.length ? (
          <Rows
            rows={OFFICE.activity.map((item) => ({
              lead: item.t,
              title: item.bot,
              detail: item.text,
            }))}
          />
        ) : (
          <Text>No activity on this refresh.</Text>
        )}
      </Section>
      <Section heading="Usage this week">
        {usageKnown ? (
          <>
            <Properties
              items={[
                { label: "Weekly limit used", value: `${usage.weeklyUsedPct}%${usage.sample ? " · sample" : ""}` },
                { label: "Grok Bot share", value: usage.grokBotPct != null ? `${usage.grokBotPct}%` : "Not reported" },
                { label: "Resets", value: usage.resets || "Not reported" },
                { label: "Checked", value: usage.checkedLabel || OFFICE.refreshedAt },
              ]}
            />
            {usage.sample ? <Callout lead="Sample" tone="info">These figures are fake demo data, not a plan.</Callout> : null}
            {usage.byBot && usage.byBot.length ? (
              <Table columns={["Bot", "Share"]} rows={usage.byBot.map((row) => [row[0], `${row[1]}%`])} />
            ) : null}
          </>
        ) : (
          <Callout lead="Usage" tone="warning">{usage && usage.reason ? usage.reason : "Usage could not be read. No figures are shown."}</Callout>
        )}
      </Section>
      {OFFICE.chart.values && OFFICE.chart.values.length ? (
        <Section heading={OFFICE.chart.title}>
          <Text>
            {(OFFICE.chart.sample ? "Sample. " : "") + OFFICE.chart.labels.map((label, i) => `${label} ${OFFICE.chart.values[i]}`).join(" · ")}
          </Text>
        </Section>
      ) : null}
      <Section heading="Rooms">
        <Properties
          items={ORDER.map((key) => ({ label: OFFICE.rooms[key].name, value: OFFICE.rooms[key].rule }))}
        />
        <Callout lead="What this page is" tone="info">
          One floor, built for fewer than 20 bots. Past that, extra bots stay in the list. The bot that fills this page only reads your fleet. It does not message, edit, or control other bots.
        </Callout>
      </Section>
    </Page>
  );
}
