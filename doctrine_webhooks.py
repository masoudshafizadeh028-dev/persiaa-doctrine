# -*- coding: utf-8 -*-
"""امضا و ارسال وب‌هوک‌های موتور دکترین با کتابخانهٔ استاندارد پایتون."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import socket
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

SIGNATURE_HEADER = "X-Doctrine-Signature"
EVENT_HEADER = "X-Doctrine-Event"
DEFAULT_TIMEOUT_SECONDS = 5


class WebhookDeliveryError(Exception):
    """خطای ارسال با پیامی امن برای پاسخ API (بدون URL یا اسرار)."""


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """جلوگیری از ارسال مجدد بدنه و امضا به مقصد redirectشده."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def signature_for(body: bytes, secret: str) -> str:
    """ساخت HMAC-SHA256 روی بایت‌های دقیق بدنهٔ درخواست."""
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_signature(body: bytes, supplied_signature: str | None, secret: str) -> bool:
    """مقایسهٔ ثابت‌زمان با قالب `sha256=<hex>`؛ امضای مفقود/نامعتبر رد می‌شود."""
    if not supplied_signature:
        return False
    return hmac.compare_digest(signature_for(body, secret), supplied_signature.strip())


def send_analysis_webhook(
    analysis: dict[str, Any],
    *,
    url: str | None = None,
    secret: str | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> None:
    """در صورت تنظیم مقصد، رویداد analysis.completed را به‌شکل امضاشده می‌فرستد.

    URL خالی یعنی وب‌هوک خروجی خاموش است. خطاهای شبکه/HTTP هرگز URL، بدنه یا
    مقدار secret را در پیام استثنا نمی‌گذارند تا به log یا پاسخ API نشت نکنند.
    """
    destination = url if url is not None else os.environ.get("DOCTRINE_WEBHOOK_URL")
    if not destination:
        return

    shared_secret = secret if secret is not None else os.environ.get("DOCTRINE_WEBHOOK_SECRET")
    if not shared_secret:
        raise WebhookDeliveryError(
            "وب‌هوک خروجی تنظیم شده، اما DOCTRINE_WEBHOOK_SECRET در محیط تعریف نشده است."
        )

    payload = {
        "event": "analysis.completed",
        "event_id": str(uuid.uuid4()),
        "occurred_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data": analysis,
    }
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    try:
        parsed = urlsplit(destination)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError
        parsed.port  # اعتبارسنجی پورت، از جمله قالب نامعتبر آن
        request = urllib.request.Request(
            destination,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json; charset=utf-8",
                SIGNATURE_HEADER: signature_for(body, shared_secret),
                EVENT_HEADER: payload["event"],
            },
        )
    except (TypeError, ValueError):
        raise WebhookDeliveryError(
            "نشانی وب‌هوک خروجی معتبر نیست؛ URL کامل http یا https لازم است."
        ) from None
    try:
        opener = urllib.request.build_opener(_NoRedirectHandler())
        with opener.open(request, timeout=timeout) as response:
            status = response.getcode()
            if status is None or not 200 <= status < 300:
                raise WebhookDeliveryError(
                    f"ارسال وب‌هوک خروجی پاسخ موفق نگرفت (HTTP {status or 'نامشخص'})."
                )
    except urllib.error.HTTPError as exc:
        raise WebhookDeliveryError(
            f"ارسال وب‌هوک خروجی ناموفق بود (HTTP {exc.code})."
        ) from None
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError):
        raise WebhookDeliveryError(
            "ارسال وب‌هوک خروجی ناموفق بود؛ اتصال برقرار نشد یا مهلت ۵ ثانیه‌ای تمام شد."
        ) from None
