/**
 * Канонический список причин оператора.
 *
 * Единственный источник правды для SPA; зеркалит
 * `src/shiftplan/analytics/reasons.py`. Расхождение ловит
 * `tests/unit/test_reason_parity.py`. Старые коды читаются через
 * `normalizeReason`, запись всегда каноническая.
 */
export const CANONICAL_REASONS = [
  "wrong_street", // не та улица / объезд
  "traffic", // пробки / объезд
  "equipment_fault", // поломка техники
  "snow", // снегопад / видимость
  "closure", // перекрытие / ДТП
  "loading_queue", // очередь на погрузку
  "gps_gap", // пропуск GPS
  "dispatcher_change", // решение диспетчера
  "other", // другое
  "unknown", // внутренний fallback, не выбирается в UI
] as const;

export type ReasonCode = (typeof CANONICAL_REASONS)[number];

export const REASON_LABELS: Record<ReasonCode, string> = {
  wrong_street: "Не та улица / объезд",
  traffic: "Пробки / объезд",
  equipment_fault: "Поломка техники",
  snow: "Снегопад / видимость",
  closure: "Перекрытие / ДТП",
  loading_queue: "Очередь на погрузку",
  gps_gap: "Пропуск GPS",
  dispatcher_change: "Решение диспетчера",
  other: "Другое",
  unknown: "Не указано",
};

export const REASON_ALIASES: Record<string, ReasonCode> = {
  blocked: "closure",
  equipment: "equipment_fault",
  wrong_road: "wrong_street",
  weather: "snow",
  missing_pass: "other",
};

export interface ReasonChoice {
  code: string;
  label: string;
}

/** Варианты для select: `unknown` — внутренний fallback, его не предлагаем. */
export const REASONS: ReasonChoice[] = CANONICAL_REASONS.filter(
  (code) => code !== "unknown",
).map((code) => ({ code, label: REASON_LABELS[code] }));

/** Приводит код/алиас к каноническому; неизвестное → `unknown`. */
export function normalizeReason(value: unknown): ReasonCode {
  if (value == null) return "unknown";
  const code = String(value).trim().toLowerCase();
  if (!code) return "unknown";
  if ((CANONICAL_REASONS as readonly string[]).includes(code)) {
    return code as ReasonCode;
  }
  return REASON_ALIASES[code] ?? "unknown";
}

/** Человекочитаемая подпись причины (для протокола и списков). */
export function reasonLabel(value: unknown): string {
  return REASON_LABELS[normalizeReason(value)];
}
