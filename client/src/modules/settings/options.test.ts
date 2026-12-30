// pnpm test. No network needed.
import assert from "node:assert/strict";
import { test } from "node:test";
import { cleanSites, DEFAULTS, parseSettings, problemsOf } from "./options.ts";
import { currentZone } from "./times.ts";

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

const permissions = [
  "drafts",
  "edits",
  "send",
  "post",
  "signup",
  "spend",
  "delete",
] as const;

test("agents ask first, until the founder allows something", () => {
  for (const key of permissions) {
    assert.equal(DEFAULTS[key], "ask", key);
    for (const mode of ["allow", "never"] as const) {
      const changed = { ...DEFAULTS, [key]: mode };
      assert.deepEqual(parseSettings(changed), changed);
    }
    assert.equal(parseSettings({ ...DEFAULTS, [key]: "always" }), null, key);
  }
});

test("settings saved before a field was removed can be saved again without it", () => {
  assert.deepEqual(parseSettings({ ...DEFAULTS, retries: 2 }), DEFAULTS);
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

test("a zone the browser still calls by its old name is saved under the new one", () => {
  // Postgres refuses the old names, and then every budget check fails
  assert.equal(currentZone("Asia/Calcutta"), "Asia/Kolkata");
  assert.equal(currentZone("Europe/Kiev"), "Europe/Kyiv");
  assert.equal(currentZone("Asia/Tokyo"), "Asia/Tokyo");
});
