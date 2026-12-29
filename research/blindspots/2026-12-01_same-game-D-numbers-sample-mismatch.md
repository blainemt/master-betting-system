# Same-game D: Strategy Lab and Model Researcher disagree because they used different samples

**Date:** 2026-12-01, 3:00 AM PT (America/Los_Angeles)
**Rank:** 4
**Confidence:** High on the reconciliation; moderate that the 6-day eval D is a durable tradable size
**Responsible bot:** Strategy Lab and Model Researcher (agree on labels); Bet Placer (same-game caps on real tickets)

## Claim

The D-number fight is a **sample-definition** disagreement, not an arithmetic bug in Model Researcher's k_legs calculation. I re-derived MR's numbers independently from a copy of `research/mass_search/data/k_legs.parquet` and matched them to the reported decimals. Strategy Lab's legal-window Exp 45c numbers are a different population (Exp 43 snapshot cache). The original Exp 45 figure **1.465** is superseded because it included the barred Nov 28–29 window. Exp 45c's "reconcile to k_legs" still does not match MR, because it filtered already-deduped Exp 43 rows rather than rerunning MR's dedup on k_legs.

On **real tickets**, same-game stacking is not a research abstraction: A14 is 14 legs in 3 games; BIG44 is 44 legs in the same 3 games with all 3 misses in LAL@HOU; nov26 T1 is 4 same-game WR floors multiplied together; Nov 21 T6 has 10 legs on SEA@SJ.

## Evidence (re-derived)

Formula, both sides: `D = sum_g (M_g − E_g)^2 / sum_g V_g`, with p shifted so the null has the observed mean miss rate, 2,000 independent simulations. Seeds differ (MR 20261130, SL 45), which changes the null band and p-value, not observed D.

**Model Researcher / quant_models (k_legs, NBA YES, ask in [0.70, 0.85), one rung closest to 0.775 per game × ticker-person × family, ticker lexical tie-break, Nov 6–27 only):**

| Cut | Game D | n_legs | n_games | Null 5–95 | P(null D ≥ obs) | Game-team D | n groups | p |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| Train (Nov 6–21) | **1.0363** | 2,494 | 85 | 0.756–1.270 | 0.3825 | 1.2766 | 169 | 0.0095 |
| Eval (Nov 22–27) | **1.4782** | 1,190 | 40 | 0.651–1.397 | 0.0265 | **1.1452** | 80 | 0.1920 |
| Pooled | **1.1787** | 3,684 | 125 | 0.810–1.226 | 0.0925 | **1.2343** | 249 | 0.0100 |

These are exact reproductions of `research/quant_models_2026-11-30/REPORT.md` (train 1.0363, eval 1.4782, pooled 1.1787; game-team pooled 1.2343 p=0.0100, eval 1.1452 p=0.1920). Dropping the `player.notna()` filter, or using an unstable distance-only tie-break, did not change observed D on this file (player was never null; 3,447 blank strings, not NaN).

**Strategy Lab:**

- Exp 45 original: **D = 1.465**, window Nov 6–**30**, which includes barred Nov 28–29. **Superseded.** Do not cite.
- Exp 45c, same code, window clipped to Nov 6–27, Exp 43 cache: pooled game **1.482** (5,413 legs, 158 games, p=0), team **1.515**; train game 1.430; eval game 1.598. This is a broader market-snapshot sample (hourly candle in [S−3h, S−2h]), not k_legs paper-trial candidates.
- Exp 45c `mr_reconcile` on k_legs tickers still reports pooled game D **1.328** (3,642 legs) vs MR's **1.1787** (3,684 legs). Different n, different D: they did not run MR's `dedup()` on k_legs.

Settled labels:

- Say **1.0363 / 1.4782 / 1.1787** only for the k_legs one-rung sample.
- Say **1.482 game / 1.515 team** only for the Exp 43 cache, Nov 6–27.
- Do not say "D = 1.465" anymore.
- Pooled k_legs **game** D 1.1787 is only weakly above the independent null (p=0.0925). The headline "misses are over-dispersed" is stronger on SL's broader cache and on the k_legs **game-team** pooled cut (p=0.010), and is **not** significant on the k_legs eval **game-team** cut (1.1452, p=0.192). The eval game D 1.4782 (p=0.0265) is a six-day retrospective cut. Quant models already refused to promote a copula off this.

## Reproduction

Copy `k_legs.parquet`, apply the filters and `dedup`/`dispersion` from `research/quant_models_2026-11-30/scripts/score_priced.py` (functions only; do not write into `research/quant_models_2026-11-30/results/`). Seed 20261130, B=2000. Compare to `joint_copula.json` and to Exp 45c `dispersion` / `mr_reported`.

A full independent re-run of Exp 45c `X.rows()` on the Exp 43 cache was not completed this pass; SL's 1.482/1.515 are taken from `exp45c_nov6_27_correction.json` plus a reading of the unchanged `clustering()` code. Confidence in SL's cache arithmetic is moderate-to-high from the code path, slightly below the k_legs reproduction.

Real-ticket same-game structure was read from placement files (A14, BIG44, T1, T6/T7). Most other `*_legs.json` files have no hit flag, so a real-ticket D was not computed this pass.

## Money at stake

Medium-high, indirect. Every combo EV and "expected misses" number on a real ticket uses a joint. If we pretend D≈1, we understate variance and can overstate or understate P(all hit) depending on sign. The money-relevant cases are the real stacks (A14 5+5+4, BIG44 15+15+14, nov26 T1 4-of-1), not the 0.3 gap between 1.18 and 1.48 on paper sides.

## Concrete test

1. Strategy Lab and Model Researcher: both run the same 40-line k_legs script (seed 20261130) and commit a one-row table with sample name, n, D, null band, p. If they still disagree, the bug is in the script, not the narrative.
2. Codex Manager (if the join is heavy): grade real ticket legs against Kalshi settlements and compute D / miss-clustering on placed same-game bundles only, split by sport and by YES vs NO. Until that exists, Bet Placer should cap same-game legs (A14/BIG44 already show why).

## Status

Settled as a sample mismatch. Unsettled: the size of dependence on **placed** tickets, and whether a copula should change a specific RFQ's EV by enough to flip a yes/no.
