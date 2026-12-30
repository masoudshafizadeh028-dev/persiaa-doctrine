// منطق خالص Worker خواندنی «API موتور دکترین» — بدون وابستگی به Cloudflare
// یا شبکه، تا در Node هم قابل آزمون باشد. ورودی: درخواست + عکس (snapshot) JSON
// که با worker/build_snapshot.py از dispatch خود doctrine_api.py ساخته شده است.
//
// فقط مسیرهای خواندنی عمومی سرو می‌شوند؛ نوشتن (POST/PUT/...) و وب‌هوک ورودی
// روی Worker نیستند و پاسخ ۴۰۵ تمیز JSON می‌گیرند.

export const ALLOWED_ORIGINS = Object.freeze([
  "https://masoudshafizadeh028-dev.github.io",
  "https://pershiaa.qd.je",
  "https://www.pershiaa.qd.je",
  "https://persiaa-doctrine-api.masoudshafizadeh1.workers.dev",
  "https://www.persiaa-doctrine-api.masoudshafizadeh1.workers.dev",
  "https://persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev",
  "https://www.persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev",
  "http://127.0.0.1:8000",
  "http://localhost:8000",
]);

export const CACHE_CONTROL = "public, max-age=60";

const READ_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

export const READ_ROUTES = Object.freeze([
  { method: "GET", path: "/", summary: "فهرست مسیرهای خواندنی همین Worker" },
  { method: "GET", path: "/api/system", summary: "اطلاعات سیستم و زیرسامانه‌ها (عکس ثابت)" },
  { method: "GET", path: "/api/evidence-chain", summary: "زنجیرهٔ شواهد تا اقدام از ادعاهای موتور" },
  { method: "GET", path: "/api/documents", summary: "فهرست اسناد" },
  { method: "GET", path: "/api/documents/{doc_id}", summary: "جزئیات یک سند" },
  { method: "GET", path: "/api/patterns", summary: "الگوهای راهبردی" },
  { method: "GET", path: "/api/patterns/{pattern_id}", summary: "جزئیات یک الگو" },
  { method: "GET", path: "/api/roadmap", summary: "نقشه راه سه‌فازی (?phase=phase1)" },
  { method: "GET", path: "/api/skills", summary: "کاتالوگ مهارت‌ها (?status=آماده)" },
  { method: "GET", path: "/api/plugins", summary: "کاتالوگ پلاگین‌های مهارت" },
  { method: "GET", path: "/api/search", summary: "جست‌وجوی زیررشته‌ای در اسناد (?q=)" },
  { method: "GET", path: "/api/status/{task_id}", summary: "وضعیت وظیفه (روی این Worker همیشه ۴۰۴)" },
]);

// دامنهٔ workers.dev خودِ Worker از میزبان درخواست مشتق می‌شود تا اگر روزی زیردامنه
// عوض شد، همان Origin بدون ویرایش دستی مجاز بماند (فقط https و دقیقاً همان میزبان).
function isSelfWorkersDevOrigin(origin, requestHost) {
  if (typeof origin !== "string" || typeof requestHost !== "string") return false;
  if (!requestHost.endsWith(".workers.dev")) return false;
  let parsed;
  try {
    parsed = new URL(origin);
  } catch (err) {
    return false;
  }
  return parsed.protocol === "https:" && parsed.host === requestHost;
}

function isAllowedOrigin(origin, requestHost) {
  if (typeof origin !== "string" || origin.length === 0) return false;
  return ALLOWED_ORIGINS.includes(origin) || isSelfWorkersDevOrigin(origin, requestHost);
}

function baseHeaders(origin, requestHost) {
  const headers = {
    "Content-Type": "application/json; charset=utf-8",
    "X-Content-Type-Options": "nosniff",
    "Vary": "Origin",
  };
  if (isAllowedOrigin(origin, requestHost)) {
    headers["Access-Control-Allow-Origin"] = origin;
  }
  return headers;
}

export function jsonResponse(payload, status, origin, extra, requestHost) {
  const headers = Object.assign(baseHeaders(origin, requestHost), extra || {});
  if (status === 200) {
    headers["Cache-Control"] = CACHE_CONTROL;
  } else {
    headers["Cache-Control"] = "no-store";
  }
  return new Response(JSON.stringify(payload), { status, headers });
}

function preflightResponse(origin, requestHost) {
  const headers = { "Vary": "Origin", "Cache-Control": "no-store" };
  if (isAllowedOrigin(origin, requestHost)) {
    headers["Access-Control-Allow-Origin"] = origin;
    headers["Access-Control-Allow-Methods"] = "GET, HEAD, OPTIONS";
    headers["Access-Control-Allow-Headers"] = "Accept, Content-Type";
    headers["Access-Control-Max-Age"] = "600";
  }
  return new Response(null, { status: 204, headers });
}

function normalizePath(pathname) {
  let path = pathname || "/";
  if (!path.startsWith("/")) path = "/" + path;
  if (path.length > 1 && path.endsWith("/")) path = path.slice(0, -1);
  return path;
}

function safeDecode(part) {
  try {
    return decodeURIComponent(part);
  } catch (err) {
    return part;
  }
}

