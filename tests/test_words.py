"""A plan in words, the same in every SDK."""

from vpf import ProofWords, check, words, words_text

TEXT = """{
  "$schema": "vpf/1",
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
                  The person answers yes to: “Send it?”

Step 3 · send
  What to do:     Send it.
  Who does it:    A person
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
    assert second.proofs[1] == ProofWords(says="The person answers yes to:", quote="Send it?")
