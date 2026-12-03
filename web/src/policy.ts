import type { Deviation, Vehicle } from "./demo";
import type { EdgePolicy, PolicyPreview, PolicyReview } from "./api";
import { reasonLabel } from "./reasons";

/**
 * Чистые функции для вкладки «Аналитика» (WP3).
 *
 * Содержат отображение «до → после», подготовку отзывов для preview и
 * утверждение политики. Держим их отдельно от React, чтобы покрывать
 * vitest'ом без jsdom (инфраструктуры DOM-тестов в проекте нет).
 */

/** `1.25` → `"×1.25"`. */
export function formatMultiplier(value: number): string {
  if (!Number.isFinite(value)) return "×1";
  const rounded = Math.round(value * 100) / 100;
  return `×${rounded}`;
}

/** `1.0 → 1.25` → `"×1 → ×1.25"`. */
export function formatDelta(before: number, after: number): string {
  return `${formatMultiplier(before)} → ${formatMultiplier(after)}`;
}

export type PolicyChange = "up" | "down" | "same";

/** Направление изменения для подсветки роста/снижения. */
export function changeDirection(before: number, after: number): PolicyChange {
  if (after > before + 1e-9) return "up";
  if (after < before - 1e-9) return "down";
  return "same";
}

/** `{"wrong_street": 2}` → `"Не та улица / объезд ×2"`. */
export function summarizeReasons(reasons: Record<string, number> | null | undefined): string {
  const entries = Object.entries(reasons ?? {});
  if (!entries.length) return "—";
  return entries.map(([code, count]) => `${reasonLabel(code)} ×${count}`).join(", ");
}

export function policyEdgeCount(policy: EdgePolicy | null | undefined): number {
  return Object.keys(policy?.edges ?? {}).length;
}

export function isApproved(policy: EdgePolicy | null | undefined): boolean {
  return policy?.status === "approved";
}

/** Утверждённая копия политики: `candidate` → `approved`. */
export function approvePolicy(policy: EdgePolicy): EdgePolicy {
  return { ...policy, status: "approved" };
}

/** Применять можно только непустой preview (TZ §3.2 п.5). */
export function previewCanApply(preview: PolicyPreview | null | undefined): boolean {
  return Boolean(preview && Array.isArray(preview.edges) && preview.edges.length > 0);
}

interface DeviationEdges {
  planned?: string;
  actual?: string;
}

const PLACEHOLDER_EDGE = "—";

/**
 * Разобрать рёбра отклонения.
 *
 * Демо-аналитика кладёт фактический объезд в `edge_id`, а плановое ребро в
 * `planned_edge_id`. GPS-производные отклонения — пропуск планового участка,
 * поэтому `edge_id` и есть плановое ребро. Явный `actual_edge_id` главнее.
 * Плейсхолдер `—` ребром не считается.
 */
function deviationEdges(deviation: Deviation): DeviationEdges {
  const planned = deviation.planned_edge_id ?? deviation.edge_id;
  const candidate = deviation.actual_edge_id;
  let actual = candidate && candidate !== PLACEHOLDER_EDGE ? candidate : undefined;
  if (
    !actual &&
    deviation.planned_edge_id &&
    deviation.edge_id &&
    deviation.edge_id !== deviation.planned_edge_id &&
    deviation.edge_id !== PLACEHOLDER_EDGE
  ) {
    actual = deviation.edge_id;
  }
  return { planned, actual };
}

/**
 * Сохранённые отклонения → отзывы для `POST /api/analytics/policy/preview`.
 *
 * Объезд (плановое ребро ≠ фактическому) → `deviation`, иначе `missing_pass`.
 * Отклонения без ребра пропускаем: они не могут обучить политику.
 */
