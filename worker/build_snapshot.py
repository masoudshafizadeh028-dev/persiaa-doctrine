#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ساخت عکس‌های JSON پیش‌تولیدشدهٔ API خواندنی موتور دکترین برای Worker کلاودفلر.

این اسکریپت از همان dispatch خود doctrine_api.py استفاده می‌کند و خروجی
مسیرهای GET عمومی را در worker/data/ به‌صورت JSON می‌نویسد؛ Worker فقط
همین فایل‌ها را سرو می‌کند و هیچ منطق موتور یا مسیر نوشتنی روی آن نیست.

اجرا:
    python3 worker/build_snapshot.py                  # نوشتن worker/data/
    python3 worker/build_snapshot.py --check          # فقط بررسی هم‌گامی با فایل‌های کامیت‌شده
    python3 worker/build_snapshot.py --generated-at 2026-12-30T15:30:00Z
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA_DIR = os.path.join(HERE, "data")

SNAPSHOT_SCHEMA = "persiaa.doctrine_worker_snapshot/v1"

# مسیرهای خواندنی عمومی که Worker سرو می‌کند (هم‌راستا با PUBLIC_GET_PATHS در doctrine_api.py)
PUBLIC_READ_ROUTES = (
    ("GET", "/api/system"),
    ("GET", "/api/evidence-chain"),
    ("GET", "/api/documents"),
    ("GET", "/api/documents/{doc_id}"),
    ("GET", "/api/patterns"),
    ("GET", "/api/patterns/{pattern_id}"),
    ("GET", "/api/roadmap"),
    ("GET", "/api/skills"),
    ("GET", "/api/plugins"),
    ("GET", "/api/search?q=..."),
    ("GET", "/api/status/{task_id}"),
)


