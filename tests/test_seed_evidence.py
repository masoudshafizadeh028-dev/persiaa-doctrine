# -*- coding: utf-8 -*-
"""آزمون شواهد اولیهٔ ادعاهای پایه (evidence/seed_claims_evidence.json) و اتصال آن در موتور."""
import asyncio
import hashlib
import importlib.util
import json
import os
import re
import threading
import urllib.error
import urllib.request
import pytest
import doctrine_api
import doctrine_engine as de
from doctrine_evidence import DOCUMENTED, NEEDS_REVIEW, build_evidence_chain

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_EVIDENCE = os.path.join(_ROOT, "evidence", "seed_claims_evidence.json")
_DASHBOARD = os.path.join(_ROOT, "doctrine_app.html")

# ادعاهای پایه همان‌گونه که در seed موتور تعریف شده‌اند — نباید تغییر کنند.
SEED = [
    ("نظام سیاسی ایران بر محور ولایت فقیه و مردم‌سالاری دینی استوار است", "F", "واقعیت"),
    ("اقتصاد مقاومتی با سه رکن درون‌زایی، برون‌نگری و مردم‌محوری تعریف می‌شود", "F", "واقعیت"),
    ("گذار از «دولت اسلامی» به «جامعه اسلامی» مستلزم گذر از گره بوروکراسی است", "I", "ارزیابی"),
    ("جنگ آینده عمدتاً در لایه شناختی-رسانه‌ای و سایبری تعیین می‌شود", "H", "فرضیه"),
    ("پیوند دکترین تمدنی با زیرساخت هوش مصنوعی بومی (PerShiA) متغیر مفقوده سند اولیه بود", "M", "توصیه"),
]
EXPECTED_STATUS = [DOCUMENTED, DOCUMENTED, DOCUMENTED, DOCUMENTED, NEEDS_REVIEW]
EMPTY_NOTE = "بدون شاهد اولیهٔ تأییدشده"


def _evidence_data():
    assert os.path.exists(_EVIDENCE), "فایل شواهد اولیه وجود ندارد"
    with open(_EVIDENCE, encoding="utf-8") as fh:
        return json.load(fh)


def _engine_claims(engine):
    return [c.to_dict() for c in engine.epistemic_engine.claims]


def _get(base, path):
    req = urllib.request.Request(base + path, method="GET")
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


# ─── فایل داده ───

def test_evidence_file_covers_all_seed_claims():
    data = _evidence_data()
    claims = data["claims"]
    assert [c["index"] for c in claims] == [1, 2, 3, 4, 5]
    for record, (statement, _code, _type) in zip(claims, SEED):
        assert record["statement"] == statement
        assert record["statement_sha256"] == hashlib.sha256(statement.encode("utf-8")).hexdigest()


def test_every_recorded_quote_has_url_quote_date_and_confidence():
    for record in _evidence_data()["claims"]:
        for item in record["evidence"]:
            assert item["url"].startswith("https://"), item
            assert item["quote"].strip(), item
            assert len(item["quote"].strip()) > 20, item
            assert re.match(r"^\d{4}-\d{2}-\d{2}$", item["access_time"]), item
            assert 0.0 <= float(item["confidence"]) <= 1.0, item
            assert item["source"].strip(), item


def test_claim_five_declares_no_verified_primary_source():
    record = _evidence_data()["claims"][4]
    assert record["evidence"] == []
    assert EMPTY_NOTE in record["note"]


# ─── اتصال در موتور ───

def test_engine_ledger_matches_recorded_evidence(engine):
    claims = _engine_claims(engine)
    records = _evidence_data()["claims"]
    for record, claim in zip(records[:4], claims[:4]):
        assert len(claim["ledger"]) == len(record["evidence"])
        for entry, item in zip(claim["ledger"], record["evidence"]):
            assert entry["source"] == item["source"]
            assert entry["url"] == item["url"]
            assert entry["quote"] == item["quote"]
            assert entry["access_time"] == item["access_time"]
            assert entry["confidence"] == item["confidence"]
            assert entry["url"].strip() and entry["quote"].strip()


def test_claim_without_evidence_keeps_original_ledger(engine):
    ledger = _engine_claims(engine)[4]["ledger"]
    assert ledger == [{
        "source": "نقشه ذهنی تمدنی m6", "url": "", "quote": "",
        "access_time": "", "confidence": 0.5,
    }]


def test_seed_statement_certainty_and_type_unchanged(engine):
    claims = _engine_claims(engine)
    assert len(claims) == len(SEED) == 5
    for claim, (statement, code, ctype) in zip(claims, SEED):
        assert claim["statement"] == statement
        assert claim["certainty_code"] == code
        assert claim["claim_type"] == ctype
        assert claim["provenance"] == "seed"


