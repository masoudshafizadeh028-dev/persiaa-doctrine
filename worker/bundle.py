#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""بسته‌بندی Worker «persiaa-doctrine-api» در یک ماژول تک‌فایلی برای کلاودفلر.

خروجی: worker/dist/persiaa-doctrine-api.mjs
  = منطق worker/src/app.mjs + عکس JSON (worker/data/) به‌صورت یک شیء JS.

اجرا:
    python3 worker/bundle.py
    python3 worker/bundle.py --out /tmp/worker.mjs
"""
from __future__ import annotations

import argparse
import json
import os
import re
from typing import Dict, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA_DIR = os.path.join(HERE, "data")
SRC = os.path.join(HERE, "src", "app.mjs")
DIST_DIR = os.path.join(HERE, "dist")
DIST_FILE = os.path.join(DIST_DIR, "persiaa-doctrine-api.mjs")
WORKER_NAME = "persiaa-doctrine-api"
COMPATIBILITY_DATE = "2026-12-01"


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _read_json(path: str) -> object:
    return json.loads(_read_text(path))


def snapshot_object_literal(data_dir: str = DATA_DIR) -> str:
    """عکس JSON را بدون تغییر متن به یک شیء literal جاوااسکریپت تبدیل می‌کند.

    هر فایل JSON عیناً (با همان قالب‌بندی) داخل شیء می‌نشیند؛ JSON معتبر، JS معتبر است.
    """
    documents = _read_json(os.path.join(data_dir, "documents.json"))
    doc_ids = [d["id"] for d in documents["documents"]]
    pattern_ids = sorted(
        name[:-5] for name in os.listdir(os.path.join(data_dir, "patterns")) if name.endswith(".json")
    )

    def entry(key: str, rel: str) -> str:
        return '  "%s": %s' % (key, _read_text(os.path.join(data_dir, rel)).strip())

    parts = [
        entry("manifest", "manifest.json"),
        entry("system", "system.json"),
        entry("evidenceChain", "evidence-chain.json"),
        entry("documents", "documents.json"),
        '  "documentDetails": {\n' + ",\n".join(
            '    "%s": %s' % (i, _read_text(os.path.join(data_dir, "documents", i + ".json")).strip())
            for i in doc_ids
        ) + "\n  }",
        entry("patterns", "patterns.json"),
        '  "patternDetails": {\n' + ",\n".join(
            '    "%s": %s' % (i, _read_text(os.path.join(data_dir, "patterns", i + ".json")).strip())
            for i in pattern_ids
        ) + "\n  }",
        entry("roadmap", "roadmap.json"),
        entry("skills", "skills.json"),
        entry("plugins", "plugins.json"),
        '  "searchIndex": {"documents": %s}' % _read_text(os.path.join(data_dir, "search-index.json")).strip(),
    ]
    return "{\n" + ",\n".join(parts) + "\n}"


def strip_exports(source: str) -> str:
    """حذف `export ` از ابتدای اعلان‌های سطح بالا تا کد در بسته یکپارچه شود."""
    return re.sub(r"^export\s+(?=(const|let|var|function|async|class)\b)", "", source, flags=re.M)


def build_bundle(data_dir: str = DATA_DIR) -> str:
    with open(SRC, encoding="utf-8") as fh:
        app_source = strip_exports(fh.read())
    if re.search(r"^\s*(import|export)\s", app_source, flags=re.M):
        raise SystemExit("app.mjs نباید import/export دیگری داشته باشد")
    lines = [
        "// این فایل خودکار ساخته شده است: python3 worker/bundle.py — دستی ویرایش نکنید.",
        "// Worker خواندنی API موتور دکترین (persiaa-doctrine-api) — فقط GET عمومی از عکس JSON.",
        "",
        app_source.rstrip(),
        "",
        "// ─── عکس JSON که با worker/build_snapshot.py از dispatch خود doctrine_api.py ساخته شده ───",
        "const SNAPSHOT = " + snapshot_object_literal(data_dir) + ";",
        "",
        "export default {",
        "  async fetch(request) {",
        "    return handleRequest(request, SNAPSHOT);",
        "  },",
        "};",
        "",
    ]
    return "\n".join(lines)


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="بسته‌بندی تک‌فایلی Worker موتور دکترین")
    parser.add_argument("--out", default=DIST_FILE)
    parser.add_argument("--data", default=DATA_DIR)
    args = parser.parse_args(argv)
    bundle = build_bundle(args.data)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(bundle)
    print("بسته نوشته شد: %s (%d بایت)" % (args.out, len(bundle.encode("utf-8"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
