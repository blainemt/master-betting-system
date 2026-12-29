# SLQ-069: Cross-game orthogonal parlays vs same-game SGPs vs tip-wave rollovers vs Kelly singles

**Verdict: NO EDGE.** Strongest counterargument PARTIALLY CONFIRMED: cross-game orthogonality lowers 
variance but cannot flip negative real-ask EV positive, and zero-RFQ-cut A4 singles lead the majority 
of positive-EV cells; however A4 does NOT uniformly dominate A1 at every bankroll, and zero-RFQ-cut 
A3 tip-wave rollovers are crippled by $1-minimum integer-contract stage-2 financing (0/159 top ranks). No maker ROI claim is made.

## Guardrails & coverage
- F1/F2 real-vig rows=67332, F3 real Kalshi legs=25094 across 20 ET dates (2026-12-03..2026-12-25); full-F3 gate=True.
- Zero `translated_main_fair` rows used; consensus_main fair==ask rate=0.0; exact cent-rounded Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; $1 minimum integer tickets.
- ET slate dates only (UTC->America/New_York for F3 `game_start_utc`, NCAAB `start_utc`, NHL `start`, NBA `commence_time`), Nov 28-29 excluded, DNP/Out excluded, empirical tip coverage=1.0.
- Walk-forward residual correlation: same-game same-side rho=0.115854, cross-game rho=0.000991; paired circular ET-date block bootstrap B=2000, block=5 days.

## Step 1: empirical RFQ cut surface (pregame, ET dates, Nov 28-29 excluded)
Usable pregame fills n=168 on 12 ET dates; excluded Nov 28-29=44, live/in-game=82. Cut = prod(asks)/all-in fill multiple (>1 = worse fill); ticket price = prod(ask)/cut.

| concentration | posted mult | n | dates | p25 | median | p75 | date-clustered 95% CI | sparse |
|---|---|---:|---:|---:|---:|---:|---|---|
| orthogonal_mlg1 | <5x | 1 | 1 | 1.014815 | 1.014815 | 1.014815 | NA | True |
| orthogonal_mlg1 | 5-10x | 0 | 0 | None | None | None | NA | True |
| orthogonal_mlg1 | 10-25x | 0 | 0 | None | None | None | NA | True |
| orthogonal_mlg1 | >25x | 6 | 1 | 1.23399 | 1.282547 | 1.637579 | [1.283, 1.283] | True |
| concentrated_mlg2plus | <5x | 7 | 3 | 0.99478 | 1.004422 | 1.018711 | [1.004, 1.004] | True |
| concentrated_mlg2plus | 5-10x | 3 | 2 | 1.032999 | 1.042558 | 1.067005 | [1.043, 1.043] | True |
| concentrated_mlg2plus | 10-25x | 3 | 3 | 1.083193 | 1.237513 | 1.244116 | [1.238, 1.238] | True |
| concentrated_mlg2plus | >25x | 148 | 12 | 1.383605 | 1.786278 | 2.454742 | [1.589, 1.972] | False |

- Direct pregame <25x pooled median=1.018928 (n=14); H29 canonical sub-25x=1.0854 with wave CI [1.0276, 1.1977] (n=12); A1 uses the conservative H29 canonical cut.
- **Confidence: LOW/UNKNOWN** on the orthogonal vs concentrated cut differential: `max_legs_per_game==1` has only 1 fill <5x, 0 in 5-10x, 0 in 10-25x, and 6 >25x fills on a single ET date.

