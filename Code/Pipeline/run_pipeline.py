#!/usr/bin/env python3
"""Reproduction pipeline for arXiv:2609.18731 (Balyo, Chrpa & Youngblood, 2026).

Calls an OpenAI-compatible endpoint (IAH LLM gateway / vLLM / Ollama / ...) with
the paper's Figure 1 prompt template for every benchmark goal. IPC domains use
stock pddl-instances files; the paper's game domains (FPS / RTS) are unpublished
so PROXY domains built from the paper's one-line descriptions are used instead
(recorded per-call as domain_source in the output). city_building has no goals
in the appendix and no mapping.

Usage:
  python3 -I run_pipeline.py --dry-run              # render prompts, no API calls
  python3 -I run_pipeline.py --limit 5              # calibration run (5 calls)
  python3 -I run_pipeline.py                        # full run
Credentials come from .env (IAH_API_KEY / IAH_BASE_URL / IAH_MODEL / IAH_CA_CERT).
TLS: the gateway uses the lab's internal CA — we pin the leaf certificate as the
trust anchor instead of disabling verification. Stdlib only.
"""
import argparse
import json
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_config():
    cfg = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
    for rel in ("benchmark_json", "prompt_template"):
        p = (HERE / cfg["paths"][rel]).resolve()
        if not p.is_file():
            sys.exit(f"missing file: {p}")
        cfg["paths"][rel] = p
    cfg["paths"]["results_dir"] = (HERE / cfg["paths"]["results_dir"]).resolve()

    env_path = HERE / cfg["paths"].get("env_file", ".env")
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            v = v.split(" #")[0].strip().strip("'\"")
            k = k.strip()
            if k == "IAH_API_KEY":
                cfg["api"]["api_key"] = v
            elif k == "IAH_BASE_URL":
                cfg["api"]["base_url"] = v
            elif k == "IAH_MODEL":
                cfg["api"]["model"] = v
            elif k == "IAH_CA_CERT":
                ca = (HERE / v).resolve()
                cfg["api"]["ca_cert"] = str(ca) if ca.is_file() else None

    if cfg["api"]["api_key"].startswith("TO_BE_FILLED"):
        sys.exit("no IAH_API_KEY found (missing .env?)")
    return cfg


def load_template(path):
    """Extract the verbatim template block between the dashed marker lines."""
    parts = path.read_text(encoding="utf-8").splitlines()
    markers = [i for i, ln in enumerate(parts) if set(ln.strip()) == {"-"} and len(ln.strip()) >= 40]
    if len(markers) < 2:
        sys.exit("could not locate template block (dashed markers) in prompt_template.txt")
    return "\n".join(parts[markers[0] + 1 : markers[-1]])


def extract_objects_block(instance_pddl):
    """Return the text of the (:objects ...) block, preserving typed groups.
    Comment lines (; ...) are stripped first so the block itself is matched."""
    src = Path(instance_pddl).read_text(encoding="utf-8")
    src = "\n".join(ln for ln in src.splitlines() if not ln.lstrip().startswith(";"))
    m = re.search(r"\(:objects\b", src)
    if not m:
        raise ValueError(f"no (:objects ...) block in {instance_pddl}")
    depth = 0
    for i, ch in enumerate(src[m.start():], m.start()):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return src[m.start() : i + 1].strip()
    raise ValueError(f"unbalanced parentheses in {instance_pddl}")


def build_inputs(cfg, template):
    """One rendered prompt per benchmark goal that has a domain mapping."""
    bench = json.loads(cfg["paths"]["benchmark_json"].read_text(encoding="utf-8"))
    domain_cache, items, skipped = {}, [], []
    for g in bench["goals"]:
        d = g["domain"]
        if d not in domain_cache:
            mapping = cfg["domains"].get(d)
            if mapping is None:
                domain_cache[d] = None
            else:
                dom_src = (HERE / mapping["domain_pddl"]).resolve()
                ins_src = (HERE / mapping["instance_pddl"]).resolve()
                domain_cache[d] = (
                    dom_src.read_text(encoding="utf-8"),
                    extract_objects_block(ins_src),
                    mapping.get("source", "unspecified"),
                )
        if domain_cache[d] is None:
            skipped.append({"id": g["id"], "domain": d, "reason": "no domain model available"})
            continue
        dom_text, obj_text, source = domain_cache[d]
        prompt = template.replace("{domain}", dom_text).replace("{objects}", obj_text).replace("{human_goal}", g["goal"])
        items.append({**g, "prompt": prompt, "domain_source": source})
    return items, skipped


