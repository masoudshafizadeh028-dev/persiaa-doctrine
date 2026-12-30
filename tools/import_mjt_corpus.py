#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ساخت پیش‌نویس سند تازه برای doctrine_data.json از پیکرهٔ MJT (rahbar.ir).

این ابزار فقط «فیلدهای قطعی» را از پیام‌های پیکره برمی‌دارد:
    id، title، date_shamsi، source_url، archive_cid، provenance
و برای فیلدهای تحلیلی (category، themes، concepts، analysis_layers، links،
strategic_weight، summary) جای خالی می‌گذارد تا انسان آن‌ها را از خود متن بنویسد.

قواعد:
    * هیچ‌گاه doctrine_data.json را تغییر نمی‌دهد؛ خروجی همیشه فایل پیش‌نویس جدا است.
    * پیش‌نویس‌های قبلی را بازنویسی نمی‌کند: ادغام بر پایهٔ archive_cid و
      نسخهٔ موجود هر سند دست‌نخورده می‌ماند.
    * متن تحلیلی را حدس نمی‌زند؛ متن پیام را هم در پیش‌نویس نمی‌ریزد.
    * اسناد تازه «شاهد» هستند، نه حقیقت؛ تأییدشده نیستند.

نمونه:
    python3 tools/import_mjt_corpus.py --messages /path/messages_62.json
    python3 tools/import_mjt_corpus.py --messages ... --dry-run
    python3 tools/import_mjt_corpus.py --messages ... --after 1405/9/18 --limit 5
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(_HERE)
DEFAULT_DATA = os.path.join(_REPO, "doctrine_data.json")
DEFAULT_OUT = os.path.join(_HERE, "drafts", "mjt_draft_doctrine_docs.json")
PROVENANCE = "پیکرهٔ رسمی rahbar.ir — شاهد، نه حقیقت؛ تأییدشده نیست"
# 1864 همان پیام هفتهٔ وحدت است که پیش‌تر به‌صورت doc-015 آمده و نباید تکرار شود.
DEFAULT_EXCLUDE = "1864"
TITLE_MAX = 110

# جای خالی فیلدهای تحلیلی — انسان باید از متن پر کند
EMPTY_ANALYSIS: Dict[str, Any] = {
    "category": "",
    "themes": [],
    "concepts": [],
    "analysis_layers": {"زیرین": [], "روبنایی": []},
    "links": {"internal": [], "external": []},
    "strategic_weight": None,
    "summary": "",
}


def _norm_date(value: str) -> Tuple[int, ...]:
    """تبدیل تاریخ شمسی «1405/7/6» به چندتایی عددی برای مقایسه."""
    parts = re.split(r"[/\-.]", str(value or "").strip())
    out: List[int] = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        try:
            out.append(int(p))
        except ValueError:
            return ()
    return tuple(out)


def _clean_title(value: str) -> str:
    """حذف فاصله‌های اضافی و کوتاه‌کردن محافظه‌کارانهٔ عنوان رسمی."""
    t = re.sub(r"\s+", " ", str(value or "")).strip()
    # برخی عنوان‌های پیکره با تاریخ شمسی شروع می‌شوند («1405/7/16 ...»)؛ تاریخ در فیلد جداگانه است.
    t = re.sub(r"^\d{4}/\d{1,2}/\d{1,2}\s+", "", t)
    if len(t) > TITLE_MAX:
        t = t[: TITLE_MAX - 1].rstrip() + "…"
    return t


def _cid_of(msg: Dict[str, Any]) -> int | None:
    raw = msg.get("archive_cid")
    if raw is None or str(raw).strip() == "":
        return None
    try:
        return int(str(raw).strip())
    except ValueError:
        return None


def _doc_num(doc_id: str) -> int:
    m = re.search(r"(\d+)$", str(doc_id or ""))
    return int(m.group(1)) if m else 0


def _next_id(existing_ids: List[str]) -> str:
    n = max([_doc_num(i) for i in existing_ids] + [0]) + 1
    return f"doc-{n:03d}"


def _load_json(path: str) -> Any:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _load_existing_cids(data_path: str) -> set:
    """شناسه‌های آرشیو که پیش‌تر در doctrine_data.json آمده‌اند."""
    if not os.path.exists(data_path):
        return set()
    data = _load_json(data_path)
    docs = data.get("documents", []) if isinstance(data, dict) else []
    cids = set()
    for d in docs:
        c = d.get("archive_cid")
        if c is not None:
            try:
                cids.add(int(c))
            except (TypeError, ValueError):
                pass
    return cids


def _load_draft(out_path: str) -> Dict[str, Any]:
    if os.path.exists(out_path):
        obj = _load_json(out_path)
        if isinstance(obj, dict) and isinstance(obj.get("documents"), list):
            return obj
        if isinstance(obj, list):
            return {"_meta": {}, "documents": obj}
    return {"_meta": {}, "documents": []}


