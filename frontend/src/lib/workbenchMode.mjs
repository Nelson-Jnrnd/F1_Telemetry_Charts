export const WORKBENCH_MEDIA_QUERY = "(min-width: 1024px)";

export function modeForMedia(media) {
  return media.matches ? "desktop_authoring" : "bounded_review";
}

export function observeWorkbenchMode(media, onChange) {
  const update = () => onChange(modeForMedia(media));
  update();
  media.addEventListener("change", update);
  return () => media.removeEventListener("change", update);
}

export function needsDraftViewportChoice(previousMode, nextMode, dirty) {
  return dirty && previousMode === "desktop_authoring" && nextMode === "bounded_review";
}
