import assert from "node:assert/strict";
import test from "node:test";
import { advanceAnalystNotePage, appendUnique } from "../src/lib/workbenchPaging.mjs";

test("accumulated authority pages retain stable identities exactly once", () => {
  const merged = appendUnique(
    [{ id: "a" }, { id: "b" }],
    [{ id: "b" }, { id: "c" }, { id: "c" }, { id: "d" }],
    (item) => item.id
  );
  assert.deepEqual(merged.map((item) => item.id), ["a", "b", "c", "d"]);
});

test("loading targets then notes preserves both accumulated cursor streams", async () => {
  const target = (id) => ({ target_kind: "run", target_id: id });
  const note = (id) => ({ annotation: { annotation_id: id } });
  let state = {
    mode: "desktop_authoring",
    targets: [target("target-1")], target_total: 3, next_target_cursor: "target-page-2",
    notes: [note("note-1")], note_total: 3, next_note_cursor: "note-page-2"
  };
  const calls = [];
  state = await advanceAnalystNotePage(state, "targets", async (kind, cursor) => {
    calls.push([kind, cursor]);
    return {
      ...state,
      targets: [target("target-2")], next_target_cursor: "target-page-3",
      notes: [note("note-1")], next_note_cursor: "note-page-2"
    };
  });
  state = await advanceAnalystNotePage(state, "notes", async (kind, cursor) => {
    calls.push([kind, cursor]);
    return {
      ...state,
      targets: [target("target-1")], next_target_cursor: "target-page-2",
      notes: [note("note-2")], next_note_cursor: "note-page-3"
    };
  });
  assert.deepEqual(calls, [["targets", "target-page-2"], ["notes", "note-page-2"]]);
  assert.deepEqual(state.targets.map((item) => item.target_id), ["target-1", "target-2"]);
  assert.equal(state.next_target_cursor, "target-page-3");
  assert.deepEqual(state.notes.map((item) => item.annotation.annotation_id), ["note-1", "note-2"]);
  assert.equal(state.next_note_cursor, "note-page-3");
});
