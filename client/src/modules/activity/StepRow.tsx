// One step of a run. Open it to see what was sent to the tool, what came back, and every address it read.
import { ChevronRight, Loader2 } from "lucide-react";
import styles from "./activity.module.css";
import { KindIcon } from "./KindIcon";
import { kindOf } from "./stepKinds";
import { duration } from "./story";
import type { Step } from "./types";

const ENDINGS: Partial<Record<Step["status"], string>> = {
  queued: "Waiting",
  failed: "Failed",
  stopped: "Stopped",
};

export function StepRow({ step, now }: { step: Step; now: number }) {
  const { status, input, output, links, tries } = step;
  const took = step.startedAt && (step.endedAt ?? now) - step.startedAt;
  const hasMore = Boolean(input || output || links.length || tries > 1);
  const line = (
    <>
      <KindIcon kind={kindOf(step)} failed={status === "failed"} />
      <span className="min-w-0 flex-1 truncate text-[13px] text-neutral-900">
        {step.title}
      </span>
      {ENDINGS[status] && (
        <span
          className={`text-xs ${status === "failed" ? "text-red-700" : "text-neutral-600"}`}
        >
          {ENDINGS[status]}
        </span>
      )}
      {status === "running" && (
        <Loader2
          className="size-3.5 shrink-0 animate-spin text-neutral-900 motion-reduce:animate-none"
          aria-label="Working"
        />
      )}
      {took !== null && (
        <span className="text-xs text-neutral-600 tabular-nums">
          {duration(took)}
        </span>
      )}
    </>
  );

  if (!hasMore)
    return (
      <li className={`relative ${styles.step}`}>
        <div className="flex min-h-9 items-center gap-2.5 pr-5.5">{line}</div>
      </li>
    );
  return (
    <li className={`relative ${styles.step}`}>
      <details className="group/step">
        <summary className="flex min-h-9 cursor-pointer list-none items-center gap-2.5 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-neutral-900 [&::-webkit-details-marker]:hidden">
          {line}
          <ChevronRight
            className="-ml-1 size-4 shrink-0 text-neutral-600 transition-transform group-open/step:rotate-90 motion-reduce:transition-none"
            aria-hidden="true"
          />
        </summary>
        <div className="mb-2 ml-9 space-y-2.5 rounded-xl border border-neutral-300 bg-neutral-50 p-3 text-[13px] wrap-anywhere text-neutral-900">
          {input ? <Block name="Asked for">{readable(input)}</Block> : null}
          {output && (
            <Block name={status === "failed" ? "Why it failed" : "Came back"}>
              {output}
            </Block>
          )}
          {links.length > 0 && (
            <div>
              <p className="mb-1 text-xs text-neutral-600">
                {links.length === 1 ? "1 page" : `${links.length} pages`}
              </p>
              <ul className="space-y-1">
                {links.map(({ title, url }) => (
                  <li key={url}>
                    <a
                      href={safe(url)}
                      target="_blank"
                      rel="noopener noreferrer"
                      title={title}
                      className="underline decoration-neutral-400 underline-offset-2 hover:decoration-neutral-900"
                    >
                      {url}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {tries > 1 && (
            <p className="text-xs text-neutral-600">
              Done again after an interruption (try {tries}).
            </p>
          )}
        </div>
      </details>
    </li>
  );
}

function Block({ name, children }: { name: string; children: string }) {
  return (
    <div>
      <p className="mb-1 text-xs text-neutral-600">{name}</p>
      <pre className="max-h-56 overflow-auto font-sans whitespace-pre-wrap">
        {children}
      </pre>
    </div>
  );
}

/** { query: "x", results: 5 } as "query: x" and "results: 5" on their own lines. */
function readable(input: unknown): string {
  if (typeof input !== "object" || input === null) return String(input);
  return Object.entries(input)
    .map(([name, value]) => {
      const text = typeof value === "string" ? value : JSON.stringify(value);
      return `${name.replaceAll("_", " ")}: ${text}`;
    })
    .join("\n");
}

/** Addresses come from websites. Only a normal web address may be clicked. */
const safe = (url: string) => (/^https?:\/\//i.test(url) ? url : undefined);
