# Worker خواندنی API موتور دکترین — `persiaa-doctrine-api`

یک Worker سبک جاوااسکریپت روی Cloudflare Workers (پلن رایگان، بدون کارت بانکی) که
فقط **مسیرهای خواندنی عمومی** API موتور دکترین را از عکس‌های JSON پیش‌تولیدشده سرو می‌کند.

- نشانی در نظر گرفته‌شده: <https://persiaa-doctrine-api.masoudshafizadeh1.workers.dev>؛ استقرار و آزمون زنده هنوز کامل نشده‌اند. `workers.dev` این حساب (Gmail) پاسخ ۴۰۳ با پیام محدودیت سرویس می‌دهد؛ جزئیات در بخش «وضعیت ۴۰۳» و مسیر جایگزین در [`docs/WORKER_DEPLOY_OTHER_ACCOUNTS_FA.md`](../docs/WORKER_DEPLOY_OTHER_ACCOUNTS_FA.md).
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

دو راه برای استقرار هست؛ هیچ‌کدام هنوز روی حسابی اجرا نشده است:

- **wrangler (پیشنهادی برای حساب‌های دیگر):** از پوشهٔ `worker/` با پروندهٔ آمادهٔ `worker/wrangler.toml`
  (`name = persiaa-doctrine-api`، `main = dist/persiaa-doctrine-api.mjs`، `compatibility_date = 2026-12-01`،
  `workers_dev = true`). `account_id` در آن نیست و با `CLOUDFLARE_ACCOUNT_ID` داده می‌شود.
  دستورها و آزمون دود: [`docs/WORKER_DEPLOY_OTHER_ACCOUNTS_FA.md`](../docs/WORKER_DEPLOY_OTHER_ACCOUNTS_FA.md).
- **Script Upload مستقیم:** بارگذاری multipart با `metadata`؛ `main_module` فایل بسته
  (`persiaa-doctrine-api.mjs`)، `compatibility_date` برابر `2026-12-01` و `workers_dev` باید فعال باشد.

نام Worker در حساب کلاودفلر `persiaa-doctrine-api` است.

## وضعیت ۴۰۳ (به‌روزرسانی ۳۰ دسامبر ۲۰۲۶)

- `workers.dev` حساب Gmail (`97e7b227ac1d7343b620cfed609b07d9`، زیردامنهٔ `masoudshafizadeh1`) روی هر دو میزبان
  `persiaa-doctrine-api.masoudshafizadeh1.workers.dev` و `pershiaa2.masoudshafizadeh1.workers.dev`
  پاسخ **۴۰۳** با صفحهٔ «Website Access Blocked — Please enable cookies» و متن
  «Cloudflare has restricted access to this website due to Terms of Service» می‌دهد.
- از مسیر ثالث (`r.jina.ai`) هم همین پاسخ آمد؛ پس محدودیت جغرافیایی (ژاپن) نیست.
- API خود حساب هنوز کار می‌کند (`workers_list` موفق)، ولی `GET /accounts/.../workers/scripts/persiaa-doctrine-api`
  پاسخ **۴۰۴** داد (یعنی اسکریپت Worker جدید بارگذاری/ثبت نشده) و `/subscriptions` با توکن فعلی **۴۰۳** می‌دهد.
  از این ماشین روشن نیست که محدودیت فقط روی `workers.dev` است یا کل حساب.
- **آزمون خواندنی تازه:** محدودیت فقط روی `workers.dev` حساب Gmail است، نه کل Cloudflare:
  `https://pershiaa-api.masoudshafizadeh1-60f.workers.dev/` و
  `https://mjt-automation.masoudshafizadeh1-60f.workers.dev/` (حساب **outlook**، زیردامنهٔ
  `masoudshafizadeh1-60f`) پاسخ **۲۰۰** می‌دهند؛ و
  `https://narrative-research-studio.imaginary-opera.workers.dev/` (حساب **Mini Flute**، زیردامنهٔ
  `mini-flute`) صفحهٔ چالش «Just a moment...» می‌دهد نه ۴۰۳ (یعنی در دسترس است و فقط چالش مرورگر دارد).
- **مسیر عملی:** دیپلوی روی حساب outlook با زیردامنهٔ `masoudshafizadeh1-60f` (پیشنهاد؛ دو Worker سالم دارد)
  یا Mini Flute. نشانی پیشنهادی: `https://persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev`.
  دستورها: [`docs/WORKER_DEPLOY_OTHER_ACCOUNTS_FA.md`](../docs/WORKER_DEPLOY_OTHER_ACCOUNTS_FA.md).
- **آنچه مسعود در داشبورد Cloudflare (حساب Gmail) ببیند:** در Workers & Pages آیا Worker ای به نام
  `persiaa-doctrine-api` وجود دارد و هشدار/بنری روی صفحه هست؛ در Account Home → Notifications و ایمیل‌های
  Cloudflare هشدار Abuse یا نقض Terms of Service؛ در Workers & Pages → Workers Subdomain آیا `workers.dev`
  فعال است یا مسدود/تعلیق شده.
- مسیر جایگزین بدون Cloudflare: [`docs/VERCEL_DEPLOY_FA.md`](../docs/VERCEL_DEPLOY_FA.md) (آماده، فعال‌نشده).

## آزمون‌ها

```bash
python3 -m pytest tests/test_worker_snapshot.py -q
node tests/test_worker_app.mjs
```

- `tests/test_worker_snapshot.py`: هم‌گامی عکس با `doctrine_api`، شمارش‌ها، ماندن ادعای پنجم
  روی «نیازمند بازبینی»، نبودِ مسیر نوشتنی در manifest و تکرارپذیری بسته.
- `tests/test_worker_app.mjs`: کد مسیرها، ۴۰۵ برای نوشتن، ۴۰۴ها، جست‌وجو، CORS مجاز/نامجاز/`null`،
  `OPTIONS`/`HEAD` و ساخت و اجرای واقعی بستهٔ دیپلوی (`worker/bundle.py`) در Node.
