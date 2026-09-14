export type InvestigationStage =
  | "question"
  | "explore"
  | "compare"
  | "explain"
  | "scope"
  | "findings"
  | "story"
  | "preview"
  | "export";

export type InvestigationRoute = {
  investigationId: string;
  stage: InvestigationStage;
  item: string | null;
};

export const INVESTIGATION_STAGES: InvestigationStage[];
export function readInvestigationRoute(location: string): InvestigationRoute | null;
export function investigationRouteUrl(location: string, route: InvestigationRoute | null): URL;
export function compareResultItem(taskId: string): string;
export function explainRelationshipItem(relationshipRevisionId: string): string;
export function itemIdentity(item: string | null | undefined, prefix: string): string | null;