def _load_doctrine_api():
    """بارگذاری doctrine_api.py از ریشهٔ مخزن (همان الگوی build_app.py)."""
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    try:
        import doctrine_api  # type: ignore
        return doctrine_api
    except ImportError:
        path = os.path.join(ROOT, "doctrine_api.py")
        spec = importlib.util.spec_from_file_location("doctrine_api", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod


def _default_generated_at() -> str:
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch and epoch.strip().isdigit():
        return datetime.fromtimestamp(int(epoch), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _dumps(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_files(generated_at: Optional[str] = None) -> Dict[str, str]:
    """خروجی dispatch را به نگاشت «مسیر نسبی → متن JSON» تبدیل می‌کند.

    زمان ساخت در همهٔ فایل‌ها قطعی است (generated_at) تا خروجی تکرارپذیر باشد:
    /api/system → api_time و /api/evidence-chain → generated با همین مقدار پر می‌شوند.
    """
    generated_at = generated_at or _default_generated_at()
    api = _load_doctrine_api()

    def get(path: str, query: Optional[Dict[str, List[str]]] = None) -> Any:
        return api.dispatch("GET", path, query or {}, None)

    system = get("/api/system")
    system["api_time"] = generated_at
    system["api_service"] = "persiaa-doctrine-api (Worker، عکس خواندنی از doctrine_api.py)"
    # ترتیب red_lines از مجموعهٔ موتور می‌آید و بین اجراها ناپایدار است؛ برای خروجی تکرارپذیر مرتب می‌شود
    if isinstance(system.get("red_lines"), list):
        system["red_lines"] = sorted(system["red_lines"])

    evidence = get("/api/evidence-chain")
    evidence["generated"] = generated_at

    documents = get("/api/documents")
    doc_ids = [d["id"] for d in documents.get("documents", [])]
    doc_details = {doc_id: get(f"/api/documents/{doc_id}") for doc_id in doc_ids}

    patterns = get("/api/patterns")
    db = api.ENGINE.document_database
    pattern_ids = list(getattr(db, "strategic_patterns", {}).keys())
    pattern_details = {pid: get(f"/api/patterns/{pid}") for pid in pattern_ids}

    roadmap = get("/api/roadmap")
    skills = get("/api/skills")
    plugins = get("/api/plugins")

    # نمایهٔ جست‌وجوی زیررشته‌ای: همان فیلدهایی که search_documents پایتون بررسی می‌کند
    search_index = []
    for doc in db.documents.values():
        search_index.append({
            "id": doc.id,
            "title": doc.title,
            "category": doc.category.value,
            "strategic_weight": doc.strategic_weight,
            "summary": doc.summary,
            "themes": list(doc.themes or []),
            "concepts": [getattr(c, "concept", "") for c in (doc.concepts or [])],
        })

    files: Dict[str, str] = {}
    files["system.json"] = _dumps(system)
    files["evidence-chain.json"] = _dumps(evidence)
    files["documents.json"] = _dumps(documents)
    for doc_id, payload in doc_details.items():
        files[f"documents/{doc_id}.json"] = _dumps(payload)
    files["patterns.json"] = _dumps(patterns)
    for pid, payload in pattern_details.items():
        files[f"patterns/{pid}.json"] = _dumps(payload)
    files["roadmap.json"] = _dumps(roadmap)
    files["skills.json"] = _dumps(skills)
    files["plugins.json"] = _dumps(plugins)
    files["search-index.json"] = _dumps(search_index)

    summary = evidence.get("summary", {})
    manifest = {
        "schema": SNAPSHOT_SCHEMA,
        "generated_at": generated_at,
        "source": "doctrine_api.dispatch (GET)",
        "read_only": True,
        "routes": [{"method": m, "path": p} for m, p in PUBLIC_READ_ROUTES],
        "counts": {
            "documents": len(doc_ids),
            "document_details": len(doc_details),
            "patterns": len(pattern_ids),
            "pattern_details": len(pattern_details),
            "claims": summary.get("total_claims"),
            "claims_documented": summary.get("claims_documented"),
            "claims_needing_review": summary.get("claims_needing_review"),
            "verified_facts": summary.get("verified_facts"),
        },
        "files": {
            name: {"sha256": _sha256(text), "bytes": len(text.encode("utf-8"))}
            for name, text in sorted(files.items())
        },
    }
    files["manifest.json"] = _dumps(manifest)
    return files


def write_files(files: Dict[str, str], out_dir: str = DATA_DIR) -> None:
    for name, text in sorted(files.items()):
        target = os.path.join(out_dir, name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    # حذف فایل‌های قدیمی‌ای که دیگر در خروجی نیستند (مثلاً سند حذف‌شده)
    for base, _dirs, names in os.walk(out_dir):
        for name in names:
            full = os.path.join(base, name)
            rel = os.path.relpath(full, out_dir).replace(os.sep, "/")
            if rel not in files:
                os.remove(full)


def check_files(files: Dict[str, str], out_dir: str = DATA_DIR) -> List[str]:
    """فهرست اختلاف‌ها بین خروجی تازه و فایل‌های موجود روی دیسک."""
    problems: List[str] = []
    existing = set()
    for base, _dirs, names in os.walk(out_dir):
        for name in names:
            full = os.path.join(base, name)
            existing.add(os.path.relpath(full, out_dir).replace(os.sep, "/"))
    for name, text in sorted(files.items()):
        full = os.path.join(out_dir, name)
        if not os.path.exists(full):
            problems.append(f"missing: {name}")
            continue
        with open(full, encoding="utf-8") as fh:
            if fh.read() != text:
                problems.append(f"stale: {name}")
    for name in sorted(existing - set(files)):
        problems.append(f"extra: {name}")
    return problems


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="ساخت عکس JSON خواندنی برای Worker موتور دکترین")
    parser.add_argument("--check", action="store_true", help="فقط هم‌گامی worker/data را بررسی کن")
    parser.add_argument("--out", default=DATA_DIR, help="پوشهٔ خروجی (پیش‌فرض worker/data)")
    parser.add_argument("--generated-at", default=None, help="زمان ساخت ISO (برای خروجی تکرارپذیر)")
    args = parser.parse_args(argv)

    generated_at = args.generated_at
    if args.check and not generated_at:
        manifest_path = os.path.join(args.out, "manifest.json")
        if os.path.exists(manifest_path):
            with open(manifest_path, encoding="utf-8") as fh:
                generated_at = json.load(fh).get("generated_at")
    files = build_files(generated_at)
    if args.check:
        problems = check_files(files, args.out)
        if problems:
            print("worker/data با خروجی doctrine_api هم‌گام نیست:")
            for item in problems:
                print("  -", item)
            return 1
        print("worker/data هم‌گام است (%d فایل)." % len(files))
        return 0
    write_files(files, args.out)
    manifest = json.loads(files["manifest.json"])
    print("نوشته شد: %s — %d فایل، ساخت %s" % (args.out, len(files), manifest["generated_at"]))
    print("خلاصه:", json.dumps(manifest["counts"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
