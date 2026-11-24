import { describe, expect, it } from "vitest";
import {
  deriveGpsDeviations,
  fmtShiftTick,
  fmtShiftWindow,
  gpsCoverage,
  parseGps,
  passesCount,
  planStats,
  plural,
  workStreets,
  type Vehicle,
} from "./demo";
import { draftSignature, paramsSignature } from "./params";
import { planToCsv, planToGeoJson, routeSheetHtml } from "./export";

function vehicle(id: string, timeline: Vehicle["timeline"]): Vehicle {
  return { id, class: "plow", color: "#000", timeline };
}

const sample: Vehicle[] = [
  vehicle("П-01", [
    { kind: "travel", start_s: 0, end_s: 600, geometry: [[158.6, 53], [158.61, 53]] },
    { kind: "work", start_s: 600, end_s: 1800, street: "ул. Ленинская", pass: 1, geometry: [[158.61, 53], [158.62, 53]] },
    { kind: "work", start_s: 1800, end_s: 2400, street: "ул. Ленинская", pass: 2, geometry: [[158.62, 53], [158.63, 53]] },
    { kind: "load", start_s: 2400, end_s: 3000, street: "ул. Ленинская", geometry: [[158.63, 53], [158.63, 53]] },
    { kind: "dump", start_s: 3000, end_s: 3600, geometry: [[158.63, 53], [158.65, 53]] },
    { kind: "work", start_s: 3600, end_s: 4200, street: "ул. Советская", pass: 1, geometry: [[158.65, 53], [158.66, 53]] },
  ]),
];

describe("shift statistics", () => {
  it("counts work, loads, dumps and duration", () => {
    const stats = planStats(sample);
    expect(stats.vehicles).toBe(1);
    expect(stats.shiftEndS).toBe(4200);
    expect(stats.workS).toBe(2400);
    expect(stats.travelS).toBe(600);
    expect(stats.loads).toBe(1);
    expect(stats.dumps).toBe(1);
    expect(stats.workKm).toBeGreaterThan(1.5);
    expect(stats.totalKm).toBeGreaterThan(stats.workKm);
  });

  it("groups streets with passes and minutes", () => {
    const rows = workStreets(sample[0]);
    expect(rows.map((row) => row.street)).toEqual(["ул. Ленинская", "ул. Советская"]);
    expect(rows[0].passes).toBe(2);
    expect(rows[0].minutes).toBeCloseTo(30, 5);
  });
});

describe("GPS coverage", () => {
  it("marks planned work segments covered by nearby fixes", () => {
    const gps = [
      { vehicle: "П-01", t: 0, lon: 158.615, lat: 53 },
      { vehicle: "П-01", t: 10, lon: 158.655, lat: 53 },
    ];
    const coverage = gpsCoverage(sample, gps);
    expect(coverage.planned).toBe(3);
    expect(coverage.covered).toBe(2);
    expect(coverage.percent).toBe(67);
  });

  it("returns zero when fixes are far away", () => {
    const coverage = gpsCoverage(sample, [{ vehicle: "X", t: 0, lon: 160, lat: 54 }]);
    expect(coverage.covered).toBe(0);
    expect(coverage.percent).toBe(0);
  });
});

describe("GPS import", () => {
  it("parses CSV with time offsets", () => {
    const csv = [
      "tracker_id,timestamp,lat,lon",
      "TRK-100,2026-11-23T08:00:00+12:00,53.0000,158.6000",
      "TRK-100,2026-11-23T08:00:30+12:00,53.0002,158.6010",
    ].join("\n");
    const parsed = parseGps(csv);
    expect(parsed.points).toHaveLength(2);
    expect(parsed.points[0].vehicle).toBe("TRK-100");
    expect(parsed.points[0].t).toBe(0);
    expect(parsed.points[1].t).toBe(30);
  });

  it("parses JSON points and skips invalid rows", () => {
    const parsed = parseGps(
      JSON.stringify([
        { vehicle: "П-01", t: 5, lon: 158.6, lat: 53 },
        { vehicle: "bad", lon: "nope", lat: 53 },
      ]),
    );
    expect(parsed.points).toHaveLength(1);
    expect(parsed.skipped).toBe(1);
  });
});

describe("exports", () => {
  it("writes a CSV with absolute time and street", () => {
    const csv = planToCsv(sample, "2026-11-24T08:00");
    expect(csv.startsWith("\uFEFF")).toBe(true);
    expect(csv).toContain("Машина;Класс;Операция");
    expect(csv).toContain("24.11.2026 08:10;24.11.2026 08:30");
    expect(csv).toContain("ИТОГО по смене");
    expect(csv).toContain("Погрузки (циклы погрузчиков)");
  });

  it("writes one GeoJSON line per segment with geometry", () => {
    const collection = planToGeoJson(sample, "2026-11-24T08:00");
    const total = sample[0].timeline.length;
    expect(collection.features).toHaveLength(total);
    expect(collection.features[0].geometry.type).toBe("LineString");
    expect(collection.features[0].properties?.start).toBe("24.11.2026 08:00");
  });
});

describe("planner signatures", () => {
  it("treats numeric and textual bbox the same", () => {
    const fromNumbers = paramsSignature({
      contractorId: "mup",
      bbox: [158.6, 53, 158.72, 53.06],
      snow: 8,
      engine: "swgi",
      shiftStart: "2026-11-24T08:00",
    });
    const fromStrings = draftSignature(
      "mup",
      ["158.600", "53.000", "158.72", "53.060"],
      8,
      "swgi",
      "2026-11-24T08:00",
    );
    expect(fromStrings).toBe(fromNumbers);
  });

  it("changes when snow or time changes", () => {
    const base = draftSignature("mup", ["158.6", "53", "158.72", "53.06"], 8, "swgi", "2026-11-24T08:00");
    const moreSnow = draftSignature("mup", ["158.6", "53", "158.72", "53.06"], 20, "swgi", "2026-11-24T08:00");
    const laterShift = draftSignature("mup", ["158.6", "53", "158.72", "53.06"], 8, "swgi", "2026-11-24T20:00");
    expect(base).not.toBe(moreSnow);
    expect(base).not.toBe(laterShift);
  });
});

