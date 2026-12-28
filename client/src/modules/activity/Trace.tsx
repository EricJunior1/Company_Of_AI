// All the steps behind one reply, under one row that opens or closes them together.
// Open while the agent works, closed once there is an answer to read. Closed, it still shows the step it is at.
import { ChevronRight, Loader2 } from "lucide-react";
import { useState } from "react";
import { KindIcon } from "./KindIcon";
import { StepRow } from "./StepRow";
import { kindOf } from "./stepKinds";
import type { Step } from "./types";

const LATEST = 12; // a run of hours has hundreds of steps: the newest ones matter most

export function Trace({
  steps,
  active,
  now,
}: {
  steps: Step[];
  active: boolean;
  now: number;
}) {
  const [open, setOpen] = useState(active);
  const [all, setAll] = useState(false);
  if (!steps.length) return null;

  const hidden = all ? 0 : Math.max(0, steps.length - LATEST);
  const kinds = new Map(steps.map((s) => [kindOf(s).name, kindOf(s)]));
  const failed = steps.filter((s) => s.status === "failed").length;
  const count = steps.length === 1 ? "1 step" : `${steps.length} steps`;

  return (
    <div className="rounded-xl border border-neutral-300">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="flex min-h-10 w-full cursor-pointer items-center gap-2 rounded-xl px-2.5 text-left text-[13px] text-neutral-900 outline-none transition-colors hover:bg-neutral-50 focus-visible:ring-2 focus-visible:ring-neutral-900"
      >
        <ChevronRight
          className={`size-4 shrink-0 text-neutral-600 transition-transform motion-reduce:transition-none ${open ? "rotate-90" : ""}`}
          aria-hidden="true"
        />
        <span className="min-w-0 flex-1 truncate">
          {active && !open ? (
            steps[steps.length - 1].title
          ) : (
            <>
              {count}
              {failed > 0 && (
                <span className="text-red-700"> · {failed} failed</span>
              )}
            </>
          )}
        </span>
        {active && !open ? (
          <Loader2
            className="size-3.5 shrink-0 animate-spin motion-reduce:animate-none"
            aria-label="Working"
          />
        ) : (
          !open && (
            <span className="flex shrink-0 gap-1">
              {[...kinds.values()].slice(0, 5).map((kind) => (
                <KindIcon key={kind.name} kind={kind} />
              ))}
            </span>
          )
        )}
      </button>

      {open && (
        <div className="border-t border-neutral-300 px-2.5 py-1.5">
          {hidden > 0 && (
            <button
              type="button"
              onClick={() => setAll(true)}
              className="h-8 cursor-pointer rounded-lg text-xs text-neutral-600 underline decoration-neutral-400 underline-offset-2 outline-none hover:text-neutral-900 focus-visible:ring-2 focus-visible:ring-neutral-900"
            >
              Show {hidden} earlier {hidden === 1 ? "step" : "steps"}
            </button>
          )}
          <ol>
            {steps.slice(hidden).map((step) => (
              <StepRow
                key={`${step.turn}:${step.place}`}
                step={step}
                now={now}
              />
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}
