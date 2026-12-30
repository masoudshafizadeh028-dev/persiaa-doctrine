// [رفع P2 بازبینی Codex روی PR #4] تست رفتار دکمهٔ «دریافت از API» در تب «زنجیرهٔ شواهد»
// اجرا: node tests/test_evidence_file_origin.mjs
// باگ: وقتی doctrine_app.html مستقیم از file:// باز می‌شد، fetch به http://127.0.0.1:8000
// با Origin: null می‌رفت، مرورگر پاسخ را بلاک می‌کرد و تب بی‌صدا دادهٔ تعبیه‌شده را نشان می‌داد.
// رفع: نگهبان location.protocol === "file:" پیام فارسی روشن نشان می‌دهد و هیچ fetchی نمی‌فرستد.
//
// روش: خودِ تابع fetchChain از doctrine_app.html تولیدشده استخراج و با location/fetch/DOM
// ساختگی اجرا می‌شود — بدون مرورگر و بدون شبکه.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const htmlPath = path.join(here, "..", "doctrine_app.html");
const html = fs.readFileSync(htmlPath, "utf8");

// ── استخراج تابع fetchChain با تطبیق آکولاد (با پرش از رشته‌ها) ──
function extractFunction(source, signature) {
  const start = source.indexOf(signature);
  assert.notEqual(start, -1, `تابع پیدا نشد: ${signature}`);
  let i = source.indexOf("{", start);
  let depth = 0;
  let quote = null;
  for (; i < source.length; i++) {
    const ch = source[i];
    if (quote) {
      if (ch === "\\") { i++; continue; }
      if (ch === quote) quote = null;
      continue;
    }
    if (ch === '"' || ch === "'" || ch === "`") { quote = ch; continue; }
    if (ch === "{") depth++;
    else if (ch === "}") {
      depth--;
      if (depth === 0) return source.slice(start, i + 1);
    }
  }
  throw new Error("انتهای تابع پیدا نشد");
}

