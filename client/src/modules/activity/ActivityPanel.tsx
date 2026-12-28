"use client";

// The side panel: everything one agent does, live. You talk to agents in the office; this shows, and stops.
// It slides over the page: the office never changes size.
import { Plus, X } from "lucide-react";
import Image from "next/image";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Dropdown } from "@/modules/agent/Dropdown";
import { useAgentSettings } from "@/modules/agent/useAgentSettings";
import { useFullView } from "@/modules/shell/store";
import styles from "./activity.module.css";
import { Empty } from "./Empty";
import { RunStory } from "./RunStory";
import { useActivityPanel } from "./store";
import { isActive } from "./story";
import type { Session } from "./types";
import { useActivity } from "./useActivity";

const SLIDE_MS = 300;
const iconButton =
  "grid size-8 shrink-0 cursor-pointer place-items-center rounded-lg text-neutral-600 outline-none transition-colors hover:bg-neutral-100 hover:text-neutral-900 focus-visible:ring-2 focus-visible:ring-neutral-900";

export default function ActivityPanel() {
  const { open: wanted, close } = useActivityPanel();
  const full = useFullView((s) => s.full);
  const open = wanted && !full; // full view gives the office the whole window

  // The content stays until the panel has slid out. While it is closed nothing is loaded.
  const [filled, setFilled] = useState(open);
  useEffect(() => {
    if (open) return setFilled(true);
    const timer = setTimeout(() => setFilled(false), SLIDE_MS);
    return () => clearTimeout(timer);
  }, [open]);

  // Escape closes it, unless something on top of it used the key already
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      const other = document.querySelector('[role="dialog"], dialog[open]');
      if (e.key === "Escape" && !e.defaultPrevented && !other) close();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, close]);

  // z-15: over the header, under the agent's settings and the decor dialog
  return (
    <aside
      id="activity"
      aria-label="Activity"
      inert={!open}
      className={`absolute inset-y-0 right-0 z-15 flex w-96 flex-col border-l border-neutral-300 bg-white transition-[translate,visibility] duration-300 ease-[cubic-bezier(0.3,0.8,0.3,1)] motion-reduce:transition-none ${open ? "shadow-[-12px_0_40px_rgba(0,0,0,0.08)]" : "invisible translate-x-full"}`}
    >
      {(open || filled) && <Content />}
    </aside>
  );
}

function Content() {
  const { agent, session, look, close } = useActivityPanel();
  const { ready, online, story, sessions, atWork, reload } = useActivity(
    agent,
    session,
  );
  const { team } = useAgentSettings(); // with the names the user gave them
  const who = team.find((a) => a.id === agent) ?? team[0];

  const newChat = async () => {
    const res = await fetch("/api/sessions", {
      method: "POST",
      body: JSON.stringify({ agent }),
    }).catch(() => null);
    if (!res?.ok) return toast.error("Couldn't start a new chat. Try again.");
    look(agent);
    reload();
  };

  return (
    <>
      <header className="flex h-14 shrink-0 items-center justify-between pr-5 pl-4">
        <h2 className="text-sm font-semibold text-neutral-900">Activity</h2>
        <button
          type="button"
          aria-label="Close activity"
          title="Close"
          onClick={close} // in the same spot as the button that opened it
          className="grid size-9 cursor-pointer place-items-center rounded-xl border border-neutral-300 bg-white text-neutral-900 outline-none transition-colors hover:bg-neutral-100 focus-visible:ring-2 focus-visible:ring-neutral-900"
        >
          <X className="size-4" aria-hidden="true" />
        </button>
      </header>

      <div className="grid grid-cols-4 gap-1 border-b border-neutral-300 px-3 pb-3">
        {team.map((a) => (
          <button
            key={a.id}
            type="button"
            aria-pressed={a.id === agent}
            title={`${a.name}, ${a.job}`}
            onClick={() => look(a.id)}
            className="flex cursor-pointer flex-col items-center gap-1 rounded-xl border border-transparent py-2 outline-none transition-colors hover:bg-neutral-100 focus-visible:ring-2 focus-visible:ring-neutral-900 aria-pressed:border-neutral-300 aria-pressed:bg-neutral-100"
          >
            <span className="relative">
              <span
                className="block size-10 overflow-hidden rounded-full"
                style={{ backgroundColor: `${a.color}38` }}
              >
                <Image
                  src={`/agents/${a.id}.webp`}
                  alt=""
                  width={160}
                  height={160}
                  unoptimized
                  className="size-full object-contain"
                />
              </span>
              {atWork.includes(a.id) && (
                <span className="absolute -right-0.5 bottom-0 grid size-3 place-items-center rounded-full bg-white">
                  <span
                    className={`size-2 rounded-full bg-emerald-600 ${styles.atWork}`}
                  />
                  <span className="sr-only">Working</span>
                </span>
              )}
            </span>
            <span className="max-w-full truncate text-xs font-medium text-neutral-900">
              {a.name}
            </span>
          </button>
        ))}
      </div>

      {sessions.length > 0 && (
        <div className="flex items-center gap-2 border-b border-neutral-300 px-3 py-2">
          <Dropdown
            id="activity-chat"
            aria={{ "aria-label": `Chats with ${who.name}` }}
            value={session ?? sessions.find((s) => s.open)?.id ?? ""}
            options={sessions.map(asOption)}
            onChange={(id) =>
              look(agent, sessions.find((s) => s.id === id)?.open ? null : id)
            }
          />
          <button
            type="button"
            aria-label="New chat"
            title="New chat"
            onClick={newChat}
            className={iconButton}
          >
            <Plus className="size-4" aria-hidden="true" />
          </button>
        </div>
      )}

      {!online && (
        <output className="border-b border-neutral-300 px-4 py-2 text-xs text-neutral-900">
          Connection lost. The work goes on, connecting again.
        </output>
      )}

      <div className="min-h-0 flex-1 overflow-y-auto pr-2 pl-4 [scrollbar-gutter:stable]">
        {ready && !story.runs.length && (
          <Empty
            key={`${agent}:${session}`}
            who={who}
            place={session ? "old" : sessions.length ? "chat" : "agent"}
            onSent={reload}
          />
        )}
        <ul>
          {story.runs.map((run, i) => (
            <RunStory
              key={run.id}
              run={run}
              steps={story.steps[run.id] ?? []}
              startOpen={i === 0 || isActive(run)}
            />
          ))}
        </ul>
      </div>
    </>
  );
}

const DAY = new Intl.DateTimeFormat("en-IN", {
  day: "numeric",
  month: "short",
  hour: "numeric",
  minute: "2-digit",
});
const asOption = ({ id, title, createdAt, open }: Session) => ({
  id,
  name: title,
  note: open ? "Now" : DAY.format(createdAt),
});
