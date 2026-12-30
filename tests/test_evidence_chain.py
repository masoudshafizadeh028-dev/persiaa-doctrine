# -*- coding: utf-8 -*-
"""آزمون زنجیرهٔ شواهد تا اقدام: ماژول مشترک، endpoint در هر دو بک‌اند و تب داشبورد."""
import asyncio
import importlib.util
import json
import os
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request

import pytest

import doctrine_api
from doctrine_evidence import (
    DOCUMENTED,
    EVIDENCE_STEPS,
    NEEDS_REVIEW,
    PENDING,
    build_evidence_chain,
)

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DASHBOARD = os.path.join(_ROOT, "doctrine_app.html")


def _get(base, path, headers=None):
    req = urllib.request.Request(base + path, method="GET")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def _serve():
    server = doctrine_api.build_stdlib_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, "http://127.0.0.1:%d" % server.server_address[1]


def _asgi_get(app, path):
    """درخواست GET درون‌حافظه‌ای برای FastAPI، بدون شبکه یا httpx."""
    async def invoke():
        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1", "method": "GET", "scheme": "http",
            "path": path, "raw_path": path.encode(), "query_string": b"",
            "root_path": "", "headers": [(b"accept", b"application/json")],
            "client": ("127.0.0.1", 12345), "server": ("127.0.0.1", 8000),
            "state": {},
        }
        incoming = [{"type": "http.request", "body": b"", "more_body": False}]
        outgoing = []

        async def receive():
            return incoming.pop(0) if incoming else {"type": "http.disconnect"}

        async def send(message):
            outgoing.append(message)

        await app(scope, receive, send)
        status = next(m["status"] for m in outgoing if m["type"] == "http.response.start")
        body = b"".join(m.get("body", b"") for m in outgoing
                        if m["type"] == "http.response.body")
        return status, json.loads(body.decode("utf-8"))

    return asyncio.run(invoke())


def _claim(statement, claim_type, certainty_code, ledger, provenance="test"):
    return {
        "statement": statement,
        "claim_type": claim_type,
        "certainty_code": certainty_code,
        "certainty": "[%s] برچسب آزمون" % certainty_code,
        "ledger": ledger,
        "provenance": provenance,
    }


# ─── ماژول مشترک ───

def test_five_steps_in_rtl_order_with_focal_assessment():
    assert [s["id"] for s in EVIDENCE_STEPS] == [
        "source", "claim", "relation", "assess", "action",
    ]
    assert [s["index"] for s in EVIDENCE_STEPS] == [1, 2, 3, 4, 5]
    assert [s["title"] for s in EVIDENCE_STEPS] == [
        "منبع و نقل‌قول", "ادعای اتمی", "رابطهٔ شاهد",
        "ارزیابی و فرضیهٔ رقیب", "اقدام پیشنهادی",
    ]
    assert [s["id"] for s in EVIDENCE_STEPS if s["focal"]] == ["assess"]
    assert all(s["records"] for s in EVIDENCE_STEPS)


def test_documented_claim_is_complete_chain():
    chain = build_evidence_chain([_claim(
        "ادعای مستند", "واقعیت", "F",
        [{"source": "سند", "url": "https://example.org/a", "quote": "متن دقیق",
          "access_time": "2026-01-01", "confidence": 0.9}],
    )])
    claim = chain["claims"][0]
    assert claim["status"] == DOCUMENTED
    assert claim["needs_review"] is False
    assert claim["verified_fact"] is True
    assert claim["unverified_fact"] is False
    assert claim["type_label"] == "واقعیت مستند"
    assert [s["status"] for s in claim["steps"]] == [DOCUMENTED] * 5
    assert chain["summary"]["claims_documented"] == 1
    assert chain["summary"]["documented_ratio"] == 1.0
    assert chain["summary"]["claims_needing_review"] == 0
    assert all(g["count"] == 0 for g in chain["summary"]["gaps"])


def test_fact_without_quote_is_needs_review_and_not_confirmed_fact():
    chain = build_evidence_chain([_claim(
        "ادعای نیمه‌مستند", "واقعیت", "F",
        [{"source": "سند", "url": "https://example.org/a", "quote": "",
          "access_time": "", "confidence": 0.5}],
    )])
    claim = chain["claims"][0]
    assert claim["needs_review"] is True
    assert claim["status"] == NEEDS_REVIEW
    assert claim["status_label"] == "نیازمند بازبینی"
    assert claim["verified_fact"] is False
    assert claim["unverified_fact"] is True
    assert "تأییدنشده" in claim["type_label"]
    assert claim["steps"][0]["status"] == NEEDS_REVIEW
    assert claim["steps"][2]["status"] == NEEDS_REVIEW
    assert claim["steps"][4]["status"] == PENDING
    gaps = {g["id"]: g["count"] for g in chain["summary"]["gaps"]}
    assert gaps["no_url"] == 0 and gaps["no_quote"] == 1 and gaps["unverified_fact"] == 1


