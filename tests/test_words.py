"""A plan in words, the same in every SDK."""

from vpf import ProofWords, check, deadline_words, words, words_text

TEXT = """{
  "$schema": "vpf/1.1",
  "wish": "The report, sent",
  "steps": [
    { "id": "numbers", "do": "Export the sales.", "by": "algorithm", "run": "export", "on_fail": "agent" },
    { "id": "report", "do": "Write the report.", "by": "agent",
      "proof": [{ "by": "algorithm", "needs": [{ "need": "files", "path": "report.md" }] },
                { "by": "person", "ask": "Send it?" }] },
    { "id": "send", "do": "Send it.", "by": "person" }
  ]
}"""

EXPECTED = """The wish: The report, sent

Step 1 · numbers
  What to do:     Export the sales.
  Who does it:    An algorithm runs `export`
  What proves it: The command ends without an error.
                  If the command fails, an agent fixes what stands in the way, and the command runs again as the proof.

Step 2 · report
  What to do:     Write the report.
  Who does it:    An agent
  What proves it: These must be there: `report.md`
                  The person who asked answers yes to: “Send it?”

Step 3 · send
  What to do:     Send it.
  Who does it:    The person who asked
  What proves it: Their word stands.
"""


def test_a_plan_reads_in_words() -> None:
    plan = check(TEXT).plan
    assert plan is not None
    assert words_text(plan) == EXPECTED


def test_each_steps_words_are_given_as_data() -> None:
    plan = check(TEXT).plan
    assert plan is not None
    first, second, _ = words(plan)
    assert first.number == 1
    assert first.who == "An algorithm runs `export`"
    assert second.proofs[1] == ProofWords(says="The person who asked answers yes to:", quote="Send it?")


HIRE = """{
  "$schema": "vpf/1.1",
  "wish": "A new hire",
  "steps": [
    { "id": "kind", "do": "Choose the contract.", "by": "person", "person": "finance",
      "choices": ["employment", "agreement"], "deadline": "P1DT12H" },
    { "id": "candidates", "do": "List them.", "by": "algorithm", "run": "list", "after": [] },
    { "id": "interviews", "do": "Interview {{item}}.", "by": "person",
      "person": ["ana", "bruno", "carla"], "after": ["kind", "candidates"],
      "when": { "kind": "employment" }, "for_each": "candidates",
      "deadline": "2027-01-15T18:00:00-03:00",
      "proof": { "by": "person", "person": ["ana", "bruno"], "ask": "Done?" } }
  ]
}"""

HIRE_EXPECTED = """The wish: A new hire

Step 1 · kind
  What to do:     Choose the contract.
  Answers one of: employment, agreement
  When:           It must be done within 1 day and 12 hours.
  Who does it:    finance
  What proves it: Their word stands.

Step 2 · candidates
  What to do:     List them.
  When:           At the start of the run, beside the other steps.
  Who does it:    An algorithm runs `list`
  What proves it: The command ends without an error.

Step 3 · interviews
  What to do:     Interview {{item}}.
  When:           After kind and candidates.
                  Only when kind answers “employment”.
                  Once for each item of candidates, all at the same time.
                  It must be done by 2027-01-15 18:00 (-03:00).
  Who does it:    ana, bruno and carla, together
  What proves it: ana or bruno answers yes to: “Done?”
"""


def test_people_order_choices_and_items_read_in_words() -> None:
    report = check(HIRE)
    assert report.problems == []
    assert report.plan is not None
    assert words_text(report.plan) == HIRE_EXPECTED
    assert words(report.plan)[0].choices == ["employment", "agreement"]


def test_deadlines_read_in_words() -> None:
    assert deadline_words("P2W") == "within 2 weeks"
    assert deadline_words("PT1H30M") == "within 1 hour and 30 minutes"
    assert deadline_words("2027-01-15T18:00:00Z") == "by 2027-01-15 18:00 (UTC)"


