import assert from "node:assert/strict";
import test from "node:test";

import {
  PLAYBACK_SPEEDS,
  TIME_PLAYBACK_INTERVAL_MS,
  lapPlaybackDelayMs,
  nextLapCursor,
  nextTimeCursor,
  playbackAtEnd,
  playbackCanAdvance,
  restartPlaybackCursor
} from "../src/lib/playbackClock.mjs";

test("lap playback scales its five-second base interval", () => {
  assert.deepEqual(PLAYBACK_SPEEDS, [1, 2, 4, 8, 16]);
  assert.equal(lapPlaybackDelayMs(1), 5000);
  assert.equal(lapPlaybackDelayMs(16), 312.5);
  assert.equal(nextLapCursor(10, 1, 57), 11);
  assert.equal(nextLapCursor(57, 1, 57), 57);
});

test("time playback advances by elapsed wall time and clamps to bounds", () => {
  assert.equal(TIME_PLAYBACK_INTERVAL_MS, 250);
  assert.equal(nextTimeCursor(100, 0, 1000, 250, 1), 100.25);
  assert.equal(nextTimeCursor(100, 0, 1000, 250, 16), 104);
  assert.equal(nextTimeCursor(999, 0, 1000, 250, 16), 1000);
});

test("end detection supports stop and restart behavior", () => {
  assert.equal(playbackAtEnd(56, 57), false);
  assert.equal(playbackAtEnd(57, 57), true);
  assert.equal(restartPlaybackCursor(57, 1, 57), 1);
  assert.equal(restartPlaybackCursor(23, 1, 57), 23);
});

test("automatic playback waits for the active request", () => {
  assert.equal(playbackCanAdvance(true, false, "available", false), true);
  assert.equal(playbackCanAdvance(true, true, "available", false), false);
  assert.equal(playbackCanAdvance(false, false, "available", false), false);
  assert.equal(playbackCanAdvance(true, false, "unavailable", false), false);
  assert.equal(playbackCanAdvance(true, false, "available", true), false);
});
