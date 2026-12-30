// تست انتخاب نشانی API در داشبورد: «دریافت از API» کجا را صدا می‌زند؟
// اجرا: node tests/test_dashboard_api_base.mjs
//
// قاعدهٔ مورد انتظار:
//  - داشبورد روی میزبان محلی (127.0.0.1 / localhost) → همان origin محلی (رشتهٔ خالی + /api/evidence-chain)
//  - داشبورد روی GitHub Pages یا هر میزبان غیرمحلی → نشانی زندهٔ Worker (LIVE_API_URL در build_app.py)
//  - بازنویسی با ?api= در URL یا متن کادر «نشانی API» → همان مقدار کاربر
//  - file:// → همچنان http://127.0.0.1:8000 (و fetchChain در file:// هیچ fetchی نمی‌فرستد؛ تست جدا)
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(here, "..");
const html = fs.readFileSync(path.join(root, "doctrine_app.html"), "utf8");
const buildPy = fs.readFileSync(path.join(root, "build_app.py"), "utf8");

// نشانی زنده باید در build_app.py تک‌منبع باشد و در HTML تولیدشده هم بنشیند
const pyUrl = buildPy.match(/^LIVE_API_URL = "([^"]+)"/m);
assert.ok(pyUrl, "ثابت LIVE_API_URL در build_app.py پیدا نشد");
const LIVE = pyUrl[1];
assert.match(LIVE, /^https:\/\/persiaa-doctrine-api\.[a-z0-9-]+\.workers\.dev$/, "نشانی زنده باید دامنهٔ workers.dev همان Worker باشد");
const htmlUrl = html.match(/const LIVE_API_URL="([^"]+)";/);
assert.ok(htmlUrl, "LIVE_API_URL در doctrine_app.html نیست؛ build_app.py را اجرا کنید");
assert.equal(htmlUrl[1], LIVE, "نشانی HTML با build_app.py یکی نیست");
assert.ok(!html.includes("__LIVE_API_URL__"), "جای‌نگهدار __LIVE_API_URL__ پر نشده است");

// استخراج بلوک واقعی انتخاب نشانی از HTML تولیدشده (نه بازنویسی دستی آن)
const start = html.indexOf("const LIVE_API_URL=");
const end = html.indexOf("const FILE_ORIGIN_MSG=");
assert.ok(start !== -1 && end > start, "بلوک انتخاب نشانی API در HTML پیدا نشد");
const block = html.slice(start, end);
assert.ok(block.includes("function apiCandidates()"), "apiCandidates در بلوک نیست");
assert.ok(block.includes("function defaultApiBase()"), "defaultApiBase در بلوک نیست");

function makeSelector({ protocol = "https:", origin = "https://masoudshafizadeh028-dev.github.io", hostname = "masoudshafizadeh028-dev.github.io", search = "", inputValue = "" } = {}) {
  const location = { protocol, origin, hostname, search };
  const apiInput = { value: inputValue };
  const factory = new Function("location", "apiInput", "URLSearchParams", `${block}\nreturn { apiCandidates, defaultApiBase, LIVE_API_URL };`);
  return factory(location, apiInput, URLSearchParams);
}

let failures = 0;
const t = (name, fn) => {
  try { fn(); console.log("  ✓", name); }
  catch (e) { failures++; console.error("  ✗", name, "→", e.message); }
};

console.log("انتخاب نشانی API داشبورد (LIVE_API_URL = " + LIVE + ")");

t("GitHub Pages → نشانی زندهٔ Worker", () => {
  const s = makeSelector();
  assert.deepEqual(s.apiCandidates(), [LIVE]);
  assert.equal(s.defaultApiBase(), LIVE);
});

t("میزبان محلی 127.0.0.1:8000 → همان origin (پیش‌فرض قبلی)", () => {
  const s = makeSelector({ origin: "http://127.0.0.1:8000", hostname: "127.0.0.1" });
  assert.deepEqual(s.apiCandidates(), [""]);
  assert.equal(s.defaultApiBase(), "http://127.0.0.1:8000");
});

t("localhost:8000 → همان origin", () => {
  const s = makeSelector({ origin: "http://localhost:8000", hostname: "localhost" });
  assert.deepEqual(s.apiCandidates(), [""]);
  assert.equal(s.defaultApiBase(), "http://localhost:8000");
});

t("دامنهٔ pershiaa.qd.je (میزبان غیرمحلی) → نشانی زندهٔ Worker", () => {
  const s = makeSelector({ origin: "https://pershiaa.qd.je", hostname: "pershiaa.qd.je" });
  assert.deepEqual(s.apiCandidates(), [LIVE]);
});

t("بازنویسی با ?api= در URL (اسلش انتهایی حذف می‌شود)", () => {
  const s = makeSelector({ search: "?api=https://example.test/api///" });
  assert.deepEqual(s.apiCandidates(), ["https://example.test/api"]);
  assert.equal(s.defaultApiBase(), LIVE, "پیش‌فرض جای‌نگهدار نباید عوض شود");
});

t("بازنویسی با متن کادر نشانی API (اولویت بر ?api= و پیش‌فرض)", () => {
  const s = makeSelector({ search: "?api=https://from-query.test", inputValue: " https://typed.test/ " });
  assert.deepEqual(s.apiCandidates(), ["https://typed.test"]);
});

t("?api= روی میزبان محلی هم اعمال می‌شود", () => {
  const s = makeSelector({ origin: "http://127.0.0.1:8000", hostname: "127.0.0.1", search: "?api=" + encodeURIComponent(LIVE) });
  assert.deepEqual(s.apiCandidates(), [LIVE]);
});

t("file:// → نشانی محلی 127.0.0.1:8000 (گارد file:// در fetchChain دست‌نخورده)", () => {
  const s = makeSelector({ protocol: "file:", origin: "null", hostname: "", search: "" });
  assert.deepEqual(s.apiCandidates(), ["http://127.0.0.1:8000"]);
  assert.equal(s.defaultApiBase(), "http://127.0.0.1:8000");
});

t("پشتیبان ثابت کنار داشبورد تعریف شده است (data/evidence-chain.json)", () => {
  assert.ok(html.includes('const SNAPSHOT_PATH="data/evidence-chain.json";'), "SNAPSHOT_PATH در HTML نیست");
  const snap = fs.readFileSync(path.join(root, "worker", "data", "evidence-chain.json"), "utf8");
  const j = JSON.parse(snap);
  assert.ok(Array.isArray(j.claims) && j.summary, "فایل ثابت ساختار پاسخ evidence-chain را ندارد");
});
t("fetchChain همچنان گارد file:// دارد و base+مسیر را می‌سازد", () => {
  assert.ok(html.includes('if(location.protocol==="file:")'), "گارد file:// از fetchChain حذف شده");
  assert.ok(html.includes('fetch(base+"/api/evidence-chain"'), "ساخت نشانی از base عوض شده");
});

if (failures) {
  console.error(`\n${failures} تست شکست خورد`);
  process.exit(1);
}
console.log("\n✅ همهٔ تست‌های انتخاب نشانی API سبز شد");