def build_drafts(messages: List[Dict[str, Any]], *, existing_cids: set,
                 existing_ids: List[str], after: str,
                 exclude: set, limit: int | None) -> Tuple[List[Dict[str, Any]], List[str]]:
    """برگرداندن (پیش‌نویس‌های تازه، فهرست پیام‌های نادیده‌گرفته‌شده با دلیل)."""
    after_key = _norm_date(after)
    skipped: List[str] = []
    candidates: List[Tuple[Tuple[int, ...], int, Dict[str, Any]]] = []
    for msg in messages:
        if not isinstance(msg, dict):
            continue
        cid = _cid_of(msg)
        if cid is None:
            skipped.append("پیام بدون archive_cid")
            continue
        if cid in exclude:
            skipped.append(f"{cid}: در فهرست استثنا")
            continue
        if cid in existing_cids:
            skipped.append(f"{cid}: پیش‌تر در doctrine_data.json یا پیش‌نویس هست")
            continue
        dkey = _norm_date(msg.get("date_shamsi", ""))
        if not dkey or not after_key:
            skipped.append(f"{cid}: تاریخ نامعتبر ({msg.get('date_shamsi', '')})")
            continue
        if dkey <= after_key:
            continue  # پیش از مبدأ زمانی — بی‌صدا کنار گذاشته می‌شود
        candidates.append((dkey, cid, msg))

    candidates.sort(key=lambda x: (x[0], x[1]))
    if limit is not None and limit >= 0:
        candidates = candidates[:limit]

    drafts: List[Dict[str, Any]] = []
    ids = list(existing_ids)
    for _dkey, cid, msg in candidates:
        doc_id = _next_id(ids)
        ids.append(doc_id)
        url = str(msg.get("source_url") or "").strip() or f"https://rahbar.ir/speech?cid={cid}"
        entry: Dict[str, Any] = {
            "id": doc_id,
            "title": _clean_title(msg.get("title_fa", "")),
            "date_shamsi": str(msg.get("date_shamsi", "")).strip(),
            "source_url": url,
            "archive_cid": cid,
            "provenance": PROVENANCE,
        }
        entry.update(json.loads(json.dumps(EMPTY_ANALYSIS, ensure_ascii=False)))
        entry["review_status"] = "needs_human_review"
        drafts.append(entry)
    return drafts, skipped


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="ساخت پیش‌نویس سند تازه از پیکرهٔ MJT (rahbar.ir) — بدون تغییر doctrine_data.json")
    ap.add_argument("--messages", default="/workspace/mjt_review/MJT_Research_Package/messages_62.json",
                    help="فایل JSON پیام‌های پیکرهٔ MJT")
    ap.add_argument("--data", default=DEFAULT_DATA, help="مسیر doctrine_data.json (فقط خواندنی)")
    ap.add_argument("--out", default=DEFAULT_OUT, help="فایل پیش‌نویس خروجی")
    ap.add_argument("--after", default="1405/6/7", help="تاریخ شمسی مبنا؛ فقط تازه‌ترها برداشته می‌شوند")
    ap.add_argument("--exclude", default=DEFAULT_EXCLUDE,
                    help="شناسه‌های آرشیو برای استثنا، جداشده با ویرگول (پیش‌فرض: 1864)")
    ap.add_argument("--limit", type=int, default=None, help="بیشینهٔ پیش‌نویس‌های تازه در این اجرا")
    ap.add_argument("--dry-run", action="store_true", help="فقط گزارش بده؛ چیزی ننویس")
    args = ap.parse_args(argv)

    if not os.path.exists(args.messages):
        print(f"خطا: فایل پیام‌ها یافت نشد: {args.messages}", file=sys.stderr)
        return 2
    messages = _load_json(args.messages)
    if isinstance(messages, dict):
        messages = messages.get("messages") or messages.get("documents") or []
    if not isinstance(messages, list):
        print("خطا: ساختار فایل پیام‌ها باید فهرست باشد.", file=sys.stderr)
        return 2

    exclude = set()
    for tok in str(args.exclude or "").split(","):
        tok = tok.strip()
        if tok.isdigit():
            exclude.add(int(tok))

    data = _load_json(args.data) if os.path.exists(args.data) else {}
    docs = data.get("documents", []) if isinstance(data, dict) else []
    existing_ids = [d.get("id", "") for d in docs]
    existing_cids = _load_existing_cids(args.data)

    draft_obj = _load_draft(args.out)
    draft_docs: List[Dict[str, Any]] = draft_obj.get("documents", [])
    for d in draft_docs:
        c = d.get("archive_cid")
        if c is not None:
            try:
                existing_cids.add(int(c))
            except (TypeError, ValueError):
                pass
        existing_ids.append(d.get("id", ""))

    new_drafts, skipped = build_drafts(
        messages, existing_cids=existing_cids, existing_ids=existing_ids,
        after=args.after, exclude=exclude, limit=args.limit)

    print(f"پیام‌های پیکره: {len(messages)}")
    print(f"مبدأ تاریخ (باید تازه‌تر باشد): {args.after}")
    print(f"پیش‌نویس تازه: {len(new_drafts)} | پیش‌نویس موجود: {len(draft_docs)}")
    for d in new_drafts:
        print(f"  + {d['id']} | cid={d['archive_cid']} | {d['date_shamsi']} | {d['title'][:60]}")
    if skipped:
        print(f"کنارگذاشته‌شده: {len(skipped)}")
        for s in skipped[:10]:
            print(f"  - {s}")

    if args.dry_run:
        print("حالت --dry-run: چیزی نوشته نشد.")
        return 0
    if not new_drafts:
        print("پیش‌نویس تازه‌ای نبود؛ فایل خروجی دست‌نخورده ماند.")
        return 0

    merged = draft_docs + new_drafts
    meta = {
        "generated_by": "tools/import_mjt_corpus.py",
        "source_messages": os.path.basename(args.messages),
        "after": args.after,
        "excluded_cids": sorted(exclude),
        "count": len(merged),
        "note": ("پیش‌نویس ورودی doctrine_data.json — فقط فیلدهای قطعی پر است؛ "
                 "فیلدهای تحلیلی را انسان از متن سند می‌نویسد. "
                 "این اسناد شاهدند، نه حقیقت؛ تأییدشده نیستند."),
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump({"_meta": meta, "documents": merged}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"نوشته شد: {args.out} ({len(merged)} پیش‌نویس)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
