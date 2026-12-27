// pnpm test. No database needed; the database side is in agent/agents/test/test_auth_db.py.
import assert from "node:assert/strict";
import { test } from "node:test";
import { fromOwnPage, isLocal } from "./owner.ts";
import { callerOf, forget, mayTry } from "./tries.ts";

const at = (address: string) => {
  process.env.BETTER_AUTH_URL = address;
};
const from = (origin: string, host: string) => new Headers({ origin, host });

test("only this computer's own addresses count as local", () => {
  for (const url of [
    "http://localhost:3000",
    "http://127.0.0.1",
    "http://[::1]:3000",
  ]) {
    at(url);
    assert.equal(isLocal(), true, url);
  }
  for (const url of [
    "https://office.example.com",
    "https://localhost.example.com",
    "http://192.168.1.5",
  ]) {
    at(url);
    assert.equal(isLocal(), false, url);
  }
});

test("on localhost, other pages and other addresses are refused", () => {
  at("http://localhost:3000");
  assert.equal(
    fromOwnPage(from("http://localhost:3000", "localhost:3000")),
    true,
  );
  assert.equal(
    fromOwnPage(from("https://evil.example", "localhost:3000")),
    false,
  );
  assert.equal(
    fromOwnPage(from("http://localhost:3000", "office.example.com")),
    false,
  );
  assert.equal(fromOwnPage(new Headers({ host: "localhost:3000" })), false);
});

test("on a server, only the server's own page is accepted", () => {
  at("https://office.example.com");
  assert.equal(
    fromOwnPage(from("https://office.example.com", "office.example.com")),
    true,
  );
  assert.equal(
    fromOwnPage(from("http://office.example.com", "office.example.com")),
    false,
  );
});

test("five tries, then a wait that doubles, up to 15 minutes", () => {
  let now = 0;
  for (let i = 0; i < 5; i++) assert.equal(mayTry("a", now), true);
  assert.equal(mayTry("a", now), false);
  assert.equal(mayTry("b", now), true); // somebody else is not held up
  now += 1000;
  assert.equal(mayTry("a", now), true);
  assert.equal(mayTry("a", now + 1999), false);
  for (let i = 0; i < 30; i++) {
    now += 15 * 60_000;
    assert.equal(mayTry("a", now), true);
  }
  forget("a");
  assert.equal(mayTry("a", now), true);
});

test("a made-up address in front does not help", () => {
  const headers = new Headers({ "x-forwarded-for": "1.1.1.1, 9.9.9.9" });
  assert.equal(callerOf(headers), "9.9.9.9");
});
