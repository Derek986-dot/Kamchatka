import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  GeoJSONSource,
  LngLatBounds,
  Map,
  MapLayerMouseEvent,
  Marker,
  NavigationControl,
  setWorkerUrl,
  type StyleSpecification,
} from "maplibre-gl";
import maplibreWorkerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import {
  deviationFeatures,
  positionAt,
  routeFeatures,
  type Deviation,
  type LonLat,
  type Vehicle,
} from "../demo";
import { fetchGraphBbox, type GpsPoint, type LonLatBbox, type PlanDump, type PlanLoadPoint } from "../api";

// Vite must resolve the MapLibre worker bundle itself; the default URL points
// at the pre-bundled dep and 404s, which silently disables GeoJSON rendering.
setWorkerUrl(maplibreWorkerUrl);

const CITY_GRAPH = "graph_city_data.js";
// Подложка: локально — прокси бэкенда, на GitHub Pages — внешние тайлы OSM
// (задаётся через VITE_TILES_URL при сборке).
const TILE_URL = import.meta.env.VITE_TILES_URL || "/api/tiles/{z}/{x}/{y}.png";
const CITY_BOUNDS: [LonLat, LonLat] = [
  [158.4530, 52.8895],
  [158.8332, 53.1771],
];

const EMPTY_GRAPH = { type: "FeatureCollection" as const, features: [] };

function dumpFeatures(dump: PlanDump | null) {
  return {
    type: "FeatureCollection" as const,
    features: dump
      ? [{
          type: "Feature" as const,
          properties: { name: dump.name },
          geometry: { type: "Polygon" as const, coordinates: [dump.polygon] },
        }]
      : [],
  };
}

function loadPointFeatures(points: PlanLoadPoint[]) {
  return {
    type: "FeatureCollection" as const,
    features: points.map((point) => ({
      type: "Feature" as const,
      properties: { name: point.name },
      geometry: { type: "Point" as const, coordinates: [point.lon, point.lat] },
    })),
  };
}

function depotFeatures(depot: PlanLoadPoint | null) {
  return {
    type: "FeatureCollection" as const,
    features: depot
      ? [{
          type: "Feature" as const,
          properties: { name: depot.name },
          geometry: { type: "Point" as const, coordinates: [depot.lon, depot.lat] },
        }]
      : [],
  };
}

function gpsFeatures(points: GpsPoint[]) {
  const byVehicle = new globalThis.Map<string, GpsPoint[]>();
  for (const point of points) {
    const list = byVehicle.get(point.vehicle);
    if (list) list.push(point);
    else byVehicle.set(point.vehicle, [point]);
  }
  return {
    type: "FeatureCollection" as const,
    features: [...byVehicle.entries()].map(([vehicle, list]) => {
      const ordered = [...list].sort((a, b) => a.t - b.t);
      return {
        type: "Feature" as const,
        properties: { vehicle },
        geometry: {
          type: "LineString" as const,
          coordinates: ordered.map((point) => [point.lon, point.lat]),
        },
      };
    }),
  };
}

const BASE_STYLE: StyleSpecification = {
  version: 8,
  sources: {
    osm: {
      type: "raster",
      tiles: [TILE_URL],
      tileSize: 256,
      maxzoom: 19,
      attribution: "© OpenStreetMap contributors",
    },
  },
  layers: [
    {
      id: "bg",
      type: "background",
      paint: { "background-color": "#F1F0EC" },
    },
    {
      id: "osm",
      type: "raster",
      source: "osm",
      paint: { "raster-opacity": 0.95 },
    },
  ],
};

interface Props {
  mode: "planner" | "analytics";
  vehicles: Vehicle[];
  selectedVehicle: string | null;
  time: number;
  deviations: Deviation[];
  dump: PlanDump | null;
  depot: PlanLoadPoint | null;
  loadPoints: PlanLoadPoint[];
  gps: GpsPoint[];
  /** Район выбранного подрядчика: карта переезжает туда при смене подрядчика. */
  focusBbox?: Array<string | number> | null;
  onSelectVehicle: (id: string) => void;
  onSelectDeviation: (id: string) => void;
  children?: ReactNode;
}

