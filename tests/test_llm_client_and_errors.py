"""Mocked $0 tests for standardized Gemini client fallback, error sanitization, 404 translation, and /test-ai."""
from __future__ import annotations

import io
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

from api.app import create_app
from api.paths import StudioPaths
from error_translator import translate_error
import phase2_common as p2


class TestLlmClientAndErrors(unittest.TestCase):
    def test_normalize_model_strips_models_prefix(self) -> None:
        self.assertEqual(p2.normalize_gemini_model("models/gemini-3.5-flash-lite"), "gemini-3.5-flash-lite")
        self.assertEqual(p2.normalize_gemini_model("models/models/gemini-3.5-flash"), "gemini-3.5-flash")
        self.assertEqual(p2.normalize_gemini_model(""), p2.DEFAULT_GEMINI_MODEL)

    def test_sanitize_url_hides_key(self) -> None:
        cleaned = p2.sanitize_url("https://generativelanguage.googleapis.com/v1beta/models/x:generateContent?key=SECRET123&foo=bar")
        self.assertNotIn("SECRET123", cleaned)
        self.assertIn("key=REDACTED", cleaned)

    def test_gemini_json_auto_fallbacks_on_404_and_never_leaks_key(self) -> None:
        calls: list[str] = []

        def fake_post(url: str, payload: dict, headers: dict) -> dict:
            calls.append(url)
            if "gemini-2.5-flash:" in url:
                raise p2.HttpJsonError(404, "HTTP Error 404: Not Found — deprecated", body="deprecated")
            return {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]}

        with patch.dict("os.environ", {"GEMINI_API_KEY": "SUPER_SECRET_KEY_XYZ", "GEMINI_TEXT_MODEL": "models/gemini-2.5-flash"}, clear=False):
            with patch.object(p2, "post_json", side_effect=fake_post):
                out = p2.gemini_json([{"text": "hi"}], {"type": "object"})

        self.assertEqual(out, {"ok": True})
        self.assertEqual(len(calls), 2)
        self.assertIn("gemini-2.5-flash:generateContent", calls[0])
        self.assertNotIn("models/models/", calls[0])
        self.assertIn("gemini-3.5-flash-lite:generateContent", calls[1])

        # Verify post_json includes HTTP body and redacts key= query param
        http_err = urllib.error.HTTPError(
            "https://example.com/v1?key=SECRET_ABC",
            404,
            "Not Found",
            {},
            io.BytesIO(b'{"error":{"message":"model missing"}}'),
        )
        with patch("urllib.request.urlopen", side_effect=http_err):
            with self.assertRaises(p2.HttpJsonError) as ctx:
                p2.post_json("https://example.com/v1?key=SECRET_ABC", {}, {})
        self.assertEqual(ctx.exception.code, 404)
        self.assertIn("model missing", str(ctx.exception))
        self.assertNotIn("SECRET_ABC", str(ctx.exception))

    def test_error_translator_404_and_no_legacy_queue_logs_copy(self) -> None:
        tr = translate_error("HTTP Error 404: Not Found (NOT_FOUND)")
        self.assertEqual(tr["error_code"], "GEMINI_MODEL_NOT_FOUND")
        self.assertIn("404", tr["user_message_vi"])
        self.assertIn("gemini-3.5-flash-lite", tr["suggested_action"])

        tr_503 = translate_error(
            "HTTP Error 503: Service Unavailable (https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent)"
        )
        self.assertEqual(tr_503["error_code"], "GEMINI_OVERLOADED")
        self.assertIn("503", tr_503["user_message_vi"])

        for sample in (
            "HTTP Error 404: Not Found",
            "Totally unknown crash xyz",
            "quotaExceeded",
            "invalid_grant",
            "bỏ qua upload trùng",
            "402 Payment Required",
            "429 Too Many Requests",
            "qa_report.json",
            "ffmpeg error",
        ):
            res = translate_error(sample)
            self.assertNotIn("Queue & Logs", res["user_message_vi"])
            self.assertNotIn("Queue & Logs", res["suggested_action"])

    def test_settings_test_ai_endpoint_and_default_model(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            paths = StudioPaths(root=Path(d))
            app = create_app(paths=paths)
            client = TestClient(app)
            try:
                cfg = client.get("/api/settings").json()["config"]
                self.assertEqual(cfg["GEMINI_TEXT_MODEL"], p2.DEFAULT_GEMINI_MODEL)

                with patch("api.routes.settings.test_gemini_connection", return_value={
                    "ok": True,
                    "model": "gemini-3.5-flash-lite",
                    "message_vi": "Kết nối AI hoạt động tốt với model 'gemini-3.5-flash-lite'.",
                    "available_count": 20,
                }):
                    res = client.post("/api/settings/test-ai")
                self.assertEqual(res.status_code, 200)
                self.assertTrue(res.json()["ok"])
                self.assertEqual(res.json()["model"], "gemini-3.5-flash-lite")
            finally:
                client.close()
                app.state.job_manager.shutdown()


if __name__ == "__main__":
    unittest.main()
