"""Shared Phase 2 configuration and structured Gemini REST client with auto-fallback."""
import gc
import hashlib
import http.client
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
# Free-tier quality pool ordered fast-first so healthy Flash models answer immediately
DEFAULT_SCRIPT_WRITER_MODELS = (
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.1-flash-lite",
    "gemini-4-hydrogen",
)
# Cross-critique pool (kept distinct from DEFAULT_SCRIPT_WRITER_MODELS[0])
DEFAULT_SCRIPT_CRITIC_MODELS = (
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.1-flash-lite",
    "gemini-4-hydrogen",
)
# High-throughput pool (~15 RPM / 250K TPM / 500 RPD on flash-lite)
DEFAULT_STORYBOARD_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash",
)
DEFAULT_SEO_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash",
)
DEFAULT_SCRIPT_WRITER_MODEL = DEFAULT_SCRIPT_WRITER_MODELS[0]
DEFAULT_STORYBOARD_MODEL = DEFAULT_STORYBOARD_MODELS[0]
SCRIPT_WRITER_MODEL = DEFAULT_SCRIPT_WRITER_MODEL
STORYBOARD_MODEL = DEFAULT_STORYBOARD_MODEL
GEMINI_FALLBACK_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-flash-lite-latest",
)
_KEY_PARAM_RE = re.compile(r"([?&](?:key|api_key|token)=)[^&\s]+", re.IGNORECASE)
_RPD_ERROR_RE = re.compile(r"per\s*day|perday|daily|rpd|requestsperday", re.IGNORECASE)
_MODEL_COOLDOWN_UNTIL: dict[str, float] = {}
_COOLDOWN_RPM_SEC = 60.0
_COOLDOWN_RPD_SEC = 1800.0
_COOLDOWN_503_SEC = 30.0
_COOLDOWN_TIMEOUT_SEC = 300.0
_COOLDOWN_404_SEC = 3600.0
_RATE_WINDOW_SLEEP_SEC = 13.0
_GEMINI_REQUEST_TIMEOUT_SEC = 30.0


