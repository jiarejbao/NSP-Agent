#!/usr/bin/env python3
"""Layered verifier for NSP-Agent (logging.md Q1 的分层指标落地).

    L0 syntax           -> pddl_check (always available)
    L1 domain conform.  -> pddl_check (always available)
    L2 semantic equival.-> planetarium oracle graph-isomorphism (needs the
                           planetarium package + pddl + rustworkx; offline, no planner)
    L3 goal achievability -> planner (Fast-Downward for classical domains,
                           ENHSP for numeric domains) + VAL plan validation

Two entry points:
  verify_goal_response()   Filuta-90 mode: NL goal -> (:goal ...) clause judged
                           against a domain + problem instance.
  verify_problem_pair()    Planetarium mode: ground-truth problem vs generated
                           problem -> (L0, L3, L2) via planetarium.evaluate().
"""
from __future__ import annotations

import os
import signal
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from gateway import strip_fences
from pddl_check import (
    DomainIndex,
    check_goal_mode,
    check_problem_mode,
    l0_basic,
    splice_goal,
)

REFUSAL_MARK = "goal cannot be expressed"


def _run_capped(cmd: list[str], timeout_s: float) -> tuple[str, str, int]:
    """subprocess.run with timeout, but kill the WHOLE process group on expiry.

    subprocess.run(timeout=...) 只杀直接子进程;planner(如 fast-downward.py 驱动)
    会再 fork translate/search 孙进程,孤儿握住输出管道会让 communicate() 永远等不到
    EOF(2026-11-24 15:05 事件:4 个 worker 悬死、孤儿 FD 进程把机器打到尖峰)。
    start_new_session 让子进程自成一个进程组,超时时 killpg 全组收割。
    """
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            proc.kill()
        out, err = proc.communicate()   # 全组已死,管道有 EOF,立即返回
        raise subprocess.TimeoutExpired(cmd, timeout_s, output=out, stderr=err) from None
    return out, err, proc.returncode


@dataclass
class Verdict:
    refusal: bool | None = None          # model says "Goal cannot be expressed"
    refusal_explanation: str | None = None
    l0_syntax: bool | None = None        # None == not checked / not applicable
    l1_domain: bool | None = None
    l2_equivalent: bool | None = None
    l3_solvable: bool | None = None      # None == planner missing / not run
    errors: list[str] = field(default_factory=list)   # structured feedback for repair
    notes: list[str] = field(default_factory=list)    # tool availability etc.

    @property
    def operational_pass(self) -> bool:
        """Rosa-style 'operational' gate: syntactically valid, domain-conformant,
        and (if a planner was available) solvable. Refusals pass trivially."""
        if self.refusal:
            return True
        if not self.l0_syntax or self.l1_domain is False:
            return False
        return self.l3_solvable is not False  # None (skipped) counts as pass

    def to_dict(self) -> dict:
        return {
            "refusal": self.refusal, "refusal_explanation": self.refusal_explanation,
            "L0": self.l0_syntax, "L1": self.l1_domain,
            "L2": self.l2_equivalent, "L3": self.l3_solvable,
            "errors": self.errors, "notes": self.notes,
            "operational_pass": self.operational_pass,
        }


def _is_refusal(text: str) -> tuple[bool, str | None]:
    t = strip_fences(text or "")
    if REFUSAL_MARK in t.lower() and not t.lstrip().startswith("(:goal"):
        return True, t[:400]
    return False, None


# ------------------------------------------------------- planner + VAL runner


def run_planner(domain_text: str, problem_text: str, tools: dict) -> tuple[bool | None, list[str]]:
    """Solve domain+problem with FD (classical) or ENHSP (numeric), then
    validate the plan with VAL. Returns (solvable|None, notes)."""
    notes: list[str] = []
    try:
        domain_idx = DomainIndex.parse(domain_text)
    except SyntaxError as e:
        return None, [f"L3 skipped: domain parse failed: {e}"]
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        dom_f, prob_f, plan_f = d / "domain.pddl", d / "problem.pddl", d / "plan.sol"
        dom_f.write_text(domain_text, encoding="utf-8")
        prob_f.write_text(problem_text, encoding="utf-8")

        if domain_idx.has_numeric:
            # :functions with only total-cost is just action-cost bookkeeping —
            # FD handles it natively; only OTHER numeric fluents need ENHSP
            real_numeric = bool({n for n in domain_idx.functions if n != "total-cost"})
        else:
            real_numeric = False
        if real_numeric:
            cmd_tpl = tools.get("enhsp_cmd")
            if not cmd_tpl:
                notes.append("L3 skipped: numeric domain and tools.enhsp_cmd is not configured")
                return None, notes
            cmd = [c.format(domain=str(dom_f), problem=str(prob_f), plan_file=str(plan_f)) for c in cmd_tpl]
        else:
            downward = tools.get("downward") or "downward"
            alias = tools.get("downward_alias") or "lama-first"
            cmd = [downward, "--alias", alias, "--plan-file", str(plan_f), str(dom_f), str(prob_f)]

        try:
            out, err = _run_capped(cmd, tools.get("downward_timeout_s", 120))
        except FileNotFoundError:
            notes.append(f"L3 skipped: planner binary '{cmd[0]}' not found in PATH")
            return None, notes
        except subprocess.TimeoutExpired:
            notes.append("L3 inconclusive: planner timed out (plan_not_found, not proven unsolvable)")
            return None, notes

        if not plan_f.exists():
            tail = (err or out or "").strip().splitlines()
            notes.append("L3 inconclusive: no plan produced within budget "
                         f"(planner rc={rc}; last log: {tail[-1] if tail else '<empty>'})")
            return None, notes

        plan_text = plan_f.read_text(encoding="utf-8")
        if domain_idx.has_numeric and "cost" in plan_text.splitlines()[-1]:
            pass  # ENHSP style trailing cost line, VAL tolerates comments? strip to be safe
            lines = [ln for ln in plan_text.splitlines() if not ln.strip().startswith((";", "cost"))]
            plan_f.write_text("\n".join(lines) + "\n", encoding="utf-8")

        val = tools.get("val") or "Validate"
        try:
            vout, verr, _ = _run_capped([val, str(dom_f), str(prob_f), str(plan_f)], 60)
        except FileNotFoundError:
            notes.append(f"L3 partial: plan found but VAL binary '{val}' not found in PATH")
            return None, notes
        except subprocess.TimeoutExpired:
            notes.append("L3 inconclusive: VAL timed out")
            return None, notes
        if "Plan valid" in vout:
            return True, notes
        notes.append(f"L3 fail: plan found but VAL rejected it: {(vout or verr).strip()[:200]}")
        return False, notes


