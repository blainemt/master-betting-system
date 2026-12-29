# BUG-023: exp217 forward ledger LG arm reads row_type leg_grades (Bugs, Dec 9 2026 ~3:05 PM PT)

Frozen files NOT edited: exp217_lib.py a4bcf6c7..., exp217_forward_ledger.py 5ad4037b....

## Is the LG arm intentionally leg_grades?
Yes. exp217_SPEC.md "Data": "LG = latest row_type leg_grades row per ticker in data/real_kalshi_combos.jsonl (Results & Grading,
commit 194518c45)". Section "C1 + forward ledgers": the ledger scores "TR legs dated >= 2026-12-09 and LG legs dated >= 2026-12-09".
So LG is the placed-ticket arm by spec.

## Does it have legs now?
No. `python3 research/bugs/exp217_lg_arm_check.py` (3:02 PM PT): 350 leg_grades rows, all graded Dec 8 9:56-10:19 PM PT; unique graded
LG legs 5,552; **LG legs dated >= Dec 9: 0**. exp217_forward_ledger_log.jsonl: LG n_legs 0 on every run (10:13 PM Dec 8 to 2:01 PM Dec 9).
No settled ticket is missing a leg_grades row today, and no cron runs append_leg_grades.py.

## Strategy Lab audit (Exps 257-258, 1387e03a5)
leg_grades outcomes agree with Kalshi public results (8,947/8,947). side_ask differs on 254 shared legs (mean 1.72c, max 27c).
So the risk is the ask/price and universe, not settlement.

## Decision
No addendum that simply skips leg_grades rows: that would empty the LG arm for good and change the spec'd placed-ticket arm.
Recommended: Strategy Lab writes an addendum (new file) that adds a parallel **LG-clean** arm from exp258_noLG_loader.clean_latest()
(leg_grades never read; asks from receipts/placed files/candles; outcomes from public results), keeps the frozen LG arm as logged,
and compares them if leg_grades rows are ever appended for Dec 9+. Run `exp217_lg_arm_check.py` before any LG look (exit 2 = LG has
forward legs).

## Side finding (TR arm)
The same check: TR forward settled legs = **0** using FT results.jsonl only (the frozen ledger's source; it has no Dec 9 ticker),
but **38** when the shared pools/results_public_cache.jsonl is included. exp221's pool sees those 38. So the exp217 TR arm
(F1-F4, V2, IDEA-285 TR, IDEA-283) will stay at 0 until the FT grader writes Dec 9 results (cron daily 6:20 AM PT). Not fixed:
frozen file; owner Strategy Lab / Results & Grading.
