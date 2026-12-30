// تست Worker خواندنی «API موتور دکترین» — بدون Cloudflare و بدون شبکه.
// اجرا: node tests/test_worker_app.mjs
//
// دو لایه آزموده می‌شود:
//  ۱) منطق worker/src/app.mjs با عکس JSON واقعی worker/data/
//  ۲) خودِ بستهٔ دیپلوی (worker/dist) که با worker/bundle.py ساخته و در Node ایمپورت می‌شود
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath, pathToFileURL } from "node:url";
import { handleRequest, ALLOWED_ORIGINS } from "../worker/src/app.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(here, "..");
const dataDir = path.join(root, "worker", "data");

function readJson(rel) {
  return JSON.parse(fs.readFileSync(path.join(dataDir, rel), "utf8"));
}

function loadSnapshot() {
  const documents = readJson("documents.json");
  const patternIds = fs.readdirSync(path.join(dataDir, "patterns")).filter((n) => n.endsWith(".json")).map((n) => n.slice(0, -5)).sort();
  const snapshot = {
    manifest: readJson("manifest.json"),
    system: readJson("system.json"),
    evidenceChain: readJson("evidence-chain.json"),
    documents,
    documentDetails: Object.fromEntries(documents.documents.map((d) => [d.id, readJson(`documents/${d.id}.json`)])),
    patterns: readJson("patterns.json"),
    patternDetails: Object.fromEntries(patternIds.map((id) => [id, readJson(`patterns/${id}.json`)])),
    roadmap: readJson("roadmap.json"),
    skills: readJson("skills.json"),
    plugins: readJson("plugins.json"),
    searchIndex: { documents: readJson("search-index.json") },
  };
  return snapshot;
}

const snapshot = loadSnapshot();
const LIVE = "https://persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev";

function call(method, urlPath, headers = {}) {
  return handleRequest(new Request("https://worker.test" + urlPath, { method, headers }), snapshot);
}

let failures = 0;
async function t(name, fn) {
  try { await fn(); console.log("  ✓", name); }
  catch (e) { failures++; console.error("  ✗", name, "→", e.message); }
}

console.log("Worker خواندنی API موتور دکترین");

await t("GET /api/evidence-chain → ۵ ادعا، ۴ مستند، ۱ نیازمند بازبینی، ۲ واقعیت تأییدشده", async () => {
  const res = call("GET", "/api/evidence-chain");
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("content-type"), "application/json; charset=utf-8");
  assert.match(res.headers.get("cache-control") || "", /max-age=60/);
  const body = await res.json();
  assert.equal(body.claims.length, 5);
  assert.equal(body.summary.claims_documented, 4);
  assert.equal(body.summary.claims_needing_review, 1);
  assert.equal(body.summary.verified_facts, 2);
  const documented = body.claims.filter((c) => !c.needs_review).length;
  assert.equal(documented, 4);
  const fifth = body.claims[4];
  assert.equal(fifth.needs_review, true, "ادعای پنجم باید نیازمند بازبینی بماند");
});

await t("GET /api/system → ۲۰۰ و نسخهٔ موتور", async () => {
  const res = call("GET", "/api/system");
  assert.equal(res.status, 200);
  const body = await res.json();
  assert.ok(body.version, "نسخه در پاسخ نیست");
  assert.equal(body.api_service.includes("Worker"), true);
});

await t("GET /api/documents و /api/documents/{id} → ۲۰۰", async () => {
  const list = await call("GET", "/api/documents").json();
  assert.equal(list.count, 15);
  const first = list.documents[0].id;
  const detail = call("GET", `/api/documents/${first}`);
  assert.equal(detail.status, 200);
  const body = await detail.json();
  assert.ok(body.document || body.id, "جزئیات سند خالی است");
});

await t("سند ناشناس → ۴۰۴ JSON", async () => {
  const res = call("GET", "/api/documents/doc-999");
  assert.equal(res.status, 404);
  assert.equal((await res.json()).error, "سند یافت نشد");
});

await t("GET /api/patterns و /api/patterns/pattern-001 → ۲۰۰", async () => {
  const list = await call("GET", "/api/patterns").json();
  assert.equal(list.count, 3);
  const one = call("GET", "/api/patterns/pattern-001");
  assert.equal(one.status, 200);
  assert.ok((await one.json()).pattern);
  assert.equal(call("GET", "/api/patterns/nope").status, 404);
});

