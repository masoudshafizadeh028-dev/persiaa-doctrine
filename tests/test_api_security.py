"""آزمون نگهبان امنیت API: کلید نوشتن، CORS و سقف بدنه."""
import json
import os
import threading
import urllib.error
import urllib.request

import doctrine_api


def _request(base, method, path, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.headers, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, json.loads(exc.read().decode())


def _serve():
    server = doctrine_api.build_stdlib_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def test_write_requires_api_key(monkeypatch):
    monkeypatch.setenv("PERSHIAA_API_KEY", "test-key")
    doctrine_api._rate_hits.clear()
    server, base = _serve()
    try:
        status, _, _ = _request(base, "POST", "/api/evaluate", {"evaluation_type": "THREAT"})
        assert status == 401
        status, _, _ = _request(
            base, "POST", "/api/evaluate", {"evaluation_type": "THREAT"},
            {"X-API-Key": "wrong"},
        )
        assert status == 401
        status, _, _ = _request(
            base, "POST", "/api/evaluate", {"evaluation_type": "THREAT"},
            {"X-API-Key": "test-key"},
        )
        assert status == 200
        status, _, _ = _request(base, "GET", "/api/system")
        assert status == 200
    finally:
        server.shutdown()


def test_write_fail_closed_without_env_key(monkeypatch):
    monkeypatch.delenv("PERSHIAA_API_KEY", raising=False)
    server, base = _serve()
    try:
        status, _, _ = _request(
            base, "POST", "/api/evaluate", {}, {"X-API-Key": "anything"}
        )
        assert status == 503
    finally:
        server.shutdown()


def test_cors_allowlist_only(monkeypatch):
    monkeypatch.delenv("PERSHIAA_ALLOWED_ORIGINS", raising=False)
    server, base = _serve()
    try:
        _, headers, _ = _request(
            base, "GET", "/api/system", headers={"Origin": "https://evil.example"}
        )
        assert headers.get("Access-Control-Allow-Origin") is None
        _, headers, _ = _request(
            base, "GET", "/api/system", headers={"Origin": "http://localhost:8000"}
        )
        assert headers.get("Access-Control-Allow-Origin") == "http://localhost:8000"
    finally:
        server.shutdown()


def test_oversized_body_rejected(monkeypatch):
    monkeypatch.setenv("PERSHIAA_API_KEY", "test-key")
    doctrine_api._rate_hits.clear()
    server, base = _serve()
    try:
        status, _, _ = _request(
            base, "POST", "/api/evaluate", {"blob": "x" * 300_000},
            {"X-API-Key": "test-key"},
        )
        assert status == 413
    finally:
        server.shutdown()


def test_executing_get_requires_api_key(monkeypatch):
    """GET اجرایی (مثل اجرای مهارت) نباید از معافیت کلی GET رد شود."""
    monkeypatch.setenv("PERSHIAA_API_KEY", "test-key")
    doctrine_api._rate_hits.clear()
    server, base = _serve()
    try:
        for path in ("/api/skills/prompt-engineer", "/api/pipeline?topic=x",
                     "/api/selftest", "/api/export"):
            status, _, _ = _request(base, "GET", path)
            assert status == 401, path
        status, _, _ = _request(
            base, "GET", "/api/skills/prompt-engineer",
            headers={"X-API-Key": "test-key"},
        )
        assert status == 200
        # کاتالوگ خواندنی همچنان بدون کلید آزاد است
        status, _, _ = _request(base, "GET", "/api/skills")
        assert status == 200
    finally:
        server.shutdown()


def test_negative_content_length_rejected_stdlib(monkeypatch):
    """Content-Length منفی در مسیر stdlib صریحاً ۴۰۰ بگیرد، نه بدنهٔ خالی یا خواندن تا پایان اتصال."""
    import socket

    monkeypatch.setenv("PERSHIAA_API_KEY", "test-key")
    doctrine_api._rate_hits.clear()
    server, base = _serve()
    port = server.server_address[1]
    try:
        for path in (doctrine_api.INBOUND_WEBHOOK_PATH, "/api/evaluate"):
            with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
                sock.sendall((
                    f"POST {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                    "Content-Type: application/json\r\nContent-Length: -1\r\n"
                    "X-API-Key: test-key\r\nConnection: close\r\n\r\n{}"
                ).encode())
                response = sock.recv(4096).decode("utf-8", "replace")
            assert " 400 " in response.splitlines()[0], (path, response[:200])
    finally:
        server.shutdown()
