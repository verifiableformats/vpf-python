"""What the checker tells about a plan."""

import json

from vpf import check


def test_a_file_that_is_not_json_is_not_a_plan() -> None:
    report = check("{ nope")
    assert not report.may_run
    assert report.plan is None
    problem = report.problems[0]
    assert problem.reason == "file.invalid"
    assert problem.step is None
    assert problem.detail is not None and problem.detail.startswith("not JSON")


def test_a_problem_names_its_step_its_sentence_and_its_detail() -> None:
    report = check(
        json.dumps(
            {
                "$schema": "vpf/1",
                "wish": "A report",
                "steps": [{"id": "write", "do": "Write about {{later}}.", "by": "agent", "proof": {"by": "person"}}],
            }
        )
    )
    assert not report.may_run
    assert report.plan is not None
    problem = report.problems[0]
    assert problem.reason == "reference.unknown"
    assert problem.step == "write"
    assert problem.message == "A text names something that is neither asked nor a step."
    assert str(problem) == (
        "reference.unknown: write: A text names something that is neither asked nor a step. ({{later}})"
    )


def test_a_problem_of_the_whole_plan_says_so() -> None:
    report = check(json.dumps({"$schema": "vpf/1", "wish": " ", "steps": [{"id": "a", "do": "A.", "by": "person"}]}))
    assert str(report.problems[0]) == "plan.wish: the whole plan: The plan does not say what the person wishes."


def test_booleans_are_not_counts() -> None:
    report = check(
        json.dumps(
            {
                "$schema": "vpf/1",
                "wish": "W",
                "limits": {"repeats": True},
                "steps": [{"id": "a", "do": "A.", "by": "person"}],
            }
        )
    )
    assert [problem.reason for problem in report.problems] == ["file.invalid"]
