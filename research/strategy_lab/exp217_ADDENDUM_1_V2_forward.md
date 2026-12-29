# Exp 217 ADDENDUM 1 — add MR veto V2 to the forward ledger (written 10:13 PM PT Dec 8 2026)
Written after the retrospective results (exp217_retro_results.json) and before any Dec 9+ outcome exists, so it adds a forward test, not a retrospective change. Spec exp217_SPEC.md not edited.
Reason: V2 (model_p - ask > .05) removed 28.6% of misses and 14.5% of hits on tracker CBB Dec 3-7 (removed e -5.63pp [-11.21, +0.05], Holm .159) but +1.32pp [-2.87, +5.50] on leg_grades ex Dec 8. Mixed OOS, so it goes forward.
Forward V2 (in exp217_forward_ledger.py): TR CBB spread+total, cal_p >= .75, ask .70-.95, legs dated >= 2026-12-09; and LG legs dated >= 2026-12-09 with model_p and ask.
Trigger: >= 10 dates and >= 300 removed legs. Pass: removed e <= -3pp, 95% CI upper < 0, precision above base miss rate, kept hit above all-leg hit. Holm with F1-F4 (5 removal tests).
