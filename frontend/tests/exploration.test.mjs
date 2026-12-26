import assert from "node:assert/strict";
import test from "node:test";
import { fileSize, formatValue, moveItem, readout, seconds, ticks, toggleDriver } from "../src/lib/exploration.mjs";

test("a full comparison replaces the driver chosen first", () => {
  const gap = { kind: "gap", max_drivers: 2 };
  assert.deepEqual(toggleDriver(["LEC", "VER"], "SAI", gap), ["VER", "SAI"]);
  assert.deepEqual(toggleDriver(["LEC", "VER"], "VER", gap), ["LEC", "VER"]);
  const pace = { kind: "pace", max_drivers: 4 };
  assert.deepEqual(toggleDriver(["LEC", "VER"], "VER", pace), ["LEC"]);
  assert.deepEqual(toggleDriver(["LEC"], "LEC", pace), ["LEC"]);
});

test("values are written in the unit of their chart", () => {
  assert.equal(formatValue(96.04, "lap"), "1:36.0");
  assert.equal(formatValue(119.96, "lap"), "2:00.0");
  assert.equal(formatValue(0.5, "seconds"), "+0.50");
  assert.equal(formatValue(-1.234, "seconds"), "-1.23");
  assert.equal(formatValue(299.6, "speed"), "300");
});

test("axis steps are round and stay inside the range", () => {
  assert.deepEqual(ticks(1, 57, 6), [10, 20, 30, 40, 50]);
  assert.deepEqual(ticks(-0.25, 0.15, 5), [-0.2, -0.1, 0, 0.1]);
  assert.deepEqual(ticks(3, 3, 5), [3]);
});

test("the readout skips laps without a time", () => {
  const panel = { label: "", unit: "lap", series: [{ driver: "LEC", points: [[1, 90], [2, null], [4, 92]] }] };
  assert.deepEqual(readout(panel, 2), [{ driver: "LEC", at: 1, value: 90 }]);
});

test("takeaways can be reordered", () => {
  assert.deepEqual(moveItem(["a", "b", "c"], 2, 1), ["a", "c", "b"]);
  assert.deepEqual(moveItem(["a", "b"], 0, -1), ["a", "b"]);
});

test("typed times and file sizes read as a person means them", () => {
  assert.equal(seconds(" 12,5 "), 12.5);
  assert.equal(seconds(""), null);
  assert.equal(seconds("-1"), null);
  assert.equal(seconds("abc"), null);
  assert.equal(fileSize(340_000), "340 KB");
  assert.equal(fileSize(3_340_000), "3.3 MB");
});
