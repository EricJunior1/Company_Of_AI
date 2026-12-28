// Puts the live changes into what is on screen. A change replaces what we had with the same id, so a change
// that arrives twice, or after a new snapshot, does no harm.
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
