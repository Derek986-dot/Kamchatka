import { describe, expect, it } from "vitest";
import type { Deviation, Vehicle } from "./demo";
import type { EdgePolicy, PolicyPreview } from "./api";
import { ANALYTICS_EXAMPLES } from "./analyticsExamples";
import {
  approvePolicy,
  attachPlanGeometry,
  changeDirection,
  deviationsToReviews,
  formatDelta,
  formatMultiplier,
  isApproved,
  policyEdgeCount,
  previewCanApply,
  reviewsToDeviations,
  summarizeReasons,
} from "./policy";

function deviation(overrides: Partial<Deviation> = {}): Deviation {
  return {
    id: "D-1",
    edge_id: "way:W1",
    street: "Морская",
    geometry: [],
    reason: "traffic",
    time_s: 0,
    status: "saved",
    ...overrides,
  };
}

const policy: EdgePolicy = {
  schema_version: "shiftplan-edge-policy/1",
  version: "EP-test",
  status: "candidate",
  edges: { "way:W1": { travel_multiplier: 1.15 } },
};

function preview(edges: PolicyPreview["edges"]): PolicyPreview {
  return { ok: true, policy, edges, examples: [], explanation: [] };
}

describe("policy formatting", () => {
  it("formats multipliers and before/after deltas", () => {
    expect(formatMultiplier(1.25)).toBe("×1.25");
    expect(formatMultiplier(1)).toBe("×1");
    expect(formatMultiplier(Number.NaN)).toBe("×1");
    expect(formatDelta(1, 1.25)).toBe("×1 → ×1.25");
  });

  it("detects the direction of a change", () => {
    expect(changeDirection(1, 1.25)).toBe("up");
    expect(changeDirection(1, 0.8)).toBe("down");
    expect(changeDirection(1, 1)).toBe("same");
  });

  it("summarizes reasons with human labels", () => {
    expect(summarizeReasons({ wrong_street: 2 })).toBe("Не та улица / объезд ×2");
    expect(summarizeReasons({})).toBe("—");
    expect(summarizeReasons(null)).toBe("—");
  });
});

describe("policy approval", () => {
  it("approves a policy copy without mutating the original", () => {
    const approved = approvePolicy(policy);
    expect(approved.status).toBe("approved");
    expect(policy.status).toBe("candidate");
    expect(isApproved(approved)).toBe(true);
    expect(isApproved(policy)).toBe(false);
    expect(isApproved(null)).toBe(false);
  });

  it("counts edges", () => {
    expect(policyEdgeCount(policy)).toBe(1);
    expect(policyEdgeCount(null)).toBe(0);
  });

  it("only allows applying a non-empty preview", () => {
    expect(previewCanApply(null)).toBe(false);
    expect(previewCanApply(preview([]))).toBe(false);
    expect(
      previewCanApply(
        preview([
          {
            edge_id: "way:W1",
            planned_edge_id: "way:W1",
            actual_edge_id: null,
            travel_before: 1,
            travel_after: 1.15,
            priority_before: 1,
            priority_after: 1.05,
            skip_service: false,
            reasons: { traffic: 1 },
            explanation: "way:W1: travel ×1.15",
          },
        ]),
      ),
    ).toBe(true);
  });
});

describe("deviationsToReviews", () => {
  it("marks a detour as a deviation and keeps both edges", () => {
    const reviews = deviationsToReviews([
      deviation({
        edge_id: "detour",
        planned_edge_id: "101>102",
        street: "Объездная",
        planned_street: "Ленинская",
        reason: "wrong_street",
      }),
    ]);
    expect(reviews).toHaveLength(1);
    expect(reviews[0]).toMatchObject({
      event_type: "deviation",
      edge_id: "101>102",
      planned_edge_id: "101>102",
      actual_edge_id: "detour",
      actual_street: "Объездная",
      reason: "wrong_street",
    });
  });

  it("treats a missed planned edge as a missing_pass", () => {
    const [review] = deviationsToReviews([deviation({ edge_id: "way:W1" })]);
    expect(review.event_type).toBe("missing_pass");
    expect(review.planned_edge_id).toBe("way:W1");
    expect(review.actual_edge_id).toBeUndefined();
  });

  it("prefers an explicit actual_edge_id", () => {
    const [review] = deviationsToReviews([
      deviation({
        edge_id: "way:W9",
        planned_edge_id: "way:W9",
        actual_edge_id: "way:W7",
        street: "Объездная",
      }),
    ]);
    expect(review.event_type).toBe("deviation");
    expect(review.actual_edge_id).toBe("way:W7");
  });

  it("skips deviations without a usable edge", () => {
    expect(deviationsToReviews([deviation({ edge_id: "—", planned_edge_id: undefined })])).toEqual(
      [],
    );
  });

  it("ignores the placeholder actual edge", () => {
    const [review] = deviationsToReviews([
      deviation({ edge_id: "way:W1", planned_edge_id: "way:W1", actual_edge_id: "—" }),
    ]);
    expect(review.event_type).toBe("missing_pass");
    expect(review.actual_edge_id).toBeUndefined();
  });
});

