import { useEffect, useRef, useState, type ReactNode } from "react";
import { GeoJSONSource, LngLatBounds, Map, MapLayerMouseEvent, Marker, NavigationControl, type StyleSpecification } from "maplibre-gl";
import {
  demoBaseGraph,
  deviationFeatures,
  positionAt,
  routeFeatures,
  type Deviation,
  type Vehicle,
} from "../demo";

const BASE_STYLE: StyleSpecification = {
  version: 8,
  sources: {
    osm: {
      type: "raster",
      tiles: ["/api/tiles/{z}/{x}/{y}.png"],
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
  onSelectVehicle,
  onSelectDeviation,
  children,
}: Props) {
  const container = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<Map | null>(null);
  const markerRef = useRef<Marker | null>(null);
  const [ready, setReady] = useState(false);
  const [showBase, setShowBase] = useState(true);
  const callbacks = useRef({ onSelectVehicle, onSelectDeviation });
  callbacks.current = { onSelectVehicle, onSelectDeviation };

  useEffect(() => {
    if (!container.current) return;
    const map = new Map({
      container: container.current,
      style: BASE_STYLE,
      center: [158.627, 53.011],
      zoom: 12.4,

    });
    mapRef.current = map;
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");

    map.on("load", () => {
      map.addSource("base", { type: "geojson", data: demoBaseGraph });
      map.addLayer({
        id: "base-line",
        type: "line",
        source: "base",
        paint: { "line-color": "#D6D3CC", "line-width": 2 },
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

      const bounds = new LngLatBounds();
      vehicles.forEach((vehicle) =>
        vehicle.timeline.forEach((segment) =>
          segment.geometry.forEach(([lon, lat]) => bounds.extend([lon, lat])),
        ),
      );
      map.fitBounds(bounds, { padding: 56, duration: 0 });
      setReady(true);
    });

    return () => {
      markerRef.current?.remove();
      markerRef.current = null;
      map.remove();
      mapRef.current = null;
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
    map.setPaintProperty("base-line", "line-color", mode === "analytics" ? "#E4E1DA" : "#D6D3CC");
  }, [ready, vehicles, selectedVehicle, deviations, mode]);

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

  return (
    <div className="map-shell">
      <div className="map" ref={container} />
      <div className="map-overlay">{children}</div>
    </div>
  );
}



