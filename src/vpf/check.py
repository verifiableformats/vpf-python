"""The checker of VPF 1.1.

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
from datetime import datetime
from typing import Any, cast

from .reasons import REASONS
from .types import Plan, Proof, Start, Step, proofs_of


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
    "schedule": ("days", "dates", "time"),
    "every": ("minutes",),
    "files": ("paths",),
    "request": (),
}
# The fields of a start that it may leave out.
START_OPTIONAL = ("days", "dates")
NEED: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "files": (("path",), ("at_least",)),
    "folder": (("path",), ()),
    "names": (("path", "files"), ()),
    "headings": (("path", "headings"), ()),
    "repository": (("path",), ("branch",)),
}
STEP_FIELDS = (
    "id", "do", "by", "proof", "after", "deadline", "not_before", "choices", "when", "for_each", "one_by_one",
    "run", "on_fail", "agent", "model", "tools", "person", "plan", "asked", "irreversible",
)  # fmt: skip
PROOF_FIELDS = ("by", "run", "needs", "check", "agent", "model", "tools", "ask", "person", "back_to", "when")
PROOF_KIND_FIELDS = {
    "algorithm": ("run", "needs"),
    "agent": ("check", "agent", "model", "tools"),
    "person": ("ask", "person"),
}
REFERENCE = re.compile(r"\{\{\s*([^{}\s]+)\s*\}\}")
TIME = re.compile(r"([01][0-9]|2[0-3]):[0-5][0-9]")
ID = re.compile(r"[a-z0-9-]{1,24}")
DURATION = re.compile(r"P(?:(\d+)W|(?:(\d+)D)?(?:T(\d+H)?(\d+M)?(\d+S)?)?)")
DATE_TIME = re.compile(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(?:Z|[+-](\d{2}):(\d{2}))")
MONTH_DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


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


def _is_ids(value: Any) -> bool:
    return isinstance(value, str) or _is_texts(value)


def _is_answers(value: Any) -> bool:
    return isinstance(value, dict) and all(isinstance(answer, str) for answer in value.values())


def _blank(value: Any) -> bool:
    return not isinstance(value, str) or not value.strip()


def is_deadline(text: str) -> bool:
    """Whether a text is a deadline: a date and time with its offset, or a duration above zero."""
    duration = DURATION.fullmatch(text)
    if duration:
        numbers = [part for part in duration.groups() if part is not None]
        return not text.endswith("T") and any(re.search(r"[1-9]", part) for part in numbers)
    date = DATE_TIME.fullmatch(text)
    if not date:
        return False
    year, month, day, hour, minute, second, offset_hour, offset_minute = (int(part or 0) for part in date.groups())
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    days = 29 if month == 2 and leap else MONTH_DAYS[month - 1] if 1 <= month <= 12 else 0
    return (
        1 <= day <= days and hour <= 23 and minute <= 59 and second <= 59 and offset_hour <= 23 and offset_minute <= 59
    )


def _texts_in(value: object) -> list[str]:
    """Every text inside a JSON value: itself, or the texts of its items and fields, however deep."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [text for item in value for text in _texts_in(item)]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _texts_in(item)]
    return []


def _asks_nothing(asked: object) -> bool:
    """Whether what a plan's step asks says nothing: a blank text, an object with no field, or a blank name."""
    if isinstance(asked, dict):
        return not asked or any(_blank(name) for name in asked)
    return _blank(asked)


def _instant(text: str) -> int | None:
    """The moment a date and time names, in seconds since 1970 in UTC, or None for another text."""
    if text.startswith("P") or not is_deadline(text):
        return None
    moment = datetime.fromisoformat(re.sub(r"Z$", "+00:00", text))
    return math.floor(moment.timestamp())


def waited_for(steps: list[Step]) -> list[set[int]]:
    """For each step, the places of the steps it waits for.

    Those its `after` names, or the step written before it, and every step those wait for in turn. A name that is
    not an earlier step is left out.
    """
    ids = [step["id"] for step in steps]
    waited: list[set[int]] = []
    for n, step in enumerate(steps):
        after = step.get("after")
        if after is not None:
            direct = [ids.index(name) for name in after if name in ids[:n]]
        else:
            direct = [n - 1] if n > 0 else []
        every: set[int] = set()
        for at in direct:
            every.add(at)
            every |= waited[at]
        waited.append(every)
    return waited


def _good_ids(ids: str | list[str]) -> bool:
    """Whether ids name one person or more, none blank and none twice."""
    listed = [ids] if isinstance(ids, str) else ids
    return bool(listed) and not any(_blank(one) for one in listed) and len(set(listed)) == len(listed)


