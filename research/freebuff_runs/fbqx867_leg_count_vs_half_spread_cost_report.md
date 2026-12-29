# FBQ-867: Expected cost of a parlay as a function of leg count and average half-spread

**These dates were used before. Results can only KILL or NOMINATE for a forward paper test. Verdict: KILL.** No train-selected rule, half-spread band, or ask band has a positive post-fee expected return on the test or holdout splits. The per-leg ask overpay compounds exponentially with leg count. Positive within-game correlation is concentrated in duplicate or nested same-market legs and does not remove the expected loss for realistic cross-game tickets.

Research only. No database was opened. No network, orders, RFQs, live code edits, or git actions were made. No raw prediction dumps were written. Inputs were read-only derived files.

## 1. Data audit and fixed split

| Input | Rows | Notes |
|---|---:|---|
| `research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl` | 50,022 | Columns verified: `date, sport, game, player, team, stat_family, leg_type, kalshi_ticker, side, bid, ask, quote_minutes_before_start, outcome_hit`. No nulls. |
| `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` | 3,028,906 | Pregame bid/ask path by `minutes_to_tip`. Descriptive only. Dec 2026 only. |
| `research/freebuff_runs/xres042_work/inputs/shadow_sim.parquet` | 9,989 | Used with the FBQ-400 reusable maker simulator. |

Sports: NCAAB 17,478; NBA 13,615; NCAAF 10,816; NFL 5,910; NHL 2,203. Ask range 0.85–0.95; 234 dates from 2025-11-03 to 2026-12-26.

| Split | Dates | Rows | Dates | Games |
|---|---|---|---:|---:|
| Train | <= 2026-09-30 | 2,929 | 149 | 1,484 |
| Test | 2026-10-01..2026-11-30 | 30,301 | 61 | 2,657 |
| Holdout | 2026-12-01..2026-12-26 | 16,792 | 24 | 1,054 |

No row on or after 2026-12-27 was read. Rules were selected on train only.

Definition of half-spread: `(ask - bid) / 2`, in cents. Ask bands: 85–89c, 90–92c, 93–95c. Fee applied per leg: taker `0.07*P*(1-P)` on ask `P` (≈0.4–0.8c per leg in this price range); maker stress `0.0175*P*(1-P)` (≈0.1–0.2c per leg). A zero-fee sensitivity is also reported. Cluster SE is the larger of game-clustered and date-clustered CR1 SE.

## 2. Headline cost result

Per-leg net return ratio `r = mean(outcome_hit) / mean(ask + taker fee)`. Independent N-leg expected return per $1 staked is `r^N`.

| Split | n | Mean ask | Hit rate | Ask overpay | Taker fee | r (taker) | r (maker stress) | r (zero fee) | EV per $1 at N=2 | N=60 | N=150 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Train | 2,929 | 0.9008 | 0.8873 | 1.34c | 0.62c | 0.9784 | 0.9834 | 0.9851 | 0.957 | 0.270 | 0.038 |
| Test | 30,301 | 0.9040 | 0.8842 | 1.99c | 0.60c | 0.9716 | 0.9764 | 0.9780 | 0.944 | 0.177 | 0.013 |
| Holdout | 16,792 | 0.9030 | 0.8934 | 0.96c | 0.61c | 0.9828 | 0.9878 | 0.9894 | 0.966 | 0.353 | 0.074 |

Average ask overpay across all rows is ~1.6c (1.3c in train, 2.0c in test, 1.0c in holdout). The prompt's ~1.7c figure is close to the overall and test values. Wide quotes have a much larger overpay (3–10c), so the compounding cost is dominated by quote width.

## 3. Expected return per $1 for N = 2..150 legs

Independent-leg model, taker fee included, `EV(N) = r^N`. Full grid (2, 5, 10, 20, 30, 40, 50, 60, 75, 90, 100, 125, 150) for every cell is in `fbqx867_work/fbqx867_results.json`.

### Test split (2026-10-01..2026-11-30)

