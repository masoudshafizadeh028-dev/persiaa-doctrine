# دیپلوی Worker خواندنی روی حساب‌های دیگر Cloudflare (outlook یا Mini Flute)

> **وضعیت:** این برگه فقط دستورنامه است. **هیچ دیپلویی روی هیچ حسابی انجام نشده است** و هیچ حساب دیگری دست نخورده است.

## چرا این مسیر لازم شد

**حساب Gmail** (`97e7b227ac1d7343b620cfed609b07d9`، ایمیل `Masoudshafizadeh1@gmail.com`، زیردامنهٔ `masoudshafizadeh1`):

- `workers.dev` روی هر دو میزبان زیر پاسخ **۴۰۳** با صفحهٔ «Website Access Blocked — Please enable cookies» و متن «Cloudflare has restricted access to this website due to Terms of Service» می‌دهد:
  - `https://persiaa-doctrine-api.masoudshafizadeh1.workers.dev`
  - `https://pershiaa2.masoudshafizadeh1.workers.dev`
- از مسیر ثالث (`r.jina.ai`) هم همین پاسخ آمد، پس محدودیت جغرافیایی (ژاپن) نیست.
- API خود حساب هنوز کار می‌کند (`workers_list` موفق شد)، ولی `GET /accounts/.../workers/scripts/persiaa-doctrine-api` پاسخ **۴۰۴** داد؛ یعنی خود اسکریپت Worker جدید بارگذاری/ثبت نشده است. `/subscriptions` با توکن فعلی **۴۰۳** می‌دهد (دسترسی ندارد).
- پس از این ماشین قابل تشخیص نیست که محدودیت فقط روی `workers.dev` است یا کل حساب.

**آزمون خواندنی تازه (همین امروز):** محدودیت فقط روی `workers.dev` حساب Gmail است، نه کل Cloudflare:

- `https://pershiaa-api.masoudshafizadeh1-60f.workers.dev/` → **۲۰۰**
- `https://mjt-automation.masoudshafizadeh1-60f.workers.dev/` → **۲۰۰**
  (هر دو روی **حساب outlook**، زیردامنهٔ `masoudshafizadeh1-60f`)
- `https://narrative-research-studio.imaginary-opera.workers.dev/` → صفحهٔ چالش «Just a moment...» (نه ۴۰۳)؛ یعنی **حساب Mini Flute** (زیردامنهٔ `mini-flute`) در دسترس است و فقط چالش مرورگر دارد.

**نتیجهٔ عملی:** Worker را روی **حساب outlook** با زیردامنهٔ `masoudshafizadeh1-60f` دیپلوی کن (پیشنهاد اصلی؛ از قبل دو Worker سالم دارد) یا روی **Mini Flute**. نشانی نهایی پیشنهادی:

`https://persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev`

## چه چیزی مسعود باید در داشبورد Cloudflare ببیند (برای ریشه‌یابی ۴۰۳ حساب Gmail)

این بخش برای دیپلوی فوری لازم نیست، ولی علت ۴۰۳ را روشن می‌کند:

- **Workers & Pages**: آیا Worker ای به نام `persiaa-doctrine-api` وجود دارد؟ روی صفحه هشدار یا بنری هست؟
- **Account Home → Notifications** و ایمیل‌های Cloudflare: هشدار Abuse / نقض Terms of Service؟
- **Workers & Pages → Workers Subdomain**: آیا `workers.dev` فعال است یا مسدود/تعلیق شده؟
- گزارش‌های Abuse حساب (۹ گزارش پذیرفته‌شده با محدودیت `workers_takedown_by_script_id` روی اسکریپت‌های دیگر دیده شد؛ این‌ها علت ۴۰۳ را اثبات نمی‌کنند ولی ارزش بررسی دارند).

## پیش‌نیازها

- Node.js 20+ و npm (برای `npx wrangler`).
- دسترسی به یکی از این دو حساب:
  - **outlook**: `60f1176acdc7233923d060a298fa18a0` (زیردامنهٔ `masoudshafizadeh1-60f`)
  - **Mini Flute**: `d0ddf0de713c05beffab8c20bf76a956` (زیردامنهٔ `mini-flute`)
- ورود یک‌بارهٔ مرورگری مسعود، **یا** یک توکن API با دسترسی Workers (قالب «Edit Cloudflare Workers»: `Workers Scripts:Edit` و `Account Settings:Read`).

## گام ۰ — ساخت بستهٔ دیپلوی

```bash
cd persiaa-doctrine
python3 worker/build_snapshot.py --check   # اطمینان از هم‌گامی worker/data با doctrine_api
python3 worker/bundle.py                   # خروجی: worker/dist/persiaa-doctrine-api.mjs
```

`worker/wrangler.toml` از قبل آماده است:

```toml
name = "persiaa-doctrine-api"
main = "dist/persiaa-doctrine-api.mjs"
compatibility_date = "2026-12-01"
workers_dev = true
```

`account_id` عمداً داخلش نیست؛ هنگام دیپلوی با متغیر محیطی `CLOUDFLARE_ACCOUNT_ID` داده می‌شود تا همین پرونده برای هر دو حساب قابل استفاده باشد.

## گام ۱ — ورود wrangler

**الف) ورود مرورگری** (اگر مسعود پای کار است):

```bash
npx wrangler@latest login
# مرورگر باز می‌شود → ورود → انتخاب حساب outlook (masoudshafizadeh1-60f)
```

