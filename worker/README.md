# Worker خواندنی API موتور دکترین — `persiaa-doctrine-api`

یک Worker سبک جاوااسکریپت روی Cloudflare Workers (پلن رایگان، بدون کارت بانکی) که
فقط **مسیرهای خواندنی عمومی** API موتور دکترین را از عکس‌های JSON پیش‌تولیدشده سرو می‌کند.

- نشانی زنده: <https://persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev> — روی حساب outlook کلاودفلر (`account_id = 60f1176acdc7233923d060a298fa18a0`، زیردامنهٔ `masoudshafizadeh1-60f`) دیپلوی شد و تست دود زنده سبز است (۲۰۲۶-۱۲-۳۰).
- حساب Gmail (`97e7b227…`) هنوز روی `workers.dev` پاسخ ۴۰۳ می‌دهد؛ Worker قبلی روی زیردامنهٔ `masoudshafizadeh1.workers.dev` همان حساب بود و زنده نشد.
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
- `https://persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev`
- `https://www.persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev`
- `https://persiaa-doctrine-api.masoudshafizadeh1.workers.dev` (نشانی قدیمی حساب Gmail، فقط برای سازگاری)
- `https://www.persiaa-doctrine-api.masoudshafizadeh1.workers.dev`
- `http://127.0.0.1:8000`
- `http://localhost:8000`

علاوه بر فهرست صریح، Originی که دقیقاً هم‌میزبانِ workers.dev خودِ درخواست باشد (https و همان `url.host`) هم مشتق و مجاز می‌شود؛ Origin: null هرگز مجاز نیست.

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
`workers_dev` باید فعال باشد. نام Worker در حساب کلاودفلر `persiaa-doctrine-api` است.

وضعیت دیپلوی (۲۰۲۶-۱۲-۳۰): روی حساب outlook (`60f1176acdc7233923d060a298fa18a0`) با `PUT /accounts/{account_id}/workers/scripts/persiaa-doctrine-api` و سپس فعال‌کردن زیردامنه با `POST .../subdomain` انجام شد؛ بستهٔ آپلودی همان خروجی `python3 worker/bundle.py` بود (SHA-256: `f2f53625f163249af35eac0ac8131030b4918ef7b46b8efbc57ae52b06003023`).

تست دود زنده روی <https://persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev>:

| درخواست | نتیجه |
|---|---|
| `GET /api/evidence-chain` | `200` — ۵ ادعا، ۴ documented، ۱ needs_review، `verified_facts=2` |
| `GET /api/system` | `200` |
| `GET /api/documents` | `200` (۱۵ سند) |
| `GET /api/documents/doc-001` | `200` |
| `GET /api/search?q=اقتصاد مقاومتی` | `200` (۱ نتیجه: `doc-012`) |
| `POST /api/evaluate` | `405` |
| `OPTIONS` با `Origin: https://pershiaa.qd.je` | `204` + `Access-Control-Allow-Origin: https://pershiaa.qd.je` |
| `OPTIONS` با `Origin: https://evil.example` و `Origin: null` | `204` بدون هدر CORS |

## آزمون‌ها

```bash
python3 -m pytest tests/test_worker_snapshot.py -q
node tests/test_worker_app.mjs
```

- `tests/test_worker_snapshot.py`: هم‌گامی عکس با `doctrine_api`، شمارش‌ها، ماندن ادعای پنجم
  روی «نیازمند بازبینی»، نبودِ مسیر نوشتنی در manifest و تکرارپذیری بسته.
- `tests/test_worker_app.mjs`: کد مسیرها، ۴۰۵ برای نوشتن، ۴۰۴ها، جست‌وجو، CORS مجاز/نامجاز/`null`،
  `OPTIONS`/`HEAD` و ساخت و اجرای واقعی بستهٔ دیپلوی (`worker/bundle.py`) در Node.
