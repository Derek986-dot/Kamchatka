import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  buildDemoPlan,
  engineOptions,
  fetchGraphBbox,
  fetchHealth,
  previewAnalyticsPolicy,
  TIMEOUTS,
} from "./api";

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

  it("build is cancelled by the caller's signal", async () => {
    vi.stubGlobal("fetch", vi.fn(hangingFetch));
    const controller = new AbortController();
    const pending = buildDemoPlan({ contractor_id: "mup" }, controller.signal);
    const assertion = expect(pending).rejects.toThrow(/отменён/);
    controller.abort();
    await assertion;
  });
});

describe("api happy path", () => {
  it("health parses the payload", async () => {
    vi.stubGlobal("fetch", vi.fn(async () =>
      jsonResponse({ status: "ok", api_version: "0.1.0", default_engine: "hgs", engines: ["hgs"] })));
    await expect(fetchHealth()).resolves.toMatchObject({ status: "ok" });
  });

  it("engine selector treats string engines as available", () => {
    expect(
      engineOptions({
        status: "ok",
        api_version: "1",
        default_engine: "hgs",
        engines: ["hgs", { name: "greedy", available: false, reason: "нет бинарника" }],
      }),
    ).toEqual([
      { name: "hgs", available: true },
      { name: "greedy", available: false, reason: "нет бинарника" },
    ]);
  });

  it("build rejects when the backend answers without a plan", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => jsonResponse({ ok: true })));
    await expect(buildDemoPlan({ contractor_id: "mup" })).rejects.toThrow(/не вернул план/);
  });

  it("build surfaces the backend error message", async () => {
    vi.stubGlobal("fetch", vi.fn(async () =>
      jsonResponse({ ok: false, error: { message: "подрядчик не найден" } }, 404)));
    await expect(buildDemoPlan({ contractor_id: "nope" })).rejects.toThrow("подрядчик не найден");
  });

  it("build surfaces a copyable request_id from the error payload", async () => {
    vi.stubGlobal("fetch", vi.fn(async () =>
      jsonResponse({ ok: false, error: { message: "внутренняя ошибка", request_id: "req-42" } }, 500)));
    const error = await buildDemoPlan({ contractor_id: "mup" }).catch((value: unknown) => value);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).requestId).toBe("req-42");
  });
});

describe("previewAnalyticsPolicy", () => {
  it("serializes reviews and returns the preview", async () => {
    let captured: { url: string; body: unknown; method?: string } | null = null;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init: RequestInit = {}) => {
        captured = {
          url,
          method: init.method,
          body: init.body ? JSON.parse(String(init.body)) : null,
        };
        return jsonResponse({
          ok: true,
          policy: { version: "EP-1", status: "candidate", edges: {} },
          edges: [],
          examples: [],
          explanation: [],
        });
      }),
    );
    const result = await previewAnalyticsPolicy({
      reviews: [
        {
          event_type: "deviation",
          planned_edge_id: "101>102",
          actual_edge_id: "101>103",
          reason: "wrong_street",
        },
      ],
      min_support: 1,
    });
    expect(result.policy).toMatchObject({ version: "EP-1" });
    expect(captured).toMatchObject({
      url: "/api/analytics/policy/preview",
      method: "POST",
      body: {
        min_support: 1,
        reviews: [
          { event_type: "deviation", planned_edge_id: "101>102", actual_edge_id: "101>103" },
        ],
      },
    });
  });

  it("surfaces backend validation errors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        jsonResponse(
          { ok: false, error: { code: "invalid_request", message: "неизвестная причина: 'x'" } },
          400,
        ),
      ),
    );
    await expect(previewAnalyticsPolicy({ reviews: [] })).rejects.toThrow(/неизвестная причина/);
  });

  it("rejects when the backend returns no policy", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => jsonResponse({ ok: true })));
    await expect(previewAnalyticsPolicy({ reviews: [] })).rejects.toThrow(/не вернул политику/);
  });

  it("reports a readable error when preview does not answer", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("fetch", vi.fn(hangingFetch));
    const pending = previewAnalyticsPolicy({ reviews: [] });
    const assertion = expect(pending).rejects.toThrow(/не ответил/);
    await vi.advanceTimersByTimeAsync(TIMEOUTS.preview + 10);
    await assertion;
  });
});
