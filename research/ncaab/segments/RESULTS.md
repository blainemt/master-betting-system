# NCAAB segment looks vs real pre-tip Kalshi asks — Dec 16 2026, ~8:05 PM PT

Paper only. Prereg: PREREG_SEGMENTS.md (committed before scoring) + PREREG_ADDENDUM_1.md (experience column fix).
Metric: official model p minus yes ask, Brier and log loss, negative = official better. 95% game-clustered
bootstrap, 2,000 draws, seed 20261201. Custody identical to the sealed factor looks; Dec 14 excluded.

| Market | Segment | Contracts / games / dates | Brier diff [95% CI] | Log-loss diff [95% CI] | Verdict |
|---|---|---|---|---|---|
| winner | ALL | 1,028 / 514 / 14 | +0.0109 [+0.0019, +0.0208] | +0.0373 [+0.0136, +0.0653] | FAIL |
| winner | exp 0-2 | 4 / 2 / 2 | +0.0040 | +0.0515 | TOO SHORT |
| winner | exp 3-5 | 2 / 1 / 1 | -0.0635 | -0.1981 | TOO SHORT |
| winner | exp 6-8 | 434 / 217 / 12 | +0.0052 [-0.0074, +0.0175] | +0.0213 [-0.0141, +0.0567] | OPEN |
| winner | exp 9+ | 588 / 294 / 14 | +0.0154 [+0.0024, +0.0291] | +0.0497 [+0.0158, +0.0852] | FAIL |
| winner | CONF | 206 / 103 / 12 | +0.0198 [-0.0030, +0.0430] | +0.0661 [+0.0002, +0.1390] | OPEN |
| winner | NONCONF_D1 | 818 / 409 / 14 | +0.0087 [-0.0015, +0.0192] | +0.0299 [+0.0044, +0.0570] | OPEN |
| winner | VS_NOND1 | 4 / 2 / 2 | +0.0040 | +0.0515 | TOO SHORT |
| spread | ALL | 6,787 / 563 / 14 | +0.0124 [+0.0072, +0.0181] | +0.0342 [+0.0193, +0.0503] | FAIL |
| spread | exp 0-2 | 106 / 13 / 8 | +0.0416 [-0.0180, +0.0971] | +0.0802 [-0.1378, +0.2640] | TOO SHORT |
| spread | exp 3-5 | 29 / 3 / 2 | +0.0878 | +0.2850 | TOO SHORT |
| spread | exp 6-8 | 2,830 / 233 / 12 | +0.0060 [-0.0021, +0.0140] | +0.0184 [-0.0029, +0.0406] | OPEN |
| spread | exp 9+ | 3,822 / 314 / 14 | +0.0158 [+0.0088, +0.0231] | +0.0427 [+0.0231, +0.0634] | FAIL |
| spread | CONF | 1,188 / 103 / 12 | +0.0182 [+0.0043, +0.0321] | +0.0519 [+0.0123, +0.0924] | FAIL |
| spread | NONCONF_D1 | 5,474 / 445 / 14 | +0.0102 [+0.0045, +0.0159] | +0.0279 [+0.0126, +0.0438] | FAIL |
| spread | VS_NOND1 | 125 / 15 / 8 | +0.0578 [-0.0054, +0.1226] | +0.1399 [-0.0685, +0.3314] | TOO SHORT |
| total | ALL | 9,346 / 563 / 14 | +0.0054 [+0.0013, +0.0096] | +0.0115 [-0.0006, +0.0234] | FAIL |
| total | exp 0-2 | 167 / 13 / 8 | -0.0818 [-0.2088, +0.0318] | -0.3021 [-0.7059, +0.0484] | TOO SHORT |
| total | exp 3-5 | 43 / 3 / 2 | -0.0006 [-0.0396, +0.0226] | -0.0021 [-0.0763, +0.0463] | TOO SHORT |
| total | exp 6-8 | 3,938 / 233 / 12 | +0.0060 [+0.0006, +0.0109] | +0.0140 [+0.0007, +0.0263] | FAIL |
| total | exp 9+ | 5,198 / 314 / 14 | +0.0078 [+0.0022, +0.0130] | +0.0198 [+0.0049, +0.0341] | FAIL |
| total | CONF | 1,730 / 103 / 12 | +0.0041 [-0.0038, +0.0122] | +0.0096 [-0.0093, +0.0291] | OPEN |
| total | NONCONF_D1 | 7,423 / 445 / 14 | +0.0077 [+0.0036, +0.0120] | +0.0192 [+0.0080, +0.0305] | FAIL |
| total | VS_NOND1 | 193 / 15 / 8 | -0.0729 [-0.1815, +0.0250] | -0.2660 [-0.6244, +0.0365] | TOO SHORT |

## Reading

- No segment PASSes. No segment where the official model beats the real Kalshi ask.
- Every scoreable cell (not TOO SHORT) has a positive point estimate: official worse than the ask everywhere it can be judged.
- Early-season bins 0-2 and 3-5 are essentially empty in the Dec 1-16 ask window (the season was already ~7-11 games
  deep by Dec 1). The early-season question (NEXT_SEGMENTS #3) cannot be answered from this window. Confidence high.
- Two TOO SHORT total cells lean negative: exp 0-2 (13 games, Brier -0.082) and VS_NOND1 (15 games, -0.073).
  These overlap heavily (the 0-2 games are mostly D1 vs non-D1). 13-15 games, wide CIs crossing 0. Not evidence.
  Worth watching only as forward data adds games; do not act on it. Confidence low.
- Conference totals and winners are OPEN but still positive point estimates.
- Run 1 (wrong experience column, results_run1_wrong_column.json) is void for experience cells; its schedule-type
  cells are identical to the corrected run.
