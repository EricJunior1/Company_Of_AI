// pnpm test. No network, no 3D: what the whiteboard says, and where the Manager is on his way to it.
import assert from "node:assert/strict";
import { test } from "node:test";
import { boardPose, LENGTH, WRITTEN } from "../office/boardWalk.ts";
import { inOrder, progressOf } from "./progress.ts";
import type { Card } from "./types.ts";

const card = (id: string, more: Partial<Card> = {}): Card => ({
  id,
  title: id,
  goal: "",
  doneWhen: [
    { text: "a", done: false },
    { text: "b", done: false },
  ],
  deadline: null,
  status: "ready",
  reason: null,
  owner: null,
  forRole: "",
  madeBy: null,
  createdAt: 0,
  ...more,
});

test("progress is what was checked, not what someone says", () => {
  assert.equal(progressOf(card("new")), 0);
  const half = [
    { text: "a", done: true },
    { text: "b", done: false },
  ];
  assert.equal(progressOf(card("half", { doneWhen: half })), 0.5);
  assert.equal(progressOf(card("empty", { doneWhen: [] })), 0);
});

test("open cards come first, the newest on top", () => {
  const cards = [
    card("old", { createdAt: 1 }),
    card("finished", { createdAt: 3, status: "done" }),
    card("new", { createdAt: 2 }),
  ];
  assert.deepEqual(
    inOrder(cards).map((c) => c.id),
    ["new", "old", "finished"],
  );
});

test("the Manager goes through the door to the board, writes, and is back where he was", () => {
  const home = -0.4;
  const [start, end] = [boardPose(0, home), boardPose(LENGTH, home)];
  for (const p of [start, end]) {
    assert.deepEqual([p.x, p.y, p.z, p.sway].map(Math.abs), [7.55, 0, 1.9, 0]);
    assert.ok(Math.cos(p.turn - home) > 1 - 1e-9);
  }
  const writing = boardPose(WRITTEN, home);
  assert.ok(Math.abs(writing.x - 1.25) < 1e-6 && writing.writing);

  let before = start;
  for (let t = 0; t <= LENGTH; t += 1 / 60) {
    const now = boardPose(t, home);
    // no jump, and in the glass wall (x 5.2) only between the posts of the door, z -2.28 to -1.44
    assert.ok(Math.hypot(now.x - before.x, now.z - before.z) < 0.06);
    if (Math.abs(now.x - 5.2) < 0.1)
      assert.ok(now.z > -2.05 && now.z < -1.7, `z ${now.z} at the door`);
    before = now;
  }
});
