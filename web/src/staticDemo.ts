/**
 * Режим статического демо для GitHub Pages.
 *
 * При сборке с `VITE_STATIC_DEMO=1` бэкенда нет, поэтому запросы к API
 * обслуживаются предрасчитанными JSON-файлами из `web/public/demo/`.
 * Интерактивность сохраняется: построение плана возвращает записанный
 * план выбранного подрядчика, а «Аналитика» — записанные preview-ответы.
 *
 * Локально и на сервере флаг выключен, и запросы идут в реальный backend.
 */

export const STATIC_DEMO = import.meta.env.VITE_STATIC_DEMO === "1";

// Сохраняем настоящий fetch: наш шим обращается к ассетам через него.
const originalFetch = window.fetch.bind(window);

function assetUrl(name: string): string {
  const base = (import.meta.env.BASE_URL || "/").replace(/\/$/, "");
  return `${base}/demo/${name}`;
}

async function loadJson(name: string): Promise<unknown> {
  const response = await originalFetch(assetUrl(name), { cache: "force-cache" });
  if (!response.ok) throw new Error(`demo asset ${name}: HTTP ${response.status}`);
  return response.json();
}

function jsonResponse(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8" },
  });
}

function requestInfo(input: RequestInfo | URL, init?: RequestInit): { path: string; method: string } {
  const raw =
    typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
  const url = new URL(raw, window.location.origin);
  const method = (
    init?.method ??
    (typeof input === "object" && !(input instanceof URL) ? input.method : "GET")
  ).toUpperCase();
  return { path: url.pathname, method };
}

async function readBody(init?: RequestInit): Promise<Record<string, unknown>> {
  const body = init?.body;
  if (typeof body !== "string") return {};
  try {
    const parsed = JSON.parse(body) as unknown;
    return parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : {};
  } catch {
    return {};
  }
}

const BUILDS: Record<string, string> = {
  mup: "build-mup.json",
  dorservice: "build-dorservice.json",
  snegov: "build-snegov.json",
};

const PREVIEWS: Record<string, string> = {
  "example-truck": "preview-truck.json",
  "example-plow": "preview-plow.json",
  "example-closure": "preview-closure.json",
};

export function installStaticDemo(): void {
  if (!STATIC_DEMO) return;
  // Маркер для e2e: в статическом демо план строится автоматически.
  Object.assign(window, { __snegoplanStaticDemo: true });
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const { path, method } = requestInfo(input, init);
    try {
      if (method === "GET" && path === "/api/health") {
        return jsonResponse(await loadJson("health.json"));
      }
      if (method === "GET" && path === "/api/contractors") {
        return jsonResponse(await loadJson("contractors.json"));
      }
      if (method === "GET" && path === "/api/analytics/demo") {
        return jsonResponse(await loadJson("analytics.json"));
      }
      if (method === "GET" && path === "/api/maps") {
        return jsonResponse({
          ok: true,
          maps: [{ name: "graph_city_data.js", kind: "graph-js", size_bytes: 0 }],
        });
      }
      if (method === "GET" && path.startsWith("/api/maps/")) {
        return jsonResponse(await loadJson("graph.json"));
      }
      if (method === "POST" && path === "/api/plans/build") {
        const body = await readBody(init);
        const contractor = typeof body.contractor_id === "string" ? body.contractor_id : "mup";
        return jsonResponse(await loadJson(BUILDS[contractor] ?? BUILDS.mup));
      }
      if (method === "POST" && path === "/api/analytics/policy/preview") {
        const body = await readBody(init);
        const reviews = Array.isArray(body.reviews) ? (body.reviews as unknown[]) : [];
        const first = reviews[0] as { shift_id?: string } | undefined;
        const name = first?.shift_id ? PREVIEWS[first.shift_id] : undefined;
        return jsonResponse(await loadJson(name ?? PREVIEWS["example-truck"]));
      }
      if (method === "POST" && path === "/api/plan") {
        return jsonResponse(
          {
            ok: false,
            error: {
              code: "static_demo",
              message: "Импорт Excel доступен только локально, с запущенным бэкендом.",
            },
          },
          503,
        );
      }
      if (method === "GET" && path === "/api/analytics/reasons") {
        return jsonResponse({ ok: true, reasons: [] });
      }
    } catch (error) {
      return jsonResponse({ ok: false, error: { message: String(error) } }, 500);
    }
    return originalFetch(input, init);
  };
}
