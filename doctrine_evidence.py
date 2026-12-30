# -*- coding: utf-8 -*-
"""زنجیرهٔ شواهد تا اقدام — ساختار مشترک داشبورد و API.

پنج گام: منبع و نقل‌قول ← ادعای اتمی ← رابطهٔ شاهد ← ارزیابی و فرضیهٔ رقیب ← اقدام پیشنهادی.

ورودی، فهرست ادعاهای معرفتی به شکل `KnowledgeClaim.to_dict()` است؛ خروجی، همان زنجیره
با وضعیت صریح «نیازمند بازبینی» برای ادعاهایی است که URL یا نقل‌قول ثبت‌شده ندارند.
هیچ داده‌ای در این ماژول ساخته نمی‌شود؛ همه‌چیز از دفتر منبع ادعاهای واقعی موتور می‌آید.
"""

import re
from typing import Any, Dict, Iterable, List

NEEDS_REVIEW = "needs_review"
DOCUMENTED = "documented"
PENDING = "pending"

STATUS_LABELS = {NEEDS_REVIEW: "نیازمند بازبینی", DOCUMENTED: "مستند"}

CLAIM_TYPE_ORDER = ("واقعیت", "ارزیابی", "فرضیه", "توصیه")
CERTAINTY_ORDER = ("F", "I", "H", "M")

DISPLAY_RULE = (
    "ادعایی که URL یا نقل‌قول ثبت‌شده ندارد «نیازمند بازبینی» است و به‌عنوان واقعیت "
    "تأییدشده نمایش داده نمی‌شود."
)

# تعریف پنج گام زنجیره: هر گام چه می‌پرسد و چه چیزی باید در آن ثبت شود.
EVIDENCE_STEPS: List[Dict[str, Any]] = [
    {
        "id": "source",
        "index": 1,
        "title": "منبع و نقل‌قول",
        "question": "شاهد از کجا آمده و دقیقاً چه می‌گوید؟",
        "records": [
            "نشانی (URL) یا شناسهٔ سند",
            "متن دقیق نقل‌قول",
            "تاریخ دسترسی",
            "درجهٔ اعتماد به منبع",
        ],
        "focal": False,
    },
    {
        "id": "claim",
        "index": 2,
        "title": "ادعای اتمی",
        "question": "گزاره به ادعاهای مستقل و قابل‌آزمون شکسته شده است؟",
        "records": [
            "متن یک ادعای واحد",
            "برچسب نوع: واقعیت، ارزیابی، فرضیه یا توصیه",
            "کد اطمینان [F] یا [I] یا [H] یا [M]",
        ],
        "focal": False,
    },
    {
        "id": "relation",
        "index": 3,
        "title": "رابطهٔ شاهد",
        "question": "این نقل‌قول ادعا را پشتیبانی می‌کند، به چالش می‌کشد یا زمینه می‌دهد؟",
        "records": [
            "پیوند هر نقل‌قول به یک ادعا",
            "نوع رابطه: پشتیبان، چالشی یا زمینه",
            "شدت رابطه از ۱ تا ۵",
        ],
        "focal": False,
    },
    {
        "id": "assess",
        "index": 4,
        "title": "ارزیابی و فرضیهٔ رقیب",
        "question": "اطمینان از پوشش شاهد می‌آید؛ چه فرضیهٔ رقیبی این ادعا را رد می‌کند؟",
        "records": [
            "اطمینان مشتق از شاهد، نه از قوت متن",
            "فرضیهٔ رقیب و شاخص رد آن",
            "پوشش شاهد: URL و نقل‌قول ثبت‌شده",
        ],
        "focal": True,
    },
    {
        "id": "action",
        "index": 5,
        "title": "اقدام پیشنهادی",
        "question": "با این ادعا و این شاهد چه باید کرد؟",
        "records": [
            "اقدام کم‌هزینه و برگشت‌پذیر",
            "مالک و مهلت",
            "شاخصی برای بازبینی نتیجه",
        ],
        "focal": False,
    },
]


def _text(value: Any) -> str:
    """رشتهٔ امن و بدون فاصلهٔ اضافه؛ None → رشتهٔ خالی."""
    if value is None:
        return ""
    return str(value).strip()


def _page_key(url: str) -> str:
    """شناسهٔ صفحهٔ مستقل از URL: پارامتر id اگر بود، وگرنه نشانی بدون اسلش پایانی."""
    url = _text(url)
    if not url:
        return ""
    match = re.search(r"[?&]id=([^&#]+)", url)
    if match:
        return match.group(1)
    return url.rstrip("/")


