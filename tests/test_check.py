"""What the checker tells about a plan."""

import json

from vpf import check, is_deadline, words_text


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
                "$schema": "vpf/1.1",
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
    report = check(json.dumps({"$schema": "vpf/1.1", "wish": " ", "steps": [{"id": "a", "do": "A.", "by": "person"}]}))
    assert str(report.problems[0]) == "plan.wish: the whole plan: The plan does not say what the person wishes."


def test_booleans_are_not_counts() -> None:
    report = check(
        json.dumps(
            {
                "$schema": "vpf/1.1",
                "wish": "W",
                "limits": {"repeats": True},
                "steps": [{"id": "a", "do": "A.", "by": "person"}],
            }
        )
    )
    assert [problem.reason for problem in report.problems] == ["file.invalid"]


GOOD_DEADLINES = [
    "P7D",
    "P2W",
    "PT45M",
    "P1DT12H",
    "PT0H30M",
    "2027-01-15T18:00-03:00",
    "2027-01-15T18:00:00Z",
    "2028-02-29T09:30:15.250+05:30",
]
BAD_DEADLINES = [
    "",
    "P",
    "PT",
    "P1DT",
    "P0D",
    "PT0S",
    "P1M",
    "P1Y",
    "P1W2D",
    "P1.5D",
    "7 days",
    "2027-01-15",
    "2027-01-15T18:00",
    "2027-02-29T09:00Z",
    "2027-13-01T09:00Z",
    "2027-01-15T24:00Z",
    "2027-01-15t18:00z",
    "2027-01-15T18:00:00.Z",
]


def test_deadlines_are_dates_with_offsets_or_durations_above_zero() -> None:
    assert [text for text in GOOD_DEADLINES if not is_deadline(text)] == []
    assert [text for text in BAD_DEADLINES if is_deadline(text)] == []


def test_a_start_keeps_the_dates_from_and_until_which_runs_start() -> None:
    report = check(
        json.dumps(
            {
                "$schema": "vpf/1.1",
                "wish": "The monthly sales report",
                "start": {
                    "on": "schedule",
                    "dates": [1],
                    "time": "08:00",
                    "from": "2027-01-15T00:00-03:00",
                    "until": "2027-06-30T23:59-03:00",
                },
                "steps": [{"id": "numbers", "do": "Export the sales.", "by": "algorithm", "run": "export-sales"}],
            }
        )
    )
    assert report.may_run
    assert report.plan is not None
    start = report.plan.get("start")
    assert start is not None
    assert start.get("from") == "2027-01-15T00:00-03:00"
    assert start.get("until") == "2027-06-30T23:59-03:00"


def test_a_plan_s_step_asks_with_named_values_and_does_its_items_one_by_one() -> None:
    asked = {"piece": "{{item}}", "branch": "v3", "attempts": 2, "files": ["notes/{{item}}.md"]}
    report = check(
        json.dumps(
            {
                "$schema": "vpf/1.1",
                "wish": "Every round built",
                "steps": [
                    {
                        "id": "pieces",
                        "do": "List the pieces, one per line.",
                        "by": "algorithm",
                        "run": "cat pieces.txt",
                    },
                    {
                        "id": "rounds",
                        "do": "Build the round {{item}}.",
                        "by": "plan",
                        "plan": "round",
                        "for_each": "pieces",
                        "one_by_one": True,
                        "asked": asked,
                    },
                ],
            }
        )
    )
    assert report.problems == []
    assert report.plan is not None
    step = report.plan["steps"][1]
    assert step.get("one_by_one") is True
    assert step.get("asked") == asked
    said = words_text(report.plan)
    assert 'asked “attempts: 2, branch: v3, files: ["notes/{{item}}.md"], piece: {{item}}”' in said
    assert "one after the other" in said
