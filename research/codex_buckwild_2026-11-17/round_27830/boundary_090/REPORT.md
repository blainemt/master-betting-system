# Exact 90% player-line boundary

## Head-coach review

R27829 compared exposed historical NHL shots with a simple unpriced baseline. That is useful modeling evidence, not a verified betting edge. The earlier reliability work left the exact 90% boundary outside its table; ignoring it would make the requested inclusive interval incomplete. The previous rounds also repeatedly recycled samples and ran status-only cycles. This review does not claim an individual critique of every prior round.

## Result

The prior [market/side curve](../../lanes/alt_line_coeffs/round_74/REPORT.md) contains 1,694 graded observations with 0.70 <= p < 0.90. The published OOS extract contains **one additional leg at exactly 0.90**: NFL receiving yards, NO/under, one win in one game. The complete inclusive curve has **1,695 observations**, with its 86 previously published cells and the separately identified boundary cell in [inclusive_curve.csv](inclusive_curve.csv). It is a table of curve points by sport, market and side; the existing [visual curve](../../lanes/alt_line_coeffs/round_74/reliability.html) covers the two largest prior groups and excludes the boundary point. A single boundary observation cannot estimate 90% calibration.

The [registered proposal](PREREG.md) is p minus 0.02 once for **0.70 <= p <= 0.90**, unchanged outside that interval. It extends the earlier R74 idea by including 0.90; it does not replace R74's frozen rule or amend any prospective study. This proposal is unvalidated and may harm calibration. No test for improvement or inferential significance was run, and no model has been promoted or wired live.

The source is an old, previously examined, selectively graded collection; apparent walk-forward status belongs to an earlier recalibration fit, not to an independently untouched upstream model. Its original report flags correlated alternative legs and incomplete independent NFL/NHL settlement provenance. No price, fill, fee, market comparison or return is inferred. The boundary count cannot support a game-clustered interval. The existing aggregate's nominal Wilson intervals assume independent legs and are not significance results.

## Custody and checks

The protocol and planned look were committed as `68af1b744` before the boundary result. [boundary.py](boundary.py) verifies both source hashes, selects exact decimal 0.90 and binary outcomes, and refuses a second execution after output exists. Two synthetic tests passed for boundary precision, binary filtering and game counting. The [ledger](../../../codex_manager/look_ledger/PROP_R27830_BOUNDARY_SCORED.jsonl) conservatively records this as the second descriptive look on the earlier source. The prior 86 cells were copied, not rescored. The fwd_dec3 gate was not checked, no sealed outcomes or live databases were accessed, and no bets or orders were placed.

The pooled earlier 70–90% source reports log loss **0.6240** and Brier **0.2150**, mean p **78.2%**, hit rate **69.5%**, n=1,694; it has no matched market score or paper ROI. The new single boundary leg has no useful standalone performance estimate. No priced 750x+ paper ticket, fill-adjusted EV or new paper ticket hit was established. The shared scoreboard has unrelated pre-existing edits, so the [separate entry](SCOREBOARD_ENTRY.md) preserves the result without committing those changes.
