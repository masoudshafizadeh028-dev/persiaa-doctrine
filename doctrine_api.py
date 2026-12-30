#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║   سرویس API موتور دکترین - Doctrine Engine API Service                       ║
║   نسخه: 2.0.0 (مکمل doctrine_engine.py)                          ║
║   تاریخ: ۱۴۰۵/۰۶/۰۹                                                         ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝

اجرای سرویس:
    python doctrine_api.py                          # بک‌اند خودکار (FastAPI یا stdlib)
    python doctrine_api.py --port 8000              # تغییر پورت
    python doctrine_api.py --backend stdlib         # سرور بدون وابستگی (همیشه کار می‌کند)
    python doctrine_api.py --backend fastapi        # نیازمند: pip install fastapi uvicorn

نمونه فراخوانی:
    curl http://localhost:8000/api/system
    curl http://localhost:8000/api/documents
    curl http://localhost:8000/api/documents/doc-001
    curl "http://localhost:8000/api/search?q=تمدن"
    curl "http://localhost:8000/api/mindmap?certainty=F"
    curl -X POST http://localhost:8000/api/evaluate \
         -H "Content-Type: application/json" \
         -d '{"evaluation_type": "HYBRID_WAR", "data": {"intensities": {"SOFT": 0.9}}}'
    curl http://localhost:8000/api/status/task-00001

