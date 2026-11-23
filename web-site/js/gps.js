/* Снегоплан — импорт и валидация GPS (CSV/JSON). Чистые функции, без DOM. */
window.SP = window.SP || {};
(function (SP) {
  "use strict";

  /* Разбор CSV с учётом кавычек. */
  SP.parseCSV = function (text) {
    var rows = [], row = [], cur = "", inQ = false;
    text = String(text).replace(/^﻿/, "");
    for (var i = 0; i < text.length; i++) {
      var c = text[i];
      if (inQ) {
        if (c === '"') {
          if (text[i + 1] === '"') { cur += '"'; i++; }
          else inQ = false;
        } else cur += c;
      } else if (c === '"') inQ = true;
      else if (c === "," || c === ";") { row.push(cur); cur = ""; }
      else if (c === "\n" || c === "\r") {
        if (c === "\r" && text[i + 1] === "\n") i++;
        row.push(cur); cur = "";
        if (row.length > 1 || row[0] !== "") rows.push(row);
        row = [];
      } else cur += c;
    }
    if (cur !== "" || row.length) { row.push(cur); rows.push(row); }
    return rows;
  };

  /* Нормализация одной записи в {vehicle, t, lat, lon, raw}. */
  function normalize(rec, shiftDateStr) {
    if (!rec || typeof rec !== "object") return { err: "запись не объект" };
    var keys = {};
    Object.keys(rec).forEach(function (k) { keys[k.toLowerCase().trim()] = rec[k]; });
    function pick() {
      for (var i = 0; i < arguments.length; i++) {
        var k = arguments[i];
        if (keys[k] !== undefined && keys[k] !== null && keys[k] !== "") return keys[k];
      }
      return undefined;
    }
    var vehicle = pick("vehicle", "vehicle_id", "id", "car", "car_id", "tracker", "tracker_id", "machine", "машина");
    var t = SP.parseTrackTime(pick("time", "t", "ts", "datetime", "dt", "время"), shiftDateStr);
    var lat = Number(pick("lat", "latitude", "широта"));
    var lon = Number(pick("lon", "lng", "longitude", "долгота"));
    if (vehicle === undefined) return { err: "нет поля машины (id/vehicle/tracker)" };
    if (t === null) return { err: "не разобрано время: " + String(pick("time", "t", "ts", "datetime")) };
    if (!SP.validCoord(lat, lon)) return { err: "некорректные координаты" };
    return { pt: { vehicle: String(vehicle), t: t, lat: lat, lon: lon, raw: rec } };
  }

  /* Импорт: text + format ("csv"|"json"|"auto") + дата смены.
     Возвращает {points, diag:{accepted, rejected, conflicts, byVehicle, errors[]}}.
     При ошибке разбора бросает Error (вызывающий код сохраняет текущий набор). */
  SP.importGps = function (text, format, shiftDateStr) {
    var diag = { accepted: 0, rejected: 0, conflicts: 0, byVehicle: {}, errors: [] };
    var points = [];
    var recs = [];

    if (format === "auto") format = /^\s*[[{]/.test(text) ? "json" : "csv";

    if (format === "json") {
      var data = JSON.parse(text); // ошибка -> исключение, текущий набор сохраняется
      if (Array.isArray(data)) recs = data;
      else if (data && Array.isArray(data.points)) recs = data.points;
      else if (data && Array.isArray(data.tracks)) {
        data.tracks.forEach(function (tr) {
          var vid = tr.vehicle || tr.id || tr.vehicle_id;
          (tr.points || []).forEach(function (p) {
            recs.push(Object.assign({}, p, { vehicle: p.vehicle || vid }));
          });
        });
      } else {
        throw new Error("JSON: ожидается массив точек, {points:[…]} или {tracks:[…]}");
      }
    } else {
      var rows = SP.parseCSV(text);
      if (!rows.length) throw new Error("CSV: пустой файл");
      var head = rows[0].map(function (h) { return String(h).toLowerCase().trim(); });
      var idx = {};
      head.forEach(function (h, i) { idx[h] = i; });
      function col(row, names) {
        for (var i = 0; i < names.length; i++) {
          var k = names[i];
          if (idx[k] !== undefined && row[idx[k]] !== undefined && row[idx[k]] !== "") return row[idx[k]];
        }
        return undefined;
      }
      for (var r = 1; r < rows.length; r++) {
        var row = rows[r];
        recs.push({
          vehicle: col(row, ["vehicle", "vehicle_id", "id", "car", "car_id", "tracker", "tracker_id", "machine", "машина"]),
          time: col(row, ["time", "t", "ts", "datetime", "dt", "время"]),
          lat: col(row, ["lat", "latitude", "широта"]),
          lon: col(row, ["lon", "lng", "longitude", "долгота"])
        });
      }
    }

    var seen = {};
    recs.forEach(function (rec, i) {
      var res = normalize(rec, shiftDateStr);
      if (res.err) {
        diag.rejected++;
        if (diag.errors.length < 20) diag.errors.push("строка " + (i + 1) + ": " + res.err);
        return;
      }
      var p = res.pt;
      var key = p.vehicle + "|" + Math.round(p.t * 10);
      if (seen[key] !== undefined) { // конфликтующая/повторная точка
        var prev = points[seen[key]];
        if (Math.abs(prev.lat - p.lat) > 1e-7 || Math.abs(prev.lon - p.lon) > 1e-7) diag.conflicts++;
        else { diag.rejected++; return; }
      }
      seen[key] = points.length;
      points.push(p);
      diag.accepted++;
      diag.byVehicle[p.vehicle] = (diag.byVehicle[p.vehicle] || 0) + 1;
    });

    points.sort(function (a, b) { return a.t - b.t || (a.vehicle < b.vehicle ? -1 : 1); });
    return { points: points, diag: diag };
  };

  /* Разбиение хронологического ряда точек на непрерывные куски трека.
     Кусок обрывается, если между соседними точками:
       - временной разрыв больше maxGapS (GPS молчал), или
       - скачок физически неправдоподобен: расстояние больше, чем
         maxSpeedMps * dt + tolM (машина не телепортируется).
     Точки не переставляются и не выбрасываются. Возвращает массив кусков
     (массивов точек в исходном порядке). Чистая функция, без DOM. */
  SP.splitTrack = function (pts, opts) {
    opts = opts || {};
    var maxGapS = opts.maxGapS !== undefined ? opts.maxGapS : 180;
    var maxSpeedMps = opts.maxSpeedMps !== undefined ? opts.maxSpeedMps : 22;
    var tolM = opts.tolM !== undefined ? opts.tolM : 120;
    function distM(a, b) {
      var kx = 111320 * Math.cos((a.lat + b.lat) * 0.5 * Math.PI / 180);
      var dx = (a.lon - b.lon) * kx, dy = (a.lat - b.lat) * 110540;
      return Math.sqrt(dx * dx + dy * dy);
    }
    var chunks = [], cur = [];
    (pts || []).forEach(function (p) {
      var prev = cur[cur.length - 1];
      if (prev) {
        var dt = p.t - prev.t;
        if (dt > maxGapS || distM(prev, p) > maxSpeedMps * Math.max(dt, 1) + tolM) {
          chunks.push(cur);
          cur = [];
        }
      }
      cur.push(p);
    });
    if (cur.length) chunks.push(cur);
    return chunks;
  };
})(window.SP);
