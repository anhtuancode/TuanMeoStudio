import base64
import re
from phase2_common import HttpJsonError, env, post_json
from .base import BaseImageAdapter

_ROTATE_CODES = {402, 403, 429}


def _cloudflare_accounts() -> list[tuple[str, str]]:
    accounts: list[tuple[str, str]] = []
    primary_acc, primary_tok = env("CLOUDFLARE_ACCOUNT_ID"), env("CLOUDFLARE_API_TOKEN")
    if primary_acc and primary_tok:
        accounts.append((primary_acc, primary_tok))
    raw_backups = env("CLOUDFLARE_BACKUP_ACCOUNTS")
    if raw_backups:
        for chunk in re.split(r"[,;\r\n]+", raw_backups):
            entry = chunk.strip()
            if not entry or ":" not in entry:
                continue
            acc, _, tok = entry.partition(":")
            acc_s, tok_s = acc.strip(), tok.strip()
            if acc_s and tok_s and (acc_s, tok_s) not in accounts:
                accounts.append((acc_s, tok_s))
    return accounts


class CloudflareAdapter(BaseImageAdapter):
    name = "cloudflare"
    model = "@cf/black-forest-labs/flux-1-schnell"

    def generate(self, prompt, seed, negative_prompt=None):
        accounts = _cloudflare_accounts()
        if not accounts:
            raise ValueError("Cloudflare account ID and token are required")
        neg = str(negative_prompt or "").strip()
        effective_prompt = prompt
        is_flux = "flux-1-schnell" in self.model
        if neg and is_flux and "avoid:" not in effective_prompt.lower():
            addition = f" Avoid: {neg}."
            if len(effective_prompt) + len(addition) <= 2048:
                effective_prompt = effective_prompt + addition
            else:
                room = 2048 - len(effective_prompt) - len(" Avoid: .")
                if room > 12:
                    trimmed = neg[:room].rsplit(",", 1)[0].strip()
                    if trimmed:
                        effective_prompt = f"{effective_prompt} Avoid: {trimmed}."
        if len(effective_prompt) > 2048:
            raise ValueError("Cloudflare FLUX prompt exceeds 2048 characters")
        payload = {"prompt": effective_prompt, "steps": 4}
        if not is_flux:
            payload["seed"] = seed
            if neg:
                payload["negative_prompt"] = neg

        last_exc: Exception | None = None
        for idx, (account, token) in enumerate(accounts):
            try:
                if getattr(self, 'before_send', None):
                    self.before_send(account)
                response = post_json(
                    f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{self.model}",
                    payload,
                    {"Authorization": f"Bearer {token}"},
                )
            except HttpJsonError as exc:
                last_exc = exc
                if exc.code in _ROTATE_CODES and idx + 1 < len(accounts):
                    continue
                raise
            if response.get("success") is False:
                raise ValueError("Cloudflare image generation failed")
            return base64.b64decode(response["result"]["image"], validate=True)
        if last_exc is not None:
            raise last_exc
        raise ValueError("Cloudflare image generation failed")


def _cf_get_json(url: str, token: str) -> tuple[int, dict]:
    import json
    import urllib.error
    import urllib.request

    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="ignore")
        try:
            return exc.code, json.loads(raw)
        except Exception:
            return exc.code, {"errors": [{"message": raw[:180]}]}
    except Exception as exc:
        return 0, {"errors": [{"message": f"{type(exc).__name__}: {exc}"}]}


def test_cloudflare_connection(env_map: dict[str, str] | None = None) -> dict:
    """Free GET check for primary + backup Cloudflare Workers AI tokens (never returns raw tokens)."""
    def _val(k: str) -> str:
        if env_map is not None and k in env_map:
            return str(env_map.get(k) or "").strip()
        return env(k)

    entries: list[tuple[str, str, str]] = []
    p_acc, p_tok = _val("CLOUDFLARE_ACCOUNT_ID"), _val("CLOUDFLARE_API_TOKEN")
    if p_acc and p_tok:
        entries.append(("Tài khoản chính", p_acc, p_tok))
    raw_b = _val("CLOUDFLARE_BACKUP_ACCOUNTS")
    if raw_b:
        for idx, chunk in enumerate(re.split(r"[,;\r\n]+", raw_b), 1):
            e = chunk.strip()
            if not e or ":" not in e:
                continue
            acc, _, tok = e.partition(":")
            if acc.strip() and tok.strip():
                entries.append((f"Dự phòng {idx}", acc.strip(), tok.strip()))

    if not entries:
        return {
            "ok": False,
            "active_count": 0,
            "total_count": 0,
            "distinct_accounts": 0,
            "message_vi": "Chưa cấu hình CLOUDFLARE_ACCOUNT_ID hoặc CLOUDFLARE_API_TOKEN.",
            "items": [],
        }

    items: list[dict] = []
    active_accounts: set[str] = set()
    for label, acc, tok in entries:
        st_u, d_u = _cf_get_json("https://api.cloudflare.com/client/v4/user/tokens/verify", tok)
        token_ok = st_u == 200 and bool(d_u.get("success"))
        if not token_ok:
            st_a, d_a = _cf_get_json(f"https://api.cloudflare.com/client/v4/accounts/{acc}/tokens/verify", tok)
            token_ok = st_a == 200 and bool(d_a.get("success"))
        st_ai, d_ai = _cf_get_json(
            f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/models/search?per_page=1", tok
        )
        ai_ok = st_ai == 200 and bool(d_ai.get("success"))
        ok = token_ok and ai_ok
        if ok:
            active_accounts.add(acc)
        err_msg = ""
        if not ok:
            errs = d_ai.get("errors") or d_u.get("errors") or []
            err_msg = str(errs[0].get("message") if errs and isinstance(errs[0], dict) else f"HTTP {st_ai or st_u}")
        items.append(
            {
                "label": label,
                "account_tail": acc[-4:],
                "token_tail": tok[-4:],
                "ok": ok,
                "status_code": st_ai if token_ok else st_u,
                "error": err_msg,
            }
        )

    active_count = sum(1 for it in items if it["ok"])
    distinct_count = len(active_accounts)
    if active_count == 0:
        msg = "Không có khóa Cloudflare Workers AI nào hoạt động. Kiểm tra lại token và quyền Workers AI."
    elif active_count > 1 and distinct_count == 1:
        msg = (
            f"Đã kết nối {active_count}/{len(items)} khóa Cloudflare — nhưng tất cả dùng chung 1 Account ID "
            f"(...{next(iter(active_accounts))[-4:]}), nên chỉ có 1 hạn mức 10.000 neurons/ngày."
        )
    else:
        msg = f"Kết nối tốt: {active_count}/{len(items)} khóa hoạt động trên {distinct_count} tài khoản Cloudflare riêng biệt."
    return {
        "ok": active_count > 0,
        "active_count": active_count,
        "total_count": len(items),
        "distinct_accounts": distinct_count,
        "message_vi": msg,
        "items": items,
    }