| Half-spread \ ask band | n | Overpay | r | N=2 | N=10 | N=20 | N=40 | N=60 | N=75 | N=100 | N=150 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.5c / 85–89 | 5,728 | 0.52c | 0.9851 | 0.970 | 0.861 | 0.741 | 0.549 | 0.407 | 0.325 | 0.224 | 0.106 |
| 0.5c / 90–92 | 3,356 | 1.01c | 0.9827 | 0.966 | 0.841 | 0.706 | 0.499 | 0.352 | 0.270 | 0.175 | 0.074 |
| 0.5c / 93–95 | 2,869 | 1.05c | 0.9846 | 0.969 | 0.856 | 0.733 | 0.538 | 0.394 | 0.313 | 0.212 | 0.098 |
| 1c / 90–92 | 2,003 | 0.46c | 0.9888 | 0.978 | 0.893 | 0.798 | 0.637 | 0.508 | 0.429 | 0.324 | 0.184 |
| 2c / 90–92 | 554 | 3.74c | 0.9530 | 0.908 | 0.618 | 0.382 | 0.146 | 0.056 | 0.027 | 0.008 | 0.001 |
| 2.5–3c / 85–89 | 672 | 3.69c | 0.9490 | 0.901 | 0.592 | 0.351 | 0.123 | 0.043 | 0.020 | 0.005 | <0.001 |
| >5c / 85–89 | 799 | 9.44c | 0.8840 | 0.781 | 0.291 | 0.085 | 0.007 | 0.001 | <0.001 | <0.001 | <0.001 |
| >5c / 90–92 | 540 | 9.62c | 0.8889 | 0.790 | 0.308 | 0.095 | 0.009 | 0.001 | <0.001 | <0.001 | <0.001 |

### Holdout split (2026-12-01..2026-12-26)

| Half-spread \ ask band | n | Overpay | r | N=2 | N=10 | N=20 | N=40 | N=60 | N=75 | N=100 | N=150 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.5c / 85–89 | 3,053 | 0.43c | 0.9861 | 0.972 | 0.870 | 0.757 | 0.572 | 0.433 | 0.351 | 0.248 | 0.123 |
| 0.5c / 90–92 | 1,942 | 0.64c | 0.9868 | 0.974 | 0.875 | 0.767 | 0.588 | 0.450 | 0.369 | 0.265 | 0.136 |
| 0.5c / 93–95 | 1,759 | 1.63c | 0.9785 | 0.958 | 0.805 | 0.648 | 0.420 | 0.272 | 0.196 | 0.114 | 0.039 |
| 1c / 90–92 | 1,535 | 1.20c | 0.9807 | 0.962 | 0.823 | 0.677 | 0.459 | 0.311 | 0.232 | 0.143 | 0.054 |
| 2c / 90–92 | 291 | 3.05c | 0.9604 | 0.922 | 0.668 | 0.446 | 0.199 | 0.089 | 0.048 | 0.018 | 0.002 |
| 2.5–3c / 85–89 | 259 | -1.34c | 1.0063 | 1.013 | 1.064 | 1.133 | 1.283 | 1.454 | 1.596 | 1.866 | 2.549 |
| >5c / 85–89 | 70 | 6.99c | 0.9114 | 0.831 | 0.395 | 0.156 | 0.024 | 0.004 | 0.001 | <0.001 | <0.001 |
| >5c / 90–92 | 46 | 1.87c | 0.9733 | 0.947 | 0.763 | 0.582 | 0.339 | 0.197 | 0.132 | 0.067 | 0.017 |

The positive holdout cell (2.5–3c / 85–89, n=259, 21 dates, r=1.0063) has edge +0.55c with larger cluster SE 2.11c (date-clustered), so its 95% CI is [−3.6c, +4.7c] and it is not significant. It is one of 21 holdout cells and has no consistent test-split support (same cell in test: r=0.9490, n=672). It is noise, not a rule.

## 4. Break-even leg count by half-spread and band

Two definitions are reported.

1. **Independent loss frontier.** Because `r < 1` in every train-selected or pooled cell, there is **no N ≥ 1 with expected return ≥ 1**. The table below gives the leg count at which expected return falls below 50% of stake (`N_50`) and the first N where it falls below 5% (`N_05`). This is the break-even-in-loss sense.
2. **Correlated break-even.** Under a beta-binomial same-game latent model, positive ICC makes `P(all N hit)` decay polynomially instead of exponentially, so a finite break-even N can exist. This is a model extrapolation from pairwise ICC, not an edge claim. See Section 5 for why it should not be traded.