def make_ssl_context(api):
    if api.get("ca_cert"):
        return ssl.create_default_context(cafile=api["ca_cert"])
    return None  # system default


def call_api(api, ctx, prompt):
    url = api["base_url"].rstrip("/") + "/chat/completions"
    payload = {
        "model": api["model"],
        "messages": [{"role": "user", "content": prompt}],
        "temperature": api["temperature"],
        "max_tokens": api["max_tokens"],
    }
    payload.update(api.get("extra_body") or {})
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api['api_key']}"},
        method="POST",
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=api["timeout_s"], context=ctx) as r:
            body = json.loads(r.read().decode("utf-8"))
        latency = time.monotonic() - t0
        choice = body["choices"][0]["message"]["content"]
        return {"ok": True, "latency_s": round(latency, 2), "response": choice, "usage": body.get("usage"), "error": None}
    except urllib.error.HTTPError as e:
        return {"ok": False, "latency_s": round(time.monotonic() - t0, 2), "response": None, "usage": None, "error": f"HTTP {e.code}: {e.read()[:300].decode('utf-8', 'ignore')}"}
    except Exception as e:  # timeout, connection, malformed JSON, ...
        return {"ok": False, "latency_s": round(time.monotonic() - t0, 2), "response": None, "usage": None, "error": f"{type(e).__name__}: {e}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="render prompts only, no API calls")
    ap.add_argument("--limit", type=int, default=None, help="only run the first N items (calibration)")
    args = ap.parse_args()

    cfg = load_config()
    template = load_template(cfg["paths"]["prompt_template"])
    items, skipped = build_inputs(cfg, template)

    src_count = {}
    for it in items:
        src_count[it["domain_source"]] = src_count.get(it["domain_source"], 0) + 1
    print(f"benchmark goals: {len(items) + len(skipped)} | runnable: {len(items)} | skipped: {len(skipped)}")
    per_dom = {}
    for it in items:
        per_dom[it["domain"]] = per_dom.get(it["domain"], 0) + 1
    for d, n in sorted(per_dom.items()):
        print(f"  {d}: {n} calls")
    for s, n in sorted(src_count.items()):
        print(f"  domain_source [{s}]: {n} calls")
    chars = [len(it["prompt"]) for it in items]
    print(f"prompt size: min={min(chars)/1024:.1f}KB avg={sum(chars)/len(chars)/1024:.1f}KB max={max(chars)/1024:.1f}KB (~{int(sum(chars)/len(chars)/4)} tokens avg)")

    out_dir = cfg["paths"]["results_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        d = out_dir / "dryrun"
        d.mkdir(exist_ok=True)
        for it in items:
            (d / f"{it['id']:02d}_{it['domain']}.txt").write_text(it["prompt"], encoding="utf-8")
        (d / "skipped.json").write_text(json.dumps(skipped, indent=2), encoding="utf-8")
        print(f"dry-run: rendered prompts -> {d}")
        return

    api = cfg["api"]
    ctx = make_ssl_context(api)
    run_items = items[: args.limit] if args.limit else items
    stamp = time.strftime("%Y%m%d_%H%M%S")
    safe_model = api["model"].replace("/", "_")
    out_file = out_dir / f"{safe_model}_{stamp}.jsonl"
    print(f"calling {api['model']} @ {api['base_url']} (ca pinned: {bool(api['ca_cert'])}) | concurrency={api['concurrency']} | {len(run_items)} calls -> {out_file}")

    def work(it):
        for attempt in range(api["retries"] + 1):
            res = call_api(api, ctx, it["prompt"])
            if res["ok"]:
                break
            time.sleep(2 * (attempt + 1))
        rec = {k: it[k] for k in ("id", "domain", "domain_source", "goal", "translatable")}
        rec.update(model=api["model"], prompt_chars=len(it["prompt"]), **res)
        with out_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"  [{rec['id']:>3}] {it['domain']:<22} {'ok' if res['ok'] else 'FAIL'} {res['latency_s']:>6.1f}s", flush=True)
        return rec

    t0 = time.monotonic()
    with ThreadPoolExecutor(max_workers=api["concurrency"]) as ex:
        list(ex.map(work, run_items))
    dt = time.monotonic() - t0
    print(f"done: {len(run_items)} calls in {dt:.1f}s ({dt / len(run_items):.1f}s/call avg wall)")
    print(f"next: python3 -I {HERE / 'evaluate.py'} {out_file}")


if __name__ == "__main__":
    main()