نکته: این فایل کنار khamenei_doctrine_engine_v3.py قرار بگیرد.
"""

import argparse
import hmac
import importlib.util
import json
import os
import re
import threading
import time
from collections import deque
from datetime import datetime
from typing import Any, Dict, List, Optional, Callable
from urllib.parse import urlparse, parse_qs

from doctrine_webhooks import (
    DEFAULT_TIMEOUT_SECONDS, SIGNATURE_HEADER, WebhookDeliveryError,
    send_analysis_webhook, verify_signature,
)
from doctrine_evidence import build_evidence_chain

# ═══════════════════════════════════════════════════════════════════════════════
# بارگذاری موتور دکترین (نسخه ۳)
# ═══════════════════════════════════════════════════════════════════════════════

_HERE = os.path.dirname(os.path.abspath(__file__))


def _load_engine_module():
    """بارگذاری ماژول موتور - اول import معمولی، بعد بارگذاری با مسیر فایل"""
    
    try:
        from doctrine_engine import DoctrineEngine  # type: ignore
        import doctrine_engine as m  # type: ignore
        return m, DoctrineEngine
    except ImportError:
        path = os.path.join(_HERE, "doctrine_engine.py")
        if not os.path.exists(path):
            raise FileNotFoundError(
                "فایل doctrine_engine.py کنار doctrine_api.py قرار بگیرد"
            )
        spec = importlib.util.spec_from_file_location("doctrine_engine", path)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m, m.DoctrineEngine


_ENGINE_MODULE, DoctrineEngine = _load_engine_module()

# نمونه واحد موتور (singleton) + قفل امنیت رشته‌ای
ENGINE = DoctrineEngine()
_ENGINE_LOCK = threading.Lock()
INBOUND_WEBHOOK_PATH = "/api/webhooks/inbound"
MAX_WEBHOOK_BODY_BYTES = 128_000
MAX_WEBHOOK_TEXT_CHARS = 12_000
MAX_BODY_BYTES = 256_000
API_KEY_ENV = "PERSHIAA_API_KEY"
ALLOWED_ORIGINS_ENV = "PERSHIAA_ALLOWED_ORIGINS"
DEFAULT_ALLOWED_ORIGINS = ("http://127.0.0.1:8000", "http://localhost:8000")
RATE_LIMIT_REQUESTS = 30
RATE_LIMIT_WINDOW_SECONDS = 60
_rate_lock = threading.Lock()
_rate_hits: Dict[str, deque] = {}


def allowed_origins() -> List[str]:
    """فهرست مجاز CORS از محیط؛ پیش‌فرض فقط لوکال‌هاست."""
    raw = os.environ.get(ALLOWED_ORIGINS_ENV, "")
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or list(DEFAULT_ALLOWED_ORIGINS)


# مسیرهای GET صرفاً خواندنی که بدون کلید آزادند. هر GET دیگری زیر /api/
# (اجرای مهارت، pipeline، orchestrate، selftest، export و مانندشان) ارزیابی
# اجرا می‌کند یا حالت را تغییر می‌دهد، پس مثل نوشتن کلید می‌خواهد؛ مسیر تازه
# هم به‌صورت پیش‌فرض محافظت‌شده است تا معافیت کلی GET دوباره حفره نسازد.
PUBLIC_GET_PATHS = frozenset({
    "/", "/api/system", "/api/documents", "/api/search",
    "/api/skills", "/api/plugins", "/api/patterns", "/api/roadmap",
    "/api/evidence-chain",
})
PUBLIC_GET_PREFIXES = ("/api/documents/", "/api/patterns/", "/api/status/")


def _is_public_get(path: str) -> bool:
    return path in PUBLIC_GET_PATHS or path.startswith(PUBLIC_GET_PREFIXES)


def _needs_rate_limit(method: str, path: str) -> bool:
    """نوشتن و GET اجرایی سقف نرخ دارند؛ GET خواندنی و OPTIONS ندارند."""
    if method.upper() == "OPTIONS":
        return False
    if method.upper() in ("GET", "HEAD") and _is_public_get(path):
        return False
    return True


def authorize_write(method: str, path: str, headers) -> Optional[tuple]:
    """نگهبان مشترک هر دو بک‌اند: GET خواندنی آزاد، وب‌هوک با HMAC خودش،
    بقیه (نوشتن و GET اجرایی) با کلید.

    خروجی None یعنی مجاز؛ وگرنه (بدنهٔ خطا، کد وضعیت). اگر کلید در محیط
    تنظیم نشده باشد fail-closed است (۵۰۳)، درست مثل وب‌هوک.
    """
    if method.upper() == "OPTIONS":
        return None
    if method.upper() in ("GET", "HEAD") and _is_public_get(path):
        return None
    if path == INBOUND_WEBHOOK_PATH:
        return None
    expected = os.environ.get(API_KEY_ENV, "")
    if not expected:
        return {"error": f"نوشتن فعال نیست؛ {API_KEY_ENV} تنظیم نشده است."}, 503
    supplied = ""
    for key, value in dict(headers).items():
        if key.lower() == "x-api-key":
            supplied = value or ""
            break
    if not supplied or not hmac.compare_digest(supplied, expected):
        return {"error": "کلید API معتبر نیست."}, 401
    return None


def check_rate_limit(client_ip: str) -> bool:
    """محدودیت نرخ سادهٔ per-IP برای نوشتن‌ها؛ True یعنی مجاز."""
    now = time.monotonic()
    with _rate_lock:
        hits = _rate_hits.setdefault(client_ip or "unknown", deque())
        while hits and now - hits[0] > RATE_LIMIT_WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= RATE_LIMIT_REQUESTS:
            return False
        hits.append(now)
        return True


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ═══════════════════════════════════════════════════════════════════════════════
# HANDLERS - منطق مشترک بین هر دو بک‌اند
# هر هندلر: (path_params, query_params, body) → dict
# ═══════════════════════════════════════════════════════════════════════════════

def h_system(p, q, b) -> Dict[str, Any]:
    info = ENGINE.get_system_info()
    info["api_time"] = _now()
    info["api_service"] = "doctrine_api.py v1.0.0"
    return info


def h_documents(p, q, b) -> Dict[str, Any]:
    docs = ENGINE.document_database.get_all_documents()
    return {
        "count": len(docs),
        "documents": [
            {
                "id": d.id,
                "title": d.title,
                "category": d.category.value,
                "themes": d.themes,
                "strategic_weight": d.strategic_weight,
                "summary": d.summary,
                # [V6.3] فرادادهٔ منبع — شاهد، نه حقیقت؛ تأییدشده نیست
                "date_shamsi": d.date_shamsi,
                "source_url": d.source_url,
                "archive_cid": d.archive_cid,
                "provenance": d.provenance,
            }
            for d in docs
        ]
    }


def h_document(p, q, b) -> Dict[str, Any]:
    result = ENGINE.evaluate_comprehensive("DOCUMENT", {"doc_id": p["doc_id"]})
    if "error" in result:
        return result
    return result


def h_search(p, q, b) -> Dict[str, Any]:
    query = q.get("q", [""])[0].strip()
    if not query:
        return {"error": "پارامتر q الزامی است", "example": "/api/search?q=تمدن"}
    docs = ENGINE.document_database.search_documents(query)
    return {
        "query": query,
        "count": len(docs),
        "results": [
            {"id": d.id, "title": d.title, "category": d.category.value,
             "strategic_weight": d.strategic_weight, "summary": d.summary}
            for d in docs
        ]
    }


def h_document_links(p, q, b) -> Dict[str, Any]:
    network = ENGINE.document_database.get_connection_network()
    framework = ENGINE.document_database.analysis_framework
    return {
        "network": network,
        "strategic_connections": framework.get("strategic_connections", []),
        "graph_schema": ENGINE.app_spec.GRAPH_SCHEMA
    }


def h_strategic_map(p, q, b) -> Dict[str, Any]:
    return ENGINE.get_strategic_map()


def h_patterns(p, q, b) -> Dict[str, Any]:
    patterns = ENGINE.document_database.get_all_patterns()
    return {"count": len(patterns), "patterns": patterns}


def h_pattern(p, q, b) -> Dict[str, Any]:
    return ENGINE.evaluate_comprehensive("PATTERN", {"pattern_id": p["pattern_id"]})


def h_roadmap(p, q, b) -> Dict[str, Any]:
    phase = q.get("phase", [None])[0]
    return ENGINE.evaluate_roadmap({"phase": phase} if phase else {})


def h_mindmap(p, q, b) -> Dict[str, Any]:
    payload: Dict[str, Any] = {}
    if q.get("certainty"):
        payload["certainty"] = q["certainty"][0]
    if q.get("category"):
        payload["category"] = q["category"][0]
    result = ENGINE.evaluate_comprehensive("MINDMAP", payload)
    # فیلتر دسته در صورت درخواست
    if "nodes" in result and q.get("category"):
        cat = q["category"][0]
        result["nodes"] = [n for n in result["nodes"] if n.get("category") == cat]
    return result


def h_transform_roadmap(p, q, b) -> Dict[str, Any]:
    payload: Dict[str, Any] = {}
    if q.get("phase"):
        ph = q["phase"][0]
        try:
            payload["phase"] = int(ph)
        except (ValueError, TypeError):
            return {"error": "phase باید عدد ۱ تا ۵ باشد", "received": str(ph)[:50]}
    if q.get("completed"):
        payload["completed_phases"] = [int(x) for x in q["completed"][0].split(",") if x.strip().isdigit()]
    return ENGINE.evaluate_comprehensive("TRANSFORM_ROADMAP", payload)


def h_skills(p, q, b) -> Dict[str, Any]:
    status = q.get("status", [None])[0]
    if status:
        st = _ENGINE_MODULE._enum_lookup(_ENGINE_MODULE.SkillStatus, status)
        if st:
            skills = ENGINE.skill_registry.list_by_status(st)
            return {"filter": st.value, "count": len(skills),
                    "skills": [s.to_dict() for s in skills]}
    return ENGINE.skill_registry.to_dict()


def h_skill(p, q, b) -> Dict[str, Any]:
    return ENGINE.evaluate_comprehensive("SKILL", {"skill_id": p["skill_id"]})


def h_gaps(p, q, b) -> Dict[str, Any]:
    return ENGINE.evaluate_comprehensive("GAP", {})


def h_epistemic(p, q, b) -> Dict[str, Any]:
    flt = q.get("filter", [None])[0]
    return ENGINE.evaluate_comprehensive("EPISTEMIC", {"filter": flt} if flt else {})


def h_evidence_chain(p, q, b) -> Dict[str, Any]:
    """GET /api/evidence-chain → زنجیرهٔ شواهد تا اقدام از ادعاهای واقعی موتور"""
    with _ENGINE_LOCK:
        claims = [c.to_dict() for c in ENGINE.epistemic_engine.claims]
        profile = ENGINE.epistemic_engine.epistemic_profile()
    chain = build_evidence_chain(claims, generated=_now())
    chain["engine_profile"] = {
        "total_claims": profile["total_claims"],
        "certainty_distribution": profile["distribution"],
        "average_certainty_weight": profile["average_certainty_weight"],
    }
    return chain


def h_clash(p, q, b) -> Dict[str, Any]:
    return ENGINE.evaluate_comprehensive("CLASH", {})


def h_app_spec(p, q, b) -> Dict[str, Any]:
    return ENGINE.evaluate_comprehensive("APP_SPEC", {})


def h_export(p, q, b) -> Dict[str, Any]:
    return json.loads(ENGINE.export_as_json())


# ─── هندلرهای POST ───

def h_evaluate(p, q, b) -> Dict[str, Any]:
    """POST /api/evaluate → اجرای ناهمگام هر نوع ارزیابی → task_id"""
    
    b = b or {}
    eval_type = b.get("evaluation_type", "")
    data = b.get("data", {})
    
    if not eval_type:
        return {"error": "evaluation_type الزامی است",
                "supported": ENGINE.evaluate_comprehensive("APP_SPEC", {}).get("supported_evaluation_types")}
    
    task = ENGINE.task_manager.submit("evaluate", {"evaluation_type": eval_type, "data": data})
    ENGINE.task_manager.start(task.task_id)
    
    def _run():
        with _ENGINE_LOCK:
            try:
                result = ENGINE.evaluate_comprehensive(eval_type, data)
                ENGINE.task_manager.finish(task.task_id, result)
            except Exception as exc:
                ENGINE.task_manager.fail(task.task_id, str(exc))
    
    threading.Thread(target=_run, daemon=True).start()
    
    return {"task_id": task.task_id, "status": "running",
            "poll": f"/api/status/{task.task_id}"}


def h_investigate(p, q, b) -> Dict[str, Any]:
    """POST /api/investigate → مأموریت اطلاعاتی (الگوی PerShiaA-OSINT)"""
    
    b = b or {}
    target = b.get("target", "")
    if not target:
        return {"error": "target الزامی است"}
    
    task = ENGINE.task_manager.submit("investigate", {"target": target,
                                                      "target_type": b.get("target_type", "auto")})
    ENGINE.task_manager.start(task.task_id)
    
    def _run():
        with _ENGINE_LOCK:
            try:
                result = ENGINE.evaluate_comprehensive("INTEL", {
                    "goal": f"تحلیل اطلاعاتی هدف: {target}",
                    "modules": b.get("modules"),
                    "authorization": b.get("authorization", "public-authorized")
                })
                ENGINE.task_manager.finish(task.task_id, result)
            except Exception as exc:
                ENGINE.task_manager.fail(task.task_id, str(exc))
    
    threading.Thread(target=_run, daemon=True).start()
    
    return {"task_id": task.task_id, "status": "running",
            "poll": f"/api/status/{task.task_id}"}


def h_mission(p, q, b) -> Dict[str, Any]:
    """POST /api/mission → قرارداد مأموریت + ثبت در صف تأیید"""
    
    b = b or {}
    if not b.get("goal"):
        return {"error": "goal الزامی است"}
    with _ENGINE_LOCK:
        return ENGINE.evaluate_comprehensive("MISSION", b)


def h_status(p, q, b) -> Dict[str, Any]:
    """GET /api/status/{task_id}"""
    
    result = ENGINE.task_manager.poll(p["task_id"])
    if result is None:
        return {"error": f"وظیفه {p['task_id']} یافت نشد"}
    return result



# ─── هندلرهای V4 ───

def h_tree(p, q, b) -> Dict[str, Any]:
    payload = {}
    if q.get("node_id"):
        payload["node_id"] = q["node_id"][0]
    if q.get("search"):
        payload["search"] = q["search"][0]
    return ENGINE.evaluate_comprehensive("TREE", payload)


def h_discourse(p, q, b) -> Dict[str, Any]:
    payload = {}
    if q.get("node_id"):
        payload["node_id"] = q["node_id"][0]
    return ENGINE.evaluate_comprehensive("DISCOURSE", payload)


def h_domains(p, q, b) -> Dict[str, Any]:
    return ENGINE.evaluate_comprehensive("DOMAINS", {})


def h_sysbuild(p, q, b) -> Dict[str, Any]:
    payload = {}
    if q.get("step"):
        st = q["step"][0]
        try:
            payload["step"] = int(st)
        except (ValueError, TypeError):
            return {"error": "step باید عدد ۱ تا ۶ باشد", "received": str(st)[:50]}
    if q.get("completed"):
        payload["completed"] = [int(x) for x in q["completed"][0].split(",") if x.strip().isdigit()]
    return ENGINE.evaluate_comprehensive("SYSBUILD", payload)


def h_spider(p, q, b) -> Dict[str, Any]:
    return ENGINE.evaluate_comprehensive("SPIDER", {})


def h_victory(p, q, b) -> Dict[str, Any]:
    return ENGINE.evaluate_comprehensive("VICTORY", {})


def h_scae(p, q, b) -> Dict[str, Any]:
    return ENGINE.evaluate_comprehensive("SCAE", {"topic": q.get("topic", [""])[0]} or {})


def h_design(p, q, b) -> Dict[str, Any]:
    return ENGINE.evaluate_comprehensive("DESIGN", {})


def h_nexus(p, q, b) -> Dict[str, Any]:
    return ENGINE.evaluate_comprehensive("NEXUS", {})


# ─── هندلرهای V5 ───

def h_studio_content(p, q, b) -> Dict[str, Any]:
    """POST /api/content - تولید بسته محتوایی"""
    b = b or {}
    if not b.get("doc_id"):
        return {"error": "doc_id الزامی است",
                "formats": [f.value for f in _ENGINE_MODULE.ContentFormat]}
    payload = {"doc_id": b["doc_id"], "format": b.get("format", "ARTICLE"),
               "audience": b.get("audience"), "tone": b.get("tone")}
    return ENGINE.evaluate_comprehensive("CONTENT", payload)


def h_nlp(p, q, b) -> Dict[str, Any]:
    payload = {}
    if q.get("doc_id"):
        payload["doc_id"] = q["doc_id"][0]
    return ENGINE.evaluate_comprehensive("NLP", payload)


def h_narrative(p, q, b) -> Dict[str, Any]:
    doc_id = q.get("doc_id", [None])[0]
    if not doc_id:
        return {"error": "doc_id الزامی است"}
    return ENGINE.evaluate_comprehensive("NARRATIVE", {"doc_id": doc_id})


def h_skillchain(p, q, b) -> Dict[str, Any]:
    payload = {}
    if q.get("step"):
        st = q["step"][0]
        try:
            payload["step"] = int(st)
        except (ValueError, TypeError):
            return {"error": "step باید عدد ۱ تا ۱۰ باشد", "received": str(st)[:50]}
    if q.get("mission"):
        payload["mission"] = q["mission"][0]
    return ENGINE.evaluate_comprehensive("SKILLCHAIN", payload)


def h_pipeline(p, q, b) -> Dict[str, Any]:
    topic = q.get("topic", [""])[0]
    if not topic:
        return {"error": "topic الزامی است"}
    return ENGINE.evaluate_comprehensive("PIPELINE", {"topic": topic, "depth": q.get("depth", ["PROFESSIONAL"])[0]})


def h_enemy(p, q, b) -> Dict[str, Any]:
    return ENGINE.evaluate_comprehensive("ENEMY", {})


def h_orchestrate(p, q, b) -> Dict[str, Any]:
    request = q.get("request", [""])[0]
    if not request:
        return {"error": "request الزامی است"}
    return ENGINE.evaluate_comprehensive("ORCHESTRATE", {"request": request})


def h_pdfkb(p, q, b) -> Dict[str, Any]:
    payload = {}
    if q.get("search"):
        payload["search"] = q["search"][0]
    if q.get("section"):
        payload["section"] = q["section"][0]
    return ENGINE.evaluate_comprehensive("PDFKB", payload)


def h_simulate(p, q, b) -> Dict[str, Any]:
    b = b or {}
    inputs = b.get("inputs", b)
    return ENGINE.evaluate_comprehensive("SIMULATE", {"inputs": inputs})


def h_compare(p, q, b) -> Dict[str, Any]:
    a = q.get("a", [None])[0]
    c = q.get("b", [None])[0]
    if not a or not c:
        return {"error": "پارامترهای a و b الزامی‌اند", "example": "/api/compare?a=doc-001&b=doc-012"}
    return ENGINE.evaluate_comprehensive("COMPARE", {"doc_a": a, "doc_b": c})


def h_selftest(p, q, b) -> Dict[str, Any]:
    return ENGINE.selftest()


# ─── هندلرهای V6 ───

def h_plugins(p, q, b) -> Dict[str, Any]:
    b = b or {}
    if b.get("register"):
        return ENGINE.evaluate_comprehensive("PLUGINS", {"register": b["register"]})
    if b.get("unregister"):
        return ENGINE.evaluate_comprehensive("PLUGINS", {"unregister": b["unregister"]})
    return ENGINE.evaluate_comprehensive("PLUGINS", {})


def h_plugin_run(p, q, b) -> Dict[str, Any]:
    sid = p.get("skill_id", "")
    return ENGINE.evaluate_comprehensive(f"PLUGIN:{sid}", {"context": (b or {}).get("context", b or {})})


def h_agents(p, q, b) -> Dict[str, Any]:
    b = b or {}
    if b.get("request"):
        return ENGINE.evaluate_comprehensive("AGENTS", {"request": b["request"]})
    return ENGINE.evaluate_comprehensive("AGENTS", {})


def h_wargame(p, q, b) -> Dict[str, Any]:
    b = b or {}
    action = b.get("action", q.get("action", ["state"])[0])
    option = b.get("option", q.get("option", [None])[0])
    game = b.get("game", q.get("game", [None])[0]) or q.get("name", [None])[0]
    payload = {"action": action, "option": option}
    if game:
        payload["game"] = game
        payload["name"] = game
    return ENGINE.evaluate_comprehensive("WARGAME", payload)


def h_dossier(p, q, b) -> Dict[str, Any]:
    b = b or {}
    if not b.get("request"):
        return {"error": "request الزامی است",
                "example": {"request": "تحلیل تهدید و تولید پادکست", "doc_id": "doc-015"}}
    return ENGINE.evaluate_comprehensive("DOSSIER", {
        "request": b["request"], "doc_id": b.get("doc_id"), "game_id": b.get("game_id")})


def h_plugins_import(p, q, b) -> Dict[str, Any]:
    b = b or {}
    items = b.get("skills")
    if not isinstance(items, list):
        return {"error": "skills باید فهرست باشد",
                "example": {"skills": [{"id": "x", "name": "مهارت", "trigger": "...", "objective": "..."}]}}
    imported, skipped = [], []
    for item in items[:50]:
        if not isinstance(item, dict):
            skipped.append({"item": str(item)[:40], "reason": "not-object"}); continue
        r = ENGINE.evaluate_comprehensive("PLUGINS", {"register": item})
        if "registered" in r:
            imported.append(item.get("id"))
        else:
            skipped.append({"id": item.get("id"), "reason": r.get("error", "")[:80]})
    return {"evaluation_type": "PLUGINS", "imported": imported, "skipped": skipped,
            "total": len(ENGINE.skill_plugins.all())}


def h_theory(p, q, b) -> Dict[str, Any]:
    return ENGINE.evaluate_comprehensive("THEORY", {})


def h_webhook_inbound(p, q, b) -> Dict[str, Any]:
    """تحلیل متن/رویداد ورودی وب‌هوک با ارزیابی INTEL موجود در موتور."""
    if not isinstance(b, dict):
        return {"error": "بدنهٔ وب‌هوک باید یک شیء JSON باشد."}
    event = b.get("event")
    event_data = event if isinstance(event, dict) else {}
    text = event_data.get("text", b.get("text"))
    if not isinstance(text, str) or not text.strip():
        return {"error": "فیلد text الزامی است؛ آن را در ریشه یا داخل event بفرستید."}
    text = text.strip()
    if len(text) > MAX_WEBHOOK_TEXT_CHARS:
        return {"error": f"متن وب‌هوک نباید از {MAX_WEBHOOK_TEXT_CHARS} نویسه بیشتر باشد."}

    modules = b.get("modules")
    if modules is not None and (
        not isinstance(modules, list) or len(modules) > 20
        or any(not isinstance(item, str) for item in modules)
    ):
        return {"error": "modules باید فهرستی حداکثر ۲۰تایی از رشته‌ها باشد."}

    event_type = event_data.get("type") or b.get("event_type")
    if isinstance(event, str):
        event_type = event_type or event
    source_event = {"id": event_data.get("id", b.get("event_id")), "type": event_type}
    source_event = {key: value for key, value in source_event.items() if value is not None}

    intel_input: Dict[str, Any] = {
        "goal": text,
        "audience": b.get("audience", "تصمیم‌گیرنده"),
        "sensitivity": "public",
        "authorization": "public-authorized",
    }
    if modules is not None:
        intel_input["modules"] = modules
    with _ENGINE_LOCK:
        result = ENGINE.evaluate_comprehensive("INTEL", intel_input)
    return {"source_event": source_event, "analysis": _ENGINE_MODULE.serialize(result)}

# ═══════════════════════════════════════════════════════════════════════════════
# ROUTE TABLE - جدول مسیرها (منبع واحد حقیقت برای هر دو بک‌اند)
# ═══════════════════════════════════════════════════════════════════════════════

ROUTES: List[Dict[str, Any]] = [
    # ── اسناد و تحلیل (منبع: complete_strategic_data.json) ──
    {"method": "GET",  "path": "/api/system",                 "handler": h_system,             "summary": "اطلاعات سیستم و زیرسیستم‌ها"},
    {"method": "GET",  "path": "/api/documents",              "handler": h_documents,          "summary": "فهرست همه اسناد"},
    {"method": "GET",  "path": "/api/documents/{doc_id}",     "handler": h_document,           "summary": "جزئیات یک سند"},
    {"method": "GET",  "path": "/api/search",                 "handler": h_search,             "summary": "جستجوی پیشرفته (?q=)"},
    {"method": "GET",  "path": "/api/networks/document-links","handler": h_document_links,     "summary": "شبکه ارتباطی اسناد"},
    {"method": "GET",  "path": "/api/analysis/strategic-map", "handler": h_strategic_map,      "summary": "نقشه راهبردی کامل"},
    {"method": "GET",  "path": "/api/patterns",               "handler": h_patterns,           "summary": "الگوهای راهبردی"},
    {"method": "GET",  "path": "/api/patterns/{pattern_id}",  "handler": h_pattern,            "summary": "جزئیات یک الگو"},
    {"method": "GET",  "path": "/api/roadmap",                "handler": h_roadmap,            "summary": "نقشه راه ۳ فازی (?phase=phase1)"},
    # ── ماژول‌های V3 (منبع: نقشه ذهنی تمدنی) ──
    {"method": "GET",  "path": "/api/mindmap",                "handler": h_mindmap,            "summary": "نقشه ذهنی (?certainty=F&category=...)"},
    {"method": "GET",  "path": "/api/transformation-roadmap", "handler": h_transform_roadmap,  "summary": "نقشه راه تحول ۵ فازی"},
    {"method": "GET",  "path": "/api/skills",                 "handler": h_skills,             "summary": "کاتالوگ مهارت‌ها (?status=آماده)"},
    {"method": "GET",  "path": "/api/skills/{skill_id}",      "handler": h_skill,              "summary": "اجرای یک مهارت"},
    {"method": "GET",  "path": "/api/gaps",                   "handler": h_gaps,               "summary": "عارضه‌یابی شکاف‌ها"},
    {"method": "GET",  "path": "/api/epistemic",              "handler": h_epistemic,          "summary": "اطمینان معرفتی (?filter=F|I|H|M)"},
    {"method": "GET",  "path": "/api/evidence-chain",         "handler": h_evidence_chain,     "summary": "زنجیرهٔ شواهد تا اقدام (ادعاها، منبع‌ها و شکاف‌های شاهد)"},
    {"method": "GET",  "path": "/api/clash-matrix",           "handler": h_clash,              "summary": "ماتریس ۱۰ محوری تقابل"},
    # ── اجرای ناهمگام (منبع: index.html + agent-command-center) ──
    {"method": "POST", "path": "/api/evaluate",               "handler": h_evaluate,           "summary": "اجرای ارزیابی → task_id"},
    {"method": "POST", "path": "/api/investigate",            "handler": h_investigate,        "summary": "مأموریت اطلاعاتی → task_id"},
    {"method": "POST", "path": "/api/mission",                "handler": h_mission,            "summary": "قرارداد مأموریت + صف تأیید"},
    {"method": "POST", "path": INBOUND_WEBHOOK_PATH,            "handler": h_webhook_inbound,    "summary": "تحلیل رویداد/متن ورودی با HMAC و ارسال نتیجهٔ امضاشده"},
    {"method": "GET",  "path": "/api/status/{task_id}",       "handler": h_status,             "summary": "وضعیت وظیفه {status, logs, result}"},
    # ── متا ──
    # ── ماژول‌های V4 (درخت منظومه، گراف گفتمانی، ...) ──
    {"method": "GET",  "path": "/api/tree",                     "handler": h_tree,               "summary": "درخت ۱۵۶گرهی منظومه (?search=|node_id=)"},
    {"method": "GET",  "path": "/api/discourse",                "handler": h_discourse,          "summary": "گراف گفتمانی کلان (?node_id=)"},
    {"method": "GET",  "path": "/api/domains",                  "handler": h_domains,            "summary": "ساحت‌های هفت‌گانه"},
    {"method": "GET",  "path": "/api/sysbuild",                 "handler": h_sysbuild,           "summary": "الگوریتم ۶ مرحله‌ای نظام‌سازی"},
    {"method": "GET",  "path": "/api/spider",                   "handler": h_spider,             "summary": "دکترین عنکبوت"},
    {"method": "GET",  "path": "/api/victory",                  "handler": h_victory,            "summary": "شاخصه‌های فتح"},
    {"method": "GET",  "path": "/api/scae",                     "handler": h_scae,               "summary": "موتور تحلیل تعارض (?topic=)"},
    {"method": "GET",  "path": "/api/design",                   "handler": h_design,             "summary": "سیستم‌عامل طراحی راهبرد"},
    {"method": "GET",  "path": "/api/nexus",                    "handler": h_nexus,              "summary": "معماری PerShiaA Nexus"},
    # ── متا ──
    # ── ماژول‌های V5 (استودیوی محتوا و روایت) ──
    {"method": "POST", "path": "/api/content",                   "handler": h_studio_content,     "summary": "تولید بسته محتوایی {doc_id, format, tone}"},
    {"method": "GET",  "path": "/api/nlp",                       "handler": h_nlp,                "summary": "تحلیل NLP سند (?doc_id=)"},
    {"method": "GET",  "path": "/api/narrative",                 "handler": h_narrative,          "summary": "معماری روایت سند (?doc_id=)"},
    {"method": "GET",  "path": "/api/skillchain",                "handler": h_skillchain,         "summary": "زنجیره مهارت اطلاعاتی (?step=|mission=)"},
    {"method": "GET",  "path": "/api/pipeline",                  "handler": h_pipeline,           "summary": "طرح پژوهش چندعاملی (?topic=&depth=)"},
    {"method": "GET",  "path": "/api/enemy",                     "handler": h_enemy,              "summary": "دشمن‌شناسی هندسه نبرد"},
    {"method": "GET",  "path": "/api/orchestrate",               "handler": h_orchestrate,        "summary": "طراحی گردش‌کار (?request=)"},
    {"method": "GET",  "path": "/api/pdfkb",                     "handler": h_pdfkb,              "summary": "پایگاه OCR (?search=|section=)"},
    # ── V5.2 ──
    {"method": "POST", "path": "/api/simulate",                   "handler": h_simulate,           "summary": "شبیه‌ساز یکپارچه {inputs:{...}}"},
    {"method": "GET",  "path": "/api/compare",                    "handler": h_compare,            "summary": "مقایسه دو سند (?a=doc-001&b=doc-012)"},
    {"method": "GET",  "path": "/api/selftest",                   "handler": h_selftest,           "summary": "خودآزمایی موتور (سلامت ارزیابی‌ها)"},
    # ── V6: هسته قابل توسعه ──
    {"method": "GET",  "path": "/api/plugins",                     "handler": h_plugins,            "summary": "کاتالوگ پلاگین‌های مهارت"},
    {"method": "POST", "path": "/api/plugins",                     "handler": h_plugins,            "summary": "ثبت/حذف مهارت جدید {register|unregister}"},
    {"method": "POST", "path": "/api/plugins/{skill_id}/run",      "handler": h_plugin_run,         "summary": "اجرای مهارت → پرامپت اجرایی"},
    {"method": "POST", "path": "/api/agents",                      "handler": h_agents,             "summary": "تخصیص مأموریت به تیم عامل {request}"},
    {"method": "POST", "path": "/api/wargame",                     "handler": h_wargame,            "summary": "ورگیمینگ {action, option, game} — نشست موازی با game"},
    {"method": "POST", "path": "/api/dossier",                      "handler": h_dossier,            "summary": "کامپایل دوسیه مأموریت یکپارچه {request, doc_id?}"},
    {"method": "POST", "path": "/api/plugins/import",               "handler": h_plugins_import,     "summary": "درون‌ریزی دسته‌ای مهارت‌ها {skills:[...]}"},
    {"method": "GET",  "path": "/api/theory",                      "handler": h_theory,             "summary": "چارچوب‌های نظری + نگاشت ابعاد"},
    # ── متا ──
    {"method": "GET",  "path": "/api/app-spec",               "handler": h_app_spec,           "summary": "مشخصات API و امنیت"},
    {"method": "GET",  "path": "/api/export",                 "handler": h_export,             "summary": "خروجی کامل JSON"},
    {"method": "GET",  "path": "/",                           "handler": None,                 "summary": "فهرست مسیرها"},
]


def match_route(method: str, path: str):
    """تطبیق مسیر با جدول ROUTES → (route, path_params) یا (None, None)"""
    
    for route in ROUTES:
        pattern = "^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", route["path"]) + "$"
        m = re.match(pattern, path)
        if m and route["method"] == method:
            return route, m.groupdict()
    return None, None


def root_index() -> Dict[str, Any]:
    """فهرست مسیرها برای GET /"""
    return {
        "service": "سرویس API موتور دکترین",
        "engine_version": ENGINE.get_system_info()["version"],
        "time": _now(),
        "routes": [
            {"method": r["method"], "path": r["path"], "summary": r["summary"]}
            for r in ROUTES
        ]
    }


def dispatch(method: str, path: str, query: Dict[str, List[str]],
             body: Optional[Dict[str, Any]]) -> Any:
    """اعزام درخواست به هندلر - منطق مشترک دو بک‌اند"""
    
    if path == "/" and method == "GET":
        return root_index()
    
    route, path_params = match_route(method, path)
    
    if route is None:
        return {"error": "مسیر یافت نشد", "routes": "/"}
    
    try:
        return route["handler"](path_params, query, body)
    except Exception as exc:
        return {"error": f"خطای داخلی: {exc}"}


def process_inbound_webhook(raw_body: bytes, supplied_signature: str | None):
    """پردازش یک درخواست ورودی؛ این تابع مشترک بین FastAPI و stdlib است."""
    if not raw_body:
        return {"error": "بدنهٔ وب‌هوک خالی است."}, 400
    if len(raw_body) > MAX_WEBHOOK_BODY_BYTES:
        return {"error": "بدنهٔ وب‌هوک از سقف ۱۲۸ کیلوبایت بیشتر است."}, 413
    secret = os.environ.get("DOCTRINE_WEBHOOK_SECRET")
    if not secret:
        return {"error": "وب‌هوک ورودی فعال نیست؛ DOCTRINE_WEBHOOK_SECRET تنظیم نشده است."}, 503
    if not verify_signature(raw_body, supplied_signature, secret):
        return {"error": "امضای HMAC وب‌هوک معتبر نیست."}, 401
    try:
        body = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {"error": "بدنهٔ وب‌هوک باید JSON معتبر UTF-8 باشد."}, 400
    if not isinstance(body, dict):
        return {"error": "بدنهٔ وب‌هوک باید یک شیء JSON باشد."}, 400

    result = dispatch("POST", INBOUND_WEBHOOK_PATH, {}, body)
    if not isinstance(result, dict) or "error" in result:
        return result, 400
    try:
        send_analysis_webhook(result, timeout=DEFAULT_TIMEOUT_SECONDS)
    except WebhookDeliveryError as exc:
        return {
            "error": f"تحلیل انجام شد، اما ارسال وب‌هوک خروجی شکست خورد: {exc}",
            "analysis": result,
        }, 502
    return result, 200


# ═══════════════════════════════════════════════════════════════════════════════
# BACKEND 1: سرور استاندارد Python (بدون هیچ وابستگی)
# ═══════════════════════════════════════════════════════════════════════════════

def build_stdlib_server(host: str = "127.0.0.1", port: int = 0):
    """ساخت سرور HTTP برای استفادهٔ اجرایی و آزمون یکپارچه."""
    
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    
    class DoctrineHandler(BaseHTTPRequestHandler):
        
        def _send_json(self, payload: Any, status: int = 200) -> None:
            data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            origin = self.headers.get("Origin", "")
            if origin in allowed_origins():
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        
        def _handle(self, method: str) -> None:
            parsed = urlparse(self.path)
            query = parse_qs(parsed.query)

            if method == "POST" and parsed.path == INBOUND_WEBHOOK_PATH:
                try:
                    length = int(self.headers.get("Content-Length", 0) or 0)
                except ValueError:
                    self._send_json({"error": "طول درخواست معتبر نیست."}, 400)
                    return
                if length < 0:
                    self._send_json({"error": "طول درخواست معتبر نیست."}, 400)
                    return
                if length > MAX_WEBHOOK_BODY_BYTES:
                    self._send_json({"error": "بدنهٔ وب‌هوک از سقف ۱۲۸ کیلوبایت بیشتر است."}, 413)
                    return
                raw_body = self.rfile.read(length) if length > 0 else b""
                result, status = process_inbound_webhook(
                    raw_body, self.headers.get(SIGNATURE_HEADER)
                )
                self._send_json(result, status)
                return
            
            denied = authorize_write(method, parsed.path, self.headers)
            if denied is not None:
                self._send_json(denied[0], denied[1])
                return
            if _needs_rate_limit(method, parsed.path) and not check_rate_limit(self.client_address[0]):
                self._send_json({"error": "محدودیت نرخ درخواست"}, 429)
                return
            body = None
            if method in ("POST", "PUT"):
                try:
                    length = int(self.headers.get("Content-Length", 0) or 0)
                except ValueError:
                    self._send_json({"error": "طول درخواست معتبر نیست."}, 400)
                    return
                if length < 0:
                    self._send_json({"error": "طول درخواست معتبر نیست."}, 400)
                    return
                if length > MAX_BODY_BYTES:
                    self._send_json({"error": "بدنه از سقف ۲۵۶ کیلوبایت بیشتر است."}, 413)
                    return
                if length:
                    try:
                        body = json.loads(self.rfile.read(length).decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        self._send_json({"error": "بدنه JSON نامعتبر"}, 400)
                        return
            
            result = dispatch(method, parsed.path, query, body)
            status = 200
            if isinstance(result, dict) and "error" in result:
                status = 404 if "یافت نشد" in str(result.get("error", "")) else 400
            self._send_json(result, status)
        
        def do_GET(self):
            self._handle("GET")
        
        def do_POST(self):
            self._handle("POST")
        
        def do_OPTIONS(self):
            self.send_response(204)
            origin = self.headers.get("Origin", "")
            if origin in allowed_origins():
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", f"Content-Type, X-API-Key, {SIGNATURE_HEADER}")
            self.end_headers()
        
        def log_message(self, fmt, *args):
            print(f"[{_now()}] {self.address_string()} {fmt % args}")
    
    return ThreadingHTTPServer((host, port), DoctrineHandler)


def run_stdlib_server(host: str, port: int) -> None:
    """سرور HTTP چندرشته‌ای با کتابخانه استاندارد"""
    server = build_stdlib_server(host, port)
    print("═" * 60)
    print(f"سرویس API موتور دکترین (stdlib) → http://{host}:{port}")
    print(f"فهرست مسیرها: http://{host}:{port}/")
    print("برای توقف: Ctrl+C")
    print("═" * 60)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nسرور متوقف شد")


# ═══════════════════════════════════════════════════════════════════════════════
# BACKEND 2: سرور FastAPI (اگر نصب باشد)
# ═══════════════════════════════════════════════════════════════════════════════

def build_fastapi_app():
    """ساخت اپ FastAPI از روی همان جدول ROUTES"""
    
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
    from fastapi.middleware.cors import CORSMiddleware
    
    app = FastAPI(
        title="سرویس API موتور دکترین",
        description="API موتور دکترین جامع (نسخه ۳) - اسناد، نقشه ذهنی تمدنی، ارزیابی‌ها و مأموریت‌ها",
        version="1.0.0",
    )
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins(),
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-API-Key", SIGNATURE_HEADER],
    )
    
    for route in ROUTES:
        method = route["method"].lower()
        path = route["path"]
        handler = route["handler"]
        summary = route["summary"]
        
        if handler is None:
            continue  # مسیر / به‌صورت دستی زیر ساخته می‌شود
        
        def _make_endpoint(h, is_webhook=False):
            async def endpoint(request: Request):
                query = dict(request.query_params)
                query_lists = {k: [v] for k, v in query.items()}
                if is_webhook:
                    announced_length = request.headers.get("content-length")
                    if announced_length is not None:
                        try:
                            announced_length = int(announced_length)
                        except ValueError:
                            return JSONResponse({"error": "طول درخواست معتبر نیست."}, status_code=400)
                        if announced_length < 0:
                            return JSONResponse({"error": "طول درخواست معتبر نیست."}, status_code=400)
                        if announced_length > MAX_WEBHOOK_BODY_BYTES:
                            return JSONResponse(
                                {"error": "بدنهٔ وب‌هوک از سقف ۱۲۸ کیلوبایت بیشتر است."},
                                status_code=413,
                            )
                    raw_body = bytearray()
                    async for chunk in request.stream():
                        if len(raw_body) + len(chunk) > MAX_WEBHOOK_BODY_BYTES:
                            return JSONResponse(
                                {"error": "بدنهٔ وب‌هوک از سقف ۱۲۸ کیلوبایت بیشتر است."},
                                status_code=413,
                            )
                        raw_body.extend(chunk)
                    result, status = process_inbound_webhook(
                        bytes(raw_body), request.headers.get(SIGNATURE_HEADER)
                    )
                    return JSONResponse(result, status_code=status)
                denied = authorize_write(request.method, request.url.path, request.headers)
                if denied is not None:
                    return JSONResponse(denied[0], status_code=denied[1])
                if _needs_rate_limit(request.method, request.url.path):
                    client_ip = request.client.host if request.client else "unknown"
                    if not check_rate_limit(client_ip):
                        return JSONResponse({"error": "محدودیت نرخ درخواست"}, status_code=429)
                body = None
                if request.method in ("POST", "PUT"):
                    raw_body = bytearray()
                    async for chunk in request.stream():
                        if len(raw_body) + len(chunk) > MAX_BODY_BYTES:
                            return JSONResponse(
                                {"error": "بدنه از سقف ۲۵۶ کیلوبایت بیشتر است."},
                                status_code=413,
                            )
                        raw_body.extend(chunk)
                    if raw_body:
                        try:
                            body = json.loads(bytes(raw_body).decode("utf-8"))
                        except (UnicodeDecodeError, json.JSONDecodeError):
                            return JSONResponse({"error": "بدنه JSON نامعتبر"}, status_code=400)
                # پارامترهای مسیر از state استخراج نشد؛ از path template استفاده می‌کنیم
                path_params = request.path_params
                return JSONResponse(h(path_params, query_lists, body))
            return endpoint
        
        app.router.add_api_route(
            path, _make_endpoint(handler, path == INBOUND_WEBHOOK_PATH),
            methods=[route["method"]],
            name=route["path"].replace("/api/", "").replace("/", "_") or "root",
            summary=summary,
        )
    
    @app.get("/", summary="فهرست مسیرها")
    async def root():
        return root_index()
    
    return app


def run_fastapi_server(host: str, port: int) -> None:
    import uvicorn
    
    app = build_fastapi_app()
    print("═" * 60)
    print(f"سرویس API موتور دکترین (FastAPI) → http://{host}:{port}")
    print(f"مستندات تعاملی: http://{host}:{port}/docs")
    print("═" * 60)
    uvicorn.run(app, host=host, port=port, log_level="warning")


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    parser = argparse.ArgumentParser(description="سرویس API موتور دکترین")
    parser.add_argument("--host", default="127.0.0.1", help="آدرس میزبان (پیش‌فرض 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="پورت (پیش‌فرض 8000)")
    parser.add_argument("--backend", default="auto",
                        choices=["auto", "fastapi", "stdlib"],
                        help="بک‌اند اجرا (پیش‌فرض: auto)")
    args = parser.parse_args()
    
    backend = args.backend
    if backend == "auto":
        try:
            import fastapi  # noqa: F401
            import uvicorn  # noqa: F401
            backend = "fastapi"
        except ImportError:
            backend = "stdlib"
    
    if backend == "fastapi":
        try:
            run_fastapi_server(args.host, args.port)
        except ImportError:
            print("FastAPI/uvicorn نصب نیست؛ به بک‌اند stdlib سوئیچ شد")
            run_stdlib_server(args.host, args.port)
    else:
        run_stdlib_server(args.host, args.port)


if __name__ == "__main__":
    main()
