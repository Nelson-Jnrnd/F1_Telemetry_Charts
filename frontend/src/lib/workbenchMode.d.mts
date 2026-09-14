export type WorkbenchMode = "desktop_authoring" | "bounded_review";

export const WORKBENCH_MEDIA_QUERY: "(min-width: 1024px)";
export function modeForMedia(media: Pick<MediaQueryList, "matches">): WorkbenchMode;
export function observeWorkbenchMode(media: Pick<MediaQueryList, "matches" | "addEventListener" | "removeEventListener">, onChange: (mode: WorkbenchMode) => void): () => void;
export function needsDraftViewportChoice(previousMode: WorkbenchMode, nextMode: WorkbenchMode, dirty: boolean): boolean;
