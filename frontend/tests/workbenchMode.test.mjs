import assert from "node:assert/strict";
import test from "node:test";
import { needsDraftViewportChoice, observeWorkbenchMode } from "../src/lib/workbenchMode.mjs";

test("viewport authority reacts when desktop resizes to bounded review", () => {
  let listener;
  const media = {
    matches: true,
    addEventListener(_type, next) { listener = next; },
    removeEventListener(_type, next) { if (listener === next) listener = undefined; }
  };
  const modes = [];
  const stop = observeWorkbenchMode(media, (mode) => modes.push(mode));
  media.matches = false;
  listener();
  assert.deepEqual(modes, ["desktop_authoring", "bounded_review"]);
  stop();
  assert.equal(listener, undefined);
});

test("a dirty desktop draft requires a choice when review-only mode begins", () => {
  assert.equal(needsDraftViewportChoice("desktop_authoring", "bounded_review", true), true);
  assert.equal(needsDraftViewportChoice("desktop_authoring", "bounded_review", false), false);
  assert.equal(needsDraftViewportChoice("bounded_review", "desktop_authoring", true), false);
});
