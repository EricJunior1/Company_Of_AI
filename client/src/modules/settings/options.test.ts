// pnpm test. No network needed.
import assert from "node:assert/strict";
import { test } from "node:test";
import { cleanSites, DEFAULTS, parseSettings, problemsOf } from "./options.ts";

test("the starting settings have no problems and are accepted", () => {
  assert.deepEqual(problemsOf(DEFAULTS), {});
  assert.deepEqual(parseSettings(DEFAULTS), DEFAULTS);
});

test("a daily budget above the monthly budget is refused", () => {
  const tooHigh = { ...DEFAULTS, monthlyUsd: 10, dailyUsd: 20 };
  assert.equal(
    problemsOf(tooHigh).dailyUsd,
    "This is more than the monthly budget.",
  );
  assert.equal(parseSettings(tooHigh), null);
});

test("quiet hours that start and end together are refused only when quiet hours are on", () => {
  const sameWhenOn = {
    ...DEFAULTS,
    quietHours: true,
    quietFrom: "22:00",
    quietTo: "22:00",
  };
  assert.equal(
    problemsOf(sameWhenOn).quietTo,
    "Start and end can't be the same.",
  );
  assert.equal(parseSettings(sameWhenOn), null);

  const sameWhenOff = { ...sameWhenOn, quietHours: false };
  assert.deepEqual(problemsOf(sameWhenOff), {});
  assert.deepEqual(parseSettings(sameWhenOff), sameWhenOff);
});

test("sending without asking is refused because agents must always ask first", () => {
  const sendAllow = { ...DEFAULTS, send: "allow" };
  assert.equal(parseSettings(sendAllow), null);
});

test("the same website written two ways becomes one blocked website", () => {
  assert.deepEqual(
    cleanSites(["https://WWW.Example.com/page", "example.com"]),
    ["example.com"],
  );
  assert.deepEqual(
    parseSettings({
      ...DEFAULTS,
      blockedSites: ["https://WWW.Example.com/page", "example.com"],
    })?.blockedSites,
    ["example.com"],
  );
});

test("settings with a missing field or not an object are refused", () => {
  const { paused: _paused, ...missingPaused } = DEFAULTS;
  assert.equal(parseSettings(missingPaused), null);
  for (const notObject of [null, undefined, "text", 42])
    assert.equal(parseSettings(notObject), null);
});