def _source_entry(raw: Any) -> Dict[str, Any]:
    """یک رکورد دفتر منبع را به ساختار زنجیره تبدیل می‌کند."""
    raw = raw if isinstance(raw, dict) else {}
    url = _text(raw.get("url"))
    quote = _text(raw.get("quote"))
    has_url = bool(url)
    has_quote = bool(quote)
    status = DOCUMENTED if (has_url and has_quote) else NEEDS_REVIEW
    return {
        "id": _text(raw.get("id")),
        "source": _text(raw.get("source")) or "—",
        "url": url,
        "page": _page_key(url),
        "quote": quote,
        "access_time": _text(raw.get("access_time")),
        "confidence": raw.get("confidence"),
        "has_url": has_url,
        "has_quote": has_quote,
        "status": status,
        "status_label": STATUS_LABELS[status],
    }


def _claim_chain(raw: Any, position: int) -> Dict[str, Any]:
    """زنجیرهٔ پنج‌گامی یک ادعا: گام‌ها، منبع‌ها و وضعیت بازبینی."""
    raw = raw if isinstance(raw, dict) else {}
    statement = _text(raw.get("statement"))
    claim_type = _text(raw.get("claim_type")) or "ارزیابی"
    certainty_code = _text(raw.get("certainty_code")) or "I"
    certainty = _text(raw.get("certainty"))
    ledger = raw.get("ledger") if isinstance(raw.get("ledger"), list) else []
    sources = [_source_entry(item) for item in ledger]
    source_count = len(sources)
    pages = sorted({s["page"] for s in sources if s["page"]})
    with_url = sum(1 for s in sources if s["has_url"])
    with_quote = sum(1 for s in sources if s["has_quote"])
    all_url = source_count > 0 and with_url == source_count
    all_quote = source_count > 0 and with_quote == source_count
    needs_review = not (all_url and all_quote)
    status = NEEDS_REVIEW if needs_review else DOCUMENTED
    is_fact = claim_type == "واقعیت"
    verified_fact = bool(is_fact and status == DOCUMENTED)
    unverified_fact = bool(is_fact and status == NEEDS_REVIEW)

    if unverified_fact:
        type_label = "واقعیتِ تأییدنشده"
    elif is_fact:
        type_label = "واقعیت مستند"
    else:
        type_label = claim_type

    if not sources:
        source_detail = "هیچ منبعی در دفتر منبع ثبت نشده"
    else:
        source_detail = (
            "%d منبع ثبت‌شده · %d با URL · %d با نقل‌قول" % (source_count, with_url, with_quote)
        )

    if not sources:
        relation_detail = "هیچ نقل‌قولی به این ادعا وصل نشده"
    elif all_quote:
        relation_detail = "%d نقل‌قول متصل به ادعا" % with_quote
    else:
        relation_detail = "%d نقل‌قول متصل از %d منبع" % (with_quote, source_count)

    if status == DOCUMENTED:
        assess_detail = "پوشش شاهد کامل است؛ اطمینان از شاهد ثبت‌شده پشتیبانی می‌شود"
        action_detail = "قابل استناد با ارجاع به منبع ثبت‌شده؛ بازبینی در چرخهٔ بعدی"
        action_status = DOCUMENTED
    elif unverified_fact:
        assess_detail = "ادعای «واقعیت» بدون URL و نقل‌قول — به‌عنوان واقعیت تأییدشده ثبت نمی‌شود"
        action_detail = "ثبت URL و نقل‌قول منبع پیش از استناد به‌عنوان واقعیت"
        action_status = PENDING
    else:
        assess_detail = "پوشش شاهد ناقص است؛ ارزیابی نیازمند بازبینی است"
        action_detail = "ثبت URL و نقل‌قول منبع پیش از استناد و اقدام"
        action_status = PENDING

    steps = [
        {
            "id": "source",
            "index": 1,
            "status": DOCUMENTED if (all_url and all_quote) else NEEDS_REVIEW,
            "detail": source_detail,
        },
        {
            "id": "claim",
            "index": 2,
            "status": DOCUMENTED,
            "detail": "ادعای اتمی با برچسب «%s» و کد اطمینان %s" % (claim_type, certainty_code),
        },
        {
            "id": "relation",
            "index": 3,
            "status": DOCUMENTED if all_quote else NEEDS_REVIEW,
            "detail": relation_detail,
        },
        {
            "id": "assess",
            "index": 4,
            "status": status,
            "detail": assess_detail,
        },
        {
            "id": "action",
            "index": 5,
            "status": action_status,
            "detail": action_detail,
        },
    ]

    return {
        "index": position,
        "statement": statement,
        "claim_type": claim_type,
        "type_label": type_label,
        "certainty_code": certainty_code,
        "certainty": certainty,
        "provenance": _text(raw.get("provenance")),
        "sources": sources,
        "source_count": source_count,
        "pages": pages,
        "independent_pages": len(pages),
        "quotes_count": with_quote,
        "sources_with_url": with_url,
        "sources_with_quote": with_quote,
        "status": status,
        "status_label": STATUS_LABELS[status],
        "needs_review": needs_review,
        "is_fact": is_fact,
        "verified_fact": verified_fact,
        "unverified_fact": unverified_fact,
        "steps": steps,
    }