### Independent-model loss frontier (taker fee, test / holdout)

| Half-spread \ ask band | r test | N at EV<0.50 (test) | N at EV<0.10 (test) | r holdout | N at EV<0.50 (holdout) | N at EV<0.10 (holdout) |
|---|---:|---:|---:|---:|---:|---:|
| 0.5c / 85–89 | 0.9851 | 47 | 154 | 0.9861 | 50 | 166 |
| 0.5c / 90–92 | 0.9827 | 40 | 132 | 0.9868 | 53 | 173 |
| 0.5c / 93–95 | 0.9846 | 45 | 149 | 0.9785 | 32 | 107 |
| 1c / 85–89 | 0.9728 | 26 | 84 | 0.9930 | 99 | 327 |
| 1c / 90–92 | 0.9888 | 62 | 205 | 0.9807 | 36 | 119 |
| 1c / 93–95 | 0.9895 | 66 | 218 | 0.9722 | 25 | 82 |
| 1.5c / 85–89 | 0.9713 | 24 | 80 | 0.9827 | 40 | 133 |
| 1.5c / 90–92 | 0.9685 | 22 | 73 | 0.9821 | 39 | 128 |
| 1.5c / 93–95 | 0.9810 | 37 | 120 | 0.9843 | 44 | 146 |
| 2c / 85–89 | 0.9583 | 17 | 55 | 0.9575 | 16 | 54 |
| 2c / 90–92 | 0.9530 | 15 | 48 | 0.9604 | 18 | 58 |
| 2c / 93–95 | 0.9529 | 15 | 48 | 1.0059 | none (r>1, n=351, not significant) | none |
| 2.5–3c / 85–89 | 0.9490 | 14 | 44 | 1.0063 | none (r>1, n=259, not significant) | none |
| 2.5–3c / 90–92 | 0.9530 | 15 | 48 | 0.9535 | 15 | 49 |
| 2.5–3c / 93–95 | 0.9600 | 17 | 57 | 0.9890 | 63 | 209 |
| 3.5–5c / 85–89 | 0.9318 | 10 | 33 | 1.0101 | none (r>1, n=115, not significant) | none |
| 3.5–5c / 90–92 | 0.9594 | 17 | 56 | 1.0099 | none (r>1, n=67, not significant) | none |
| 3.5–5c / 93–95 | 0.9525 | 15 | 48 | 1.0214 | none (r>1, n=111, not significant) | none |
| >5c / 85–89 | 0.8840 | 6 | 19 | 0.9114 | 8 | 25 |
| >5c / 90–92 | 0.8889 | 6 | 20 | 0.9733 | 26 | 86 |
| >5c / 93–95 | 0.9359 | 11 | 35 | 0.9006 | 7 | 22 |

Pooled overall (test): N below 0.95 = 2, below 0.75 = 10, below 0.50 = 25, below 0.25 = 49, below 0.10 = 80. Pooled holdout: 3, 17, 40, 80, 133. A 60-leg independent ticket at 0.5c half-spread retains only 35–43% of stake in expectation. A 100–150-leg ticket retains 7–25% on tight quotes and under 1% on wide quotes.

### Correlated same-game break-even N (model sensitivity)

Using the train pooled pairwise ICC (ρ = 0.088) and the lower cross-market ICC (ρ = 0.010), plus fixed stress values (0.02, 0.05, 0.107, 0.0), for an all-in-one-game beta-binomial ticket:

| Split | p | c (ask+fee) | ρ=0 (independent) | ρ=0.02 | ρ=0.05 | ρ=0.107 |
|---|---:|---:|---|---:|---:|---:|
| Test | 0.8842 | 0.9099 | no break-even | 33 | 14 | 7 |
| Holdout | 0.8934 | 0.9091 | no break-even | 19 | 9 | 5 |

Per-cell correlated N_be at ρ=0.02 ranges from 12 (0.5c/85–89 test) to 236 (>5c/93–95 holdout); at ρ=0.107 it ranges from 3 to 42. Full per-cell values are in the JSON (`compound.<split>.cells.<hs|ask>.N_be_corr`).

