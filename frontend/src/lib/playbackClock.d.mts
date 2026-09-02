export const PLAYBACK_SPEEDS: readonly [1, 2, 4, 8, 16];
export const LAP_PLAYBACK_INTERVAL_MS: number;
export const TIME_PLAYBACK_INTERVAL_MS: number;

export function lapPlaybackDelayMs(speed: number): number;
export function nextLapCursor(current: number, minimum: number, maximum: number): number;
export function nextTimeCursor(
  current: number,
  minimum: number,
  maximum: number,
  elapsedMs: number,
  speed: number
): number;
export function playbackAtEnd(cursor: number, maximum: number): boolean;
export function restartPlaybackCursor(cursor: number, minimum: number, maximum: number): number;
export function playbackCanAdvance(playing: boolean, loading: boolean, status: string | undefined, atEnd: boolean): boolean;