class HttpJsonError(RuntimeError):
    """HTTP error raised by post_json with status code and sanitized response body."""

    def __init__(self, code: int, message: str, body: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.body = body


def sanitize_url(url: str) -> str:
    return _KEY_PARAM_RE.sub(r"\1REDACTED", str(url or ""))


def normalize_gemini_model(raw: str | None) -> str:
    val = str(raw or "").strip()
    while val.lower().startswith("models/"):
        val = val[7:].strip()
    return val or DEFAULT_GEMINI_MODEL


def env(name, default=""):
    value = os.environ.get(name)
    if value is not None:
        return value.strip()
    path = ROOT / ".env"
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() == name:
                return value.strip().strip('"').strip("'")
    return default


def load_voice_profile(max_chars: int = 1800) -> str:
    """Load channel brand voice guidelines from config/voice.md (safe empty fallback)."""
    path = ROOT / "config" / "voice.md"
    if not path.is_file():
        return ""
    try:
        text = path.read_text(encoding="utf-8-sig").strip()
    except OSError:
        return ""
    return text[:max_chars].strip()


def get_gemini_model() -> str:
    raw = env("GEMINI_MODEL") or env("GEMINI_TEXT_MODEL") or DEFAULT_GEMINI_MODEL
    return normalize_gemini_model(raw)


def _parse_model_list(raw: str, defaults: tuple[str, ...]) -> list[str]:
    source = [p.strip() for p in str(raw or "").split(",") if p.strip()] or list(defaults)
    out: list[str] = []
    for item in source:
        norm = normalize_gemini_model(item)
        if norm and norm not in out:
            out.append(norm)
    return out


def get_script_writer_models() -> list[str]:
    """Ordered model pool for Step A (Vietnamese writer)."""
    raw = env("SCRIPT_WRITER_MODELS") or env("SCRIPT_WRITER_MODEL")
    if raw:
        return _parse_model_list(raw, DEFAULT_SCRIPT_WRITER_MODELS)
    models = list(DEFAULT_SCRIPT_WRITER_MODELS)
    custom = env("GEMINI_MODEL") or env("GEMINI_TEXT_MODEL")
    if custom:
        norm = normalize_gemini_model(custom)
        if norm and norm != DEFAULT_GEMINI_MODEL:
            models = [norm, *[m for m in models if m != norm]]
    return models


def get_script_critic_models() -> list[str]:
    """Ordered model pool for Step A.5 (Critic cross-check — reversed writer pool when unset)."""
    raw = env("CRITIC_MODELS") or env("SCRIPT_CRITIC_MODELS")
    if raw:
        return _parse_model_list(raw, DEFAULT_SCRIPT_CRITIC_MODELS)
    writer_pool = get_script_writer_models()
    return list(reversed(writer_pool)) if len(writer_pool) >= 2 else list(DEFAULT_SCRIPT_CRITIC_MODELS)


def get_storyboard_models() -> list[str]:
    """Ordered model pool for Step B (technical storyboard & English prompts)."""
    raw = env("STORYBOARD_MODELS") or env("STORYBOARD_MODEL")
    return _parse_model_list(raw, DEFAULT_STORYBOARD_MODELS)


def get_seo_models() -> list[str]:
    """Ordered model pool for SEO metadata generation (preserves 20 RPD writer quota)."""
    raw = env("SEO_MODELS")
    return _parse_model_list(raw, DEFAULT_SEO_MODELS)


def get_vision_qa_models() -> list[str]:
    """Ordered model pool for automated Vision QA (defaults to high-RPD STORYBOARD_MODELS)."""
    raw = env("VISION_QA_MODELS")
    if raw:
        return _parse_model_list(raw, DEFAULT_STORYBOARD_MODELS)
    return get_storyboard_models()


def get_script_writer_model() -> str:
    """Backward-compatible single model helper for Step A."""
    return get_script_writer_models()[0]


def get_storyboard_model() -> str:
    """Backward-compatible single model helper for Step B."""
    return get_storyboard_models()[0]


def reset_model_cooldowns() -> None:
    """Clear in-memory model cooldown tracking (used by unit tests)."""
    _MODEL_COOLDOWN_UNTIL.clear()


def _cooldown_seconds_for_error(code: int, exc: Exception) -> float:
    if code == 429:
        detail = f"{getattr(exc, 'body', '')} {exc}"
        return _COOLDOWN_RPD_SEC if _RPD_ERROR_RE.search(detail) else _COOLDOWN_RPM_SEC
    if code == 503:
        return _COOLDOWN_503_SEC
    if code == 404:
        return _COOLDOWN_404_SEC
    return 0.0


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def seed(value):
    return int(digest(value)[:8], 16) & 0x7fffffff


def safe_name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", value):
        raise ValueError(f"Invalid identifier: {value!r}")
    return value


def safe_replace_file(src: Path, dst: Path, retries: int = 4, base_delay: float = 0.2) -> None:
    """Replace `dst` with `src` resiliently on Windows even when a reader holds `dst` open without FILE_SHARE_DELETE."""
    src_p = Path(src)
    dst_p = Path(dst)
    dst_p.parent.mkdir(parents=True, exist_ok=True)
    last_exc: PermissionError | None = None
    for attempt in range(max(1, retries)):
        try:
            src_p.replace(dst_p)
            return
        except PermissionError as exc:
            last_exc = exc
            gc.collect()
            if attempt + 1 < retries:
                time.sleep(base_delay * (attempt + 1))
    # Fallback on Windows when an active reader (e.g., browser <video> FileResponse) blocks DELETE/rename
    # but permits FILE_SHARE_WRITE stream overwrite.
    try:
        shutil.copyfile(src_p, dst_p)
        src_p.unlink(missing_ok=True)
        return
    except OSError:
        if last_exc is not None:
            raise last_exc
        raise


def atomic_json(path, data):
    path_p = Path(path)
    path_p.parent.mkdir(parents=True, exist_ok=True)
    pending = path_p.with_suffix(".json.part")
    pending.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    safe_replace_file(pending, path_p)


def post_json(url, payload, headers, timeout: float | None = None):
    request = urllib.request.Request(
        url,
        json.dumps(payload).encode(),
        {"Content-Type": "application/json", **headers},
        method="POST",
    )
    eff_timeout = (
        float(timeout)
        if timeout is not None
        else (_GEMINI_REQUEST_TIMEOUT_SEC if "generativelanguage.googleapis.com" in str(url) else 120.0)
    )
    try:
        with urllib.request.urlopen(request, timeout=eff_timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="ignore")[:600].strip()
        except Exception:
            pass
        safe_u = sanitize_url(url)
        detail = f"HTTP Error {exc.code}: {exc.reason} ({safe_u})"
        if body:
            detail = f"{detail} — {body}"
        raise HttpJsonError(exc.code, detail, body=body) from exc


def _strip_array_bounds(obj):
    if isinstance(obj, dict):
        return {k: _strip_array_bounds(v) for k, v in obj.items() if k not in {"minItems", "maxItems"}}
    if isinstance(obj, list):
        return [_strip_array_bounds(v) for v in obj]
    return obj


def _is_too_many_states_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    text = f"{getattr(exc, 'body', '')} {exc}".lower()
    return code == 400 and "too many states" in text


def _thinking_config_for_model(model: str) -> dict | None:
    name = normalize_gemini_model(model).lower()
    if "flash-lite" in name:
        return None
    if name.startswith(("gemini-4", "gemini-helium", "gemini-3.", "gemini-3-")):
        return {"thinkingLevel": "LOW"}
    return None


def _is_thinking_config_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    text = f"{getattr(exc, 'body', '')} {exc}".lower()
    return code == 400 and any(
        tok in text for tok in ("thinkingconfig", "thinkinglevel", "thinking level", "thinking is not supported")
    )


def record_usage(model, result, step):
    """Count each returned response, including invalid JSON that triggers a retry."""
    import sqlite3
    from contextlib import closing
    usage = result.get("usageMetadata") if isinstance(result, dict) else None
    if not isinstance(usage, dict):
        return
    fields = ("promptTokenCount", "candidatesTokenCount", "cachedContentTokenCount",
              "thoughtsTokenCount", "totalTokenCount")
    counts = [usage.get(key) for key in fields]
    if any(n is not None and (type(n) is not int or not 0 <= n < 2**63) for n in counts):
        return
    path = studio_db_path(ROOT)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path, timeout=2)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS token_usage(
                project TEXT, step TEXT, model TEXT, input INTEGER, output INTEGER,
                cached INTEGER, thoughts INTEGER, total INTEGER, created DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("INSERT INTO token_usage VALUES(?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)",
                       (os.getenv("STUDIO_PROJECT_SLUG", ""), step, model, *counts))
    except (OSError, sqlite3.Error):
        print("[WARN] Không ghi được thống kê token.", flush=True)


def read_json_safe(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def studio_db_path(root, *, allow_override=True):
    base = Path(root).resolve()
    override = os.environ.get("STUDIO_DB_PATH", "").strip() if allow_override else ""
    if override:
        return base / override
    current = base / "data" / "studio.db"
    legacy = base / "studio.db"
    return legacy if not current.is_file() and legacy.is_file() else current


def gemini_json(
    parts,
    schema,
    system_instruction: str | None = None,
    temperature: float | None = None,
    model: str | None = None,
    model_candidates: list[str] | None = None,
    exclude_models: list[str] | None = None,
    used_model_out: dict | None = None,
):
    import sys
    step = sys._getframe(1).f_code.co_name
    key = env("GEMINI_API_KEY")
    if not key:
        raise ValueError("GEMINI_API_KEY is required")

    # Resolve ordered candidate pool without unexpectedly injecting flash-lite when caller passes model_candidates.
    candidates: list[str] = []
    if model_candidates:
        raw_list = list(model_candidates)
    elif model:
        raw_list = [model, *GEMINI_FALLBACK_MODELS]
    else:
        raw_list = [get_gemini_model(), *GEMINI_FALLBACK_MODELS]
    for m in raw_list:
        if not m:
            continue
        norm = normalize_gemini_model(m)
        if norm not in candidates:
            candidates.append(norm)

    # Push excluded models (e.g. writer_model during cross-critique) to the end as last resort.
    if exclude_models:
        excluded = {normalize_gemini_model(m) for m in exclude_models if m}
        candidates = [m for m in candidates if m not in excluded] + [m for m in candidates if m in excluded]

    headers = {"x-goog-api-key": key}
    last_exc: Exception | None = None

    def _build_payload(schema_obj, chosen_model: str, *, include_thinking: bool = True):
        gen_cfg: dict = {"responseMimeType": "application/json"}
        if schema_obj is not None:
            gen_cfg["responseJsonSchema"] = schema_obj
        if temperature is not None:
            gen_cfg["temperature"] = float(temperature)
        if include_thinking:
            thinking_cfg = _thinking_config_for_model(chosen_model)
            if thinking_cfg is not None:
                gen_cfg["thinkingConfig"] = thinking_cfg
        body: dict = {
            "contents": [{"parts": parts}],
            "generationConfig": gen_cfg,
        }
        if system_instruction and str(system_instruction).strip():
            body["systemInstruction"] = {"parts": [{"text": str(system_instruction).strip()}]}
        return body

    def _parse_response(result, chosen_model: str):
        record_usage(chosen_model, result, step)
        try:
            return json.loads(
                "".join(
                    p["text"]
                    for p in result["candidates"][0]["content"]["parts"]
                    if "text" in p and not p.get("thought")
                )
            )
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            finish = ""
            try:
                finish = str(result["candidates"][0].get("finishReason") or "")
            except (KeyError, IndexError, TypeError, AttributeError):
                pass
            suffix = f" (finishReason={finish})" if finish else ""
            raise ValueError(f"Gemini ({chosen_model}) returned invalid structured JSON{suffix}") from exc

    def _attempt_with_schema_fallbacks(url: str, chosen_model: str, *, include_thinking: bool):
        try:
            return _parse_response(
                post_json(url, _build_payload(schema, chosen_model, include_thinking=include_thinking), headers),
                chosen_model,
            )
        except (HttpJsonError, urllib.error.HTTPError) as exc:
            if _is_too_many_states_error(exc):
                # 1) Retry without minItems/maxItems bounds
                try:
                    stripped = _strip_array_bounds(schema)
                    return _parse_response(
                        post_json(
                            url,
                            _build_payload(stripped, chosen_model, include_thinking=include_thinking),
                            headers,
                        ),
                        chosen_model,
                    )
                except (HttpJsonError, urllib.error.HTTPError) as exc2:
                    if not _is_too_many_states_error(exc2):
                        raise
                # 2) Fallback to pure JSON mode (caller validates structure in Python)
                return _parse_response(
                    post_json(url, _build_payload(None, chosen_model, include_thinking=include_thinking), headers),
                    chosen_model,
                )
            raise

    def _attempt_model(chosen_model: str):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{chosen_model}:generateContent"
        try:
            return _attempt_with_schema_fallbacks(url, chosen_model, include_thinking=True)
        except (HttpJsonError, urllib.error.HTTPError) as exc:
            if _is_thinking_config_error(exc):
                return _attempt_with_schema_fallbacks(url, chosen_model, include_thinking=False)
            raise

    def _record_success(chosen_model: str) -> None:
        if isinstance(used_model_out, dict):
            used_model_out["model"] = chosen_model
        print(f"[gemini_json] ok model={chosen_model}", flush=True)

    # Pass 1: skip cooled-down models immediately; on 429/503/404 set cooldown and rotate immediately.
    transient_exhausted = False
    for round_idx in range(2):
        attempted_any = False
        saw_short_transient = False
        now = time.monotonic()

        for idx, chosen_model in enumerate(candidates):
            until = _MODEL_COOLDOWN_UNTIL.get(chosen_model, 0.0)
            if now < until:
                if round_idx == 0 and (until - now) <= _COOLDOWN_RPM_SEC:
                    saw_short_transient = True
                print(f"[gemini_json] skip cooldown model={chosen_model}", flush=True)
                continue

            attempted_any = True
            try:
                out = _attempt_model(chosen_model)
                _record_success(chosen_model)
                return out
            except (HttpJsonError, urllib.error.HTTPError) as exc:
                last_exc = exc
                code = exc.code
                cd = _cooldown_seconds_for_error(code, exc)
                if cd > 0:
                    _MODEL_COOLDOWN_UNTIL[chosen_model] = time.monotonic() + cd
                    if code == 429:
                        kind = "429 RPD" if cd >= _COOLDOWN_RPD_SEC else "429"
                        print(f"[gemini_json] {kind} model={chosen_model} -> fallback next", flush=True)
                        if cd < _COOLDOWN_RPD_SEC:
                            saw_short_transient = True
                    elif code == 503:
                        print(f"[gemini_json] 503 model={chosen_model} -> fallback next", flush=True)
                        saw_short_transient = True
                    elif code == 404:
                        print(
                            f"[WARN] [gemini_json] 404 sai model_id hoặc không hỗ trợ '{chosen_model}', cooldown {int(cd)}s -> fallback next.",
                            flush=True,
                        )
                    continue
                if code in (500, 502, 504):
                    _MODEL_COOLDOWN_UNTIL[chosen_model] = time.monotonic() + _COOLDOWN_503_SEC
                    saw_short_transient = True
                    print(f"[gemini_json] {code} model={chosen_model} -> fallback next", flush=True)
                    continue
                raise
            except (TimeoutError, urllib.error.URLError, http.client.HTTPException, ConnectionError) as exc:
                last_exc = exc
                is_timeout = isinstance(exc, TimeoutError) or "timed out" in str(exc).lower()
                if is_timeout:
                    _MODEL_COOLDOWN_UNTIL[chosen_model] = time.monotonic() + _COOLDOWN_TIMEOUT_SEC
                    kind = "timeout"
                else:
                    _MODEL_COOLDOWN_UNTIL[chosen_model] = time.monotonic() + _COOLDOWN_503_SEC
                    saw_short_transient = True
                    kind = "network error"
                print(f"[gemini_json] {kind} model={chosen_model} -> fallback next", flush=True)
                continue
            except ValueError as exc:
                last_exc = exc
                _MODEL_COOLDOWN_UNTIL[chosen_model] = time.monotonic() + _COOLDOWN_503_SEC
                saw_short_transient = True
                print(f"[gemini_json] invalid JSON model={chosen_model} -> fallback next", flush=True)
                continue

        # One recovery round after waiting for the 5 RPM sliding window if all viable candidates hit 429/503.
        if round_idx == 0 and (saw_short_transient or (not attempted_any and candidates)):
            has_long_only = not saw_short_transient and all(
                (_MODEL_COOLDOWN_UNTIL.get(m, 0.0) - time.monotonic()) > _COOLDOWN_RPM_SEC for m in candidates
            )
            if not has_long_only:
                transient_exhausted = True
                print(
                    f"[gemini_json] all candidates rate-limited/unavailable -> sleep {int(_RATE_WINDOW_SLEEP_SEC)}s then retry once",
                    flush=True,
                )
                time.sleep(_RATE_WINDOW_SLEEP_SEC)
                # Clear only short RPM/503 cooldowns so the final recovery pass retries them.
                cutoff = time.monotonic() + _COOLDOWN_RPM_SEC
                for m in candidates:
                    if _MODEL_COOLDOWN_UNTIL.get(m, 0.0) <= cutoff:
                        _MODEL_COOLDOWN_UNTIL.pop(m, None)
                continue
        break

    if last_exc is not None:
        raise last_exc
    if transient_exhausted:
        raise RuntimeError(f"All Gemini candidate models are rate-limited: {candidates}")
    raise RuntimeError(f"All Gemini candidate models are in cooldown: {candidates}")


def test_gemini_connection(api_key: str | None = None, model: str | None = None) -> dict:
    """Free connectivity check via GET /v1beta/models + lightweight JSON ping (never returns key)."""
    key = (api_key or env("GEMINI_API_KEY") or "").strip()
    if not key:
        return {
            "ok": False,
            "model": normalize_gemini_model(model or get_gemini_model()),
            "message_vi": "Chưa cấu hình khóa dịch vụ Gemini.",
            "available_count": 0,
        }

    chosen = normalize_gemini_model(model or get_gemini_model())
    try:
        req = urllib.request.Request(
            "https://generativelanguage.googleapis.com/v1beta/models",
            headers={"x-goog-api-key": key},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        available = [
            m["name"].removeprefix("models/")
            for m in (data.get("models") or [])
            if "generateContent" in (m.get("supportedGenerationMethods") or [])
        ]
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")[:300]
        return {
            "ok": False,
            "model": chosen,
            "message_vi": f"Không xác thực được khóa Gemini (HTTP {exc.code}).",
            "detail": body,
            "available_count": 0,
        }
    except Exception as exc:
        return {
            "ok": False,
            "model": chosen,
            "message_vi": f"Không kết nối được máy chủ AI: {exc}",
            "available_count": 0,
        }

    # Lightweight structured ping on chosen model
    try:
        ping_url = f"https://generativelanguage.googleapis.com/v1beta/models/{chosen}:generateContent"
        ping_cfg: dict = {
            "responseMimeType": "application/json",
            "responseJsonSchema": {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]},
        }
        thinking_cfg = _thinking_config_for_model(chosen)
        if thinking_cfg is not None:
            ping_cfg["thinkingConfig"] = thinking_cfg
        ping_payload = {
            "contents": [{"parts": [{"text": "Return JSON with ok=true"}]}],
            "generationConfig": ping_cfg,
        }
        post_json(ping_url, ping_payload, {"x-goog-api-key": key})
        return {
            "ok": True,
            "model": chosen,
            "message_vi": f"Kết nối AI hoạt động tốt với model '{chosen}'.",
            "available_count": len(available),
        }
    except HttpJsonError as exc:
        return {
            "ok": False,
            "model": chosen,
            "message_vi": (
                f"Model '{chosen}' không còn khả dụng hoặc sai tên (HTTP {exc.code}). Hãy đổi sang '{DEFAULT_GEMINI_MODEL}'."
                if exc.code == 404
                else f"Model '{chosen}' phản hồi lỗi HTTP {exc.code}."
            ),
            "detail": exc.body[:300],
            "available_count": len(available),
        }


def object_schema(fields):
    return {"type": "object", "properties": fields, "required": list(fields)}


STRING = {"type": "string"}
STRINGS = {"type": "array", "items": STRING}
NUMBER = {"type": "number"}
MOTIONS = ["zoom_in", "zoom_out", "pan_left", "pan_right", "shake", "slow_zoom_in", "punch_in", "punch_shake", "arc_dolly_in"]
TRANSITIONS = ["cut", "fade", "smoothleft", "dissolve", "zoomin"]
