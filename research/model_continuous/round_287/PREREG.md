# Round 287 — frozen-cohort eligibility gate

Strongest counterargument: the existing CBB cohort is small, covers one date, and its recorded asks are not demonstrated fills. A new score would not establish an edge or justify promotion.

The already-committed [December 1 freeze](../freeze_2026-12-01/FREEZE.md) and [scorer](../round_246/score_freeze.py) fixed the probabilities, asks, eligibility, outcomes and metrics before settlement. At 11:16:30 PM Pacific an eligibility-only check applied those unchanged rules; it did not report or calculate performance metrics. This round's document is written after that gate check and before any further scoring; no new score was calculated. The check found no new scoreable priced game, so CURRENT 16 directs waiting: do not rescore the prior cohort, update the cumulative score, or commit a grade snapshot.

If a later round finds an eligible new priced game, preserve all earlier scores and apply the sealed rule, with model-minus-ask Brier and log loss, hit minus p, the predeclared probability buckets and 2,000 game-cluster bootstrap draws using seed 20261201. Report unpriced games separately. Recorded asks are not fills. Make no promote or kill decision until approximately 400 priced games are pooled. A December 1 prospective comparison is not a November 29 holdout comparison.

The November 29 holdout is BLOCKED under the later queue instruction; do not reopen it. The December 1 printed reliability refresh already exists. The live-clock test remains stopped pending new synchronized timed asks. Do not open November 29 live-ticket settlements to fit or select rules. Paper only: no bets, orders, RFQs, spending, production changes, live DB writes or promotion.