def test_a_proof_that_sends_work_back_says_where() -> None:
    report = check("""{
      "$schema": "vpf/1.1",
      "wish": "A report",
      "steps": [
        { "id": "a", "do": "Write a.md.", "by": "person", "after": [] },
        { "id": "b", "do": "Write b.md.", "by": "person", "after": [] },
        { "id": "c", "do": "Write c.md.", "by": "person", "after": [] },
        { "id": "report", "do": "Join the parts in report.md.", "by": "algorithm", "run": "cat a.md b.md > report.md",
          "after": ["a", "b"], "proof": { "by": "person", "person": "editor", "ask": "Right?", "back_to": ["a", "b"] } }
      ]
    }""")
    assert report.problems == []
    assert report.plan is not None
    assert words_text(report.plan).endswith(
        "Step 4 · report\n"
        "  What to do:     Join the parts in report.md.\n"
        "  When:           After a and b.\n"
        "  Who does it:    An algorithm runs `cat a.md b.md > report.md`\n"
        "  What proves it: editor answers yes to: “Right?”\n"
        "                  If it refuses, the work may go back to a or b.\n"
    )


def test_a_step_that_waits_says_from_when() -> None:
    report = check("""{
      "$schema": "vpf/1.1",
      "wish": "A wall",
      "steps": [
        { "id": "slab", "do": "Pour the slab.", "by": "person" },
        { "id": "walls", "do": "Raise the walls.", "by": "person", "not_before": "P7D", "deadline": "P15D" },
        { "id": "roof", "do": "Put on the roof.", "by": "person", "after": [], "not_before": "PT2H" },
        { "id": "paint", "do": "Paint.", "by": "person", "not_before": "2027-04-01T07:00-03:00" }
      ]
    }""")
    assert report.problems == []
    assert report.plan is not None
    shown = words_text(report.plan)
    for line in (
        "  When:           Not before 7 days after slab.\n                  It must be done within 15 days.\n",
        "  When:           At the start of the run, beside the other steps.\n"
        "                  Not before 2 hours after the run starts.\n",
        "  When:           Not before 2027-04-01 07:00 (-03:00).\n",
    ):
        assert line in shown, shown


def test_a_plans_step_says_what_it_asks_and_a_judge_says_it_reads_the_web() -> None:
    report = check("""{
      "$schema": "vpf/1.1",
      "wish": "A new colleague with accounts",
      "steps": [
        { "id": "pick", "do": "Name the one to hire.", "by": "person" },
        { "id": "accounts", "do": "Open the accounts of {{pick}}.", "by": "plan", "plan": "onboarding",
          "asked": "{{pick}}" },
        { "id": "brief", "do": "Write brief.md.", "by": "agent",
          "proof": { "by": "agent", "check": "Its sources say it.", "tools": ["read", "internet"] } }
      ]
    }""")
    assert report.problems == []
    assert report.plan is not None
    shown = words_text(report.plan)
    for line in (
        "  Who does it:    Another plan: `onboarding`, asked “{{pick}}”\n",
        "  What proves it: Another agent, which may read the web, must find this true: “Its sources say it.”\n",
    ):
        assert line in shown, shown


def test_a_proof_for_one_path_and_work_that_cannot_be_undone_are_said() -> None:
    report = check("""{
      "$schema": "vpf/1.1",
      "wish": "A release",
      "steps": [
        { "id": "design", "do": "Answer mac or cloud.", "by": "person", "choices": ["mac", "cloud"] },
        { "id": "build", "do": "Build it.", "by": "agent",
          "proof": [ { "by": "algorithm", "run": "make test" },
                     { "by": "person", "ask": "Works on the Mac?", "when": { "design": "mac" } } ] },
        { "id": "push", "do": "Push the tag.", "by": "algorithm", "run": "git push", "irreversible": true }
      ]
    }""")
    assert report.problems == []
    assert report.plan is not None
    shown = words_text(report.plan)
    for line in [
        "                  The person who asked answers yes to: “Works on the Mac?”\n"
        "                  Only when design answers “mac”.\n",
        "  When:           It cannot be undone: the person who asked approves before it starts.\n",
    ]:
        assert line in shown, f"{line}\n{shown}"