function searchDocuments(snapshot, query) {
  const needle = query.toLowerCase();
  const index = (snapshot.searchIndex && snapshot.searchIndex.documents) || [];
  const results = [];
  for (const doc of index) {
    const hit =
      String(doc.title || "").toLowerCase().includes(needle) ||
      String(doc.summary || "").toLowerCase().includes(needle) ||
      (doc.themes || []).some((theme) => String(theme).toLowerCase().includes(needle)) ||
      (doc.concepts || []).some((concept) => String(concept).toLowerCase().includes(needle));
    if (hit) {
      results.push({
        id: doc.id,
        title: doc.title,
        category: doc.category,
        strategic_weight: doc.strategic_weight,
        summary: doc.summary,
      });
    }
  }
  return results;
}

// مسیرها → پاسخ. خروجی: { payload, status }
function routeGet(snapshot, path, searchParams) {
  if (path === "/") {
    return {
      status: 200,
      payload: {
        service: "سرویس خواندنی API موتور دکترین (Worker کلاودفلر)",
        engine_version: snapshot.system && snapshot.system.version,
        snapshot_generated_at: snapshot.manifest && snapshot.manifest.generated_at,
        read_only: true,
        note: "این Worker فقط عکس JSON مسیرهای خواندنی را سرو می‌کند؛ مسیرهای نوشتن و وب‌هوک روی doctrine_api.py می‌مانند.",
        routes: READ_ROUTES,
      },
    };
  }

  if (path === "/api/system") return { status: 200, payload: snapshot.system };
  if (path === "/api/evidence-chain") return { status: 200, payload: snapshot.evidenceChain };
  if (path === "/api/documents") return { status: 200, payload: snapshot.documents };
  if (path === "/api/patterns") return { status: 200, payload: snapshot.patterns };
  if (path === "/api/plugins") return { status: 200, payload: snapshot.plugins };

  if (path === "/api/roadmap") {
    const phase = searchParams.get("phase");
    if (phase) {
      const roadmap = snapshot.roadmap || {};
      const chosen = roadmap[phase] || roadmap.phase1;
      if (chosen) {
        return { status: 200, payload: { phase: chosen.name, phase_key: roadmap[phase] ? phase : "phase1", actions: chosen.actions || [] } };
      }
    }
    return { status: 200, payload: snapshot.roadmap };
  }

  if (path === "/api/skills") {
    const status = searchParams.get("status");
    const all = snapshot.skills || {};
    if (status) {
      const skills = (all.skills || []).filter((s) => s && s.status === status);
      return { status: 200, payload: { filter: status, count: skills.length, skills } };
    }
    return { status: 200, payload: all };
  }

  if (path === "/api/search") {
    const query = (searchParams.get("q") || "").trim();
    if (!query) {
      return { status: 200, payload: { error: "پارامتر q الزامی است", example: "/api/search?q=تمدن" } };
    }
    const results = searchDocuments(snapshot, query);
    return { status: 200, payload: { query, count: results.length, results } };
  }

  let match = path.match(/^\/api\/documents\/([^/]+)$/);
  if (match) {
    const id = safeDecode(match[1]);
    const doc = (snapshot.documentDetails || {})[id];
    if (!doc) return { status: 404, payload: { error: "سند یافت نشد", id } };
    return { status: 200, payload: doc };
  }

  match = path.match(/^\/api\/patterns\/([^/]+)$/);
  if (match) {
    const id = safeDecode(match[1]);
    const pattern = (snapshot.patternDetails || {})[id];
    if (!pattern) return { status: 404, payload: { error: "الگو یافت نشد", id } };
    return { status: 200, payload: pattern };
  }

  match = path.match(/^\/api\/status\/([^/]+)$/);
  if (match) {
    const id = safeDecode(match[1]);
    return {
      status: 404,
      payload: {
        error: `وظیفه ${id} یافت نشد`,
        note: "وضعیت وظیفه‌های ناهمگام فقط روی سرور doctrine_api.py نگه داشته می‌شود؛ این Worker فقط خواندنی و بی‌حالت است.",
      },
    };
  }

  return { status: 404, payload: { error: "مسیر یافت نشد", routes: "/" } };
}

// نقطهٔ ورود اصلی: (Request, snapshot) → Response
export function handleRequest(request, snapshot) {
  const url = new URL(request.url);
  const method = (request.method || "GET").toUpperCase();
  const origin = request.headers.get("Origin") || "";
  const requestHost = url.host;

  if (method === "OPTIONS") return preflightResponse(origin, requestHost);

  if (!READ_METHODS.has(method)) {
    return jsonResponse(
      {
        error: `روش ${method} روی این Worker پشتیبانی نمی‌شود؛ این سرویس فقط خواندنی است.`,
        read_only: true,
        hint: "مسیرهای نوشتن (POST/PUT) و وب‌هوک ورودی روی سرویس doctrine_api.py می‌مانند.",
      },
      405,
      origin,
      { Allow: "GET, HEAD, OPTIONS" },
      requestHost
    );
  }

  const path = normalizePath(url.pathname);
  const result = routeGet(snapshot, path, url.searchParams);
  if (method === "HEAD") {
    const response = jsonResponse(result.payload, result.status, origin, null, requestHost);
    return new Response(null, { status: response.status, headers: response.headers });
  }
  return jsonResponse(result.payload, result.status, origin, null, requestHost);
}

export function createApp(snapshot) {
  return {
    fetch(request) {
      return handleRequest(request, snapshot);
    },
  };
}
