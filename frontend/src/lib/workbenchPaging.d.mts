export function appendUnique<T>(current: T[], incoming: T[], identity: (item: T) => string): T[];

type AnalystTarget = { target_kind: string; target_id: string };
type AnalystNote = { annotation: { annotation_id: string } };
type AnalystPagingState = {
  targets: AnalystTarget[];
  target_total: number;
  next_target_cursor: string | null;
  notes: AnalystNote[];
  note_total: number;
  next_note_cursor: string | null;
  [key: string]: unknown;
};

export function mergeAnalystNotePage<T extends AnalystPagingState>(current: T, page: T): T;
export function mergeAnalystTargetPage<T extends AnalystPagingState>(current: T, page: T): T;
export function advanceAnalystNotePage<T extends AnalystPagingState>(current: T, kind: "notes" | "targets", fetchPage: (kind: "notes" | "targets", cursor: string) => Promise<T>): Promise<T>;
