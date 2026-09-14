export const INVESTIGATION_STAGES = [
  "question",
  "explore",
  "compare",
  "explain",
  "scope",
  "findings",
  "story",
  "preview",
  "export"
];

const MAX_INSPECTABLE_ITEM_LENGTH = 500;

export function readInvestigationRoute(location) {
  const url = new URL(location, "http://localhost");
  const investigationId = url.searchParams.get("investigation");
  const stage = url.searchParams.get("stage");
  if (!investigationId || !stage || !INVESTIGATION_STAGES.includes(stage)) return null;

  const rawItem = url.searchParams.get("item");
  const item = rawItem && rawItem.length <= MAX_INSPECTABLE_ITEM_LENGTH ? rawItem : null;
  return { investigationId, stage, item };
}

export function investigationRouteUrl(location, route) {
  const url = new URL(location, "http://localhost");
  if (!route) {
    url.searchParams.delete("investigation");
    url.searchParams.delete("stage");
    url.searchParams.delete("item");
    return url;
  }

  url.searchParams.set("investigation", route.investigationId);
  url.searchParams.set("stage", route.stage);
  if (route.item) url.searchParams.set("item", route.item);
  else url.searchParams.delete("item");
  return url;
}

export function compareResultItem(taskId) {
  return `compare-result:${taskId}`;
}

export function explainRelationshipItem(relationshipRevisionId) {
  return `explain-relationship:${relationshipRevisionId}`;
}

export function itemIdentity(item, prefix) {
  return item?.startsWith(prefix) && item.length > prefix.length
    ? item.slice(prefix.length)
    : null;
}
