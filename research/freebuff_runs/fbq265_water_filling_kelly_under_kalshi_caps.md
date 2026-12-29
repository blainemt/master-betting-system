# FBQ-265 — Water-Filling Fractional-Kelly Breadth vs Concentration Allocator Under $50/$250/$1k Kalshi Per-Market Notional Caps

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 1. Question and design
Test whether a box-constrained water-filling fractional-Kelly allocator that spills residual bankroll down the ranked edge queue beats naive top-5 capped concentration on OOS daily log-wealth, and whether a marginal edge floor `e_min*` exists below which spill turns marginal log-growth negative.

- **Folds:** chronological walk-forward F1 = 2024-25, F2 = 2025-26. Nov 28-29 excluded. Zero `gid` overlap between F1/F2 (checked = 0).
- **Leg panel (32,247 positive-edge legs, 9,132 K=2 combos):**
  - NBA/NHL/NFL: `fbq014_oos_selected.parquet` OOS `p_hat_side`, price `a_best_side`, outcome `y_side`.
  - NCAAB: `fs_parlay_scored_ncaab.parquet`, `p_provided_model` fillna `p_prior`, price `ask`, outcome `hit`.
  - `fs_parlay_legs.parquet`, `fs_parlay_scored_nhl.parquet`, `fs_parlay_scored_nfl.parquet` audited for schema/date coverage; fbq014 OOS model probabilities preferred where available (no model probability for NBA/NFL/NHL in `fs_parlay_legs`).
  - `fbq230_bankroll_tiered_scaling_dabble_kalshi.json` used for cap tier reference only.
- **Net edge:** `e_i = p_i - a_eff_i`, `a_eff = ask + ceil(0.07 * ask * (1-ask) * 100)/100` (exact Kalshi taker fee). Maker stress: `ceil(0.0175 * ask * (1-ask) * 100)/100`.
- **Allocator:** fractional Kelly `f_i = (p_i - a_eff_i)/(1 - a_eff_i)`, `lambda = 0.25`. Box cap `w_i <= min(C_max/B, lambda*f_i)`, total daily cap `W_max = 0.10`, ranked descending by net edge.
  - Water-filling: fill each ranked leg up to its cap, spill down the queue (singles only, or singles + uncorrelated cross-game K=2 combos) until `W_max` or edge floor `e_min`.
  - Naive benchmark: top-5 capped concentration (same eligible singles and per-leg caps, no spill).
  - K=2 combos: cross-game pairs from top-20 daily legs, `p_combo = p_i*p_j`, `price_combo = price_i*price_j`, combo fee on combo price, outcome `hit_i & hit_j`; top-30 combos/day by edge.
- **Grid:** `B in {$5k, $25k, $100k, $500k}`, `C_max in {$50, $250, $1000}`, `e_min in {0.5%, 1%, 2%, 3%, 5%}`, singles-only vs singles+K=2, both folds = **240 cells**.
- **Inference:** date-clustered and game-clustered 95% bootstrap CIs (B=1,000) on the daily log-wealth difference (water-filling minus naive top-5); BH + Holm across all 240 cells. Day log-growth `log(1 + sum_i w_i*(hit_i/a_eff_i - 1))`.

## 2. Headline results ($25k bankroll, $250 cap)
| Fold | Variant | e_min | Water-fill mean daily log | Naive-5 mean daily log | Diff (WF − Naive) | Date 95% CI | Game 95% CI | BH q |
|---|---|---|---|---|---|---|---|---|
| F1 | singles_only | 0.5% | -0.01239 | -0.00734 | -0.00505 | [-0.00883, -0.00146] | [-0.00909, -0.00189] | 1.0 |
| F1 | singles_only | 2% | -0.01247 | -0.00725 | -0.00522 | [-0.00917, -0.00145] | [-0.00898, -0.00216] | 1.0 |
| F1 | singles_only | 5% | -0.01260 | -0.00773 | -0.00487 | [-0.00846, -0.00112] | [-0.00842, -0.00182] | 1.0 |
| F1 | singles+K2 | 2% | -0.02638 | -0.00725 | -0.01912 | [-0.03007, -0.00937] | [-0.03328, -0.01144] | 1.0 |
| F2 | singles_only | 0.5% | -0.00833 | -0.00435 | -0.00398 | [-0.00758, -0.00047] | [-0.00748, -0.00103] | 1.0 |
| F2 | singles_only | 2% | -0.00894 | -0.00524 | -0.00370 | [-0.00711, -0.00049] | [-0.00721, -0.00084] | 1.0 |
| F2 | singles_only | 5% | -0.01006 | -0.00544 | -0.00462 | [-0.00824, -0.00110] | [-0.00812, -0.00153] | 1.0 |
| F2 | singles+K2 | 2% | -0.01931 | -0.00524 | -0.01407 | [-0.02379, -0.00465] | [-0.02675, -0.00709] | 1.0 |

