# 🏛️ موتور دکترین — منظومه فکری و دکترین راهبردی

> **نسخه ۶.۱.۰** — سامانه تحلیلی چندلایه با معماری پلاگین قابل توسعه

[![tests](https://img.shields.io/badge/selftest-51%2F51-brightgreen)]() [![python](https://img.shields.io/badge/python-3.10%2B-blue)]() [![license](https://img.shields.io/badge/license-MIT-lightgrey)]()

## 📦 چه چیزی در این مخزن است؟

| فایل | نقش |
| --- | --- |
| `doctrine_engine.py` | موتور تحلیل: ۵۵ زیرسیستم، ۵۲ نوع ارزیابی، پایگاه ۱۵ سند، درخت ۱۵۶گرهی، گراف گفتمانی ۴۰گرهی |
| `doctrine_app.html` | داشبورد یکپارچه ۱۷تبی — کاملاً خودکفا، بدون هیچ وابستگی خارجی |
| `build_app.py` | سازنده داشبورد (تولید مجدد HTML از موتور) |
| `doctrine_api.py` | سرویس API — ۵۱ مسیر، دو بک‌اند (FastAPI / stdlib) |
| `ocr_pipeline.py` | خط لوله OCR فارسی PDF (tesseract fas+eng + لایه متنی NFKC) |
| `pdf_texts.json` | پایگاه متن استخراج‌شده ۸ سند (۱۱۴ صفحه) |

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

## 🗂️ نقشه ارزیابی‌ها (۵۲ نوع)

`POLICY` · `THREAT` · `DECISION` · `DOCUMENT` · `TREE` · `DISCOURSE` · `SIMULATE` · `COMPARE` · `PLUGINS` · `AGENTS` · `WARGAME` · `DOSSIER` · `SCAE` · `SPIDER` · `VICTORY` · `NARRATIVE` · `CONTENT` · `NLP` · `PDFKB` · ...

فهرست کامل: `curl localhost:8000/api/app-spec`

## 📖 مستندات فنی

راهنمای کامل نصب، معماری، سیر نسخه‌ها و API: [`README_DOCTRINE_ENGINE.md`](README_DOCTRINE_ENGINE.md)

## ⚠️ نکته روش‌شناختی

محتوای تحلیلی این پروژه از اسناد ورودی (پیام‌ها، جزوه‌ها، گزارش‌ها) استخراج و با برچسب اطمینان ([F] واقعیت مستند / [I] استنتاج / [H] فرضیه / [M] متغیر مفقوده) ثبت شده است. خروجی‌ها «داده تحلیلی پردازش‌شده» هستند، نه حکم قطعی.

## 📄 مجوز

MIT