describe("night shift and plurals", () => {
  it("marks the next calendar day on the timeline", () => {
    expect(fmtShiftTick("2026-11-24T20:00", 7 * 3600 + 21 * 60)).toBe("03:21 +1д");
    expect(fmtShiftWindow("2026-11-24T20:00", 7 * 3600 + 21 * 60)).toContain("25.11.2026 03:21");
    expect(fmtShiftWindow("2026-11-24T08:00", 3 * 3600)).toBe("11:00");
  });

  it("declines Russian nouns", () => {
    const forms: [string, string, string] = ["отклонение", "отклонения", "отклонений"];
    expect(plural(1, forms)).toBe("отклонение");
    expect(plural(3, forms)).toBe("отклонения");
    expect(plural(5, forms)).toBe("отклонений");
    expect(plural(21, forms)).toBe("отклонение");
    expect(plural(12, forms)).toBe("отклонений");
  });
});

describe("round 3: passes, load cycles and printable sheet", () => {
  it("counts 0-based passes consistently", () => {
    const plow = vehicle("П-09", [
      { kind: "work", start_s: 0, end_s: 60, street: "ул. Тестовая", pass: 0, geometry: [[158.6, 53], [158.61, 53]] },
      { kind: "work", start_s: 60, end_s: 120, street: "ул. Тестовая", pass: 1, geometry: [[158.61, 53], [158.62, 53]] },
      { kind: "work", start_s: 120, end_s: 180, street: "ул. Тестовая", pass: 2, geometry: [[158.62, 53], [158.63, 53]] },
    ]);
    expect(workStreets(plow)[0].passes).toBe(3);
    expect(passesCount([plow])).toBe(3);
  });

  it("separates loader cycles from truck load stops", () => {
    const loader = { ...vehicle("Погр-9", []), class: "loader" };
    loader.timeline = [{ kind: "load", start_s: 0, end_s: 60, geometry: [[158.6, 53], [158.6, 53]] }];
    const truck = { ...vehicle("С-9", []), class: "truck" };
    truck.timeline = [
      { kind: "load", start_s: 0, end_s: 60, geometry: [[158.6, 53], [158.6, 53]] },
      { kind: "dump", start_s: 60, end_s: 120, geometry: [[158.6, 53], [158.62, 53]] },
    ];
    const stats = planStats([loader, truck]);
    expect(stats.loaderLoads).toBe(1);
    expect(stats.truckLoads).toBe(1);
    expect(stats.dumps).toBe(1);
  });

  it("renders a printable sheet with vehicles and streets", () => {
    const html = routeSheetHtml(sample, "2026-11-24T08:00", "МУП «Тест»", { snow_cm: 8, passes: 2 });
    expect(html).toContain("Маршрутный лист смены");
    expect(html).toContain("МУП «Тест»");
    expect(html).toContain("П-01");
    expect(html).toContain("ул. Ленинская");
    expect(html).toContain("08:10");
    expect(html).toContain("24.11.2026 08:00");
  });
});

describe("round 4: deviations from real GPS", () => {
  it("reports only planned streets without a nearby fix", () => {
    const gps = [
      { vehicle: "П-01", t: 0, lon: 158.615, lat: 53 },
      { vehicle: "П-01", t: 10, lon: 158.625, lat: 53 },
    ];
    const derived = deriveGpsDeviations(sample, gps);
    expect(derived.matched).toBe(true);
    expect(derived.deviations).toHaveLength(1);
    expect(derived.deviations[0].street).toBe("ул. Советская");
    expect(derived.deviations[0].vehicle).toBe("П-01");
    expect(derived.deviations[0].reason).toBe("missing_pass");
  });

  it("does not invent deviations when GPS is from another district", () => {
    const derived = deriveGpsDeviations(sample, [{ vehicle: "X", t: 0, lon: 160, lat: 54 }]);
    expect(derived.matched).toBe(false);
    expect(derived.deviations).toHaveLength(0);
  });
});

describe("round 5: printable stops for special vehicles", () => {
  it("prints loader and truck stops with place and time", () => {
    const loader: Vehicle = {
      id: "Погр-9",
      class: "loader",
      color: "#000",
      timeline: [
        { kind: "load", start_s: 0, end_s: 600, street: "ул. Погрузочная", geometry: [[158.6, 53], [158.6, 53]] },
      ],
    };
    const truck: Vehicle = {
      id: "С-9",
      class: "truck",
      color: "#000",
      timeline: [
        { kind: "load", start_s: 0, end_s: 300, street: "ул. Погрузочная", geometry: [[158.6, 53], [158.6, 53]] },
        { kind: "dump", start_s: 300, end_s: 600, geometry: [[158.6, 53], [158.62, 53]] },
      ],
    };
    const html = routeSheetHtml(
      [loader, truck],
      "2026-11-24T08:00",
      "МУП «Тест»",
      { snow_cm: 8 },
      { dumpName: "Снегополигон" },
    );
    expect(html).toContain("Погрузка · ул. Погрузочная");
    expect(html).toContain("Вывоз · Снегополигон");
    expect(html).toContain("08:00–08:10");
  });
});
