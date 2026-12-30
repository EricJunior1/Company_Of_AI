import assert from "node:assert/strict";
import { test } from "node:test";
import { DEFAULTS } from "../settings/options.ts";
import {
  changesOf,
  csvOf,
  type Detail,
  type Entry,
  fits,
  SETTING,
  storyOf,
} from "./entry.ts";
import { byDay, shortTime, startOf } from "./times.ts";

const entry = (part: Partial<Entry>): Entry => ({
  seq: 1,
  at: 0,
  by: "you",
  slug: null,
  name: "Maya",
  type: "settings",
  action: "settings.changed",
  refused: false,
  reason: "",
  detail: {},
  run: null,
  ...part,
});
const line = (e: Entry) => {
  const { did, what, more, badge } = storyOf(e);
  return [`${did} ${what}`, more, badge];
};
const you = (action: string, detail: Detail) => line(entry({ action, detail }));

test("every setting has a name in the log", () => {
  assert.deepEqual(Object.keys(SETTING).sort(), Object.keys(DEFAULTS).sort());
});

test("what the founder did, in words", () => {
  const settings = (after: object) =>
    you("settings.changed", {
      changes: changesOf(DEFAULTS, { ...DEFAULTS, ...after }),
    });
  assert.deepEqual(settings({ send: "allow" }), [
    "changed Send messages",
    "Ask me → Allow",
    "Sensitive",
  ]);
  assert.deepEqual(settings({ paused: true }), [
    "paused all agents",
    "",
    undefined,
  ]);
  assert.deepEqual(settings({ dailyUsd: 7, blockedSites: ["a.com"] }), [
    "changed 2 settings",
    "Daily budget: $5 → $7 · Blocked websites: None → a.com",
    undefined,
  ]);
  assert.deepEqual(
    you("agent.changed", {
      name: "Sara",
      changes: [{ what: "instructions" }],
    }),
    ["changed Sara", "Changed", undefined],
  );
  assert.deepEqual(
    you("app.tools", {
      name: "Sara",
      app: "gmail",
      on: ["gmail_send"],
      off: [],
    }),
    ["switched on 1 Gmail tool for Sara", "Send an email", "Sensitive"],
  );
  assert.deepEqual(you("app.connected", { app: "notion" }), [
    "connected Notion",
    "For the whole company",
    "Sensitive",
  ]);
});

test("what an agent did, in words", () => {
  const agent = { by: "agent", slug: "rox", name: "ROX" } as const;
  const run = { title: "Find Priya's email", session: null };
  const read = entry({
    ...agent,
    run,
    action: "gmail_search",
    detail: { app: "gmail", kind: "read" },
  });
  assert.deepEqual(line(read), ["read Gmail", run.title, undefined]);
  const refused = (action: string) =>
    line(
      entry({ ...agent, action, refused: true, reason: "the budget is gone" }),
    );
  assert.deepEqual(refused("search_web"), [
    "was refused Web search",
    "The budget is gone",
    "Refused",
  ]);
  assert.equal(refused("made_up")[0], "was refused made_up");
  const off = entry({
    ...agent,
    action: "gmail_send",
    refused: true,
    reason: "gmail_send is switched off for this agent",
  });
  assert.equal(
    storyOf(off).more,
    '"Send an email" is switched off for this agent',
  );
});

test("searching looks at the words on the page", () => {
  const e = entry({
    action: "agent.laid_off",
    detail: { agent: "sara", name: "Sara" },
  });
  for (const q of ["sara", "LAID off", "you sara", "maya"])
    assert.ok(fits(e, q), q);
  assert.ok(!fits(e, "sara gmail"));
});

test("a name can't become a formula in the exported file", () => {
  const file = csvOf([
    entry({ name: '=HYPERLINK("x")', action: "agent.hired" }),
  ]);
  assert.ok(file.includes(`"'=HYPERLINK(""x"")"`), file);
});

test("days and times", () => {
  const now = new Date(2026, 11, 30, 15, 0).getTime();
  const at = (day: number, hour: number) =>
    new Date(2026, 11, day, hour, 30).getTime();
  const days = byDay(
    [at(30, 9), at(30, 1), at(29, 23), at(26, 9)].map((at) => ({ at })),
    now,
  );
  assert.deepEqual(
    days.map((d) => [d.day, d.entries.length]),
    [
      ["Today", 2],
      ["Yesterday", 1],
      ["Saturday, December 26", 1],
    ],
  );
  assert.equal(shortTime(now - 30_000, now), "Just now");
  assert.equal(shortTime(now - 4 * 60_000, now), "4 min ago");
  assert.equal(shortTime(at(30, 9), now), "5 hr ago");
  assert.match(shortTime(at(29, 23), now), /^11:30\sPM$/);
  assert.equal(startOf("any"), undefined);
  assert.equal(startOf("week", now), new Date(2026, 11, 24).toISOString());
});
