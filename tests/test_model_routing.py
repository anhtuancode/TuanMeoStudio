"""Unit tests ($0 mocked) for free-tier Gemini model routing, cooldowns, and anti-429 fallback."""
from __future__ import annotations

import http.client
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "engine") not in sys.path:
    sys.path.insert(0, str(ROOT / "engine"))

import phase2_common as p2


def _ok_resp(payload: str = '{"ok": true}') -> dict:
    return {"candidates": [{"content": {"parts": [{"text": payload}]}}]}


class TestModelRouting(unittest.TestCase):
    def setUp(self) -> None:
        p2.reset_model_cooldowns()

    def tearDown(self) -> None:
        p2.reset_model_cooldowns()

    def test_case1_429_rotates_immediately_without_sleep_and_sets_cooldown(self) -> None:
        called: list[str] = []

        def fake_post(url: str, payload: dict, headers: dict) -> dict:
            called.append(url)
            if "gemini-4-hydrogen:" in url:
                raise p2.HttpJsonError(429, "Too Many Requests", body="RESOURCE_EXHAUSTED PerMinute")
            return _ok_resp()

        used: dict = {}
        with (
            patch.object(p2, "env", return_value="fake-key"),
            patch.object(p2, "post_json", side_effect=fake_post),
            patch.object(p2.time, "sleep") as mock_sleep,
        ):
            out = p2.gemini_json(
                [{"text": "hi"}],
                {"type": "object"},
                model_candidates=["gemini-4-hydrogen", "gemini-3.8-flash"],
                used_model_out=used,
            )

        self.assertEqual(out, {"ok": True})
        self.assertEqual(used["model"], "gemini-3.8-flash")
        self.assertEqual(len(called), 2)
        mock_sleep.assert_not_called()
        self.assertGreater(p2._MODEL_COOLDOWN_UNTIL["gemini-4-hydrogen"], time.monotonic() + 30)

        # Next call skips cooled-down model immediately
        called.clear()
        with (
            patch.object(p2, "env", return_value="fake-key"),
            patch.object(p2, "post_json", side_effect=fake_post),
            patch.object(p2.time, "sleep") as mock_sleep,
        ):
            p2.gemini_json(
                [{"text": "hi again"}],
                {"type": "object"},
                model_candidates=["gemini-4-hydrogen", "gemini-3.8-flash"],
            )
        self.assertEqual(len(called), 1)
        self.assertIn("gemini-3.8-flash:", called[0])
        mock_sleep.assert_not_called()

    def test_429_rpd_sets_long_cooldown_distinct_from_rpm(self) -> None:
        def fake_post(url: str, payload: dict, headers: dict) -> dict:
            if "gemini-4-hydrogen:" in url:
                raise p2.HttpJsonError(429, "Quota Exceeded", body="GenerateRequestsPerDayPerProjectPerModel-FreeTier")
            return _ok_resp()

        with (
            patch.object(p2, "env", return_value="fake-key"),
            patch.object(p2, "post_json", side_effect=fake_post),
            patch.object(p2.time, "sleep"),
        ):
            p2.gemini_json(
                [{"text": "hi"}],
                {"type": "object"},
                model_candidates=["gemini-4-hydrogen", "gemini-3.8-flash"],
            )
        remaining = p2._MODEL_COOLDOWN_UNTIL["gemini-4-hydrogen"] - time.monotonic()
        self.assertGreater(remaining, 1000)

    def test_case2_404_sets_long_cooldown_and_falls_back(self) -> None:
        def fake_post(url: str, payload: dict, headers: dict) -> dict:
            if "bad-model:" in url:
                raise p2.HttpJsonError(404, "Not Found", body="model not found")
            return _ok_resp()

        used: dict = {}
        with (
            patch.object(p2, "env", return_value="fake-key"),
            patch.object(p2, "post_json", side_effect=fake_post),
            patch.object(p2.time, "sleep") as mock_sleep,
        ):
            out = p2.gemini_json(
                [{"text": "hi"}],
                {"type": "object"},
                model_candidates=["bad-model", "gemini-3.6-flash"],
                used_model_out=used,
            )
        self.assertEqual(out, {"ok": True})
        self.assertEqual(used["model"], "gemini-3.6-flash")
        mock_sleep.assert_not_called()
        self.assertGreater(p2._MODEL_COOLDOWN_UNTIL["bad-model"] - time.monotonic(), 3000)

    def test_case3_exclude_models_skips_writer_until_all_others_429(self) -> None:
        seen_first: list[str] = []

        def fake_post_ok(url: str, payload: dict, headers: dict) -> dict:
            seen_first.append(url)
            return _ok_resp()

        used: dict = {}
        with patch.object(p2, "env", return_value="fake-key"), patch.object(p2, "post_json", side_effect=fake_post_ok):
            p2.gemini_json(
                [{"text": "critique"}],
                {"type": "object"},
                model_candidates=["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash"],
                exclude_models=["gemini-4-hydrogen"],
                used_model_out=used,
            )
        self.assertEqual(used["model"], "gemini-3.8-flash")
        self.assertEqual(len(seen_first), 1)

        # Now all non-excluded models return 429 -> must fall back to excluded writer_model without sleeping
        p2.reset_model_cooldowns()
        seen_fallback: list[str] = []

        def fake_post_only_writer(url: str, payload: dict, headers: dict) -> dict:
            seen_fallback.append(url)
            if "gemini-4-hydrogen:" not in url:
                raise p2.HttpJsonError(429, "Too Many Requests", body="PerMinute")
            return _ok_resp()

        used2: dict = {}
        with (
            patch.object(p2, "env", return_value="fake-key"),
            patch.object(p2, "post_json", side_effect=fake_post_only_writer),
            patch.object(p2.time, "sleep") as mock_sleep,
        ):
            p2.gemini_json(
                [{"text": "critique fallback"}],
                {"type": "object"},
                model_candidates=["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash"],
                exclude_models=["gemini-4-hydrogen"],
                used_model_out=used2,
            )
        self.assertEqual(used2["model"], "gemini-4-hydrogen")
        self.assertEqual(len(seen_fallback), 3)
        mock_sleep.assert_not_called()

    def test_case4_all_429_sleeps_13s_once_then_recovers(self) -> None:
        attempts = {"count": 0}

        def fake_post(url: str, payload: dict, headers: dict) -> dict:
            attempts["count"] += 1
            if attempts["count"] <= 2:
                raise p2.HttpJsonError(429, "Too Many Requests", body="PerMinute")
            return _ok_resp()

        used: dict = {}
        with (
            patch.object(p2, "env", return_value="fake-key"),
            patch.object(p2, "post_json", side_effect=fake_post),
            patch.object(p2.time, "sleep") as mock_sleep,
        ):
            out = p2.gemini_json(
                [{"text": "retry"}],
                {"type": "object"},
                model_candidates=["gemini-4-hydrogen", "gemini-3.8-flash"],
                used_model_out=used,
            )
        self.assertEqual(out, {"ok": True})
        self.assertEqual(used["model"], "gemini-4-hydrogen")
        mock_sleep.assert_called_once_with(13.0)
        self.assertEqual(attempts["count"], 3)

    def test_503_then_timeout_falls_back_to_third_model(self) -> None:
        called: list[str] = []

        def fake_post(url: str, payload: dict, headers: dict) -> dict:
            called.append(url)
            if "gemini-4-hydrogen:" in url:
                raise p2.HttpJsonError(503, "Service Unavailable", body="overloaded")
            if "gemini-3.8-flash:" in url:
                raise TimeoutError("The read operation timed out")
            return _ok_resp()

        used: dict = {}
        with (
            patch.object(p2, "env", return_value="fake-key"),
            patch.object(p2, "post_json", side_effect=fake_post),
            patch.object(p2.time, "sleep") as mock_sleep,
        ):
            out = p2.gemini_json(
                [{"text": "hi"}],
                {"type": "object"},
                model_candidates=["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash"],
                used_model_out=used,
            )

        self.assertEqual(out, {"ok": True})
        self.assertEqual(used["model"], "gemini-3.6-flash")
        self.assertEqual(len(called), 3)
        mock_sleep.assert_not_called()
        self.assertGreater(p2._MODEL_COOLDOWN_UNTIL["gemini-3.8-flash"], time.monotonic())

    def test_env_helpers_parse_csv_and_exclude_zero_quota_models(self) -> None:
        for fn in (
            p2.get_script_writer_models,
            p2.get_script_critic_models,
            p2.get_storyboard_models,
            p2.get_seo_models,
        ):
            models = fn()
            self.assertTrue(models)
            self.assertNotIn("gemini-4-neon", models)
            self.assertNotIn("gemini-4-carbon", models)

        with patch.dict("os.environ", {"SEO_MODELS": "models/gemini-3.5-flash-lite, gemini-3.6-flash, gemini-3.6-flash"}):
            self.assertEqual(p2.get_seo_models(), ["gemini-3.5-flash-lite", "gemini-3.6-flash"])

    def test_thinking_config_applied_and_auto_stripped_on_400(self) -> None:
        captured: list[tuple[str, dict]] = []

        def fake_post(url: str, payload: dict, headers: dict) -> dict:
            captured.append((url, payload))
            return _ok_resp()

        with patch.object(p2, "env", return_value="fake-key"), patch.object(p2, "post_json", side_effect=fake_post):
            for model in ("gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash"):
                p2.gemini_json([{"text": "hi"}], {"type": "object"}, model_candidates=[model])
                self.assertEqual(captured[-1][1]["generationConfig"].get("thinkingConfig"), {"thinkingLevel": "LOW"})
            for model in ("gemini-3.5-flash-lite", "gemini-2.5-flash"):
                p2.gemini_json([{"text": "hi"}], {"type": "object"}, model_candidates=[model])
                self.assertNotIn("thinkingConfig", captured[-1][1]["generationConfig"])

        # Auto-strip thinkingConfig if model returns HTTP 400 rejecting it
        attempts: list[dict] = []

        def fake_post_reject_thinking(url: str, payload: dict, headers: dict) -> dict:
            attempts.append(payload)
            if "thinkingConfig" in payload["generationConfig"]:
                raise p2.HttpJsonError(400, "Bad Request", body="thinkingConfig is not supported")
            return _ok_resp()

        with patch.object(p2, "env", return_value="fake-key"), patch.object(
            p2, "post_json", side_effect=fake_post_reject_thinking
        ):
            out = p2.gemini_json([{"text": "hi"}], {"type": "object"}, model_candidates=["gemini-4-hydrogen"])
        self.assertEqual(out, {"ok": True})
        self.assertEqual(len(attempts), 2)
        self.assertIn("thinkingConfig", attempts[0]["generationConfig"])
        self.assertNotIn("thinkingConfig", attempts[1]["generationConfig"])

    def test_fallback_on_disconnect_invalid_json_and_http_500_last_candidate(self) -> None:
        calls: list[str] = []

        def fake_post(url: str, payload: dict, headers: dict) -> dict:
            calls.append(url)
            if "m1:" in url:
                raise http.client.RemoteDisconnected("closed")
            if "m2:" in url:
                raise ConnectionResetError("reset")
            if "m3:" in url:
                return _ok_resp("{not valid json")
            return _ok_resp()

        used: dict = {}
        with (
            patch.object(p2, "env", return_value="fake-key"),
            patch.object(p2, "post_json", side_effect=fake_post),
            patch.object(p2.time, "sleep") as mock_sleep,
        ):
            out = p2.gemini_json([{"text": "hi"}], {"type": "object"}, model_candidates=["m1", "m2", "m3", "m4"], used_model_out=used)
        self.assertEqual(out, {"ok": True})
        self.assertEqual(used["model"], "m4")
        self.assertEqual(len(calls), 4)
        mock_sleep.assert_not_called()

        # HTTP 500 on last candidate enters recovery round instead of raising immediately
        p2.reset_model_cooldowns()
        n = {"count": 0}

        def fake_500_once(url: str, payload: dict, headers: dict) -> dict:
            n["count"] += 1
            if n["count"] == 1:
                raise p2.HttpJsonError(500, "Internal Server Error", body="boom")
            return _ok_resp()

        with (
            patch.object(p2, "env", return_value="fake-key"),
            patch.object(p2, "post_json", side_effect=fake_500_once),
            patch.object(p2.time, "sleep") as mock_sleep,
        ):
            out = p2.gemini_json([{"text": "hi"}], {"type": "object"}, model_candidates=["m1"])
        self.assertEqual(out, {"ok": True})
        self.assertEqual(n["count"], 2)
        mock_sleep.assert_called_once_with(13.0)

    def test_pools_exclude_helium_include_flash_lite_and_honor_custom_gemini_text_model(self) -> None:
        self.assertNotIn("gemini-4-helium", p2.DEFAULT_SCRIPT_WRITER_MODELS)
        self.assertNotIn("gemini-4-helium", p2.DEFAULT_SCRIPT_CRITIC_MODELS)
        self.assertIn("gemini-3.5-flash-lite", p2.DEFAULT_SCRIPT_WRITER_MODELS)
        self.assertIn("gemini-3.5-flash-lite", p2.DEFAULT_SCRIPT_CRITIC_MODELS)

        with patch.dict("os.environ", {"GEMINI_TEXT_MODEL": "models/gemini-3.6-flash"}, clear=False):
            with patch.dict("os.environ", {"SCRIPT_WRITER_MODELS": "", "SCRIPT_WRITER_MODEL": "", "GEMINI_MODEL": ""}):
                models = p2.get_script_writer_models()
        self.assertEqual(models[0], "gemini-3.6-flash")
        self.assertEqual(len(models), len(set(models)))

    def test_timeout_sets_long_cooldown_and_fast_first_order(self) -> None:
        self.assertEqual(p2.DEFAULT_SCRIPT_WRITER_MODELS[0], "gemini-3.6-flash")
        self.assertNotEqual(p2.DEFAULT_SCRIPT_WRITER_MODELS[0], p2.DEFAULT_SCRIPT_CRITIC_MODELS[0])
        self.assertGreater(
            p2.DEFAULT_SCRIPT_WRITER_MODELS.index("gemini-4-hydrogen"),
            p2.DEFAULT_SCRIPT_WRITER_MODELS.index("gemini-3.5-flash-lite"),
        )

        called: list[str] = []

        def fake_post(url: str, payload: dict, headers: dict) -> dict:
            called.append(url)
            if "gemini-3.6-flash:" in url:
                raise TimeoutError("The read operation timed out")
            return _ok_resp()

        with (
            patch.object(p2, "env", return_value="fake-key"),
            patch.object(p2, "post_json", side_effect=fake_post),
            patch.object(p2.time, "sleep") as mock_sleep,
        ):
            out = p2.gemini_json(
                [{"text": "hi"}],
                {"type": "object"},
                model_candidates=["gemini-3.6-flash", "gemini-3.5-flash-lite"],
            )
        self.assertEqual(out, {"ok": True})
        self.assertGreater(p2._MODEL_COOLDOWN_UNTIL["gemini-3.6-flash"] - time.monotonic(), 200.0)
        mock_sleep.assert_not_called()

        called.clear()
        with (
            patch.object(p2, "env", return_value="fake-key"),
            patch.object(p2, "post_json", side_effect=fake_post),
        ):
            p2.gemini_json(
                [{"text": "hi again"}],
                {"type": "object"},
                model_candidates=["gemini-3.6-flash", "gemini-3.5-flash-lite"],
            )
        self.assertEqual(len(called), 1)
        self.assertIn("gemini-3.5-flash-lite:", called[0])


if __name__ == "__main__":
    unittest.main()
