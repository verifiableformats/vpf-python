"""A plan as a person reads it: for each step, what to do, who does it and what proves it."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .types import Plan, Proof, Step, proofs_of

NONE = {
    "person": "Their word stands.",
    "algorithm": "The command ends without an error.",
    "plan": "The other plan's own proofs.",
    "agent": "Nothing yet.",
}
UNITS = {"W": "week", "D": "day", "H": "hour", "M": "minute", "S": "second"}
BEHIND = "If the command fails, an agent fixes what stands in the way, and the command runs again as the proof."


@dataclass(frozen=True)
class ProofWords:
    """One proof, in words."""

    #: What must happen, such as "A command must pass:".
    says: str
    #: The command or the paths, when there are.
    code: str | None = None
    #: What an agent must find true, or what the person is asked.
    quote: str | None = None

    def __str__(self) -> str:
        """The proof on one line."""
        line = self.says
        if self.code is not None:
            line += f" `{self.code}`"
        if self.quote is not None:
            line += f" “{self.quote}”"
        return line


@dataclass(frozen=True)
class StepWords:
    """One step, in words."""

    #: The step's place, from 1.
    number: int
    #: The step's id.
    id: str
    #: What to do.
    what: str
    #: Who does it, such as "An algorithm runs `make test`".
    who: str
    #: The answers it may give, when it offers choices; empty otherwise.
    choices: list[str] = field(default_factory=list)
    #: When it starts and whether it runs, one sentence each; empty when it simply follows the step before it.
    when: list[str] = field(default_factory=list)
    #: What proves it, one line per proof.
    proofs: list[ProofWords] = field(default_factory=list)


def _listed(words: list[str], last_with: str = "and") -> str:
    """Words in a list: "ana", "ana and bruno", "ana, bruno and carla"; or joined by another word."""
    return "".join(words) if len(words) < 2 else f"{', '.join(words[:-1])} {last_with} {words[-1]}"


def _ids(ids: str | list[str]) -> list[str]:
    return [ids] if isinstance(ids, str) else ids


def deadline_words(text: str) -> str:
    """A deadline, in words: "within 7 days", or "by 2027-01-15 18:00 (-03:00)"."""
    return f"{'within' if text.startswith('P') else 'by'} {_time_words(text)}"


def _not_before_words(text: str, waits: list[str]) -> str:
    """The soonest a step may start, in words: "Not before 7 days after slab.", or a date.

    `waits` are the steps it waits for first, as written.
    """
    if not text.startswith("P"):
        return f"Not before {_time_words(text)}."
    return f"Not before {_time_words(text)} after {_listed(waits) if waits else 'the run starts'}."


def _time_words(text: str) -> str:
    """A duration in words, "7 days", or a date and time, "2027-01-15 18:00 (-03:00)"."""
    if text.startswith("P"):
        parts = [
            f"{int(number)} {UNITS[unit]}{'' if int(number) == 1 else 's'}"
            for number, unit in re.findall(r"(\d+)([WDHMS])", text.replace("T", "", 1))
            if int(number) > 0
        ]
        return _listed(parts)
    date, _, time = text.partition("T")
    zone = re.search(r"(Z|[+-]\d{2}:\d{2})$", time)
    shown = "" if zone is None else "UTC" if zone.group(1) == "Z" else zone.group(1)
    return f"{date} {time[:5]} ({shown})"


def _when_words(step: Step, waits: list[str]) -> list[str]:
    """When a step starts and whether it runs, in words."""
    said = []
    after = step.get("after")
    if after is not None:
        said.append(f"After {_listed(after)}." if after else "At the start of the run, beside the other steps.")
    for id_, answer in step.get("when", {}).items():
        said.append(f"Only when {id_} answers “{answer}”.")
    for_each = step.get("for_each", "")
    if for_each.strip():
        together = "one after the other" if step.get("one_by_one") is True else "all at the same time"
        said.append(f"Once for each item of {for_each}, {together}.")
    not_before = step.get("not_before", "")
    if not_before.strip():
        said.append(_not_before_words(not_before, waits))
    deadline = step.get("deadline", "")
    if deadline.strip():
        said.append(f"It must be done {deadline_words(deadline)}.")
    if step.get("irreversible") is True:
        said.append("It cannot be undone: the person who asked approves before it starts.")
    return said


def _person_words(step: Step) -> str:
    if "person" not in step:
        return "The person who asked"
    ids = _ids(step["person"])
    return _listed(ids) + (", together" if len(ids) > 1 else "")


def _proof_words(proof: Proof) -> ProofWords:
    if proof["by"] == "algorithm":
        if "run" in proof:
            return ProofWords("A command must pass:", code=proof["run"])
        return ProofWords("These must be there:", code=", ".join(need["path"] for need in proof.get("needs", [])))
    if proof["by"] == "agent":
        reads_web = "internet" in proof.get("tools", [])
        says = "Another agent, which may read the web, must find this true:" if reads_web else None
        return ProofWords(says or "Another agent must find this true:", quote=proof.get("check"))
    # Any one of a group answers for all.
    who = _listed(_ids(proof["person"]), "or") if "person" in proof else "The person who asked"
    ask = proof.get("ask")
    if ask is not None and ask.strip():
        return ProofWords(f"{who} answers yes to:", quote=ask)
    return ProofWords(f"{who} approves.")


def _json_words(value: object) -> str:
    """A value as words: a text as it is, anything else as compact JSON."""
    return value if isinstance(value, str) else json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def _asked_words(step: Step) -> str:
    asked = step.get("asked")
    if isinstance(asked, dict):
        said = (f"{name}: {_json_words(value)}" for name, value in sorted(asked.items()))
        return f", asked “{', '.join(said)}”"
    return f", asked “{asked}”" if asked is not None and asked.strip() else ""


def words(plan: Plan) -> list[StepWords]:
    """The steps of a plan, in words."""
    steps = []
    for n, step in enumerate(plan["steps"]):
        who = {
            "agent": "An agent",
            "algorithm": f"An algorithm runs `{step.get('run', '')}`",
            "person": _person_words(step),
            "plan": f"Another plan: `{step.get('plan', '')}`{_asked_words(step)}",
        }[step["by"]]
        proofs: list[ProofWords] = []
        for proof in proofs_of(step):
            proofs.append(_proof_words(proof))
            for id_, answer in proof.get("when", {}).items():
                proofs.append(ProofWords(f"Only when {id_} answers “{answer}”."))
            back = proof.get("back_to")
            if back:
                proofs.append(ProofWords(f"If it refuses, the work may go back to {_listed(back, 'or')}."))
        if not proofs:
            proofs.append(ProofWords(NONE[step["by"]]))
        if step.get("on_fail") == "agent":
            proofs.append(ProofWords(BEHIND))
        steps.append(
            StepWords(
                number=n + 1,
                id=step["id"],
                what=step["do"],
                who=who,
                choices=list(step.get("choices", [])),
                when=_when_words(step, step.get("after", [plan["steps"][n - 1]["id"]] if n > 0 else [])),
                proofs=proofs,
            )
        )
    return steps


def words_text(plan: Plan) -> str:
    """The plan in words, as plain text."""
    text = f"The wish: {plan['wish']}\n"
    for step in words(plan):
        text += f"\nStep {step.number} · {step.id}\n  What to do:     {step.what}\n"
        if step.choices:
            text += f"  Answers one of: {', '.join(step.choices)}\n"
        for i, when in enumerate(step.when):
            label = "When:" if i == 0 else ""
            text += f"  {label:<15} {when}\n"
        text += f"  Who does it:    {step.who}\n"
        for i, proof in enumerate(step.proofs):
            label = "What proves it:" if i == 0 else ""
            text += f"  {label:<15} {proof}\n"
    return text
