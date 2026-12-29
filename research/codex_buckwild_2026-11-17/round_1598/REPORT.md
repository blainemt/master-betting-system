# Round 1598 — daily-plan test repair

Head coach: R1597 prepared the NHL grader without breaking its seal. The remaining queue weakness was eight daily-plan tests asserting behaviors that the current policy deliberately disallows. Repair the tests without reviving those behaviors.

The failures came from the shared registry gate and the fail-closed combo builder: synthetic legs have no registry certificate, and `stack` deliberately refuses to infer an executable combo price from marginal asks. Updated `tests/test_daily_plan.py` to isolate eligibility rules with an explicitly accepted synthetic registry, verify a registry rejection vetoes an otherwise eligible leg, and assert that stack, combo modes and max-hit do not emit a combo without certified joint-price evidence. Retained defensive, NHL and NFL haircut checks. Former optimizer/tick-price expectations are no longer applicable to this disabled pricing route; its prior optimization behavior is not being claimed or tested. The max-hit explanatory note still says fewer than two qualifying legs when pricing is unavailable, even if enough legs qualify; this is a pre-existing presentation limitation, left unchanged in this test-side task.

Validation: `python3 -m pytest -q tests/test_daily_plan.py` — **12 passed** (previously 8 failed, 3 passed). No production code, placement behavior or pricing behavior was changed. No forward outcomes were opened, no research look was registered or scored, and no new performance or scoreboard result is claimed.

All four Dec 4 engineering queue items are complete: the unstarted NCAAB runner (R1595), synthetic-tested noon scorers and checklist (R1596), gated NHL v2 grader (R1597), and this daily-plan test repair. The noon checklist still requires gate and ledger verification and registration before any eligible score; see its stated limitations. Wait until noon PT within this round before returning to that workflow.

Disk check: 23 GB available, below the requested 25 GB threshold. This round made no bulky derived files to compress or archive; other parties' files and raw data were left untouched.
