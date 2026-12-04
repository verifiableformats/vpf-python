"""The `vpf` command, run as a person runs it."""

import json
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def vpf(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "vpf", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={"PYTHONPATH": str(ROOT / "src"), "PYTHONIOENCODING": "utf-8"},
        check=False,
    )


def test_check_passes_a_plan_that_may_run() -> None:
    run = vpf("check", "examples/monthly-sales-report.vpf.json")
    assert run.returncode == 0
    assert run.stdout == "examples/monthly-sales-report.vpf.json: no problems, it may run\n"


def test_check_tells_every_problem_and_fails() -> None:
    run = vpf("check", "conformance/plans/several-problems.vpf.json")
    assert run.returncode == 1
    assert run.stdout.startswith("conformance/plans/several-problems.vpf.json: 5 problems\n")
    assert "  step.id: Count: An id is not 1 to 24 small letters, digits or -, or is asked or item.\n" in run.stdout


def test_check_answers_in_json() -> None:
    run = vpf("check", "--json", "examples/blog-post.vpf.json", "conformance/plans/plan-wish-blank.vpf.json")
    assert run.returncode == 1
    answers = json.loads(run.stdout)
    assert [answer["may_run"] for answer in answers] == [True, False]
    assert answers[1]["problems"][0]["reason"] == "plan.wish"
    assert answers[1]["problems"][0]["step"] is None


def test_show_says_a_plan_in_words() -> None:
    run = vpf("show", "examples/blog-post.vpf.json")
    assert run.returncode == 0
    assert run.stdout.startswith("The wish: ")
    assert "Step 1 · " in run.stdout


def test_a_file_that_cannot_be_read_ends_with_two() -> None:
    run = vpf("check", "none.vpf.json")
    assert run.returncode == 2
    assert "vpf: cannot read none.vpf.json" in run.stderr


def test_version_says_the_version_of_the_package() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))
    run = vpf("--version")
    assert run.returncode == 0
    assert run.stdout == f"vpf {project['project']['version']}\n"


def test_check_says_its_version_when_it_does_not_know_a_field() -> None:
    run = vpf("check", "conformance/plans/file-unknown-step-field.vpf.json")
    assert run.returncode == 1
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    hint = f"  This is vpf {version}, and VPF 1.1 is still a draft: a newer vpf may know a field this one does not.\n"
    assert run.stdout.endswith(hint), run.stdout
    assert hint not in vpf("check", "conformance/plans/several-problems.vpf.json").stdout
