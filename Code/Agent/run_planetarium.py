#!/usr/bin/env python3
"""End-to-end Planetarium evaluation: NL -> LLM problem PDDL -> layered verdict.

Runs the logging.md Q2 loop on the Planetarium benchmark (145,918 problems):
translate the natural-language description into a full problem file, then score
with planetarium.evaluate():
    parseable  -> L0      solveable -> L3      equivalent -> L2 (graph iso)

Features:
  --workers N      thread pool for LLM calls + verification (default 4)
  --stratify N     equal-allocation sampling over domain x abstractness x size
                   buckets (default buckets: 2 domains x 4 abstract combos x 5
                   size ranges = 40; N/bucket, N must be a multiple of 40)
  --split test     only the canonical test parquet (train|test|all)
  --resume FILE    continue an interrupted run: skips items whose nl-md5 is
                   already in FILE and appends into it
  --repair         Rosa-style repair loop (<=3 LLM calls per item)

Usage:
  python3 run_planetarium.py --limit 20                 # smoke
  python3 run_planetarium.py --stratify 2000 --workers 8 --split test   # formal run
  python3 run_planetarium.py --stratify 2000 --workers 8 --resume results/planetarium_..._.jsonl

Needs: datasets (HF), planetarium package deps (pddl fork, rustworkx) for L2/L3;
Fast-Downward + VAL on PATH for L3 (downward_timeout_s in config.json caps it).
"""
import argparse
import glob
import hashlib
import json
import random
import sys
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                         # local modules
sys.path.insert(0, str(HERE.parent / "planetarium"))  # planetarium package

from gateway import Gateway, load_config          # noqa: E402
from repair_loop import run_with_repair           # noqa: E402
from translator import build_problem_prompt       # noqa: E402
from verifier import verify_problem_pair          # noqa: E402

SIZE_BUCKETS = [(0, 20), (20, 40), (40, 60), (60, 80), (80, float("inf"))]
WRITE_LOCK = threading.Lock()


def nl_md5(nl: str) -> str:
    return hashlib.md5(nl.encode("utf-8")).hexdigest()


def load_rows(cfg, domain: str | None, split: str):
    import datasets  # heavy import only here

    snapshot = Path(cfg["paths"]["planetarium_data"]) / "planetarium-hf"
    data_dir = snapshot / "data"
    if split == "all":
        files = sorted(glob.glob(str(data_dir / "*.parquet")))
    else:
        files = sorted(glob.glob(str(data_dir / f"{split}-*.parquet")))
    if not files:
        sys.exit(f"no parquet under {data_dir} for split={split} — run Data/Planetarium/download.py first")
    ds = datasets.load_dataset("parquet", data_files=files, split="train")
    print(f"loaded {len(ds)} rows from {len(files)} file(s) (split={split})")

    cols = set(ds.column_names)
    pick = lambda cands: next((c for c in cands if c in cols), None)  # noqa: E731
    cols_map = {
        "nl": pick(["natural_language", "nl", "text", "description"]),
        "gt": pick(["problem_pddl", "problem"]),
        "domain": pick(["domain"]),
        "placeholder": pick(["is_placeholder"]),
    }
    missing = [k for k in ("nl", "gt") if cols_map[k] is None]
    if missing:
        sys.exit(f"could not detect columns {missing} in {ds.column_names}")
    if domain:
        ds = ds.filter(lambda r: r[cols_map["domain"]] == domain, num_proc=1)
    print(f"after domain filter: {len(ds)} rows")
    return ds, cols_map


def size_bucket(row, cols) -> str:
    total = row["init_num_propositions"] + row["goal_num_propositions"]
    for lo, hi in SIZE_BUCKETS:
        if lo <= total < hi:
            return f"{lo}-{hi if hi != float('inf') else 'inf'}"
    return "?"


