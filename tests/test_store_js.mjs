// [بولت ۴ — باگ B9] تست property برای store در opaque origin
// اجرا: node tests/test_store_js.mjs
// باگ تاریخی: در iframe با origin مبهم (sandbox)، دسترسی به localStorage
// SecurityError می‌داد و کل داشبورد می‌خوابید. رفع: پوشش try/catch + fallback حافظه.
//
// روش: تعریف store (عین تعریف در doctrine_app.html) با localStorage ساختگی که
// پرتاب exception می‌کند — شبیه‌سازی opaque origin — و تست این ناوردایی:
//   «هیچ متد store هیچ‌گاه throw نمی‌کند، هر localStorage خرابی که باشد»

import assert from "node:assert/strict";

// localStorage خصیص: هر دسترسی throw می‌کند (opaque origin)
const throwingStorage = new Proxy({}, {
  get() { throw new DOMException("Access denied", "SecurityError"); },
  set() { throw new DOMException("Access denied", "SecurityError"); },
});

// localStorage نرمال مبتنی بر Map
const mapStorage = (() => {
  const m = new Map();
  return {
    setItem: (k, v) => m.set(String(k), String(v)),
    getItem: (k) => (m.has(String(k)) ? m.get(String(k)) : null),
    removeItem: (k) => m.delete(String(k)),
  };
})();

// ── تعریف عین کد داشبورد (const store = {...}) ──
function makeStore(localStorageRef) {
  const store = {
    ok: (function () {
      try {
        localStorageRef.setItem("__t", "1");
        localStorageRef.removeItem("__t");
        return true;
      } catch (e) { return false; }
    })(),
    get(k) {
      if (!store.ok) return null;
      try { return localStorageRef.getItem(k); } catch (e) { return null; }
    },
    set(k, v) {
      if (!store.ok) return false;
      try { localStorageRef.setItem(k, v); return true; } catch (e) { return false; }
    },
    del(k) {
      if (!store.ok) return;
      try { localStorageRef.removeItem(k); } catch (e) { }
    },
  };
  return store;
}

let failures = 0;
const t = (name, fn) => {
  try { fn(); console.log("  ✓", name); }
  catch (e) { failures++; console.error("  ✗", name, "→", e.message); }
};

console.log("B9: store در opaque origin");

// N1: با localStorage پرتاب‌کننده، هیچ متدی throw نمی‌کند
t("N1: ساخت store در opaque origin بدون exception", () => {
  const s = makeStore(throwingStorage);
  assert.equal(s.ok, false);
});

t("N2: get/set/del در opaque origin هرگز throw نمی‌کنند", () => {
  const s = makeStore(throwingStorage);
  assert.doesNotThrow(() => { s.set("k", "v"); });
  assert.doesNotThrow(() => { s.get("k"); });
  assert.doesNotThrow(() => { s.del("k"); });
  assert.equal(s.get("k"), null);
  assert.equal(s.set("k", "v"), false);
});

// N3: در محیط سالم رفتار عادی
t("N3: در محیط سالم set→get رفتار عادی", () => {
  const s = makeStore(mapStorage);
  assert.equal(s.ok, true);
  s.set("skills", "[1]");
  assert.equal(s.get("skills"), "[1]");
  s.del("skills");
  assert.equal(s.get("skills"), null);
});

// N4: property — مقدارهای دلخواه JSON-compatible دور-برگردان
const values = ["", "0", "null", "undefined", '{"a":[1,2,{}]}', "متن فارسی", "x".repeat(5000),
                "\\u2028\\u2029", "🔑", "line1\nline2"];
t("N4: دور-برگردان مقادیر دلخواه (10 نمونه)", () => {
  const s = makeStore(mapStorage);
  for (const v of values) {
    assert.equal(s.set("k", v), true, `set شکست خورد برای ${JSON.stringify(v)}`);
    assert.equal(s.get("k"), v, `مقدار تغییر کرد برای ${JSON.stringify(v)}`);
  }
});

// N5: نشت وضعیت بین نمونه‌ها؟ کلید a بعد از del با کلید b تداخل ندارد
t("N5: del فقط کلید خودش را می‌زند", () => {
  const s = makeStore(mapStorage);
  s.set("a", "1"); s.set("b", "2");
  s.del("a");
  assert.equal(s.get("a"), null);
  assert.equal(s.get("b"), "2");
});

// N6: تعریف store در داشبورد واقعی باید دقیقاً همین الگو باشد (هم‌ارزی ساختاری)
t("N6: داشبورد واقعی حاوی همین الگوی امن store است", async () => {
  const fs = await import("node:fs/promises");
  const path = new URL("../doctrine_app.html", import.meta.url);
  const html = await fs.readFile(path, "utf-8");
  assert.ok(/const store=\{/.test(html), "const store پیدا نشد");
  assert.ok(/localStorage\.setItem\("__t","1"\)/.test(html) || 
            /localStorage\.setItem\("__t", "1"\)/.test(html), "probe آماده نیست");
  // هر متد store باید try/catch داشته باشد
  const m = html.match(/const store=\{[\s\S]{0,700}?\};/);
  assert.ok(m, "بلوک store استخراج نشد");
  const block = m[0];
  assert.ok(block.includes("catch"), "بدون try/catch — باگ B9 بازگشته!");
});

if (failures) { console.error(`\n❌ ${failures} شکست`); process.exit(1); }
console.log("\n✅ همه ناوردایی‌های store برقرار");