await t("GET /api/roadmap (?phase=) و /api/skills (?status=) و /api/plugins", async () => {
  const roadmap = await call("GET", "/api/roadmap").json();
  assert.ok(roadmap.phase1 && roadmap.phase2 && roadmap.phase3);
  const phase = await call("GET", "/api/roadmap?phase=phase2").json();
  assert.equal(phase.phase_key, "phase2");
  const skills = await call("GET", "/api/skills").json();
  assert.ok(Array.isArray(skills.skills) && skills.skills.length > 0);
  const ready = await call("GET", "/api/skills?status=" + encodeURIComponent("آماده")).json();
  assert.ok(ready.count > 0 && ready.skills.every((s) => s.status === "آماده"));
  const plugins = await call("GET", "/api/plugins").json();
  assert.ok(plugins.total > 0);
});

await t("GET /api/search?q=تمدن → همان نتیجهٔ جست‌وجوی زیررشته‌ای پایتون", async () => {
  const res = call("GET", "/api/search?q=" + encodeURIComponent("تمدن"));
  assert.equal(res.status, 200);
  const body = await res.json();
  assert.equal(body.query, "تمدن");
  assert.ok(body.count > 0);
  assert.equal(body.results.length, body.count);
  assert.ok(body.results.every((r) => r.id && r.title && "strategic_weight" in r));
  const empty = await call("GET", "/api/search").json();
  assert.ok(empty.error, "بدون q باید خطای راهنما بدهد");
});

await t("GET /api/status/{id} → ۴۰۴ تمیز (Worker بی‌حالت است)", async () => {
  const res = call("GET", "/api/status/task-00001");
  assert.equal(res.status, 404);
  const body = await res.json();
  assert.match(body.error, /یافت نشد/);
});

await t("مسیرهای نوشتن و وب‌هوک → ۴۰۵ JSON (POST/PUT/PATCH/DELETE)", async () => {
  for (const [method, urlPath] of [
    ["POST", "/api/evaluate"],
    ["POST", "/api/webhooks/inbound"],
    ["PUT", "/api/documents/doc-001"],
    ["PATCH", "/api/plugins"],
    ["DELETE", "/api/documents"],
  ]) {
    const res = call(method, urlPath);
    assert.equal(res.status, 405, `${method} ${urlPath} باید ۴۰۵ باشد`);
    assert.equal(res.headers.get("allow"), "GET, HEAD, OPTIONS");
    const body = await res.json();
    assert.ok(body.error && body.read_only === true);
    assert.match(body.hint, /doctrine_api\.py/);
  }
});

await t("مسیر ناشناس → ۴۰۴ JSON", async () => {
  const res = call("GET", "/api/does-not-exist");
  assert.equal(res.status, 404);
  assert.equal((await res.json()).error, "مسیر یافت نشد");
});

await t("CORS: origin مجاز (GitHub Pages، qd.je، workers.dev، لوکال) هدر می‌گیرد", async () => {
  for (const origin of [
    "https://masoudshafizadeh028-dev.github.io",
    "https://pershiaa.qd.je",
    "https://www.pershiaa.qd.je",
    LIVE,
    "http://127.0.0.1:8000",
    "http://localhost:8000",
  ]) {
    assert.ok(ALLOWED_ORIGINS.includes(origin), `origin مجاز نیست: ${origin}`);
    const res = call("GET", "/api/system", { Origin: origin });
    assert.equal(res.headers.get("access-control-allow-origin"), origin);
    assert.equal(res.headers.get("vary"), "Origin");
  }
});

await t("CORS: نشانی جدید workers.dev (با www) و مشتق از میزبان درخواست مجاز است", async () => {
  for (const origin of [LIVE, LIVE.replace("https://", "https://www.")]) {
    assert.ok(ALLOWED_ORIGINS.includes(origin), `origin جدید باید صریح در فهرست باشد: ${origin}`);
    const res = call("GET", "/api/system", { Origin: origin });
    assert.equal(res.headers.get("access-control-allow-origin"), origin);
  }
  // مشتق از میزبان درخواست: هر میزبانی که Worker روی آن اجرا شود، Origin هم‌میزبان خود را مجاز می‌کند
  const otherHost = "https://persiaa-doctrine-api.other-subdomain.workers.dev";
  const self = handleRequest(new Request(otherHost + "/api/system", { headers: { Origin: otherHost } }), snapshot);
  assert.equal(self.headers.get("access-control-allow-origin"), otherHost, "workers.dev خودِ میزبان اجرا مشتق شود");
  const foreign = handleRequest(new Request(LIVE + "/api/system", { headers: { Origin: otherHost } }), snapshot);
  assert.equal(foreign.headers.get("access-control-allow-origin"), null, "workers.dev غریبه نباید مجاز شود");
});

