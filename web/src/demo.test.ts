import { describe, expect, it } from "vitest";
import {
  SHIFT_END_S,
  demoVehicles,
  fmtClock,
  positionAt,
  routeFeatures,
  segmentAt,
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
