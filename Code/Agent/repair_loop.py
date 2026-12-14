#!/usr/bin/env python3
"""Repair loop: translate -> verify -> feed structured errors back -> retry.

Stops on (Rosa et al. 2026 stopping rules):
  * operational success
  * output unchanged after a repair attempt
  * no actionable feedback available
  * attempt budget exhausted (1 generation + max_attempts-1 repairs)
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Callable

from translator import build_repair_prompt


@dataclass
class Attempt:
    round: int                 # 0 = initial generation
    response: str | None
    verdict: dict              # Verdict.to_dict()
    stop_reason: str | None = None


@dataclass
class RepairTrace:
    item_id: str | None = None
    mode: str = "goal"         # "goal" | "problem"
    attempts: list[Attempt] = field(default_factory=list)
    final_verdict: dict = field(default_factory=dict)
    n_llm_calls: int = 0

    @property
    def succeeded(self) -> bool:
        return bool(self.final_verdict.get("operational_pass"))

    def to_dict(self) -> dict:
        return {"item_id": self.item_id, "mode": self.mode, "succeeded": self.succeeded,
                "n_llm_calls": self.n_llm_calls, "attempts": [a.__dict__ for a in self.attempts],
                "final_verdict": self.final_verdict}

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)


def run_with_repair(
    chat: Callable[..., str],
    first_prompt: str,
    verify: Callable[[str], object],   # returns verifier.Verdict
    mode: str = "goal",
    max_attempts: int = 3,
    item_id: str | None = None,
) -> RepairTrace:
    trace = RepairTrace(item_id=item_id, mode=mode)
    prompt = first_prompt
    previous_response: str | None = None

    for rnd in range(max_attempts):
        response = chat(prompt)
        trace.n_llm_calls += 1
        verdict = verify(response)
        attempt = Attempt(round=rnd, response=response, verdict=verdict.to_dict())
        trace.attempts.append(attempt)

        if verdict.operational_pass:
            attempt.stop_reason = "operational_pass"
            break
        if response == previous_response:
            attempt.stop_reason = "unchanged_output"
            break
        feedback = list(verdict.errors)
        if not feedback:  # nothing actionable to send back
            attempt.stop_reason = "no_actionable_feedback"
            break
        if rnd == max_attempts - 1:
            attempt.stop_reason = "budget_exhausted"
            break
        prompt = build_repair_prompt(first_prompt, response, feedback, mode)
        previous_response = response

    trace.final_verdict = trace.attempts[-1].verdict if trace.attempts else {}
    return trace
