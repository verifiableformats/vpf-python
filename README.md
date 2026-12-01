# VPF for Python

Read, check and show plans in the [Verifiable Plan Format](https://verifiableplanformat.org) (VPF), from Python.
Every step of a plan says what is wanted, who does it and what proves it is done.

```sh
pip install verifiableplanformat
```

The package is imported as `vpf`. It needs Python 3.11 or later and nothing else.

## Check a plan

```python
from vpf import check

report = check(text)
if report.may_run:
    print(report.plan["wish"])
else:
    for problem in report.problems:
        print(problem)  # reason: step: sentence (detail)
```

`check` tells every problem the specification names, each with its reason (such as `step.id`), the step it is
about (`None` for the whole plan), its sentence and, at times, a detail. A plan with problems may not run. A plan
is the plain JSON object, typed with `TypedDict`.

## Show a plan in words

```python
from vpf import check, words, words_text

plan = check(text).plan
if plan is not None:
    print(words_text(plan))  # the plan as plain text
    print(words(plan))  # the same, step by step, as data
```

## The command

```sh
vpf check plan.vpf.json           # every problem; ends with 1 when a plan may not run
vpf check --json *.vpf.json       # the same, in JSON
vpf show plan.vpf.json            # the plan in words
python -m vpf check plan.vpf.json # the same, without the script
```

The command, its output and the words are the same as those of the
[Rust SDK](https://github.com/verifiableplanformat/rust-sdk).

## Conformance

`conformance/` and `examples/` are copied from the [specification](https://github.com/verifiableplanformat/vpf),
and the tests check every case and every example. `scripts/sync-conformance.sh path/to/vpf` copies them again.

## Development

```sh
pip install pytest ruff mypy
ruff check . && ruff format --check .
mypy
pytest
```

Commits follow [Conventional Commits](https://www.conventionalcommits.org) and carry a `Signed-off-by` line.

## License

[Apache License 2.0](LICENSE).
