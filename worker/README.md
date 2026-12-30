# Worker خواندنی API موتور دکترین — `persiaa-doctrine-api`

یک Worker سبک جاوااسکریپت روی Cloudflare Workers (پلن رایگان، بدون کارت بانکی) که
فقط **مسیرهای خواندنی عمومی** API موتور دکترین را از عکس‌های JSON پیش‌تولیدشده سرو می‌کند.

- نشانی در نظر گرفته‌شده: <https://persiaa-doctrine-api.masoudshafizadeh1.workers.dev>؛ استقرار و آزمون زنده هنوز کامل نشده‌اند. Cloudflare برای Worker آزمایشی این حساب پاسخ ۴۰۳ با پیام محدودیت سرویس داد.
- مسیرهای نوشتن (`POST`/`PUT`/...) و وب‌هوک ورودی `/api/webhooks/inbound` روی Worker **نیستند** و
  همان‌جا روی `doctrine_api.py` می‌مانند. Worker به هر متد غیرخواندنی پاسخ `405` با JSON فارسی می‌دهد.
- Worker بی‌حالت و فقط‌خواندنی است؛ هیچ کلید API، راز یا کد پایتون روی آن نیست.

## مسیرها

| متد | مسیر | توضیح |
|---|---|---|
| GET | `/` | فهرست مسیرهای خواندنی همین Worker |
| GET | `/api/system` | اطلاعات سیستم (عکس ثابت) |
| GET | `/api/evidence-chain` | زنجیرهٔ شواهد تا اقدام (۵ ادعا: ۴ مستند، ۱ نیازمند بازبینی، ۲ واقعیت تأییدشده) |
| GET | `/api/documents` | فهرست ۱۵ سند |
| GET | `/api/documents/{doc_id}` | جزئیات سند (`doc-001` تا `doc-015`) |
| GET | `/api/patterns` | سه الگوی راهبردی |
| GET | `/api/patterns/{pattern_id}` | جزئیات الگو (`pattern-001` تا `pattern-003`) |
| GET | `/api/roadmap` | نقشه راه سه‌فازی (`?phase=phase1`) |
| GET | `/api/skills` | کاتالوگ مهارت‌ها (`?status=آماده`) |
| GET | `/api/plugins` | کاتالوگ پلاگین‌ها |
| GET | `/api/search?q=...` | جست‌وجوی زیررشته‌ای در عنوان/خلاصه/تم/مفهوم اسناد |
| GET | `/api/status/{task_id}` | روی این Worker همیشه `404` (وظیفه‌های ناهمگام فقط روی `doctrine_api.py`) |
| OPTIONS | هر مسیر | پیش‌پرواز CORS |
| POST/PUT/PATCH/DELETE | هر مسیر | `405` خواندنی‌بودن |

پاسخ‌ها `Content-Type: application/json; charset=utf-8` و `Cache-Control: public, max-age=60`
(کش کوتاه) دارند.

## CORS

فقط Originهای زیر در فهرست مجاز `worker/src/app.mjs` هستند و تنها برای آن‌ها
`Access-Control-Allow-Origin` برگردانده می‌شود:

- `https://masoudshafizadeh028-dev.github.io`
- `https://pershiaa.qd.je`
- `https://www.pershiaa.qd.je`
- `https://persiaa-doctrine-api.masoudshafizadeh1.workers.dev`
- `https://www.persiaa-doctrine-api.masoudshafizadeh1.workers.dev`
- `http://127.0.0.1:8000`
- `http://localhost:8000`

`Origin: null` هرگز مجاز نیست.

## ساخت عکس JSON و بستهٔ دیپلوی

```bash
python3 worker/build_snapshot.py           # عکس‌ها را در worker/data/ می‌نویسد
python3 worker/build_snapshot.py --check   # بررسی هم‌گامی worker/data با خروجی فعلی doctrine_api
python3 worker/bundle.py                   # worker/dist/persiaa-doctrine-api.mjs (تک‌فایل برای دیپلوی)
```

- `build_snapshot.py` از همان `doctrine_api.dispatch("GET", ...)` استفاده می‌کند؛ خروجی تکرارپذیر است
  (زمان ساخت از `manifest.json` یا `--generated-at`؛ ترتیب `red_lines` مرتب می‌شود).
- `worker/data/` کامیت می‌شود: `manifest.json`، `system.json`، `evidence-chain.json`،
  `documents.json`، `documents/doc-*.json`، `patterns.json`، `patterns/pattern-*.json`،
  `roadmap.json`، `skills.json`، `plugins.json`، `search-index.json`.
- `worker/dist/` ساخته‌شده است و کامیت نمی‌شود.
- پس از هر تغییر داده/موتور: `python3 worker/build_snapshot.py && python3 worker/bundle.py` و سپس
  دیپلوی دوبارهٔ Worker.

## دیپلوی

برای استقرار، Worker با متد «Script Upload» کلاودفلر (multipart با `metadata`) بارگذاری می‌شود؛
`main_module` فایل بسته (`persiaa-doctrine-api.mjs`)، `compatibility_date` برابر `2026-12-01` و
`workers_dev` باید فعال باشد. نام پیشنهادی Worker در حساب کلاودفلر `persiaa-doctrine-api` است.

## آزمون‌ها

```bash
python3 -m pytest tests/test_worker_snapshot.py -q
node tests/test_worker_app.mjs
```

- `tests/test_worker_snapshot.py`: هم‌گامی عکس با `doctrine_api`، شمارش‌ها، ماندن ادعای پنجم
  روی «نیازمند بازبینی»، نبودِ مسیر نوشتنی در manifest و تکرارپذیری بسته.
- `tests/test_worker_app.mjs`: کد مسیرها، ۴۰۵ برای نوشتن، ۴۰۴ها، جست‌وجو، CORS مجاز/نامجاز/`null`،
  `OPTIONS`/`HEAD` و ساخت و اجرای واقعی بستهٔ دیپلوی (`worker/bundle.py`) در Node.
