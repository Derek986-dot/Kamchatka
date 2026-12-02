import type { FeatureCollection, LineString } from "geojson";
import {
  classLabel,
  fmtDateTime,
  fmtDuration,
  fmtShiftDateTime,
  fmtShiftTick,
  fmtShiftWindow,
  kindColor,
  KIND_LABEL,
  passesCount,
  planStats,
  workStreets,
  type SegmentKind,
  type Vehicle,
} from "./demo";

function escapeCsv(value: string | number): string {
  const text = String(value);
  return /[;"\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

function engineLabel(meta: Record<string, unknown> | null): string {
  return typeof meta?.engine === "string" ? meta.engine : "—";
}

/** Same event, different names for loaders (cycle) and trucks (stop). */
function operationLabel(vehicle: Vehicle, kind: SegmentKind): string {
  if (kind === "load") {
    return vehicle.class === "loader" ? "погрузка (цикл)" : "заезд под погрузку";
  }
  if (kind === "dump") return "вывоз";
  return KIND_LABEL[kind] ?? kind;
}

export function planToCsv(
  vehicles: Vehicle[],
  shiftStart: string | null,
  meta: Record<string, unknown> | null = null,
): string {
  const header = [
    "Машина",
    "Класс",
    "Операция",
    "Начало",
    "Конец",
    "Минут",
    "Улица",
    "Проход",
  ];
  const rows: string[][] = [];
  for (const vehicle of vehicles) {
    for (const segment of vehicle.timeline) {
      rows.push([
        vehicle.id,
        classLabel(vehicle.class),
        operationLabel(vehicle, segment.kind),
        fmtShiftDateTime(shiftStart, segment.start_s),
        fmtShiftDateTime(shiftStart, segment.end_s),
        String(Math.max(0, Math.round((segment.end_s - segment.start_s) / 60))),
        segment.street ?? "",
        segment.pass != null ? String(Number(segment.pass) + 1) : "",
      ]);
    }
  }
  const stats = planStats(vehicles);
  const totals: string[][] = [
    [],
    ["ИТОГО по смене"],
    ["Машин", String(stats.vehicles)],
    ["Уборка, мин", String(Math.round(stats.workS / 60))],
    ["Пробег, км", stats.totalKm.toFixed(1)],
    ["Погрузки (циклы погрузчиков)", String(stats.loaderLoads || stats.loads)],
    ["Заезды самосвалов под погрузку", String(stats.truckLoads)],
    ["Вывозов (рейсов)", String(stats.dumps)],
    ["Проходов", String(passesCount(vehicles))],
    ["Движок", engineLabel(meta)],
  ];
  return (
    "\uFEFF" +
    [header, ...rows, ...totals].map((row) => row.map(escapeCsv).join(";")).join("\r\n") +
    "\r\n"
  );
}

export function planToGeoJson(
  vehicles: Vehicle[],
  shiftStart: string | null,
): FeatureCollection<LineString> {
  const features: FeatureCollection<LineString>["features"] = [];
  for (const vehicle of vehicles) {
    for (const segment of vehicle.timeline) {
      if (segment.geometry.length < 2) continue;
      features.push({
        type: "Feature",
        properties: {
          vehicle: vehicle.id,
          class: vehicle.class,
          class_label: classLabel(vehicle.class),
          kind: segment.kind,
          kind_label: KIND_LABEL[segment.kind] ?? segment.kind,
          color: segment.kind === "work" ? kindColor("work") : vehicle.color,
          start_s: segment.start_s,
          end_s: segment.end_s,
          start: fmtShiftDateTime(shiftStart, segment.start_s),
          end: fmtShiftDateTime(shiftStart, segment.end_s),
          street: segment.street ?? null,
          pass: segment.pass != null ? Number(segment.pass) + 1 : null,
        },
        geometry: {
          type: "LineString",
          coordinates: segment.geometry,
        },
      });
    }
  }
  return { type: "FeatureCollection", features };
}

function slug(value: string): string {
  return value
    .toLowerCase()
    .replace(/[^a-zа-я0-9]+/gi, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 40);
}

export function planFileName(
  contractor: string | null,
  shiftStart: string | null,
  extension: string,
): string {
  const date = shiftStart ? new Date(shiftStart) : new Date();
  const valid = Number.isNaN(date.getTime()) ? new Date() : date;
  const stamp = [
    valid.getFullYear(),
    String(valid.getMonth() + 1).padStart(2, "0"),
    String(valid.getDate()).padStart(2, "0"),
    String(valid.getHours()).padStart(2, "0"),
    String(valid.getMinutes()).padStart(2, "0"),
  ].join("");
  return `snegoplan-${slug(contractor ?? "smena")}-${stamp}.${extension}`;
}

export function downloadText(filename: string, text: string, mime: string): void {
  const blob = new Blob([text], { type: mime });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.style.display = "none";
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  window.setTimeout(() => URL.revokeObjectURL(url), 2000);
}

function escapeHtml(value: string | number): string {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/** Printable driver route sheet: one block per vehicle with streets and operations. */
export interface RouteSheetOptions {
  dumpName?: string | null;
  depotName?: string | null;
}

export function routeSheetHtml(
  vehicles: Vehicle[],
  shiftStart: string | null,
  contractor: string | null,
  meta: Record<string, unknown> | null,
  options: RouteSheetOptions = {},
): string {
  const stats = planStats(vehicles);
  const snow = Number(meta?.snow_cm);
  const passes = passesCount(vehicles) || Number(meta?.passes);
  const body = vehicles
    .map((vehicle) => {
      const own = planStats([vehicle]);
      const totalMinutes =
        Math.round(own.workS / 60) +
        Math.round(own.travelS / 60) +
        Math.round(own.waitS / 60) +
        Math.round(own.loadS / 60) +
        Math.round(own.dumpS / 60);
      const total = totalMinutes * 60;
      const streets = workStreets(vehicle);
      const rows: string[] = [];
      for (const row of streets) {
        rows.push(
          `<tr><td>${escapeHtml(row.street)}</td><td>${escapeHtml(
            `${fmtShiftTick(shiftStart, row.start_s)}–${fmtShiftTick(shiftStart, row.end_s)}`,
          )}</td><td>${row.passes}</td></tr>`,
        );
      }
      if (vehicle.class !== "plow") {
        // Loaders and trucks need addresses and times, not only totals.
        for (const segment of vehicle.timeline) {
          if (segment.kind !== "load" && segment.kind !== "dump") continue;
          const label =
            segment.kind === "load"
              ? `Погрузка · ${segment.street ?? "у бровки"}`
              : `Вывоз · ${options.dumpName ?? "снегополигон"}`;
          rows.push(
            `<tr><td>${escapeHtml(label)}</td><td>${escapeHtml(
              `${fmtShiftTick(shiftStart, segment.start_s)}–${fmtShiftTick(shiftStart, segment.end_s)}`,
            )}</td><td></td></tr>`,
          );
        }
      }
      const ops: Array<[string, string]> = [];
      if (own.workS > 0) ops.push(["Уборка", fmtDuration(own.workS)]);
      if (own.travelS > 0) ops.push(["Перегоны", fmtDuration(own.travelS)]);
      if (own.loadS > 0) {
        ops.push([
          vehicle.class === "loader" ? "Погрузки (циклы)" : "Заезды под погрузку",
          `${own.loads} · ${fmtDuration(own.loadS)}`,
        ]);
      }
      if (own.dumpS > 0) ops.push(["Вывоз (рейсы)", `${own.dumps} · ${fmtDuration(own.dumpS)}`]);
      if (own.waitS > 0) ops.push(["Ожидание", fmtDuration(own.waitS)]);
      for (const [label, value] of ops) {
        rows.push(`<tr class="op"><td>${escapeHtml(label)}</td><td colspan="2">${escapeHtml(value)}</td></tr>`);
      }
      return `<section class="vehicle">
        <h2>${escapeHtml(vehicle.id)} · ${escapeHtml(classLabel(vehicle.class))} · занято ${escapeHtml(fmtDuration(total))}</h2>
        <table><thead><tr><th>Улица / операция</th><th>Время / длительность</th><th>Проходов</th></tr></thead>
        <tbody>${rows.join("")}</tbody></table>
      </section>`;
    })
    .join("");

  return `<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<title>Маршрутный лист — ${escapeHtml(contractor ?? "смена")}</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; padding: 18mm 14mm; font: 12px/1.4 "Segoe UI", Arial, sans-serif; color: #111; }
  h1 { margin: 0 0 4px; font-size: 20px; }
  .meta { margin: 0 0 14px; color: #444; }
  .meta b { color: #111; }
  .toolbar { position: sticky; top: 0; display: flex; gap: 8px; margin: 0 0 12px; padding: 6px 0; background: #fff; }
  .toolbar button { padding: 6px 14px; font: inherit; cursor: pointer; border: 1px solid #999; border-radius: 6px; background: #ffcc00; }
  section.vehicle { break-inside: avoid; margin: 0 0 12px; }
  section.vehicle h2 { margin: 0 0 4px; font-size: 13px; }
  table { width: 100%; border-collapse: collapse; }
  th, td { border: 1px solid #bbb; padding: 3px 6px; text-align: left; vertical-align: top; }
  th { background: #f0efeb; font-size: 11px; }
  tr.op td { color: #555; font-style: italic; }
  .sign { margin-top: 18px; padding-top: 10px; border-top: 1px dashed #999; font-size: 12px; }
  @page { size: A4; margin: 12mm; }
  @media print { .toolbar { display: none; } body { padding: 0; } }
</style></head>
<body>
  <div class="toolbar">
    <button type="button" onclick="window.print()">Печать</button>
    <button type="button" onclick="window.close()">Закрыть</button>
  </div>
  <h1>Маршрутный лист смены</h1>
  <p class="meta">
    Подрядчик: <b>${escapeHtml(contractor ?? "—")}</b> ·
    Смена: <b>${escapeHtml(fmtDateTime(shiftStart))}</b> → <b>${escapeHtml(fmtShiftWindow(shiftStart, stats.shiftEndS))}</b><br>
    Машин: ${stats.vehicles} · Снег: ${Number.isFinite(snow) ? `${snow} см` : "—"} · Проходов: ${Number.isFinite(passes) ? passes : "—"} ·
    Уборка Σ: ${escapeHtml(fmtDuration(stats.workS))} · Пробег Σ: ${stats.totalKm.toFixed(1)} км ·
    Движок: ${escapeHtml(engineLabel(meta))}
  </p>
  ${body}
  <div class="sign">
    Диспетчер: ____________________ &nbsp;&nbsp;&nbsp; Водитель: ____________________
  </div>
</body></html>`;
}

export function printHtml(html: string): void {
  const frame = document.createElement("iframe");
  frame.setAttribute("aria-hidden", "true");
  frame.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0;";
  document.body.appendChild(frame);
  const doc = frame.contentWindow?.document;
  if (!doc) {
    frame.remove();
    return;
  }
  doc.open();
  doc.write(html);
  doc.close();
  window.setTimeout(() => {
    frame.contentWindow?.focus();
    frame.contentWindow?.print();
    window.setTimeout(() => frame.remove(), 1500);
  }, 250);
}

/** Open the driver sheet in a new tab: preview first, print from there. */
export function openRouteSheet(html: string): boolean {
  const blob = new Blob([html], { type: "text/html;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const win = window.open(url, "_blank");
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
  if (!win) {
    printHtml(html);
    return false;
  }
  return true;
}

export function protocolToCsv(
  deviations: Array<{
    vehicle?: string;
    street: string;
    time_s: number;
    reason: string;
    comment?: string;
  }>,
  shiftStart: string | null,
): string {
  const header = ["Машина", "Улица", "Время", "Причина (код)", "Комментарий"];
  const rows = deviations.map((item) => [
    item.vehicle ?? "",
    item.street,
    fmtShiftDateTime(shiftStart, item.time_s),
    item.reason,
    item.comment ?? "",
  ]);
  return (
    "\uFEFF" +
    [header, ...rows].map((row) => row.map(escapeCsv).join(";")).join("\r\n") +
    "\r\n"
  );
}