class _Shape:
    """Gathers what makes a parsed file not a plan."""

    def __init__(self) -> None:
        self.wrong: list[str] = []

    def only(self, value: dict[str, Any], allowed: tuple[str, ...], where: str) -> None:
        self.wrong.extend(f"{where}{key} is not a field of VPF 1.1" for key in value if key not in allowed)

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
        self.only(start, ("on", "from", "until", *fields), "start.")
        self.may(start, "from", _is_text, "start.")
        self.may(start, "until", _is_text, "start.")
        tests: dict[str, Test] = {
            "days": lambda v: isinstance(v, list) and all(_one_of(DAYS)(d) for d in v),
            "dates": lambda v: isinstance(v, list) and all(type(d) is int for d in v),
            "time": _is_text,
            "minutes": _is_count,
            "paths": _is_texts,
        }
        for key in fields:
            (self.may if key in START_OPTIONAL else self.need)(start, key, tests[key], "start.")

    def limits(self, limits: Any) -> None:
        if not isinstance(limits, dict):
            self.wrong.append("limits has the wrong type")
            return
        self.only(limits, ("repeats", "deadline", "cost", "month"), "limits.")
        self.may(limits, "repeats", _is_count, "limits.")
        self.may(limits, "deadline", _is_text, "limits.")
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
        for key in ("run", "agent", "model", "plan", "deadline", "not_before", "for_each"):
            self.may(step, key, _is_text, where)
        self.may(step, "asked", lambda v: isinstance(v, (str, dict)), where)
        for key in ("one_by_one", "irreversible"):
            self.may(step, key, lambda v: isinstance(v, bool), where)
        for key in ("after", "choices"):
            self.may(step, key, _is_texts, where)
        self.may(step, "when", _is_answers, where)
        self.may(step, "person", _is_ids, where)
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
        self.may(proof, "person", _is_ids, at)
        self.may(proof, "back_to", _is_texts, at)
        self.may(proof, "when", _is_answers, at)
        self.may(proof, "tools", lambda v: isinstance(v, list) and all(_one_of(TOOLS)(t) for t in v), at)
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
    if plan.get("$schema") != "vpf/1.1":
        if "$schema" in plan:
            return [f'$schema is {json.dumps(plan["$schema"], ensure_ascii=False)}, not "vpf/1.1"']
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


def _ids_of(ids: str | list[str] | None) -> list[str]:
    """The ids of who does a step or a proof, as a list."""
    if ids is None:
        return []
    return [ids] if isinstance(ids, str) else ids


def _texts(step: Step) -> tuple[list[str], list[str]]:
    """The texts of a step that may hold references: its work's, then its proofs'."""
    proofs: list[str | None] = []
    for proof in proofs_of(step):
        proofs.extend([proof.get("run"), proof.get("check"), proof.get("ask"), proof.get("agent")])
        proofs.extend(_ids_of(proof.get("person")))
        proofs.extend(need["path"] for need in proof.get("needs", []))
    work: list[str | None] = [
        step["do"],
        *_texts_in(step.get("asked")),
        step.get("run"),
        step.get("agent"),
        *_ids_of(step.get("person")),
    ]
    return [text for text in work if isinstance(text, str)], [text for text in proofs if isinstance(text, str)]


def _proof_problems(step: Step, proof: Proof, add: Callable[[str, str | None], None]) -> None:
    fields = PROOF_KIND_FIELDS[proof["by"]]
    if any(key not in ("by", "back_to", "when") and key in proof and key not in fields for key in PROOF_FIELDS):
        add("proof.fields", None)
    if proof["by"] == "person" and "person" in proof and not _good_ids(proof["person"]):
        add("proof.person", None)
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
        if any(tool not in ("read", "internet") for tool in proof.get("tools", [])):
            add("proof.tools", None)


def _order_problems(plan: Plan, n: int, waited: set[int], add: Callable[[str, str | None], None]) -> None:
    """The problems of when a step is done: whom it waits for, its deadline, its choices, its answer, its items."""
    steps = plan["steps"]
    step = steps[n]
    ids = [other["id"] for other in steps]
    after = step.get("after")
    if after is not None and (any(name not in ids[:n] for name in after) or len(set(after)) != len(after)):
        add("step.after", None)
    if "deadline" in step and not is_deadline(step["deadline"]):
        add("step.deadline", None)
    if "not_before" in step:
        soonest, deadline = _instant(step["not_before"]), _instant(step.get("deadline", ""))
        late = soonest is not None and deadline is not None and soonest >= deadline
        if not is_deadline(step["not_before"]) or late:
            add("step.not_before", None)
    choices = step.get("choices")
    twice = choices is not None and len(set(choices)) != len(choices)
    if choices is not None and (len(choices) < 2 or any(_blank(c) for c in choices) or twice):
        add("step.choices", None)

    def for_one_answer(when: dict[str, str], own: bool) -> bool:
        entries = list(when.items())
        name, answer = entries[0] if entries else ("", "")
        at = ids.index(name) if name in ids else -1
        offered = steps[at].get("choices", []) if at >= 0 else []
        return len(entries) == 1 and (at in waited or (own and at == n)) and answer in offered

    when = step.get("when")
    if when is not None and not for_one_answer(when, own=False):
        add("step.when", None)
    for_each = step.get("for_each")
    if for_each is not None and (for_each not in ids or ids.index(for_each) not in waited):
        add("step.for_each", None)
    if "one_by_one" in step and for_each is None:
        add("step.one_by_one", None)
    for proof in proofs_of(step):
        proof_when = proof.get("when")
        if proof_when is not None and not for_one_answer(proof_when, own=True):
            add("proof.when", None)
        back = proof.get("back_to")
        if back is None:
            continue
        waits = all(
            name in ids and ids.index(name) in waited and steps[ids.index(name)].get("irreversible") is not True
            for name in back
        )
        if not back or len(set(back)) != len(back) or not waits or for_each is not None:
            add("proof.back_to", None)


