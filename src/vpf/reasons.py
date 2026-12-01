"""Every reason a checker gives, as the specification names them, with the sentence that tells it."""

from typing import Final

#: Every reason, with its sentence.
REASONS: Final[dict[str, str]] = {
    "file.invalid": "The file is not a plan in VPF 1.",
    "plan.wish": "The plan does not say what the person wishes.",
    "plan.steps": "The plan has no step, or more than 200.",
    "start.days": "A schedule has no day.",
    "start.time": "A schedule's time is not HH:MM from 00:00 to 23:59.",
    "start.minutes": "A run every so many minutes is set to 0.",
    "start.paths": "A start on files names no path.",
    "limits.repeats": "Repeats are not 1 to 100.",
    "limits.minutes": "The minutes of a run are not 1 to 10080.",
    "limits.cost": "The cost of a run is not more than 0.",
    "limits.month": "The cost of a month is not more than 0.",
    "step.id": "An id is not 1 to 24 small letters, digits or -, or is asked.",
    "step.duplicate": "Two steps have the same id.",
    "step.do": "A step does not say what to do.",
    "step.run": "An algorithm has no command, or a step done by someone else has one.",
    "step.plan": "A step done by a plan names none, or a step done by someone else names one.",
    "step.agent": "A step no agent does chooses an agent, a model or tools.",
    "step.on_fail": "A step that is not an algorithm has someone behind it.",
    "proof.missing": "A step an agent does has no proof.",
    "proof.misplaced": "A step a person or another plan does carries a proof.",
    "proof.count": "A step has more than 8 proofs.",
    "proof.algorithm": "A proof by an algorithm has neither a command nor needs, or has both.",
    "proof.agent": "A proof by an agent does not say what to look for.",
    "proof.same_agent": "The agent that does a step is the one that judges it.",
    "proof.fields": "A proof has a field of another kind of proof.",
    "need.path": "A need has no path, or its path is outside the folder.",
    "need.at_least": "A need of files asks for at least 0.",
    "need.files": "A need of names does not say which files.",
    "need.headings": "A need of headings names no heading.",
    "reference.unknown": "A text names something that is neither asked nor a step.",
    "reference.not_before": "A text names its own step or a later one where it may not.",
}
