import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { APPS } from "./apps.ts";
import { APP_TOOLS, startTools, toolName, toolsOf } from "./tools.ts";

type Listed = {
  name: string;
  kind: string;
  app?: string;
  group?: string;
  about: string;
};

test("the tools we show are the tools policy knows", () => {
  const { tools } = JSON.parse(readFileSync("../shared/tools.json", "utf8"));
  const listed = (tools as Listed[])
    .filter((t) => t.app)
    .map((t) => [t.app, t.group, t.kind, t.name, t.about]);
  const setting = { drafts: "draft", edits: "edit" } as Record<string, string>;
  const shown = Object.entries(APP_TOOLS).flatMap(([app, groups]) =>
    groups.flatMap((g) =>
      Object.entries(g.tools).map(([name, about]) => [
        app,
        g.title,
        setting[g.kind] ?? g.kind,
        name,
        about,
      ]),
    ),
  );
  assert.deepEqual(shown, listed);
  assert.ok(
    Object.keys(APP_TOOLS).every((app) => APPS.some((a) => a.slug === app)),
  );
});

test("the Manager starts with everything but deleting, everyone else with nothing", () => {
  const start = startTools("Manager", "gmail");
  assert.ok(start.includes("gmail_search") && start.includes("gmail_send"));
  assert.ok(!start.includes("gmail_trash"));
  assert.equal(start.length, toolsOf("gmail").length - 3);
  assert.deepEqual(startTools("Researcher", "gmail"), []);
  assert.deepEqual(startTools("Manager", "unknown"), []);
  assert.equal(toolName("gmail_search"), "Find emails");
});
