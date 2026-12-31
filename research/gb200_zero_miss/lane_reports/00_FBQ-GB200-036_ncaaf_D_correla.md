# GB200-036 — NCAAF same-game / same-player combo correlation (D_correlation)

**Lane:** GB200-036 — GB-200 zero-miss research, D_correlation
**Date:** 2026-12-30
**Sport:** NCAAF only (no cross-sport pooling)
**Scope:** Research only. Read-only inputs. No bets, no orders, no edits to live files or databases.
**Work script:** `research/freebuff_runs/gb200_036_work/gb200_036_corr.py`
**Outputs:** `research/freebuff_runs/gb200_036_work/gb200_036_summary.json`, `gb200_036_variant_ledger.csv`

---

## 1. Summary

Question: In NCAAF, do legs in the same game (and, where possible, the same player) settle together more or less often than independence predicts, and is combo pricing consistent with independence?

What the data supports:

- **Same-game legs are correlated only when they are logically linked.** Moneyline + spread (phi ≈ 0.55, joint hit +6.1 pp vs independence), nested spreads on the same team (+6.5 pp, phi = 0.70), nested totals (+2.1 pp, phi = 0.19), and duplicate moneyline legs (phi = 1.0, +11.0 pp) are strongly positively correlated. Independent (product) pricing understates their joint hit rate by roughly +2 to +11 pp.
- **Cross-market same-game legs are essentially independent.** Spread + Total — the most common same-game pair — has delta = **+0.11 pp**, phi = 0.011, cluster-bootstrap 90% CI [-0.17 pp, +0.40 pp]. Fold signs flip. Independence pricing is accurate here.
- **ML + Total is near-independent and not fold-stable** (delta +0.75 pp, folds flip sign).
- **Cross-team spreads are weakly negative** (delta -0.48 pp, phi -0.047, fold-consistent).
- **Same-player NCAAF cannot be measured.** No NCAAF player-prop legs exist in the extracts (`kalshi_legs_85_95` has game_team/game_total only; `fs_parlay_legs` has no NCAAF/CFB rows; real NCAAF legs are game-level markets). This is an empty cell, not a null result.
- **Real NCAAF ticket combos (9 tickets, 22 same-game groups, all 2-leg):** 16/22 = 72.7% joint hit vs mean product-of-leg-asks 82.3%. Small n; 90% Wilson CI overlaps the independent baseline. No reliable pricing-error direction.
- **Holdout is empty for NCAAF.** There are 0 NCAAF rows placed/dated on or after 2026-12-28 in any extract (`real_distinct_legs` cfb `is_holdout=0` for all 68 rows; `kalshi_legs_85_95` NCAAF ends 2026-11-28). Therefore no correlation claim can be confirmed on the holdout. Fold-stable findings are marked INCONCLUSIVE (no holdout). Fold-unstable findings (Spread+Total, ML+Total) are NOT CONFIRMED.

**Variant count:** 32 ledger rows (8 pair categories × 4 scopes: overall + 3 time folds). BH q=0.10 over the 8 overall category tests: all 8 pass.

---

## 2. Data inventory (NCAAF only)

| Source | NCAAF rows | Dates | Notes |
|---|---|---|---|
| `kalshi_legs_85_95.csv.gz` | 10,807 unique tickers (10,816 raw; 9 duplicate sides) | 2026-08-27 → 2026-11-28, 58 dates | Single-leg 85–95c pregame universe. Spread 6,029 / Total 4,345 / ML 433. Base hit 87.44%. |
| `real_distinct_legs.parquet` | 68 legs, 9 tickets | placed 2026-11-03 → 2026-12-26 | 22 same-game groups (all 2-leg). `is_holdout=0` for all. |
| `real_legs_preholdout.jsonl` | 49 legs, 7 tickets | slate 2026-12-25/26 | 4 same-game groups (all 2-leg, all hit). |
| `fs_parlay_legs.parquet` | **0** | — | Sports present: NBA, NFL, NCAAB, NHL. No NCAAF/CFB. |
| `live_states_preholdout.jsonl` | (in-game state only) | Dec 9–27 | Not used: no pregame combo pricing information. |

Pair construction: within each game, all pairs of distinct ticker legs (`combin`ation, no self/complement pairs). Total 56,048 same-game pairs across 1,306 games.

---

## 3. Same-game correlation vs independence

Independence baseline = product of the two legs' realized marginal hit rates.
`delta = P(both hit) − P(hit1)·P(hit2)`; `phi` = 2×2 correlation coefficient.
CIs = 90% cluster bootstrap by game (300 resamples). p = pair-level permutation (approximate; cluster CI is primary).

