import { afterEach, describe, expect, it, vi } from "vitest";
import { buildDemoPlan, fetchGraphBbox, fetchHealth, TIMEOUTS } from "./api";

/**
 * Регрессия: без таймаута зависший backend оставлял интерфейс навсегда
 * в состоянии «Считаем план…». Мокаем fetch, который висит до abort.
 */
function hangingFetch(_url: string, init: RequestInit = {}) {
  return new Promise<Response>((_resolve, reject) => {
    init.signal?.addEventListener("abort", () => {
      reject(new DOMException("aborted", "AbortError"));
    });
  });
}

function jsonResponse(body: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("api timeouts", () => {
  it("health returns null instead of hanging forever", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("fetch", vi.fn(hangingFetch));
    const pending = fetchHealth();
    await vi.advanceTimersByTimeAsync(TIMEOUTS.health + 10);
    await expect(pending).resolves.toBeNull();
  });

  it("graph request is aborted by its own timeout", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("fetch", vi.fn(hangingFetch));
    const pending = fetchGraphBbox("graph_city_data.js", [158.5, 52.9, 158.8, 53.2]);
    await vi.advanceTimersByTimeAsync(TIMEOUTS.graph + 10);
    await expect(pending).resolves.toBeNull();
  });

  it("build reports a readable error when the backend does not answer", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("fetch", vi.fn(hangingFetch));
    const pending = buildDemoPlan({ contractor_id: "mup" });
    const assertion = expect(pending).rejects.toThrow(/не ответил/);
    await vi.advanceTimersByTimeAsync(TIMEOUTS.build + 10);
    await assertion;
  });
});

describe("api happy path", () => {
  it("health parses the payload", async () => {
    vi.stubGlobal("fetch", vi.fn(async () =>
      jsonResponse({ status: "ok", api_version: "0.1.0", default_engine: "swgi", engines: ["swgi"] })));
    await expect(fetchHealth()).resolves.toMatchObject({ status: "ok" });
  });

  it("build returns null when the backend answers without a plan", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => jsonResponse({ ok: true })));
    await expect(buildDemoPlan({ contractor_id: "mup" })).resolves.toBeNull();
  });

  it("build surfaces the backend error message", async () => {
    vi.stubGlobal("fetch", vi.fn(async () =>
      jsonResponse({ ok: false, error: { message: "подрядчик не найден" } }, 404)));
    await expect(buildDemoPlan({ contractor_id: "nope" })).rejects.toThrow("подрядчик не найден");
  });
});
