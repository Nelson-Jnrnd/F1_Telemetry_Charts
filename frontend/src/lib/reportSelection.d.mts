import type { EventCatalogEvent, EventCatalogSession } from "../types";

export function seasons(now: Date): number[];
export function pastSessions(event: EventCatalogEvent, now: Date): EventCatalogSession[];
export function defaultEvent(events: EventCatalogEvent[]): string;
export function defaultSession(sessions: EventCatalogSession[]): string;
