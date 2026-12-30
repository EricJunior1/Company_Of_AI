// pnpm test. No network needed.
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { test } from "node:test";
import { type Account, APPS, connectionsFrom, logoOf } from "./apps.ts";
import { searchByName } from "./search.ts";

const account = (slug: string, status: string, displayName?: string) =>
  ({ status, toolkit: { slug }, data: { displayName } }) satisfies Account;

test("shows the working account, also when an old one expired", () => {
  const working = { slug: "gmail", state: "connected", account: "a@b.co" };
  const old = account("gmail", "EXPIRED");
  const now = account("gmail", "ACTIVE", "a@b.co");
  assert.deepEqual(connectionsFrom([old, now]), [working]);
  assert.deepEqual(connectionsFrom([now, old]), [working]);
});

test("asks for a new login when every account of an app expired", () => {
  assert.deepEqual(connectionsFrom([account("slack", "EXPIRED")]), [
    { slug: "slack", state: "expired" },
  ]);
});

test("ignores logins that were never finished", () => {
  const started = [account("github", "INITIATED"), account("notion", "FAILED")];
  assert.deepEqual(connectionsFrom(started), []);
});

test("every app has a logo and appears once", () => {
  assert.equal(new Set(APPS.map((a) => a.slug)).size, APPS.length);
  for (const app of APPS)
    assert.ok(existsSync(`public${logoOf(app)}`), `no logo for ${app.name}`);
});

const search = (typed: string) => searchByName(APPS, typed).map((a) => a.name);

test("search forgives short forms, spaces and typing mistakes", () => {
  const first = {
    git: "GitHub",
    drive: "Google Drive",
    "google sheets": "Google Sheets",
    gdrive: "Google Drive",
    qb: "QuickBooks",
    gmial: "Gmail",
    slakc: "Slack",
    quikbooks: "QuickBooks",
    grafanna: "Grafana",
    hubsport: "HubSpot",
    gcal: "Google Calendar",
    gdocs: "Google Docs",
    conflunce: "Confluence",
  };
  for (const [typed, name] of Object.entries(first))
    assert.equal(search(typed)[0], name, typed);
});

test("search shows everything when empty, and nothing for nonsense", () => {
  assert.equal(search("  ").length, APPS.length);
  for (const typed of ["zzz", "salesforce", "?!"])
    assert.deepEqual(search(typed), [], typed);
});
