import { describe, expect, it } from "vitest";
import { CANONICAL_REASONS, REASONS, normalizeReason, reasonLabel } from "./reasons";

describe("canonical reasons", () => {
  it("exposes the canonical codes without the internal fallback", () => {
    expect(CANONICAL_REASONS).toContain("wrong_street");
    expect(CANONICAL_REASONS).toContain("unknown");
    expect(REASONS.map((item) => item.code)).not.toContain("unknown");
    expect(REASONS).toHaveLength(CANONICAL_REASONS.length - 1);
  });

  it("keeps a unique non-empty label for every selectable code", () => {
    const labels = REASONS.map((item) => item.label);
    expect(new Set(labels).size).toBe(labels.length);
    expect(labels.every((label) => label.length > 0)).toBe(true);
  });

  it("normalizes legacy aliases", () => {
    expect(normalizeReason("blocked")).toBe("closure");
    expect(normalizeReason("equipment")).toBe("equipment_fault");
    expect(normalizeReason("wrong_road")).toBe("wrong_street");
    expect(normalizeReason(" WEATHER ")).toBe("snow");
    expect(normalizeReason("missing_pass")).toBe("other");
  });

  it("falls back to unknown for empty or garbage input", () => {
    expect(normalizeReason(undefined)).toBe("unknown");
    expect(normalizeReason("")).toBe("unknown");
    expect(normalizeReason("nonsense")).toBe("unknown");
  });

  it("returns human labels and normalizes before formatting", () => {
    expect(reasonLabel("traffic")).toBe("Пробки / объезд");
    expect(reasonLabel("blocked")).toBe("Перекрытие / ДТП");
    expect(reasonLabel("nonsense")).toBe("Не указано");
  });
});
