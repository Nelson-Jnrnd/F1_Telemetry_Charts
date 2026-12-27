import type { ReportPanel, ReportViewKind } from "../types";

export function toggleDriver(drivers: string[], code: string, view: { kind: ReportViewKind; max_drivers: number }): string[];
export function formatValue(value: number, unit: ReportPanel["unit"]): string;
export function ticks(low: number, high: number, count: number): number[];
export function readout(panel: ReportPanel, x: number): { driver: string; at: number; value: number }[];
export function fileSize(bytes: number): string;
export function seconds(text: string): number | null;
export function moveItem<T>(items: T[], from: number, to: number): T[];
