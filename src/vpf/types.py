"""A plan in VPF 1, as its JSON holds it."""

from typing import Literal, NotRequired, TypedDict

SCHEMA: Literal["vpf/1"] = "vpf/1"

By = Literal["agent", "algorithm", "person", "plan"]
Prover = Literal["algorithm", "agent", "person"]
Tool = Literal["read", "write", "commands", "internet", "screen"]
Day = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


class Start(TypedDict):
    """When a run starts: `asked`, `schedule` (days, time), `every` (minutes), `files` (paths) or `request`."""

    on: Literal["asked", "schedule", "every", "files", "request"]
    days: NotRequired[list[Day]]
    time: NotRequired[str]
    minutes: NotRequired[int]
    paths: NotRequired[list[str]]


class Limits(TypedDict, total=False):
    """How far one run may go."""

    repeats: int
    minutes: int
    cost: float
    month: float


class Need(TypedDict):
    """One thing the work must leave in the folder: `files`, `folder`, `names`, `headings` or `repository`."""

    need: Literal["files", "folder", "names", "headings", "repository"]
    path: str
    at_least: NotRequired[int]
    files: NotRequired[str]
    headings: NotRequired[list[str]]
    branch: NotRequired[str]


class Proof(TypedDict):
    """What proves a step's work."""

    by: Prover
    run: NotRequired[str]
    needs: NotRequired[list[Need]]
    check: NotRequired[str]
    agent: NotRequired[str]
    model: NotRequired[str]
    ask: NotRequired[str]


class Step(TypedDict):
    """One step of a plan."""

    id: str
    do: str
    by: By
    proof: NotRequired[Proof | list[Proof]]
    run: NotRequired[str]
    on_fail: NotRequired[Literal["agent"]]
    agent: NotRequired[str]
    model: NotRequired[str]
    tools: NotRequired[list[Tool]]
    plan: NotRequired[str]


# Built by call, since `$schema` is no Python name.
Plan = TypedDict(
    "Plan",
    {
        "$schema": Literal["vpf/1"],
        "wish": str,
        "start": NotRequired[Start],
        "limits": NotRequired[Limits],
        "steps": list[Step],
    },
)
Plan.__doc__ = "A plan: a wish, and the steps that get there."


def proofs_of(step: Step) -> list[Proof]:
    """The proofs of a step, as a list."""
    proof = step.get("proof")
    if proof is None:
        return []
    return proof if isinstance(proof, list) else [proof]
