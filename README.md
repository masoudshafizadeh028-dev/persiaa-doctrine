# 🏛️ موتور دکترین — منظومه فکری و دکترین راهبردی

> **نسخه ۶.۴.۰** — سامانه تحلیلی چندلایه با معماری پلاگین قابل توسعه · کارخانه نرم‌افزاری (تست property + ناوردایی)

[![tests](https://img.shields.io/badge/selftest-51%2F51-brightgreen)]()
[![tests](https://img.shields.io/badge/tests-129%20pytest%20%2B%204%20node-green)]()
[![CI](https://img.shields.io/badge/CI-flake8%20%2B%20pytest%20%2B%20selftest-blue)]() [![python](https://img.shields.io/badge/python-3.10%2B-blue)]() [![license](https://img.shields.io/badge/license-MIT-lightgrey)]()

## 📦 چه چیزی در این مخزن است؟

| فایل | نقش |
| --- | --- |
| `doctrine_engine.py` | موتور تحلیل: ۵۵ زیرسیستم، ۵۲ نوع ارزیابی، پایگاه ۳۴ سند، درخت ۱۵۶گرهی، گراف گفتمانی ۴۰گرهی |
| `doctrine_app.html` | داشبورد یکپارچه ۱۷تبی — کاملاً خودکفا، بدون هیچ وابستگی خارجی |
| `build_app.py` | سازنده داشبورد (تولید مجدد HTML از موتور) |
| `doctrine_api.py` | سرویس API — ۵۱ مسیر، دو بک‌اند (FastAPI / stdlib) |
| `ocr_pipeline.py` | خط لوله OCR فارسی PDF (tesseract fas+eng + لایه متنی NFKC) |
| `pdf_texts.json` | پایگاه متن استخراج‌شده ۸ سند (۱۱۴ صفحه) |
| `doctrine_data.json` | داده‌های seed موتور (اسناد/درخت/گراف) — تفکیک داده از کد [v6.2]؛ ۱۹ سند تازه از پیکرهٔ رسمی rahbar.ir (doc-016 تا doc-034) [v6.3] |
| `tests/` | تست‌های property (hypothesis) + ناوردایی + تست node — ۱۲۹ pytest + ۴ node | [v6.3] |
| `Makefile` | درگاه‌های یک‌فرمانی: `make verify` / `make test` / `make release` | [v6.2] |
| `COMPLAINTS.md` | گزارش شکایت عامل‌ها + شاخص بدهی ماژول‌ها | [v6.2] |
| `CHANGELOG.md` | سیر نسخه‌ها و باگ‌ها (B1–B13) | [v6.2] |
| `tools/import_mjt_corpus.py` | ابزار ساخت پیش‌نویس سند تازه از پیکرهٔ MJT (بدون بازنویسی دادهٔ دستی) | [v6.3] |

## ✨ قابلیت‌های شاخص

- 🚀 **کامپایلر مأموریت یکپارچه** — یک درخواست → دوسیه کامل (تیم عامل + گردش‌کار مهارت + شبیه‌سازی + محتوا + تیم قرمز + داوری)
- 🧩 **معماری پلاگین** — ثبت مهارت جدید در زمان اجرا (داشبورد / API / پایتون) بدون تغییر هسته
- 🎮 **ورگیمینگ نشستی** — بازی نوبتی با منطق پاسخ دشمن، نشست‌های موازی مستقل
- 🧪 **شبیه‌ساز آبشاری ۸لایه** — شاخص وضعیت راهبردی از فشار دشمن و ظرفیت خودی
- 🔬 **اطمینان معرفتی [F]/[I]/[H]/[M]** + دفتر منبع (Source Ledger) در همه تحلیل‌ها
- 🎙️ **استودیوی محتوا** — ۱۰ قالب تولید (مقاله، پادکست، یوتیوب، کاروسل، ...)
- 🌳 **نمودار درختی ۱۵۶گرهی** + گراف‌های نیرو-جهتی قابل‌ارتقا با ذخیره‌سازی محلی
- 🤝 **تیم ۹ عاملی دیجیتال** با تخصیص خودکار مأموریت

## 🚀 شروع سریع

```bash
# درگاه کیفیت کامل (خودتست + تست‌ها + داشبورد) — پیشنهادی قبل از هر کامیت
make verify          # یا: make test / make selftest / make dashboard / make stats

# خودآزمایی (۵۱/۵۱)
python3 doctrine_engine.py --selftest

# دموی کامل موتور
python3 doctrine_engine.py

# سرویس API
pip install fastapi uvicorn   # اختیاری — بدون آن هم با stdlib اجرا می‌شود
python3 doctrine_api.py

# داشبورد: doctrine_app.html را در مرورگر باز کنید (اینترنت نمی‌خواهد)

# OCR برای PDFهای جدید
sudo apt install tesseract-ocr tesseract-ocr-fas poppler-utils
python3 ocr_pipeline.py file.pdf
```

## 🔌 نمونه API

```bash
curl -X POST localhost:8000/api/dossier \
     -H "Content-Type: application/json" \
     -d '{"request":"تحلیل تهدید و تولید پادکست","doc_id":"doc-015"}'

curl -X POST localhost:8000/api/wargame \
     -H "Content-Type: application/json" \
     -d '{"action":"play","option":"strait_drill","game":"player-1"}'
```

## 🌐 API خواندنی عمومی (Worker کلاودفلر)

نشانی زنده: <https://persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev> — Worker فقط‌خواندنی `persiaa-doctrine-api` روی حساب outlook کلاودفلر (زیردامنهٔ `masoudshafizadeh1-60f`). حساب Gmail هنوز روی `workers.dev` پاسخ ۴۰۳ می‌دهد.

```bash
curl https://persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev/api/evidence-chain
```

مسیرهای خواندنی `GET /api/evidence-chain`، `/api/system`، `/api/documents`، `/api/documents/doc-001`، `/api/search?q=...`، `/api/patterns`، `/api/roadmap`، `/api/skills` و `/api/plugins` بدون سرور خودت در دسترس‌اند؛ هر متد نوشتنی (مثل `POST /api/evaluate`) پاسخ `405` می‌گیرد و مسیرهای نوشتن روی `doctrine_api.py` می‌مانند. داشبورد `doctrine_app.html` روی GitHub Pages همین نشانی را پیش‌فرض می‌گیرد و با `?api=` قابل بازنویسی است. جزئیات Worker، CORS و بازسازی بسته: [`worker/README.md`](worker/README.md). چرا API هنوز روی `api.pershiaa.qd.je` نیست، مسعود برای انتقال دامنه به کلادفلر چه باید بکند، و جایگزین بی‌نیاز از دامنه (فایل‌های JSON کنار داشبورد روی GitHub Pages): [`docs/DOMAIN_AND_STATIC_FALLBACK_FA.md`](docs/DOMAIN_AND_STATIC_FALLBACK_FA.md).

### انتشار داشبورد روی دامنهٔ شخصی (بدون فیلتر)
داشبورد یکپارچه روی GitHub Pages مخزن `PerShiaA` در نشانی <https://pershiaa.qd.je/doctrine/> منتشر شده است؛ دامنه‌ای که در ایران باز می‌شود. کنارش `doctrine/data/evidence-chain.json` (کپی `worker/data/evidence-chain.json`) قرار دارد: دکمهٔ «دریافت از API» اول Worker را با مهلت ۴ ثانیه صدا می‌زند و اگر در دسترس نبود (workers.dev فیلتر)، همان فایل ثابت هم‌مبدأ را می‌خواند و وضعیت «نسخهٔ ثابت همین میزبان» را نشان می‌دهد. دادهٔ اصلی هم در خود HTML جاسازی شده، پس صفحه بدون هیچ درخواست شبکه‌ای کار می‌کند. برای به‌روزرسانی: `python3 build_app.py`، سپس کپی `doctrine_app.html` به `doctrine/index.html` و `worker/data/evidence-chain.json` به `doctrine/data/evidence-chain.json` در مخزن `PerShiaA`.

یادداشت انتشار: Pages خود این مخزن هم با بیلد legacy روی `main` فعال است و `doctrine_app.html` از <https://masoudshafizadeh028-dev.github.io/persiaa-doctrine/doctrine_app.html> در دسترس است. پاسخ‌های Worker با سرصفحهٔ `Cache-Control: public, max-age=60` سرو می‌شوند؛ بنابراین تا حدود یک دقیقه پس از هر دیپلوی تازه، لبهٔ کلادفلر ممکن است نسخهٔ قبلی را برگرداند و بعد از آن پاسخ تازه دیده می‌شود. برای بازسازی بسته پس از تغییر `worker/data/`، اول `python3 worker/build_snapshot.py` و بعد `python3 worker/bundle.py` را از خود `main` اجرا کنید تا شمار اسناد و `generated` بسته با اسنپ‌شات یکی باشد.
## 🧾 افزودن یک ادعای تازه با شاهد رسمی

دفتر شاهد در `evidence/seed_claims_evidence.json` است و موتور هنگام seed آن را با شمارهٔ ادعا (`index`) و اثرانگشت SHA-256 متن ادعا (`statement_sha256`) تطبیق می‌دهد؛ اگر متن ادعا با فایل یکی نباشد، شاهد کنار گذاشته می‌شود. رکورد فقط وقتی پذیرفته می‌شود که هم `url` و هم `quote` داشته باشد؛ شاهد ناقص ثبت نمی‌شود و ادعا «نیازمند بازبینی» می‌ماند. متن ادعا، برچسب اطمینان و نوع ادعا با افزودن شاهد تغییر نمی‌کند.

۱) ادعا را در `_seed_core_claims` در `doctrine_engine.py` اضافه کن (شماره‌اش `index` می‌شود؛ فعلاً ۵ ادعا داری، پس ادعای تازه `index: 6` است).
۲) اثرانگشت متن ادعا را حساب کن:

```bash
python3 -c "import hashlib; print(hashlib.sha256('متن دقیق ادعا'.strip().encode()).hexdigest())"
```

۳) صفحهٔ رسمی را باز کن و نقل‌قول را کلمه‌به‌کلمه، با همان فاصله‌ها و نیم‌فاصله‌های صفحه، در فایل ثبت کن. نمونهٔ واقعی از ادعای ۱ (رکورد `ev-1-2`):

```json
{
  "index": 1,
  "statement": "نظام سیاسی ایران بر محور ولایت فقیه و مردم‌سالاری دینی استوار است",
  "statement_sha256": "bf886a1d9be89d5b774a05329fdce78e8a97a4e400b9990a0cae66478ea1411d",
  "status": "documented",
  "evidence": [
    {
      "id": "ev-1-2",
      "source": "KHAMENEI.IR — بیانات در دیدار اعضای مجلس خبرگان رهبری، ۱۳۹۰/۰۶/۱۷",
      "url": "https://farsi.khamenei.ir/speech-content?id=17226",
      "quote": "مردم‌سالاری دینی که ابتکار امام بزرگوار ماست، میتواند نسخه‌ای برای همه‌ی این کشورها باشد؛ هم مردم‌سالاری است، هم از متن دین برخاسته است.",
      "access_time": "2026-12-30",
      "confidence": 0.8,
      "note": "نقل‌قول مستقیم از متن صفحه."
    }
  ]
}
```

- `id` شناسهٔ یکتای نقل‌قول است با الگوی `ev-<شمارهٔ ادعا>-<شمارهٔ نقل‌قول>` (مثل `ev-6-1`).
- `page` جداگانه در فایل نیست: از پارامتر `id` نشانی صفحه گرفته می‌شود (`…?id=17226` ← صفحهٔ ۱۷۲۲۶) و شمارندهٔ «صفحهٔ مستقل» از همان‌جا می‌آید. اگر نشانی پارامتر `id` نداشت، خود نشانی ملاک است.
- `access_time` تاریخ دسترسی به صفحه است (میلادی، `YYYY-MM-DD`).
- `confidence` بین ۰ و ۱؛ عدد را از پیش تعیین نکن، بازتاب اطمینان به تطبیق نقل‌قول است.
- اگر برای ادعایی شاهد پیدا نشد، `status` را `needs_review` و `evidence` را خالی بگذار (مثل ادعای ۵)؛ ادعا را با ادعای دیگری جایگزین نکن.
- `status` فقط `documented` یا `needs_review` است؛ شاهد بدون URL و نقل‌قول هر دو، ادعا را مستند نمی‌کند.

۴) اسنپ‌شات، بسته و داشبورد را از نو بساز و تست کن:

```bash
python3 worker/build_snapshot.py && python3 worker/bundle.py && python3 build_app.py
python3 -m pytest -q && python3 doctrine_engine.py --selftest && python3 worker/build_snapshot.py --check
```

۵) نتیجه را در تب «زنجیرهٔ شواهد» ببین: هر کارت شمارندهٔ نقل‌قول، صفحهٔ مستقل و رکورد منبع، نوار وضعیت، شناسهٔ `ev` و پیوند صفحه را نشان می‌دهد. برای انتشار زنده، `worker/dist/persiaa-doctrine-api.mjs` را روی Worker ببر و `doctrine_app.html` و `worker/data/evidence-chain.json` را در مخزن `PerShiaA` زیر `doctrine/` به‌روز کن.

## 🔁 وب‌هوک ورودی و خروجی

`POST /api/webhooks/inbound` یک رویداد یا متن را می‌گیرد، آن را با ارزیابی `INTEL` تحلیل می‌کند و نتیجه را همان‌جا برمی‌گرداند. شکل‌های ورودی پشتیبانی‌شده:

```json
{"text":"متن یا گزارش برای تحلیل"}
```

```json
{"event":{"id":"evt-42","type":"report.created","text":"متن یا گزارش برای تحلیل"}}
```

برای فعال‌کردن ورودی و خروجی، یک راز مشترک تنظیم کنید؛ URL خروجی اختیاری است. اگر URL تنظیم شود، پس از تحلیل موفقِ هر درخواست ورودی، رویداد `analysis.completed` به آن POST می‌شود.

```bash
export DOCTRINE_WEBHOOK_SECRET='یک-راز-تصادفی-قوی'
export DOCTRINE_WEBHOOK_URL='https://receiver.example/webhooks/doctrine'  # اختیاری
python3 doctrine_api.py --backend stdlib
```

امضای ورودی روی **بایت‌های دقیق بدنهٔ خام** با HMAC-SHA256 محاسبه می‌شود و در سرآیند `X-Doctrine-Signature` با قالب `sha256=<hex>` می‌آید. نمونهٔ فراخوانی:

```bash
BODY='{"event":{"id":"evt-42","type":"report.created","text":"گزارش مورد بررسی"}}'
SIGNATURE=$(printf '%s' "$BODY" | python3 -c 'import hashlib,hmac,os,sys; print("sha256=" + hmac.new(os.environ["DOCTRINE_WEBHOOK_SECRET"].encode(), sys.stdin.buffer.read(), hashlib.sha256).hexdigest())')
curl -X POST http://127.0.0.1:8000/api/webhooks/inbound \
  -H 'Content-Type: application/json' \
  -H "X-Doctrine-Signature: $SIGNATURE" \
  --data-binary "$BODY"
```

وب‌هوک خروجی همین سرآیند امضا را برای بدنهٔ JSON ارسالی می‌فرستد و `X-Doctrine-Event: analysis.completed` را نیز دارد. مهلت پاسخ‌گویی مقصد ۵ ثانیه است. امضای نامعتبر پاسخ `401`، تنظیم‌نبودن راز پاسخ `503` و شکست HTTP/اتصال خروجی پاسخ `502` می‌دهد؛ در خطای خروجی، نتیجهٔ تحلیل هم در پاسخ خطا حفظ می‌شود. متن ورودی حداکثر ۱۲هزار نویسه و بدنه حداکثر ۱۲۸ کیلوبایت است. URL خروجی تنظیم‌نشده یعنی ارسال خروجی خاموش است.

## 🧪 تست و ناوردایی (v6.2)

```bash
make test            # pytest: باگ‌های تاریخی B1–B13 → property test + ناوردایی I1–I10
python3 -m pytest tests/test_webhooks.py -q   # آزمون یکپارچهٔ API وب‌هوک؛ ارسال بیرونی mock شده است
node tests/test_store_js.mjs   # باگ B9 (opaque origin) سمت JS
```

- هر باگی که روزی رفع شده = یک property test دائمی (`tests/test_bugs_properties.py`)
- ناوردایی‌های ضمنی (جدول ارسال ≡ spec، جاکارد ∈ [0,1]، ...) صریح تست می‌شوند (`tests/test_invariants.py`)
- تست فازی I9: هر نوع ارزیابی × payload بازگشتی دلخواه → هیچ exception

## 🗂️ نقشه ارزیابی‌ها (۵۲ نوع)

`POLICY` · `THREAT` · `DECISION` · `DOCUMENT` · `TREE` · `DISCOURSE` · `SIMULATE` · `COMPARE` · `PLUGINS` · `AGENTS` · `WARGAME` · `DOSSIER` · `SCAE` · `SPIDER` · `VICTORY` · `NARRATIVE` · `CONTENT` · `NLP` · `PDFKB` · ...

فهرست کامل: `curl localhost:8000/api/app-spec`

## 📖 مستندات فنی

راهنمای کامل نصب، معماری، سیر نسخه‌ها و API: [`README_DOCTRINE_ENGINE.md`](README_DOCTRINE_ENGINE.md)

یادداشت ارتقای ۶.۳.۰ (۱۹ سند تازه از پیکرهٔ رسمی rahbar.ir، معنای «شاهد، نه حقیقت» و کار با `tools/import_mjt_corpus.py`): [`docs/UPGRADE_6.3.0_RAHBAR_CORPUS_FA.md`](docs/UPGRADE_6.3.0_RAHBAR_CORPUS_FA.md)

## ⚠️ نکته روش‌شناختی

محتوای تحلیلی این پروژه از اسناد ورودی (پیام‌ها، جزوه‌ها، گزارش‌ها) استخراج و با برچسب اطمینان ([F] واقعیت مستند / [I] استنتاج / [H] فرضیه / [M] متغیر مفقوده) ثبت شده است. خروجی‌ها «داده تحلیلی پردازش‌شده» هستند، نه حکم قطعی.

## 📄 مجوز

MIT
