// pnpm test. No network needed.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { kindOf, OTHER } from "./stepKinds.ts";
import {
  duration,
  EMPTY,
  fromSnapshot,
  hostOf,
  liveLines,
  withRun,
  withStep,
} from "./story.ts";
import type { Run, Step } from "./types.ts";

const run = (id: string, createdAt: number, more: Partial<Run> = {}): Run => ({
  id,
  sessionId: null,
  kind: "background",
  title: id,
  task: id,
  status: "running",
  result: "",
  tokensIn: 0,
  tokensOut: 0,
  usd: 0,
  stopping: false,
  createdAt,
  startedAt: createdAt,
  endedAt: null,
  ...more,
});
const step = (
  runId: string,
  turn: number,
  place: number,
  title = "",
): Step => ({
  runId,
  turn,
  place,
  kind: place ? "tool" : "progress",
  title,
  tool: place ? "search" : null,
  status: "running",
  input: null,
  output: null,
  links: [],
  tries: 1,
  startedAt: 1,
  endedAt: null,
});

test("the same change twice shows once", () => {
  const once = withStep(withRun(EMPTY, run("a", 1)), step("a", 1, 0));
  const twice = withStep(withRun(once, run("a", 1)), step("a", 1, 0));
  assert.deepEqual(twice, once);
});

test("a later change replaces the earlier one", () => {
  let story = withStep(EMPTY, step("a", 1, 1, "before"));
  story = withStep(story, step("a", 1, 1, "after"));
  assert.deepEqual(
    story.steps.a.map((s) => s.title),
    ["after"],
  );
});

test("steps are in order, also when they arrive mixed up, and stay with their run", () => {
  const steps = [
    step("a", 2, 0),
    step("b", 1, 0),
    step("a", 1, 2),
    step("a", 1, 0),
  ];
  const runs = [run("a", 1), run("b", 2)];
  const story = fromSnapshot({ sessions: [], runs, steps, agents: [] });
  assert.deepEqual(
    story.steps.a.map((s) => [s.turn, s.place]),
    [
      [1, 0],
      [1, 2],
      [2, 0],
    ],
  );
  assert.equal(story.steps.b.length, 1);
  assert.deepEqual(
    story.runs.map((r) => r.id),
    ["b", "a"],
  );
});

test("durations are easy to read", () => {
  assert.equal(duration(1240), "1.2 s");
  assert.equal(duration(59_900), "59 s");
  assert.equal(duration(125_000), "2 min 5 s");
  assert.equal(duration(2 * 3_600_000 + 60_000), "2 h 1 min");
});

test("every tool an agent can call has its own look", () => {
  const { tools } = JSON.parse(readFileSync("../shared/tools.json", "utf8"));
  const looks = new Map<string, string>();
  for (const { name, app } of tools) {
    const kind = kindOf({ kind: "tool", tool: name });
    assert.notEqual(kind, OTHER, `no icon for ${name}`);
    const same = looks.get(kind.name); // only tools of one app may look alike
    assert.ok(!same || same === app, `${name} looks like another tool`);
    looks.set(kind.name, app ?? name);
  }
});

test("the badge says what was done and what is happening", () => {
  const steps = [
    { ...step("a", 1, 0, "Planning"), status: "done" as const },
    step("a", 1, 1, "Search the web"),
  ];
  assert.deepEqual(liveLines(run("a", 1), steps), {
    before: "Planning",
    now: "Search the web",
  });
  assert.equal(liveLines(run("a", 1), []).now, "Thinking");
  assert.equal(liveLines(run("a", 1, { status: "queued" }), []).now, "Sending");
  const done = run("a", 1, { status: "done", endedAt: 2, result: "Hi" });
  assert.deepEqual(liveLines(done, steps), { before: "Replied", now: "Hi" });
});

test("only web addresses have a host", () => {
  assert.equal(hostOf("https://www.example.com/a"), "example.com");
  assert.equal(hostOf("javascript:alert(1)"), "");
});
