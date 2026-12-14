#!/usr/bin/env python3
"""Pure-python PDDL static checks: L0 (syntax) and L1 (domain conformance).

No external dependencies — this is the always-available part of the verifier.
L2 (semantic equivalence) and L3 (goal achievability) live in verifier.py and
use planetarium/VAL/planners when installed.

Conventions follow PDDL 1.2/2.1 subset used by IPC domains (typing, object
fluent strips, numeric fluents). We do NOT aim for a full PDDL grammar; the
goal is to catch the failure classes the papers report: unbalanced parens,
undeclared predicates/functions, arity mismatches, unknown objects.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------- tokenizer


def strip_comments(text: str) -> str:
    return "\n".join(ln.split(";", 1)[0] for ln in text.splitlines())


def tokenize(text: str) -> list[str]:
    text = strip_comments(text)
    return re.findall(r"\(|\)|[^\s()]+", text)


def parse_all(text: str) -> list:
    """Parse every top-level s-expression; raises SyntaxError on imbalance."""
    tokens = tokenize(text)
    pos = 0

    def parse_one() -> list:
        nonlocal pos
        expect("(")
        node = []
        while pos < len(tokens):
            t = tokens[pos]
            if t == "(":
                node.append(parse_one())  # parse_one consumes its own "("
            elif t == ")":
                pos += 1
                return node
            else:
                node.append(t)
                pos += 1
        raise SyntaxError("unexpected end of input: missing ')'")

    def expect(tok: str):
        nonlocal pos
        if pos >= len(tokens) or tokens[pos] != tok:
            found = tokens[pos] if pos < len(tokens) else "<eof>"
            raise SyntaxError(f"expected '{tok}', found '{found}' (near token {pos})")
        pos += 1

    out = []
    while pos < len(tokens):
        out.append(parse_one())
    return out


def find_block(src: str, header: str = "(:goal") -> str | None:
    """Return the balanced s-expression starting at `header` (e.g. '(:goal')."""
    text = strip_comments(src)
    i = text.find(header)
    if i < 0:
        return None
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "(":
            depth += 1
        elif text[j] == ")":
            depth -= 1
            if depth == 0:
                return text[i : j + 1]
    return None  # unbalanced


# ------------------------------------------------------------- typed lists

def typed_names(items: list[str]) -> tuple[list[str], list[str]]:
    """Given a typed-list body (e.g. ['?a', '?b', '-', 'block', 'c', '-', 'mode']),
    return (names, types). Items are tokens; '-' introduces a type for the
    preceding run of names."""
    names: list[str] = []
    types: list[str] = []
    run: list[str] = []
    i = 0
    while i < len(items):
        if items[i] == "-":
            typ = items[i + 1] if i + 1 < len(items) else "?"
            types.append(typ)
            names.extend(run)
            run = []
            i += 2
            continue
        if items[i] == "(" and i + 1 < len(items) and items[i + 1] in ("either",):
            # (either t1 t2) type spec — skip to matching ')'
            depth = 1
            i += 1
            while i < len(items) and depth:
                if items[i] == "(":
                    depth += 1
                elif items[i] == ")":
                    depth -= 1
                i += 1
            continue
        run.append(items[i])
        i += 1
    names.extend(run)
    return names, types


def _arity_from_decl(items: list[str]) -> int:
    """Number of variables in a (:predicates (name ?x ?y - t)) declaration."""
    names, _ = typed_names(items)
    return sum(1 for n in names if n.startswith("?"))


# ------------------------------------------------------------ domain index


@dataclass
class DomainIndex:
    predicates: dict[str, int] = field(default_factory=dict)
    functions: dict[str, int] = field(default_factory=dict)
    constants: set[str] = field(default_factory=set)
    has_numeric: bool = False

    @classmethod
    def parse(cls, domain_text: str) -> "DomainIndex":
        idx = cls()
        sexprs = parse_all(domain_text)
        define = next((s for s in sexprs if s and s[0] == "define"), None)
        if define is None:
            raise SyntaxError("no (define ...) found in domain")
        for section in define:
            if not (isinstance(section, list) and section):
                continue
            head = section[0]
            if head == ":predicates":
                for pred in section[1:]:
                    if isinstance(pred, list) and pred:
                        idx.predicates[pred[0]] = _arity_from_decl(pred[1:])
            elif head == ":functions":
                idx.has_numeric = True
                for fun in section[1:]:
                    if isinstance(fun, list) and fun:
                        name = fun[0] if isinstance(fun[0], str) else fun[0][0]
                        # (foo ?x - t) or ((foo ?x - t) - number)
                        body = fun[1:] if isinstance(fun[0], str) else (fun[0][1:] if isinstance(fun[0], list) else [])
                        idx.functions[name] = _arity_from_decl(body)
            elif head == ":constants":
                names, _ = typed_names([t for t in section[1:] if isinstance(t, str)])
                idx.constants = set(names)
        return idx


@dataclass
class ProblemParts:
    objects: set[str]
    goal_expr: list | None
    init_expr: list | None

    @classmethod
    def parse(cls, problem_text: str) -> "ProblemParts":
        sexprs = parse_all(problem_text)
        define = next((s for s in sexprs if s and s[0] == "define"), None)
        if define is None:
            raise SyntaxError("no (define ...) found in problem")
        objects: set[str] = set()
        goal = init = None
        for section in define:
            if not (isinstance(section, list) and section):
                continue
            head = section[0]
            if head == ":objects":
                names, _ = typed_names([t for t in section[1:] if isinstance(t, str)])
                objects = set(names)
            elif head == ":goal" and len(section) > 1:
                goal = section[1]
            elif head == ":init":
                init = section
        return cls(objects=objects, goal_expr=goal, init_expr=init)


# ------------------------------------------------------------ goal checks

CONTROL = {"and", "or", "not", "imply", "when", "exists", "forall", "preference"}
COMPARE = {"=", ">=", "<=", ">", "<"}


class GoalChecker:
    def __init__(self, domain: DomainIndex, objects: set[str]):
        self.d = domain
        self.known = domain.constants | objects
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def _walk(self, expr, scoped: set[str], path: str):
        if not isinstance(expr, list) or not expr:
            return
        head = expr[0]
        if head in CONTROL:
            if head in ("exists", "forall") and len(expr) >= 3:
                params = expr[1] if isinstance(expr[1], list) else []
                names, _ = typed_names([t for t in params if isinstance(t, str)])
                self._walk(expr[2], scoped | {n for n in names if n.startswith("?")}, f"{path}/{head}")
            else:
                for sub in expr[1:]:
                    self._walk(sub, scoped, f"{path}/{head}")
            return
        if head in COMPARE:
            # numeric comparison: operands may be functions or numbers
            for operand in expr[1:]:
                if isinstance(operand, list):
                    self._walk(operand, scoped, f"{path}/{head}")
                elif not re.fullmatch(r"[+-]?\d+(\.\d+)?", str(operand)):
                    self.errors.append(f"{path}: bare symbol '{operand}' in numeric comparison is neither number nor function call")
            return
        if head in self.d.functions:
            arity = self.d.functions[head]
            if len(expr) - 1 != arity:
                self.errors.append(f"{path}: function '{head}' arity {len(expr) - 1} != declared {arity}")
            return
        if head in self.d.predicates:
            arity = self.d.predicates[head]
            if len(expr) - 1 != arity:
                self.errors.append(f"{path}: predicate '{head}' arity {len(expr) - 1} != declared {arity}")
            for term in expr[1:]:
                if isinstance(term, list):
                    self._walk(term, scoped, f"{path}/{head}")
                    continue
                if term.startswith("?"):
                    if term not in scoped:
                        self.errors.append(f"{path}: unbound variable '{term}' in '{head}'")
                elif self.known and term not in self.known:
                    self.errors.append(f"{path}: unknown object '{term}' in '{head}' (not in :objects/:constants)")
            return
        # nested predicate-ish expr under a non-control head (e.g. = handled above)
        self.errors.append(f"{path}: '{head}' is not a declared predicate or function")

    def check_goal_expr(self, goal_expr) -> bool:
        self.errors.clear()
        self._walk(goal_expr, set(), "goal")
        return not self.errors


# --------------------------------------------------------------- public API


def extract_goal_clause(response_text: str) -> str | None:
    """Pull the first balanced (:goal ...) clause out of an LLM response."""
    clean = re.sub(r"<think>.*?</think>", "", response_text or "", flags=re.DOTALL)
    m = re.search(r"```(?:\w*)\s*\n(.*?)```", clean, re.DOTALL)
    if m:
        clean = m.group(1)
    return find_block(clean, "(:goal")


def l0_basic(text: str) -> list[str]:
    """L0: cheapest syntactic sanity — returns error list (empty == pass)."""
    errors: list[str] = []
    stripped = strip_comments(text)
    if stripped.count("(") != stripped.count(")"):
        errors.append(f"unbalanced parens: {stripped.count('(')} open vs {stripped.count(')')} close")
    return errors


def check_goal_mode(response_text: str, domain_text: str, instance_problem_text: str) -> dict:
    """L0+L1 for the Filuta-90 setting: response must be a (:goal ...) clause
    that conforms to the domain and instance objects."""
    out: dict = {"l0_ok": None, "l1_ok": None, "errors": [], "goal_clause": None}
    clause = extract_goal_clause(response_text)
    out["goal_clause"] = clause
    if clause is None:
        out["l0_ok"] = False
        out["errors"].append("no balanced (:goal ...) clause found in response")
        return out
    out["l0_ok"] = True
    try:
        domain = DomainIndex.parse(domain_text)
        parts = ProblemParts.parse(instance_problem_text)
    except SyntaxError as e:
        # failure is in the *inputs* (domain/instance), not the model output
        out["errors"].append(f"domain/instance parse failed (input problem, not response): {e}")
        return out
    try:
        goal_expr = parse_all(clause)[0][1]  # ( :goal <expr> ) -> <expr>
    except SyntaxError as e:
        out["l1_ok"] = False
        out["errors"].append(f"goal clause parse failed: {e}")
        return out
    checker = GoalChecker(domain, parts.objects)
    out["l1_ok"] = checker.check_goal_expr(goal_expr)
    out["errors"].extend(checker.errors)
    return out


def check_problem_mode(problem_text: str, domain_text: str) -> dict:
    """L0+L1 for the Planetarium setting: a full problem PDDL string."""
    out: dict = {"l0_ok": None, "l1_ok": None, "errors": [], "objects": set()}
    errs = l0_basic(problem_text)
    if errs:
        out["l0_ok"] = False
        out["errors"].extend(errs)
        return out
    try:
        domain = DomainIndex.parse(domain_text)
        parts = ProblemParts.parse(problem_text)
    except SyntaxError as e:
        out["l0_ok"] = False
        out["errors"].append(f"parse failed: {e}")
        return out
    out["l0_ok"] = True
    out["objects"] = parts.objects
    if parts.goal_expr is None:
        out["l1_ok"] = False
        out["errors"].append("no (:goal ...) section in problem")
        return out
    if parts.init_expr is None:
        out["warnings"] = ["no (:init ...) section in problem"]
    checker = GoalChecker(domain, parts.objects)
    out["l1_ok"] = checker.check_goal_expr(parts.goal_expr)
    out["errors"].extend(checker.errors)
    return out


def splice_goal(instance_problem_text: str, goal_clause: str) -> str:
    """Replace the instance's (:goal ...) with `goal_clause` (or append one) so
    the modified instance can be handed to a planner."""
    text = strip_comments(instance_problem_text)
    existing = find_block(text, "(:goal")
    if existing is not None:
        return text.replace(existing, goal_clause)
    # no goal section: insert before the last closing paren
    i = text.rstrip().rfind(")")
    return text[:i] + goal_clause + "\n)" + text[i + 1 :]
