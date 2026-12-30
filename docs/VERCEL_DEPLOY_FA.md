# مسیر جایگزین Vercel برای API موتور دکترین — آماده، هنوز فعال‌نشده

> **وضعیت:** پرونده‌های Vercel آماده شده‌اند، ولی **هیچ دیپلویی روی Vercel انجام نشده و این مسیر روی Vercel آزموده نشده است**. آنچه آزموده شده، اجرای محلی همان اپ ASGI است (بخش «آزمون محلی»).

## چه چیزهایی اضافه شده است

| فایل | نقش |
| --- | --- |
| `api/index.py` | ورودی سرورلس Vercel؛ فقط `app = build_fastapi_app()` را از `doctrine_api.py` صدا می‌زند. هیچ مسیر یا منطقی تکرار نشده است. |
| `requirements.txt` | فقط `fastapi` (uvicorn روی Vercel لازم نیست). |
| `vercel.json` | تنظیم تابع `api/index.py`: سقف زمان ۳۰ ثانیه و حذف تست‌ها، Worker، مستندات و داشبورد از بستهٔ تابع. |
| `tests/test_vercel_entrypoint.py` | آزمون محلی ساختار پرونده‌ها و پاسخ‌های `/api/evidence-chain`، `/api/system` و `/`. |

## چرا در `vercel.json` خبری از rewrite سراسری به `/api/index.py` نیست

Vercel با دیدن `fastapi` در `requirements.txt` پیش‌تنظیم FastAPI را فعال می‌کند و ورودی را در ریشه، `src/`، `app/` و `api/` با نام‌های `app`, `index`, `server`, `main`, `wsgi`, `asgi` می‌جوید. `api/index.py` با متغیر `app` دقیقاً یکی از همین‌هاست؛ در این حالت **همهٔ مسیرها با همان مسیر اصلی خودشان** به اپ FastAPI می‌رسند.

اگر rewrite `/(.*) → /api/index.py` بگذاریم، Vercel مسیر را پیش از رسیدن به FastAPI عوض می‌کند و FastAPI به‌جای `/api/evidence-chain` مسیر `/api/index.py` را می‌بیند و `404` می‌دهد (آزمون محلی همین را نشان داد). پس rewrite عمداً گذاشته نشده است.

اگر بعد از دیپلوی، `/api/system` پاسخ `404` داد یعنی پیش‌تنظیم تشخیص داده نشده است؛ در آن صورت:

- در داشبورد: Project Settings → Framework Preset را روی **FastAPI** بگذار؛ یا
- یک `pyproject.toml` در ریشه بساز:

```toml
[tool.vercel]
entrypoint = "api.index:app"
```

## چه چیزی از مسعود لازم است

**فقط یک کار:** یک‌بار ورود (یا ثبت‌نام) در حساب **Vercel Hobby** — رایگان و بدون کارت بانکی — با GitHub (`masoudshafizadeh028-dev`) یا با ایمیل.

بعد از آن، import پروژه، تنظیم متغیرهای محیطی، دیپلوی و به‌روزرسانی `LIVE_API_URL` بدون حضور مسعود انجام‌شدنی است.

- اگر ورود با GitHub باشد، در مرحلهٔ import باید به Vercel اجازه داده شود مخزن `persiaa-doctrine` را ببیند (دسترسی فقط به همین مخزن کافی است).

## روش الف — import از داشبورد (پیشنهادی)

1. ورود/ثبت‌نام در <https://vercel.com/signup> (پلن Hobby).
2. رفتن به <https://vercel.com/new> → Import Git Repository → انتخاب `masoudshafizadeh028-dev/persiaa-doctrine`.
3. تنظیمات پیشنهادی:
   - Framework Preset: **FastAPI** (خودکار تشخیص داده می‌شود)
   - Root Directory: `./`
   - Build Command: خالی
   - Install Command: پیش‌فرض (`pip install -r requirements.txt`)
4. Deploy. دامنهٔ پیش‌فرض چیزی شبیه `https://persiaa-doctrine-api.vercel.app` است (به نام پروژه بستگی دارد).

## روش ب — Vercel CLI