# ----------------------------------------------------------- goal-mode entry


def verify_goal_response(response: str, domain_text: str, instance_problem_text: str,
                         tools: dict, run_l3: bool = True) -> Verdict:
    """Judge an LLM's (:goal ...) / refusal answer in the Filuta-90 setting.

    L2 is None here: the paper's reference goals are unpublished, so equivalence
    to the NL intent stays human-reviewed (see annotation_pending.md).
    """
    v = Verdict()
    refused, expl = _is_refusal(response)
    if refused:
        v.refusal, v.refusal_explanation = True, expl
        v.l0_syntax = v.l1_domain = True  # trivially — nothing to check
        return v

    res = check_goal_mode(response, domain_text, instance_problem_text)
    v.l0_syntax = res["l0_ok"]
    v.l1_domain = res["l1_ok"]
    v.errors.extend(res["errors"])
    if not v.l0_syntax:
        return v  # cannot even extract a clause; L1/L3 meaningless

    if run_l3:
        spliced = splice_goal(instance_problem_text, res["goal_clause"])
        l3, notes = run_planner(domain_text, spliced, tools)
        v.l3_solvable = l3
        v.notes.extend(notes)
    else:
        v.notes.append("L3 not requested")
    return v


# ------------------------------------------------------ problem-mode entry


def verify_problem_pair(gt_problem: str, pred_response: str, domain_key: str,
                        tools: dict, check_solveable: bool = True,
                        is_placeholder: bool = True) -> Verdict:
    """Planetarium mode: compare ground-truth problem vs the LLM's problem.

    Prefers planetarium.evaluate -> (parseable, solveable, equivalent) ==
    (L0, L3, L2). Falls back to pure-static L0/L1 when the package is missing.
    """
    v = Verdict()
    clean = strip_fences(pred_response)
    errs = l0_basic(clean)
    if errs:
        v.l0_syntax = False
        v.errors.extend(errs)
        return v
    if "(define" not in clean:
        v.l0_syntax = False
        v.errors.append("response does not contain a (define (problem ...)) block")
        return v

    try:
        import planetarium  # noqa: F401  (needs Code/planetarium on sys.path)
    except Exception as e:
        v.l0_syntax = True
        v.notes.append(f"planetarium package unavailable ({type(e).__name__}: {e}); "
                       "L2/L3 via oracle skipped, falling back to static L1")
        domain_file = (Path(__file__).resolve().parent.parent
                       / "planetarium" / "planetarium" / "domains" / f"{domain_key}.pddl")
        if domain_file.is_file():
            res = check_problem_mode(clean, domain_file.read_text(encoding="utf-8"))
            v.l1_domain = res["l1_ok"]
            v.errors.extend(res["errors"])
        else:
            v.notes.append(f"no built-in domain file '{domain_key}.pddl'; L1 skipped")
        return v

    try:
        parseable, solveable, equivalent = planetarium.evaluate(
            gt_problem, clean, domain_str=planetarium.DOMAINS.get(domain_key),
            is_placeholder=is_placeholder, check_solveable=check_solveable,
            val=os.getenv("VALIDATE", tools.get("val") or "Validate"),
            fast_downward=os.getenv("DOWNWARD", tools.get("downward") or "downward"),
        )
        v.l0_syntax, v.l2_equivalent = parseable, equivalent
        v.l3_solvable = solveable if check_solveable else None  # False == "not checked" upstream
        v.notes.append("L1 not separately checked: planetarium's parseability check subsumes it")
        if not parseable:
            v.errors.append("planetarium/builder could not parse the generated problem")
            # enrich with the upstream parser's precise error — makes the repair
            # feedback actionable (e.g. disjunctive goals are rejected by the
            # pddl fork's problem grammar)
            try:
                from pddl.parser.problem import LenientProblemParser
                LenientProblemParser()(clean)
            except ImportError:
                pass
            except Exception as pe:
                v.errors.append(f"PDDL parser: {type(pe).__name__}: {str(pe)[:300]}")
        return v
    except Exception as e:
        v.notes.append(f"planetarium.evaluate raised {type(e).__name__}: {e}")
        return v
