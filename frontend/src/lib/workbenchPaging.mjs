export function appendUnique(current, incoming, identity) {
  const seen = new Set(current.map(identity));
  return [...current, ...incoming.filter((item) => {
    const key = identity(item);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  })];
}

export function mergeAnalystNotePage(current, page) {
  return {
    ...page,
    targets: current.targets,
    target_total: current.target_total,
    next_target_cursor: current.next_target_cursor,
    notes: appendUnique(current.notes, page.notes, (item) => item.annotation.annotation_id)
  };
}

export function mergeAnalystTargetPage(current, page) {
  return {
    ...page,
    notes: current.notes,
    note_total: current.note_total,
    next_note_cursor: current.next_note_cursor,
    targets: appendUnique(current.targets, page.targets, (item) => `${item.target_kind}:${item.target_id}`)
  };
}

export async function advanceAnalystNotePage(current, kind, fetchPage) {
  const cursor = kind === "notes" ? current.next_note_cursor : current.next_target_cursor;
  if (!cursor) return current;
  const page = await fetchPage(kind, cursor);
  return kind === "notes" ? mergeAnalystNotePage(current, page) : mergeAnalystTargetPage(current, page);
}