- At $25k/$250, water-filling annualizes to 0.125x (F1) and 0.231x (F2) vs naive top-5 0.298x / 0.424x (e_min=2%, singles). Sharpe is negative in every cell (F1 −5.13, F2 −4.01); max drawdown 0.887 / 0.786.
- Spilled legs (rank > 5 plus combos) realized mean per-dollar return **-8.44% (F1) / -10.23% (F2)** at e_min=2%; the spill is negative at every tested floor including 5%.
- K=2 combo spillover is strictly worse: diff ≈ -0.019 (F1) and -0.014 (F2) per day vs naive, with materially lower annualized multiple (0.012x / 0.042x).

## 3. Optimal spill floor and cap/bankroll behavior
- Per-fold best floor at $25k/$250 (singles): `e_min* = 3%` (F1) and `1%` (F2); both still underperform naive top-5 by -0.0045 / -0.0037 mean daily log, date CI upper bound < 0, BH q = 1.0. No floor makes spill marginal log-growth positive.
- Across all $B>=25k, C=250 cells, **zero** pass the gate. Only 1 of 240 cells has a date-CI diff > 0 (F2, $5k/$250, e_min=1%, +0.00017 [-0.00005, +0.00047], q=1.0), and it is below the $25k gate.
- When the per-market cap binds hard at high bankrolls ($500k/$50 or $100k/$250), water-filling must spill into thousands of additional legs (`spilled_n_bets` 4,725 in F1 $100k/$250) and loses more than top-5 (diff -0.0067 F1, -0.0071 F2).
- At $25k/$1000 the per-leg Kelly weight is below the cap / `W_max` binds quickly, so water-filling ≈ top-5 (diff ≈ 0; F1 0.0000, F2 +0.00005).

## 4. Statistical rigor / multiplicity
- Tests = 240. BH q <= 0.05 count = **0**; Holm q <= 0.05 count = **0**; min BH q = 1.0, min Holm q = 1.0. All water-filling-minus-naive date-bootstrap p-values are ~0.98–1.0 in favor of the null (spill ≤ 0).
- Naive-N sensitivity ($25k/$250, singles, e_min=2%): water-filling loses to top-1, top-3 and top-10 in both folds (F1 diff -0.0104 / -0.0094 / +0.00001; F2 -0.0083 / -0.0071 / +0.00001). Top-10 approaches water-filling only because it recovers almost the same broad set of negative-realized legs.
- Maker-fee stress ($25k, $250): per-leg fee reduction moves water-filling toward break-even but it still trails naive top-5 in both folds (F1 diff -0.00383 [-0.00755, +0.00005], F2 -0.00274 [-0.00619, +0.00077]); combos remain strongly negative (F1 -0.0189, F2 -0.0145).

## 5. Interpretation and limits
- The hypothesis is rejected on this OOS panel: with the specified exact taker fees, the post-fee model edges (`p_hat - ask - fee`) are not realized in outcomes. Water-filling spreads capital into additional negative-realized legs, so it degrades daily log-wealth relative to concentrated top-5 allocation, and the degradation grows with the amount of forced spill.
- The only regime where water-filling is not worse is where caps do not bind ($25k/$1000) and the allocator collapses to top-5 anyway. There is no deployable fix under $250 caps at $25k+.
- Limits: NBA/NHL/NFL prices are best-available retail book prices (Kalshi ask unavailable in these files); NCAAB probability uses `p_provided_model` where present else `p_prior`; combo execution assumes independent legs and cost = product of leg asks; allocation is myopic single-day with a fixed fractional-Kelly multiplier 0.25 and `W_max=0.10` (not re-tuned per fold). No SQLite opened, no bets/Trading APIs, no secrets, no prediction dumps retained.

**Artifacts:** `fbq265_water_filling_kelly_under_kalshi_caps.py`, `.json`, `.md`.