**Why the correlated break-even is not an edge:** the beta-binomial common-factor model assumes all N legs share one latent game probability. Pairwise ICC does not identify the 60–150-way joint hit. The measured correlation comes almost entirely from duplicate/nested same-market legs (same player different line, or opposite-side tickers of the same market); it is near zero across different players (train φ = −0.003) and small across different stat families (train φ = 0.025, holdout 0.0002). For realistic Blaine-style tickets that mix games, with k legs per game, the cross-game product keeps exponential decay: at ρ=0.02 no k ∈ {2, 5, 10} reaches break-even within 150 legs; only k=20 in holdout (N=20) does. At ρ=0.107 (an upper bound dominated by duplicate legs), k=10 reaches break-even at 10 legs. No measured cross-market correlation supports ρ=0.107.

## 5. Counterargument first: within-ticket correlation

Train-only pairwise analysis: pairs of distinct tickers in the same game, marginal `p` from train `(half-spread × ask band)` cell hit rates, `φ = Σ(h1−p1)(h2−p2) / Σ√(p1(1−p1)p2(1−p2))`.

| Stratum | Train pairs | Observed joint hit | Product of marginals | φ train | φ test | φ holdout |
|---|---:|---:|---:|---:|---:|---:|
| Different stat family | 6,160 | 0.8513 | 0.8212 | 0.025 | 0.027 | 0.0002 |
| Same stat, different player | 6,717 | 0.8126 | 0.8205 | −0.003 | −0.001 | 0.003 |
| Same player, different line | 639 | 0.8404 | 0.8172 | 0.294 | 0.399 | 0.090 |
| Game-level same stat (nested lines / duplicate ML-side expressions) | 805 | 0.8957 | 0.8074 | 1.02 (duplicate exposures) | 0.357 | 0.294 |
| All pairs pooled | 14,321 | 0.8351 | 0.8199 | 0.088 (game-bootstrap 95% CI 0.046..0.243) | 0.090 | 0.023 |
| Cross-market only (different stat or different player) | 12,877 | — | — | 0.010 | 0.016 | 0.0006 |

Conclusion on the counterargument: same-ticket correlation is real only when legs share a player/market (nested lines or duplicate expressions). For legs from different players, correlation is ~0. Positive correlation raises the joint hit rate, which helps a large ticket, but for a realistic cross-game ticket the gain is small: about +0.3% to +2.2% EV at k=2–5 legs per game under the measured cross-market ICC (ρ=0.02), and up to ~+10% at k=5 under the duplicate-heavy upper bound ρ=0.107 (see `mixed_k_per_game` in JSON). It does not turn a −1.5c to −2.6c per-leg deficit into positive EV in the test or holdout windows. It does mean the naive `r^N` cost curve is a lower bound on ticket EV for concentrated same-game tickets; the true curve sits between `r^N` and the beta-binomial sensitivity above.

## 6. Train-only rule selection and out-of-sample evaluation

Candidate rules were fixed in advance. Train selection among cells with n ≥ 100 (7 cells) picked the single highest train `r`: **0.5c / 93–95** (n=552, r=1.0173, edge +1.63c, cluster SE 0.95c, 95% CI [−0.23c, +3.49c], not significant even in train). Three cells had train r > 1: 0.5c/90–92 (r=1.0108), 0.5c/93–95 (r=1.0173), 1c/90–92 (r=1.0072).