def test_claim_with_empty_ledger_needs_review():
    chain = build_evidence_chain([_claim("بی‌منبع", "ارزیابی", "I", [])])
    claim = chain["claims"][0]
    assert claim["needs_review"] is True
    assert claim["source_count"] == 0
    assert claim["steps"][0]["status"] == NEEDS_REVIEW
    assert chain["summary"]["claims_without_url"] == 1
    assert chain["summary"]["claims_without_quote"] == 1
    gaps = {g["id"]: g["count"] for g in chain["summary"]["gaps"]}
    assert gaps["no_source"] == 1


# ─── مسیر و نگهبان کلید ───

def test_route_registered_and_public():
    assert "/api/evidence-chain" in doctrine_api.PUBLIC_GET_PATHS
    assert doctrine_api._is_public_get("/api/evidence-chain") is True
    assert doctrine_api._needs_rate_limit("GET", "/api/evidence-chain") is False
    route, params = doctrine_api.match_route("GET", "/api/evidence-chain")
    assert route is not None and route["handler"] is doctrine_api.h_evidence_chain
    assert params == {}
    assert route["path"] in [r["path"] for r in doctrine_api.root_index()["routes"]]


# ─── endpoint: stdlib بدون کلید ───

def test_endpoint_stdlib_without_api_key(monkeypatch, engine):
    monkeypatch.delenv("PERSHIAA_API_KEY", raising=False)
    server, base = _serve()
    try:
        status, body = _get(base, "/api/evidence-chain")
    finally:
        server.shutdown()
    assert status == 200
    assert [s["id"] for s in body["steps"]] == [
        "source", "claim", "relation", "assess", "action",
    ]
    assert len(body["steps"]) == 5
    engine_claims = doctrine_api.ENGINE.epistemic_engine.claims
    assert len(body["claims"]) == len(engine_claims)
    assert len(body["claims"]) == len(engine.epistemic_engine.claims)
    assert body["rule"]
    for claim in body["claims"]:
        assert [s["id"] for s in claim["steps"]] == [
            "source", "claim", "relation", "assess", "action",
        ]
        assert claim["source_count"] == len(claim["sources"])
        assert claim["claim_type"] in ("واقعیت", "ارزیابی", "فرضیه", "توصیه")
        assert claim["certainty_code"] in ("F", "I", "H", "M")
        for src in claim["sources"]:
            assert src["has_url"] is bool(src["url"])
            assert src["has_quote"] is bool(src["quote"])


def test_summary_counts_match_engine(monkeypatch):
    monkeypatch.delenv("PERSHIAA_API_KEY", raising=False)
    server, base = _serve()
    try:
        _, body = _get(base, "/api/evidence-chain")
    finally:
        server.shutdown()
    epistemic = doctrine_api.ENGINE.epistemic_engine
    profile = epistemic.epistemic_profile()
    by_type = {k: len(v) for k, v in epistemic.separate_by_type().items()}
    summary = body["summary"]
    assert summary["total_claims"] == profile["total_claims"] == len(body["claims"])
    assert summary["by_type"] == by_type
    assert body["engine_profile"]["total_claims"] == profile["total_claims"]
    assert body["engine_profile"]["average_certainty_weight"] == profile["average_certainty_weight"]
    for label, count in profile["distribution"].items():
        code = re.match(r"\[(\w)\]", label).group(1)
        assert summary["by_certainty_code"][code] == count
    # شمارش‌های شکاف با خود ادعاها هم‌خوان باشند
    claims = body["claims"]
    assert summary["claims_needing_review"] == sum(1 for c in claims if c["needs_review"])
    assert summary["claims_documented"] == sum(1 for c in claims if not c["needs_review"])
    assert summary["claims_without_url"] == sum(1 for c in claims if not c["sources_with_url"])
    assert summary["claims_without_quote"] == sum(1 for c in claims if not c["sources_with_quote"])
    assert summary["total_sources"] == sum(c["source_count"] for c in claims)
    assert summary["claims_documented"] + summary["claims_needing_review"] == summary["total_claims"]
    gaps = {g["id"]: g["count"] for g in summary["gaps"]}
    assert gaps["no_url"] == summary["claims_without_url"]
    assert gaps["no_quote"] == summary["claims_without_quote"]
    assert gaps["unverified_fact"] == summary["unverified_facts"]


def test_unverified_fact_never_exposed_as_confirmed_fact():
    body = doctrine_api.dispatch("GET", "/api/evidence-chain", {}, None)
    for claim in body["claims"]:
        if claim["claim_type"] == "واقعیت" and claim["needs_review"]:
            assert claim["verified_fact"] is False
            assert claim["unverified_fact"] is True
            assert claim["type_label"] != "واقعیت"
            assert claim["status_label"] == "نیازمند بازبینی"
        if claim["verified_fact"]:
            assert claim["status"] == DOCUMENTED
            assert claim["sources_with_url"] == claim["source_count"] > 0
            assert claim["sources_with_quote"] == claim["source_count"]
    summary = body["summary"]
    assert summary["verified_facts"] + summary["unverified_facts"] == summary["by_type"]["واقعیت"]


