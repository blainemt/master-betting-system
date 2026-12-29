# Real-ticket leg calibration: player props vs game lines (Exp 66)
Strategy Lab, 2026-12-01 03:37 PT (commit 20b574588). Paper / read-only. Script `exp66_prop_vs_gameline_calibration.py`, numbers `exp66_prop_vs_gameline_results.json`.
Context: research/blindspots/2026-12-01_safe-stack-p-products-overconfident.md (scored safe stacks 0 wins vs 2.72 expected).

## Verdict (read this first)
**Strongest counterargument first:** the clean window (barred Nov 28-29 removed) is **8 game-days, 2026-10-29..11-27 — TOO SHORT under IDEA-56 (< 14)**.
The 1,403 leg records come from only 44 tickets and 110 games, mostly on a handful of nights, under several model versions. A fill-time ask
is stored for only 276 of them (20%, mostly Oct 29-30). Nothing below can certify or reject the model.

1. **Signal vs actual, leg by leg, the stored model p is NOT overconfident on average.** Player props hit 0.869 vs mean p 0.838
   (+3.1 pts, game-clustered 95% CI −0.4 to +6.5). Game lines hit 0.778 vs 0.836 (−5.8 pts, CI −14.2 to +2.8): leaning overconfident, but
   n = 180 legs / 25 games / 2 days, so unresolved. The 0.9+ band is close to calibrated (props 0.931 vs 0.926; game lines 0.893 vs 0.922).
   Confidence: low-moderate (window too short).
2. **Beats-the-price (separate question):** on the 276 legs with a stored fill ask, legs hit above the ask (props +7.8 pts, CI +0.9 to
   +13.8; game lines +5.0, CI −1.8 to +12.2), but **the model's Brier is no better than the ask's** (all legs: model − ask −0.0011,
   CI −0.0058 to +0.0038). The model adds no measurable information over the price on these legs. Confidence: low (n, dates).
3. **So the 0-for-8 safe-stack miss is not explained by average leg overconfidence.** (CORRECTED 2026-12-01 — see "Erratum" below: the 0 vs 2.72 figure was a selection artifact.) It is consistent with joint failure: same-game legs that
   miss together, a few fat-tail legs (e.g. A14's Sengun 4+ REB at 0.97 — A14 is NOT in this sample, its legs file is not linked in the combos
   log), and segment problems (game lines, NHL points) that averages hide. Leg calibration does not validate a p-product.
   Confidence: moderate.

**Recommendation (explicit, amended 2026-12-01):** the model p-product is **uninformative** at ticket level (worse than the price at leg level; off by roughly 60x in either direction at ticket level), not an upper bound. Until a table like this one, on >= 14 days with stored asks, supports otherwise, **size small stacks off the
fill-implied probability (1 / all-in multiple) or the stored conservative/honest joint, whichever is lower — not the stored model p-product.**
This is a recommendation to the sizing/placement owner; Strategy Lab changes nothing in the builder or placement.

## Sample and exclusions
- Source: data/real_kalshi_combos.jsonl rows with a `legs_file` (93 distinct legs files) and those files. Outcome = Kalshi market result
  (stored on the leg, SL cache, or a public GET). Hit = result == leg side.
- Leg records found: 2,726. **Excluded 687:** 673 missing a stored model p (model_p > p > model > model_live), 14 void/scalar.
  0 ungraded (every remaining market had settled). **Used: 2,039** = 1,403 primary + 636 barred.
- Fill ask (Exp 19b priority entry_ask > live_ask > ask > yes_ask > ask_drafted; yes_ask not used on NO legs; never price/ask_now/market_ask).
- Unit: leg per placed ticket. Game = ticker event code. CIs: game-clustered bootstrap, B = 2000, seed 66.
- No live/in-game legs in the primary window (all pregame); 114 live prop legs sit in the barred window.

