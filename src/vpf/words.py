"""A plan as a person reads it: for each step, what to do, who does it and what proves it."""

from __future__ import annotations

from dataclasses import dataclass, field

from .types import Plan, Proof, proofs_of

NONE = {
    "person": "Their word stands.",
    "algorithm": "The command ends without an error.",
    "plan": "The other plan's own proofs.",
    "agent": "Nothing yet.",
}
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
    #: What proves it, one line per proof.
    proofs: list[ProofWords] = field(default_factory=list)


def _proof_words(proof: Proof) -> ProofWords:
    if proof["by"] == "algorithm":
        if "run" in proof:
            return ProofWords("A command must pass:", code=proof["run"])
        return ProofWords("These must be there:", code=", ".join(need["path"] for need in proof.get("needs", [])))
    if proof["by"] == "agent":
        return ProofWords("Another agent must find this true:", quote=proof.get("check"))
    ask = proof.get("ask")
    if ask is not None and ask.strip():
        return ProofWords("The person answers yes to:", quote=ask)
    return ProofWords("The person approves.")


def words(plan: Plan) -> list[StepWords]:
    """The steps of a plan, in words."""
    steps = []
    for n, step in enumerate(plan["steps"]):
        who = {
            "agent": "An agent",
            "algorithm": f"An algorithm runs `{step.get('run', '')}`",
            "person": "A person",
            "plan": f"Another plan: `{step.get('plan', '')}`",
        }[step["by"]]
        proofs = [_proof_words(proof) for proof in proofs_of(step)]
        if not proofs:
            proofs.append(ProofWords(NONE[step["by"]]))
        if step.get("on_fail") == "agent":
            proofs.append(ProofWords(BEHIND))
        steps.append(StepWords(number=n + 1, id=step["id"], what=step["do"], who=who, proofs=proofs))
    return steps


def words_text(plan: Plan) -> str:
    """The plan in words, as plain text."""
    text = f"The wish: {plan['wish']}\n"
    for step in words(plan):
        text += f"\nStep {step.number} · {step.id}\n  What to do:     {step.what}\n  Who does it:    {step.who}\n"
        for i, proof in enumerate(step.proofs):
            label = "What proves it:" if i == 0 else ""
            text += f"  {label:<15} {proof}\n"
    return text
