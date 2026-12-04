"""A plan in VPF 1.1, as its JSON holds it."""

from typing import Literal, NotRequired, TypedDict

SCHEMA: Literal["vpf/1.1"] = "vpf/1.1"

By = Literal["agent", "algorithm", "person", "plan"]
Prover = Literal["algorithm", "agent", "person"]
Tool = Literal["read", "write", "commands", "internet", "screen"]
Day = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
#: A JSON value.
Json = str | int | float | bool | None | list["Json"] | dict[str, "Json"]


# When a run starts: `asked`, `schedule` (days, dates, time), `every` (minutes), `files` (paths) or `request`.
# Any start may have `from` and `until`: no run starts before or after these dates and times. The keys are
# written as a mapping, since `from` is a word of Python.
Start = TypedDict(
    "Start",
    {
        "on": Literal["asked", "schedule", "every", "files", "request"],
        "days": NotRequired[list[Day]],
        "dates": NotRequired[list[int]],
        "time": NotRequired[str],
        "minutes": NotRequired[int],
        "paths": NotRequired[list[str]],
        "from": NotRequired[str],
        "until": NotRequired[str],
    },
)


class Limits(TypedDict, total=False):
    """How far one run may go."""

    repeats: int
    #: When a run must be done: a date and time with its offset, or a duration from its start. No limit when absent.
    deadline: str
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
    #: For an agent: the only kinds of tools it may use, of `read` and `internet`. `read` alone when absent.
    tools: NotRequired[list[Tool]]
    ask: NotRequired[str]
    #: For a person: the person or the group asked, where any one answers for all.
    person: NotRequired[str | list[str]]
    #: Earlier steps a refusal may send the work back to.
    back_to: NotRequired[list[str]]
    #: The one answer of its own step, or of a step its step waits for, it is asked for, as `{"step": "answer"}`.
    when: NotRequired[dict[str, str]]


class Step(TypedDict):
    """One step of a plan."""

    id: str
    do: str
    by: By
    proof: NotRequired[Proof | list[Proof]]
    #: The earlier steps it waits for. When absent, it waits for the step written before it.
    after: NotRequired[list[str]]
    #: When it must be done: a date and time with its offset, or a duration from its start.
    deadline: NotRequired[str]
    #: The soonest it may start: a date and time with its offset, or a wait after the steps it waits for.
    not_before: NotRequired[str]
    #: The answers it may give, one of which it gives.
    choices: NotRequired[list[str]]
    #: The one answer of an earlier step it is done for, as `{"step": "answer"}`.
    when: NotRequired[dict[str, str]]
    #: The earlier step for each item of whose answer it is done.
    for_each: NotRequired[str]
    #: With `for_each`, `True` does the items one after the other.
    one_by_one: NotRequired[bool]
    run: NotRequired[str]
    on_fail: NotRequired[Literal["agent"]]
    agent: NotRequired[str]
    model: NotRequired[str]
    tools: NotRequired[list[Tool]]
    #: For a person: the person or the group that does it. The person who asked when absent.
    person: NotRequired[str | list[str]]
    plan: NotRequired[str]
    #: For a plan: what it is asked, its `{{asked}}`: a text, or named values read as `{{asked.name}}`.
    #: The step's `do` when absent.
    asked: NotRequired[str | dict[str, Json]]
    #: `True` when its work cannot be undone: the person who asked approves before it starts.
    irreversible: NotRequired[bool]


# Built by call, since `$schema` is no Python name.
Plan = TypedDict(
    "Plan",
    {
        "$schema": Literal["vpf/1.1"],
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