| Rule | Train n / r / edge | Test n / r / edge (SE, basis) | Holdout n / r / edge (SE, basis) | Outcome |
|---|---|---|---|---|
| R0 all legs | 2,929 / 0.9784 / −1.96c | 30,301 / 0.9716 / −2.59c (0.33 game) | 16,792 / 0.9828 / −1.56c (0.38 game) | Negative, significant OOS |
| R1 half-spread ≤ 1c | 2,396 / 0.9907 / −0.85c | 19,327 / 0.9838 / −1.47c (0.37 game) | 12,165 / 0.9835 / −1.50c (0.44 game) | Negative, significant OOS |
| R2 half-spread ≤ 1.5c | 2,494 / 0.9917 / −0.76c | 22,855 / 0.9824 / −1.60c (0.35 game) | 14,546 / 0.9834 / −1.51c (0.40 game) | Negative, significant OOS |
| R3 ask ≥ 90c | 1,633 / 0.9920 / −0.74c | 18,063 / 0.9730 / −2.51c (0.32 game) | 9,901 / 0.9804 / −1.83c (0.35 game) | Negative, significant OOS |
| R4 train-best cell (0.5c, 93–95) | 552 / 1.0173 / +1.63c | 2,869 / 0.9846 / −1.45c (0.58 game) | 1,759 / 0.9785 / −2.03c (0.72 game) | Train positive, fails OOS |
| R5 train cells with r > 1 | 1,222 / 1.0135 / +1.25c | 8,228 / 0.9848 / −1.40c (0.44 game) | 5,236 / 0.9822 / −1.65c (0.53 game) | Train positive, fails OOS |
| R6 exclude half-spread > 5c | 2,668 / 0.9890 / −1.00c | 27,911 / 0.9770 / −2.09c (0.32 game) | 16,609 / 0.9835 / −1.50c (0.38 game) | Negative, significant OOS |

Maker fee stress and zero-fee versions of every rule are in the JSON. Maker stress changes r by about +0.5–0.6c per leg (products of ask and 1−ask), which is not enough to flip any test or holdout rule positive. Zero-fee r is also below 1 for every rule in test and holdout.

Train and test/holdout composition differs: 3PM, AST, NHL Points, PTS, REB appear only in holdout; Passing, Receiving, Rushing are concentrated in test; train has only 2,929 rows. The apparent train-positive high-ask tight cells do not generalize. That is a KILL, not a nomination.

## 7. Pregame bid/ask path by minutes to tip (descriptive)

From the Dec 2026 snapshot parquet, converted from UTC `game_start_utc` to America/New_York `slate_et`, filtered to `slate_et <= 2026-12-26` and ask 0.85–0.95. 361,663 quotes. No rule was fitted on this (it is holdout-period data).

| Minutes to tip | Quotes | Mean quoted spread | Fraction 1c wide |
|---|---:|---:|---:|
| 0–15 | 205 | 1.54c | 72.7% |
| 15–30 | 16,966 | 2.31c | 40.5% |
| 30–60 | 16,990 | 2.04c | 47.1% |
| 60–120 | 33,238 | 2.21c | 46.4% |
| 120–240 | 61,659 | 2.23c | 45.7% |
| 240–480 | 100,684 | 2.29c | 41.0% |
| 480+ | 131,921 | 8.16c | 16.6% |

Very early quotes are much wider (mean 8.2c for 480+ minutes to tip). The 85–95c leg file's average half-spread and overpay mix is sensitive to quote timing; wide quotes carry 4–10c overpay and dominate the cost tail.

## 8. Maker adverse-selection simulation (FBQ-400 reusable simulator)

The guardrail names `research/freebuff_runs/maker_fill_simulator.py` and `research/freebuff_runs/fbq404_work/shadow_sim.parquet`; those paths do not exist in this workspace. The study used the available copies at `research/freebuff_runs/xres042_work/inputs/maker_fill_simulator.py` and `.../inputs/shadow_sim.parquet` (9,989 rows, 10 ET slate dates 2026-12-08..2026-12-21). Fill rule: strict `min_side_ask_pretip <= L`; maker fee rate 0.0175; game- and date-clustered bootstrap (B=400). No maker-priced EDGE or ROI claim is made from the leg file; this simulation is reported as required.

| Scope | Limit | n | Fill rate | Hit | Fill | Adverse vs all | Realized minus ask | Maker ROI (fill) | 95% CI (game) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| All asks | bid | 9,989 | 12.6% | 0.5057 | 0.5270 | +2.13pp | −0.84c | −0.97% | [−5.78%, +3.76%] |
| All asks | bid+1c | 9,989 | 25.1% | 0.5057 | 0.5104 | +0.47pp | −0.84c | −1.78% | [−5.25%, +1.50%] |
| All asks | mid | 9,989 | 26.2% | 0.5057 | 0.5086 | +0.30pp | −0.84c | −2.24% | [−5.65%, +0.91%] |
| Ask 0.85–0.95 | bid | 1,917 | 9.5% | 0.8946 | 0.8901 | −0.45pp | −0.45c | +0.19% | [−5.17%, +5.02%] |
| Ask 0.85–0.95 | bid+1c | 1,917 | 24.4% | 0.8946 | 0.8889 | −0.57pp | −0.45c | −0.53% | [−3.48%, +2.53%] |
| Ask 0.85–0.95 | mid | 1,917 | 25.9% | 0.8946 | 0.8873 | −0.73pp | −0.45c | −0.67% | [−3.73%, +2.30%] |

