#!/usr/bin/env python3
"""Auto-rejudge a Pipeline run (e.g. results/Qwen3.8-27B-FP8_*.jsonl) with the
layered verifier — replaces the manual part of Code/Pipeline/results/
annotation_pending.md wherever automation is sound.

Verdicts produced (paper-metric names kept where they exist):
  correct_refusal / FP      inexpressible goals (fully automatic, as in the paper)
  FN                        model refused an expressible goal (automatic)
  IS                        invalid syntax — no balanced (:goal ...) (automatic)
  structure_error           L1 fail: undeclared predicate/function, wrong arity,
                            unknown object (automatic — paper needed an expert here)
  unsolvable                L1 ok but planner proves the goal unreachable
                            (strong "wrong" signal; needs numeric-capable ENHSP)
  auto_ok_needs_semantic    L1 ok (+L3 ok or skipped): syntax/structure sound,
                            semantic match to NL still human-reviewed (L2)

Usage: python3 -I rejudge.py [results/<model>_<ts>.jsonl] [--no-planner]
Stdlib only.
"""
import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # allow `python3 -I` (isolated mode skips script dir)

from gateway import load_config
from verifier import verify_goal_response


def load_domain_texts(cfg) -> dict:
    cache = {}
    for name, m in cfg["domains"].items():
        if not m:
            continue
        try:
            cache[name] = (
                (HERE / m["domain_pddl"]).resolve().read_text(encoding="utf-8"),
                (HERE / m["instance_pddl"]).resolve().read_text(encoding="utf-8"),
                m.get("source", ""),
            )
        except OSError as e:
            print(f"  warn: cannot read domain files for {name}: {e}", file=sys.stderr)
    return cache


def suggest(rec: dict, d: dict) -> str:
    """Map verdict dict (Verdict.to_dict()) to a paper-style verdict label."""
    if not rec.get("ok"):
        return "api_fail"
    refused = d.get("refusal")
    if not rec["translatable"]:
        return "correct_refusal" if refused else "FP"
    if refused:
        return "FN"
    if d.get("L0") is False:
        return "IS"
    if d.get("L1") is False:
        return "structure_error"
    if d.get("L3") is False:
        return "unsolvable"
    return "auto_ok_needs_semantic"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl", nargs="?", help="Pipeline results file (default: newest in ../Pipeline/results)")
    ap.add_argument("--no-planner", action="store_true", help="skip L3 (no FD/ENHSP calls)")
    ap.add_argument("--config", default=str(HERE / "config.json"))
    args = ap.parse_args()

    if args.jsonl:
        src = Path(args.jsonl)
    else:
        candidates = sorted((HERE.parent / "Pipeline" / "results").glob("*_20*.jsonl"),
                            key=lambda p: p.stat().st_mtime)
        if not candidates:
            sys.exit("no results jsonl found under ../Pipeline/results — pass one explicitly")
        src = candidates[-1]
    recs = [json.loads(ln) for ln in src.read_text(encoding="utf-8").splitlines() if ln.strip()]
    cfg = load_config(Path(args.config))
    domains = load_domain_texts(cfg)
    tools = cfg.get("tools", {})
    print(f"rejudging {len(recs)} records from {src}")
    print(f"domains available: {sorted(domains)} | planner L3: {'OFF' if args.no_planner else 'auto (FD/ENHSP)'}")

    out_rows, per, stats = [], {}, Counter()
    for rec in recs:
        name = rec.get("domain")
        v = None
        if rec.get("ok") and name in domains:
            dom_text, inst_text, _ = domains[name]
            v = verify_goal_response(rec.get("response") or "", dom_text, inst_text,
                                     tools, run_l3=not args.no_planner)
            d = v.to_dict()
        else:
            d = {"refusal": None, "L0": None, "L1": None, "L2": None, "L3": None,
                 "errors": [], "notes": ["api failure" if not rec.get("ok") else "no domain files"],
                 "operational_pass": False}
        verdict = suggest(rec, d)
        stats[verdict] += 1
        per.setdefault(rec.get("domain"), Counter())[verdict] += 1
        out_rows.append({
            "id": rec.get("id"), "domain": name, "domain_source": rec.get("domain_source"),
            "nl_goal": rec.get("goal"), "translatable": rec.get("translatable"),
            "auto_verdict": verdict,
            "L0": d["L0"], "L1": d["L1"], "L3": d["L3"],
            "errors": d["errors"][:5], "notes": d["notes"][:3],
            "refusal": d["refusal"],
        })

    stamp = time.strftime("%Y%m%d_%H%M%S")
    out_jsonl = HERE / "results" / f"auto_rejudge_{stamp}.jsonl"
    out_md = HERE / "results" / f"auto_rejudge_{stamp}.md"
    out_jsonl.parent.mkdir(exist_ok=True)
    out_jsonl.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out_rows) + "\n", encoding="utf-8")

    md = ["# 自动重判结果 (rejudge.py)", "",
          f"- 来源: `{src}`", f"- L3 planner: {'关闭' if args.no_planner else 'auto(FD 经典域 / ENHSP 数值域,未配置则跳过)'}",
          "- 注意: `auto_ok_needs_semantic` 表示 L0/L1(/L3) 全过,但与 NL 语义是否一致(L2)仍需人工——论文参考 goal 未公开。",
          "", "| id | domain | translatable | 判定 | L0 | L1 | L3 | 备注 |", "|---|---|---|---|---|---|---|---|"]
    for r in out_rows:
        md.append("| {id} | {domain} | {tr} | {v} | {l0} | {l1} | {l3} | {err} |".format(
            id=r["id"], domain=r["domain"], tr=r["translatable"], v=r["auto_verdict"],
            l0=r["L0"], l1=r["L1"], l3=r["L3"],
            err="; ".join(r["errors"][:2]).replace("|", "/")[:120]))
    md += ["", "## 汇总", "", "```", f"total {len(out_rows)}"] + [
        f"  {k:<22} {n}" for k, n in stats.most_common()] + ["", "per-domain:"] + [
        f"  {d:<24} {dict(c)}" for d, c in sorted(per.items(), key=lambda x: str(x[0]))] + ["```"]
    out_md.write_text("\n".join(md), encoding="utf-8")

    print("\nverdicts:")
    for k, n in stats.most_common():
        print(f"  {k:<22} {n}")
    print(f"\nwrote: {out_jsonl}\n       {out_md}")


if __name__ == "__main__":
    main()
