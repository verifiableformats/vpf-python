"""The checker of VPF 1.

It follows the specification: first whether the file is a plan at all, then the problems of the plan, then what its
texts name. Each problem has a reason that does not change, the step it is about (None for the whole plan) and, at
times, a detail.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, cast

from .reasons import REASONS
from .types import Plan, Proof, Step, proofs_of


@dataclass(frozen=True)
class Problem:
    """One reason a plan may not run."""

    #: The reason, as the specification names it, such as `step.id`.
    reason: str
    #: The id of the step it is about, or None for the whole plan.
    step: str | None
    #: More about this case, such as the reference that names nothing.
    detail: str | None = None

    @property
    def message(self) -> str:
        """The reason in words."""
        return REASONS[self.reason]

    def __str__(self) -> str:
        """The problem on one line: `reason: step: sentence (detail)`."""
        detail = "" if self.detail is None else f" ({self.detail})"
        return f"{self.reason}: {self.step if self.step is not None else 'the whole plan'}: {self.message}{detail}"


@dataclass
class Report:
    """What the checker found."""

    #: Every problem.
    problems: list[Problem] = field(default_factory=list)
    #: The plan, when the file has the shape of one, even with problems.
    plan: Plan | None = None

    @property
    def may_run(self) -> bool:
        """Whether the plan may run: it was read and has no problem."""
        return self.plan is not None and not self.problems


Test = Callable[[Any], bool]

BY = ("agent", "algorithm", "person", "plan")
PROVER = ("algorithm", "agent", "person")
TOOLS = ("read", "write", "commands", "internet", "screen")
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
START: dict[str, tuple[str, ...]] = {
    "asked": (),
    "schedule": ("days", "time"),
    "every": ("minutes",),
    "files": ("paths",),
    "request": (),
}
NEED: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "files": (("path",), ("at_least",)),
    "folder": (("path",), ()),
    "names": (("path", "files"), ()),
    "headings": (("path", "headings"), ()),
    "repository": (("path",), ("branch",)),
}
STEP_FIELDS = ("id", "do", "by", "proof", "run", "on_fail", "agent", "model", "tools", "plan")
PROOF_FIELDS = ("by", "run", "needs", "check", "agent", "model", "ask")
PROOF_KIND_FIELDS = {"algorithm": ("run", "needs"), "agent": ("check", "agent", "model"), "person": ("ask",)}
REFERENCE = re.compile(r"\{\{\s*([^{}\s]+)\s*\}\}")
TIME = re.compile(r"([01][0-9]|2[0-3]):[0-5][0-9]")
ID = re.compile(r"[a-z0-9-]{1,24}")


def _is_text(value: Any) -> bool:
    return isinstance(value, str)


def _is_count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _is_texts(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _is_list(value: Any) -> bool:
    return isinstance(value, list)


def _one_of(allowed: tuple[str, ...]) -> Test:
    return lambda value: isinstance(value, str) and value in allowed


def _blank(value: Any) -> bool:
    return not isinstance(value, str) or not value.strip()


class _Shape:
    """Gathers what makes a parsed file not a plan."""

    def __init__(self) -> None:
        self.wrong: list[str] = []

    def only(self, value: dict[str, Any], allowed: tuple[str, ...], where: str) -> None:
        self.wrong.extend(f"{where}{key} is not a field of VPF 1" for key in value if key not in allowed)

    def need(self, value: dict[str, Any], key: str, test: Test, where: str) -> None:
        if key not in value:
            self.wrong.append(f"{where}{key} is missing")
        elif not test(value[key]):
            self.wrong.append(f"{where}{key} has the wrong type")

    def may(self, value: dict[str, Any], key: str, test: Test, where: str) -> None:
        if key in value and not test(value[key]):
            self.wrong.append(f"{where}{key} has the wrong type")

    def start(self, start: Any) -> None:
        if not isinstance(start, dict) or start.get("on") not in START:
            self.wrong.append("start.on is not a kind of start")
            return
        fields = START[start["on"]]
        self.only(start, ("on", *fields), "start.")
        tests: dict[str, Test] = {
            "days": lambda v: isinstance(v, list) and all(_one_of(DAYS)(d) for d in v),
            "time": _is_text,
            "minutes": _is_count,
            "paths": _is_texts,
        }
        for key in fields:
            self.need(start, key, tests[key], "start.")

    def limits(self, limits: Any) -> None:
        if not isinstance(limits, dict):
            self.wrong.append("limits has the wrong type")
            return
        self.only(limits, ("repeats", "minutes", "cost", "month"), "limits.")
        self.may(limits, "repeats", _is_count, "limits.")
        self.may(limits, "minutes", _is_count, "limits.")
        self.may(limits, "cost", _is_number, "limits.")
        self.may(limits, "month", _is_number, "limits.")

    def step(self, step: Any, where: str) -> None:
        if not isinstance(step, dict):
            self.wrong.append(f"{where}is not an object")
            return
        self.only(step, STEP_FIELDS, where)
        self.need(step, "id", _is_text, where)
        self.need(step, "do", _is_text, where)
        self.need(step, "by", _one_of(BY), where)
        for key in ("run", "agent", "model", "plan"):
            self.may(step, key, _is_text, where)
        self.may(step, "on_fail", lambda v: v == "agent", where)
        self.may(step, "tools", lambda v: isinstance(v, list) and all(_one_of(TOOLS)(t) for t in v), where)
        proof = step.get("proof")
        self.may(
            step,
            "proof",
            lambda v: isinstance(v, dict) or (isinstance(v, list) and all(isinstance(p, dict) for p in v)),
            where,
        )
        if "proof" in step and not isinstance(proof, (dict, list)):
            return
        proofs = [] if proof is None else proof if isinstance(proof, list) else [proof]
        for item in proofs:
            if isinstance(item, dict):
                self.proof(item, where)

    def proof(self, proof: dict[str, Any], where: str) -> None:
        at = f"{where}proof."
        self.only(proof, PROOF_FIELDS, at)
        self.need(proof, "by", _one_of(PROVER), at)
        for key in ("run", "check", "agent", "model", "ask"):
            self.may(proof, key, _is_text, at)
        if "needs" not in proof:
            return
        needs = proof["needs"]
        if not isinstance(needs, list):
            self.wrong.append(f"{at}needs has the wrong type")
            return
        tests: dict[str, Test] = {
            "path": _is_text,
            "files": _is_text,
            "headings": _is_texts,
            "at_least": _is_count,
            "branch": _is_text,
        }
        for entry in needs:
            if not isinstance(entry, dict) or entry.get("need") not in NEED:
                self.wrong.append(f"{where}a need is not a kind of need")
                continue
            required, optional = NEED[entry["need"]]
            self.only(entry, ("need", *required, *optional), f"{where}need.")
            for key in required:
                self.need(entry, key, tests[key], f"{where}need.")
            for key in optional:
                self.may(entry, key, tests[key], f"{where}need.")


def _shape(plan: Any) -> list[str]:
    """What makes a parsed file not a plan, as short details; empty when it is one."""
    if not isinstance(plan, dict):
        return ["the file is not one object"]
    if plan.get("$schema") != "vpf/1":
        if "$schema" in plan:
            return [f'$schema is {json.dumps(plan["$schema"], ensure_ascii=False)}, not "vpf/1"']
        return ["$schema is missing"]
    shape = _Shape()
    shape.only(plan, ("$schema", "wish", "start", "limits", "steps"), "")
    shape.need(plan, "wish", _is_text, "")
    shape.need(plan, "steps", _is_list, "")
    if "start" in plan:
        shape.start(plan["start"])
    if "limits" in plan:
        shape.limits(plan["limits"])
    steps = plan.get("steps")
    for n, step in enumerate(steps if isinstance(steps, list) else []):
        shape.step(step, f"step {n + 1}: ")
    return shape.wrong


def _inside(path: str) -> bool:
    """Whether a path stays inside the folder."""
    if _blank(path) or path.startswith(("/", "\\")) or re.match(r"[A-Za-z]:", path):
        return False
    return ".." not in re.split(r"[\\/]", path)


def _texts(step: Step) -> tuple[list[str], list[str]]:
    """The texts of a step that may hold references: its work's, then its proofs'."""
    proofs: list[str | None] = []
    for proof in proofs_of(step):
        proofs.extend([proof.get("run"), proof.get("check"), proof.get("ask")])
        proofs.extend(need["path"] for need in proof.get("needs", []))
    work: list[str | None] = [step["do"], step.get("run")]
    return [text for text in work if isinstance(text, str)], [text for text in proofs if isinstance(text, str)]


def _proof_problems(step: Step, proof: Proof, add: Callable[[str, str | None], None]) -> None:
    fields = PROOF_KIND_FIELDS[proof["by"]]
    if any(key != "by" and key in proof and key not in fields for key in PROOF_FIELDS):
        add("proof.fields", None)
    if proof["by"] == "algorithm":
        by_command = "run" in proof
        by_needs = len(proof.get("needs", [])) > 0
        if by_command == by_needs or (by_command and _blank(proof.get("run"))):
            add("proof.algorithm", None)
        for need in proof.get("needs", []):
            if not _inside(need["path"]):
                add("need.path", need["path"])
            if need["need"] == "files" and need.get("at_least") == 0:
                add("need.at_least", None)
            if need["need"] == "names" and _blank(need.get("files")):
                add("need.files", None)
            headings = need.get("headings", [])
            if need["need"] == "headings" and (not headings or any(_blank(h) for h in headings)):
                add("need.headings", None)
    if proof["by"] == "agent":
        if _blank(proof.get("check")):
            add("proof.agent", None)
        if "agent" in proof and "agent" in step and proof["agent"] == step["agent"]:
            add("proof.same_agent", None)


def _step_problems(step: Step, seen: set[str], add: Callable[[str, str | None], None]) -> None:
    if not ID.fullmatch(step["id"]) or step["id"] == "asked":
        add("step.id", None)
    if step["id"] in seen:
        add("step.duplicate", None)
    seen.add(step["id"])
    if _blank(step["do"]):
        add("step.do", None)
    if _blank(step.get("run")) if step["by"] == "algorithm" else "run" in step:
        add("step.run", None)
    if _blank(step.get("plan")) if step["by"] == "plan" else "plan" in step:
        add("step.plan", None)
    if step["by"] != "agent" and any(key in step for key in ("agent", "model", "tools")):
        add("step.agent", None)
    if "on_fail" in step and step["by"] != "algorithm":
        add("step.on_fail", None)
    proofs = proofs_of(step)
    if step["by"] == "agent" and not proofs:
        add("proof.missing", None)
    if step["by"] in ("person", "plan") and proofs:
        add("proof.misplaced", None)
    if len(proofs) > 8:
        add("proof.count", None)
    for proof in proofs:
        _proof_problems(step, proof, add)


def _plan_problems(plan: Plan, add: Callable[[str | None, str, str | None], None]) -> None:
    if _blank(plan["wish"]):
        add(None, "plan.wish", None)
    if not 1 <= len(plan["steps"]) <= 200:
        add(None, "plan.steps", None)
    start = plan.get("start", {"on": "asked"})
    if start["on"] == "schedule":
        if not start.get("days"):
            add(None, "start.days", None)
        if not TIME.fullmatch(start.get("time", "")):
            add(None, "start.time", None)
    if start["on"] == "every" and start.get("minutes") == 0:
        add(None, "start.minutes", None)
    if start["on"] == "files" and all(_blank(path) for path in start.get("paths", [])):
        add(None, "start.paths", None)
    limits = plan.get("limits", {})
    if "repeats" in limits and not 1 <= limits["repeats"] <= 100:
        add(None, "limits.repeats", None)
    if "minutes" in limits and not 1 <= limits["minutes"] <= 10080:
        add(None, "limits.minutes", None)
    if "cost" in limits and not limits["cost"] > 0:
        add(None, "limits.cost", None)
    if "month" in limits and not limits["month"] > 0:
        add(None, "limits.month", None)


def _for_step(add: Callable[[str | None, str, str | None], None], step: str) -> Callable[[str, str | None], None]:
    return lambda reason, detail: add(step, reason, detail)


def check(text: str) -> Report:
    """Check a plan given as text, and tell every problem."""
    report = Report()

    def add(step: str | None, reason: str, detail: str | None) -> None:
        if not any(p.step == step and p.reason == reason for p in report.problems):
            report.problems.append(Problem(reason=reason, step=step, detail=detail))

    try:
        parsed = json.loads(text)
    except ValueError as error:
        add(None, "file.invalid", f"not JSON: {error}")
        return report
    wrong = _shape(parsed)
    if wrong:
        add(None, "file.invalid", "; ".join(wrong))
        return report
    plan = cast(Plan, parsed)
    report.plan = plan

    _plan_problems(plan, add)
    seen: set[str] = set()
    for n, step in enumerate(plan["steps"]):
        _step_problems(step, seen, _for_step(add, step["id"] or f"#{n + 1}"))
    if report.problems:
        return report

    ids = [step["id"] for step in plan["steps"]]
    for n, step in enumerate(plan["steps"]):
        work, proofs = _texts(step)
        # A proof comes after the work it proves, so it may also name its own step's answer.
        look_at = [(text, n) for text in work] + [(text, n + 1) for text in proofs]
        for text_, before in look_at:
            for match in REFERENCE.finditer(text_):
                name = match.group(1)
                if name == "asked":
                    continue
                if name not in ids:
                    add(step["id"], "reference.unknown", f"{{{{{name}}}}}")
                elif ids.index(name) >= before:
                    add(step["id"], "reference.not_before", f"{{{{{name}}}}}")
    return report
