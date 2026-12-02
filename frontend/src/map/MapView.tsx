import { useEffect, useRef, useState } from 'react';
import maplibregl, {
  type LineLayerSpecification,
  type StyleSpecification,
} from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import type { FeatureCollection, LineString } from 'geojson';

import { ApiError, getMap } from '../api/client';
import type { MapDocument } from '../api/client';

const AMSTERDAM_CENTER: [number, number] = [4.9041, 52.3676];
const ROAD_SOURCE_ID = 'roads';
const ROAD_LAYER_ID = 'roads-line';

/** Keyless OpenStreetMap raster basemap. */
const BASEMAP_STYLE: StyleSpecification = {
  version: 8,
  sources: {
    osm: {
      type: 'raster',
      tiles: [
        'https://a.tile.openstreetmap.org/{z}/{x}/{y}.png',
        'https://b.tile.openstreetmap.org/{z}/{x}/{y}.png',
        'https://c.tile.openstreetmap.org/{z}/{x}/{y}.png',
      ],
      tileSize: 256,
      attribution: '© OpenStreetMap contributors',
    },
  },
  layers: [
    {
      id: 'osm',
      type: 'raster',
      source: 'osm',
      minzoom: 0,
      maxzoom: 19,
    },
  ],
};

interface RoadProperties {
  way_id: number;
  slope: number | null;
}

function toFeatureCollection(
  document: MapDocument,
): FeatureCollection<LineString, RoadProperties> {
  return {
    type: 'FeatureCollection',
    features: document.ways.map((way) => ({
      type: 'Feature',
      properties: {
        way_id: way.way_id,
        slope: way.slope ?? null,
      },
      geometry: {
        type: 'LineString',
        coordinates: way.vertices,
      },
    })),
  };
}

/**
 * Plain blue lines by default; when the backend supplies slope values, colour
 * them on a green → orange → red ramp instead.
 */
function roadPaint(document: MapDocument): LineLayerSpecification['paint'] {
  const hasSlope = document.ways.some((way) => typeof way.slope === 'number');
  if (!hasSlope) {
    return {
      'line-color': '#2563eb',
      'line-width': 2,
      'line-opacity': 0.85,
    };
  }
  return {
    'line-width': 2.5,
    'line-color': [
      'interpolate',
      ['linear'],
      ['coalesce', ['get', 'slope'], 0],
      0,
      '#2f9e44',
      5,
      '#f08c00',
      10,
      '#c92a2a',
    ],
  };
}

function hasUsableBbox(bbox: [number, number, number, number]): boolean {
  const [minLon, minLat, maxLon, maxLat] = bbox;
  return (
    Number.isFinite(minLon) &&
    Number.isFinite(minLat) &&
    Number.isFinite(maxLon) &&
    Number.isFinite(maxLat) &&
    maxLon > minLon &&
    maxLat > minLat
  );
}

type RoadsStatus = 'loading' | 'ready' | 'error';

export function MapView() {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [roadsStatus, setRoadsStatus] = useState<RoadsStatus>('loading');
  const [wayCount, setWayCount] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (container === null) {
      return;
    }

    const map = new maplibregl.Map({
      container,
      style: BASEMAP_STYLE,
      center: AMSTERDAM_CENTER,
      zoom: 11,
    });
    map.addControl(new maplibregl.NavigationControl(), 'top-right');

    let cancelled = false;

    map.on('load', () => {
      getMap()
        .then((document) => {
          if (cancelled) {
            return;
          }

          map.addSource(ROAD_SOURCE_ID, {
            type: 'geojson',
            data: toFeatureCollection(document),
          });
          map.addLayer({
            id: ROAD_LAYER_ID,
            type: 'line',
            source: ROAD_SOURCE_ID,
            paint: roadPaint(document),
          });

          if (hasUsableBbox(document.bbox)) {
            const [minLon, minLat, maxLon, maxLat] = document.bbox;
            map.fitBounds(
              [
                [minLon, minLat],
                [maxLon, maxLat],
              ],
              { padding: 40, duration: 0 },
            );
          }

          setWayCount(document.ways.length);
          setRoadsStatus('ready');
        })
        .catch((error: unknown) => {
          if (cancelled) {
            return;
          }
          setRoadsStatus('error');
          setErrorMessage(
            error instanceof ApiError
              ? error.message
              : 'не удалось загрузить карту',
          );
        });
    });

    return () => {
      cancelled = true;
      map.remove();
    };
  }, []);

  return (
    <div className="relative h-full w-full">
      <div ref={containerRef} className="h-full w-full" />
      <div className="pointer-events-none absolute left-4 top-4 rounded-md bg-white/90 px-3 py-2 text-sm shadow ring-1 ring-slate-200">
        {roadsStatus === 'ready' && (
          <span className="text-slate-700">Дорог: {wayCount}</span>
        )}
        {roadsStatus === 'loading' && (
          <span className="text-slate-500">Карта: загрузка дорог…</span>
        )}
        {roadsStatus === 'error' && (
          <span className="text-red-600">
            Карта: {errorMessage ?? 'ошибка загрузки'}
          </span>
        )}
      </div>
    </div>
  );
}

export default MapView;