def test_evidence_chain_statuses_reflect_recorded_evidence(engine):
    chain = build_evidence_chain(_engine_claims(engine))
    assert [c["status"] for c in chain["claims"]] == EXPECTED_STATUS
    summary = chain["summary"]
    assert summary["total_claims"] == 5
    assert summary["claims_documented"] == 4
    assert summary["claims_needing_review"] == 1
    assert summary["verified_facts"] == 2
    assert summary["unverified_facts"] == 0
    # هر منبع ثبت‌شده باید URL و نقل‌قول داشته باشد؛ تنها منبع بی‌شاهد، صفحهٔ خالی ادعای ۵ است.
    assert summary["total_sources"] == 16
    assert summary["sources_with_url"] == summary["sources_with_quote"] == 15
    assert [c["source_count"] for c in chain["claims"]] == [4, 3, 4, 4, 1]
    first = chain["claims"][0]
    assert first["type_label"] == "واقعیت مستند"
    assert first["verified_fact"] is True
    assert all(step["status"] == DOCUMENTED for step in first["steps"])
    last = chain["claims"][4]
    assert last["needs_review"] is True
    assert last["status_label"] == "نیازمند بازبینی"
    assert last["steps"][0]["status"] == NEEDS_REVIEW
    assert last["sources"][0]["quote"] == ""


def test_incomplete_or_mismatched_evidence_is_rejected(engine):
    claim = engine.epistemic_engine.claims[4]
    statement = claim.statement
    before = [l.to_dict() for l in claim.ledger]
    attach = de.EpistemicEngine._attach_seed_evidence
    valid = {"url": "https://example.org/x", "quote": "نقل‌قول آزمایشی کامل",
             "source": "آزمون", "access_time": "2026-12-30", "confidence": 0.7}
    # شاهد ناقص (بدون نقل‌قول یا بدون URL) پذیرفته نمی‌شود
    assert attach(claim, {"statement": statement, "evidence": [dict(valid, quote="")]}, statement) is False
    assert attach(claim, {"statement": statement, "evidence": [dict(valid, url="")]}, statement) is False
    # اثرانگشت ناهمخوان (متن ادعا عوض شده) پذیرفته نمی‌شود
    wrong_hash = {"statement_sha256": "0" * 64, "evidence": [valid]}
    assert attach(claim, wrong_hash, statement) is False
    # متن ناهمخوان پذیرفته نمی‌شود
    assert attach(claim, {"statement": "متن دیگر", "evidence": [valid]}, statement) is False
    assert [l.to_dict() for l in claim.ledger] == before
    # رکورد معتبر با همان اثرانگشت پذیرفته می‌شود
    good = {"statement": statement, "statement_sha256": de.statement_sha256(statement),
            "evidence": [valid]}
    assert attach(claim, good, statement) is True
    assert [l.to_dict() for l in claim.ledger] == [dict(valid)]


def test_missing_evidence_file_leaves_all_claims_needs_review(monkeypatch):
    assert de.load_seed_evidence(os.path.join(_ROOT, "evidence", "does-not-exist.json")) == {}
    monkeypatch.setattr(de, "load_seed_evidence", lambda *a, **k: {})
    fresh = de.EpistemicEngine()
    chain = build_evidence_chain([c.to_dict() for c in fresh.claims])
    assert [c["status"] for c in chain["claims"]] == [NEEDS_REVIEW] * 5
    assert chain["summary"]["claims_documented"] == 0
    assert chain["summary"]["unverified_facts"] == 2
    assert [c.statement for c in fresh.claims] == [s for s, _c, _t in SEED]


# ─── API ───

def test_api_stdlib_exposes_seed_evidence(monkeypatch, engine):
    monkeypatch.delenv("PERSHIAA_API_KEY", raising=False)
    server, base = _serve()
    try:
        status, body = _get(base, "/api/evidence-chain")
    finally:
        server.shutdown()
    assert status == 200
    assert [c["status"] for c in body["claims"]] == EXPECTED_STATUS
    assert body["claims"][0]["sources"][0]["url"] == "https://farsi.khamenei.ir/speech-content?id=17226"
    assert body["claims"][0]["sources"][0]["access_time"] == "2026-12-30"
    assert body["summary"]["claims_documented"] == 4
    assert body["summary"]["claims_needing_review"] == 1


@pytest.mark.skipif(not importlib.util.find_spec("fastapi"), reason="FastAPI نصب نیست")
def test_api_fastapi_exposes_seed_evidence(monkeypatch):
    monkeypatch.delenv("PERSHIAA_API_KEY", raising=False)
    app = doctrine_api.build_fastapi_app()
    status, body = _asgi_get(app, "/api/evidence-chain")
    assert status == 200
    assert [c["status"] for c in body["claims"]] == EXPECTED_STATUS
    assert body["summary"]["claims_documented"] == 4


