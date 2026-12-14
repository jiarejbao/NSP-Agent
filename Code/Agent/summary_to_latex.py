#!/usr/bin/env python3
"""Turn a planetarium run jsonl + its log into LaTeX snippets for Report/1124.

Usage: python3 summary_to_latex.py results/planetarium_<model>_<ts>.jsonl
Prints: overall stats block + per-(domain x abstract) and per-size tables in
beamer-ready LaTeX. Reads the sibling .summary.md for header metadata.
Stdlib only.
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

path = Path(sys.argv[1])
rows = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]

n = len(rows)
l0 = sum(bool(r["verdict"].get("L0")) for r in rows)
l2 = sum(bool(r["verdict"].get("L2")) for r in rows)
l3c = sum(r["verdict"].get("L3") is not None for r in rows)
l3 = sum(bool(r["verdict"].get("L3")) for r in rows)
calls = sum(r["n_llm_calls"] for r in rows)
wall = sum(r.get("wall_s", 0) for r in rows)

print(f"% overall: n={n} L0={l0} ({l0/n:.1%}) L2={l2} ({l2/n:.1%}) "
      f"L3={l3}/{l3c} ({(l3/max(l3c,1)):.1%}) calls={calls} wall_sum={wall/60:.0f}min")
print("% ---------- overall block ----------")
print(r"\begin{itemize}")
print(rf"  \item 样本 \textbf{{{n}}} 条(test split 分层;$\to$域$\times$抽象组合$\times$规模 40+ 桶,5 类任务布局)")
print(rf"  \item \textbf{{L0 可解析}}: {l0}/{n} = \textbf{{{l0/n:.1%}}}\;")
print(rf"  \item \textbf{{L2 语义等价}}: {l2}/{n} = \textbf{{{l2/n:.1%}}}")
print(rf"  \item L3 可达(生成 problem 跑 FD+VAL): {l3}/{l3c} = {l3/max(l3c,1):.1%}(检查 {l3c} 条)")
print(rf"  \item 平均耗时 {wall/n:.1f}s/条(8 并发),LLM 调用 {calls} 次")
print(r"\end{itemize}")

def bucket_table(key_fn, header):
    agg = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        a = agg[key_fn(r)]
        a[0] += 1
        a[1] += bool(r["verdict"].get("L0"))
        a[2] += bool(r["verdict"].get("L2"))
    print("% ---------- " + header + " ----------")
    print(r"\footnotesize")
    print(r"\begin{center}\begin{tabular}{@{}lrrrr@{}}")
    print(r"\toprule")
    print(header + r" & $n$ & L0 & L2 & L2\% \\")
    print(r"\midrule")
    for k in sorted(agg, key=str):
        c, p, e = agg[k]
        print(f"{k} & {c} & {p} & {e} & {e/max(c,1):.0%} \\\\")
    print(r"\bottomrule")
    print(r"\end{tabular}\end{center}")

bucket_table(lambda r: r["domain"], "domain")
bucket_table(lambda r: r["group"].split("/")[1], "abstract(init/goal)")
bucket_table(lambda r: r["group"].split("/")[2], "size(props)")