export function MapView({
  mode,
  vehicles,
  selectedVehicle,
  time,
  deviations,
  dump,
  depot,
  loadPoints,
  gps,
  focusBbox,
  onSelectVehicle,
  onSelectDeviation,
  children,
}: Props) {
  const container = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<Map | null>(null);
  const markerRef = useRef<Marker | null>(null);
  // Отмена устаревших запросов графа (панорамирование = поток мегабайтных ответов).
  const graphAbort = useRef<AbortController | null>(null);
  const graphRequest = useRef(0);
  const [ready, setReady] = useState(false);
  const [showBase, setShowBase] = useState(true);
  const callbacks = useRef({ onSelectVehicle, onSelectDeviation });
  callbacks.current = { onSelectVehicle, onSelectDeviation };

  useEffect(() => {
    if (!container.current) return;
    const map = new Map({
      container: container.current,
      style: BASE_STYLE,
      center: [158.64, 53.02],
      zoom: 12.6,
    });
    mapRef.current = map;
    // Отладочный/e2e-хук: по нему browser-smoke считает отрисованные слои.
    // Нужен и в prod-сборке — backend раздаёт web/dist, и дымовой прогон
    // должен проверять именно то, что получает пользователь.
    (window as unknown as { __snegoplanMap?: Map }).__snegoplanMap = map;
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");

    let graphTimer: number | undefined;

    map.on("load", () => {
      // Real city graph from /api/maps (bbox subgraph, not the 50 MB source).
      map.addSource("base", { type: "geojson", data: EMPTY_GRAPH });
      map.addLayer({
        id: "base-line",
        type: "line",
        source: "base",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-width": [
            "match",
            ["get", "priority"],
            1, 2.6,
            2, 1.8,
            1.2,
          ],
          "line-color": [
            "match",
            ["get", "priority"],
            1, "#B7A05B",
            2, "#AEB7C2",
            "#D6D3CC",
          ],
        },
      });

      map.addSource("dump", { type: "geojson", data: dumpFeatures(dump) });
      map.addLayer({
        id: "dump-fill",
        type: "fill",
        source: "dump",
        paint: { "fill-color": "#8A4FFF", "fill-opacity": 0.22 },
      });
      map.addLayer({
        id: "dump-line",
        type: "line",
        source: "dump",
        paint: { "line-color": "#8A4FFF", "line-width": 2.5, "line-dasharray": [2, 1] },
      });

      map.addSource("load-points", { type: "geojson", data: loadPointFeatures(loadPoints) });
      map.addLayer({
        id: "load-points",
        type: "circle",
        source: "load-points",
        paint: {
          "circle-radius": 5,
          "circle-color": "#12A05C",
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 2,
        },
      });

      map.addSource("depot", { type: "geojson", data: depotFeatures(depot) });
      map.addLayer({
        id: "depot-point",
        type: "circle",
        source: "depot",
        paint: {
          "circle-radius": 7,
          "circle-color": "#FFCC00",
          "circle-stroke-color": "#1a1a1a",
          "circle-stroke-width": 2.5,
        },
      });

      map.addSource("gps", { type: "geojson", data: gpsFeatures(gps) });
      map.addLayer({
        id: "gps-line",
        type: "line",
        source: "gps",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": "#111827",
          "line-width": 2,
          "line-opacity": 0.55,
          "line-dasharray": [2, 2],
        },
      });

      map.addSource("routes", { type: "geojson", data: routeFeatures(vehicles, selectedVehicle) });
      map.addLayer({
        id: "routes-line",
        type: "line",
        source: "routes",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": ["get", "color"],
          "line-width": ["case", ["get", "selected"], 6, 3],
          "line-opacity": ["case", ["get", "selected"], 1, 0.55],
        },
      });

      map.addSource("deviations", { type: "geojson", data: deviationFeatures(deviations) });
      map.addLayer({
        id: "deviations-line",
        type: "line",
        source: "deviations",
        paint: { "line-color": "#FC3F1D", "line-width": 8, "line-opacity": 0.85 },
      });

      map.on("click", "routes-line", (event: MapLayerMouseEvent) => {
        const id = event.features?.[0]?.properties?.vehicle;
        if (typeof id === "string") callbacks.current.onSelectVehicle(id);
      });
      map.on("click", "deviations-line", (event: MapLayerMouseEvent) => {
        const id = event.features?.[0]?.properties?.id;
        if (typeof id === "string") callbacks.current.onSelectDeviation(id);
      });
      map.on("mouseenter", "routes-line", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "routes-line", () => {
        map.getCanvas().style.cursor = "";
      });

      const element = document.createElement("div");
      element.className = "vehicle-marker";
      markerRef.current = new Marker({ element, anchor: "center" });

      const loadGraph = () => {
        const bounds = map.getBounds();
        const bbox: LonLatBbox = [
          bounds.getWest(),
          bounds.getSouth(),
          bounds.getEast(),
          bounds.getNorth(),
        ];
        const zoom = map.getZoom();
        // Отменяем предыдущий запрос: иначе ответ по старому bbox приходил
        // позже актуального и на карте оставался граф другого района.
        graphAbort.current?.abort();
        const controller = new AbortController();
        graphAbort.current = controller;
        const requestId = ++graphRequest.current;
        void fetchGraphBbox(CITY_GRAPH, bbox, {
          maxEdges: zoom < 13 ? 6000 : zoom < 14.5 ? 12000 : 20000,
          priorityMax: zoom < 14.5 ? 2 : 3,
          simplify: zoom < 13 ? 0.00008 : zoom < 15 ? 0.00003 : 0.00001,
          signal: controller.signal,
        }).then((data) => {
          if (!data || requestId !== graphRequest.current) return;
          (map.getSource("base") as GeoJSONSource | undefined)?.setData(data);
        });
      };
      const scheduleGraph = () => {
        window.clearTimeout(graphTimer);
        graphTimer = window.setTimeout(loadGraph, 250);
      };
      map.on("moveend", scheduleGraph);

      map.fitBounds(CITY_BOUNDS, { padding: 56, duration: 0 });
      loadGraph();
      setReady(true);
    });

    return () => {
      window.clearTimeout(graphTimer);
      graphAbort.current?.abort();
      graphAbort.current = null;
      markerRef.current?.remove();
      markerRef.current = null;
      map.remove();
      mapRef.current = null;
      setReady(false);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const routes = map.getSource("routes") as GeoJSONSource | undefined;
    routes?.setData(routeFeatures(vehicles, selectedVehicle));
    const dev = map.getSource("deviations") as GeoJSONSource | undefined;
    dev?.setData(deviationFeatures(deviations));

    map.setPaintProperty("deviations-line", "line-opacity", mode === "analytics" ? 0.85 : 0.15);
    map.setPaintProperty("base-line", "line-opacity", mode === "analytics" ? 0.35 : 1);
  }, [ready, vehicles, selectedVehicle, deviations, mode]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    (map.getSource("dump") as GeoJSONSource | undefined)?.setData(dumpFeatures(dump));
    (map.getSource("depot") as GeoJSONSource | undefined)?.setData(depotFeatures(depot));
    (map.getSource("load-points") as GeoJSONSource | undefined)?.setData(
      loadPointFeatures(loadPoints),
    );
    (map.getSource("gps") as GeoJSONSource | undefined)?.setData(gpsFeatures(gps));
  }, [ready, dump, depot, loadPoints, gps]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !map.getLayer("osm")) return;
    map.setLayoutProperty("osm", "visibility", showBase ? "visible" : "none");
  }, [ready, showBase]);

  useEffect(() => {
    const map = mapRef.current;
    const marker = markerRef.current;
    if (!map || !marker || !ready) return;
    const vehicle = vehicles.find((item) => item.id === selectedVehicle);
    const position = vehicle ? positionAt(vehicle, time) : null;
    if (!vehicle || !position) {
      marker.remove();
      return;
    }
    marker.setLngLat(position).addTo(map);
    const element = marker.getElement();
    element.textContent = vehicle.id;
    element.style.background = vehicle.color;
  }, [ready, vehicles, selectedVehicle, time]);

  // Переезд к району выбранного подрядчика: иначе смена подрядчика не меняла
  // карту, и казалось, что карта «ООО Камчатка-Дорсервис» не работает.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !focusBbox || focusBbox.length !== 4) return;
    const [west, south, east, north] = focusBbox.map(Number);
    if (![west, south, east, north].every((value) => Number.isFinite(value))) return;
    if (!(west < east && south < north)) return;
    map.fitBounds(
      [
        [west, south],
        [east, north],
      ],
      { padding: 56, duration: 500 },
    );
  }, [ready, focusBbox]);

  // Keep the routes and selected vehicle in view when the plan arrives.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !vehicles.length) return;
    const bounds = new LngLatBounds();
    vehicles.forEach((vehicle) =>
      vehicle.timeline.forEach((segment) =>
        segment.geometry.forEach(([lon, lat]) => bounds.extend([lon, lat])),
      ),
    );
    if (!bounds.isEmpty()) map.fitBounds(bounds, { padding: 72, duration: 400 });
  }, [ready, vehicles]);

  return (
    <div className="map-shell">
      <div className="map" ref={container} />
      {/* Кнопка была обещана в web/README, но setShowBase никто не вызывал:
          при медленных тайлах подложка навсегда закрывала граф. */}
      <button
        type="button"
        className={`basemap-toggle ${showBase ? "is-on" : ""}`}
        aria-pressed={showBase}
        title={showBase ? "Скрыть подложку OSM (останется схема)" : "Показать подложку OSM"}
        onClick={() => setShowBase((value) => !value)}
      >
        {showBase ? "OSM" : "Схема"}
      </button>
      <div className="map-overlay">{children}</div>
    </div>
  );
}
