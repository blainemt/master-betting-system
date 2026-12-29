# Model Researcher overnight review — Dec 24 2026 ~1:30 AM PT

Paper/research only. Graders were run on scratch copies under /workspace/mr_overnight_20261224 so committed interim files were not overwritten. No live daemon, live DB, bet, or push.

## Step 1 — Dec 23 graded results

- Day P/L, settlements with settled_pt on Dec 23 PT in `data/real_kalshi_combos.jsonl`: **29 settled, 0 won, stake $37.7925, P&L −$37.7925**. Matches the bankroll ledger and CoS commit 9dd7a4141. Includes U_OAHNSZWEG (−$3.2098) and Dec 22 ladder tickets that settled on Dec 23. High confidence.
- Full regrade of the 25 audited fills (scratch copy of `grade_legs.py`): 1,263 legs, 1,133 graded, 15 scalar voids, 115 ungraded. The ungraded legs are later Dec 24/25 NFL/NBA legs on already-lost D22 tickets, so ticket P/L is unaffected.
- Unique (ticker, side) graded legs: all n=795, hit 87.17% vs ask 89.94% (−2.77 pp). Pregame unique n=638, hit 87.46% vs ask 90.23% (−2.77 pp); modeled pregame n=472, mean model 0.9103 vs hit 90.68%.
- Pregame unique by gate: no_model n=167, hit 77.84% vs ask 84.07% (−6.22 pp). model ≥ ask n=212, hit 89.15% vs ask 90.03%, mean model 0.9219 (model about 3.0 pp overconfident). model < ask n=274, hit 91.61% vs ask 93.43%.
- Pregame unique by side: YES_REG n=57, hit 73.68% vs ask 83.32% (−9.64 pp). YES_PROT n=170, hit 84.71% vs ask 90.69% (−5.99 pp). NO_REG n=411, hit 90.51% vs ask 90.73% (−0.21 pp).
- Game-line unique legs: combined n=127, hit 80.31% vs ask 85.23% (−4.91 pp). KXNBATOTAL n=39 −4.93 pp; KXNBASPREAD n=34 −7.37 pp; KXNBA1HSPREAD n=10 −17 pp; KXNBA1HTOTAL n=10 −18.43 pp. One slate, small n.
- Modeled unique by model bucket: [0.90,0.95) n=166, hit 89.16% vs model 92.32% (overconfident ~3.2 pp). [0.95,1.01) n=156, hit 96.79% vs model 96.68% (calibrated on this slate).
- KXNBA3PT NO unique n=118, hit 92.37% vs ask 92.19% (+0.19 pp). Dec 23 did not repeat the 3PT NO tail loss; the MR-77 / BP-59 veto still rests on the larger F3 sample.
- MODEL_CAP = 0.95: already closed at the preplacement gate by BP-59 (ba69736a6, CoS-067). Not an open Model Researcher deploy.
- FBQ-426: live Q3-end blowout-pull starter UNDER / cash-out, marked DEPLOYABLE FIX with EDGE=False. It is a live execution rule, not a pregame model promotion. SLQ-042 is queued to study it.

## Step 2 — walk-forward / calibration

Forward tracker regraded on a scratch copy, generated 00:59 AM PT Dec 24: 30,524 graded, 0 pending, 367 voids.

| sport | n | games | dates | hit | model | cal | ask | hit−ask | tracker ROI (unrounded fee) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 30,524 | 950 | — | 83.34% | 83.63% | 84.36% | 84.30% | −0.96 pp | −2.12% |
| NBA | 13,687 | 106 | 17 | 82.41% | 80.38% | 83.06% | 83.46% | −1.04 pp | −2.32% |
| NCAAB | 14,701 | 745 | 21 | 84.33% | 86.44% | 85.66% | 85.27% | −0.93 pp | −1.97% |
| NHL | 2,136 | 99 | 14 | 82.40% | 85.06% | 83.77% | 83.08% | −0.68 pp | −1.92% |

Tracker ROI uses the stored unrounded fee 0.07*ask*(1-ask). Exact-cent taker fee is slightly worse.

Recent vs earlier (hit−ask): NBA before Dec 19 −1.04 pp, Dec 19+ −1.07 pp (Dec 23 alone −2.15 pp, one slate). NCAAB before Dec 19 −1.26 pp, Dec 19+ −0.02 pp. NHL Dec 19+ n=96, 4 games, 1 date, −3.76 pp: too short to call degradation. Versus the Dec 23 morning report, changes are tiny (all hit 83.44% → 83.34%).

Quote-time log (near-tip, both sides), model vs ask Brier, positive = model worse: NBA +0.00367 [0.00222, 0.00510]; NCAAB +0.01166 [0.00751, 0.01572]; NHL +0.00309 [0.00062, 0.00558]; NFL +0.06341 [0.04659, 0.08067] on 7 dates. Every served model is worse than the ask.

Targeted buckets:
- NBA 95%+: quote-log props, model 95+: assists n=511 hit 96.67% vs model 97.07%; points n=140 95.71% vs 96.39%; rebounds n=330 95.76% vs 96.61%; threes n=704 96.45% vs 97.30%. Mild, about 0.4–0.9 pp, and hit is at or below the ask. Tracker cal_p 95+ NBA n=977 hit 95.39% vs cal 96.54% (−1.15 pp) vs ask 97.14%. No new collapse.
- NFL 80–90%: the −24.36 pp raw gap (n=184) is the 2026 logged-prop diagnosis already reviewed in MR-68; shadow-logging only. Quote-log NFL is game lines only, 30 games / 7 dates, and the spread/total model is compressed near 0.50, so it cannot re-test the prop bucket. No new NFL prop grades were added overnight.
- Game lines, ask calibration by side (quote log): NBA spread NO 90–95 n=450 hit 88.00% vs ask 92.34% (−4.34 pp); NBA spread NO 95+ n=723 hit 93.91% vs 96.91% (−3.00 pp); NBA spread YES 70–80 n=78 hit 62.82% vs 73.63% (−10.81 pp); NBA total NO 70–80 n=282 −7.0 pp. NCAAB total YES 80–85 −3.7 pp and 85–90 −3.6 pp; NCAAB total YES 95+ −4.0 pp. NHL spread NO 85–90 +2.2 pp (n=73) and 90–95 +2.6 pp (n=33), small. No served model exists on NBA or NHL game lines.
- NCAAB model overconfidence persists: spread model 90–95 hit 89.07% vs model 92.70%; spread model 95+ hit 94.28% vs model 97.50%; total model 95+ hit 92.64% vs model 96.52%. Known from the Dec 23 ask-gap diagnosis.
- CFB/NCAAF: not in the forward tracker or quote-time log. Bowl shadow model remains not admitted; its Dec 8 evaluation says the Nov 28 replay lost to the Kalshi mid. Ladder logs exist through Dec 24 but are not a graded served model.

Decision: **no calibration refit and no rollback.** Nothing degraded enough, and a refit on the same exposed December sample would not be an out-of-sample improvement.

## Step 3

MR-78, NCAAB alt-spread YES ask [0.75, 0.90) and model-below-ask disagreement: tested null, not promoted. See `research/model_researcher/mr78_ncaab_spread_yes_disagree_2026-12-24/REPORT.md`. Prereg commit f0d48c384.
