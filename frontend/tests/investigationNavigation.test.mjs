import assert from "node:assert/strict";
import test from "node:test";

import {
  compareResultItem,
  explainRelationshipItem,
  investigationRouteUrl,
  itemIdentity,
  readInvestigationRoute
} from "../src/lib/investigationNavigation.mjs";

test("investigation routes restore a valid stage and focused item", () => {
  assert.deepEqual(
    readInvestigationRoute("http://localhost/?debug=1&investigation=inv_1&stage=compare&item=compare-result%3Atask_4"),
    { investigationId: "inv_1", stage: "compare", item: "compare-result:task_4" }
  );
  assert.equal(readInvestigationRoute("http://localhost/?investigation=inv_1&stage=unknown"), null);
  assert.equal(readInvestigationRoute("http://localhost/?stage=compare"), null);
});

test("route updates preserve unrelated query state and clear stale items", () => {
  const focused = investigationRouteUrl("http://localhost/?debug=1", {
    investigationId: "inv / 1",
    stage: "explain",
    item: explainRelationshipItem("rel / 2")
  });
  assert.equal(focused.searchParams.get("debug"), "1");
  assert.equal(focused.searchParams.get("investigation"), "inv / 1");
  assert.equal(focused.searchParams.get("item"), "explain-relationship:rel / 2");

  const changedStage = investigationRouteUrl(focused.href, {
    investigationId: "inv / 1",
    stage: "scope",
    item: null
  });
  assert.equal(changedStage.searchParams.get("item"), null);

  const overview = investigationRouteUrl(changedStage.href, null);
  assert.equal(overview.searchParams.get("investigation"), null);
  assert.equal(overview.searchParams.get("stage"), null);
  assert.equal(overview.searchParams.get("debug"), "1");
});

test("focused item identities are typed and safely decoded", () => {
  const resultItem = compareResultItem("task_7");
  assert.equal(itemIdentity(resultItem, "compare-result:"), "task_7");
  assert.equal(itemIdentity(resultItem, "explain-relationship:"), null);
  assert.equal(itemIdentity("compare-result:", "compare-result:"), null);
});

test("oversized focused items are ignored without losing the valid route", () => {
  const item = "x".repeat(501);
  assert.deepEqual(
    readInvestigationRoute(`http://localhost/?investigation=inv_1&stage=compare&item=${item}`),
    { investigationId: "inv_1", stage: "compare", item: null }
  );
});
