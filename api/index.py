# -*- coding: utf-8 -*-
"""ورودی سرورلس Vercel برای API موتور دکترین.

این فایل اپ FastAPI موجود در ``doctrine_api.py`` را بدون بازنویسی سوار می‌کند:
همان جدول ROUTES، همان نگهبان امنیت (PERSHIAA_API_KEY برای نوشتن و
PERSHIAA_ALLOWED_ORIGINS برای CORS) و همان پاسخ‌ها. هیچ مسیر یا منطقی اینجا
تکرار نشده است؛ تنها یک نام ``app`` در دسترس Vercel قرار می‌گیرد.

چطور Vercel آن را پیدا می‌کند: با دیدن ``fastapi`` در ``requirements.txt``،
پیش‌تنظیم FastAPI فعال می‌شود و Vercel ورودی را در مسیرهای ریشه، ``src/``،
``app/`` و ``api/`` با نام‌های app/index/server/main/wsgi/asgi می‌جوید؛
``api/index.py`` با متغیر ``app`` یکی از همان‌هاست. در این حالت همهٔ مسیرها
با همان مسیر اصلی به اپ می‌رسند و به rewrite سراسری نیازی نیست.

اجرای محلی برای آزمون:
    python3 -c "from api.index import app; print(app.title)"
    vercel dev            # اگر Vercel CLI نصب و پروژه link شده باشد
"""
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from doctrine_api import build_fastapi_app  # noqa: E402

app = build_fastapi_app()