# ─── داشبورد تولیدشده ───

def test_dashboard_embedded_chain_has_recorded_evidence():
    assert os.path.exists(_DASHBOARD), "doctrine_app.html ساخته نشده است"
    with open(_DASHBOARD, encoding="utf-8") as fh:
        html = fh.read()
    match = re.search(r"const DATA = (\{.*?\});\n", html, re.S)
    assert match, "DATA در داشبورد پیدا نشد"
    data = json.loads(match.group(1))
    chain = data["evidence_chain"]
    assert [c["status"] for c in chain["claims"]] == EXPECTED_STATUS
    assert chain["summary"]["claims_documented"] == 4
    assert chain["claims"][0]["sources"][0]["url"].startswith("https://farsi.khamenei.ir/")
    assert chain["claims"][4]["needs_review"] is True


# ── شاهدهای رسمی افزوده‌شده در ۳۰ دسامبر ۲۰۲۶ (شناسه‌های ۱۷۲۲۶، ۱۷۵۹۷، ۲۵۷۹۵، ۵۱۰۴۸) ──
OFFICIAL_PAGES = ("17226", "17597", "25993", "25795", "51048")
NEW_QUOTES = [
    (1, "17226", "مردم‌سالاری دینی که ابتکار امام بزرگوار ماست، میتواند نسخه‌ای برای همه‌ی این کشورها باشد؛ هم مردم‌سالاری است، هم از متن دین برخاسته است."),
    (1, "17597", "جمهوری اسلامی یعنی نظامی که در آن، مردم‌سالاری از اسلام گرفته شده است و با ارزشهای اسلامی همراه است."),
    (1, "17597", "یک مسئله، مسئله‌ی رهبری است؛ چیزی که در دنیا معمول نیست، در جمهوری اسلامی هست. ولایت فقیهی که امام بزرگوار ما معنا کردند، تعریف کردند، مطرح کردند و بعد پیاده کردند و بعد خود آن بزرگوار مظهر تام و تمام و کاملش بود"),
    (2, "25795", "نکته ‌ ی پنجم، مردم ‌ محوری است که در این سیاستها ملاحظه شده."),
    (3, "17597", "حلقه‌ی اول، انقلاب اسلامی است، بعد تشکیل نظام اسلامی است، بعد تشکیل دولت اسلامی است، بعد تشکیل جامعه‌ی اسلامی است، بعد تشکیل امت اسلامی است؛ این یک زنجیره‌ی مستمری است که به هم مرتبط است."),
    (3, "17597", "بعد از آنکه دولت اسلامی تشکیل شد، مسئولیت و تعهد این دولت اسلامی این است که جامعه‌ی اسلامی را تحقق ببخشد."),
    (3, "17597", "دولت اسلامی، یعنی سازوکارها و نهادسازیهای لازم برای ایجاد آن جامعه‌ی اسلامی؛ اینها چرا، ممکن است کهنه شود."),
    (3, "17597", "ممکن است اقتضائات در دنیا جوری بشود که این سازوکار، این هندسه‌ی نظام، کامل نباشد، مطلوب نباشد، لازم باشد عوض شود؛ هیچ اشکال ندارد."),
    (4, "51048", "امروز جنگهای دنیا جنگهای ترکیبی است. میدانید؛ جنگ سخت و جنگ نرم و جنگ فکری و جنگ فرهنگی و جنگ با سلاحهای گوناگون و جنگ شناختی و امثال اینها با همدیگر مایه‌ی تهاجم به یک ملّت یا یک کشور است."),
    (4, "51048", "یا طرّاحی بازی‌های پیچیده‌ی جنگ ترکیبی."),
    (4, "51048", "بازی‌های جنگ بایستی بتواند همه‌ی این لایه‌ها را با شیوه‌های نو، با شیوه‌های روزآمد، ان‌شاء‌الله تأمین کند."),
    (4, "51048", "هوشمندسازی در آموزشها و در ابزارهای نظامی"),
]


def test_official_quotes_are_recorded_with_page_ids():
    data = _evidence_data()
    by_index = {c["index"]: c for c in data["claims"]}
    for idx, page, needle in NEW_QUOTES:
        quotes = [e["quote"] for e in by_index[idx]["evidence"]]
        assert any(needle in q for q in quotes), (idx, page, needle)
    all_quotes = [e for c in data["claims"] for e in c["evidence"]]
    assert len(all_quotes) == 15
    for entry in all_quotes:
        assert any(pid in entry["url"] for pid in OFFICIAL_PAGES), entry["url"]
        assert "khamenei.ir" in entry["url"]
        assert entry["access_time"] == "2026-12-30"
        assert 0 < entry["confidence"] <= 1
    # هر نقل‌قول شناسهٔ یکتای ev-<ادعا>-<شماره> دارد و در زنجیره هم دیده می‌شود.
    ids = [e.get("id") for e in all_quotes]
    assert len(set(ids)) == 15 and all(ids)
    assert ids[0] == "ev-1-1" and "ev-2-3" in ids and "ev-4-4" in ids
    # صفحهٔ ۲۵۷۹۵ منبع تازهٔ ادعای ۲ است و تنها جایی است که «مردم‌محوری» در آن آمده.
    c2 = by_index[2]["evidence"]
    assert sum("25795" in e["url"] for e in c2) == 1


