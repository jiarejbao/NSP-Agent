#!/usr/bin/env python3
"""IAH LLM gateway client for the NSP-Agent (stdlib only).

Refactored from Code/Pipeline/run_pipeline.py so the other Agent modules can
`from gateway import Gateway`. Same behaviour: .env credentials, pinned internal
CA, Qwen thinking-mode disabled via extra_body.
"""
import json
import re
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent


def parse_env(path: Path) -> dict:
    out = {}
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.split(" #")[0].strip().strip("'\"")
    return out


def load_config(config_path: Path | None = None) -> dict:
    """Load config.json, resolve relative paths, merge .env credentials."""
    cfg = json.loads((config_path or HERE / "config.json").read_text(encoding="utf-8"))
    for key, rel in list(cfg.get("paths", {}).items()):
        if isinstance(rel, str) and not rel.startswith("_"):
            p = (HERE / rel).resolve()
            cfg["paths"][key] = p
    cfg["paths"].pop("_doc", None)

    env = parse_env(Path(cfg["paths"]["env_file"]))
    api = cfg["api"]
    if env.get("IAH_API_KEY"):
        api["api_key"] = env["IAH_API_KEY"]
    if env.get("IAH_BASE_URL"):
        api["base_url"] = env["IAH_BASE_URL"]
    if env.get("IAH_MODEL"):
        api["model"] = env["IAH_MODEL"]
    if env.get("IAH_CA_CERT"):
        ca = (Path(cfg["paths"]["env_file"]).parent / env["IAH_CA_CERT"]).resolve()
        api["ca_cert"] = str(ca) if ca.is_file() else None
    if str(api.get("api_key", "")).startswith("TO_BE_FILLED"):
        raise SystemExit("no IAH_API_KEY found (check paths.env_file / .env)")
    return cfg


def ssl_context(api: dict) -> ssl.SSLContext | None:
    if api.get("ca_cert"):
        return ssl.create_default_context(cafile=api["ca_cert"])
    return None  # system default


class Gateway:
    """Thin OpenAI-compatible client. call() returns the raw result dict,
    chat() returns just the message text (raises on failure)."""

    def __init__(self, cfg: dict):
        self.api = cfg["api"]
        self.ctx = ssl_context(self.api)

    def call(self, prompt: str, max_tokens: int | None = None) -> dict:
        api = self.api
        payload = {
            "model": api["model"],
            "messages": [{"role": "user", "content": prompt}],
            "temperature": api["temperature"],
            "max_tokens": max_tokens or api["max_tokens"],
        }
        payload.update(api.get("extra_body") or {})
        req = urllib.request.Request(
            api["base_url"].rstrip("/") + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api['api_key']}"},
            method="POST",
        )
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=api["timeout_s"], context=self.ctx) as r:
                body = json.loads(r.read().decode("utf-8"))
            choice = body["choices"][0]["message"]["content"]
            return {"ok": True, "latency_s": round(time.monotonic() - t0, 2),
                    "response": choice, "usage": body.get("usage"), "error": None}
        except urllib.error.HTTPError as e:
            return {"ok": False, "latency_s": round(time.monotonic() - t0, 2), "response": None,
                    "usage": None, "error": f"HTTP {e.code}: {e.read()[:300].decode('utf-8', 'ignore')}"}
        except Exception as e:
            return {"ok": False, "latency_s": round(time.monotonic() - t0, 2), "response": None,
                    "usage": None, "error": f"{type(e).__name__}: {e}"}

    def chat(self, prompt: str, max_tokens: int | None = None, retries: int | None = None) -> str:
        attempts = self.api["retries"] if retries is None else retries
        for attempt in range(attempts + 1):
            res = self.call(prompt, max_tokens=max_tokens)
            if res["ok"]:
                return res["response"]
            time.sleep(2 * (attempt + 1))
        raise RuntimeError(f"LLM call failed after {attempts + 1} attempts: {res['error']}")


THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


def strip_fences(text: str) -> str:
    """Remove <think> blocks and markdown code fences (same as Pipeline/evaluate.py)."""
    text = THINK_RE.sub("", text or "").strip()
    m = re.search(r"```(?:\w*)\s*\n(.*?)```", text, re.DOTALL)
    out = m.group(1) if m else text
    return THINK_RE.sub("", out).strip()
