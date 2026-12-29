# Sweep 16b — E2 OOS rescore (Dec 8 2026, 3:54 PM PT, Market Scout)

Same frozen script and rules as sweep 16 (`prereg_2026-12-08_sweep16_E2_maker_cut.md`), unchanged except the output path.
Inputs at read time: requote log 632 lines (sha256 38e9df24f4d658e8…), real_kalshi_combos 781 lines (sha256 032d40ef9e5dcc29…).
Results: `sweep16b_E2_oos_rescore_results.json`. Sweep 16 had 6 OOS rounds; the log has since grown to **9 OOS rounds (all Dec 8, all filled)**,
which meets the prereg 8-round minimum for the OOS level test.

## OOS (Dec 8) result, net of the taker fee
| slice | rounds | median cut | 95% cluster CI | EV at ask (1/cut − 1) |
|---|---|---|---|---|
| **All OOS (= filled)** | 9 | **1.14** | [0.92, 1.50] | −12% |
| CBB-only sport mix | 6 | 1.02 | [0.89, 1.38] | −2% (n<8, descriptive) |
| Mixed sport | 3 | 1.64 | [1.14, 1.72] | −39% (descriptive) |
| 35+ legs | 5 | 1.03 | [0.92, 1.50] | −3% (descriptive) |
| 20–34 legs | 4 | 1.39 | [0.86, 1.72] | −28% (descriptive) |

Per round cuts: BAa 1.64, BBa 1.03, BCb 1.50, BFa 1.72, BGa 1.26, CBa 1.02, CCa **0.92**, DAa **0.86**, HAa 1.14.
Regression (IS+OOS, n 112): log(n_legs) +0.33 [0.09, 1.03] (unchanged); OOS dummy −0.60 [−0.98, −0.17].

## Verdict
1. **Prereg decision rule: "maker cut confirmed OOS" is NOT met** — the OOS CI lower bound is 0.92, not > 1.0. Same sign as IS
   (median 1.14 > 1), so the cut likely still exists, but Dec 8 pricing was far cheaper than Dec 3–4 (filled IS 1.89).
2. Two of 9 Dec 8 quotes (CCa 0.92, DAa 0.86) paid **more** than the leg ask product after fees. If legs hit at the ask
   (the 485-leg IS result, .831 vs .833), those two tickets were roughly +9% and +16% EV. n = 2, no settlement yet, **low** confidence.
3. CBB game-line-only sets stay the cheapest structure (1.02, n 6 OOS; pooled with IS game-line rounds still ≈1.08). Still not shown +EV.
   Caveat unchanged: every OOS round is a fill, no skipped quotes were logged, so OOS is selected toward good quotes.
4. No net-edge-after-fees claim. Confidence the Dec 8 maker cut is > 1: **low–medium**. Confidence game-line sets are priced near the ask product: **low–medium**.

## Still open
- Bet Placer handoff from sweep 16 stands: log skip quotes; pass condition for game-line sets = cut ≤ 1.15 on ≥ 8 more rounds (6 so far OOS).
- Score Dec 8 fills (CCa, DAa in particular) once settled.
