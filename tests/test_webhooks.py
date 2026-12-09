# -*- coding: utf-8 -*-
"""آزمون یکپارچهٔ وب‌هوک‌ها؛ ارسال خروجی همیشه mock است و شبکهٔ بیرونی صدا نمی‌شود."""
import asyncio
import http.client
import importlib.util
import json
import os
import threading
import urllib.error
import unittest
from unittest.mock import patch

from doctrine_api import build_stdlib_server
from doctrine_webhooks import SIGNATURE_HEADER, signature_for, verify_signature


class FakeResponse:
    def __init__(self, status=202):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def getcode(self):
        return self.status


def asgi_post(app, body, signature, include_content_length=True):
    """درخواست ASGI درون‌حافظه‌ای برای آزمودن FastAPI بدون شبکه یا httpx."""
    async def invoke():
        path = b"/api/webhooks/inbound"
        headers = [
            (b"content-type", b"application/json"),
            (b"x-doctrine-signature", signature.encode()),
        ]
        if include_content_length:
            headers.insert(1, (b"content-length", str(len(body)).encode()))
        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1", "method": "POST", "scheme": "http",
            "path": path.decode(), "raw_path": path, "query_string": b"",
            "root_path": "", "headers": headers,
            "client": ("127.0.0.1", 12345), "server": ("127.0.0.1", 8000),
            "state": {},
        }
        incoming = [{"type": "http.request", "body": body, "more_body": False}]
        outgoing = []

        async def receive():
            if incoming:
                return incoming.pop(0)
            return {"type": "http.disconnect"}

        async def send(message):
            outgoing.append(message)

        await app(scope, receive, send)
        status = next(item["status"] for item in outgoing if item["type"] == "http.response.start")
        response_body = b"".join(
            item.get("body", b"") for item in outgoing if item["type"] == "http.response.body"
        )
        return status, json.loads(response_body.decode("utf-8"))

    return asyncio.run(invoke())


