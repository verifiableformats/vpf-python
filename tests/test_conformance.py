"""Every conformance case of the specification, and every example."""

import json
from pathlib import Path

import pytest

from vpf import REASONS, check

ROOT = Path(__file__).resolve().parent.parent
CASES = json.loads((ROOT / "conformance" / "cases.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=[case["plan"] for case in CASES])
def test_every_case_is_checked_as_the_specification_says(case: dict[str, object]) -> None:
    text = (ROOT / "conformance" / "plans" / str(case["plan"])).read_text(encoding="utf-8")
    found = {problem.reason for problem in check(text).problems}
    expected = set() if case["valid"] else set(case.get("reasons", []))  # type: ignore[call-overload]
    assert found == expected


@pytest.mark.parametrize("path", sorted((ROOT / "examples").glob("*.vpf.json")), ids=lambda path: path.name)
def test_every_example_may_run(path: Path) -> None:
    report = check(path.read_text(encoding="utf-8"))
    assert report.problems == []
    assert report.plan is not None
    assert report.may_run


def test_the_reasons_are_those_of_the_specification() -> None:
    expected = {reason for case in CASES for reason in case.get("reasons", [])}
    assert set(REASONS) == expected
