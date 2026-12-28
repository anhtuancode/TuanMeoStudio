"""Clean $0 zero-watermark fallback adapter using AI Horde (community GPU network)."""
from __future__ import annotations

import base64
import json
import time
import urllib.request
from typing import Callable

from phase2_common import env, post_json
from .base import BaseImageAdapter

API_BASE = "https://aihorde.net/api/v2/generate"
USER_AGENT = "TuanMeoStudio/6.0 (Windows NT 10.0)"


class AIHordeAdapter(BaseImageAdapter):
    name = "aihorde"
    model = "AlbedoBase XL (SDXL)"

    def __init__(
        self,
        *,
        sleep_fn: Callable[[float], None] = time.sleep,
        max_wait_sec: float = 120.0,
        poll_interval: float = 3.0,
    ) -> None:
        self._sleep = sleep_fn
        self._max_wait_sec = float(max_wait_sec)
        self._poll_interval = float(poll_interval)

    def _get_json(self, url: str, headers: dict[str, str]) -> dict:
        req = urllib.request.Request(url, headers=headers, method="GET")
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)

    def generate(self, prompt: str, seed: int, negative_prompt: str | None = None) -> bytes:
        api_key = env("AI_HORDE_API_KEY") or "0000000000"
        headers = {"apikey": api_key, "Client-Agent": "TuanMeoStudio:6.0", "User-Agent": USER_AGENT}
        neg = str(negative_prompt or "").strip()
        full_prompt = f"{prompt} ### {neg}" if neg else prompt
        payload = {
            "prompt": full_prompt,
            "params": {
                "sampler_name": "k_euler_a",
                "cfg_scale": 7,
                "width": 512,
                "height": 896,
                "steps": 20,
                "karras": True,
                "n": 1,
                "seed": str(seed),
            },
            "nsfw": False,
            "censor_nsfw": True,
            "r2": True,
            "slow_workers": True,
            "models": [
                "Midjourney PaintArt",
                "Rev Animated",
                "Realistic Vision",
                self.model,
                "AlbedoBase XL 3.1",
                "SDXL 1.0",
            ],
        }
        submitted = post_json(f"{API_BASE}/async", payload, headers)
        job_id = str(submitted.get("id") or "").strip()
        if not job_id:
            raise ValueError("AI Horde did not return a job ID")

        elapsed = 0.0
        while True:
            check = self._get_json(f"{API_BASE}/check/{job_id}", headers)
            if check.get("faulted"):
                raise RuntimeError("AI Horde generation faulted")
            if check.get("is_possible") is False:
                raise RuntimeError("AI Horde job is not possible with current workers")
            if check.get("done"):
                break
            if elapsed >= self._max_wait_sec:
                raise TimeoutError(f"AI Horde generation timed out after {int(self._max_wait_sec)}s")
            self._sleep(self._poll_interval)
            elapsed += self._poll_interval

        status = self._get_json(f"{API_BASE}/status/{job_id}", headers)
        generations = status.get("generations") or []
        if not generations or not generations[0].get("img"):
            raise ValueError("AI Horde returned no image")
        img_val = str(generations[0]["img"])
        if img_val.startswith("http"):
            img_req = urllib.request.Request(img_val, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(img_req, timeout=60) as resp:
                return resp.read()
        return base64.b64decode(img_val, validate=True)
