const FIRST_SEASON = 2018; // First season with complete timing data.

export function seasons(now) {
  return Array.from({ length: now.getFullYear() - FIRST_SEASON + 1 }, (_, index) => now.getFullYear() - index);
}

export function pastSessions(event, now) {
  return event.sessions.filter((session) => !session.starts_at || startTime(session.starts_at) <= now);
}

export function defaultEvent(events) {
  return events.at(-1)?.event_name ?? "";
}

export function defaultSession(sessions) {
  return sessions.at(-1)?.name ?? "";
}

function startTime(value) {
  // The schedule gives UTC times, sometimes without saying so.
  return new Date(/(Z|[+-]\d\d:\d\d)$/.test(value) ? value : `${value}Z`);
}