describe("reviewsToDeviations", () => {
  it("materializes example reviews as saved deviations", () => {
    const reviews = ANALYTICS_EXAMPLES[0].reviews;
    const deviations = reviewsToDeviations(reviews);
    expect(deviations).toHaveLength(1);
    expect(deviations[0]).toMatchObject({
      status: "saved",
      planned_edge_id: "101>102",
      actual_edge_id: "101>103",
      reason: "wrong_street",
      vehicle: "С-01",
    });
  });

  it("round-trips back to equivalent reviews", () => {
    const original = ANALYTICS_EXAMPLES[0].reviews;
    const roundTrip = deviationsToReviews(reviewsToDeviations(original));
    expect(roundTrip).toHaveLength(1);
    expect(roundTrip[0]).toMatchObject({
      event_type: "deviation",
      planned_edge_id: "101>102",
      actual_edge_id: "101>103",
      reason: "wrong_street",
    });
  });
});

describe("analytics examples", () => {
  it("ships three examples including the truck detour", () => {
    expect(ANALYTICS_EXAMPLES).toHaveLength(3);
    const truck = ANALYTICS_EXAMPLES.find((example) => example.id === "truck-detour");
    expect(truck?.reviews[0]).toMatchObject({
      event_type: "deviation",
      planned_edge_id: "101>102",
      actual_edge_id: "101>103",
      reason: "wrong_street",
      vehicle_id: "С-01",
    });
  });
});

describe("attachPlanGeometry", () => {
  const vehicle: Vehicle = {
    id: "С-09",
    class: "truck",
    color: "#000",
    timeline: [
      { kind: "travel", start_s: 0, end_s: 10, geometry: [[0, 0], [1, 1]] },
      { kind: "work", start_s: 10, end_s: 20, edge_id: "E-1", street: "Омская", geometry: [[2, 2], [3, 3]] },
      { kind: "work", start_s: 20, end_s: 30, edge_id: "E-2", street: "Мишенная", geometry: [[4, 4], [5, 5]] },
    ],
  };

  it("borrows geometry of the matching plan edge", () => {
    const [attached] = attachPlanGeometry(
      [deviation({ planned_edge_id: "E-2", geometry: [] })],
      [vehicle],
    );
    expect(attached.geometry).toEqual([[4, 4], [5, 5]]);
    expect(attached.edge_id).toBe("E-2");
  });

  it("falls back to the first work segment of the same vehicle class", () => {
    const [attached] = attachPlanGeometry(
      [deviation({ vehicle: "С-01", planned_street: "Ленинская", geometry: [] })],
      [vehicle],
    );
    expect(attached.geometry).toEqual([[2, 2], [3, 3]]);
  });

  it("leaves deviations untouched without a plan", () => {
    const input = deviation({ geometry: [] });
    const [attached] = attachPlanGeometry([input], []);
    expect(attached).toBe(input);
    expect(attached.geometry).toEqual([]);
  });

  it("matches street names by word boundaries, not substrings", () => {
    const plow = (id: string, street: string, geometry: [number, number][]): Vehicle => ({
      id,
      class: "plow",
      color: "#000",
      timeline: [{ kind: "work", start_s: 0, end_s: 10, edge_id: id, street, geometry }],
    });
    const [attached] = attachPlanGeometry(
      [deviation({ vehicle: "П-07", planned_street: "Морская", geometry: [] })],
      [
        plow("П-01", "Приморская улица", [[1, 1], [2, 2]]),
        plow("П-02", "Морская улица", [[7, 7], [8, 8]]),
      ],
    );
    // «Приморская» содержит «морская», но это другая улица: берём «Морскую».
    expect(attached.geometry).toEqual([[7, 7], [8, 8]]);
  });
});