| Pair category | n pairs | n games | hit1 | hit2 | joint hit | indep. | delta | phi | delta 90% CI | perms p |
|---|---|---|---|---|---|---|---|---|---|---|
| ML+ML (duplicate bet) | 151 | 151 | 0.874 | 0.874 | 0.874 | 0.764 | **+0.110** | 1.000 | [+0.073, +0.147] | 0.002 |
| ML+Spread (same-team) | 930 | 172 | 0.883 | 0.861 | 0.822 | 0.760 | **+0.061** | 0.550 | [+0.039, +0.084] | 0.002 |
| ML+Spread (cross-team) | 932 | 180 | 0.879 | 0.865 | 0.821 | 0.760 | **+0.061** | 0.545 | [+0.039, +0.080] | 0.002 |
| Spread+Spread (same-team nested) | 11,043 | 904 | 0.913 | 0.874 | 0.863 | 0.798 | **+0.065** | 0.697 | [+0.053, +0.077] | 0.002 |
| Total+Total (nested) | 7,582 | 935 | 0.887 | 0.842 | 0.768 | 0.747 | **+0.021** | 0.185 | [+0.019, +0.024] | 0.002 |
| Spread+Spread (cross-team) | 7,332 | 757 | 0.897 | 0.872 | 0.777 | 0.782 | **-0.005** | -0.047 | [-0.009, -0.001] | 0.002 |
| ML+Total | 1,397 | 200 | 0.886 | 0.858 | 0.768 | 0.761 | +0.007 | 0.068 | [-0.0005, +0.017] | 0.012 |
| Spread+Total | 26,681 | 1,013 | 0.897 | 0.862 | 0.774 | 0.773 | **+0.001** | 0.011 | [-0.002, +0.004] | 0.082 |

Reading:
- Strong positive correlation appears only for **logically linked** legs (outcome of one implies/overlaps the other). For these, independent combo pricing is optimistic about how often both win — it understates joint hit.
- **Spread+Total** (the main cross-market combo) is indistinguishable from independence. Independent pricing is correct to within ~0.4 pp.
- Cross-team spreads are slightly negative (a small diversification, not a diversification edge).

Time-fold stability (chronological 3-fold split of the 58 dates):

| Pair category | F1 delta | F2 delta | F3 delta | Sign-consistent? |
|---|---|---|---|---|
| ML+ML | +0.139 | +0.136 | +0.090 | YES (3/3) |
| ML+Spread (same-team) | +0.040 | +0.081 | +0.059 | YES (3/3) |
| ML+Spread (cross-team) | +0.038 | +0.082 | +0.059 | YES (3/3) |
| Spread+Spread (nested) | +0.059 | +0.060 | +0.071 | YES (3/3) |
| Total+Total (nested) | +0.020 | +0.023 | +0.020 | YES (3/3) |
| Spread+Spread (cross-team) | -0.005 | -0.007 | -0.004 | YES (3/3) |
| ML+Total | +0.026 | -0.008 | +0.007 | NO (2/3) |
| Spread+Total | +0.001 | +0.005 | -0.001 | NO (2/3) |

---

## 4. Does combo pricing treat correlated legs as independent?

What we can test from derived extracts:

1. **Independence baseline vs realized joint (large n, single-leg universe):** for every pair category the product-of-asks (`ask_prod` ≈ 0.81) is below the realized joint for linked pairs and above it for indep/nested pairs, consistent with per-leg vig. The informative comparison is `delta` vs the product of true marginal hit rates (Table §3).
   - For **linked pairs** (ML+ML, ML+Spread, nested spreads, nested totals) independent pricing misses the joint hit by **+2.1 to +11.0 pp**. A combo priced as `product(leg prices)` is priced as if independent, so its implied joint probability is too low relative to the realized joint for these pairs.
   - For **Spread+Total** independent pricing is accurate (`delta` ≈ 0 and CI includes 0).
2. **Real same-game NCAAF ticket groups** (`real_distinct_legs`, within-ticket and within-game): 22 two-leg groups across 9 tickets, market mixes: alt_spread+team_total (8), alt_spread+total (7), team_total+total (7).
   - Joint hit: **16/22 = 72.7%**.
   - Mean product of per-leg asks: **0.823**.
   - 72.7% − 82.3% = −9.6 pp, but the per-leg asks include vig and n=22 is tiny (90% Wilson CI ≈ [55%, 86%], which overlaps both the independent product-of-asks and the product-of-realized-marginals baseline ≈ 0.76). No significant mispricing detected.
3. **Pre-holdout Dec 25–26 tickets** (`real_legs_preholdout`): 4 same-game 2-leg groups (all MINNUCF), all 4 hit; mean product of leg asks 0.871. Too small to test.

Limitation: the extracts do not contain a quoted combo ask per ticket (only per-leg asks and realized ticket P&L), so "priced as independent" is tested against the product-of-leg-asks independence baseline, not observed combo quotes.

---

## 5. Same-player correlation

