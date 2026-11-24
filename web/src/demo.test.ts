import { describe, expect, it } from "vitest";
import {
  SHIFT_END_S,
  demoVehicles,
  fmtClock,
  pointAlong,
  positionAt,
  routeFeatures,
  segmentAt,
  vehiclesFromPlan,
} from "./demo";

describe("demo timeline", () => {
  it("formats shift clock", () => {
    expect(fmtClock(0)).toBe("00:00");
    expect(fmtClock(3661)).toBe("01:01");
    expect(fmtClock(SHIFT_END_S)).toBe("08:00");
  });

  it("keeps segments ordered and inside the shift", () => {
    for (const vehicle of demoVehicles) {
      expect(vehicle.timeline.length).toBeGreaterThan(0);
      for (const segment of vehicle.timeline) {
        expect(segment.end_s).toBeGreaterThan(segment.start_s);
        expect(segment.end_s).toBeLessThanOrEqual(SHIFT_END_S);
        expect(segment.geometry.length).toBeGreaterThanOrEqual(2);
      }
    }
  });

  it("finds the segment and interpolates position", () => {
    const plow = demoVehicles[0];
    expect(segmentAt(plow, 2000)?.edge_id).toBe("E-101");
    const start = positionAt(plow, 1500);
    const end = positionAt(plow, 3300);
    expect(start).not.toBeNull();
    expect(end).not.toBeNull();
    expect(start![0]).toBeLessThan(end![0]);
  });

  it("marks the selected route", () => {
    const data = routeFeatures(demoVehicles, "П-02");
    const selected = data.features.find((item) => item.properties.vehicle === "П-02");
    const other = data.features.find((item) => item.properties.vehicle === "П-01");
    expect(selected?.properties.selected).toBe(true);
    expect(other?.properties.selected).toBe(false);
  });
});

describe("plan adapter and geometry", () => {
  it("interpolates along the polyline, not just the endpoints", () => {
    const line = [
      [0, 0],
      [0.01, 0],
      [0.01, 0.01],
    ] as [number, number][];
    expect(pointAlong(line, 0)).toEqual([0, 0]);
    const middle = pointAlong(line, 0.5);
    expect(middle[0]).toBeCloseTo(0.01, 5);
    expect(middle[1]).toBeCloseTo(0, 5);
    expect(pointAlong(line, 1)).toEqual([0.01, 0.01]);
  });

  it("adapts Point and LineString segments from a real plan", () => {
    const plan = {
      vehicles: [
        {
          id: "X-1",
          class: "plow",
          timeline: [
            {
              kind: "work",
              start_s: 10,
              end_s: 20,
              geometry: { type: "LineString", coordinates: [[1, 2], [3, 4]] },
            },
            {
              kind: "load",
              start_s: 0,
              end_s: 5,
              geometry: { type: "Point", coordinates: [5, 6] },
            },
            {
              kind: "dump",
              start_s: 5,
              end_s: 10,
              geometry: null,
            },
          ],
        },
      ],
    } as unknown as Parameters<typeof vehiclesFromPlan>[0];

    const [vehicle] = vehiclesFromPlan(plan);
    expect(vehicle.timeline.map((item) => item.kind)).toEqual(["load", "work"]);
    expect(vehicle.timeline[0].geometry).toEqual([[5, 6], [5, 6]]);
    expect(vehicle.timeline[1].geometry).toEqual([[1, 2], [3, 4]]);
  });

  it("survives malformed plans", () => {
    expect(vehiclesFromPlan({} as never)).toEqual([]);
    expect(vehiclesFromPlan({ vehicles: "nope" } as never)).toEqual([]);
  });

  it("positions a stationary segment at its point", () => {
    const vehicle = {
      id: "L-1",
      class: "loader",
      color: "#000",
      timeline: [
        {
          kind: "load" as const,
          start_s: 0,
          end_s: 10,
          geometry: [[5, 6], [5, 6]] as [number, number][],
        },
      ],
    };
    expect(positionAt(vehicle, 5)).toEqual([5, 6]);
  });

  it("emits one route feature per segment", () => {
    const data = routeFeatures(demoVehicles, demoVehicles[0].id);
    const own = data.features.filter(
      (item) => item.properties.vehicle === demoVehicles[0].id,
    );
    expect(own).toHaveLength(demoVehicles[0].timeline.length);
    expect(own.every((item) => item.properties.selected)).toBe(true);
  });
});
