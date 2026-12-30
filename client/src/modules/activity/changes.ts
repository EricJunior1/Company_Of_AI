// Server only. One database connection per web server hears every change (NOTIFY in db/0010_runs.sql and 0017_whiteboard.sql) and tells
// the open panels of that company. Only ids come in here: each panel reads the rows as its own tenant.
import { Client } from "pg";

export type Change = {
  tenant: string;
  run: string;
  /** set when the run itself changed */
  agent?: string;
  /** set when one of its steps changed */
  turn?: number;
  place?: number;
};

type Listener = {
  tenant: string;
  onChange?: (change: Change) => void;
  /** a card on the whiteboard was added or changed */
  onCard?: () => void;
  /** We were deaf for a moment: read everything again. */
  onGap: () => void;
};

type Hub = { listeners: Set<Listener>; started?: Promise<void> };

// On globalThis, because `next dev` loads this file again after every edit
const shared = globalThis as typeof globalThis & { activityHub?: Hub };
shared.activityHub ??= { listeners: new Set() };
const hub = shared.activityHub;

async function connect() {
  const client = new Client({
    connectionString: process.env.APP_DATABASE_URL,
    keepAlive: true,
  });
  let lost = false;
  const again = () => {
    if (lost) return;
    lost = true;
    client.end().catch(() => {});
    hub.started = undefined;
    setTimeout(reconnect, 1000);
  };
  client.on("error", again);
  client.on("end", again);
  client.on("notification", ({ channel, payload }) => {
    const change: Change = JSON.parse(payload ?? "{}");
    for (const listener of hub.listeners) {
      if (listener.tenant !== change.tenant) continue;
      if (channel === "board") listener.onCard?.();
      else listener.onChange?.(change);
    }
  });
  try {
    await client.connect();
    await client.query("LISTEN activity; LISTEN board");
  } catch (error) {
    lost = true; // whoever asked hears about it, and the browser tries again
    client.end().catch(() => {});
    throw error;
  }
}

function reconnect() {
  if (!hub.listeners.size || hub.started) return;
  listening()
    .then(() => {
      for (const listener of hub.listeners) listener.onGap();
    })
    .catch(() => setTimeout(reconnect, 1000));
}

function listening() {
  hub.started ??= connect().catch((error) => {
    hub.started = undefined;
    throw error;
  });
  return hub.started;
}

/** Resolves once we are really listening, so a snapshot read after this misses nothing. */
export async function onChanges(listener: Listener) {
  await listening();
  hub.listeners.add(listener);
  return () => hub.listeners.delete(listener);
}