Not measurable on NCAAF extracts:
- `kalshi_legs_85_95` NCAAF: 0 player-prop legs (`player` all null; `stat_family` ∈ {Spread, Total, ML}).
- `fs_parlay_legs`: 0 NCAAF/CFB rows (NBA/NFL/NCAAB/NHL only).
- Real NCAAF tickets: game-level markets only (KXNCAAFGAME/SPREAD/TOTAL/TEAMTOTAL/1HTOTAL).

No same-player demand exists in these extracted NCAAF data. I did not fabricate a proxy from other sports (sport pooling is forbidden).

---

## 6. Candidate filters table

The "rules" below are the same-game pair rules tested. `hit` = combo joint hit rate; `price` = product of per-leg asks (independent combo price). Discovery = all 58 NCAAF dates. Holdout = rows placed/dated ≥ 2026-12-28 (none available).

| # | Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|---|
| 1 | NCAAF | Same-game Spread+Total priced as independent | 26,681 pairs / 0.774 / 0.810 | NOT stable (F3 sign flips; delta ≈ 0) | 0 / n/a / n/a | **NOT CONFIRMED** (null; independence holds) |
| 2 | NCAAF | Same-game ML+Total priced as independent | 1,397 / 0.768 / 0.809 | NOT stable (2/3 folds positive) | 0 / n/a / n/a | **NOT CONFIRMED** |
| 3 | NCAAF | Same-game ML+Spread (same-team) | 930 / 0.822 / 0.807 | Stable (3/3) | 0 / n/a / n/a | **INCONCLUSIVE** (positive correlation; no holdout) |
| 4 | NCAAF | Same-game ML+Spread (cross-team) | 932 / 0.821 / 0.807 | Stable (3/3) | 0 / n/a / n/a | **INCONCLUSIVE** (positive correlation; no holdout) |
| 5 | NCAAF | Same-game nested spreads (same team) | 11,043 / 0.863 / 0.814 | Stable (3/3) | 0 / n/a / n/a | **INCONCLUSIVE** (strong positive; mechanical nesting; no holdout) |
| 6 | NCAAF | Same-game nested totals | 7,582 / 0.768 / 0.811 | Stable (3/3) | 0 / n/a / n/a | **INCONCLUSIVE** (positive; mechanical nesting; no holdout) |
| 7 | NCAAF | Same-game cross-team spreads | 7,332 / 0.777 / 0.803 | Stable (3/3) | 0 / n/a / n/a | **INCONCLUSIVE** (weak negative; no holdout) |
| 8 | NCAAF | Same-game duplicate ML (both teams' ML as "no/yes" same event) | 151 / 0.874 / 0.803 | Stable (3/3) | 0 / n/a / n/a | **INCONCLUSIVE** (phi=1; same bet, not two bets; no holdout) |
| 9 | NCAAF | Same-player combo | 0 / n/a / n/a | n/a | 0 / n/a / n/a | **INCONCLUSIVE** (no NCAAF player-leg data) |
| 10 | NCAAF | Real same-game 2-leg tickets vs product-of-asks | 22 groups / 0.727 / 0.823 | n/a (single period) | 0 / n/a / n/a | **INCONCLUSIVE** (n=22, CI overlaps baseline) |

Note on per-leg 80–95% accuracy: correlation does not change the marginal hit rate of a single leg. The NCAAF 85–95c single-leg base rate in discovery is 87.44% (10,807 legs). No correlation-derived single-leg filter is offered; this lane measures combo dependence, not leg-level accuracy.

---

## 7. Multiple-testing ledger

- Variants tested: **32** (8 pair categories × {overall, F1, F2, F3}).
- Overall category tests: 8. Permutation p-values: 0.002 for seven categories, 0.012 (ML+Total), 0.082 (Spread+Total).
- BH at q=0.10 over the 8 overall tests: all 8 pass (largest p = 0.082 ≤ 0.10). BH passing means the measured deltas are distinguishable from zero, **not** that they are confirmed out-of-sample.
- Full ledger: `research/freebuff_runs/gb200_036_work/gb200_036_variant_ledger.csv`.

---

## 8. Verdicts and limitations

- **Confirmed?** No correlation result can be confirmed: the NCAAF holdout (placed/dated ≥ 2026-12-28) is empty. Under the holdout rule, fold-stable findings remain **INCONCLUSIVE (no holdout)**.
- **Most reliable finding:** same-game Spread+Total is independent (delta +0.11 pp, CI includes 0, folds flip). Independent pricing is correct for the dominant cross-market NCAAF combo.
- **Second finding:** logically linked same-game legs (ML+spread, nested lines, duplicate ML) are positively correlated, so product pricing understates their joint hit. This is fold-stable but not testable on holdout.
- **Same-player:** no data. Cannot report.
- **Small sample:** real NCAAF same-game ticket groups (22) cannot detect pricing error.
- **Pricing caveat:** combo ask prices are not present in the extracts; pricing independence is tested against the product-of-leg-asks baseline, not observed combo quotes.