const msgMatch = html.match(/const FILE_ORIGIN_MSG=("[^"]*");/);
assert.ok(msgMatch, "ثابت FILE_ORIGIN_MSG در داشبورد نیست");
const fetchChainSrc = extractFunction(html, "async function fetchChain(){");
const snapMatch = html.match(/const SNAPSHOT_PATH=("[^"]*");/);
assert.ok(snapMatch, "ثابت SNAPSHOT_PATH در داشبورد نیست");
function makeHarness(protocol, fetchImpl, { snapshotPath = JSON.parse(snapMatch[1]), loc = null } = {}) {
  const classes = new Set();
  const statusEl = {
    textContent: "",
    classList: {
      add: (c) => classes.add(c),
      remove: (c) => classes.delete(c),
      contains: (c) => classes.has(c),
    },
  };
  const calls = [];
  const fetch = (...args) => { calls.push(args); return fetchImpl(...args); };
  const rendered = [];
  const toasts = [];
  const DATA = { evidence_chain: { claims: [], summary: {}, steps: [] } };
  const location = loc || {
    protocol,
    origin: protocol === "file:" ? "null" : "http://127.0.0.1:8000",
    hostname: protocol === "file:" ? "" : "127.0.0.1",
    search: "",
    href: protocol === "file:"
      ? "file:///workspace/doctrine_app.html"
      : "http://127.0.0.1:8000/doctrine_app.html",
  };
  // apiCandidates واقعی از HTML تولیدشده (نه استاب) تا رفتار http:// واقعی آزموده شود
  const blockStart = html.indexOf("const LIVE_API_URL=");
  const blockEnd = html.indexOf("const FILE_ORIGIN_MSG=");
  assert.ok(blockStart !== -1 && blockEnd > blockStart, "بلوک انتخاب نشانی API در HTML پیدا نشد");
  const apiCandidates = new Function("location", "apiInput", "URLSearchParams",
    `${html.slice(blockStart, blockEnd)}\nreturn apiCandidates;`)(location, null, URLSearchParams);
  const build = new Function(
    "location", "fetch", "statusEl", "DATA", "renderAll", "toast", "fa",
    "apiCandidates", "FILE_ORIGIN_MSG", "SNAPSHOT_PATH",
    `${fetchChainSrc}\nreturn fetchChain;`,
  );
  const fetchChain = build(
    location, fetch, statusEl, DATA,
    (d) => rendered.push(d), (m) => toasts.push(m), (n) => String(n),
    apiCandidates, JSON.parse(msgMatch[1]), snapshotPath,
  );
  return { fetchChain, statusEl, classes, calls, rendered, toasts };
}

let failures = 0;
async function t(name, fn) {
  try { await fn(); console.log("  ✓", name); }
  catch (e) { failures++; console.error("  ✗", name, "→", e.message); }
}

console.log("P2: دکمهٔ «دریافت از API» در file:// و http://");

await t("file:// → هیچ fetchی نمی‌فرستد و پیام راهنما را نشان می‌دهد", async () => {
  const h = makeHarness("file:", async () => {
    throw new Error("نباید در file:// فراخوانی شود");
  });
  await h.fetchChain();
  assert.equal(h.calls.length, 0, "fetch نباید در file:// صدا زده شود");
  assert.equal(h.rendered.length, 0, "نباید بی‌صدا به دادهٔ تعبیه‌شده برگردد");
  assert.equal(h.statusEl.textContent, JSON.parse(msgMatch[1]));
  assert.match(h.statusEl.textContent, /file:\/\//);
  assert.match(h.statusEl.textContent, /http:\/\/127\.0\.0\.1:8000/);
  assert.match(h.statusEl.textContent, /مسدود/);
  assert.ok(!h.statusEl.textContent.includes("در حال دریافت"), "نباید در حالت «در حال دریافت» بماند");
  assert.ok(h.classes.has("ev-file-warn"), "کلاس هشدار باید افزوده شود");
  assert.equal(h.toasts.length, 1, "پیام کوتاه toast هم باید بیاید");
});

await t("file:// → دکمه همچنان قابل کلیک است و هر بار پیام را نشان می‌دهد", async () => {
  const h = makeHarness("file:", async () => { throw new Error("no fetch"); });
  await h.fetchChain();
  await h.fetchChain();
  assert.equal(h.calls.length, 0);
  assert.equal(h.statusEl.textContent, JSON.parse(msgMatch[1]));
});

await t("http:// → رفتار قبلی: fetch به /api/evidence-chain و نمایش دادهٔ زنده", async () => {
  const payload = { claims: [{ statement: "ادعای آزمون" }], summary: { total_claims: 1 } };
  const h = makeHarness("http:", async (url) => ({
    ok: true,
    status: 200,
    json: async () => payload,
    _url: url,
  }));
  await h.fetchChain();
  assert.equal(h.calls.length, 1, "باید دقیقاً یک fetch بفرستد");
  assert.equal(h.calls[0][0], "/api/evidence-chain");
  assert.equal(h.rendered.length, 1);
  assert.deepEqual(h.rendered[0], payload);
  assert.match(h.statusEl.textContent, /API زنده/);
  assert.ok(!h.classes.has("ev-file-warn"), "در http کلاس هشدار نباید باشد");
});

await t("http:// با API خاموش → رفتار قبلی: بازگشت به دادهٔ آفلاین با پیام", async () => {
  const h = makeHarness("http:", async () => ({ ok: false, status: 503, json: async () => ({}) }));
  await h.fetchChain();
  assert.equal(h.calls.length, 1);
  assert.equal(h.rendered.length, 1, "باید دادهٔ تعبیه‌شده دوباره رندر شود");
  assert.match(h.statusEl.textContent, /API در دسترس نیست/);
});

const SITE_LOC = {
  protocol: "https:",
  origin: "https://pershiaa.qd.je",
  hostname: "pershiaa.qd.je",
  search: "",
  href: "https://pershiaa.qd.je/doctrine/",
};
await t("دامنهٔ pershiaa.qd.je: API فیلتر/خاموش → پشتیبان JSON همین میزبان", async () => {
  const payload = { claims: [{ statement: "ادعای ثابت" }], summary: { total_claims: 1 } };
  const seen = [];
  const h = makeHarness("https:", async (url) => {
    seen.push(String(url));
    if (String(url).includes("workers.dev")) throw new Error("blocked");
    return { ok: true, status: 200, json: async () => payload };
  }, { loc: SITE_LOC });
  await h.fetchChain();
  assert.equal(seen.length, 2, "اول API زنده، بعد نسخهٔ ثابت");
  assert.match(seen[0], /workers\.dev\/api\/evidence-chain$/);
  assert.match(seen[1], /\/data\/evidence-chain\.json$/);
  assert.equal(h.rendered.length, 1);
  assert.deepEqual(h.rendered[0], payload);
  assert.match(h.statusEl.textContent, /نسخهٔ ثابت همین میزبان/);
  assert.ok(!h.statusEl.textContent.includes("API در دسترس نیست"));
});
await t("نسخهٔ ثابت هم نبود → دادهٔ آفلاین با پیام", async () => {
  const h = makeHarness("https:", async () => ({ ok: false, status: 404, json: async () => ({}) }), { loc: SITE_LOC });
  await h.fetchChain();
  assert.equal(h.calls.length, 2);
  assert.equal(h.rendered.length, 1);
  assert.match(h.statusEl.textContent, /API در دسترس نیست/);
});
if (failures) {
  console.error(`\n${failures} تست شکست خورد`);
  process.exit(1);
}
console.log("\n✅ همهٔ تست‌های file:// سبز شد");
