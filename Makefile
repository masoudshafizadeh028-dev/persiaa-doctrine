# منظومه دکترین — کارخانه نرم‌افزاری خودکار
# هر کار روزانه = یک فرمان. نسخه: 6.2.0

PY      ?= python3
ENGINE   = doctrine_engine.py
DATA     = doctrine_data.json
DASH     = doctrine_app.html

.DEFAULT_GOAL := verify
.PHONY: verify test selftest node-test dashboard worker-snapshot worker-bundle fuzz api release clean stats

## ─── درگاه کیفیت (قبل از هر کامیت) ───────────────────────────────
verify: selftest test node-test dashboard ## همه: خودتست + تست‌ها + داشبورد
	@echo "──────────────────────────────────────"
	@echo "✅ verify کامل: selftest + pytest + node + dashboard"

selftest: $(ENGINE) $(DATA) ## خودآزمایی ۵۱ ارزیابی موتور
	$(PY) $(ENGINE) --selftest | tail -2

test: $(ENGINE) $(DATA) ## تست‌های property و ناوردایی (pytest + hypothesis)
	$(PY) -m pytest tests/ -q

node-test: $(DASH) ## تست‌های سمت JS (store، دکمهٔ API داشبورد، Worker خواندنی)
	node tests/test_store_js.mjs
	node tests/test_evidence_file_origin.mjs
	node tests/test_dashboard_api_base.mjs
	node tests/test_worker_app.mjs

dashboard: $(ENGINE) $(DATA) build_app.py ## بازساخت داشبورد خودکفا
	$(PY) build_app.py

worker-snapshot: $(ENGINE) $(DATA) doctrine_api.py ## بازساخت عکس JSON خواندنی Worker
	$(PY) worker/build_snapshot.py

worker-bundle: worker-snapshot ## بسته‌بندی تک‌فایلی Worker برای کلاودفلر
	$(PY) worker/bundle.py

## ─── عمق بیشتر ──────────────────────────────────────────────────
fuzz: $(ENGINE) $(DATA) ## فازی سنگین: ۸۰۰ نمونه به‌جای پیش‌فرض
	$(PY) tests/fuzz.py

api: $(ENGINE) ## سرور API روی 127.0.0.1:8000
	$(PY) doctrine_api.py --host 127.0.0.1 --port 8000

stats: ## متریک‌های سلامت کد (شکایت‌ها/بدهی)
	@$(PY) - <<'EOF'
	import json
	r = json.load(open("complaints.json", encoding="utf-8"))
	m = r["_meta"]
	print(f"شکایت‌ها: {m['total_complaints']} (رفع {m['fixed']} / باز {m['open']} / جزئی {m['partial']})")
	src = open("doctrine_engine.py", encoding="utf-8").read()
	print(f"موتور: {src.count(chr(10))} خط | داده: {round(__import__('os').path.getsize('doctrine_data.json')/1024)}KB JSON")
	EOF

## ─── انتشار ─────────────────────────────────────────────────────
release: verify ## کامیت+پush با پیام نسخه؛ USAGE: make release v=v6.2.1
	@if [ -z "$(v)" ]; then echo "استفاده: make release v=v6.2.1"; exit 1; fi
	git add -A
	git commit -m "$(v): verify سبز ($(shell date +%F))" || true
	git push origin HEAD
	@echo "🚀 $(v) منتشر شد"

clean: ## پاک‌سازی موقت‌ها
	rm -rf .pytest_cache tests/__pycache__ /tmp/api.log
