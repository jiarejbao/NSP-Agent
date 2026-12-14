#!/usr/bin/env python3
"""Prompt builders for the two translation modes.

goal-mode   : arXiv:2609.18731 Figure-1 verbatim template ({domain}/{objects}/
              {human_goal}) — Data/prompt_template.txt, same rendering as
              Code/Pipeline/run_pipeline.py.
problem-mode: Planetarium setting — NL description -> full problem PDDL.
repair      : Rosa et al. 2026 style — re-invoke the SAME generator with the
              previous draft plus structured verifier feedback.
"""
from __future__ import annotations

from pathlib import Path


def load_goal_template(template_path: Path) -> str:
    """Extract the verbatim template block between the dashed marker lines."""
    parts = Path(template_path).read_text(encoding="utf-8").splitlines()
    markers = [i for i, ln in enumerate(parts) if set(ln.strip()) == {"-"} and len(ln.strip()) >= 40]
    if len(markers) < 2:
        raise SystemExit("could not locate template block (dashed markers) in prompt_template.txt")
    return "\n".join(parts[markers[0] + 1 : markers[-1]])


def build_goal_prompt(template: str, domain_text: str, objects_block: str, nl_goal: str) -> str:
    return (template
            .replace("{domain}", domain_text)
            .replace("{objects}", objects_block)
            .replace("{human_goal}", nl_goal))


PROBLEM_TEMPLATE = """You are translating a natural language description of a planning problem into a PDDL problem file.

Here is the PDDL domain model:

<domain>
{domain}
</domain>

Natural language description of the problem (its initial state and its goal):

<description>
{nl}
</description>

Write the complete PDDL problem file: a single
(define (problem ...) (:domain ...) (:objects ...) (:init ...) (:goal ...))
block. Output ONLY the PDDL problem file — no explanations, no comments, no markdown fences, no header. Use exactly the object names implied by the description."""


def build_problem_prompt(domain_text: str, nl_description: str) -> str:
    return PROBLEM_TEMPLATE.replace("{domain}", domain_text).replace("{nl}", nl_description)


REPAIR_TEMPLATE = """Your previous answer did not pass automated verification. Fix it.

<task_prompt>
{original}
</task_prompt>

<previous_answer>
{previous}
</previous_answer>

<verification_feedback>
{feedback}
</verification_feedback>

Output the corrected answer ONLY ({output_spec}) — no explanations, no comments, no fences."""
GOAL_OUTPUT_SPEC = "the corrected (:goal ...) clause, nothing else"
PROBLEM_OUTPUT_SPEC = "the corrected complete PDDL problem file, nothing else"


def build_repair_prompt(original_prompt: str, previous_answer: str, feedback_items: list[str],
                        mode: str) -> str:
    feedback = "\n".join(f"- {item}" for item in feedback_items) or "- unknown verification failure"
    spec = GOAL_OUTPUT_SPEC if mode == "goal" else PROBLEM_OUTPUT_SPEC
    return (REPAIR_TEMPLATE
            .replace("{original}", original_prompt)
            .replace("{previous}", previous_answer)
            .replace("{feedback}", feedback)
            .replace("{output_spec}", spec))
