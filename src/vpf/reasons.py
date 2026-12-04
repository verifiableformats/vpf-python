"""Every reason a checker gives, as the specification names them, with the sentence that tells it."""

from typing import Final

#: Every reason, with its sentence.
REASONS: Final[dict[str, str]] = {
    "file.invalid": "The file is not a plan in VPF 1.1.",
    "plan.wish": "The plan does not say what the person wishes.",
    "plan.steps": "The plan has no step, or more than 200.",
    "start.days": "A schedule names no day of the week and no day of the month.",
    "start.dates": "A day of the month is not 1 to 31, or is named twice.",
    "start.time": "A schedule's time is not HH:MM from 00:00 to 23:59.",
    "start.minutes": "A run every so many minutes is set to 0.",
    "start.paths": "A start on files names no path.",
    "start.from": "When runs may start from is not a date and time with its offset.",
    "start.until": "When runs may start until is not a date and time with its offset, or is not after from.",
    "limits.repeats": "Repeats are not 1 to 100.",
    "limits.deadline": "The deadline of a run is neither a date and time with its offset nor a duration above zero.",
    "limits.cost": "The cost of a run is not more than 0.",
    "limits.month": "The cost of a month is not more than 0.",
    "step.id": "An id is not 1 to 24 small letters, digits or -, or is asked or item.",
    "step.duplicate": "Two steps have the same id.",
    "step.do": "A step does not say what to do.",
    "step.run": "An algorithm has no command, or a step done by someone else has one.",
    "step.plan": (
        "A step done by a plan names none or asks it a blank text or an empty object, or a step done by someone else"
        " names one or says what it asks one."
    ),
    "step.agent": "A step no agent does chooses an agent, a model or tools.",
    "step.on_fail": "A step that is not an algorithm has someone behind it.",
    "step.person": "A step that is not a person's names a person, or names a blank id, no id or an id twice.",
    "step.after": "A step waits for a step that is not written before it, or names one twice.",
    "step.deadline": "A deadline is neither a date and time with its offset nor a duration above zero.",
    "step.not_before": (
        "When a step may start is neither a date and time with its offset nor a duration above zero, "
        "or is a date not before its deadline."
    ),
    "step.choices": "A step has fewer than 2 choices, a blank one, or one twice.",
    "step.when": "A step is not for one answer of a step it waits for and that has that choice.",
    "step.for_each": "A step is done for each item of a step it does not wait for.",
    "step.one_by_one": "A step does its items one by one but is not done for each item.",
    "proof.missing": "A step an agent does has no proof, or only proofs for one answer of a choice.",
    "proof.count": "A step has more than 8 proofs.",
    "proof.algorithm": "A proof by an algorithm has neither a command nor needs, or has both.",
    "proof.agent": "A proof by an agent does not say what to look for.",
    "proof.same_agent": "The agent that does a step is the one that judges it.",
    "proof.fields": "A proof has a field of another kind of proof.",
    "proof.tools": "The agent that proves is given a kind of tool other than read and internet.",
    "proof.person": "A proof by a person names a blank id, no id or an id twice.",
    "proof.back_to": (
        "A proof sends work back to no step, to a step twice, to a step its step does not wait for"
        " or that cannot be undone, or from a step done for each item."
    ),
    "proof.when": "A proof is not for one answer of its own step or one it waits for, that has that choice.",
    "need.path": "A need has no path, or its path is outside the folder.",
    "need.at_least": "A need of files asks for at least 0.",
    "need.files": "A need of names does not say which files.",
    "need.headings": "A need of headings names no heading.",
    "reference.unknown": "A text names something that is neither asked nor a step.",
    "reference.not_before": "A text names its own step or a later one where it may not.",
    "reference.not_waited": "A text names an earlier step that its step does not wait for.",
    "reference.item": "A text names item in a step that is not done for each item.",
}
