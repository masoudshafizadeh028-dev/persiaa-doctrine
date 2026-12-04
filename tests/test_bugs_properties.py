# -*- coding: utf-8 -*-
"""[بولت ۴] هر باگ تاریخی رفع‌شده → یک تست ویژگی (property test)

هر تست با hypothesis باگِ مشخصی را که روزی رخ داده بود، برای همیشه
«به‌صورت تصادفی اما سیستماتیک» بازتولید و رد می‌کند.
شماره باگ‌ها همان‌های مستند در CHANGELOG.md هستند.
باگ B9 (localStorage در opaque origin) سمت JS است → tests/test_store_js.mjs
"""
import json
import re
import uuid

import hypothesis.strategies as st
from hypothesis import HealthCheck, given, settings

# ────────────────────────── باگ B1: پارس enum با ورودی خراب/فارسی/انگلیسی ──────────────────────────

persian_text = st.text(
    alphabet=st.characters(
        whitelist_categories=("Lu", "Ll", "Lo", "Nd", "Pc"),
        whitelist_characters="آ-ی0-9_- ",
    ),
    max_size=24,
)


@settings(max_examples=200, deadline=None)
@given(value=st.one_of(
    persian_text,
    st.text(max_size=24),
    st.integers(),
    st.floats(allow_nan=True, allow_infinity=True),
    st.none(),
    st.lists(st.text(max_size=4), max_size=3),
))
def test_b1_parse_enums_never_crash(engine_mod, value):
    """parse_threat_level / parse_doctrine_component / parse_implementation_phase
    روی هر ورودی: مقدار enum معتبر یا پیش‌فرض — هرگز exception."""
    for fn in (engine_mod.parse_threat_level,
               engine_mod.parse_doctrine_component,
               engine_mod.parse_implementation_phase):
        result = fn(value)
        assert isinstance(result, engine_mod.Enum)


@settings(max_examples=100, deadline=None)
@given(alias=st.sampled_from(["HIGH", "high", "بالا", "بحرانی", "CRITICAL"]))
def test_b1_known_aliases_resolve(engine_mod, alias):
    """نام‌های مستعار شناخته‌شده باید به مقدار درست نگاشت شوند (باگ اصلی B1)."""
    tl = engine_mod.parse_threat_level(alias)
    assert tl in (engine_mod.ThreatLevel.HIGH, engine_mod.ThreatLevel.CRITICAL)


@settings(max_examples=100, deadline=None)
@given(garbage=st.text(min_size=1, max_size=20).filter(
    lambda s: s.upper() not in {"HIGH", "LOW", "MEDIUM", "CRITICAL",
                                "بالا", "پایین", "متوسط", "بحرانی"}))
def test_b1_garbage_falls_back_to_default(engine_mod, garbage):
    assert engine_mod.parse_threat_level(garbage) == engine_mod.ThreatLevel.MEDIUM


# ────────────────────────── باگ B2: سریال‌سازی خروجی‌ها (TypeError / ارجاع چرخشی) ──────────────────────────

arbitrary_payload = st.dictionaries(
    keys=st.sampled_from(["level", "phase", "positions", "inputs", "action", "option",
                          "doc_id", "search", "topic", "request", "game", "id", "steps",
                          "x", "فارسی"]),
    values=st.one_of(
        st.text(max_size=30), st.integers(),
        st.floats(allow_nan=True, allow_infinity=True),
        st.booleans(), st.none(), st.lists(st.integers(), max_size=4),
        st.dictionaries(keys=st.text(max_size=5), values=st.integers(), max_size=3),
    ),
    max_size=6,
)