def stratified_indices(ds, cols, n_total: int, seed: int) -> list[int]:
    """Equal allocation over domain x (init,goal abstractness) x size bucket."""
    buckets: dict[tuple, list[int]] = defaultdict(list)
    for i, row in enumerate(ds):
        key = (row[cols["domain"]], bool(row["init_is_abstract"]),
               bool(row["goal_is_abstract"]), size_bucket(row, cols))
        buckets[key].append(i)
    keys = sorted(buckets)
    per_bucket = n_total // len(keys)
    if n_total % len(keys):
        print(f"note: {n_total} not divisible by {len(keys)} buckets; "
              f"allocating {per_bucket}/bucket = {per_bucket * len(keys)} items")
    rng = random.Random(seed)
    chosen = []
    for key in keys:
        pool = buckets[key]
        rng.shuffle(pool)
        take = min(per_bucket, len(pool))
        chosen.extend(pool[:take])
        if take < per_bucket:
            print(f"warning: bucket {key} has only {len(pool)} rows (< {per_bucket})")
    rng.shuffle(chosen)
    print(f"stratified sample: {len(chosen)} items over {len(keys)} buckets "
          f"({per_bucket}/bucket)")
    return chosen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="first N rows (smoke)")
    ap.add_argument("--stratify", type=int, default=None, help="stratified sample of N items")
    ap.add_argument("--domain", choices=["blocksworld", "gripper"], default=None)
    ap.add_argument("--split", choices=["train", "test", "all"], default="all")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--no-solve", action="store_true", help="skip L3 (no FD call); L2-only")
    ap.add_argument("--repair", action="store_true", help="enable the repair loop")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--resume", default=None, help="jsonl of an interrupted run to continue")
    ap.add_argument("--config", default=str(HERE / "config.json"))
    args = ap.parse_args()

    cfg = load_config(Path(args.config))
    gw = Gateway(cfg)
    tools = cfg.get("tools", {})
    ds, cols = load_rows(cfg, args.domain, args.split)

    if args.stratify:
        indices = stratified_indices(ds, cols, args.stratify, args.seed)
    else:
        indices = list(range(min(args.limit or 20, len(ds))))

    # ---- resume support
    done_md5: set[str] = set()
    if args.resume:
        out_jsonl = Path(args.resume)
        if out_jsonl.is_file():
            for ln in out_jsonl.read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    try:
                        done_md5.add(json.loads(ln)["nl_md5"])
                    except (json.JSONDecodeError, KeyError):
                        continue
            print(f"resume: {len(done_md5)} items already done in {out_jsonl}")
        else:
            sys.exit(f"--resume file not found: {out_jsonl}")
    else:
        stamp = time.strftime("%Y%m%d_%H%M%S")
        safe_model = cfg["api"]["model"].replace("/", "_")
        out_jsonl = Path(cfg["paths"]["results_dir"]) / f"planetarium_{safe_model}_{stamp}.jsonl"
        out_jsonl.parent.mkdir(parents=True, exist_ok=True)

    todo = [i for i in indices if nl_md5(ds[i][cols["nl"]]) not in done_md5]
    print(f"plan: {len(todo)} to run ({len(done_md5)} skipped as done) | "
          f"workers={args.workers} repair={args.repair} solve(L3)={not args.no_solve}")
    print(f"output: {out_jsonl}")

    stats: Counter = Counter()
    by_group: dict = defaultdict(Counter)
    repair_stats = Counter()
    stats_lock = threading.Lock()

    def verify_fn(response: str, gt: str, domain_key: str, placeholder: bool):
        return verify_problem_pair(gt, response, domain_key, tools,
                                   check_solveable=not args.no_solve,
                                   is_placeholder=placeholder if placeholder is not None else True)

    def work(item_no: int, row_idx: int):
        row = ds[row_idx]
        nl, gt = row[cols["nl"]], row[cols["gt"]]
        domain_key = row.get(cols["domain"]) if cols.get("domain") else "blocksworld"
        placeholder = bool(row[cols["placeholder"]]) if cols.get("placeholder") else True
        group = (domain_key, f"init{'A' if row['init_is_abstract'] else 'E'}"
                             f"_goal{'A' if row['goal_is_abstract'] else 'E'}",
                 size_bucket(row, cols))

        prompt = build_problem_prompt(domain_text_for(domain_key, cfg), nl)
        t0 = time.monotonic()
        if args.repair:
            trace = run_with_repair(
                chat=gw.chat, first_prompt=prompt, mode="problem",
                max_attempts=cfg.get("repair", {}).get("max_attempts", 3),
                item_id=f"{domain_key}/{row_idx}",
                verify=lambda resp: verify_fn(resp, gt, domain_key, placeholder),
            )
            v = trace.final_verdict
            n_calls = trace.n_llm_calls
        else:
            resp = gw.chat(prompt)
            n_calls = 1
            v = verify_fn(resp, gt, domain_key, placeholder).to_dict()
        wall = round(time.monotonic() - t0, 1)

        rec = {"idx": row_idx, "name": row.get("name"), "domain": domain_key,
               "group": "/".join(map(str, group)), "nl_md5": nl_md5(nl),
               "nl_head": nl[:300], "gt_chars": len(gt),
               "verdict": v, "n_llm_calls": n_calls, "wall_s": wall}
        with stats_lock:
            stats["n"] += 1
            stats["parseable"] += bool(v.get("L0"))
            stats["equivalent"] += bool(v.get("L2"))
            stats["l3_checked"] += v.get("L3") is not None
            stats["solveable"] += bool(v.get("L3"))
            stats["repair_recovered"] += (args.repair and n_calls > 1 and v.get("L0") is True)
            by_group[group]["n"] += 1
            by_group[group]["parseable"] += bool(v.get("L0"))
            by_group[group]["equivalent"] += bool(v.get("L2"))
            repair_stats[v.get("operational_pass")] += 1
            with WRITE_LOCK:
                with out_jsonl.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    t_start = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {ex.submit(work, k, i): i for k, i in enumerate(todo)}
        for fut in as_completed(futures):
            i = futures[fut]
            try:
                r = fut.result()
                v = r["verdict"]
                print(f"  [{stats['n']:>5}/{len(todo)}] {r['domain']:<12} {r['group']:<22} "
                      f"L0={v.get('L0')} L2={v.get('L2')} L3={v.get('L3')} "
                      f"calls={r['n_llm_calls']} {r['wall_s']}s", flush=True)
            except Exception as e:
                print(f"  [?] item {i} FAILED: {type(e).__name__}: {e}", flush=True)

    dt = time.monotonic() - t_start
    write_summary(out_jsonl, stats, by_group, repair_stats, dt, args, cfg, len(todo))
    print(f"done: {len(todo)} items in {dt/60:.1f} min "
          f"({dt / max(len(todo), 1):.1f}s/item)\nwrote: {out_jsonl}")