## Step 2/3: realized OOS architecture comparison (delta_p=0, $1 minimum tickets)
| fold | tier | B0 | A1 logW | A2 logW | A3 logW | A4 logW | M1_A4 logW | A4 P(ruin) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | 2-4x | 10 | -0.020489 | 0.005453 | -0.028226 | -0.019058 | -0.017445 | 1.0 |
| F1 | 2-4x | 25 | -0.025351 | 0.003063 | -0.031893 | -0.024498 | -0.025943 | 1.0 |
| F1 | 2-4x | 100 | -0.019847 | 0.002623 | -0.049399 | -0.024841 | -0.010337 | 0.0 |
| F1 | 2-4x | 250 | -0.018808 | 0.003169 | -0.05464 | -0.016914 | -0.012012 | 0.0 |
| F1 | 5-10x | 10 | -0.016837 | -0.030925 | -0.032176 | -0.028137 | -0.027098 | 1.0 |
| F1 | 5-10x | 25 | -0.009639 | -0.02372 | -0.158433 | -0.035486 | -0.036124 | 1.0 |
| F1 | 5-10x | 100 | -0.006892 | -0.009646 | -0.047433 | -0.047703 | -0.054039 | 1.0 |
| F1 | 5-10x | 250 | -0.006943 | -0.003987 | -0.178989 | -0.067548 | -0.00837 | 1.0 |
| F1 | 10-25x | 10 | -0.022634 | -0.02815 | -0.149288 | -0.072554 | -0.073718 | 1.0 |
| F1 | 10-25x | 25 | -0.037044 | -0.024089 | -0.162031 | -0.187638 | -0.122733 | 1.0 |
| F1 | 10-25x | 100 | -0.047092 | -0.012768 | -0.049331 | -0.111412 | -0.125306 | 1.0 |
| F1 | 10-25x | 250 | -0.013097 | 0.000396 | -0.05307 | -0.04273 | -0.017344 | 0.0 |
| F2 | 2-4x | 10 | -0.028446 | -0.02682 | -0.026133 | -0.017775 | -0.017924 | 1.0 |
| F2 | 2-4x | 25 | -0.035981 | -0.026117 | -0.033795 | -0.027621 | -0.032213 | 1.0 |
| F2 | 2-4x | 100 | -0.039953 | -0.013676 | -0.048628 | -0.027603 | -0.007749 | 0.0 |
| F2 | 2-4x | 250 | -0.017529 | -0.010367 | -0.056007 | -0.015323 | -0.006825 | 0.0 |
| F2 | 5-10x | 10 | -0.027657 | -0.025502 | -0.027611 | -0.020681 | -0.020747 | 1.0 |
| F2 | 5-10x | 25 | -0.002127 | -0.029361 | -0.172074 | -0.030764 | -0.032402 | 1.0 |
| F2 | 5-10x | 100 | -0.011094 | -0.039059 | -0.063134 | -0.054281 | -0.049722 | 1.0 |
| F2 | 5-10x | 250 | -0.015475 | -0.011184 | -0.06442 | -0.019105 | -0.008926 | 0.0 |
| F2 | 10-25x | 10 | -0.016695 | -0.028069 | -0.033134 | -0.067185 | -0.067711 | 1.0 |
| F2 | 10-25x | 25 | -0.034125 | -0.025209 | -0.179423 | -0.065774 | -0.066351 | 1.0 |
| F2 | 10-25x | 100 | -0.008543 | -0.034387 | -0.068995 | -0.107657 | -0.094337 | 1.0 |
| F2 | 10-25x | 250 | -0.002825 | -0.009979 | -0.073436 | -0.02867 | -0.014731 | 0.0 |
| F3 | 2-4x | 10 | -0.013946 | 0.032158 | -0.102295 | -0.19609 | -0.19546 | 1.0 |
| F3 | 2-4x | 25 | -0.019306 | 0.017901 | -0.082246 | -0.046394 | -0.01781 | 0.0 |
| F3 | 2-4x | 100 | -0.034713 | 0.021367 | -0.096886 | -0.097565 | -0.055121 | 0.0 |
| F3 | 2-4x | 250 | -0.037737 | 0.022207 | -0.103349 | -0.100763 | -0.066986 | 0.0 |
| F3 | 5-10x | 10 | -0.026232 | 0.063167 | -0.055931 | 0.090039 | 0.078446 | 0.0 |
| F3 | 5-10x | 25 | -0.010645 | 0.078112 | -0.030359 | 0.061821 | 0.046246 | 0.0 |
| F3 | 5-10x | 100 | -0.016873 | 0.082022 | -0.06185 | 0.048801 | 0.028953 | 0.0 |
| F3 | 5-10x | 250 | -0.019693 | 0.083161 | -0.059493 | 0.049999 | 0.033272 | 0.0 |
| F3 | 10-25x | 10 | 0.033192 | -0.227557 | -0.190276 | -0.229608 | -0.22526 | 1.0 |
| F3 | 10-25x | 25 | 0.013231 | 0.041881 | -0.051785 | -0.21436 | -0.214497 | 1.0 |
| F3 | 10-25x | 100 | 0.010848 | 0.066947 | -0.049403 | -0.047384 | -0.019863 | 0.0 |
| F3 | 10-25x | 250 | 0.013982 | 0.0686 | -0.054285 | -0.049779 | -0.015711 | 0.0 |