def _counts(items: Iterable[str], order: Iterable[str]) -> Dict[str, int]:
    """شمارش با ترتیب ثابت؛ هر برچسب تازه هم شمرده می‌شود."""
    result = {key: 0 for key in order}
    for item in items:
        result[item] = result.get(item, 0) + 1
    return result


def summarize(claims: List[Dict[str, Any]]) -> Dict[str, Any]:
    """خلاصهٔ شمار ادعاها و شکاف‌های شاهد."""
    total = len(claims)
    documented = sum(1 for c in claims if not c["needs_review"])
    needing = total - documented
    total_sources = sum(c["source_count"] for c in claims)
    sources_url = sum(c["sources_with_url"] for c in claims)
    sources_quote = sum(c["sources_with_quote"] for c in claims)
    sources_access = sum(
        1 for c in claims for s in c["sources"] if s.get("access_time")
    )
    all_pages = sorted({p for c in claims for p in (c.get("pages") or [])})
    claims_with_url = sum(1 for c in claims if c["sources_with_url"])
    claims_with_quote = sum(1 for c in claims if c["sources_with_quote"])
    claims_with_source = sum(1 for c in claims if c["source_count"])
    gaps = [
        {"id": "no_source", "label": "بدون هیچ منبع ثبت‌شده", "count": total - claims_with_source},
        {"id": "no_url", "label": "بدون URL", "count": total - claims_with_url},
        {"id": "no_quote", "label": "بدون نقل‌قول", "count": total - claims_with_quote},
        {
            "id": "no_access_time",
            "label": "بدون تاریخ دسترسی",
            "count": sum(
                1 for c in claims
                if (not c["sources"]) or any(not s.get("access_time") for s in c["sources"])
            ),
        },
        {
            "id": "unverified_fact",
            "label": "ادعای «واقعیت» تأییدنشده",
            "count": sum(1 for c in claims if c["unverified_fact"]),
        },
    ]
    return {
        "total_claims": total,
        "by_type": _counts((c["claim_type"] for c in claims), CLAIM_TYPE_ORDER),
        "by_certainty_code": _counts((c["certainty_code"] for c in claims), CERTAINTY_ORDER),
        "claims_with_source": claims_with_source,
        "claims_with_url": claims_with_url,
        "claims_without_url": total - claims_with_url,
        "claims_with_quote": claims_with_quote,
        "claims_without_quote": total - claims_with_quote,
        "claims_needing_review": needing,
        "claims_documented": documented,
        "verified_facts": sum(1 for c in claims if c["verified_fact"]),
        "unverified_facts": sum(1 for c in claims if c["unverified_fact"]),
        "documented_ratio": round(documented / total, 3) if total else 0.0,
        "total_sources": total_sources,
        "sources_with_url": sources_url,
        "sources_with_quote": sources_quote,
        "sources_with_access_time": sources_access,
        "independent_pages": len(all_pages),
        "pages": all_pages,
        "source_url_ratio": round(sources_url / total_sources, 3) if total_sources else 0.0,
        "source_quote_ratio": round(sources_quote / total_sources, 3) if total_sources else 0.0,
        "gaps": gaps,
    }


def build_evidence_chain(claims: Iterable[Any], generated: str = "") -> Dict[str, Any]:
    """ساخت زنجیرهٔ شواهد تا اقدام از فهرست ادعاهای معرفتی."""
    chain = [_claim_chain(raw, i) for i, raw in enumerate(claims or [], start=1)]
    return {
        "title": "زنجیرهٔ شواهد تا اقدام",
        "generated": generated,
        "rule": DISPLAY_RULE,
        "steps": [dict(step, records=list(step["records"])) for step in EVIDENCE_STEPS],
        "claims": chain,
        "summary": summarize(chain),
    }