def write_summary(out_jsonl, stats, by_group, repair_stats, dt, args, cfg, planned):
    n = max(stats["n"], 1)
    lines = ["# Planetarium run summary", "",
             f"- model: `{cfg['api']['model']}` | workers={args.workers} | repair={args.repair} "
             f"| solve(L3)={not args.no_solve} | split={args.split} | seed={args.seed}",
             f"- planned {planned}, completed {stats['n']}, wall {dt/60:.1f} min "
             f"({dt/max(stats['n'],1):.1f}s/item)",
             f"- **L0 parseable : {stats['parseable']}/{n} = {stats['parseable']/n:.1%}**",
             f"- **L2 equivalent: {stats['equivalent']}/{n} = {stats['equivalent']/n:.1%}**",
             f"- L3 solveable : {stats['solveable']}/{max(stats['l3_checked'],1)} "
             f"= {stats['solveable']/max(stats['l3_checked'],1):.1%} (checked {stats['l3_checked']})",
             f"- operational pass: {repair_stats.get(True, 0)}/{n}"]
    if args.repair:
        lines.append(f"- repair-recovered L0 (calls>1 → parseable): {stats['repair_recovered']}")
    lines += ["", "## 分层明细(域 × 抽象组合 × 规模)", "",
              "| domain | abstract | size(props) | n | L0% | L2% |", "|---|---|---|---|---|---|"]
    for g, c in sorted(by_group.items(), key=lambda x: str(x[0])):
        lines.append(f"| {g[0]} | {g[1]} | {g[2]} | {c['n']} "
                     f"| {c['parseable']/max(c['n'],1):.0%} | {c['equivalent']/max(c['n'],1):.0%} |")
    out_jsonl.with_suffix(".summary.md").write_text("\n".join(lines), encoding="utf-8")


_DOMAIN_CACHE: dict = {}


def domain_text_for(domain_key: str, cfg) -> str:
    if domain_key in _DOMAIN_CACHE:
        return _DOMAIN_CACHE[domain_key]
    try:
        import planetarium
        text = planetarium.DOMAINS.get(domain_key) or planetarium.DOMAINS.get(domain_key.replace("_", "-")) or ""
    except Exception:
        text = ""
    if not text:
        f = HERE.parent / "planetarium" / "planetarium" / "domains" / f"{domain_key}.pddl"
        text = f.read_text(encoding="utf-8") if f.is_file() else ""
    _DOMAIN_CACHE[domain_key] = text
    return text


if __name__ == "__main__":
    main()