## Primary table (barred Nov 28-29 EXCLUDED) — window 2026-10-29..2026-11-27, n_days 8 (TOO SHORT)
| cut | legs | tickets | games | days | mean p | hit | hit − p [95% CI] | Brier | log loss | legs w/ ask | mean ask | hit − ask [CI] | Brier model − ask [CI] |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 1403 | 44 | 110 | 8 | 0.838 | 0.857 | +0.020 [−0.010, +0.047] | 0.122 | 0.409 | 276 | 0.818 | +0.070 [+0.016, +0.122] | −0.0011 [−0.0058, +0.0038] |
| PLAYER-PROP | 1223 | 44 | 106 | 8 | 0.838 | 0.869 | +0.031 [−0.004, +0.065] | 0.114 | 0.389 | 202 | 0.809 | +0.078 [+0.009, +0.138] | −0.0025 [−0.0094, +0.0036] |
| prop p < 0.7 | 47 | 8 | 13 | 3 | 0.575 | 0.574 | −0.001 [−0.231, +0.172] | 0.238 | 0.669 | 39 | 0.597 | +0.019 [−0.254, +0.221] | −0.0004 |
| prop 0.7-0.8 | 309 | 30 | 59 | 6 | 0.770 | 0.916 | +0.146 [+0.085, +0.193] | 0.100 | 0.367 | 27 | 0.714 | +0.249 [+0.154, +0.305] | −0.0151 |
| prop 0.8-0.9 | 635 | 40 | 91 | 8 | 0.859 | 0.846 | −0.013 [−0.065, +0.033] | 0.130 | 0.427 | 69 | 0.844 | +0.084 [−0.010, +0.164] | −0.0029 |
| prop 0.9+ | 232 | 32 | 52 | 7 | 0.926 | 0.931 | +0.005 [−0.050, +0.051] | 0.065 | 0.260 | 67 | 0.934 | +0.036 [−0.012, +0.063] | +0.0018 [−0.0006, +0.0035] |
| prop safe (ask >= 0.90) | 69 | 10 | 10 | 2 | 0.919 | 0.986 | +0.067 [+0.010, +0.088] | 0.020 | 0.126 | 69 | 0.936 | +0.050 [−0.003, +0.069] | +0.0021 [−0.0001, +0.0036] |
| prop ask < 0.90 | 133 | 13 | 14 | 2 | 0.771 | 0.835 | +0.063 [−0.028, +0.148] | 0.127 | 0.416 | 133 | 0.743 | +0.092 [−0.006, +0.183] | −0.0049 |
| GAME-LINE | 180 | 11 | 25 | 2 | 0.836 | 0.778 | −0.058 [−0.142, +0.028] | 0.174 | 0.541 | 74 | 0.842 | +0.050 [−0.018, +0.122] | +0.0028 [−0.0013, +0.0067] |
| GL p < 0.7 | 7 | 2 | 6 | 1 | 0.655 | 0.714 | +0.060 | 0.208 | 0.607 | 7 | 0.674 | +0.040 | +0.0013 |
| GL 0.7-0.8 | 25 | 5 | 11 | 2 | 0.774 | 0.640 | −0.134 [−0.406, +0.108] | 0.248 | 0.700 | 3 | 0.763 | — | — |
| GL 0.8-0.9 | 120 | 9 | 25 | 2 | 0.839 | 0.783 | −0.056 [−0.155, +0.039] | 0.173 | 0.535 | 44 | 0.844 | +0.065 [−0.018, +0.142] | +0.0034 [+0.0006, +0.0065] |
| GL 0.9+ | 28 | 8 | 10 | 2 | 0.922 | 0.893 | −0.029 [−0.202, +0.087] | 0.103 | 0.409 | 20 | 0.910 | +0.040 [−0.048, +0.100] | +0.0028 |
| GL safe (ask >= 0.90) | 17 | 5 | 8 | 1 | 0.913 | 1.000 | +0.088 | 0.008 | 0.092 | 17 | 0.921 | +0.079 | +0.0014 |
| GL ask < 0.90 | 57 | 7 | 14 | 1 | 0.815 | 0.860 | +0.044 [−0.039, +0.148] | 0.120 | 0.406 | 57 | 0.819 | +0.041 [−0.040, +0.136] | +0.0033 |

### By sport x type and series (n >= 30, primary window)
| cut | legs | games | days | mean p | hit | hit − p [CI] | Brier | legs w/ ask | hit − ask [CI] | Brier model − ask [CI] |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA game lines | 82 | 9 | 2 | 0.832 | 0.720 | −0.112 [−0.235, +0.025] | 0.213 | 23 | +0.048 [−0.082, +0.190] | −0.0017 |
| NBA props | 492 | 42 | 6 | 0.809 | 0.884 | +0.075 [+0.040, +0.110] | 0.101 | 174 | +0.091 [+0.012, +0.167] | −0.0042 [−0.0119, +0.0020] |
| NFL props | 165 | 15 | 5 | 0.798 | 0.903 | +0.105 [−0.008, +0.181] | 0.104 | 14 | (1 game) | — |
| NHL game lines | 89 | 15 | 2 | 0.842 | 0.809 | −0.033 [−0.136, +0.056] | 0.152 | 46 | +0.037 [−0.035, +0.118] | +0.0047 [+0.0010, +0.0079] |
| NHL props | 566 | 49 | 4 | 0.875 | 0.846 | −0.029 [−0.074, +0.021] | 0.128 | 14 | −0.014 [−0.150, +0.072] | −0.0007 |
| NHL PTS (player points) | 517 | 38 | 3 | 0.879 | 0.845 | −0.034 [−0.083, +0.019] | 0.128 | 0 | — | — |
| NBA REB | 165 | 36 | 6 | 0.822 | 0.927 | +0.106 [+0.055, +0.148] | 0.078 | 48 | +0.140 [+0.091, +0.217] | −0.0051 [−0.0170, +0.0004] |
| NBA 3PT / AST / PTS | 121 / 84 / 83 | 29 / 33 / 26 | 6 | 0.79 / 0.83 / 0.83 | 0.85 / 0.90 / 0.92 | +0.06 / +0.07 / +0.09 (all CIs cover 0) | | | | AST −0.0111 [−0.0302, −0.0009] |
| NBA TOTAL / NHL TOTAL | 38 / 59 | 9 / 15 | 2 | 0.84 / 0.85 | 0.79 / 0.80 | −0.05 / −0.06 (CIs cover 0) | | 18 / 37 | +0.15 / +0.05 | NHL TOTAL +0.0047 [+0.0019, +0.0079] (model worse than ask) |
| NFL RECYDS / RSHYDS | 99 / 37 | 14 / 12 | 4 / 3 | 0.79 / 0.80 | 0.91 / 0.86 | +0.12 / +0.06 (CIs cover 0) | | 0 | — | — |

