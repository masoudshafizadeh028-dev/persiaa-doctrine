# 🏛️ منظومه فکری و دکترین راهبردی — نسخه ۶.۱.۰

پروژه یکپارچه با معماری پلاگین + کامپایلر مأموریت + نشست‌های موازی

## 📁 ساختار (۷ فایل)

| فایل | نقش |
| --- | --- |
| `doctrine_engine.py` | موتور — ۵۶ زیرسیستم، ۵۲ ارزیابی، پلاگین، تیم عامل، ورگیمینگ نشستی، کامپایلر دوسیه |
| `doctrine_app.html` | داشبورد — **۱۷ تب**: مأموریت یکپارچه + گراف‌های ارتقاپذیر + ورگیمینگ + استودیو + OCR |
| `build_app.py` | سازنده داشبورد |
| `doctrine_api.py` | API — ۵۱ مسیر (dossier / plugins/import / wargame نشستی) |
| `ocr_pipeline.py` | خط لوله OCR فارسی |
| `pdf_texts.json` | ذخیره‌گاه OCR |
| `README_DOCTRINE_ENGINE.md` | همین فایل |

## 🆕 نسخه ۶.۱ — ممیزی دوم و ارتقا

### نقاط ضعف کشف‌شده و رفع‌شده

| # | ضعف | رفع |
| --- | --- | --- |
| ۱ | ثبت پلاگین بدون اعتبارسنجی (id خراب پذیرفته می‌شد) | اعتبارسنجی کامل: regex شناسه + نام + دسته + steps |
| ۲ | رونویسی بی‌هشدار مهارت‌های بومی | `NATIVE_IDS` محافظت‌شده؛ رونویسی فقط با `force=True` |
| ۳ | **همزمانی ورگیمینگ**: دو کاربر API روی یک بازی قاطی می‌شدند | `WargameSessionManager`: نشست‌های موازی مستقل + GC خودکار |
| ۴ | **مرجع دایره‌ای** در خروجی play نشست → کرش serialize API | حذف self-reference |
| ۵ | selftest پوشش اجرای پلاگین داینامیک نداشت | افزوده شد (PLUGIN:auto-content-pipeline) |
| ۶ | درون‌ریزی مهارت: تکراری‌های درون‌دسته دوید ارسال می‌شدند | ردیابی `seen` درون حلقه |

### قابلیت‌های جدید

| قابلیت | توضیح |
| --- | --- |
| 🚀 **کامپایلر مأموریت یکپارچه** | یک درخواست → دوسیه کامل: چارچوب‌بندی + تیم عامل + گردش‌وار مهارت + شبیه‌سازی آبشاری + بسته محتوا + بازخورد ریدتیم + Shadow Audit — در داشبورد با خط لوله متحرک ۷مرحله‌ای، در API با `POST /api/dossier` |
| 🎮 نشست‌های موازی ورگیمینگ | `{"game": "player-a"}` — هر بازیکن بازی مستقل؛ حداکثر ۳۲ نشست + GC دو‌ساعته |
| ⬆️ درون‌ریزی مهارت | حلقه کامل انتقال: خروجی JSON ↔ درون‌ریزی (داشبورد + `POST /api/plugins/import`) |
| 📄 گزارش v2 | سه بخش جدید: چارچوب‌های نظری + کاتالوگ مهارت‌ها + تیم عامل |
| ⌨️ کلیدهای میان‌بر | `۱-۹/۰` جابجایی تب‌ها · `Ctrl+K` پالت فرمان |

## 🚀 اجرا

```bash
python3 doctrine_engine.py --selftest    # ۵۱/۵۱
python3 doctrine_engine.py               # دمو
python3 doctrine_api.py                  # API
python3 build_app.py                     # بازساخت داشبورد
python3 ocr_pipeline.py [file.pdf]       # OCR
```

## 🔌 API نمونه‌های v6.1

```bash
# کامپایل دوسیه
curl -X POST localhost:8000/api/dossier -d '{"request":"تحلیل تهدید و پادکست وحدت","doc_id":"doc-015"}'
# ورگیمینگ نشستی
curl -X POST localhost:8000/api/wargame -d '{"action":"play","option":"strait_drill","game":"p1"}'
# درون‌ریزی دسته‌ای مهارت
curl -X POST localhost:8000/api/plugins/import -d '{"skills":[{"id":"x","name":"...","trigger":"...","objective":"..."}]}'
```

## وب‌هوک رویداد و تحلیل

`POST /api/webhooks/inbound` ورودی `{"text":"..."}` یا `{"event":{"id":"...","type":"...","text":"..."}}` را می‌پذیرد و متن را با ارزیابی `INTEL` تحلیل می‌کند. امضای HMAC-SHA256 روی بایت‌های خام بدنه، در سرآیند `X-Doctrine-Signature: sha256=<hex>` الزامی است.

```bash
export DOCTRINE_WEBHOOK_SECRET='یک-راز-تصادفی-قوی'
export DOCTRINE_WEBHOOK_URL='https://receiver.example/webhooks/doctrine'  # اختیاری
python3 doctrine_api.py --backend stdlib
```

اگر `DOCTRINE_WEBHOOK_URL` تنظیم باشد، پس از تحلیل موفق ورودی، یک POST با رویداد `analysis.completed` و امضای همان راز مشترک ارسال می‌شود. مهلت پاسخ ۵ ثانیه است؛ شکست ارسال با پاسخ `502` و نتیجهٔ تحلیل گزارش می‌شود. راز و URL در log چاپ نمی‌شوند. سقف بدنه ۱۲۸ کیلوبایت و سقف متن ۱۲هزار نویسه است. آزمون API بدون درخواست واقعی به مقصد بیرونی اجرا می‌شود:

```bash
python3 -m pytest tests/test_webhooks.py -q
```

## 🧬 سیر نسخه‌ها

v1 ← v2 ← v3 ← v4 ← v5 ← v5.1 ← v5.2 ← v6.0 ← **v6.1 (ممیزی دوم: امنیت پلاگین + همزمانی + دوسیه‌ساز)**