- Full tested grid=1152 tests: BH<0.05=43, Holm<0.05=0.
- XRES-033 noise-floor passes (variant > M1 + 2*SE_M1)=3/144.
- Walk-forward fitted copula rho by fold: {'F1': {'rho': 0.0, 'n': 0, 'realized_joint_hit': None, 'independence_pred': None, 'sparse': True}, 'F2': {'rho': -0.3, 'n': 1251, 'realized_joint_hit': 0.099121, 'independence_pred': 0.17616, 'copula_pred': 0.119681, 'sparse': False}, 'F3': {'rho': -0.3, 'n': 2469, 'realized_joint_hit': 0.098015, 'independence_pred': 0.177596, 'copula_pred': 0.121987, 'sparse': False}}.
- Walk-forward copula calibration on same-game SGPs: F1: realized=0.12619, indep=0.174636, copula=0.174636, copula_brier=0.089297 vs indep_brier=0.089297 (n=420); F2: realized=0.068127, indep=0.174946, copula=0.121503, copula_brier=0.054984 vs indep_brier=0.064146 (n=411); F3: realized=0.283019, indep=0.180655, copula=0.13832, copula_brier=0.211178 vs indep_brier=0.198218 (n=53)

## Step 4: exact break-even per-leg edge e* (pp over real ask, E[log W]/slate > 0)
| B0 | A1 median | A2 median | A3 median | A4 median | finite cells |
|---:|---:|---:|---:|---:|---:|
| 10 | 3.159 | 4.6 | None | 3.802 | 20 |
| 25 | 2.748 | 3.072 | None | 3.151 | 23 |
| 100 | 2.035 | 0.954 | None | 1.597 | 23 |
| 250 | 2.274 | 0.806 | None | 1.462 | 23 |

Dominance under injected positive edge (+1..+6 pp): 
RFQ arms (A1/A2) beat zero-RFQ arms (A3/A4) in 117/216 (fold,tier,bankroll,delta) cells; among 159 cells with positive E[log W]/slate, first-place counts are A1=59, A2=13, A3=0, A4=87. A3 never reaches E[log W]>0 within +6pp: with $1-minimum tickets, integer stage-1 contracts cannot efficiently fund stage-2, so double ceil taker fees plus stage-2 financing destroy more log-wealth than a single sub-25x RFQ cut.

## Step 5: verdict & confidence
- **EDGE=False, DEPLOYABLE_FIX=False.** Some realized F3 cells are positive (e.g. A2 5-10x logW/slate=0.082022 on 18 dates), but 0/1152 cells survive Holm correction (43 BH<0.05), only 3/144 pass the XRES-033 noise floor, and the walk-forward copula fails OOS on F3 (realized same-game joint hit 0.283019 vs copula pred 0.13832), so no deployable edge is claimed.
- **Confidence: HIGH** that zero-edge cross-game orthogonality cannot create positive EV (fee+cut arithmetic) and that $1 quantization cripples A3 two-stage rollovers; **MODERATE** that zero-RFQ-cut A4 singles beat RFQ combos on most positive-EV cells (but NOT uniformly over A1 at every bankroll); **LOW/UNKNOWN** on the exact orthogonal-vs-concentrated RFQ haircut gap (sparse K=1-leg-per-game real fills) and on F3 same-game copula stability.

## Reproducibility
Run `python3 research/freebuff_runs/slq069_cross_game_orthogonal_parlays_vs_sgp_rollovers_singles_breakeven_frontier.py`. Only read-only SQLite (`?mode=ro` on `data/odds_hist.db`) and immutable parquet/JSONL inputs are read; all outputs are written inside `research/freebuff_runs/`.