class WebhookApiTests(unittest.TestCase):
    def setUp(self):
        self.env_patch = patch.dict(os.environ, {
            "DOCTRINE_WEBHOOK_URL": "",
            "DOCTRINE_WEBHOOK_SECRET": "",
        })
        self.env_patch.start()
        self.server = build_stdlib_server("127.0.0.1", 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.env_patch.stop()

    def post(self, raw_body, signature=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        headers = {"Content-Type": "application/json"}
        if signature is not None:
            headers[SIGNATURE_HEADER] = signature
        connection.request("POST", "/api/webhooks/inbound", body=raw_body, headers=headers)
        response = connection.getresponse()
        status = response.status
        body = json.loads(response.read().decode("utf-8"))
        connection.close()
        return status, body

    def signed_body(self, payload):
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    def test_signature_helper_uses_raw_body_and_constant_time_comparison_contract(self):
        body = b'{"text":"raw body matters"}'
        valid = signature_for(body, "unit-test-secret")
        self.assertTrue(verify_signature(body, valid, "unit-test-secret"))
        self.assertFalse(verify_signature(body + b" ", valid, "unit-test-secret"))
        self.assertFalse(verify_signature(body, None, "unit-test-secret"))

    def test_inbound_event_is_analyzed_and_outbound_payload_is_signed(self):
        secret = "shared-unit-test-secret"
        raw = self.signed_body({
            "event": {"id": "evt-42", "type": "report.created", "text": "گزارش آزمایشی دربارهٔ آینده."}
        })
        with patch.dict(os.environ, {
            "DOCTRINE_WEBHOOK_SECRET": secret,
            "DOCTRINE_WEBHOOK_URL": "https://receiver.example.test/hooks/doctrine",
        }), patch("doctrine_webhooks.urllib.request.build_opener") as opener_factory:
            opener_factory.return_value.open.return_value = FakeResponse(204)
            status, response = self.post(raw, signature_for(raw, secret))

        self.assertEqual(status, 200)
        self.assertEqual(response["source_event"], {"id": "evt-42", "type": "report.created"})
        self.assertEqual(response["analysis"]["evaluation_type"], "INTEL")
        sender = opener_factory.return_value.open
        sender.assert_called_once()
        outbound = sender.call_args.args[0]
        self.assertEqual(sender.call_args.kwargs["timeout"], 5)
        self.assertEqual(outbound.get_header("X-doctrine-event"), "analysis.completed")
        self.assertTrue(verify_signature(
            outbound.data,
            outbound.get_header("X-doctrine-signature"),
            secret,
        ))
        event = json.loads(outbound.data)
        self.assertEqual(event["event"], "analysis.completed")
        self.assertEqual(event["data"]["source_event"]["id"], "evt-42")

    @unittest.skipUnless(importlib.util.find_spec("fastapi"), "FastAPI is optional in CI")
    def test_fastapi_backend_authenticates_raw_body_and_returns_intel_analysis(self):
        from doctrine_api import build_fastapi_app

        secret = "fastapi-test-secret"
        raw = self.signed_body({"text": "آزمون مسیر FastAPI."})
        app = build_fastapi_app()
        with patch.dict(os.environ, {
            "DOCTRINE_WEBHOOK_SECRET": secret,
            "DOCTRINE_WEBHOOK_URL": "",
        }):
            status, response = asgi_post(app, raw, signature_for(raw, secret))
            oversized = b"x" * 128_001
            too_large_status, _ = asgi_post(
                app, oversized, signature_for(oversized, secret), include_content_length=False
            )

        self.assertEqual(status, 200)
        self.assertEqual(response["analysis"]["evaluation_type"], "INTEL")
        self.assertEqual(response["source_event"], {})
        self.assertEqual(too_large_status, 413)

    def test_text_shorthand_is_supported_and_bad_signature_is_rejected(self):
        secret = "only-for-this-test"
        raw = self.signed_body({"text": "یک متن آزمایشی برای موتور."})
        with patch.dict(os.environ, {"DOCTRINE_WEBHOOK_SECRET": secret}):
            status, response = self.post(raw, "sha256=not-the-signature")
        self.assertEqual(status, 401)
        self.assertIn("امضای HMAC", response["error"])

        with patch.dict(os.environ, {"DOCTRINE_WEBHOOK_SECRET": secret}):
            status, response = self.post(raw, signature_for(raw, secret))
        self.assertEqual(status, 200)
        self.assertEqual(response["analysis"]["evaluation_type"], "INTEL")
        self.assertEqual(response["source_event"], {})

    def test_missing_secret_is_rejected_without_logging_or_outbound_send(self):
        raw = b'{"text":"incoming"}'
        with patch("doctrine_webhooks.urllib.request.build_opener") as sender:
            status, response = self.post(raw, "sha256=anything")
        self.assertEqual(status, 503)
        self.assertIn("DOCTRINE_WEBHOOK_SECRET", response["error"])
        sender.assert_not_called()

    def test_outbound_http_failure_returns_502_with_analysis_but_not_destination(self):
        secret = "shared-unit-test-secret"
        raw = self.signed_body({"text": "تحلیل و ارسال برای آزمون خطا."})
        failure = urllib.error.HTTPError(
            "https://receiver.example.test/private-path", 503, "Unavailable", {}, None
        )
        with patch.dict(os.environ, {
            "DOCTRINE_WEBHOOK_SECRET": secret,
            "DOCTRINE_WEBHOOK_URL": "https://receiver.example.test/private-path",
        }), patch("doctrine_webhooks.urllib.request.build_opener") as opener_factory:
            opener_factory.return_value.open.side_effect = failure
            status, response = self.post(raw, signature_for(raw, secret))

        self.assertEqual(status, 502)
        self.assertIn("HTTP 503", response["error"])
        self.assertNotIn("private-path", response["error"])
        self.assertIn("analysis", response)
        sender = opener_factory.return_value.open
        sender.assert_called_once()

    def test_outbound_timeout_is_bounded_and_reported_without_url(self):
        secret = "shared-unit-test-secret"
        raw = self.signed_body({"text": "آزمون timeout وب‌هوک."})
        with patch.dict(os.environ, {
            "DOCTRINE_WEBHOOK_SECRET": secret,
            "DOCTRINE_WEBHOOK_URL": "https://receiver.example.test/private-path",
        }), patch("doctrine_webhooks.urllib.request.build_opener") as opener_factory:
            opener_factory.return_value.open.side_effect = TimeoutError()
            status, response = self.post(raw, signature_for(raw, secret))

        self.assertEqual(status, 502)
        self.assertIn("مهلت", response["error"])
        self.assertNotIn("private-path", response["error"])
        sender = opener_factory.return_value.open
        self.assertEqual(sender.call_args.kwargs["timeout"], 5)

    def test_invalid_input_and_oversized_body_are_rejected(self):
        secret = "shared-unit-test-secret"
        raw = self.signed_body({"text": "  "})
        with patch.dict(os.environ, {"DOCTRINE_WEBHOOK_SECRET": secret}):
            status, response = self.post(raw, signature_for(raw, secret))
        self.assertEqual(status, 400)
        self.assertIn("text", response["error"])

        status, response = self.post(b"x" * 128_001)
        self.assertEqual(status, 413)
        self.assertIn("۱۲۸ کیلوبایت", response["error"])


if __name__ == "__main__":
    unittest.main()
