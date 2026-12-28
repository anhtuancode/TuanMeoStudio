"""Auto image adapter with strict $0 zero-watermark fallback chain: cloudflare -> pollinations(keyed) -> aihorde.
GeminiAdapter is excluded from auto fallback to prevent surprise image token/API costs."""
from __future__ import annotations

import time
import urllib.error
from typing import Callable

from phase2_common import HttpJsonError, env
from .aihorde import AIHordeAdapter
from .base import BaseImageAdapter
from .cloudflare import CloudflareAdapter
from .gemini import GeminiAdapter
from .pollinations import PollinationsAdapter

CHAIN_CLASSES = (CloudflareAdapter, PollinationsAdapter, AIHordeAdapter)
DISABLE_CODES = {401, 402, 403, 404, 429}


def _http_code(exc: Exception) -> int | None:
    if isinstance(exc, (HttpJsonError, urllib.error.HTTPError)):
        return int(exc.code)
    return None


def _is_configured(name: str) -> bool:
    if name == "cloudflare":
        return bool(env("CLOUDFLARE_ACCOUNT_ID") and env("CLOUDFLARE_API_TOKEN")) or bool(
            env("CLOUDFLARE_BACKUP_ACCOUNTS")
        )
    if name == "gemini":
        return bool(env("GEMINI_API_KEY"))
    if name == "pollinations":
        return bool(env("POLLINATIONS_API_KEY"))
    if name == "aihorde":
        return True
    return True


class AutoImageAdapter(BaseImageAdapter):
    name = "auto"
    model = "auto-chain"

    def __init__(
        self,
        *,
        adapters: list[BaseImageAdapter] | None = None,
        configured_fn: Callable[[str], bool] | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        max_retries_per_provider: int = 2,
    ) -> None:
        self._adapters = adapters if adapters is not None else [cls() for cls in CHAIN_CLASSES]
        self._is_configured = configured_fn or _is_configured
        self._sleep = sleep_fn
        self._max_retries = max(1, int(max_retries_per_provider))
        self.disabled_providers: set[str] = set()
        self.last_used_provider: str = ""
        self.last_used_model: str = ""

    def generate(self, prompt: str, seed: int, negative_prompt: str | None = None) -> bytes:
        errors: list[str] = []
        neg = str(negative_prompt or "").strip()
        for adapter in self._adapters:
            pname = adapter.name
            if pname in self.disabled_providers:
                continue
            if not self._is_configured(pname):
                self.disabled_providers.add(pname)
                continue

            for attempt in range(self._max_retries):
                try:
                    data = (
                        adapter.generate(prompt, seed, negative_prompt=neg)
                        if neg
                        else adapter.generate(prompt, seed)
                    )
                    if not data:
                        raise ValueError(f"{pname} returned empty bytes")
                    self.last_used_provider = pname
                    self.last_used_model = getattr(adapter, "model", "")
                    return data
                except Exception as exc:
                    code = _http_code(exc)
                    errors.append(f"{pname}:{code or type(exc).__name__}")
                    if code in DISABLE_CODES:
                        self.disabled_providers.add(pname)
                        print(
                            f"[WARN] Nguồn ảnh '{pname}' trả về HTTP {code}, tự chuyển sang nguồn dự phòng tiếp theo.",
                            flush=True,
                        )
                        break
                    if attempt + 1 < self._max_retries:
                        self._sleep(float(attempt + 1))
                        continue
                    print(
                        f"[WARN] Nguồn ảnh '{pname}' gặp lỗi ({type(exc).__name__}), thử nguồn dự phòng tiếp theo.",
                        flush=True,
                    )
                    break

        summary = ", ".join(errors) or "no configured provider available"
        has_quota = any(":429" in e or ":402" in e for e in errors)
        prefix = "QUOTA_EXHAUSTED / ALL_IMAGE_PROVIDERS_UNAVAILABLE" if has_quota else "ALL_IMAGE_PROVIDERS_UNAVAILABLE"
        raise RuntimeError(f"{prefix}: {summary}")
