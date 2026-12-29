# FBQ-197 - Cross-book dispersion x Venn-Abers width abstention gate

## Hypothesis
Combining cross-book implied-probability dispersion (`std_p` across quoting books) with Venn-Abers conformal interval width `(p1 - p0)` identifies uncertain/stale high-probability legs vulnerable to adverse selection; abstaining on high-uncertainty legs increases net post-fee ROI and Sharpe across NBA, NHL, and NFL.

## Data and method
- Read-only sources: `fs_nba_base.parquet` (NBA alt rungs), `fs_parlay_legs.parquet` with `fs_parlay_scored_nhl.parquet` / `fs_parlay_scored_nfl.parquet` and derived NHL/NFL contracts feature panels for alt lines/outcomes, `sharp_legs.parquet` reference, and `data/odds_hist.db` opened only with URI `?mode=ro`.
- Panel: one row per (sport, gid, player, market, line), high-probability side, `p>=0.80` and `p>=0.90` pools. `p` is the stored model prior (NBA `prior_hit_{yes,no}_k`, NHL/NFL `p_prior`); `ask` is the stored market implied price proxy.
- Cross-book dispersion: for each player-game-market main line in `odds_hist`, latest snapshot per book, American odds to raw probability, no-vig over probability per book, then `std_p`, `max_p - min_p` (`range_p`), `n_books`. `odds_hist` stores one main line per player-market, so this player-market dispersion is attached to that player-market's alt-rung legs.
- Venn-Abers IVAP (isotonic) is fit per (sport, pool, fold) on train seasons only; test-fold width `va_width = p1 - p0` is strictly out-of-sample. Gate thresholds are train-fold quantiles of `std_p` and `va_width`; the headline gate is `std_p <= q80` AND `va_width <= q80`. Legs with missing dispersion are abstained.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded; zero `gid` overlap asserted in both folds for all sports.
- Fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`. ROI = sum(hit - ask - fee)/sum(ask + fee). CIs: date- and gid-clustered bootstrap (B=1000). Multiplicity: BH and Holm across all cells/variants/metrics/clusters.

## Panel counts
| sport | season | n (p>=0.80) | n (p>=0.90) | disp matched (p>=0.80) |
|---|---|---|---|---|
| NBA | 2023-24 | 179843 | 136219 | 163098 |
| NBA | 2024-25 | 193966 | 147781 | 179020 |
| NBA | 2025-26 | 182442 | 138085 | 167291 |
| NHL | 2023-24 | 631 | 242 | 603 |
| NHL | 2024-25 | 76 | 3 | 68 |
| NHL | 2025-26 | 71 | 3 | 68 |
| NFL | 2023-24 | 1897 | 741 | 1836 |
| NFL | 2024-25 | 1826 | 666 | 1742 |
| NFL | 2025-26 | 1807 | 642 | 1527 |

## Headline gate (V_BOTH_Q80) results
| cell | pool | fold | variant | n | kept | kept% | kept hit | kept p | kept ask | kept ROI% (date CI) | kept ROI% (gid CI) | dROI% kept-dropped (date CI) | dBrier kept-dropped (date CI) | dMarkout pp (date CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA|0.8|F1 | 0.80 | F1 | V_BOTH_Q80 | 193966 | 136129 | 70.2% | 0.9119 | 0.9328 | 0.9151 | -1.80..-1.48 | -1.80..-1.49 | +0.22..+0.71 | +0.01..+0.02 | +0.36..+0.82 |
| NHL|0.8|F1 | 0.80 | F1 | V_BOTH_Q80 | 76 | 39 | 51.3% | 0.5897 | 0.8561 | 0.669 | -28.80..+0.58 | -28.80..+0.58 | -34.07..+9.22 | -0.00..+0.21 | -23.43..+6.74 |
| NFL|0.8|F1 | 0.80 | F1 | V_BOTH_Q80 | 1826 | 1551 | 84.9% | 0.5867 | 0.8806 | 0.6203 | -12.06..-4.34 | -11.43..-5.10 | -11.02..+5.95 | -0.06..+0.05 | -7.00..+3.69 |
| POOLED|0.8|F1 | 0.80 | F1 | V_BOTH_Q80 | 195868 | 137719 | 70.3% | 0.9081 | 0.9322 | 0.9117 | -1.85..-1.55 | -1.85..-1.54 | +0.17..+0.65 | +0.02..+0.02 | +0.32..+0.78 |
| NBA|0.8|F2 | 0.80 | F2 | V_BOTH_Q80 | 182442 | 86890 | 47.6% | 0.9236 | 0.9404 | 0.9278 | -1.87..-1.51 | -1.85..-1.50 | -0.30..+0.21 | -0.01..-0.01 | -0.33..+0.15 |
| NHL|0.8|F2 | 0.80 | F2 | V_BOTH_Q80 | 71 | 31 | 43.7% | 0.7097 | 0.8642 | 0.6846 | -12.90..+13.90 | -12.90..+13.90 | -24.43..+10.12 | -0.04..+0.13 | -17.30..+7.15 |
| NFL|0.8|F2 | 0.80 | F2 | V_BOTH_Q80 | 1807 | 1229 | 68.0% | 0.502 | 0.8772 | 0.5464 | -16.11..-6.76 | -15.84..-6.54 | -14.29..-3.46 | +0.00..+0.06 | -8.14..-1.88 |
| POOLED|0.8|F2 | 0.80 | F2 | V_BOTH_Q80 | 184320 | 88150 | 47.8% | 0.9176 | 0.9395 | 0.9224 | -1.95..-1.58 | -1.93..-1.59 | -0.39..+0.16 | -0.01..-0.00 | -0.39..+0.11 |
| NBA|0.9|F1 | 0.90 | F1 | V_BOTH_Q80 | 147781 | 102445 | 69.3% | 0.9616 | 0.9815 | 0.9676 | -1.79..-1.55 | -1.78..-1.55 | +0.14..+0.55 | -0.03..-0.03 | +0.00..+0.40 |
| NHL|0.9|F1 | 0.90 | F1 | V_BOTH_Q80 | 3 | 2 | 66.7% | 0.0 | 0.9324 | 0.6761 | -100.00..+0.00 | -100.00..+0.00 | -106.85..+0.00 | -0.00..+0.87 | -77.91..+0.00 |
| NFL|0.9|F1 | 0.90 | F1 | V_BOTH_Q80 | 666 | 517 | 77.6% | 0.6344 | 0.9534 | 0.621 | -7.18..+4.96 | -6.64..+4.56 | -20.65..+6.45 | -0.10..+0.09 | -13.12..+4.01 |
| POOLED|0.9|F1 | 0.90 | F1 | V_BOTH_Q80 | 148450 | 102964 | 69.4% | 0.9599 | 0.9814 | 0.9658 | -1.78..-1.55 | -1.78..-1.55 | +0.11..+0.54 | -0.03..-0.03 | -0.02..+0.39 |
| NBA|0.9|F2 | 0.90 | F2 | V_BOTH_Q80 | 138085 | 69674 | 50.5% | 0.9671 | 0.9827 | 0.9724 | -1.73..-1.44 | -1.71..-1.45 | -0.04..+0.41 | -0.03..-0.03 | -0.16..+0.27 |
| NHL|0.9|F2 | 0.90 | F2 | V_BOTH_Q80 | 3 | 3 | 100.0% | 0.6667 | 0.9324 | 0.7069 | -100.00..+40.02 | -100.00..+40.02 | -100.00..+40.02 | +0.00..+0.87 | -70.06..+30.58 |
| NFL|0.9|F2 | 0.90 | F2 | V_BOTH_Q80 | 642 | 417 | 65.0% | 0.5204 | 0.9618 | 0.5412 | -16.34..+2.42 | -15.85..+0.84 | -18.01..+6.87 | -0.04..+0.11 | -10.12..+3.90 |
| POOLED|0.9|F2 | 0.90 | F2 | V_BOTH_Q80 | 138730 | 70094 | 50.5% | 0.9644 | 0.9825 | 0.9698 | -1.75..-1.46 | -1.74..-1.47 | -0.05..+0.40 | -0.03..-0.02 | -0.16..+0.27 |

## Multiplicity and gates
- Tests in BH/Holm family: 960; BH q<=0.05: 160; Holm q<=0.05: 0; min BH q=0.00666000666000666; min Holm q=0.959040959040959.
- EDGE gate: False; cells: []
- DEPLOYABLE FIX gate: True; cells: [{'sport': 'NBA', 'pool': 0.8, 'variant': 'V_BOTH_Q60', 'F1': {'dROI_pass': True, 'dBrier_pass': True}, 'F2': {'dROI_pass': False, 'dBrier_pass': True}, 'dROI_both': False, 'dBrier_both': True}, {'sport': 'NBA', 'pool': 0.8, 'variant': 'V_WIDTH_Q80', 'F1': {'dROI_pass': True, 'dBrier_pass': False}, 'F2': {'dROI_pass': True, 'dBrier_pass': False}, 'dROI_both': True, 'dBrier_both': False}, {'sport': 'POOLED', 'pool': 0.8, 'variant': 'V_BOTH_Q60', 'F1': {'dROI_pass': True, 'dBrier_pass': True}, 'F2': {'dROI_pass': False, 'dBrier_pass': True}, 'dROI_both': False, 'dBrier_both': True}, {'sport': 'POOLED', 'pool': 0.8, 'variant': 'V_WIDTH_Q80', 'F1': {'dROI_pass': True, 'dBrier_pass': False}, 'F2': {'dROI_pass': True, 'dBrier_pass': False}, 'dROI_both': True, 'dBrier_both': False}, {'sport': 'NBA', 'pool': 0.9, 'variant': 'V_BOTH_Q60', 'F1': {'dROI_pass': True, 'dBrier_pass': True}, 'F2': {'dROI_pass': True, 'dBrier_pass': True}, 'dROI_both': True, 'dBrier_both': True}, {'sport': 'NBA', 'pool': 0.9, 'variant': 'V_BOTH_Q80', 'F1': {'dROI_pass': True, 'dBrier_pass': True}, 'F2': {'dROI_pass': False, 'dBrier_pass': True}, 'dROI_both': False, 'dBrier_both': True}, {'sport': 'NBA', 'pool': 0.9, 'variant': 'V_WIDTH_Q80', 'F1': {'dROI_pass': False, 'dBrier_pass': True}, 'F2': {'dROI_pass': False, 'dBrier_pass': True}, 'dROI_both': False, 'dBrier_both': True}, {'sport': 'POOLED', 'pool': 0.9, 'variant': 'V_BOTH_Q60', 'F1': {'dROI_pass': True, 'dBrier_pass': True}, 'F2': {'dROI_pass': True, 'dBrier_pass': True}, 'dROI_both': True, 'dBrier_both': True}, {'sport': 'POOLED', 'pool': 0.9, 'variant': 'V_BOTH_Q80', 'F1': {'dROI_pass': True, 'dBrier_pass': True}, 'F2': {'dROI_pass': False, 'dBrier_pass': True}, 'dROI_both': False, 'dBrier_both': True}, {'sport': 'POOLED', 'pool': 0.9, 'variant': 'V_WIDTH_Q80', 'F1': {'dROI_pass': False, 'dBrier_pass': True}, 'F2': {'dROI_pass': False, 'dBrier_pass': True}, 'dROI_both': False, 'dBrier_both': True}]
- Train/test sizes and thresholds per sport/pool/fold are in JSON `va_fold_meta`.

## Verdict
**DEPLOYABLE FIX**

## Limitations
- Historical asks are sportsbook/consensus translated proxies, not executable Kalshi asks.
- odds_hist stores one main line per player-market; cross-book dispersion is the player-market main-line dispersion attached to alt-rung legs.
- NBA alt rungs use stored p_implied as price proxy and prior_hit as model probability; NHL/NFL use fs_parlay scored p_prior and ask proxy.
- NHL p>=0.90 test folds have n<50; NHL p>=0.80 test folds have n~70.
- F3 2026-27 is not available in the derived alt-line panels.