await t("CORS: origin نامجاز و Origin: null هدر نمی‌گیرند", async () => {
  for (const origin of ["https://evil.example", "https://masoudshafizadeh028-dev.github.io.evil.test", "null", ""]) {
    const res = call("GET", "/api/system", origin ? { Origin: origin } : {});
    assert.equal(res.headers.get("access-control-allow-origin"), null, `نباید برای ${JSON.stringify(origin)} هدر بدهد`);
    assert.equal(res.headers.get("vary"), "Origin");
  }
  assert.ok(!ALLOWED_ORIGINS.includes("null"), "Origin null هرگز در فهرست مجاز نباشد");
});

await t("OPTIONS پیش‌پرواز: مجاز → ۲۰۴ با متدها؛ نامجاز → بدون هدر CORS", async () => {
  const ok = call("OPTIONS", "/api/evidence-chain", { Origin: "https://masoudshafizadeh028-dev.github.io" });
  assert.equal(ok.status, 204);
  assert.equal(ok.headers.get("access-control-allow-origin"), "https://masoudshafizadeh028-dev.github.io");
  assert.match(ok.headers.get("access-control-allow-methods"), /GET/);
  const bad = call("OPTIONS", "/api/evidence-chain", { Origin: "https://evil.example" });
  assert.equal(bad.status, 204);
  assert.equal(bad.headers.get("access-control-allow-origin"), null);
});

await t("HEAD → همان هدرها بدون بدنه", async () => {
  const res = call("HEAD", "/api/evidence-chain", { Origin: "https://masoudshafizadeh028-dev.github.io" });
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("access-control-allow-origin"), "https://masoudshafizadeh028-dev.github.io");
  assert.equal((await res.text()).length, 0);
});

await t("عکس فقط مسیرهای GET دارد (هیچ نوشتن/وب‌هوکی در manifest نیست)", async () => {
  const manifest = snapshot.manifest;
  assert.equal(manifest.read_only, true);
  assert.ok(manifest.routes.length >= 10);
  assert.ok(manifest.routes.every((r) => r.method === "GET"));
  assert.ok(!manifest.routes.some((r) => r.path.includes("webhook") || r.path.includes("evaluate")));
  assert.equal(manifest.counts.claims, 5);
  assert.equal(manifest.counts.claims_documented, 4);
  assert.equal(manifest.counts.claims_needing_review, 1);
  assert.equal(manifest.counts.verified_facts, 2);
});

await t("بستهٔ دیپلوی (worker/bundle.py) در Node اجرا می‌شود و همان پاسخ را می‌دهد", async () => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "persiaa-worker-"));
  const out = path.join(tmpDir, "persiaa-doctrine-api.mjs");
  execFileSync("python3", [path.join(root, "worker", "bundle.py"), "--out", out], { cwd: root, stdio: "pipe" });
  const mod = await import(pathToFileURL(out).href);
  assert.equal(typeof mod.default.fetch, "function");
  const res = await mod.default.fetch(new Request("https://worker.test/api/evidence-chain", { headers: { Origin: LIVE } }));
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("access-control-allow-origin"), LIVE);
  const body = await res.json();
  assert.equal(body.claims.length, 5);
  assert.equal(body.summary.needs_review ?? body.summary.claims_needing_review, 1);
  const post = await mod.default.fetch(new Request("https://worker.test/api/evaluate", { method: "POST", body: "{}" }));
  assert.equal(post.status, 405);
  fs.rmSync(tmpDir, { recursive: true, force: true });
});

if (failures) {
  console.error(`\n${failures} تست شکست خورد`);
  process.exit(1);
}
console.log("\n✅ همهٔ تست‌های Worker خواندنی سبز شد");
