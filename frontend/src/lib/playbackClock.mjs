export const PLAYBACK_SPEEDS = [1, 2, 4, 8, 16];
export const LAP_PLAYBACK_INTERVAL_MS = 5000;
export const TIME_PLAYBACK_INTERVAL_MS = 250;

export function lapPlaybackDelayMs(speed) {
  return LAP_PLAYBACK_INTERVAL_MS / speed;
}

export function nextLapCursor(current, minimum, maximum) {
  return Math.min(maximum, Math.max(minimum, Math.round(current) + 1));
}

export function nextTimeCursor(current, minimum, maximum, elapsedMs, speed) {
  const elapsedRaceSeconds = Math.max(0, elapsedMs) * speed / 1000;
  return Math.min(maximum, Math.max(minimum, current + elapsedRaceSeconds));
}

export function playbackAtEnd(cursor, maximum) {
  return cursor >= maximum - Number.EPSILON;
}

export function restartPlaybackCursor(cursor, minimum, maximum) {
  return playbackAtEnd(cursor, maximum) ? minimum : cursor;
}

export function playbackCanAdvance(playing, loading, status, atEnd) {
  return playing && !loading && status === "available" && !atEnd;
}