@settings(max_examples=120, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(eval_type=st.sampled_from([
    "POLICY", "THREAT", "ECONOMIC", "CIVILIZATION", "FOREIGN_POLICY", "SOCIAL",
    "DECISION", "PATTERN", "EPISTEMIC", "STRATEGIC_ANALYSIS", "HYBRID_WAR", "CLASH",
    "CIVILIZATION_PATH", "COGNITIVE_DEFENSE", "AI_GOVERNANCE", "MINDMAP",
    "TRANSFORM_ROADMAP", "GAP", "MISSION", "INTEL", "NEXUS", "TREE", "DISCOURSE",
    "NLP", "CONTENT", "NARRATIVE", "SKILLCHAIN", "PIPELINE", "ENEMY", "SIMULATE",
    "PLUGINS", "AGENTS", "WARGAME", "THEORY", "EVENTS", "DOSSIER", "SPIDER",
    "ATTRIBUTION", "SCAE", "VICTORY", "DOMAINS", "SYSBUILD", "DESIGN", "ORCHESTRATE",
    "PDFKB", "COMPARE",
]), payload=arbitrary_payload)
def test_b2_all_outputs_are_json_serializable(engine, eval_type, payload):
    """خروجی هر ارزیابی با ورودی دلخواه باید بدون TypeError سریال شود (باگ B2)."""
    result = engine.evaluate_comprehensive(eval_type, payload)
    assert isinstance(result, dict)
    json.dumps(result, ensure_ascii=False)


def test_b2_full_export_serializes(engine):
    """export_as_json و get_strategic_map کامل — بدون خطای سریال‌سازی."""
    json.loads(engine.export_as_json())
    json.dumps(engine.get_strategic_map(), ensure_ascii=False)


# ────────────────────────── باگ B3: positions غیر-dict در CLASH/DOMAINS ──────────────────────────

wrong_positions = st.one_of(
    st.text(max_size=20),
    st.integers(),
    st.floats(allow_nan=True),
    st.none(),
    st.lists(st.integers(), max_size=4),
    st.booleans(),
)


@settings(max_examples=100, deadline=None)
@given(positions=wrong_positions)
def test_b3_clash_positions_wrong_type_never_crashes(engine, positions):
    """CLASH با positions رشته‌ای/عددی/فهرستی → خطای ساخت‌یافته، هرگز کرش (باگ B3)."""
    result = engine.evaluate_comprehensive("CLASH", {"positions": positions})
    assert isinstance(result, dict)


@settings(max_examples=100, deadline=None)
@given(positions=wrong_positions)
def test_b3_domains_positions_wrong_type_never_crashes(engine, positions):
    result = engine.evaluate_comprehensive("DOMAINS", {"positions": positions})
    assert isinstance(result, dict)


@settings(max_examples=60, deadline=None)
@given(positions=st.dictionaries(
    keys=st.text(max_size=6),
    values=st.one_of(st.floats(allow_nan=True, allow_infinity=True), st.text(max_size=8),
                     st.integers(), st.none()),
    max_size=4))
def test_b3_clash_partial_positions_no_crash(engine, positions):
    """حتی positions دیکشنری با مقادیر خراب → کرش ندارد."""
    result = engine.evaluate_comprehensive("CLASH", {"positions": positions})
    assert isinstance(result, dict)


# ────────────────────────── باگ B4: TRANSFORM_ROADMAP فاز غیرعددی ──────────────────────────

@settings(max_examples=150, deadline=None)
@given(phase=st.one_of(st.text(max_size=10), st.integers(),
                       st.floats(allow_nan=True), st.none(), st.booleans(),
                       st.lists(st.integers(), max_size=3)))
def test_b4_roadmap_phase_never_crashes(engine, phase):
    """TRANSFORM_ROADMAP با فاز دلخواه → بدون کرش (باگ B4)."""
    result = engine.evaluate_comprehensive("TRANSFORM_ROADMAP", {"phase": phase})
    assert isinstance(result, dict)


# ────────────────────────── باگ B5: ورگیمینگ — دامنه امتیازها و پایان بازی ──────────────────────────

# گزینه‌های واقعی بازی (منبع: WargameEngine.OWN_OPTIONS)
wargame_options = ["deterrence_show", "strait_drill", "narrative_offensive",
                   "economic_pivot", "resistance_axis", "deescalate"]


@settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(option=st.sampled_from(wargame_options))
def test_b5_wargame_score_bounds_and_log(engine, option):
    """پس از هر نوبت: همه امتیازها ∈ [0,100] و log = 2×turn (باگ B5)."""
    sid = engine.wargame_sessions.new(f"prop-{uuid.uuid4().hex[:10]}")
    for _ in range(3):
        r = engine.wargame_sessions.play(sid, option)
        if "error" in r:
            break
    state = engine.wargame_sessions.state(sid)
    for k, v in state["scores"].items():
        assert 0 <= v <= 100, f"امتیاز {k}={v} خارج از دامنه"
    assert len(state["log"]) == 2 * state["turn"], "log باید ۲ ورودی در هر نوبت باشد"


@settings(max_examples=20, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(options=st.lists(st.sampled_from(wargame_options), min_size=8, max_size=14))
def test_b5_wargame_termination_rule(engine, options):
    """پایان فقط در نوبت≥۶ یا (نوبت≥۴ و میانگین≥۸۷ یا ≤۱۳) — نه زودتر (باگ B5)."""
    sid = engine.wargame_sessions.new(f"term-{uuid.uuid4().hex[:10]}")
    for i, opt in enumerate(options, start=1):
        r = engine.wargame_sessions.play(sid, opt)
        if "error" in r:  # بازی پایان یافته
            break
        state = r
        avg = sum(state["scores"].values()) / 4
        if state["finished"]:
            assert state["turn"] >= 4
            if state["turn"] < 6:
                assert avg >= 87 or avg <= 13
    # پس از پایان، play بیشتر → خطای ساخت‌یافته نه کرش
    state_final = engine.wargame_sessions.state(sid)
    if state_final["finished"]:
        r = engine.wargame_sessions.play(sid, options[0])
        assert "error" in r


# ────────────────────────── باگ B6: اعتبارسنجی پلاگین/مهارت ──────────────────────────

VALID_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")


@settings(max_examples=300, deadline=None)
@given(pid=st.text(min_size=0, max_size=42))
def test_b6_plugin_id_validation(engine_mod, pid):
    """اعتبارسنجی id: دقیقاً مطابق regex یا رد — هرگز کرش؛ سازگار با regex (باگ B6)."""
    err = engine_mod.SkillPluginSystem.validate({"id": pid, "name": "x"})
    if err is None:
        assert VALID_ID_RE.fullmatch(pid.strip()), (
            f"validate پذیرفت اما regex رد می‌کند: {pid!r}")
    elif "شناسه" in err:
        assert not VALID_ID_RE.fullmatch(pid.strip()), (
            f"validate رد کرد اما regex می‌پذیرد: {pid!r}")


@settings(max_examples=100, deadline=None)
@given(pid=st.from_regex(VALID_ID_RE, fullmatch=True))
def test_b6_valid_ids_always_accepted(engine_mod, pid):
    """هر id منطبق بر regex باید پذیرفته شود (کامل بودن، نه فقط صحت)."""
    err = engine_mod.SkillPluginSystem.validate({"id": pid, "name": "نام"})
    assert err is None, f"id معتبر رد شد: {pid!r} → {err}"


def test_b6_native_ids_rejected_without_force(engine, engine_mod):
    """رونویسی مهارت بومی بدون force ممنوع (باگ اصلی B6).
    مسیر عمومی → خطای ساخت‌یافته؛ مسیر داخلی → ValueError (نه بی‌سروصدا رونویسی)."""
    native = sorted(engine.skill_plugins.NATIVE_IDS)
    assert native, "باید مهارت بومی seed شده باشد"
    # ۱) مسیر عمومی API: خطای ساخت‌یافته
    r = engine.evaluate_comprehensive("PLUGINS", {
        "register": {"id": native[0], "name": "بومی‌نما"}})
    assert isinstance(r, dict) and "error" in r and "بومی" in r["error"]
    # ۲) مسیر داخلی: exception صریح
    import pytest as _pytest
    plugin = engine_mod.SkillPlugin(skill_id=native[0], name="بومی‌نما",
                                    category="user", trigger="", objective="تست")
    with _pytest.raises(ValueError):
        engine.skill_plugins.register(plugin, force=False)


# ────────────────────────── باگ B7: SIMULATE ورودی‌های خارج از دامنه ──────────────────────────

sim_keys = ["threat_level", "economic_pressure", "social_cohesion",
            "narrative_strength", "deterrence_posture", "intl_support"]


@settings(max_examples=100, deadline=None)
@given(values=st.lists(st.one_of(
    st.floats(min_value=-50, max_value=150),
    st.floats(allow_nan=True, allow_infinity=True),
    st.integers(min_value=-10, max_value=200),
    st.text(max_size=8),
), min_size=1, max_size=6))
def test_b7_simulate_inputs_never_crash(engine, values):
    """ورودی خارج [0,1] یا غیرعددی → کرش ندارد (باگ B7)."""
    inputs = {k: v for k, v in zip(sim_keys, values)}
    r = engine.evaluate_comprehensive("SIMULATE", {"inputs": inputs})
    assert isinstance(r, dict)


@settings(max_examples=100, deadline=None)
@given(a=st.one_of(st.floats(min_value=-3, max_value=4),
                    st.floats(allow_nan=True, allow_infinity=True)),
       b=st.one_of(st.floats(min_value=-3, max_value=4),
                    st.floats(allow_nan=True, allow_infinity=True)),
       c=st.one_of(st.floats(min_value=-3, max_value=4),
                    st.floats(allow_nan=True, allow_infinity=True)))
def test_b7_simulate_numeric_outputs_in_range(engine, a, b, c):
    """ورودی عددی خارج دامنه — خروجی‌های عددی باید در [0,1] بمانند (clamp)."""
    r = engine.evaluate_comprehensive("SIMULATE", {"inputs": {
        "threat_level": a, "social_cohesion": b, "narrative_strength": c}})
    assert isinstance(r, dict)
    for key in ("threat_level", "social_cohesion", "narrative_strength"):
        if key in r and isinstance(r[key], (int, float)):
            assert 0 <= r[key] <= 1, f"{key}={r[key]} clamp نشده"


# ────────────────────────── باگ B8: درون‌ریزی مهارت تکراری ──────────────────────────

def test_b8_duplicate_register_no_duplicate_entries(engine):
    """ثبت مجدد id موجود → جایگزینی، نه ایجاد رکورد تکراری
    (سمت موتورِ باگ درون‌ریزی JS: تکراری‌ها باید رد شوند)."""
    pid = "dup-test-skill"
    r1 = engine.evaluate_comprehensive("PLUGINS", {
        "register": {"id": pid, "name": "نسخه ۱"}})
    assert "error" not in r1, r1.get("error")
    before = len(engine.skill_plugins.all())
    r2 = engine.evaluate_comprehensive("PLUGINS", {
        "register": {"id": pid, "name": "نسخه ۲"}})
    assert "error" not in r2
    after = len(engine.skill_plugins.all())
    assert before == after, "ثبت مجدد رکورد تکراری ساخت"
    names = [p.name for p in engine.skill_plugins.all() if p.skill_id == pid]
    assert names == ["نسخه ۲"], "رونویسی انجام نشد"


def test_b8_register_then_unregister(engine):
    pid = "tmp-cleanup-skill"
    r = engine.evaluate_comprehensive("PLUGINS", {
        "register": {"id": pid, "name": "موقت"}})
    assert "error" not in r
    ok = engine.skill_plugins.unregister(pid)
    assert ok is True
    assert engine.skill_plugins.unregister(pid) is False  # دوباره → False نه کرش


# ────────────────────────── باگ B9: store در opaque origin (سمت JS) ──────────────────────────

def test_b9_store_js_test_exists():
    import os
    path = os.path.join(os.path.dirname(__file__), "test_store_js.mjs")
    assert os.path.exists(path), "تست JS مربوط به باگ B9 باید موجود باشد"