def test_new_evidence_reaches_snapshot_and_dashboard():
    # موتور تازه (نه fixture مشترک) چون تست رد شاهد ناقص دفتر ادعای ۵ را در fixture عوض می‌کند.
    fresh = de.DoctrineEngine()
    chain = build_evidence_chain(_engine_claims(fresh))
    # منبع خالی ادعای ۵ (بی‌نقل‌قول) هم در فهرست می‌آید؛ نقل‌قول‌های واقعی ۱۵ تاست.
    quotes = [s["quote"] for c in chain["claims"] for s in c["sources"] if s["quote"]]
    assert len(quotes) == 15
    assert any("مردم‌سالاری دینی که ابتکار" in q for q in quotes)
    ids = [s["id"] for c in chain["claims"] for s in c["sources"] if s["quote"]]
    assert len(set(ids)) == 15 and all(i.startswith("ev-") for i in ids)
    assert any("نکته ‌ ی پنجم، مردم ‌ محوری" in q for q in quotes)
    # ادعاهای seed و وضعیت‌ها دست‌نخورده مانده‌اند.
    assert [c["status"] for c in chain["claims"]] == EXPECTED_STATUS
    snap = os.path.join(_ROOT, "worker", "data", "evidence-chain.json")
    with open(snap, encoding="utf-8") as fh:
        raw = fh.read()
    assert "25795" in raw and "51048" in raw
    with open(_DASHBOARD, encoding="utf-8") as fh:
        dash = fh.read()
    assert "مردم‌سالاری دینی که ابتکار" in dash


# ── برگهٔ وضعیت شاهد هر ادعا: شناسهٔ نقل‌قول، شمار صفحهٔ مستقل و نوار وضعیت ──
def test_claim_cards_expose_quote_ids_and_independent_pages():
    fresh = de.DoctrineEngine()
    chain = build_evidence_chain(_engine_claims(fresh))
    claims = chain["claims"]
    assert [c["quotes_count"] for c in claims] == [4, 3, 4, 4, 0]
    assert [c["independent_pages"] for c in claims] == [2, 2, 1, 1, 0]
    assert claims[0]["pages"] == ["17226", "17597"]
    assert claims[1]["pages"] == ["25795", "25993"]
    assert claims[2]["pages"] == ["17597"]
    assert claims[3]["pages"] == ["51048"]
    assert claims[4]["pages"] == []
    # هر منبع شناسهٔ ev-... و کلید صفحه دارد
    for c in claims[:4]:
        for s in c["sources"]:
            assert s["id"].startswith("ev-%d-" % c["index"])
            assert s["page"] in c["pages"]
    summary = chain["summary"]
    assert summary["independent_pages"] == 5
    assert summary["pages"] == ["17226", "17597", "25795", "25993", "51048"]


def test_dashboard_evidence_cards_have_statusbar_and_ids():
    with open(_DASHBOARD, encoding="utf-8") as fh:
        dash = fh.read()
    assert "ev-statusbar" in dash
    assert "صفحهٔ مستقل" in dash
    assert "ev-qid" in dash
    assert "independent_pages" in dash
    # دادهٔ جاسازی‌شده در داشبورد همین شمارنده‌ها را دارد
    m = re.search(r'"independent_pages":\s*5', dash)
    assert m, "شمارندهٔ صفحهٔ مستقل در دادهٔ جاسازی‌شدهٔ داشبورد نیست"
    assert '"quotes_count": 4' in dash or '"quotes_count":4' in dash


def test_dashboard_has_separate_independent_pages_kpi_and_readme_guide():
    with open(_DASHBOARD, encoding="utf-8") as fh:
        dash = fh.read()
    assert "ev-pages-kpi" in dash
    assert "نقل‌قول از" in dash and "صفحهٔ رسمی" in dash
    assert "این عدد شمار سند مستقل نیست" in dash
    readme = open(os.path.join(_ROOT, "README.md"), encoding="utf-8").read()
    assert "افزودن یک ادعای تازه با شاهد رسمی" in readme
    assert "statement_sha256" in readme and "ev-6-1" in readme
