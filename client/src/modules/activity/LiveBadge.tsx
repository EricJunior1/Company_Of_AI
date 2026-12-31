"use client";

// The black badge hanging from the top while you talk to an agent: what it just did, and what it does now.
// Only chat answers. Long background work stays in the side panel.
import { useEffect, useState } from "react";
import { useAgentSettings } from "@/modules/agent/useAgentSettings";
import styles from "./activity.module.css";
import { useActivityPanel } from "./store";
import { isActive, liveLines } from "./story";
import { useLive } from "./useLive";

const READ_MS = 6000; // how long an answer stays

export function LiveBadge() {
  const live = useLive();
  const { open, openChat } = useActivityPanel();
  const { team } = useAgentSettings(); // with the names the user gave them
  const [shown, setShown] = useState(live);
  const [visible, setVisible] = useState(false);

  // What it last said stays on the badge while it slides away
  useEffect(() => {
    if (!live) return setVisible(false);
    setShown(live);
    setVisible(true);
    if (isActive(live.run)) return;
    const hide = setTimeout(() => setVisible(false), READ_MS);
    return () => clearTimeout(hide);
  }, [live]);

  const who = team.find((a) => a.id === shown?.agent);
  const lines = shown && liveLines(shown.run, shown.steps);
  const busy = shown ? isActive(shown.run) : false;

  // z-14: over the header, under the side panel and dialogs. It moves aside when the panel is open
  return (
    <div
      className={`pointer-events-none absolute top-0 left-0 z-14 flex justify-center transition-[right] duration-300 motion-reduce:transition-none ${open ? "right-122.5" : "right-0"}`}
    >
      {shown && who && lines && (
        <output
          aria-live="polite"
          inert={!visible}
          className={`block transition-[translate,visibility] duration-500 ease-[cubic-bezier(0.3,0.9,0.3,1)] motion-reduce:transition-none starting:-translate-y-full ${visible ? "pointer-events-auto" : "invisible -translate-y-full"}`}
        >
          <button
            type="button"
            title={`See the chat of ${who.name}`}
            onClick={() => openChat(who.id)}
            className={`${styles.notch} relative flex w-80 cursor-pointer flex-col items-center gap-1 rounded-b-3xl bg-black px-5 pt-2 pb-3 shadow-[0_10px_30px_rgba(0,0,0,0.18)] outline-none focus-visible:ring-2 focus-visible:ring-neutral-500`}
          >
            <span className="max-w-full truncate text-xs text-neutral-400">
              <span className="text-neutral-200">{who.name}</span> ·{" "}
              {lines.before}
            </span>
            <span className="flex max-w-full items-center gap-2.5 text-sm font-medium text-white">
              {busy && (
                <span className="flex shrink-0 gap-0.5" aria-hidden="true">
                  {[0, 1, 2].map((i) => (
                    <span
                      key={i}
                      className={`size-1.5 ${styles.pixel}`}
                      style={{
                        backgroundColor: who.color,
                        animationDelay: `${i * 0.2}s`,
                      }}
                    />
                  ))}
                </span>
              )}
              <span className="truncate">{lines.now}</span>
            </span>
          </button>
        </output>
      )}
    </div>
  );
}
