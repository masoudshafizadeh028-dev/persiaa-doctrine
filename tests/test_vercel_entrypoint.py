# -*- coding: utf-8 -*-
"""آزمون مسیر جایگزین Vercel: ورودی سرورلس api/index.py همان اپ FastAPI را سوار می‌کند.

این آزمون‌ها چیزی را روی Vercel دیپلوی نمی‌کنند؛ فقط ساختار پرونده‌های Vercel و
رفتار اپ ASGI را در حافظه می‌سنجند. اگر fastapi نصب نباشد (مثل CI پایه) بخش اپ
رد می‌شود و بررسی پرونده‌ها همچنان اجرا می‌شود.
"""
import asyncio
import importlib.util
import json
import os
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ENTRYPOINT = os.path.join(_ROOT, "api", "index.py")


def _asgi_get(app, path, query=b""):
    """درخواست GET درون‌حافظه‌ای برای اپ ASGI، بدون شبکه یا httpx."""
    async def invoke():
        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1", "method": "GET", "scheme": "https",
            "path": path, "raw_path": path.encode(), "query_string": query,
            "root_path": "", "headers": [(b"accept", b"application/json")],
            "client": ("127.0.0.1", 12345), "server": ("api.vercel.app", 443),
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


def _load_entrypoint():
    spec = importlib.util.spec_from_file_location("vercel_api_index", _ENTRYPOINT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_vercel_json_configures_the_entrypoint_without_catch_all_rewrite():
    with open(os.path.join(_ROOT, "vercel.json"), encoding="utf-8") as fh:
        config = json.load(fh)
    assert config["$schema"] == "https://openapi.vercel.sh/vercel.json"
    function = config["functions"]["api/index.py"]
    assert isinstance(function["maxDuration"], int) and function["maxDuration"] > 0
    # Vercel پیش‌تنظیم FastAPI را از requirements.txt می‌شناسد و api/index.py را
    # به‌عنوان ورودی برمی‌دارد؛ rewrite سراسری مسیر را قبل از اپ عوض می‌کرد.
    for rewrite in config.get("rewrites", []):
        assert rewrite.get("source") not in ("/(.*)", "/:path*")


def test_requirements_lists_only_fastapi():
    with open(os.path.join(_ROOT, "requirements.txt"), encoding="utf-8") as fh:
        lines = [line.strip() for line in fh if line.strip() and not line.strip().startswith("#")]
    names = []
    for line in lines:
        name = line.split("==")[0].split(">=")[0].split("<")[0].strip().lower()
        names.append(name)
    assert names == ["fastapi"]


def test_entrypoint_file_defines_app_from_existing_builder():
    with open(_ENTRYPOINT, encoding="utf-8") as fh:
        source = fh.read()
    assert "build_fastapi_app" in source
    assert "app = build_fastapi_app()" in source


def test_entrypoint_serves_evidence_chain_and_system():
    pytest.importorskip("fastapi")
    app = _load_entrypoint().app
    status, payload = _asgi_get(app, "/api/evidence-chain")
    assert status == 200
    summary = payload["summary"]
    assert summary["total_claims"] == 5
    assert summary["claims_documented"] == 4
    assert summary["claims_needing_review"] == 1
    assert len(payload["claims"]) == 5
    status, payload = _asgi_get(app, "/api/system")
    assert status == 200
    assert "version" in payload
    status, payload = _asgi_get(app, "/")
    assert status == 200
    assert payload["routes"]


def test_entrypoint_keeps_query_parameters_and_write_guard():
    pytest.importorskip("fastapi")
    import doctrine_api
    app = _load_entrypoint().app
    status, payload = _asgi_get(app, "/api/search", query=b"q=" + "وحدت".encode("utf-8"))
    assert status == 200
    assert isinstance(payload, dict)
    # نوشتن بدون PERSHIAA_API_KEY باید همان پاسخ 503 نگهبان امنیت را بدهد.

    async def invoke_post():
        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1", "method": "POST", "scheme": "https",
            "path": "/api/evaluate", "raw_path": b"/api/evaluate", "query_string": b"",
            "root_path": "",
            "headers": [(b"content-type", b"application/json"),
                        (b"content-length", b"2")],
            "client": ("127.0.0.1", 12345), "server": ("api.vercel.app", 443),
            "state": {},
        }
        incoming = [{"type": "http.request", "body": b"{}", "more_body": False}]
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

    old = os.environ.pop(doctrine_api.API_KEY_ENV, None)
    try:
        status, payload = asyncio.run(invoke_post())
    finally:
        if old is not None:
            os.environ[doctrine_api.API_KEY_ENV] = old
    assert status == 503
    assert doctrine_api.API_KEY_ENV in payload["error"]
