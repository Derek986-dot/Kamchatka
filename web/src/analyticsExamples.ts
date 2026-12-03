import type { PolicyReview } from "./api";

/**
 * Готовые примеры для вкладки «Аналитика».
 *
 * Каждая карточка — набор отзывов оператора, который можно загрузить в
 * смену и прогнать через `POST /api/analytics/policy/preview`. Третий
 * пример — «самосвал поехал по другой дороге» (TZ §2.10): он же попадает
 * в `examples` preview с `kind = "truck_detour"`.
 */
export interface AnalyticsExample {
  id: string;
  title: string;
  description: string;
  reviews: PolicyReview[];
}

export const ANALYTICS_EXAMPLES: AnalyticsExample[] = [
  {
    id: "truck-detour",
    title: "Самосвал С-01 поехал по Объездной вместо Ленинской",
    description:
      "Объезд закрытого участка: по плану 101>102, фактически 101>103. Причина «не та улица / объезд» повышает стоимость проезда по плановому ребру.",
    reviews: [
      {
        shift_id: "example-truck",
        event_type: "deviation",
        edge_id: "101>102",
        planned_edge_id: "101>102",
        actual_edge_id: "101>103",
        reason: "wrong_street",
        vehicle_id: "С-01",
        planned_street: "Ленинская",
        actual_street: "Объездная",
        comment: "Объехал перекрытие по Объездной",
      },
    ],
  },
  {
    id: "plow-traffic",
    title: "Плуг пропустил улицу из-за пробки",
    description:
      "Пропущенный проход way:W12: причина «пробки / объезд» умеренно повышает стоимость проезда и срочность участка.",
    reviews: [
      {
        shift_id: "example-plow",
        event_type: "missing_pass",
        edge_id: "way:W12",
        planned_edge_id: "way:W12",
        reason: "traffic",
        vehicle_id: "П-03",
        planned_street: "Морская",
        comment: "Застрял в пробке на подъезде",
      },
    ],
  },
  {
    id: "street-closure",
    title: "Улица закрыта на ремонт",
    description:
      "Пропущенный проход way:W15: причина «перекрытие / ДТП» отключает уборку ребра и повышает стоимость проезда.",
    reviews: [
      {
        shift_id: "example-closure",
        event_type: "missing_pass",
        edge_id: "way:W15",
        planned_edge_id: "way:W15",
        reason: "closure",
        vehicle_id: "П-05",
        planned_street: "Советская",
        comment: "Перекрыто из-за ДТП",
      },
    ],
  },
];

/** Найти пример по идентификатору (для тестов и кнопок). */
export function findExample(id: string): AnalyticsExample | undefined {
  return ANALYTICS_EXAMPLES.find((example) => example.id === id);
}
