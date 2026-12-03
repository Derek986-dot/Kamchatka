import type { EdgePolicy, LonLatBbox } from "./api";

export interface PlannerBuildParams {
  contractorId: string;
  bbox: LonLatBbox;
  snow: number;
  engine: string;
  shiftStart: string;
}

export function bboxSignature(values: string[]): string {
  return values
    .map((value) => {
      const number = Number(value);
      return Number.isFinite(number) ? number.toFixed(6) : `bad:${value.trim()}`;
    })
    .join(",");
}

/** Stable signature of the planner form; used to detect a stale plan. */
export function paramsSignature(params: PlannerBuildParams): string {
  return JSON.stringify([
    params.contractorId,
    params.bbox.map((value) => Number(value).toFixed(6)).join(","),
    params.snow,
    params.engine,
    params.shiftStart,
  ]);
}

export function draftSignature(
  contractorId: string,
  bbox: string[],
  snow: number,
  engine: string,
  shiftStart: string,
): string {
  return JSON.stringify([contractorId, bboxSignature(bbox), snow, engine, shiftStart]);
}

export interface ShiftHistoryEntry {
  id: string;
  savedAt: number;
  contractorName: string | null;
  params: PlannerBuildParams;
  /** Утверждённая политика рёбер на момент смены (WP3 §3.4). */
  edgePolicy?: EdgePolicy | null;
}