def _step_problems(step: Step, seen: set[str], add: Callable[[str, str | None], None]) -> None:
    if not ID.fullmatch(step["id"]) or step["id"] in ("asked", "item"):
        add("step.id", None)
    if step["id"] in seen:
        add("step.duplicate", None)
    seen.add(step["id"])
    if _blank(step["do"]):
        add("step.do", None)
    if _blank(step.get("run")) if step["by"] == "algorithm" else "run" in step:
        add("step.run", None)
    asks_blank = "asked" in step and _asks_nothing(step["asked"])
    if _blank(step.get("plan")) or asks_blank if step["by"] == "plan" else "plan" in step or "asked" in step:
        add("step.plan", None)
    if step["by"] != "agent" and any(key in step for key in ("agent", "model", "tools")):
        add("step.agent", None)
    if "on_fail" in step and step["by"] != "algorithm":
        add("step.on_fail", None)
    if "person" in step and (step["by"] != "person" or not _good_ids(step["person"])):
        add("step.person", None)
    proofs = proofs_of(step)
    if step["by"] == "agent" and all("when" in proof for proof in proofs):
        add("proof.missing", None)
    if len(proofs) > 8:
        add("proof.count", None)
    for proof in proofs:
        _proof_problems(step, proof, add)


def _plan_problems(plan: Plan, add: Callable[[str | None, str, str | None], None]) -> None:
    if _blank(plan["wish"]):
        add(None, "plan.wish", None)
    if not 1 <= len(plan["steps"]) <= 200:
        add(None, "plan.steps", None)
    asked: Start = {"on": "asked"}
    start = plan.get("start", asked)
    if start["on"] == "schedule":
        dates = start.get("dates", [])
        if not start.get("days") and not dates:
            add(None, "start.days", None)
        if any(not 1 <= date <= 31 for date in dates) or len(set(dates)) != len(dates):
            add(None, "start.dates", None)
        if not TIME.fullmatch(start.get("time", "")):
            add(None, "start.time", None)
    if start["on"] == "every" and start.get("minutes") == 0:
        add(None, "start.minutes", None)
    if start["on"] == "files" and all(_blank(path) for path in start.get("paths", [])):
        add(None, "start.paths", None)
    begins = _instant(start["from"]) if "from" in start else None
    if "from" in start and begins is None:
        add(None, "start.from", None)
    if "until" in start:
        ends = _instant(start["until"])
        if ends is None or (begins is not None and ends <= begins):
            add(None, "start.until", None)
    limits = plan.get("limits", {})
    if "repeats" in limits and not 1 <= limits["repeats"] <= 100:
        add(None, "limits.repeats", None)
    if "deadline" in limits and not is_deadline(limits["deadline"]):
        add(None, "limits.deadline", None)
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
    waited = waited_for(plan["steps"])
    seen: set[str] = set()
    for n, step in enumerate(plan["steps"]):
        problem = _for_step(add, step["id"] or f"#{n + 1}")
        _step_problems(step, seen, problem)
        _order_problems(plan, n, waited[n], problem)
    if report.problems:
        return report

    ids = [step["id"] for step in plan["steps"]]
    for n, step in enumerate(plan["steps"]):
        work, proofs = _texts(step)
        # A proof comes after the work it proves, so it may also name its own step's answer.
        look_at = [(text, False) for text in work] + [(text, True) for text in proofs]
        for text_, in_proof in look_at:
            for match in REFERENCE.finditer(text_):
                name = match.group(1)
                base, *fields = name.split(".")
                shown = f"{{{{{name}}}}}"
                if any(not part for part in fields):
                    add(step["id"], "reference.unknown", shown)
                    continue
                if base == "asked":
                    continue
                if base == "item":
                    if "for_each" not in step:
                        add(step["id"], "reference.item", shown)
                    continue
                if base not in ids:
                    add(step["id"], "reference.unknown", shown)
                    continue
                at = ids.index(base)
                if at in waited[n] or (in_proof and at == n):
                    continue
                if at > n or (at == n and not in_proof):
                    add(step["id"], "reference.not_before", shown)
                else:
                    add(step["id"], "reference.not_waited", shown)
    return report