The 85–95c slice has a 9.5% fill rate at the bid and a non-significant +0.19% fill ROI. This is not enough to offset the negative legs; combined with the taker overpay it confirms that maker pricing does not rescue the cost curve. Fill adverse selection is priced in per the guardrail (all-ask slice ROI −1.0% to −2.2% at fill).

## 9. Variant ledger

All evaluated variants are recorded in `fbqx867_work/fbqx867_results.json` under `ledger` (308 variant rows). Summary:

| Family | Variant rows | Description |
|---|---:|---|
| `cell_hs_x_ask` | 189 | 21 `(half-spread × ask band)` cells × 3 splits × 3 fee models (taker, maker stress, zero fee) |
| `rule_eval` | 63 | 7 rules × 3 splits × 3 fee models |
| `pooled_hs` | 21 | 7 half-spread bands × 3 splits |
| `pooled_ask` | 9 | 3 ask bands × 3 splits |
| `pair_correlation_stratum` | 12 | 4 strata × 3 splits |
| `correlated_overall` | 8 | 4 ICC values × 2 splits (test/holdout) |
| `maker_fill_sim` | 6 | 2 scopes × 3 passive limits |
| **Total** | **308** | Plus per-cell correlated EV/break-even tables in `compound` |

Because 21 cells × 3 splits and 7 rules are evaluated, individual small-sample positives (e.g. holdout 2.5–3c/85–89, 3.5–5c cells) must be treated as multiple-testing noise; none survives both test and holdout with a CI excluding zero.

## 10. Verdict

**KILL** for an executable edge from 85–95c legs selected by half-spread, ask band, or leg count. All train-selected and pooled rules have negative post-fee expected return on test and holdout, with game/date-clustered CIs that exclude break-even. The per-leg overpay is 0.4–1.0c on tight 0.5c quotes and 3–10c on wide quotes, and it compounds as `r^N`: a 60-leg ticket keeps only ~35–43% of stake on tight quotes, a 100-leg ticket ~18–25%, and a 150-leg ticket ~7–12% in test/holdout. Positive within-game correlation is concentrated in duplicate/nested same-market legs (same player different line, game-level duplicates) and is near zero across different players; only an unsupported all-in-one-game beta-binomial extrapolation produces a finite correlated break-even within 150 legs. Maker pricing does not fix the deficit (fill-conditional ROI on the 85–95c shadow slice is +0.19% at the bid with a 9.5% fill rate, not significant, and negative at bid+1c/mid).

Useful operational finding for cost control (not an edge claim): quote width is the dominant cost driver, and very early quotes (480+ minutes to tip) are much wider (mean 8.2c vs 2.0–2.3c inside 4 hours). Any future forward paper test should exclude wide quotes and early quotes, and must treat any positive high-ask tight cell as untested until forward data confirms it beyond fees and correlation.

## Files and compliance

- Script: `research/freebuff_runs/fbqx867_leg_count_vs_half_spread_cost.py`
- Compact JSON: `research/freebuff_runs/fbqx867_work/fbqx867_results.json` (ledger, cells, rules, correlation, compound curves, snapshot summary, maker sim)
- Run log: `research/freebuff_runs/fbqx867_work/run.log`
- No intermediate prediction dumps were created. No shared input parquet was modified. No git-tracked report existed at the target path (checked with `git ls-files --error-unmatch`); this report is a new file.
- Validation guardrails honored: no `translated_main_fair` or synthetic-ask ROI used; no raw UTC timestamp slicing on box-score JSONs (snapshot dates converted UTC→ET `America/New_York`); maker adverse selection checked with the reusable simulator against `shadow_sim.parquet`; no live processes, databases, ports, or credentials touched. Local compute only; peak memory stayed small (all inputs are <= 50k rows / parquet columns read in 250k-row batches).