```bash
npx vercel@latest login        # یک‌بار؛ تعاملی (ایمیل یا GitHub)
cd /path/to/persiaa-doctrine
npx vercel@latest link         # ساخت یا اتصال پروژه
npx vercel@latest env add PERSHIAA_ALLOWED_ORIGINS production
npx vercel@latest env add PERSHIAA_API_KEY production
npx vercel@latest --prod       # دیپلوی تولید
```

## متغیرهای محیطی

| متغیر | مقدار | لازم برای |
| --- | --- | --- |
| `PERSHIAA_ALLOWED_ORIGINS` | `https://masoudshafizadeh028-dev.github.io,https://pershiaa.qd.je` (اختیاری: `https://www.pershiaa.qd.je`) | خواندن پاسخ از داشبورد روی GitHub Pages. پیش‌فرض کد فقط `localhost` است؛ بدون این متغیر مرورگر پاسخ را نمی‌خواند. |
| `PERSHIAA_API_KEY` | یک رشتهٔ تصادفی قوی | فقط مسیرهای نوشتن (`POST`/`PUT`/…). اگر تنظیم نشود، نوشتن‌ها `503` می‌دهند و خواندن‌ها کار می‌کنند. |
| `DOCTRINE_WEBHOOK_SECRET` | اختیاری | فقط اگر وب‌هوک ورودی `/api/webhooks/inbound` لازم باشد (امضای HMAC). |
| `DOCTRINE_WEBHOOK_URL` | اختیاری | فقط اگر رویداد `analysis.completed` باید به مقصد بیرونی POST شود. |

## آزمون محلی (انجام‌شده)

```bash
python3 -m pytest tests/test_vercel_entrypoint.py -q     # 5 passed
```

با همان روش import که Vercel انجام می‌دهد (`import api.index` از ریشهٔ پروژه):

- `GET /api/evidence-chain` → `200`؛ ۵ ادعا، ۴ مستند، ۱ نیازمند بازبینی، ۲ واقعیت تأییدشده
- `GET /api/system` → `200`
- `GET /` → `200` با ۵۳ مسیر
- `GET /api/index.py` → `404` (همان چیزی که rewrite سراسری به FastAPI تحمیل می‌کرد)

## آزمون پس از دیپلوی (هنوز انجام نشده)

```bash
BASE=https://<نام-پروژه>.vercel.app

curl -sS "$BASE/api/system" | head -c 200

curl -sS "$BASE/api/evidence-chain" | python3 -c \
  "import json,sys; s=json.load(sys.stdin)['summary']; print('claims', s['total_claims'], '| documented', s['claims_documented'], '| needs_review', s['claims_needing_review'])"
# انتظار: claims 5 | documented 4 | needs_review 1

curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/api/evaluate" \
  -H 'Content-Type: application/json' -d '{}'
# بدون PERSHIAA_API_KEY انتظار 503؛ با کلید نادرست 401

curl -sS -D - -o /dev/null "$BASE/api/system" \
  -H 'Origin: https://masoudshafizadeh028-dev.github.io' | grep -i access-control-allow-origin
# انتظار: همان Origin
```

## بعد از گرفتن دامنهٔ زنده

1. در `build_app.py` (خط ۱۸) مقدار `LIVE_API_URL` را به دامنهٔ زندهٔ Vercel عوض کن.
2. `python3 build_app.py` (یا `make dashboard`) را اجرا کن تا `doctrine_app.html` بازساخته شود.
3. `doctrine_app.html` را کامیت و push کن تا GitHub Pages داشبورد را با آدرس جدید سرو کند.

## نکته‌های Vercel Hobby

- سرورلس و بی‌حالت است: محدودیت نرخ درون‌حافظه‌ای فقط درون یک نمونه اثر دارد و با هر نمونهٔ تازه صفر می‌شود.
- فایل‌سیستم فقط‌خواندنی است؛ این API هم چیزی روی دیسک نمی‌نویسد، پس محدودیتی ایجاد نمی‌کند.
- پلن Hobby رایگان است و کارت بانکی نمی‌خواهد؛ برای استفادهٔ شخصی/غیرتجاری است.
- اگر برای پروژه «Deployment Protection» روشن باشد، درخواست‌های بی‌ورود ممکن است `401` بگیرند؛ دامنهٔ Production باید عمومی باشد.