Sensitivity, unique (ticker, side) legs: props 683 legs, hit 0.865 vs p 0.828 (+0.038 [+0.007, +0.065]); game lines 110 legs, 0.745 vs 0.831
(−0.085 [−0.167, +0.010]). Same direction, slightly stronger.

## BARRED window, Nov 28-29 (shown only; NOT used for any rule)
| cut | legs | tickets | games | mean p | hit | hit − p [CI] | Brier | legs w/ ask | hit − ask [CI] |
|---|---|---|---|---|---|---|---|---|---|
| ALL | 636 | 20 | 72 | 0.854 | 0.851 | −0.003 [−0.053, +0.043] | 0.119 | 121 | −0.003 [−0.102, +0.098] |
| PLAYER-PROP | 505 | 17 | 34 | 0.846 | 0.844 | −0.002 [−0.055, +0.049] | 0.123 | 114 | +0.002 [−0.106, +0.107] |
| GAME-LINE | 131 | 8 | 48 | 0.884 | 0.878 | −0.006 [−0.144, +0.093] | 0.102 | 7 | −0.071 |
(Live prop legs on Nov 29: 114, hit 0.728 vs p 0.708. The many tickets lost on Nov 28-29 died on joint misses, not on average leg calibration.)

## What would change this
>= 14 game-days of real ticket legs with a stored model p AND a stored fill ask (A14-style legs files linked in the combos log), split the
same way. If game lines stay below p with a CI excluding 0, or the model never beats the ask on Brier, keep sizing off fill-implied /
conservative joints and treat the model p-product as uninformative (not an upper bound, not a forecast).

## Erratum (2026-12-01, from Blindspots Bot; SL re-ran the numbers independently)
The earlier "0 wins vs 2.72 expected" and my "upper bound" wording used only tickets with a stored `model_joint` — a selection artifact. The Oct 29 A2 safe stack has no stored joint, but its legs file carries model p for all 16 legs (product 0.239), and it won. SL recomputed from `/workspace/scratch/blindspots_2026-12-01/p4/typed_join.pkl` (64 settled tickets with leg-level model p; all-hit on those legs matches the Kalshi result on all 64). Poisson-binomial, tickets treated as independent (overlap makes tails fatter). **Descriptive only; includes barred Nov 28-29 tickets; no rule is picked from it.** Window: first ticket Oct 29, last Nov 29 (see ticket_level.csv for days; fewer than 14 distinct betting days, so TOO SHORT per IDEA-56).

| model p-product bucket | tickets | wins | sum model p | sum fill-implied |
|---|---:|---:|---:|---:|
| <= 0.01 | 38 | 2 | 0.10 | 0.93 |
| 0.01-0.1 | 17 | 0 | 0.53 | 0.63 |
| 0.1-0.3 | 6 | 1 | 1.06 | 1.36 |
| > 0.3 | 3 | 0 | 1.92 | 1.11 |
| ALL | 64 | 3 | 3.60 | 4.03 |

- Overall the product is not overconfident: 3 wins vs 3.60 expected, P(<=3) = 0.49; fill-implied 4.03 is no better.
- Sub-1% bucket is underconfident: 2 wins vs 0.10 expected, P(>=2) = 0.004. Those are Nov 22 T2/T3 (model products 0.0040/0.0036 vs fills 0.24/0.23): the price was right, the model product ~60x low. Caveat: the bucket is defined by the model product itself, and 2 wins is a tiny count (moderate confidence).
- High bucket (>0.3) is 0 for 3 vs 1.92 expected; three tickets with already-named defects, not a measured model-wide bias.
- Net: the p-product carries no reliable ticket-level information in either direction. Sizing off min(fill-implied, conservative joint) is unchanged, for that reason rather than because the product is biased high.
- Ticket-level rows: research/blindspots/2026-12-01_p-product-not-overconfident-selection-artifact.md (Blindspots' table); SL did not copy its CSV.