**ب) توکن API** (بدون مرورگر):

```bash
export CLOUDFLARE_API_TOKEN='<توکن حساب outlook یا Mini Flute>'
export CLOUDFLARE_ACCOUNT_ID=60f1176acdc7233923d060a298fa18a0   # outlook
# یا برای Mini Flute:
# export CLOUDFLARE_ACCOUNT_ID=d0ddf0de713c05beffab8c20bf76a956
```

> توکن فعلی Cloudflare MCP متعلق به حساب Gmail است و `/subscriptions` را ۴۰۳ می‌دهد؛ برای این دو حساب یا توکن جدا لازم است یا ورود مرورگری.

## گام ۲ — بررسی حساب و بسته (بدون تغییر)

```bash
cd persiaa-doctrine/worker
npx wrangler@latest whoami
# باید Account ID = 60f1176acdc7233923d060a298fa18a0 و زیردامنهٔ masoudshafizadeh1-60f را نشان دهد

npx wrangler@latest deploy --dry-run --outdir /tmp/wrangler-dry
# فقط بسته‌بندی و اعتبارسنجی؛ هیچ چیزی آپلود نمی‌شود
```

## گام ۳ — دیپلوی

```bash
cd persiaa-doctrine/worker
CLOUDFLARE_ACCOUNT_ID=60f1176acdc7233923d060a298fa18a0 npx wrangler@latest deploy
```

نشانی حاصل: `https://persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev`

- اگر نمی‌خواهی از `wrangler.toml` استفاده کنی:

  ```bash
  npx wrangler@latest deploy --name persiaa-doctrine-api \
    --compatibility-date 2026-12-01 dist/persiaa-doctrine-api.mjs
  ```

- **مسیر یا دامنهٔ اختصاصی (اختیاری):** در `worker/wrangler.toml`:

  ```toml
  routes = [
    { pattern = "api.pershiaa.qd.je", custom_domain = true }
  ]
  ```

  این کار نیاز دارد که دامنه در همان حساب Cloudflare (outlook) باشد. الان `pershiaa.qd.je` روی GitHub Pages است، پس `workers.dev` پیش‌فرض کافی است.

- **Mini Flute:** `CLOUDFLARE_ACCOUNT_ID=d0ddf0de713c05beffab8c20bf76a956` → نشانی `https://persiaa-doctrine-api.mini-flute.workers.dev`. توجه: ریشهٔ زیردامنهٔ `mini-flute` چالش «Just a moment...» دارد؛ fetch بدون مرورگر (curl یا داشبورد) ممکن است به چالش بخورد، پس outlook گزینهٔ مطمئن‌تر است.

## گام ۴ — به‌روزرسانی آدرس در داشبورد

1. در `build_app.py` (خط ۱۸):

   ```python
   LIVE_API_URL = "https://persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev"
   ```

2. `python3 build_app.py` (یا `make dashboard`) → `doctrine_app.html` بازساخته می‌شود؛ سپس کامیت و push.
3. **CORS:** داشبورد روی GitHub Pages با Origin `https://masoudshafizadeh028-dev.github.io` درخواست می‌زند که از قبل در `ALLOWED_ORIGINS` فایل `worker/src/app.mjs` هست؛ تغییری لازم نیست. فقط اگر داشبورد از خودِ نشانی Worker سرو شود، Origin جدید هم باید به فهرست اضافه و بسته دوباره ساخته شود.

## گام ۵ — آزمون دود

```bash
BASE=https://persiaa-doctrine-api.masoudshafizadeh1-60f.workers.dev

curl -sS "$BASE/" | head -c 300

curl -sS "$BASE/api/evidence-chain" | python3 -c \
  "import json,sys; s=json.load(sys.stdin)['summary']; print('claims', s['total_claims'], '| documented', s['claims_documented'], '| needs_review', s['claims_needing_review'])"
# انتظار: claims 5 | documented 4 | needs_review 1

curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/api/evaluate" \
  -H 'Content-Type: application/json' -d '{}'
# انتظار: 405 (Worker فقط‌خواندنی است)

curl -sS -D - -o /dev/null "$BASE/api/evidence-chain" \
  -H 'Origin: https://masoudshafizadeh028-dev.github.io' | grep -i access-control-allow-origin
# انتظار: همان Origin
```

- اگر **۴۰۳ «Website Access Blocked»** دیدی، یعنی این حساب هم مثل Gmail روی `workers.dev` مسدود است → حساب دیگر (Mini Flute) را امتحان کن یا به مسیر Vercel برو (`docs/VERCEL_DEPLOY_FA.md`).
- اگر صفحهٔ چالش **«Just a moment...»** گرفتی (محتمل در Mini Flute)، آن را با مرورگر باز کن یا outlook را انتخاب کن.

## پاک‌کردن Worker (اگر لازم شد)

```bash
cd persiaa-doctrine/worker
CLOUDFLARE_ACCOUNT_ID=60f1176acdc7233923d060a298fa18a0 npx wrangler@latest delete persiaa-doctrine-api
```

## حساب‌هایی که فعلاً دست نمی‌خورند

- حساب Gmail (`97e7…`): تا روشن‌شدن علت ۴۰۳، چیزی روی آن دیپلوی یا حذف نمی‌شود.
- هیچ حساب Cloudflare دیگری (غیر از outlook یا Mini Flute که مسعود انتخاب کند) در این مسیر استفاده نمی‌شود.
