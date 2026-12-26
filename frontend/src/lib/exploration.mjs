/** Pick a driver: remove it, add it, or replace the oldest one when the view is full. */
export function toggleDriver(drivers, code, view) {
  const least = view.kind === "gap" || view.kind === "lap" ? 2 : 1;
  if (drivers.includes(code)) return drivers.length > least ? drivers.filter((item) => item !== code) : drivers;
  return [...drivers, code].slice(-view.max_drivers);
}

export function formatValue(value, unit) {
  if (unit === "speed" || unit === "percent" || unit === "gear") return `${Math.round(value)}`;
  if (unit === "seconds") return `${value > 0 ? "+" : ""}${value.toFixed(2)}`;
  const tenths = Math.round(value * 10);
  return `${Math.floor(tenths / 600)}:${((tenths % 600) / 10).toFixed(1).padStart(4, "0")}`;
}

/** Round axis steps that give about `count` lines. */
export function ticks(low, high, count) {
  const span = high - low;
  if (!(span > 0)) return [low];
  const power = 10 ** Math.floor(Math.log10(span / count));
  const step = [1, 2, 5, 10].map((factor) => factor * power).find((size) => span / size <= count);
  const first = Math.ceil(low / step);
  const last = Math.floor(high / step + 1e-9);
  return Array.from({ length: last - first + 1 }, (_, index) => Number(((first + index) * step).toPrecision(10)));
}

/** The measured point of each driver that is closest to x. */
export function readout(panel, x) {
  return panel.series.flatMap(({ driver, points }) => {
    let nearest = null;
    for (const [at, value] of points) {
      if (value !== null && (nearest === null || Math.abs(at - x) < Math.abs(nearest.at - x))) nearest = { driver, at, value };
    }
    return nearest ? [nearest] : [];
  });
}

/** What a file adds to the page, as a person would say it. */
export function fileSize(bytes) {
  return bytes < 1_000_000 ? `${Math.max(1, Math.round(bytes / 1000))} KB` : `${(bytes / 1_000_000).toFixed(1)} MB`;
}

/** Seconds from a typed value. A comma works too, and an empty field is not zero. */
export function seconds(text) {
  const value = Number(text.trim().replace(",", "."));
  return text.trim() && Number.isFinite(value) && value >= 0 ? value : null;
}

export function moveItem(items, from, to) {
  if (to < 0 || to >= items.length) return items;
  const next = [...items];
  next.splice(to, 0, ...next.splice(from, 1));
  return next;
}
