import assert from "node:assert/strict";
import test from "node:test";
import { defaultEvent, defaultSession, pastSessions, seasons } from "../src/lib/reportSelection.mjs";

const now = new Date("2025-03-15T12:00:00Z");

test("only sessions that have started are offered", () => {
  const event = {
    sessions: [
      { name: "Practice 1", starts_at: "2025-03-14T01:30:00" },
      { name: "Qualifying", starts_at: "2025-03-15T05:00:00Z" },
      { name: "Race", starts_at: "2025-03-16T04:00:00Z" }
    ]
  };
  assert.deepEqual(pastSessions(event, now).map((item) => item.name), ["Practice 1", "Qualifying"]);
  assert.equal(defaultSession(pastSessions(event, now)), "Qualifying");
});

test("sessions without a start time stay available", () => {
  assert.equal(pastSessions({ sessions: [{ name: "Race", starts_at: null }] }, now).length, 1);
});

test("the latest event is the default and an empty season has none", () => {
  assert.equal(defaultEvent([{ event_name: "A" }, { event_name: "B" }]), "B");
  assert.equal(defaultEvent([]), "");
});

test("seasons start at the first one with timing data", () => {
  const list = seasons(now);
  assert.equal(list[0], 2025);
  assert.equal(list.at(-1), 2018);
});