# ─── endpoint: FastAPI ───

@pytest.mark.skipif(not importlib.util.find_spec("fastapi"), reason="FastAPI نصب نیست")
def test_endpoint_fastapi_matches_stdlib(monkeypatch):
    monkeypatch.delenv("PERSHIAA_API_KEY", raising=False)
    app = doctrine_api.build_fastapi_app()
    status, body = _asgi_get(app, "/api/evidence-chain")
    assert status == 200
    reference = doctrine_api.dispatch("GET", "/api/evidence-chain", {}, None)
    assert body["summary"] == reference["summary"]
    assert [c["statement"] for c in body["claims"]] == [
        c["statement"] for c in reference["claims"]
    ]


# ─── داشبورد تولیدشده ───

def _dashboard_html():
    assert os.path.exists(_DASHBOARD), "doctrine_app.html ساخته نشده است"
    with open(_DASHBOARD, encoding="utf-8") as fh:
        return fh.read()


def test_dashboard_has_evidence_tab_and_section():
    html = _dashboard_html()
    assert 'data-tab="evidence"' in html
    assert re.search(r'<button class="tab-btn[^"]*" data-tab="evidence"[^>]*>', html)
    assert re.search(r'<section class="tab" id="tab-evidence"[^>]*>', html)
    for anchor in ('id="ev-chain"', 'id="ev-claims"', 'id="ev-summary"',
                   'id="ev-guide"', 'id="ev-refresh"', 'id="ev-api-base"'):
        assert anchor in html, anchor
    # هر دکمهٔ تب باید بخش متناظر داشته باشد
    tabs = re.findall(r'<button class="tab-btn[^"]*" data-tab="([\w-]+)"[^>]*>', html)
    assert "evidence" in tabs
    for tab in tabs:
        assert 'id="tab-%s"' % tab in html, tab


def test_dashboard_embedded_chain_matches_engine(engine):
    html = _dashboard_html()
    match = re.search(r"const DATA = (\{.*?\});\n", html, re.S)
    assert match, "DATA در داشبورد پیدا نشد"
    data = json.loads(match.group(1))
    chain = data["evidence_chain"]
    assert [s["id"] for s in chain["steps"]] == [
        "source", "claim", "relation", "assess", "action",
    ]
    claims = data["epistemic"]["claims"]
    assert len(chain["claims"]) == len(claims) == len(engine.epistemic_engine.claims)
    assert chain["summary"]["total_claims"] == len(claims)
    assert chain["summary"]["by_type"] == {
        k: len(v) for k, v in engine.epistemic_engine.separate_by_type().items()
    }
    for embedded, claim in zip(chain["claims"], claims):
        assert embedded["statement"] == claim["statement"]
        assert embedded["claim_type"] == claim["claim_type"]
        assert embedded["certainty_code"] == claim["certainty_code"]
        assert embedded["source_count"] == len(claim["ledger"])
        needs = (not claim["ledger"]) or any(
            not (src.get("url") or "").strip() or not (src.get("quote") or "").strip()
            for src in claim["ledger"]
        )
        assert embedded["needs_review"] is needs
        assert embedded["status_label"] == ("نیازمند بازبینی" if needs else "مستند")
    # برچسب‌های موردنیاز تب در HTML تولیدشده موجودند
    for text in ("زنجیرهٔ شواهد", "منبع و نقل‌قول", "ادعای اتمی", "رابطهٔ شاهد",
                 "ارزیابی و فرضیهٔ رقیب", "اقدام پیشنهادی", "نیازمند بازبینی"):
        assert text in html, text


def test_dashboard_has_file_origin_guard():
    """رفع P2: در file:// دکمهٔ «دریافت از API» نباید بی‌صدا شکست بخورد."""
    html = _dashboard_html()
    assert 'location.protocol==="file:"' in html
    assert "const FILE_ORIGIN_MSG=" in html
    assert "مرورگر درخواست به API محلی را از file:// مسدود می‌کند" in html
    assert "http://127.0.0.1:8000 — نشانی سرور API —" in html
    assert ".ev-file-warn{" in html
    # نگهبان پیش از حلقهٔ fetch و پیش از هر بازگشت بی‌صدا به دادهٔ تعبیه‌شده باشد
    guard = html.index('location.protocol==="file:"')
    assert guard < html.index("const res=await fetch(base+")
    assert guard < html.index("if(offline)renderAll(offline)")


def test_dashboard_file_origin_behaviour_node():
    """تست node: در file:// هیچ fetchی صادر نمی‌شود و پیام فارسی دیده می‌شود."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node نصب نیست")
    script = os.path.join(_ROOT, "tests", "test_evidence_file_origin.mjs")
    assert os.path.exists(script), "تست node پیدا نشد"
    proc = subprocess.run([node, script], capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
