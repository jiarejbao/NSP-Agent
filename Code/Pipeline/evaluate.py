#!/usr/bin/env python3
"""Automated scoring for arXiv:2609.18731 reproduction runs.

Implements the paper's fully-automated evaluation parts:
  - inexpressible goals (translatable=False): correct iff the response indicates
    the goal cannot be modelled (response starts with / contains
    "Goal cannot be expressed").
  - expressible goals: exact-match/manual review is NOT automatable here (the
    paper's reference goals are unpublished), so we report the automatable
    subset: FN (model refused an expressible goal), IS (invalid syntax:
    unbalanced parens / missing (:goal ...)), else "needs_manual_review".

Usage: python3 -I evaluate.py results/<model>_<ts>.jsonl
Stdlib only.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

REFUSAL_RE = re.compile(r"goal\s+cannot\s+be\s+expressed", re.IGNORECASE)


def strip_fences(text):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    m = re.search(r"```(?:\w*)\s*\n(.*?)```", text, re.DOTALL)
    out = (m.group(1) if m else text).strip()
    return re.sub(r"<think>.*?</think>", "", out, flags=re.DOTALL).strip()


def valid_goal_syntax(text):
    """Naive s-expression check: response must contain a (:goal ...) clause
    with balanced parentheses."""
    t = strip_fences(text)
    if "(:goal" not in t.replace(" ", "")[:20] and not t.lower().startswith("(:goal"):
        # allow leading commentary removed; look for the clause anywhere
        if "(:goal" not in t:
            return False
    opens = t.count("(") - t.count(")")
    return opens == 0 and t.count("(:goal") >= 1


def main(path):
    recs = [json.loads(ln) for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln.strip()]
    ok_recs = [r for r in recs if r.get("ok")]
    if not ok_recs:
        sys.exit("no successful API calls in this file")

    per, stats = {}, Counter()
    for r in ok_recs:
        t = strip_fences(r["response"] or "")
        refused = bool(REFUSAL_RE.search(t)) and not t.lstrip().startswith("(:goal")
        if not r["translatable"]:
            verdict = "correct_refusal" if refused else "FP"          # FP: gave a goal for an inexpressible goal
        else:
            if refused:
                verdict = "FN"                                        # FN: refused an expressible goal
            elif valid_goal_syntax(r["response"] or ""):
                verdict = "needs_manual_review"                       # syntactically fine; semantic match unpublished
            else:
                verdict = "IS"                                        # invalid syntax
        stats[verdict] += 1
        per.setdefault(r["domain"], Counter())[verdict] += 1

    lat = sorted(r["latency_s"] for r in ok_recs)
    n = len(ok_recs)
    print(f"file: {path}")
    print(f"calls: {len(recs)} total, {n} ok, {len(recs) - n} failed")
    print(f"latency s: min={lat[0]} median={lat[n // 2]} max={lat[-1]} avg={sum(lat) / n:.1f}")
    print("\nautomated verdicts (paper-metric names where applicable):")
    for k in ("correct_refusal", "FP", "FN", "IS", "needs_manual_review"):
        if stats.get(k):
            print(f"  {k:<20} {stats[k]:>4}")
    manual = stats.get("needs_manual_review", 0)
    auto_ok = stats.get("correct_refusal", 0)
    print("\nper-domain:")
    for d, c in sorted(per.items()):
        print(f"  {d:<24} {dict(c)}")
    print(f"\nnote: {manual} expressible-goal responses need manual/semantic scoring "
          f"(paper used expert review; reference goals unpublished). "
          f"upper-bound correctness on scored subset: "
          f"{(auto_ok + manual) / n:.2f}, lower-bound: {auto_ok / n:.2f}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
