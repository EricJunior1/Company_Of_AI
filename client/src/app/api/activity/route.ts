// GET ?agent=rox[&session=<id>]: what this agent did, and then every change, live (server-sent events).
// The browser's EventSource connects again by itself, and every connection starts with a full snapshot.
import type { NextRequest } from "next/server";
import { z } from "zod";
import { type Change, onChanges } from "@/modules/activity/changes";
import {
  loadChanges,
  loadSnapshot,
  type StepKey,
  type View,
} from "@/modules/activity/server";
import { owner } from "@/modules/auth/session";
import { AGENTS } from "@/modules/office/agents";

const TOGETHER_MS = 100; // changes this close to each other are read in one go
const ALIVE_MS = 25_000; // something has to come now and then, or proxies hang up
const LONGEST_MS = 15 * 60_000; // then the browser connects again, which checks the login again

export async function GET(request: NextRequest) {
  const me = await owner();
  if (!me) return new Response("not logged in", { status: 401 });

  const query = request.nextUrl.searchParams;
  const agent = AGENTS.find((a) => a.id === query.get("agent"))?.id;
  const session = z.uuid().nullable().safeParse(query.get("session"));
  if (!agent || !session.success)
    return new Response("invalid view", { status: 400 });

  return new Response(
    follow({ ...me, agent, session: session.data }, request.signal),
    {
      headers: {
        "content-type": "text/event-stream",
        "cache-control": "no-cache, no-transform", // no-transform: compressing would hold events back
        "x-accel-buffering": "no",
      },
    },
  );
}

function follow(view: View, gone: AbortSignal) {
  const encoder = new TextEncoder();
  let close = () => {};

  return new ReadableStream<Uint8Array>({
    async start(stream) {
      let open = true;
      let reading = true; // the snapshot comes first
      let readAll = false;
      let timer: NodeJS.Timeout | undefined;
      let stopListening = () => {};
      const runs = new Set<string>();
      const steps = new Map<string, StepKey>();

      const write = (text: string) => {
        if (open) stream.enqueue(encoder.encode(text));
      };
      const send = (event: string, data: unknown) =>
        write(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`);

      close = () => {
        if (!open) return;
        open = false;
        clearTimeout(timer);
        clearInterval(alive);
        clearTimeout(longest);
        stopListening();
        try {
          stream.close();
        } catch {} // the browser closed it first
      };
      const alive = setInterval(() => write(": alive\n\n"), ALIVE_MS);
      const longest = setTimeout(() => close(), LONGEST_MS);
      gone.addEventListener("abort", close);

      const readSoon = () => {
        if (!open || reading || timer) return;
        timer = setTimeout(read, TOGETHER_MS);
      };
      async function read() {
        timer = undefined;
        reading = true;
        try {
          if (readAll) {
            readAll = false;
            runs.clear();
            steps.clear();
            send("snapshot", await loadSnapshot(view));
          } else {
            const [ids, keys] = [[...runs], [...steps.values()]];
            runs.clear();
            steps.clear();
            const changed = await loadChanges(view, ids, keys);
            for (const run of changed.runs) send("run", run);
            for (const step of changed.steps) send("step", step);
            if (changed.agents) send("agents", changed.agents);
          }
        } catch (error) {
          console.error("activity stream", error);
          return close(); // the browser connects again and gets a snapshot
        }
        reading = false;
        if (readAll || runs.size || steps.size) readSoon();
      }
      const onChange = ({ run, turn, place }: Change) => {
        if (turn === undefined || place === undefined) runs.add(run);
        else steps.set(`${run}:${turn}:${place}`, { run, turn, place });
        readSoon();
      };
      const onGap = () => {
        readAll = true;
        readSoon();
      };

      try {
        // Listen first, read after: a change in between comes twice, which is fine, and never not at all
        stopListening = await onChanges({
          tenant: view.tenantId,
          onChange,
          onGap,
        });
        if (!open) return stopListening();
        readAll = true;
        await read();
      } catch (error) {
        console.error("activity stream", error);
        close();
      }
    },
    cancel: () => close(),
  });
}
