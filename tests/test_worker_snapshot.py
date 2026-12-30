# -*- coding: utf-8 -*-
"""آزمون عکس JSON پیش‌تولیدشدهٔ Worker خواندنی (worker/data) و بسته‌بندی آن."""
import json
import os
import subprocess
import sys

import doctrine_api

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_WORKER = os.path.join(_ROOT, "worker")
_DATA = os.path.join(_WORKER, "data")
if _WORKER not in sys.path:
    sys.path.insert(0, _WORKER)
import build_snapshot  # noqa: E402
import bundle  # noqa: E402


def _load(name):
    with open(os.path.join(_DATA, name), encoding="utf-8") as fh:
        return json.load(fh)


def test_manifest_schema_and_counts():
    manifest = _load("manifest.json")
    assert manifest["schema"] == build_snapshot.SNAPSHOT_SCHEMA
    assert manifest["read_only"] is True
    counts = manifest["counts"]
    assert counts["documents"] == 34
    assert counts["document_details"] == 34
    assert counts["patterns"] == 3
    assert counts["pattern_details"] == 3
    assert counts["claims"] == 5
    assert counts["claims_documented"] == 4
    assert counts["claims_needing_review"] == 1
    assert counts["verified_facts"] == 2


def test_manifest_lists_only_public_read_routes():
    manifest = _load("manifest.json")
    routes = manifest["routes"]
    paths = [r["path"] for r in routes]
    assert all(r["method"] == "GET" for r in routes)
    for expected in ("/api/system", "/api/evidence-chain", "/api/documents",
                     "/api/documents/{doc_id}", "/api/patterns", "/api/patterns/{pattern_id}",
                     "/api/roadmap", "/api/skills", "/api/plugins", "/api/search?q=..."):
        assert expected in paths
    assert not any("webhook" in p or "evaluate" in p or "plugins/import" in p for p in paths)


def test_snapshot_in_sync_with_dispatch():
    """خروجی تازهٔ dispatch باید عیناً همان فایل‌های کامیت‌شده باشد (بدون فایل گم‌شده/کهنه/اضافه)."""
    generated_at = _load("manifest.json")["generated_at"]
    assert build_snapshot.check_files(build_snapshot.build_files(generated_at)) == []


def test_snapshot_matches_live_dispatch_payloads():
    generated_at = _load("manifest.json")["generated_at"]
    files = build_snapshot.build_files(generated_at)
    system = json.loads(files["system.json"])
    live_system = doctrine_api.dispatch("GET", "/api/system", {}, None)
    live_system["api_time"] = generated_at
    live_system["api_service"] = system["api_service"]
    if isinstance(live_system.get("red_lines"), list):
        live_system["red_lines"] = sorted(live_system["red_lines"])
    assert system == live_system

    chain = json.loads(files["evidence-chain.json"])
    live_chain = doctrine_api.dispatch("GET", "/api/evidence-chain", {}, None)
    assert chain["claims"] == live_chain["claims"]
    assert chain["summary"] == live_chain["summary"]
    assert chain["summary"]["verified_facts"] == 2
    assert chain["summary"]["claims_documented"] == 4
    assert chain["summary"]["claims_needing_review"] == 1

    for doc_id in ("doc-001", "doc-007", "doc-015"):
        assert json.loads(files["documents/%s.json" % doc_id]) == doctrine_api.dispatch(
            "GET", "/api/documents/%s" % doc_id, {}, None)
    assert json.loads(files["roadmap.json"]) == doctrine_api.dispatch("GET", "/api/roadmap", {}, None)
    assert json.loads(files["skills.json"]) == doctrine_api.dispatch("GET", "/api/skills", {}, None)
    assert json.loads(files["plugins.json"]) == doctrine_api.dispatch("GET", "/api/plugins", {}, None)


def test_claim_five_stays_needs_review():
    chain = _load("evidence-chain.json")
    claim = chain["claims"][4]
    assert claim["needs_review"] is True
    assert claim["statement"]
    assert "هوش مصنوعی" in claim["statement"] or "PerShiA" in claim["statement"]
    assert claim["source_count"] == 0 or all(not s.get("url") for s in claim.get("sources", []))


def test_search_index_covers_all_documents():
    docs = _load("documents.json")["documents"]
    index = _load("search-index.json")
    assert [d["id"] for d in index] == [d["id"] for d in docs]
    for row in index:
        assert isinstance(row["themes"], list)
        assert isinstance(row["concepts"], list)
        assert row["summary"]


def test_build_snapshot_cli_check_passes():
    result = subprocess.run(
        [sys.executable, os.path.join(_WORKER, "build_snapshot.py"), "--check"],
        cwd=_ROOT, capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_bundle_is_deterministic_and_embeds_snapshot(tmp_path):
    out1 = tmp_path / "a.mjs"
    out2 = tmp_path / "b.mjs"
    subprocess.run([sys.executable, os.path.join(_WORKER, "bundle.py"), "--out", str(out1)],
                   cwd=_ROOT, check=True, capture_output=True, text=True, timeout=120)
    subprocess.run([sys.executable, os.path.join(_WORKER, "bundle.py"), "--out", str(out2)],
                   cwd=_ROOT, check=True, capture_output=True, text=True, timeout=120)
    first = out1.read_text(encoding="utf-8")
    second = out2.read_text(encoding="utf-8")
    assert first == second
    assert "const SNAPSHOT = {" in first
    assert "export default {" in first
    assert "handleRequest(request, SNAPSHOT)" in first
    assert "Access-Control-Allow-Origin" in first
    # هیچ مسیر نوشتنی در بسته نباشد
    assert "/api/webhooks/inbound" not in first
    assert "h_evaluate" not in first


def test_bundle_snapshot_literal_contains_same_data():
    """شیء SNAPSHOT داخل بسته همان محتوای worker/data را دارد (بدون بازنویسی مقادیر)."""
    literal = bundle.snapshot_object_literal()
    snapshot = json.loads(literal)
    summary = snapshot["evidenceChain"]["summary"]
    assert summary["claims_needing_review"] == 1
    assert summary["claims_documented"] == 4
    assert summary["verified_facts"] == 2
    assert len(snapshot["documentDetails"]) == 34
    assert len(snapshot["patternDetails"]) == 3
    assert len(snapshot["searchIndex"]["documents"]) == 34
    assert snapshot["manifest"]["read_only"] is True
    assert snapshot["manifest"] == _load("manifest.json")
    assert snapshot["documentDetails"]["doc-001"] == _load("documents/doc-001.json")
    assert snapshot["system"] == _load("system.json")
