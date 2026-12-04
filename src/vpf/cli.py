"""`vpf`: check plans in the Verifiable Plan Format and show them in words."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .check import Report, check
from .words import words_text


def _read(file: str) -> str | None:
    try:
        return Path(file).read_text(encoding="utf-8")
    except OSError as error:
        print(f"vpf: cannot read {file}: {error.strerror or error}", file=sys.stderr)
        return None


def _print_problems(file: str, report: Report) -> None:
    count = len(report.problems)
    print(f"{file}: {count} {'problem' if count == 1 else 'problems'}")
    for problem in report.problems:
        print(f"  {problem}")
    if any("is not a field of VPF 1.1" in (problem.detail or "") for problem in report.problems):
        print(f"  {_draft_words()}")


def _draft_words() -> str:
    """What a checker says when it does not know a field: which one it is, while the version is a draft."""
    return f"This is vpf {__version__}, and VPF 1.1 is still a draft: a newer vpf may know a field this one does not."


def _check(files: list[str], as_json: bool) -> int:
    answers = []
    all_run = True
    for file in files:
        text = _read(file)
        if text is None:
            return 2
        report = check(text)
        all_run = all_run and report.may_run
        if as_json:
            problems = [
                {"reason": p.reason, "step": p.step, "message": p.message, "detail": p.detail} for p in report.problems
            ]
            answers.append({"file": file, "may_run": report.may_run, "problems": problems})
        elif report.may_run:
            print(f"{file}: no problems, it may run")
        else:
            _print_problems(file, report)
    if as_json:
        print(json.dumps(answers, indent=2, ensure_ascii=False))
    return 0 if all_run else 1


def _show(file: str) -> int:
    text = _read(file)
    if text is None:
        return 2
    report = check(text)
    if report.plan is not None and report.may_run:
        sys.stdout.write(words_text(report.plan))
        return 0
    _print_problems(file, report)
    return 1


def main(argv: list[str] | None = None) -> int:
    """Run the command, and give the code it ends with."""
    parser = argparse.ArgumentParser(
        prog="vpf", description="Check plans in the Verifiable Plan Format (VPF) and show them in words."
    )
    parser.add_argument("--version", action="version", version=f"vpf {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    checking = commands.add_parser(
        "check", help="Check plans and tell every problem. Ends with 1 when one may not run."
    )
    checking.add_argument("files", nargs="+", help="The plan files.")
    checking.add_argument("--json", action="store_true", help="Answer in JSON.")
    showing = commands.add_parser("show", help="Say a plan in words: what to do, who does it and what proves it.")
    showing.add_argument("file", help="The plan file.")
    arguments = parser.parse_args(argv)
    if arguments.command == "check":
        return _check(arguments.files, arguments.json)
    return _show(arguments.file)


if __name__ == "__main__":
    sys.exit(main())