export function deviationsToReviews(deviations: Deviation[]): PolicyReview[] {
  const reviews: PolicyReview[] = [];
  for (const deviation of deviations) {
    const { planned, actual } = deviationEdges(deviation);
    if (!planned || planned === PLACEHOLDER_EDGE) continue;
    const detour = Boolean(actual && actual !== planned);
    reviews.push({
      event_type: detour ? "deviation" : "missing_pass",
      edge_id: planned,
      planned_edge_id: planned,
      actual_edge_id: detour ? actual : undefined,
      reason: deviation.reason,
      vehicle_id: deviation.vehicle,
      comment: deviation.comment,
      planned_street: deviation.planned_street,
      actual_street: detour ? deviation.street : undefined,
    });
  }
  return reviews;
}

/** Отзывы примера → сохранённые отклонения для текущей смены. */
export function reviewsToDeviations(reviews: PolicyReview[], startTime = 0): Deviation[] {
  return reviews.map((review, index) => {
    const planned = review.planned_edge_id ?? review.edge_id ?? PLACEHOLDER_EDGE;
    const actual = review.actual_edge_id;
    return {
      id: `EX-${String(index + 1).padStart(3, "0")}`,
      edge_id: actual ?? planned,
      street: review.actual_street ?? review.planned_street ?? planned,
      vehicle: review.vehicle_id,
      planned_street: review.planned_street,
      planned_edge_id: planned,
      actual_edge_id: actual,
      geometry: [],
      reason: review.reason ?? "other",
      time_s: startTime,
      comment: review.comment,
      status: "saved" as const,
    };
  });
}

/**
 * Примеры содержат синтетические ребра (101>102) без геометрии, поэтому
 * невидимы на карте. Подставить геометрию реального участка текущего плана:
 * сначала по edge_id, потом по улице, потом по классу машины (С-* → самосвал,
 * П-* → плуг). Без плана геометрия остаётся пустой.
 */
const normalizeStreet = (value: string | undefined): string =>
  (value ?? "").trim().toLowerCase().replace(/\s+/g, " ");

/**
 * Совпадение по улице с учётом границ слов: пример хранит короткое имя
 * («Морская»), а план — полное OSM-имя («Морская улица»). Простой includes
 * дал бы ложное совпадение «Морская» ⊂ «Приморская улица».
 */
const streetMatches = (segmentStreet: string | undefined, planned: string | undefined): boolean => {
  const street = normalizeStreet(segmentStreet);
  const target = normalizeStreet(planned);
  if (!street || !target) return false;
  return (
    street === target ||
    street.startsWith(`${target} `) ||
    street.endsWith(` ${target}`) ||
    street.includes(` ${target} `)
  );
};

export function attachPlanGeometry(deviations: Deviation[], vehicles: Vehicle[]): Deviation[] {
  const work = vehicles.flatMap((vehicle) =>
    vehicle.timeline
      .filter((segment) => segment.kind === "work" && segment.geometry.length >= 2)
      .map((segment) => ({ vehicle, segment })),
  );
  if (!work.length) return deviations;

  const classOf = (id: string | undefined): string | null => {
    const prefix = (id ?? "").trim().charAt(0);
    if (prefix === "С") return "truck";
    if (prefix === "П") return "plow";
    return null;
  };

  return deviations.map((deviation) => {
    if (deviation.geometry.length >= 2) return deviation;
    const vehicleClass = classOf(deviation.vehicle);
    const match =
      work.find(({ segment }) => segment.edge_id && segment.edge_id === deviation.actual_edge_id) ??
      work.find(({ segment }) => segment.edge_id && segment.edge_id === deviation.planned_edge_id) ??
      work.find(({ segment }) => streetMatches(segment.street, deviation.planned_street)) ??
      (vehicleClass ? work.find(({ vehicle }) => vehicle.class === vehicleClass) : undefined) ??
      work[0];
    if (!match) return deviation;
    return {
      ...deviation,
      geometry: match.segment.geometry,
      edge_id: match.segment.edge_id ?? deviation.edge_id,
    };
  });
}
