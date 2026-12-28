// One run from start to end: what was asked, the steps, the answer, and what it took.
import { ChevronDown, Square } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import styles from "./activity.module.css";
import { duration, isActive } from "./story";
import { Trace } from "./Trace";
import type { Run, Step } from "./types";
import { useNow } from "./useNow";

const STATES: Record<Run["status"], string> = {
  queued: "Waiting to start",
  running: "Working",
  waiting: "Needs your yes",
  done: "Done",
  failed: "Failed",
  stopped: "Stopped",
};
const NUMBERS = new Intl.NumberFormat("en-IN");

export function RunStory({
  run,
  steps,
  startOpen,
}: {
  run: Run;
  steps: Step[];
  startOpen: boolean;
}) {
  const [open, setOpen] = useState(startOpen);
  const active = isActive(run);
  const now = useNow(active);
  const state = active && run.stopping ? "Stopping" : STATES[run.status];
  const tokens = run.tokensIn + run.tokensOut;

  return (
    <li className="border-b border-neutral-300 py-3 last:border-b-0">
      <div className="flex items-center gap-2">
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
          className="flex min-w-0 flex-1 cursor-pointer items-center gap-2 rounded-lg text-left outline-none focus-visible:ring-2 focus-visible:ring-neutral-900"
        >
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-medium text-neutral-900">
              {run.title}
            </span>
            <span className="flex items-center gap-1.5 text-xs text-neutral-600 tabular-nums">
              {active && (
                <span
                  className={`size-1.5 rounded-full bg-emerald-600 ${styles.atWork}`}
                />
              )}
              <span className={run.status === "failed" ? "text-red-700" : ""}>
                {state}
              </span>
              <span aria-hidden="true">·</span>
              {run.kind === "chat" ? "Chat" : "Background"}
              {run.startedAt && (
                <>
                  <span aria-hidden="true">·</span>
                  {duration((run.endedAt ?? now) - run.startedAt)}
                </>
              )}
            </span>
          </span>
          <ChevronDown
            className={`size-4 shrink-0 text-neutral-600 transition-transform motion-reduce:transition-none ${open ? "rotate-180" : ""}`}
            aria-hidden="true"
          />
        </button>
        {active && <StopButton run={run} />}
      </div>

      {open && (
        <div className="mt-3">
          <p className="mb-2 ml-auto w-fit max-w-[88%] rounded-2xl bg-neutral-900 px-3.5 py-2 text-[13px] whitespace-pre-line wrap-anywhere text-white">
            {run.task}
          </p>
          <Trace steps={steps} active={active} now={now} />
          {run.result && (
            <p
              className={`mt-2 text-[13px] leading-relaxed whitespace-pre-line wrap-anywhere ${run.status === "failed" ? "text-red-700" : "text-neutral-900"}`}
            >
              {run.result}
            </p>
          )}
          <p
            className="mt-2 text-xs text-neutral-600 tabular-nums"
            title={`${NUMBERS.format(run.tokensIn)} in, ${NUMBERS.format(run.tokensOut)} out`}
          >
            {NUMBERS.format(tokens)} tokens · ${run.usd.toFixed(3)}
          </p>
        </div>
      )}
    </li>
  );
}

function StopButton({ run }: { run: Run }) {
  const [asked, setAsked] = useState(false);
  const stop = async () => {
    setAsked(true);
    const path = `/api/runs/${run.id}/stop`;
    const res = await fetch(path, { method: "POST" }).catch(() => null);
    if (res?.ok || res?.status === 409) return; // 409: it ended by itself just now
    setAsked(false);
    toast.error("Couldn't stop it. Try again.");
  };
  return (
    <button
      type="button"
      onClick={stop}
      disabled={asked || run.stopping}
      aria-label={`Stop: ${run.title}`}
      className="flex h-8 shrink-0 cursor-pointer items-center gap-1.5 rounded-lg border border-neutral-300 bg-white px-2.5 text-xs font-medium text-neutral-900 outline-none transition-colors hover:bg-neutral-100 focus-visible:ring-2 focus-visible:ring-neutral-900 disabled:cursor-default disabled:text-neutral-600 disabled:hover:bg-white"
    >
      <Square className="size-2.5 fill-current" aria-hidden="true" />
      Stop
    </button>
  );
}
