# -*- coding: utf-8 -*-
"""[بولت ۵] ناوردایی‌های ضمنی — اثبات یا نمونه نقض

هر ناوردایی که در کد «ضمنی» فرض شده بود، اینجا صریح تست می‌شود.
اگر کسی روزی یکی را بشکند، این فایل همان «counterexample» را نشان می‌دهد.
"""
import json
import os

import hypothesis.strategies as st
from hypothesis import HealthCheck, given, settings

import pytest

_DISPATCH_STUB = []  # در fixture پر می‌شود — see conftest-less trick below


def _load_dispatch():
    import importlib.util
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    spec = importlib.util.spec_from_file_location(
        "doctrine_engine_for_dispatch", os.path.join(root, "doctrine_engine.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return sorted(mod.DoctrineEngine._EVALUATION_DISPATCH.keys())


_DISPATCH_STUB.extend(_load_dispatch())
# ────────────────────────── I1: جدول ارسال ↔ متدهای واقعی ──────────────────────────

def test_i1_dispatch_targets_all_exist(engine):
    """هر مقدار _EVALUATION_DISPATCH باید متد واقعی روی DoctrineEngine باشد.
    (اثبات ساختاری — پیمایش کامل، نه نمونه‌ای)"""
    for eval_type, method_name in engine._EVALUATION_DISPATCH.items():
        assert hasattr(engine, method_name), (
            f"{eval_type} → {method_name} وجود ندارد (counterexample!)")
        assert callable(getattr(engine, method_name))


def test_i2_dispatch_matches_app_spec(engine):
    """I2: فهرست APP_SPEC.supported_evaluation_types ≡ کلیدهای جدول ارسال."""
    spec_types = engine.evaluate_comprehensive("APP_SPEC", {}).get(
        "supported_evaluation_types")
    assert set(spec_types) == set(engine._EVALUATION_DISPATCH.keys()), (
        f"تفاضل: {set(spec_types) ^ set(engine._EVALUATION_DISPATCH.keys())}")
    assert len(spec_types) == len(set(spec_types)), "عنصر تکراری در فهرست"


def test_i3_selftest_full_pass(engine):
    """I3: selftest باید همیشه ۱۰۰٪ باشد — درگاه CI."""
    st = engine.selftest()
    assert st["passed"] == st["total"], (
        f"selftest {st['passed']}/{st['total']}: "
        f"{[k for k, v in st['results'].items() if v != 'pass']}")


# ────────────────────────── I4: نوع ناشناخته → خطای ساخت‌یافته ──────────────────────────

@settings(max_examples=200, deadline=None)
@given(unknown=st.text(min_size=1, max_size=20).filter(
    lambda s: not s.startswith("PLUGIN:")))
def test_i4_unknown_type_structured_error(engine, unknown):
    """هر نوع ناشناخته → dict با error و فهرست انواع مجاز — هرگز کرش."""
    if unknown in engine._EVALUATION_DISPATCH:  # فرض آزمون را رعایت کن
        return
    r = engine.evaluate_comprehensive(unknown, {})
    assert "error" in r
    assert "supported" in r
    assert "POLICY" in r["supported"]


@settings(max_examples=100, deadline=None)
@given(suffix=st.text(min_size=0, max_size=30))
def test_i5_plugin_prefix_any_suffix_safe(engine, suffix):
    """I5: PLUGIN:<هر چیزی> → یا اجرا یا «یافت نشد» — هرگز کرش."""
    r = engine.evaluate_comprehensive(f"PLUGIN:{suffix}", {})
    assert isinstance(r, dict)
    if "error" in r:
        assert "مهارت" in r["error"] or "شناسه" in r["error"]


def test_i6_non_dict_payload_coerced(engine):
    """I6: payload غیر-dict (رشته/عدد/None/لیست) → در dict بسته می‌شود، کرش نمی‌کند."""
    for payload in ("متن", 42, 3.14, None, [1, 2], ("a",)):
        r = engine.evaluate_comprehensive("POLICY", payload)
        assert isinstance(r, dict)


# ────────────────────────── I7: صحت داده seed ──────────────────────────

def test_i7_seed_data_integrity(engine):
    """I7: داده JSON بارگذاری‌شده کامل است: ۱۵ سند، درخت ۱۵۶ گره، گفتمان ۴۰ گره."""
    assert len(engine.document_database.documents) == 15
    assert len(engine.doctrine_tree._index) == 156
    assert len(engine.discourse_graph.graph["nodes"]) == 40
    # هر سند مفهوم و لایه دارد
    for d in engine.document_database.get_all_documents():
        assert d.themes, f"{d.id} بدون theme"
        assert d.concepts, f"{d.id} بدون concept"
        assert d.strategic_weight > 0, f"{d.id} وزن راهبردی صفر"


def test_i7_seed_file_next_to_engine():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    assert os.path.exists(os.path.join(root, "doctrine_data.json")), (
        "doctrine_data.json کنار موتور لازم است — بدون آن موتور بالا نمی‌آید")


# ────────────────────────── I8: شباهت جاکارد همیشه در [0,1] ──────────────────────────

doc_ids = [f"doc-{i:03d}" for i in range(1, 16)]


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(a=st.sampled_from(doc_ids), b=st.sampled_from(doc_ids))
def test_i8_jaccard_in_unit_range(engine, a, b):
    """I8: مشابهت جاکارد هر جفت سند ∈ [0,1] — باگ خام رایج: تقسیم بر صفر یا >۱."""
    r = engine.evaluate_comprehensive("COMPARE", {"doc_a": a, "doc_b": b})
    assert "error" not in r or a == b, f"جفت معتبر خطا داد: {a},{b} → {r.get('error')}"
    if "similarity" in r:
        v = r["similarity"]
        if isinstance(v, (int, float)):
            assert 0.0 <= v <= 1.0, f"jaccard خارج از دامنه: {v}"
        elif isinstance(v, dict):
            for k, x in v.items():
                if isinstance(x, (int, float)):
                    assert 0.0 <= x <= 1.0, f"jaccard[{k}]={x} خارج از دامنه"


# ────────────────────────── I9: فاز پرت (fuzz نهایی) ──────────────────────────

fuzz_payload = st.dictionaries(
    keys=st.text(min_size=1, max_size=12),
    values=st.recursive(
        st.one_of(st.none(), st.booleans(), st.integers(-100, 100),
                  st.text(max_size=20)),
        lambda children: st.one_of(
            st.lists(children, max_size=3),
            st.dictionaries(keys=st.text(max_size=6), values=children, max_size=3),
        ),
        max_leaves=6,
    ),
    max_size=5,
)


@settings(max_examples=250, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(eval_type=st.sampled_from(list(sorted(_DISPATCH_STUB))), payload=fuzz_payload)
def test_i9_fuzz_never_crashes(engine, eval_type, payload):
    """I9 (فازی): هر نوع ارزیابی × payload بازگشتی دلخواه → dict، بدون exception.
    این «اثبات تجربی» robustness ورودی کل API عمومی است."""
    r = engine.evaluate_comprehensive(eval_type, payload)
    assert isinstance(r, dict)




@pytest.mark.parametrize("eval_type", _DISPATCH_STUB)
def test_i10_every_type_smoke(engine, eval_type):
    """I10: پارامتری کامل — هر نوع dispatch با payload خالی: dict بدون exception."""
    r = engine.evaluate_comprehensive(eval_type, {})
    assert isinstance(r, dict)
