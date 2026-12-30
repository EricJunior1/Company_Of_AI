// Puts the live changes into what is on screen. A change replaces what we had with the same id, so a change
// that arrives twice, or after a new snapshot, does no harm.
import { kindOf } from "./stepKinds.ts";
import type { Run, Snapshot, Step } from "./types.ts";

export type Story = {
  /** newest first */
  runs: Run[];
  /** by run, in the order they happened */
  steps: Record<string, Step[]>;
};

export const EMPTY: Story = { runs: [], steps: {} };

export const isActive = (run: Run) => run.endedAt === null;

export function withRun(story: Story, run: Run): Story {
  const others = story.runs.filter((r) => r.id !== run.id);
  const runs = [run, ...others].sort(
    (a, b) => b.createdAt - a.createdAt || b.id.localeCompare(a.id),
  );
  return { ...story, runs };
}

export function withStep(story: Story, step: Step): Story {
  const others = (story.steps[step.runId] ?? []).filter(
    (s) => s.turn !== step.turn || s.place !== step.place,
  );
  const steps = [...others, step].sort(
    (a, b) => a.turn - b.turn || a.place - b.place,
  );
  return { ...story, steps: { ...story.steps, [step.runId]: steps } };
}

export function fromSnapshot({ runs, steps }: Snapshot): Story {
  return steps.reduce(withStep, runs.reduce(withRun, EMPTY));
}

export function duration(ms: number) {
  const seconds = Math.max(0, ms) / 1000;
  if (seconds < 10) return `${seconds.toFixed(1)} s`;
  if (seconds < 60) return `${Math.floor(seconds)} s`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} min ${Math.floor(seconds % 60)} s`;
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

/** "example.com" of "https://www.example.com/a". Empty for anything that is not a web address. */
export function hostOf(url: string) {
  if (!/^https?:\/\//i.test(url)) return "";
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "";
  }
}

/** The two lines of the badge: what was just done, and what is happening now. */
export function liveLines(run: Run, steps: Step[]) {
  if (run.endedAt !== null) {
    const ended = { failed: "Failed", stopped: "Stopped" } as const;
    return {
      before: ended[run.status as keyof typeof ended] ?? "Replied",
      now: run.result,
    };
  }
  const asked = { before: run.task, now: "" };
  if (run.stopping) return { ...asked, now: "Stopping" };
  if (run.status === "waiting")
    return { ...asked, now: "Waiting for your yes" };
  if (run.status === "queued") return { ...asked, now: "Sending" };

  const current = steps.findLast((s) => s.status === "running");
  const done = steps.findLast((s) => s.status !== "running" && s !== current);
  return {
    before: done ? (kindOf(done).did ?? done.title) : run.task,
    now:
      !current || current.kind === "progress"
        ? "Thinking"
        : (kindOf(current).doing ?? current.title),
  };
}
