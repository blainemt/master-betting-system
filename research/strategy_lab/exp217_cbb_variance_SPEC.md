# Exp 217 E — early-season CBB margin variance, EXPLORATORY spec (written 10:15 PM PT Dec 8 2026; not a formal prereg)
Hash-locked before any Dec 9+ CBB final exists. Overlaps IDEA-286 and the Exp 216 post-hoc lead (scout-223: 2026-27 Nov-Dec margins sd 11.91 vs full-season ~11.2; prior Nov-Dec 11.59-11.76). This spec is the forward score of that lead, not a new idea; counting with IDEA-286 is one test, not two.
- Strongest counterargument first: the lead came from one look at one season; sd 11.66 (Nov-Dec 2024-26 fit) vs ~11.2 changes an 80% cushion leg by about 1pp, which is below Kalshi fees on most rungs, so even a PASS may not be worth money.
- Data: data/cbb games (finals) with closing spread, games dated 2026-12-09..2026-12-31 (D1 vs D1, closing spread present). Read-only; no refit.
- Model A: residual = margin - (-closing spread) ~ Normal(0, 11.20). Model B: Normal(0, 11.66). Both fixed now.
- Score 1: for k in {6, 8, 10, 12}, the cushion event "favourite residual > -k"; log loss B minus A, pooled; game-level bootstrap B 2000 seed 20261208, 90% CI.
- Score 2: observed residual sd with bootstrap 90% CI.
- PASS: log-loss difference CI90 upper < 0 AND observed sd CI90 lower > 11.20 AND n games >= 600 AND >= 14 dates. FAIL: CI90 lower > 0 or sd CI90 upper < 11.20. Else INCONCLUSIVE.
- Tracker cross-check (descriptive only): tracker CBB spread legs with cal_p >= .80, Dec 9+: hit minus mean cal_p, game-clustered CI.
- One look when the trigger is met; Holm with any IDEA-286 test scored the same window.
- Pass = report to Grok Bot and Model Researcher with exact numbers. No live change.
