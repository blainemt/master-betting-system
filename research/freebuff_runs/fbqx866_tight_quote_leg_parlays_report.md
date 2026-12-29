**These dates were used before: results can only KILL or NOMINATE for a forward paper test.**

# FBQ-866 — Parlays built only from tight-quote (<=2c wide) 85–95c legs, priced at the mid

## Counterargument first (steelman)

Tight quotes are exactly where a zero-edge midpoint is most plausible, and that cuts both ways. CLA-368 killed random and safest-first small tickets at the ask (-4% to -21% per $1), but those tickets paid the bid–ask spread and taker fee on every leg. Restricting to legs quoted <=1c or <=2c wide and pricing the ticket at the mid removes most of that cost: the pools are large (20,670 legs <=1c; 33,888 legs <=2c across 234 dates), the mid has zero fee, the fee schedules are `0.07*P*(1-P)` taker and `0.0175*P*(1-P)` maker stress, and tight quotes have far less embedded vig than wide quotes. If the CLA-368 loss was mostly spread plus fee, a tight-quote mid ticket should recover to roughly flat and could even be slightly positive out-of-sample. The counterargument to the hypothesis is that tight-quote legs are already the efficiently priced ones: the mid is fair, the true executable midpoint on a 1c quote is a half-cent tick that cannot be posted, passive fills on all `k` legs are rare and adversely selected, and any per-leg adverse-selection haircut compounds across `k` legs. The evidence below tests both sides directly and the skeptical side wins.

## Verdict: **KILL** — do not nominate for a forward paper test

**Do not run a forward paper test on tight-quote 85–95c parlay tickets.** Across every tight-width random ticket variant and every train-selected rule, out-of-sample ROI is negative or statistically indistinguishable from zero, and every adverse-selection (AS) variant is negative. Specifically:

- All 48 out-of-sample tight-width random ticket rows with AS applied are negative (worst: w1 k=8 holdout `mid_maker_AS` **-22.61%**, date-clustered t **-4.43**, BH q **0.0029**; test **-20.31%**, t **-5.30**, q **0.0002**).
- Of 72 out-of-sample main tight-width random ticket rows (test + holdout, six price variants), 63 are negative. The 9 positive rows are all non-AS `mid`/`mid_exec_maker` cells, with ROI only **+0.07% to +1.97%** and larger-cluster t **0.01 to 0.66** (BH q **0.81 to 0.99**): noise, not edge.
- Even with zero AS haircut and at the non-postable exact mid on 1c-wide legs, tight-width ticket ROI does not clear zero OOS: w2 random k=8 mid is **-0.01%** test and **-1.36%** holdout (t -0.29, q 0.92); w1 random k=8 mid is **-1.68%** test and **-4.62%** holdout.
- The all-width `mid` cells that look positive (e.g., k=8 holdout **+6.14%**, t 1.51, q 0.39) are a spread mirage: they mix in wide quotes whose midpoint is far above the executable price and are not BH-significant. Restricting to tight quotes removes the apparent edge (single-leg w2 mid: **-0.17%** test, **-0.17%** holdout).
- Maker fills do not rescue it. On the mandated 10-date shadow simulator, full 85–95c passive bid fill is 9.82% per leg (24.81% at passive bid+1c); joint all-leg fill probability for k=3/5/8 is only **0.095% / 0.00091% / 0.00000087%** at bid and **1.53% / 0.094% / 0.0014%** at bid+1c. The tight-width 85–95c subset fills slightly more (12.15% / 27.66%) but its k=8 all-fill probability is still only 4.75e-6% / 0.0034%. The shadow sample's tight-width 85–95c AS is +0.81pp at bid, so the mandated conservative negative haircut (0.81–2.19pp per leg) is conservative; either way, ticket returns are negative.

## Data audit

| Input | Verified shape | Notes / hash |
|---|---|---|
| `research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl` | **50,022 rows**, 13 columns, 234 dates (2025-11-03..2026-12-26), 50,006 unique tickers | Exact column order: `date,sport,game,player,team,stat_family,leg_type,kalshi_ticker,side,bid,ask,quote_minutes_before_start,outcome_hit`. 16 duplicate tickers are wide yes/no pairs; no duplicate ticker+side within any of the three width pools. `date` matches ticker datecode for all rows. SHA256 `0aaaa2255c3690f79c6c16532ac9a31a708ecd2f4f4fcf311c0bf557d96398c0`. |
| `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` | **3,028,906 rows**, 25 rowgroups, 24 ET dates (2026-12-03..2026-12-26) | Columns: `snapshot_id,sport,series,ticker,game_start_utc,minutes_to_tip,pregame,side,bid,ask,market_status`; all rows have `pregame=True`. Actual-leg post-quote path replay is covered but too sparse to estimate fills: 14,201 of 16,792 Dec holdout legs (10,244 of 12,165 w2 legs) have at least one snapshot with `minutes_to_tip` strictly below the leg's `quote_minutes_before_start`, but only a median of 1 post-quote snapshot per leg (mean 1.13; just 410 legs have >=2), so the min-ask crossing path cannot be reconstructed on actual legs. The panel also covers only Dec 3-26, i.e. part of the holdout and none of train/test. SHA256 `1833eef378277c86bae511da9adc0a0e9bbed7f1d1ca6fc763cb3700a6172c4d`. |
| `research/freebuff_runs/xres042_work/inputs/shadow_sim.parquet` | **9,989 rows**, 19 columns, 10 ET dates 2026-12-08..2026-12-21 | Mandated shadow proxy; only 10 dates, so it fails the 15-date formal gate and is proxy-only. Sports NBA 5,536 / NCAAB 3,889 / NHL 564; spread<=2c 8,185 rows. 85–95c [0.85,0.95) n=1,802; 85–95c & spread<=2c n=1,399. ALL-row precomputed `fill_at_L` 12.61% (y_fill 0.5270); raw `fill_at_L_plus_1c` 66.93% (uncapped, not passive). SHA256 `873b10c8b81953ca09c14b8587937848253131b827073b734deea1714d95fcc5`. |

**Guardrail compliance (CoS-064):**
- ET slate-date joins: `slate_date` was derived by converting UTC `game_start_utc` to America/New_York; raw UTC timestamp `[:10]` slicing was never applied to `nba_box/*.json` or box-score JSONs (none used in this study).
- Full F3 coverage gate (quote_time_log + results.jsonl, Dec 2026): verified via the compact derived audit `research/freebuff_runs/fbq793_work/inputs/f3_audit.parquet`: rows=53,206, ET dates=18 (2026-12-03..2026-12-22), distinct tickers=26,678, gate 15+ ET dates & 23k+ legs = True.
- Synthetic-ask ban: `fs_parlay_legs.parquet` `translated_main_fair` rows (fair == ask, zero-vig) were not used; all pricing uses real Kalshi bid/ask.

**Leg pool audit (all 85–95c rows, max date 2026-12-26):** NCAAB 17,478 / NBA 13,615 / NCAAF 10,816 / NFL 5,910 / NHL 2,203. Width<=1c: 20,670 (41.3%); <=2c: 33,888 (67.7%); <=3c: 39,895. Quote minutes: median 30, mean 66.1, min 0.42, max 1,440. bid=0.85 on 3,997 rows; width>0.05 on 5,288 rows; <=1c 20,670 / 2c 13,218 / 3c 6,007 / >3c 10,127 rows; for 1c-wide quotes the exact mid is a half-cent tick. Overall hit rate 88.74%.

**Split counts** (train <=2026-09-30; test 2026-10-01..2026-11-30; holdout 2026-12-01..2026-12-26):

| Pool | Split | Legs | Dates | Games | Hit rate |
|---|---|---|---|---|---|
| all 85–95c | train | 2,929 | 149 | 1,484 | 88.73% |
| all 85–95c | test | 30,301 | 61 | 2,657 | 88.42% |
| all 85–95c | holdout | 16,792 | 24 | 1,054 | 89.34% |
| <=1c | train | 1,963 | 144 | 1,096 | 90.12% |
| <=1c | test | 11,953 | 61 | 1,812 | 89.03% |
| <=1c | holdout | 6,754 | 24 | 905 | 89.18% |
| <=2c | train | 2,396 | 146 | 1,190 | 89.98% |
| <=2c | test | 19,327 | 61 | 2,097 | 89.23% |
| <=2c | holdout | 12,165 | 24 | 963 | 89.31% |

**Eligible dates with >=3 / >=5 / >=8 distinct games** (one leg per game constraint):

| Pool | Split | Dates eligible for k=3 / 5 / 8 |
|---|---|---|
| all 85–95c | train | 122 / 93 / 62 |
| all 85–95c | test | 52 / 47 / 39 |
| all 85–95c | holdout | 23 / 23 / 23 |
| <=1c | train | 112 / 75 / 44 |
| <=1c | test | 51 / 47 / 39 |
| <=1c | holdout | 23 / 23 / 23 |
| <=2c | train | 115 / 80 / 50 |
| <=2c | test | 51 / 47 / 39 |
| <=2c | holdout | 23 / 23 / 23 |

**Regime caveat:** the train period is mostly NCAAB game-team legs 2025-11..2026-03 plus NCAAF (2026-08-27..09-26) and NFL (2026-09-27..28); it contains no NBA or NHL rows and only 402 player-prop legs of 2,929. Test is Oct–Nov 2026 and holdout is Dec 2026 with a much heavier NBA/NCAAB prop mix (holdout: NBA 8,958 / NCAAB 5,830 / NHL 1,501 / NFL 503, no NCAAF). This is a real distribution shift; it limits how much train-selected rules can be trusted and is another reason the train-only selection was evaluated once on test/holdout rather than tuned on them.

**Fill coverage limitation:** the snapshot panel's 2026-12-03..2026-12-26 ET dates overlap only part of the holdout (none of train/test), and although 14,201 of 16,792 holdout legs have at least one strictly post-quote snapshot, the median is 1 post-quote snapshot per leg (mean 1.13; only 410 legs have >=2), which is far too sparse to estimate min-ask crossing fills on actual legs. Therefore the mandatory `maker_fill_simulator.py` run uses the shadow panel, exactly as the prompt and CoS-064 require. The shadow panel has 10 dates (<15-date formal gate), so its maker numbers are diagnostics/proxy inputs only, not deployable evidence.

## Method

- **Split and selection:** train <= 2026-09-30; test 2026-10-01..2026-11-30; holdout 2026-12-01..2026-12-26. Rules were selected on train only (highest train mean ROI for each target pricing, tie-break larger-cluster t). No results on or after 2026-12-27 were read.
- **Ticket definition:** same ET slate date, one leg per game, `k` in {3, 5, 8}; ticket price is the product of leg prices; ticket wins only if all `k` legs hit (`outcome_hit=1`); ROI per $1 staked is `payoff/cost - 1`.
- **Random construction:** for each date, choose `k` distinct games uniformly (random keys without replacement), then one leg uniformly within each chosen game. Up to **2,000 tickets per eligible date per k**, deterministic seed `20261227 + crc32(config_string)` (seed 20261227). Dates with fewer than `k` games are skipped.
- **Safest deterministic construction:** one ticket per eligible date. In each game pick the leg with the highest ask (ticker-ascending tie-break), rank games by that best-leg ask descending, and take the top `k` games. This is highest-implied-probability, not lowest-variance; it has only 112/51/23 eligible dates for w1 k=3 (and 44/39/23 for k=8), so its CIs are wide.
- **Pricing variants (exact):**
  - `ask_taker`: `P = prod(ask)`, fee `0.07 * P * (1-P)`, cost `P + fee`, payoff `y` (ticket win indicator).
  - `mid`: `P = prod(mid)`, no fee, cost `P`, payoff `y`.
  - `mid_maker`: `P = prod(mid)`, fee `0.0175 * P * (1-P)`, cost `P + fee`, payoff `y`.
  - `mid_maker_AS`: same cost as `mid_maker`; per leg haircut `delta = 2.19pp` if leg width <=1c else `0.81pp`; payoff `y * prod((mid_i - delta_i) / mid_i)`.
  - `mid_exec_maker`: `P = prod(floor_cent_mid_i)` where `floor_cent_mid = max(bid, min(floor(mid to cent), ask - 1c))`; for a 1c quote this is the bid, for a 2c quote it is the exact cent mid; fee `0.0175 * P * (1-P)`.
  - `mid_exec_maker_AS`: same executable cost as `mid_exec_maker` with the same AS payoff haircut.
  - All-width (`all`) gets only `ask_taker`, `mid`, `mid_maker`; tight-width (`w1`/`w2`) get all six.
  - Random-only fee/AS sensitivities (test + holdout only): `ask_taker_ceil` and `mid_maker_ceil` (fee rounded up to the cent), `mid_maker_AS_lo081` (uniform 0.81pp every leg) and `mid_maker_AS_hi219` (uniform 2.19pp every leg).
  - **Fee convention:** continuous `0.07*P*(1-P)` / `0.0175*P*(1-P)` as specified in the task; the cent-ceil sensitivity shows the effect of exchange tick rounding. No maker rebates, no cancel rules, no partial fills, and no borrowing of leg fill probabilities beyond the shadow simulator.
- **Single-leg calibration** (the premise test) uses five variants (`ask_taker`, `mid`, `mid_maker`, `mid_maker_AS`, `mid_exec_maker_AS`) for all/w1/w2 x train/test/holdout.
- **Inference:** cluster SE by ET date and by anchor game (the lowest-index sampled game, after sorting the sampled games); report the **larger** SE and its t statistic with `df = G-1`. Also run a date-cluster bootstrap (`B=1000`) for a 95% interval and p; BH q-values are computed globally across all **363 ledger rows** (318 ticket rows + 45 single-leg calibration rows).
- **Compute:** all ticket Monte Carlo and bootstraps ran on Agent37 via `research/agent37_fleet/agent37_runner.py run-batch`, satisfying CoS-108. Batch id `c54f074dc4ce40c7a67cb191c898e61e` (`v4i7exuro1`), 17.15 s job / 34.0 s wall, 8 GB RAM; local execution was used only for a small smoke test.

## Results

### 1. Single-leg calibration — the tight-quote mid is already fair

The premise fails at the leg level before any ticket compounding. Tight-quote legs at the ask lose 1.57–1.64% OOS; the exact mid is flat-to-slightly-negative (-0.17% to -0.33%); maker fee stress is -0.35% to -0.51%; and any AS haircut makes it -1.81% to -2.95%. The all-width mid looks like +0.26% holdout, but that is the wide-quote spread mirage.

| Width | Split | Pricing | n legs | Hit% | Cost | ROI% | t (larger) | q BH |
|---|---|---|---|---|---|---|---|---|
| all | test | ask_taker | 30,301 | 88.42% | 0.910 | -2.85% | -7.75 | 4.706e-08 |
| all | test | mid | 30,301 | 88.42% | 0.885 | +0.01% | 0.04 | 0.9916 |
| all | test | mid_maker | 30,301 | 88.42% | 0.887 | -0.19% | -0.56 | 0.8589 |
| all | test | mid_maker_AS | 30,301 | 88.42% | 0.887 | -1.71% | -5.13 | 0.0001514 |
| all | test | mid_exec_maker_AS | 30,301 | 88.42% | 0.884 | -1.38% | -4.10 | 0.001982 |
| all | holdout | ask_taker | 16,792 | 89.34% | 0.909 | -1.71% | -4.09 | 0.005151 |
| all | holdout | mid | 16,792 | 89.34% | 0.891 | +0.26% | 0.58 | 0.8411 |
| all | holdout | mid_maker | 16,792 | 89.34% | 0.893 | +0.07% | 0.15 | 0.9638 |
| all | holdout | mid_maker_AS | 16,792 | 89.34% | 0.893 | -1.46% | -3.32 | 0.02086 |
| all | holdout | mid_exec_maker_AS | 16,792 | 89.34% | 0.890 | -1.14% | -2.59 | 0.07943 |
| w1 | test | ask_taker | 11,953 | 89.03% | 0.905 | -1.57% | -3.04 | 0.01724 |
| w1 | test | mid | 11,953 | 89.03% | 0.893 | -0.31% | -0.60 | 0.8352 |
| w1 | test | mid_maker | 11,953 | 89.03% | 0.895 | -0.50% | -0.95 | 0.657 |
| w1 | test | mid_maker_AS | 11,953 | 89.03% | 0.895 | -2.94% | -5.79 | 1.541e-06 |
| w1 | test | mid_exec_maker_AS | 11,953 | 89.03% | 0.890 | -2.40% | -4.70 | 0.0001453 |
| w1 | holdout | ask_taker | 6,754 | 89.18% | 0.906 | -1.57% | -2.50 | 0.09375 |
| w1 | holdout | mid | 6,754 | 89.18% | 0.895 | -0.33% | -0.51 | 0.8801 |
| w1 | holdout | mid_maker | 6,754 | 89.18% | 0.896 | -0.51% | -0.80 | 0.7505 |
| w1 | holdout | mid_maker_AS | 6,754 | 89.18% | 0.896 | -2.95% | -4.74 | 0.001484 |
| w1 | holdout | mid_exec_maker_AS | 6,754 | 89.18% | 0.891 | -2.41% | -3.86 | 0.007309 |
| w2 | test | ask_taker | 19,327 | 89.23% | 0.907 | -1.62% | -3.91 | 0.003052 |
| w2 | test | mid | 19,327 | 89.23% | 0.894 | -0.17% | -0.41 | 0.894 |
| w2 | test | mid_maker | 19,327 | 89.23% | 0.895 | -0.36% | -0.85 | 0.711 |
| w2 | test | mid_maker_AS | 19,327 | 89.23% | 0.895 | -2.21% | -5.36 | 8.419e-05 |
| w2 | test | mid_exec_maker_AS | 19,327 | 89.23% | 0.892 | -1.88% | -4.55 | 0.0006126 |
| w2 | holdout | ask_taker | 12,165 | 89.31% | 0.908 | -1.64% | -3.42 | 0.01716 |
| w2 | holdout | mid | 12,165 | 89.31% | 0.895 | -0.17% | -0.34 | 0.9093 |
| w2 | holdout | mid_maker | 12,165 | 89.31% | 0.896 | -0.35% | -0.72 | 0.7905 |
| w2 | holdout | mid_maker_AS | 12,165 | 89.31% | 0.896 | -2.11% | -4.36 | 0.003052 |
| w2 | holdout | mid_exec_maker_AS | 12,165 | 89.31% | 0.894 | -1.81% | -3.75 | 0.0093 |

### 2. Tight-width random tickets — OOS results

Table 2 shows the six main price variants; `mid_maker_AS` and `mid_exec_maker_AS` apply the mandated per-leg negative AS haircut. `t` uses the larger of date-cluster and anchor-game-cluster SE; `q` is Benjamini-Hochberg global across all 363 ledger rows.

| Width | k | Pricing | n test | n holdout | Test ROI% | Test t | Test q | Holdout ROI% | Holdout t | Holdout q |
|---|---|---|---|---|---|---|---|---|---|---|
| w1 | 3 | ask_taker | 102,000 | 46,000 | -4.21% | -2.25 | 0.1201 | -4.73% | -2.13 | 0.1595 |
| w1 | 3 | mid | 102,000 | 46,000 | -0.68% | -0.35 | 0.9093 | -1.27% | -0.55 | 0.8679 |
| w1 | 3 | mid_maker | 102,000 | 46,000 | -1.18% | -0.61 | 0.832 | -1.76% | -0.77 | 0.7667 |
| w1 | 3 | mid_maker_AS | 102,000 | 46,000 | -8.30% | -4.63 | 0.0006126 | -8.81% | -4.14 | 0.00499 |
| w1 | 3 | mid_exec_maker | 102,000 | 46,000 | +0.48% | 0.25 | 0.9299 | -0.11% | -0.05 | 0.9916 |
| w1 | 3 | mid_exec_maker_AS | 102,000 | 46,000 | -6.75% | -3.71 | 0.00545 | -7.28% | -3.37 | 0.01982 |
| w1 | 5 | ask_taker | 94,000 | 46,000 | -5.62% | -2.02 | 0.1676 | -7.29% | -1.94 | 0.2142 |
| w1 | 5 | mid | 94,000 | 46,000 | -0.08% | -0.03 | 0.9916 | -1.91% | -0.48 | 0.8819 |
| w1 | 5 | mid_maker | 94,000 | 46,000 | -0.84% | -0.29 | 0.9173 | -2.64% | -0.67 | 0.8121 |
| w1 | 5 | mid_maker_AS | 94,000 | 46,000 | -12.45% | -4.83 | 0.0004655 | -14.01% | -4.02 | 0.005695 |
| w1 | 5 | mid_exec_maker | 94,000 | 46,000 | +1.97% | 0.66 | 0.8121 | +0.11% | 0.03 | 0.9916 |
| w1 | 5 | mid_exec_maker_AS | 94,000 | 46,000 | -9.97% | -3.77 | 0.005171 | -11.59% | -3.23 | 0.02455 |
| w1 | 8 | ask_taker | 78,000 | 46,000 | -9.70% | -2.23 | 0.1274 | -12.31% | -2.13 | 0.1595 |
| w1 | 8 | mid | 78,000 | 46,000 | -1.68% | -0.36 | 0.9093 | -4.62% | -0.74 | 0.785 |
| w1 | 8 | mid_maker | 78,000 | 46,000 | -2.71% | -0.58 | 0.8411 | -5.60% | -0.90 | 0.6848 |
| w1 | 8 | mid_maker_AS | 78,000 | 46,000 | -20.31% | -5.30 | 0.0001902 | -22.61% | -4.43 | 0.002911 |
| w1 | 8 | mid_exec_maker | 78,000 | 46,000 | +1.75% | 0.36 | 0.9093 | -1.29% | -0.20 | 0.9547 |
| w1 | 8 | mid_exec_maker_AS | 78,000 | 46,000 | -16.65% | -4.15 | 0.002696 | -19.08% | -3.58 | 0.01319 |
| w2 | 3 | ask_taker | 102,000 | 46,000 | -4.99% | -2.63 | 0.06014 | -3.91% | -2.43 | 0.1049 |
| w2 | 3 | mid | 102,000 | 46,000 | -0.90% | -0.45 | 0.8876 | +0.31% | 0.18 | 0.9605 |
| w2 | 3 | mid_maker | 102,000 | 46,000 | -1.40% | -0.71 | 0.7917 | -0.19% | -0.12 | 0.9674 |
| w2 | 3 | mid_maker_AS | 102,000 | 46,000 | -6.81% | -3.60 | 0.006834 | -5.35% | -3.44 | 0.01716 |
| w2 | 3 | mid_exec_maker | 102,000 | 46,000 | -0.38% | -0.19 | 0.9578 | +0.72% | 0.43 | 0.894 |
| w2 | 3 | mid_exec_maker_AS | 102,000 | 46,000 | -5.85% | -3.08 | 0.02332 | -4.49% | -2.85 | 0.04998 |
| w2 | 5 | ask_taker | 94,000 | 46,000 | -6.75% | -2.31 | 0.1082 | -7.68% | -2.73 | 0.06286 |
| w2 | 5 | mid | 94,000 | 46,000 | -0.21% | -0.07 | 0.9916 | -1.14% | -0.38 | 0.9078 |
| w2 | 5 | mid_maker | 94,000 | 46,000 | -0.96% | -0.31 | 0.9114 | -1.88% | -0.63 | 0.8269 |
| w2 | 5 | mid_maker_AS | 94,000 | 46,000 | -9.68% | -3.39 | 0.01178 | -10.17% | -3.74 | 0.009624 |
| w2 | 5 | mid_exec_maker | 94,000 | 46,000 | +0.69% | 0.22 | 0.9485 | -0.37% | -0.12 | 0.9674 |
| w2 | 5 | mid_exec_maker_AS | 94,000 | 46,000 | -8.19% | -2.83 | 0.03884 | -8.81% | -3.19 | 0.02656 |
| w2 | 8 | ask_taker | 78,000 | 46,000 | -9.89% | -2.08 | 0.1595 | -11.04% | -2.55 | 0.08661 |
| w2 | 8 | mid | 78,000 | 46,000 | -0.01% | -0.00 | 0.9991 | -1.36% | -0.29 | 0.9173 |
| w2 | 8 | mid_maker | 78,000 | 46,000 | -1.05% | -0.20 | 0.9547 | -2.37% | -0.50 | 0.8801 |
| w2 | 8 | mid_maker_AS | 78,000 | 46,000 | -14.22% | -3.11 | 0.0237 | -15.29% | -3.74 | 0.009624 |
| w2 | 8 | mid_exec_maker | 78,000 | 46,000 | +1.44% | 0.27 | 0.9199 | +0.07% | 0.01 | 0.9949 |
| w2 | 8 | mid_exec_maker_AS | 78,000 | 46,000 | -12.08% | -2.59 | 0.06903 | -13.20% | -3.15 | 0.02822 |

**Reading Table 2:** ask-taker tickets lose 3.9–12.3% OOS (k=8 worst; holdout w1 k=8 -12.31%, t -2.13, q 0.16; test w1 k=8 -9.70%, t -2.23, q 0.13). Mid and mid+fee never produce a positive significant cell: the only positive OOS main rows are w2 k=3 mid holdout +0.31% (t 0.18), w1 k=5 mid_exec_maker holdout +0.11% (t 0.03), w2 k=3 mid_exec_maker holdout +0.72% (t 0.43), w2 k=8 mid_exec_maker holdout +0.07% (t 0.01), and a few test `mid_exec_maker` cells (+0.48% to +1.97%, t<=0.66); all have q>=0.81 and none is BH-significant. AS is uniformly devastating: every AS row is negative, e.g., w2 k=8 `mid_maker_AS` holdout **-15.29%** (t -3.74, q 0.010), w1 k=8 holdout **-22.61%** (t -4.43, q 0.0029), w1 k=8 test **-20.31%** (t -5.30, q 0.0002).

### 3. Fee-rounding and uniform-AS sensitivities (w1/w2 random, test+holdout)

| Width | k | Pricing | Test ROI% | Test t | Test q | Holdout ROI% | Holdout t | Holdout q |
|---|---|---|---|---|---|---|---|---|
| w1 | 3 | ask_taker_ceil | -4.97% | -2.68 | 0.05365 | -5.50% | -2.49 | 0.09375 |
| w1 | 3 | mid_maker_ceil | -2.06% | -1.08 | 0.6095 | -2.63% | -1.16 | 0.5755 |
| w1 | 3 | mid_maker_AS_lo081 | -3.85% | -2.05 | 0.1596 | -4.41% | -1.98 | 0.2043 |
| w1 | 3 | mid_maker_AS_hi219 | -8.30% | -4.63 | 0.0006126 | -8.81% | -4.14 | 0.00499 |
| w1 | 5 | ask_taker_ceil | -6.10% | -2.21 | 0.1274 | -7.78% | -2.08 | 0.1681 |
| w1 | 5 | mid_maker_ceil | -1.84% | -0.64 | 0.8226 | -3.61% | -0.92 | 0.6795 |
| w1 | 5 | mid_maker_AS_lo081 | -5.27% | -1.89 | 0.2142 | -6.98% | -1.85 | 0.2463 |
| w1 | 5 | mid_maker_AS_hi219 | -12.45% | -4.83 | 0.0004655 | -14.01% | -4.02 | 0.005695 |
| w1 | 8 | ask_taker_ceil | -10.38% | -2.41 | 0.09454 | -12.92% | -2.25 | 0.1341 |
| w1 | 8 | mid_maker_ceil | -4.13% | -0.90 | 0.6848 | -6.93% | -1.13 | 0.5842 |
| w1 | 8 | mid_maker_AS_lo081 | -9.58% | -2.20 | 0.1317 | -12.24% | -2.12 | 0.1596 |
| w1 | 8 | mid_maker_AS_hi219 | -20.31% | -5.30 | 0.0001902 | -22.61% | -4.43 | 0.002911 |
| w2 | 3 | ask_taker_ceil | -5.76% | -3.06 | 0.0237 | -4.70% | -2.95 | 0.04155 |
| w2 | 3 | mid_maker_ceil | -2.28% | -1.16 | 0.5709 | -1.08% | -0.66 | 0.8121 |
| w2 | 3 | mid_maker_AS_lo081 | -4.07% | -2.11 | 0.147 | -2.88% | -1.79 | 0.2672 |
| w2 | 3 | mid_maker_AS_hi219 | -8.49% | -4.63 | 0.0006126 | -7.36% | -4.78 | 0.001484 |
| w2 | 5 | ask_taker_ceil | -7.23% | -2.49 | 0.07943 | -8.17% | -2.92 | 0.04331 |
| w2 | 5 | mid_maker_ceil | -1.96% | -0.64 | 0.8226 | -2.85% | -0.97 | 0.6572 |
| w2 | 5 | mid_maker_AS_lo081 | -5.38% | -1.81 | 0.2422 | -6.25% | -2.20 | 0.1459 |
| w2 | 5 | mid_maker_AS_hi219 | -12.55% | -4.58 | 0.0007411 | -13.33% | -5.07 | 0.0008535 |
| w2 | 8 | ask_taker_ceil | -10.52% | -2.23 | 0.1274 | -11.63% | -2.70 | 0.06613 |
| w2 | 8 | mid_maker_ceil | -2.48% | -0.48 | 0.8801 | -3.74% | -0.80 | 0.7505 |
| w2 | 8 | mid_maker_AS_lo081 | -8.03% | -1.65 | 0.3058 | -9.24% | -2.10 | 0.1633 |
| w2 | 8 | mid_maker_AS_hi219 | -18.93% | -4.42 | 0.001461 | -19.96% | -5.15 | 0.0007411 |

Cent-ceil fees add roughly another 0.5–0.8pp of loss. Even if every tight leg receives only the **low** 0.81pp AS haircut (instead of the 2.19pp used on <=1c legs), holdout ROI is still **-2.89% to -12.24%** (test -3.85% to -9.58%; w1 k=3/5/8 holdout -4.41%/-6.98%/-12.24%). The high 2.19pp uniform sensitivity is worse (-7.36% to -22.61% holdout). Note w1 `mid_maker_AS_hi219` is identical to the main w1 `mid_maker_AS` by construction because all w1 legs are <=1c wide.

### 4. Safest-first deterministic tickets (OOS)

These one-ticket-per-date rules have tiny sample sizes (23 holdout dates, 51–115 train/test dates), so they are shown for completeness and are very noisy. No width/k/pricing cell gives a positive significant OOS result; w1 k=3 holdout mid/exec are +3.1%/+4.4% on n=23 (t 0.36/0.51), while w2 k=8 test is -37.2% to -44.6% (t -2.9 to -3.9).

| Width | k | Pricing | n test | n holdout | Test ROI% | Test t | Test q | Holdout ROI% | Holdout t | Holdout q |
|---|---|---|---|---|---|---|---|---|---|---|
| w1 | 3 | ask_taker | 51 | 23 | -4.66% | -0.75 | 0.7744 | +0.47% | 0.06 | 0.9916 |
| w1 | 3 | mid | 51 | 23 | -2.16% | -0.34 | 0.9093 | +3.10% | 0.36 | 0.9093 |
| w1 | 3 | mid_maker | 51 | 23 | -2.43% | -0.38 | 0.9078 | +2.81% | 0.33 | 0.9093 |
| w1 | 3 | mid_maker_AS | 51 | 23 | -9.06% | -1.52 | 0.3653 | -4.17% | -0.53 | 0.8795 |
| w1 | 3 | mid_exec_maker | 51 | 23 | -0.88% | -0.14 | 0.9674 | +4.44% | 0.51 | 0.8801 |
| w1 | 3 | mid_exec_maker_AS | 51 | 23 | -7.62% | -1.26 | 0.5133 | -2.66% | -0.33 | 0.9093 |
| w1 | 5 | ask_taker | 47 | 23 | -7.41% | -0.88 | 0.6914 | -5.57% | -0.47 | 0.8821 |
| w1 | 5 | mid | 47 | 23 | -3.39% | -0.39 | 0.9067 | -1.49% | -0.12 | 0.9674 |
| w1 | 5 | mid_maker | 47 | 23 | -3.82% | -0.44 | 0.8919 | -1.92% | -0.15 | 0.9638 |
| w1 | 5 | mid_maker_AS | 47 | 23 | -14.47% | -1.85 | 0.225 | -12.78% | -1.16 | 0.5755 |
| w1 | 5 | mid_exec_maker | 47 | 23 | -1.26% | -0.14 | 0.9674 | +0.69% | 0.05 | 0.9916 |
| w1 | 5 | mid_exec_maker_AS | 47 | 23 | -12.20% | -1.52 | 0.3653 | -10.46% | -0.92 | 0.6795 |
| w1 | 8 | ask_taker | 39 | 23 | -11.37% | -0.95 | 0.6639 | -21.90% | -1.37 | 0.4526 |
| w1 | 8 | mid | 39 | 23 | -5.27% | -0.41 | 0.894 | -16.54% | -0.97 | 0.6572 |
| w1 | 8 | mid_maker | 39 | 23 | -5.90% | -0.46 | 0.8821 | -17.09% | -1.01 | 0.6488 |
| w1 | 8 | mid_maker_AS | 39 | 23 | -22.03% | -2.09 | 0.1595 | -31.30% | -2.23 | 0.1385 |
| w1 | 8 | mid_exec_maker | 39 | 23 | -1.85% | -0.14 | 0.9674 | -13.52% | -0.77 | 0.7667 |
| w1 | 8 | mid_exec_maker_AS | 39 | 23 | -18.68% | -1.70 | 0.2895 | -28.34% | -1.94 | 0.2142 |
| w2 | 3 | ask_taker | 51 | 23 | -16.08% | -2.20 | 0.1274 | -14.64% | -1.35 | 0.4613 |
| w2 | 3 | mid | 51 | 23 | -13.12% | -1.74 | 0.2685 | -11.62% | -1.04 | 0.6299 |
| w2 | 3 | mid_maker | 51 | 23 | -13.37% | -1.77 | 0.2552 | -11.87% | -1.06 | 0.621 |
| w2 | 3 | mid_maker_AS | 51 | 23 | -17.25% | -2.39 | 0.09375 | -15.75% | -1.47 | 0.4062 |
| w2 | 3 | mid_exec_maker | 51 | 23 | -12.76% | -1.68 | 0.29 | -11.27% | -1.00 | 0.6488 |
| w2 | 3 | mid_exec_maker_AS | 51 | 23 | -16.67% | -2.30 | 0.1086 | -15.18% | -1.41 | 0.4422 |
| w2 | 5 | ask_taker | 47 | 23 | -21.22% | -2.32 | 0.1075 | -11.50% | -0.92 | 0.6795 |
| w2 | 5 | mid | 47 | 23 | -16.53% | -1.70 | 0.2826 | -6.46% | -0.49 | 0.8801 |
| w2 | 5 | mid_maker | 47 | 23 | -16.91% | -1.75 | 0.266 | -6.88% | -0.52 | 0.8795 |
| w2 | 5 | mid_maker_AS | 47 | 23 | -22.81% | -2.54 | 0.07208 | -14.04% | -1.16 | 0.5755 |
| w2 | 5 | mid_exec_maker | 47 | 23 | -16.00% | -1.64 | 0.3058 | -5.65% | -0.42 | 0.894 |
| w2 | 5 | mid_exec_maker_AS | 47 | 23 | -21.98% | -2.42 | 0.09121 | -12.92% | -1.05 | 0.621 |
| w2 | 8 | ask_taker | 39 | 23 | -43.28% | -3.72 | 0.006148 | -10.30% | -0.67 | 0.8121 |
| w2 | 8 | mid | 39 | 23 | -37.74% | -2.95 | 0.03184 | -2.20% | -0.13 | 0.9674 |
| w2 | 8 | mid_maker | 39 | 23 | -38.16% | -3.01 | 0.02822 | -2.84% | -0.17 | 0.9617 |
| w2 | 8 | mid_maker_AS | 39 | 23 | -44.60% | -3.92 | 0.004479 | -14.60% | -1.00 | 0.6488 |
| w2 | 8 | mid_exec_maker | 39 | 23 | -37.24% | -2.89 | 0.0363 | -0.75% | -0.04 | 0.9916 |
| w2 | 8 | mid_exec_maker_AS | 39 | 23 | -43.80% | -3.80 | 0.00545 | -12.77% | -0.86 | 0.7139 |

### 5. All-width random tickets — the spread mirage

For comparison only: all 85–95c quotes, including wide quotes. Ask-taker is strongly negative. Mid looks positive in holdout for larger k, but all those cells use wide-quote mid prices (not negotiable at mid), have t<1.8, and are not BH-significant. This is exactly the mirage the tight-quote restriction was meant to remove.

| k | Pricing | n test | n holdout | Test ROI% | Test t | Test q | Holdout ROI% | Holdout t | Holdout q |
|---|---|---|---|---|---|---|---|---|---|
| 3 | ask_taker | 104,000 | 46,000 | -9.29% | -5.77 | 4.23e-05 | -3.98% | -3.08 | 0.03184 |
| 3 | mid | 104,000 | 46,000 | -1.85% | -1.04 | 0.621 | +2.69% | 1.78 | 0.2688 |
| 3 | mid_maker | 104,000 | 46,000 | -2.38% | -1.35 | 0.4526 | +2.16% | 1.43 | 0.4323 |
| 5 | ask_taker | 94,000 | 46,000 | -12.97% | -5.73 | 5.411e-05 | -7.08% | -3.59 | 0.01319 |
| 5 | mid | 94,000 | 46,000 | -0.75% | -0.29 | 0.9173 | +3.57% | 1.50 | 0.3978 |
| 5 | mid_maker | 94,000 | 46,000 | -1.54% | -0.60 | 0.8352 | +2.76% | 1.17 | 0.5755 |
| 8 | ask_taker | 78,000 | 46,000 | -19.61% | -6.49 | 1.458e-05 | -10.50% | -3.25 | 0.02379 |
| 8 | mid | 78,000 | 46,000 | +1.27% | 0.31 | 0.9114 | +6.14% | 1.51 | 0.3916 |
| 8 | mid_maker | 78,000 | 46,000 | +0.15% | 0.04 | 0.9916 | +5.02% | 1.25 | 0.5352 |

### 6. Train-selected forward-paper candidates (selection on train only)

For each target pricing, the best train row was selected by mean ROI (among w1/w2 ticket rows) and evaluated once on test and holdout. Every target is negative out-of-sample; the best OOS result is `mid` w2 random k=8 at -0.01% test and -1.36% holdout, and it is not positive. No rule qualifies for forward paper nomination.

| Target pricing | Selected on train | n train | Train ROI% (t) | Test ROI% (t); q | Holdout ROI% (t); q |
|---|---|---|---|---|---|
| ask_taker | w2 / random / k=8 | 100,000 | +1.61% (0.12) | -9.89% (-2.08); q=0.1595 | -11.04% (-2.55); q=0.08661 |
| mid | w2 / random / k=8 | 100,000 | +11.36% (0.79) | -0.01% (-0.00); q=0.9991 | -1.36% (-0.29); q=0.9173 |
| mid_maker | w2 / random / k=8 | 100,000 | +10.23% (0.72) | -1.05% (-0.20); q=0.9547 | -2.37% (-0.50); q=0.8801 |
| mid_maker_AS | w1 / safest / k=3 | 112 | -3.09% (-0.71) | -9.06% (-1.52); q=0.3653 | -4.17% (-0.53); q=0.8795 |

### 7. Maker fill simulator on `shadow_sim.parquet` (10 dates; proxy, below 15-date gate)

The simulator was run via the reusable FBQ-400 `maker_fill_simulator.py` (copy at `research/freebuff_runs/xres042_work/inputs/maker_fill_simulator.py`; the fbq404_work original is offloaded). Bands use `[lo, hi)` in ask, passing `L_bid`, `L_1c` (capped passive bid+1c = min(bid+1c, ask-1c)), and `L_1c_raw` (uncapped bid+1c; diagnostic only, not a passive order). `AS vs all` is `E[hit|fill] - E[hit]` in percentage points. Fill rule (strict): a passive limit at L fills before tip iff the minimum side ask over snapshots strictly after entry and up to tip is <= L, applied at `L_bid` (= bid) and at `L_1c`. The 80–95c and ALL rows reproduce prior XRES-042 values (n=2,355, fill 10.40%, AS -0.24pp; bid1c AS +0.09pp; ALL bid fill 12.61%, y_fill .5270, AS +2.13pp), confirming the simulator/band plumbing is correct.

| Band | Variant | n | Fill% | y_all | y_fill | AS vs all (pp) | y(ask crossed bid) | y(no cross) | cross diff (pp) |
|---|---|---|---|---|---|---|---|---|---|
| ALL | bid | 9,989 | 12.61% | 0.5057 | 0.5270 | +2.13 | 0.5270 | 0.5026 | +2.44 |
| ALL | bid1c_passive | 9,989 | 25.11% | 0.5057 | 0.5104 | +0.47 | 0.5270 | 0.5026 | +2.44 |
| ALL | bid1c_raw | 9,989 | 66.93% | 0.5057 | 0.5024 | -0.33 | 0.5270 | 0.5026 | +2.44 |
| ALL | mid_exec | 9,989 | 26.16% | 0.5057 | 0.5086 | +0.30 | 0.5270 | 0.5026 | +2.44 |
| 35-65 | bid | 1,714 | 20.42% | 0.4784 | 0.4771 | -0.13 | 0.4771 | 0.4787 | -0.16 |
| 35-65 | bid1c_passive | 1,714 | 30.22% | 0.4784 | 0.4691 | -0.93 | 0.4771 | 0.4787 | -0.16 |
| 35-65 | bid1c_raw | 1,714 | 86.46% | 0.4784 | 0.4784 | -0.00 | 0.4771 | 0.4787 | -0.16 |
| 35-65 | mid_exec | 1,714 | 30.51% | 0.4784 | 0.4665 | -1.19 | 0.4771 | 0.4787 | -0.16 |
| 65-80 | bid | 1,474 | 17.98% | 0.7341 | 0.7245 | -0.95 | 0.7245 | 0.7361 | -1.16 |
| 65-80 | bid1c_passive | 1,474 | 28.22% | 0.7341 | 0.7260 | -0.81 | 0.7245 | 0.7361 | -1.16 |
| 65-80 | bid1c_raw | 1,474 | 74.63% | 0.7341 | 0.7300 | -0.41 | 0.7245 | 0.7361 | -1.16 |
| 65-80 | mid_exec | 1,474 | 29.10% | 0.7341 | 0.7226 | -1.14 | 0.7245 | 0.7361 | -1.16 |
| 80-95 | bid | 2,355 | 10.40% | 0.8718 | 0.8694 | -0.24 | 0.8694 | 0.8720 | -0.27 |
| 80-95 | bid1c_passive | 2,355 | 25.35% | 0.8718 | 0.8727 | +0.09 | 0.8694 | 0.8720 | -0.27 |
| 80-95 | bid1c_raw | 2,355 | 60.59% | 0.8718 | 0.8753 | +0.35 | 0.8694 | 0.8720 | -0.27 |
| 80-95 | mid_exec | 2,355 | 26.84% | 0.8718 | 0.8718 | +0.01 | 0.8694 | 0.8720 | -0.27 |
| 85-95 | bid | 1,802 | 9.82% | 0.8923 | 0.8870 | -0.53 | 0.8870 | 0.8929 | -0.59 |
| 85-95 | bid1c_passive | 1,802 | 24.81% | 0.8923 | 0.8881 | -0.42 | 0.8870 | 0.8929 | -0.59 |
| 85-95 | bid1c_raw | 1,802 | 58.44% | 0.8923 | 0.8936 | +0.13 | 0.8870 | 0.8929 | -0.59 |
| 85-95 | mid_exec | 1,802 | 26.42% | 0.8923 | 0.8866 | -0.58 | 0.8870 | 0.8929 | -0.59 |
| 85-95_spr_le2c | bid | 1,399 | 12.15% | 0.8978 | 0.9059 | +0.81 | 0.9059 | 0.8967 | +0.92 |
| 85-95_spr_le2c | bid1c_passive | 1,399 | 27.66% | 0.8978 | 0.9018 | +0.40 | 0.9059 | 0.8967 | +0.92 |
| 85-95_spr_le2c | bid1c_raw | 1,399 | 70.98% | 0.8978 | 0.8993 | +0.15 | 0.9059 | 0.8967 | +0.92 |
| 85-95_spr_le2c | mid_exec | 1,399 | 27.66% | 0.8978 | 0.9018 | +0.40 | 0.9059 | 0.8967 | +0.92 |

Observed shadow AS values within the mandated range are negative for the low-band cells (35-65 bid1c_passive -0.93pp; 65-80 bid -0.95pp); the tight-2c subset is positive (+0.81pp at bid) and ALL is +2.13pp at bid. The prompt-mandated CoS-064 stress range (-0.81pp to -2.19pp per leg) was applied to every maker ticket cell anyway as a conservative negative haircut (delta = 2.19pp for legs with width<=1c, else 0.81pp; uniform-endpoint sensitivities in §3 bound this mapping choice), i.e., the -0.81pp to -2.19pp adverse-selection magnitudes are priced in. The 10-date sample fails the 15-date formal gate, so these are proxy inputs only. Joint all-leg fill probability:

| Band / variant | per-leg fill% | k=3 all-fill | k=5 all-fill | k=8 all-fill |
|---|---|---|---|---|
| 85-95 / bid | 9.82% | 0.095% | 0.00091% | 8.665e-07% |
| 85-95 / bid1c_passive | 24.81% | 1.526% | 0.094% | 0.00143% |
| 85-95 / mid_exec | 26.42% | 1.843% | 0.129% | 0.00237% |
| 85-95_spr_le2c / bid | 12.15% | 0.179% | 0.00265% | 4.754e-06% |
| 85-95_spr_le2c / bid1c_passive | 27.66% | 2.117% | 0.162% | 0.00343% |
| 85-95_spr_le2c / mid_exec | 27.66% | 2.117% | 0.162% | 0.00343% |
| 80-95 / bid | 10.40% | 0.113% | 0.00122% | 1.372e-06% |
| 80-95 / bid1c_passive | 25.35% | 1.629% | 0.105% | 0.00171% |

Even ignoring the tiny all-leg fill probabilities, the tight-width ticket returns before fills are already flat-to-negative at mid; with fills, maker fee, and AS they are firmly negative. This is the second independent reason for KILL.

## Interpretation and limitations

- **The hypothesis is answered in the negative at the best case.** Tight quotes are the efficiently priced quotes; restricting to <=1c/<=2c does not create a mid edge, it removes the wide-quote illusion. At the exact mid, 1c-wide legs are not even postable (half-cent tick); at the executable cent-tick floor mid, the book is bid for 1c legs and mid for 2c legs, and passive fills on all legs are tiny and selected.
- **Distribution shift:** train has no NBA/NHL/prop rows; holdout is mostly Dec 2026 NBA/NCAAB props. Train-selected rules were still evaluated OOS and fail, but this limits statistical power to separate `k`/width effects within the holdout. The uniform-AS and single-leg evidence point in the same direction across both OOS windows.
- **Overlapping tickets:** 2,000 random draws per date reuse legs and games; they are not independent draws. Cluster SEs use date and anchor game, bootstrap resamples dates, and the reported SE is the larger of the two. t-statistics and BH q-values should be read with that conservative correction, not as 2,000 independent observations per date.
- **Maker evidence is proxy-only:** only 10 shadow dates (<15-date gate); the actual-leg snapshot panel covers only part of the holdout and its post-quote path is too sparse to estimate fills (14,201 holdout legs have >=1 strictly post-quote snapshot, but the median is 1 per leg and only 410 legs have >=2). `bid1c_raw` is uncapped and not a valid passive order. No cancel-rule or order-queue model is applied, so maker results are if anything optimistic.
- **Fee/model assumptions:** ticket-level continuous fees are used exactly as specified; cent-ceil and uniform AS sensitivity are extra stress. No rebates, partial fills, or alternate parlay fee conventions are credited. A different fee schedule cannot plausibly recover a 2–20pp AS deficit.
- **Data hygiene:** 16 duplicate tickers are wide yes/no pairs; within all three width filters there are no duplicate ticker+side rows. One leg per game is enforced; outcome_hit is binary with no pushes. All dates are <=2026-12-26; no results on or after 2026-12-27 were read, no live orders/RFQs/network calls were made, no tracked files were modified, and no synthetic-ask (fs_parlay_legs.parquet translated_main_fair) pricing was used.

## Reproduction and artifacts

- Report: `/workspace/master-betting/research/freebuff_runs/fbqx866_tight_quote_leg_parlays_report.md`
- Work dir: `/workspace/master-betting/research/freebuff_runs/fbqx866_work/`
- Script: `fbqx866_sim_agent37.py` (SHA256 `83948146ed0975dcc6a444b97819cb0029eff0416335458972e60483e8c10377`)
- Results JSON: `fbqx866_results.json` (SHA256 `724262872cab7efc981b05f135cbec5d63e8037d44702bc667083b1aea215feb`)
- Ledger CSV: `fbqx866_ledger.csv` (SHA256 `756b268297896b38bf2067b60b3a4a96b3c30ebe3dec1119e9e76598aa6c25dd`)
- Inputs: `inputs/legs.parquet` (SHA `bdecc0fca9696e3f8d54e7506289a38d3a86c2356417112cac6685f1f4909502`), `inputs/shadow_sim.parquet` (SHA `873b10c8b81953ca09c14b8587937848253131b827073b734deea1714d95fcc5`), `inputs/maker_fill_simulator.py` (SHA `de0df475a25fa34f5630125f6d3cafa1759e0fc13c3bf6f1a1c9155f998fe437`)
- Snapshot-replay coverage diagnostic (Dec holdout legs vs `kalshi_pregame_snapshots.parquet`): `fbqx866_snapshot_replay_holdout.parquet` (SHA `78f9c61cfea936640602eb537e11554141866625a56764ef2f424b6a67da544b`); documents post-quote snapshot sparsity only, not used for fill/AS estimates.
- Agent37 batch: `c54f074dc4ce40c7a67cb191c898e61e`; instance `v4i7exuro1`; output in `agent37_out/000/output/` and copied to the work-dir root; smoke run in `local_smoke_out/`. `fbqx866_sim_agent37.py` was run with `--memory 8`, `--timeout 3600`, pip packages numpy/pandas/scipy/pyarrow.

## Variant ledger (all configs counted)

| dimension | values | rows |
|---|---|---|
| variant_type | ticket / single_leg | 318 / 45 |
| width | all / w1 / w2 | 69 / 147 / 147 |
| construction | random / safest | 183 / 135 |
| k (ticket) | 3 / 5 / 8 | 106 each |
| split | train / test / holdout | 105 / 129 / 129 |
| pricing | ask_taker, mid, mid_maker, mid_maker_AS, mid_exec_maker, mid_exec_maker_AS, ask_taker_ceil, mid_maker_ceil, mid_maker_AS_lo081, mid_maker_AS_hi219 | 63, 63, 63, 45, 36, 45, 12, 12, 12, 12 |

Total: 363 rows (all variants counted).

## Appendix — complete variant ledger (363 rows)

`ROI% = mean(payoff/cost - 1)`; `Hit%` is ticket win rate (or leg hit rate for `single_leg`); `Cost` is mean cost per ticket in dollars; `t` uses the larger of date-cluster and anchor-game-cluster SE (`cluster` column); `p` is the two-sided t p-value with that cluster count's `df`; `q` is BH global over all rows. `ask_taker_ceil`, `mid_maker_ceil`, `mid_maker_AS_lo081`, and `mid_maker_AS_hi219` are random-only sensitivities computed on test/holdout.

| ID | Type | Width | Constr | k | Pricing | Split | n | Hit% | Cost | ROI% | t | Cluster | p | q BH |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V001 | ticket | all | random | 3 | ask_taker | train | 244,000 | 70.03% | 0.739 | -5.44% | -1.51 | date | 0.1349 | 0.3653 |
| V002 | ticket | all | random | 3 | mid_maker | train | 244,000 | 70.03% | 0.672 | +4.33% | 1.11 | date | 0.2673 | 0.5842 |
| V003 | ticket | all | random | 3 | mid | train | 244,000 | 70.03% | 0.668 | +4.94% | 1.26 | date | 0.209 | 0.5058 |
| V004 | ticket | all | random | 3 | ask_taker | test | 104,000 | 68.00% | 0.749 | -9.29% | -5.77 | date | 4.661e-07 | 4.23e-05 |
| V005 | ticket | all | random | 3 | mid_maker | test | 104,000 | 68.00% | 0.699 | -2.38% | -1.35 | date | 0.1832 | 0.4526 |
| V006 | ticket | all | random | 3 | mid | test | 104,000 | 68.00% | 0.695 | -1.85% | -1.04 | date | 0.301 | 0.621 |
| V007 | ticket | all | random | 3 | ask_taker | holdout | 46,000 | 72.01% | 0.751 | -3.98% | -3.08 | date | 0.005438 | 0.03184 |
| V008 | ticket | all | random | 3 | mid_maker | holdout | 46,000 | 72.01% | 0.707 | +2.16% | 1.43 | date | 0.1655 | 0.4323 |
| V009 | ticket | all | random | 3 | mid | holdout | 46,000 | 72.01% | 0.703 | +2.69% | 1.78 | date | 0.0896 | 0.2688 |
| V010 | ticket | all | random | 5 | ask_taker | train | 186,000 | 54.13% | 0.601 | -9.88% | -1.60 | date | 0.1132 | 0.3185 |
| V011 | ticket | all | random | 5 | mid_maker | train | 186,000 | 54.13% | 0.510 | +7.51% | 1.04 | date | 0.2991 | 0.621 |
| V012 | ticket | all | random | 5 | mid | train | 186,000 | 54.13% | 0.506 | +8.45% | 1.16 | date | 0.2472 | 0.5679 |
| V013 | ticket | all | random | 5 | ask_taker | test | 94,000 | 53.84% | 0.618 | -12.97% | -5.73 | date | 7.453e-07 | 5.411e-05 |
| V014 | ticket | all | random | 5 | mid_maker | test | 94,000 | 53.84% | 0.551 | -1.54% | -0.60 | date | 0.5522 | 0.8352 |
| V015 | ticket | all | random | 5 | mid | test | 94,000 | 53.84% | 0.547 | -0.75% | -0.29 | date | 0.7731 | 0.9173 |
| V016 | ticket | all | random | 5 | ask_taker | holdout | 46,000 | 57.40% | 0.618 | -7.08% | -3.59 | date | 0.001642 | 0.01319 |
| V017 | ticket | all | random | 5 | mid_maker | holdout | 46,000 | 57.40% | 0.560 | +2.76% | 1.17 | date | 0.2545 | 0.5755 |
| V018 | ticket | all | random | 5 | mid | holdout | 46,000 | 57.40% | 0.556 | +3.57% | 1.50 | date | 0.149 | 0.3978 |
| V019 | ticket | all | random | 8 | ask_taker | train | 124,000 | 38.00% | 0.440 | -13.01% | -1.20 | date | 0.2366 | 0.5541 |
| V020 | ticket | all | random | 8 | mid_maker | train | 124,000 | 38.00% | 0.334 | +15.11% | 0.99 | date | 0.328 | 0.6488 |
| V021 | ticket | all | random | 8 | mid | train | 124,000 | 38.00% | 0.331 | +16.47% | 1.06 | date | 0.2929 | 0.6182 |
| V022 | ticket | all | random | 8 | ask_taker | test | 78,000 | 37.05% | 0.461 | -19.61% | -6.49 | date | 1.205e-07 | 1.458e-05 |
| V023 | ticket | all | random | 8 | mid_maker | test | 78,000 | 37.05% | 0.378 | +0.15% | 0.04 | date | 0.9697 | 0.9916 |
| V024 | ticket | all | random | 8 | mid | test | 78,000 | 37.05% | 0.374 | +1.27% | 0.31 | date | 0.7586 | 0.9114 |
| V025 | ticket | all | random | 8 | ask_taker | holdout | 46,000 | 41.16% | 0.461 | -10.50% | -3.25 | date | 0.00367 | 0.02379 |
| V026 | ticket | all | random | 8 | mid_maker | holdout | 46,000 | 41.16% | 0.395 | +5.02% | 1.25 | date | 0.2256 | 0.5352 |
| V027 | ticket | all | random | 8 | mid | holdout | 46,000 | 41.16% | 0.391 | +6.14% | 1.51 | date | 0.1456 | 0.3916 |
| V028 | ticket | all | safest | 3 | ask_taker | train | 122 | 80.33% | 0.817 | -1.46% | -0.33 | date | 0.7445 | 0.9093 |
| V029 | ticket | all | safest | 3 | mid_maker | train | 122 | 80.33% | 0.753 | +6.90% | 1.35 | date | 0.1785 | 0.4498 |
| V030 | ticket | all | safest | 3 | mid | train | 122 | 80.33% | 0.750 | +7.37% | 1.44 | date | 0.1532 | 0.406 |
| V031 | ticket | all | safest | 3 | ask_taker | test | 52 | 75.00% | 0.864 | -13.18% | -1.88 | date | 0.0661 | 0.2142 |
| V032 | ticket | all | safest | 3 | mid_maker | test | 52 | 75.00% | 0.816 | -3.08% | -0.31 | date | 0.7593 | 0.9114 |
| V033 | ticket | all | safest | 3 | mid | test | 52 | 75.00% | 0.813 | -2.70% | -0.27 | date | 0.7907 | 0.9199 |
| V034 | ticket | all | safest | 3 | ask_taker | holdout | 23 | 82.61% | 0.866 | -4.60% | -0.49 | date | 0.6268 | 0.8801 |
| V035 | ticket | all | safest | 3 | mid_maker | holdout | 23 | 82.61% | 0.830 | -0.28% | -0.03 | date | 0.9776 | 0.9916 |
| V036 | ticket | all | safest | 3 | mid | holdout | 23 | 82.61% | 0.827 | +0.03% | 0.00 | date | 0.9978 | 0.9991 |
| V037 | ticket | all | safest | 5 | ask_taker | train | 93 | 61.29% | 0.700 | -11.79% | -1.60 | date | 0.1141 | 0.3186 |
| V038 | ticket | all | safest | 5 | mid_maker | train | 93 | 61.29% | 0.607 | +0.88% | 0.10 | date | 0.9209 | 0.9746 |
| V039 | ticket | all | safest | 5 | mid | train | 93 | 61.29% | 0.604 | +1.58% | 0.18 | date | 0.8599 | 0.9605 |
| V040 | ticket | all | safest | 5 | ask_taker | test | 47 | 65.96% | 0.785 | -15.84% | -1.78 | date | 0.08227 | 0.2552 |
| V041 | ticket | all | safest | 5 | mid_maker | test | 47 | 65.96% | 0.708 | +2.85% | 0.20 | date | 0.8442 | 0.9547 |
| V042 | ticket | all | safest | 5 | mid | test | 47 | 65.96% | 0.705 | +3.50% | 0.24 | date | 0.8113 | 0.932 |
| V043 | ticket | all | safest | 5 | ask_taker | holdout | 23 | 69.57% | 0.786 | -11.50% | -0.92 | date | 0.3669 | 0.6795 |
| V044 | ticket | all | safest | 5 | mid_maker | holdout | 23 | 69.57% | 0.730 | -5.20% | -0.39 | date | 0.7011 | 0.9067 |
| V045 | ticket | all | safest | 5 | mid | holdout | 23 | 69.57% | 0.727 | -4.75% | -0.35 | date | 0.7269 | 0.9093 |
| V046 | ticket | all | safest | 8 | ask_taker | train | 62 | 45.16% | 0.547 | -16.53% | -1.37 | date | 0.1757 | 0.4459 |
| V047 | ticket | all | safest | 8 | mid_maker | train | 62 | 45.16% | 0.431 | +3.98% | 0.25 | date | 0.807 | 0.9299 |
| V048 | ticket | all | safest | 8 | mid | train | 62 | 45.16% | 0.427 | +5.02% | 0.31 | date | 0.7608 | 0.9114 |
| V049 | ticket | all | safest | 8 | ask_taker | test | 39 | 41.03% | 0.679 | -39.58% | -3.37 | date | 0.001743 | 0.01346 |
| V050 | ticket | all | safest | 8 | mid_maker | test | 39 | 41.03% | 0.569 | +0.71% | 0.02 | date | 0.9807 | 0.9916 |
| V051 | ticket | all | safest | 8 | mid | test | 39 | 41.03% | 0.565 | +1.76% | 0.06 | date | 0.9526 | 0.9916 |
| V052 | ticket | all | safest | 8 | ask_taker | holdout | 23 | 60.87% | 0.679 | -10.36% | -0.68 | date | 0.506 | 0.8121 |
| V053 | ticket | all | safest | 8 | mid_maker | holdout | 23 | 60.87% | 0.602 | +0.65% | 0.04 | date | 0.9701 | 0.9916 |
| V054 | ticket | all | safest | 8 | mid | holdout | 23 | 60.87% | 0.598 | +1.36% | 0.08 | date | 0.9384 | 0.9902 |
| V055 | ticket | w1 | random | 3 | ask_taker | train | 224,000 | 73.46% | 0.746 | -1.78% | -0.43 | date | 0.6658 | 0.8919 |
| V056 | ticket | w1 | random | 3 | mid_maker | train | 224,000 | 73.46% | 0.724 | +1.24% | 0.29 | date | 0.7701 | 0.9173 |
| V057 | ticket | w1 | random | 3 | mid | train | 224,000 | 73.46% | 0.720 | +1.73% | 0.41 | date | 0.6847 | 0.894 |
| V058 | ticket | w1 | random | 3 | mid_maker_AS | train | 224,000 | 73.46% | 0.724 | -6.00% | -1.53 | date | 0.1294 | 0.3587 |
| V059 | ticket | w1 | random | 3 | mid_exec_maker | train | 224,000 | 73.46% | 0.712 | +2.93% | 0.68 | date | 0.4972 | 0.8021 |
| V060 | ticket | w1 | random | 3 | mid_exec_maker_AS | train | 224,000 | 73.46% | 0.712 | -4.43% | -1.11 | date | 0.2698 | 0.5842 |
| V061 | ticket | w1 | random | 3 | ask_taker | test | 102,000 | 70.32% | 0.733 | -4.21% | -2.25 | date | 0.02912 | 0.1201 |
| V062 | ticket | w1 | random | 3 | mid_maker | test | 102,000 | 70.32% | 0.711 | -1.18% | -0.61 | date | 0.5432 | 0.832 |
| V063 | ticket | w1 | random | 3 | mid | test | 102,000 | 70.32% | 0.707 | -0.68% | -0.35 | date | 0.7287 | 0.9093 |
| V064 | ticket | w1 | random | 3 | mid_maker_AS | test | 102,000 | 70.32% | 0.711 | -8.30% | -4.63 | date | 2.631e-05 | 0.0006126 |
| V065 | ticket | w1 | random | 3 | mid_exec_maker | test | 102,000 | 70.32% | 0.699 | +0.48% | 0.25 | date | 0.8067 | 0.9299 |
| V066 | ticket | w1 | random | 3 | mid_exec_maker_AS | test | 102,000 | 70.32% | 0.699 | -6.75% | -3.71 | date | 0.0005255 | 0.00545 |
| V067 | ticket | w1 | random | 3 | ask_taker_ceil | test | 102,000 | 70.32% | 0.739 | -4.97% | -2.68 | date | 0.01005 | 0.05365 |
| V068 | ticket | w1 | random | 3 | mid_maker_ceil | test | 102,000 | 70.32% | 0.717 | -2.06% | -1.08 | date | 0.2855 | 0.6095 |
| V069 | ticket | w1 | random | 3 | mid_maker_AS_lo081 | test | 102,000 | 70.32% | 0.711 | -3.85% | -2.05 | date | 0.04536 | 0.1596 |
| V070 | ticket | w1 | random | 3 | mid_maker_AS_hi219 | test | 102,000 | 70.32% | 0.711 | -8.30% | -4.63 | date | 2.631e-05 | 0.0006126 |
| V071 | ticket | w1 | random | 3 | ask_taker | holdout | 46,000 | 70.54% | 0.741 | -4.73% | -2.13 | date | 0.04481 | 0.1595 |
| V072 | ticket | w1 | random | 3 | mid_maker | holdout | 46,000 | 70.54% | 0.718 | -1.76% | -0.77 | date | 0.4515 | 0.7667 |
| V073 | ticket | w1 | random | 3 | mid | holdout | 46,000 | 70.54% | 0.715 | -1.27% | -0.55 | date | 0.5881 | 0.8679 |
| V074 | ticket | w1 | random | 3 | mid_maker_AS | holdout | 46,000 | 70.54% | 0.718 | -8.81% | -4.14 | date | 0.0004261 | 0.00499 |
| V075 | ticket | w1 | random | 3 | mid_exec_maker | holdout | 46,000 | 70.54% | 0.707 | -0.11% | -0.05 | date | 0.9636 | 0.9916 |
| V076 | ticket | w1 | random | 3 | mid_exec_maker_AS | holdout | 46,000 | 70.54% | 0.707 | -7.28% | -3.37 | date | 0.002785 | 0.01982 |
| V077 | ticket | w1 | random | 3 | ask_taker_ceil | holdout | 46,000 | 70.54% | 0.747 | -5.50% | -2.49 | date | 0.02066 | 0.09375 |
| V078 | ticket | w1 | random | 3 | mid_maker_ceil | holdout | 46,000 | 70.54% | 0.725 | -2.63% | -1.16 | date | 0.2585 | 0.5755 |
| V079 | ticket | w1 | random | 3 | mid_maker_AS_lo081 | holdout | 46,000 | 70.54% | 0.718 | -4.41% | -1.98 | date | 0.06078 | 0.2043 |
| V080 | ticket | w1 | random | 3 | mid_maker_AS_hi219 | holdout | 46,000 | 70.54% | 0.718 | -8.81% | -4.14 | date | 0.0004261 | 0.00499 |
| V081 | ticket | w1 | random | 5 | ask_taker | train | 150,000 | 60.37% | 0.610 | -0.90% | -0.12 | date | 0.9026 | 0.9674 |
| V082 | ticket | w1 | random | 5 | mid_maker | train | 150,000 | 60.37% | 0.581 | +4.04% | 0.53 | date | 0.5998 | 0.878 |
| V083 | ticket | w1 | random | 5 | mid | train | 150,000 | 60.37% | 0.577 | +4.81% | 0.62 | date | 0.5353 | 0.8269 |
| V084 | ticket | w1 | random | 5 | mid_maker_AS | train | 150,000 | 60.37% | 0.581 | -8.09% | -1.19 | date | 0.2361 | 0.5541 |
| V085 | ticket | w1 | random | 5 | mid_exec_maker | train | 150,000 | 60.37% | 0.565 | +6.97% | 0.88 | date | 0.3797 | 0.6857 |
| V086 | ticket | w1 | random | 5 | mid_exec_maker_AS | train | 150,000 | 60.37% | 0.565 | -5.50% | -0.79 | date | 0.4319 | 0.7505 |
| V087 | ticket | w1 | random | 5 | ask_taker | test | 94,000 | 56.27% | 0.595 | -5.62% | -2.02 | date | 0.04893 | 0.1676 |
| V088 | ticket | w1 | random | 5 | mid_maker | test | 94,000 | 56.27% | 0.566 | -0.84% | -0.29 | date | 0.7748 | 0.9173 |
| V089 | ticket | w1 | random | 5 | mid | test | 94,000 | 56.27% | 0.562 | -0.08% | -0.03 | date | 0.9781 | 0.9916 |
| V090 | ticket | w1 | random | 5 | mid_maker_AS | test | 94,000 | 56.27% | 0.566 | -12.45% | -4.83 | date | 1.539e-05 | 0.0004655 |
| V091 | ticket | w1 | random | 5 | mid_exec_maker | test | 94,000 | 56.27% | 0.551 | +1.97% | 0.66 | date | 0.5152 | 0.8121 |
| V092 | ticket | w1 | random | 5 | mid_exec_maker_AS | test | 94,000 | 56.27% | 0.551 | -9.97% | -3.77 | date | 0.0004701 | 0.005171 |
| V093 | ticket | w1 | random | 5 | ask_taker_ceil | test | 94,000 | 56.27% | 0.598 | -6.10% | -2.21 | date | 0.03223 | 0.1274 |
| V094 | ticket | w1 | random | 5 | mid_maker_ceil | test | 94,000 | 56.27% | 0.572 | -1.84% | -0.64 | date | 0.528 | 0.8226 |
| V095 | ticket | w1 | random | 5 | mid_maker_AS_lo081 | test | 94,000 | 56.27% | 0.566 | -5.27% | -1.89 | date | 0.06489 | 0.2142 |
| V096 | ticket | w1 | random | 5 | mid_maker_AS_hi219 | test | 94,000 | 56.27% | 0.566 | -12.45% | -4.83 | date | 1.539e-05 | 0.0004655 |
| V097 | ticket | w1 | random | 5 | ask_taker | holdout | 46,000 | 55.91% | 0.604 | -7.29% | -1.94 | date | 0.06546 | 0.2142 |
| V098 | ticket | w1 | random | 5 | mid_maker | holdout | 46,000 | 55.91% | 0.575 | -2.64% | -0.67 | date | 0.511 | 0.8121 |
| V099 | ticket | w1 | random | 5 | mid | holdout | 46,000 | 55.91% | 0.571 | -1.91% | -0.48 | date | 0.6366 | 0.8819 |
| V100 | ticket | w1 | random | 5 | mid_maker_AS | holdout | 46,000 | 55.91% | 0.575 | -14.01% | -4.02 | date | 0.0005805 | 0.005695 |
| V101 | ticket | w1 | random | 5 | mid_exec_maker | holdout | 46,000 | 55.91% | 0.559 | +0.11% | 0.03 | date | 0.9794 | 0.9916 |
| V102 | ticket | w1 | random | 5 | mid_exec_maker_AS | holdout | 46,000 | 55.91% | 0.559 | -11.59% | -3.23 | date | 0.003854 | 0.02455 |
| V103 | ticket | w1 | random | 5 | ask_taker_ceil | holdout | 46,000 | 55.91% | 0.607 | -7.78% | -2.08 | date | 0.04956 | 0.1681 |
| V104 | ticket | w1 | random | 5 | mid_maker_ceil | holdout | 46,000 | 55.91% | 0.581 | -3.61% | -0.92 | date | 0.3661 | 0.6795 |
| V105 | ticket | w1 | random | 5 | mid_maker_AS_lo081 | holdout | 46,000 | 55.91% | 0.575 | -6.98% | -1.85 | date | 0.07802 | 0.2463 |
| V106 | ticket | w1 | random | 5 | mid_maker_AS_hi219 | holdout | 46,000 | 55.91% | 0.575 | -14.01% | -4.02 | date | 0.0005805 | 0.005695 |
| V107 | ticket | w1 | random | 8 | ask_taker | train | 88,000 | 44.14% | 0.451 | -2.25% | -0.17 | date | 0.869 | 0.9617 |
| V108 | ticket | w1 | random | 8 | mid_maker | train | 88,000 | 44.14% | 0.420 | +5.18% | 0.36 | date | 0.7242 | 0.9093 |
| V109 | ticket | w1 | random | 8 | mid | train | 88,000 | 44.14% | 0.415 | +6.25% | 0.42 | date | 0.6732 | 0.894 |
| V110 | ticket | w1 | random | 8 | mid_maker_AS | train | 88,000 | 44.14% | 0.420 | -13.73% | -1.15 | date | 0.2571 | 0.5755 |
| V111 | ticket | w1 | random | 8 | mid_exec_maker | train | 88,000 | 44.14% | 0.401 | +9.96% | 0.65 | date | 0.5168 | 0.8121 |
| V112 | ticket | w1 | random | 8 | mid_exec_maker_AS | train | 88,000 | 44.14% | 0.401 | -9.81% | -0.78 | date | 0.4371 | 0.7531 |
| V113 | ticket | w1 | random | 8 | ask_taker | test | 78,000 | 38.84% | 0.429 | -9.70% | -2.23 | date | 0.03145 | 0.1274 |
| V114 | ticket | w1 | random | 8 | mid_maker | test | 78,000 | 38.84% | 0.398 | -2.71% | -0.58 | date | 0.5654 | 0.8411 |
| V115 | ticket | w1 | random | 8 | mid | test | 78,000 | 38.84% | 0.394 | -1.68% | -0.36 | date | 0.7238 | 0.9093 |
| V116 | ticket | w1 | random | 8 | mid_maker_AS | test | 78,000 | 38.84% | 0.398 | -20.31% | -5.30 | date | 5.238e-06 | 0.0001902 |
| V117 | ticket | w1 | random | 8 | mid_exec_maker | test | 78,000 | 38.84% | 0.381 | +1.75% | 0.36 | date | 0.7233 | 0.9093 |
| V118 | ticket | w1 | random | 8 | mid_exec_maker_AS | test | 78,000 | 38.84% | 0.381 | -16.65% | -4.15 | date | 0.0001782 | 0.002696 |
| V119 | ticket | w1 | random | 8 | ask_taker_ceil | test | 78,000 | 38.84% | 0.432 | -10.38% | -2.41 | date | 0.0211 | 0.09454 |
| V120 | ticket | w1 | random | 8 | mid_maker_ceil | test | 78,000 | 38.84% | 0.404 | -4.13% | -0.90 | date | 0.3755 | 0.6848 |
| V121 | ticket | w1 | random | 8 | mid_maker_AS_lo081 | test | 78,000 | 38.84% | 0.398 | -9.58% | -2.20 | date | 0.03374 | 0.1317 |
| V122 | ticket | w1 | random | 8 | mid_maker_AS_hi219 | test | 78,000 | 38.84% | 0.398 | -20.31% | -5.30 | date | 5.238e-06 | 0.0001902 |
| V123 | ticket | w1 | random | 8 | ask_taker | holdout | 46,000 | 38.95% | 0.444 | -12.31% | -2.13 | date | 0.04458 | 0.1595 |
| V124 | ticket | w1 | random | 8 | mid_maker | holdout | 46,000 | 38.95% | 0.413 | -5.60% | -0.90 | date | 0.3773 | 0.6848 |
| V125 | ticket | w1 | random | 8 | mid | holdout | 46,000 | 38.95% | 0.409 | -4.62% | -0.74 | date | 0.4693 | 0.785 |
| V126 | ticket | w1 | random | 8 | mid_maker_AS | holdout | 46,000 | 38.95% | 0.413 | -22.61% | -4.43 | date | 0.0002085 | 0.002911 |
| V127 | ticket | w1 | random | 8 | mid_exec_maker | holdout | 46,000 | 38.95% | 0.395 | -1.29% | -0.20 | date | 0.8441 | 0.9547 |
| V128 | ticket | w1 | random | 8 | mid_exec_maker_AS | holdout | 46,000 | 38.95% | 0.395 | -19.08% | -3.58 | date | 0.001672 | 0.01319 |
| V129 | ticket | w1 | random | 8 | ask_taker_ceil | holdout | 46,000 | 38.95% | 0.448 | -12.92% | -2.25 | date | 0.03472 | 0.1341 |
| V130 | ticket | w1 | random | 8 | mid_maker_ceil | holdout | 46,000 | 38.95% | 0.419 | -6.93% | -1.13 | date | 0.2704 | 0.5842 |
| V131 | ticket | w1 | random | 8 | mid_maker_AS_lo081 | holdout | 46,000 | 38.95% | 0.413 | -12.24% | -2.12 | date | 0.04574 | 0.1596 |
| V132 | ticket | w1 | random | 8 | mid_maker_AS_hi219 | holdout | 46,000 | 38.95% | 0.413 | -22.61% | -4.43 | date | 0.0002085 | 0.002911 |
| V133 | ticket | w1 | safest | 3 | ask_taker | train | 112 | 82.14% | 0.809 | +1.44% | 0.32 | date | 0.7514 | 0.9114 |
| V134 | ticket | w1 | safest | 3 | mid_maker | train | 112 | 82.14% | 0.788 | +4.16% | 0.89 | date | 0.3736 | 0.6848 |
| V135 | ticket | w1 | safest | 3 | mid | train | 112 | 82.14% | 0.785 | +4.55% | 0.97 | date | 0.3325 | 0.6524 |
| V136 | ticket | w1 | safest | 3 | mid_maker_AS | train | 112 | 82.14% | 0.788 | -3.09% | -0.71 | date | 0.4774 | 0.7905 |
| V137 | ticket | w1 | safest | 3 | mid_exec_maker | train | 112 | 82.14% | 0.775 | +5.85% | 1.24 | date | 0.219 | 0.5231 |
| V138 | ticket | w1 | safest | 3 | mid_exec_maker_AS | train | 112 | 82.14% | 0.775 | -1.52% | -0.34 | date | 0.7313 | 0.9093 |
| V139 | ticket | w1 | safest | 3 | ask_taker | test | 51 | 82.35% | 0.864 | -4.66% | -0.75 | date | 0.4587 | 0.7744 |
| V140 | ticket | w1 | safest | 3 | mid_maker | test | 51 | 82.35% | 0.844 | -2.43% | -0.38 | date | 0.7056 | 0.9078 |
| V141 | ticket | w1 | safest | 3 | mid | test | 51 | 82.35% | 0.842 | -2.16% | -0.34 | date | 0.7377 | 0.9093 |
| V142 | ticket | w1 | safest | 3 | mid_maker_AS | test | 51 | 82.35% | 0.844 | -9.06% | -1.52 | date | 0.1344 | 0.3653 |
| V143 | ticket | w1 | safest | 3 | mid_exec_maker | test | 51 | 82.35% | 0.831 | -0.88% | -0.14 | date | 0.8922 | 0.9674 |
| V144 | ticket | w1 | safest | 3 | mid_exec_maker_AS | test | 51 | 82.35% | 0.831 | -7.62% | -1.26 | date | 0.2135 | 0.5133 |
| V145 | ticket | w1 | safest | 3 | ask_taker | holdout | 23 | 86.96% | 0.865 | +0.47% | 0.06 | date | 0.9554 | 0.9916 |
| V146 | ticket | w1 | safest | 3 | mid_maker | holdout | 23 | 86.96% | 0.845 | +2.81% | 0.33 | date | 0.7435 | 0.9093 |
| V147 | ticket | w1 | safest | 3 | mid | holdout | 23 | 86.96% | 0.843 | +3.10% | 0.36 | date | 0.7196 | 0.9093 |
| V148 | ticket | w1 | safest | 3 | mid_maker_AS | holdout | 23 | 86.96% | 0.845 | -4.17% | -0.53 | date | 0.6034 | 0.8795 |
| V149 | ticket | w1 | safest | 3 | mid_exec_maker | holdout | 23 | 86.96% | 0.832 | +4.44% | 0.51 | date | 0.6119 | 0.8801 |
| V150 | ticket | w1 | safest | 3 | mid_exec_maker_AS | holdout | 23 | 86.96% | 0.832 | -2.66% | -0.33 | date | 0.7442 | 0.9093 |
| V151 | ticket | w1 | safest | 5 | ask_taker | train | 75 | 68.00% | 0.694 | -1.33% | -0.17 | date | 0.8678 | 0.9617 |
| V152 | ticket | w1 | safest | 5 | mid_maker | train | 75 | 68.00% | 0.664 | +3.08% | 0.37 | date | 0.7125 | 0.9093 |
| V153 | ticket | w1 | safest | 5 | mid | train | 75 | 68.00% | 0.660 | +3.70% | 0.44 | date | 0.66 | 0.8919 |
| V154 | ticket | w1 | safest | 5 | mid_maker_AS | train | 75 | 68.00% | 0.664 | -8.64% | -1.17 | date | 0.2448 | 0.566 |
| V155 | ticket | w1 | safest | 5 | mid_exec_maker | train | 75 | 68.00% | 0.647 | +5.90% | 0.69 | date | 0.4924 | 0.8016 |
| V156 | ticket | w1 | safest | 5 | mid_exec_maker_AS | train | 75 | 68.00% | 0.647 | -6.14% | -0.81 | date | 0.42 | 0.7437 |
| V157 | ticket | w1 | safest | 5 | ask_taker | test | 47 | 72.34% | 0.782 | -7.41% | -0.88 | date | 0.3848 | 0.6914 |
| V158 | ticket | w1 | safest | 5 | mid_maker | test | 47 | 72.34% | 0.753 | -3.82% | -0.44 | date | 0.6656 | 0.8919 |
| V159 | ticket | w1 | safest | 5 | mid | test | 47 | 72.34% | 0.750 | -3.39% | -0.39 | date | 0.7019 | 0.9067 |
| V160 | ticket | w1 | safest | 5 | mid_maker_AS | test | 47 | 72.34% | 0.753 | -14.47% | -1.85 | date | 0.07003 | 0.225 |
| V161 | ticket | w1 | safest | 5 | mid_exec_maker | test | 47 | 72.34% | 0.734 | -1.26% | -0.14 | date | 0.8892 | 0.9674 |
| V162 | ticket | w1 | safest | 5 | mid_exec_maker_AS | test | 47 | 72.34% | 0.734 | -12.20% | -1.52 | date | 0.1346 | 0.3653 |
| V163 | ticket | w1 | safest | 5 | ask_taker | holdout | 23 | 73.91% | 0.782 | -5.57% | -0.47 | date | 0.6459 | 0.8821 |
| V164 | ticket | w1 | safest | 5 | mid_maker | holdout | 23 | 73.91% | 0.753 | -1.92% | -0.15 | date | 0.8789 | 0.9638 |
| V165 | ticket | w1 | safest | 5 | mid | holdout | 23 | 73.91% | 0.750 | -1.49% | -0.12 | date | 0.9062 | 0.9674 |
| V166 | ticket | w1 | safest | 5 | mid_maker_AS | holdout | 23 | 73.91% | 0.753 | -12.78% | -1.16 | date | 0.26 | 0.5755 |
| V167 | ticket | w1 | safest | 5 | mid_exec_maker | holdout | 23 | 73.91% | 0.733 | +0.69% | 0.05 | date | 0.9575 | 0.9916 |
| V168 | ticket | w1 | safest | 5 | mid_exec_maker_AS | holdout | 23 | 73.91% | 0.733 | -10.46% | -0.92 | date | 0.3665 | 0.6795 |
| V169 | ticket | w1 | safest | 8 | ask_taker | train | 44 | 50.00% | 0.544 | -6.82% | -0.47 | date | 0.639 | 0.8819 |
| V170 | ticket | w1 | safest | 8 | mid_maker | train | 44 | 50.00% | 0.508 | -0.27% | -0.02 | date | 0.986 | 0.9942 |
| V171 | ticket | w1 | safest | 8 | mid | train | 44 | 50.00% | 0.504 | +0.60% | 0.04 | date | 0.9693 | 0.9916 |
| V172 | ticket | w1 | safest | 8 | mid_maker_AS | train | 44 | 50.00% | 0.508 | -17.84% | -1.40 | date | 0.1683 | 0.4364 |
| V173 | ticket | w1 | safest | 8 | mid_exec_maker | train | 44 | 50.00% | 0.487 | +4.16% | 0.26 | date | 0.7982 | 0.9257 |
| V174 | ticket | w1 | safest | 8 | mid_exec_maker_AS | train | 44 | 50.00% | 0.487 | -14.19% | -1.07 | date | 0.2919 | 0.6182 |
| V175 | ticket | w1 | safest | 8 | ask_taker | test | 39 | 58.97% | 0.668 | -11.37% | -0.95 | date | 0.3493 | 0.6639 |
| V176 | ticket | w1 | safest | 8 | mid_maker | test | 39 | 58.97% | 0.629 | -5.90% | -0.46 | date | 0.6464 | 0.8821 |
| V177 | ticket | w1 | safest | 8 | mid | test | 39 | 58.97% | 0.625 | -5.27% | -0.41 | date | 0.6834 | 0.894 |
| V178 | ticket | w1 | safest | 8 | mid_maker_AS | test | 39 | 58.97% | 0.629 | -22.03% | -2.09 | date | 0.04372 | 0.1595 |
| V179 | ticket | w1 | safest | 8 | mid_exec_maker | test | 39 | 58.97% | 0.603 | -1.85% | -0.14 | date | 0.8902 | 0.9674 |
| V180 | ticket | w1 | safest | 8 | mid_exec_maker_AS | test | 39 | 58.97% | 0.603 | -18.68% | -1.70 | date | 0.09811 | 0.2895 |
| V181 | ticket | w1 | safest | 8 | ask_taker | holdout | 23 | 52.17% | 0.665 | -21.90% | -1.37 | date | 0.1836 | 0.4526 |
| V182 | ticket | w1 | safest | 8 | mid_maker | holdout | 23 | 52.17% | 0.626 | -17.09% | -1.01 | date | 0.3239 | 0.6488 |
| V183 | ticket | w1 | safest | 8 | mid | holdout | 23 | 52.17% | 0.622 | -16.54% | -0.97 | date | 0.3423 | 0.6572 |
| V184 | ticket | w1 | safest | 8 | mid_maker_AS | holdout | 23 | 52.17% | 0.626 | -31.30% | -2.23 | date | 0.03624 | 0.1385 |
| V185 | ticket | w1 | safest | 8 | mid_exec_maker | holdout | 23 | 52.17% | 0.601 | -13.52% | -0.77 | date | 0.452 | 0.7667 |
| V186 | ticket | w1 | safest | 8 | mid_exec_maker_AS | holdout | 23 | 52.17% | 0.601 | -28.34% | -1.94 | date | 0.06573 | 0.2142 |
| V187 | ticket | w2 | random | 3 | ask_taker | train | 230,000 | 73.65% | 0.748 | -1.69% | -0.43 | date | 0.6648 | 0.8919 |
| V188 | ticket | w2 | random | 3 | mid_maker | train | 230,000 | 73.65% | 0.724 | +1.57% | 0.39 | date | 0.6961 | 0.9057 |
| V189 | ticket | w2 | random | 3 | mid | train | 230,000 | 73.65% | 0.720 | +2.07% | 0.51 | date | 0.6096 | 0.8801 |
| V190 | ticket | w2 | random | 3 | mid_maker_AS | train | 230,000 | 73.65% | 0.724 | -5.02% | -1.34 | date | 0.1845 | 0.4526 |
| V191 | ticket | w2 | random | 3 | mid_exec_maker | train | 230,000 | 73.65% | 0.713 | +3.02% | 0.74 | date | 0.4609 | 0.7746 |
| V192 | ticket | w2 | random | 3 | mid_exec_maker_AS | train | 230,000 | 73.65% | 0.713 | -3.68% | -0.96 | date | 0.337 | 0.6543 |
| V193 | ticket | w2 | random | 3 | ask_taker | test | 102,000 | 70.33% | 0.740 | -4.99% | -2.63 | date | 0.01143 | 0.06014 |
| V194 | ticket | w2 | random | 3 | mid_maker | test | 102,000 | 70.33% | 0.713 | -1.40% | -0.71 | date | 0.4823 | 0.7917 |
| V195 | ticket | w2 | random | 3 | mid | test | 102,000 | 70.33% | 0.709 | -0.90% | -0.45 | date | 0.6529 | 0.8876 |
| V196 | ticket | w2 | random | 3 | mid_maker_AS | test | 102,000 | 70.33% | 0.713 | -6.81% | -3.60 | date | 0.0007342 | 0.006834 |
| V197 | ticket | w2 | random | 3 | mid_exec_maker | test | 102,000 | 70.33% | 0.705 | -0.38% | -0.19 | date | 0.8496 | 0.9578 |
| V198 | ticket | w2 | random | 3 | mid_exec_maker_AS | test | 102,000 | 70.33% | 0.705 | -5.85% | -3.08 | date | 0.003405 | 0.02332 |
| V199 | ticket | w2 | random | 3 | ask_taker_ceil | test | 102,000 | 70.33% | 0.746 | -5.76% | -3.06 | date | 0.003591 | 0.0237 |
| V200 | ticket | w2 | random | 3 | mid_maker_ceil | test | 102,000 | 70.33% | 0.719 | -2.28% | -1.16 | date | 0.2501 | 0.5709 |
| V201 | ticket | w2 | random | 3 | mid_maker_AS_lo081 | test | 102,000 | 70.33% | 0.713 | -4.07% | -2.11 | date | 0.0397 | 0.147 |
| V202 | ticket | w2 | random | 3 | mid_maker_AS_hi219 | test | 102,000 | 70.33% | 0.713 | -8.49% | -4.63 | date | 2.664e-05 | 0.0006126 |
| V203 | ticket | w2 | random | 3 | ask_taker | holdout | 46,000 | 71.58% | 0.746 | -3.91% | -2.43 | date | 0.02369 | 0.1049 |
| V204 | ticket | w2 | random | 3 | mid_maker | holdout | 46,000 | 71.58% | 0.718 | -0.19% | -0.12 | date | 0.9088 | 0.9674 |
| V205 | ticket | w2 | random | 3 | mid | holdout | 46,000 | 71.58% | 0.715 | +0.31% | 0.18 | date | 0.855 | 0.9605 |
| V206 | ticket | w2 | random | 3 | mid_maker_AS | holdout | 46,000 | 71.58% | 0.718 | -5.35% | -3.44 | date | 0.002316 | 0.01716 |
| V207 | ticket | w2 | random | 3 | mid_exec_maker | holdout | 46,000 | 71.58% | 0.712 | +0.72% | 0.43 | date | 0.6723 | 0.894 |
| V208 | ticket | w2 | random | 3 | mid_exec_maker_AS | holdout | 46,000 | 71.58% | 0.712 | -4.49% | -2.85 | date | 0.009226 | 0.04998 |
| V209 | ticket | w2 | random | 3 | ask_taker_ceil | holdout | 46,000 | 71.58% | 0.752 | -4.70% | -2.95 | date | 0.00744 | 0.04155 |
| V210 | ticket | w2 | random | 3 | mid_maker_ceil | holdout | 46,000 | 71.58% | 0.725 | -1.08% | -0.66 | date | 0.5167 | 0.8121 |
| V211 | ticket | w2 | random | 3 | mid_maker_AS_lo081 | holdout | 46,000 | 71.58% | 0.718 | -2.88% | -1.79 | date | 0.0876 | 0.2672 |
| V212 | ticket | w2 | random | 3 | mid_maker_AS_hi219 | holdout | 46,000 | 71.58% | 0.718 | -7.36% | -4.78 | date | 8.993e-05 | 0.001484 |
| V213 | ticket | w2 | random | 5 | ask_taker | train | 160,000 | 58.74% | 0.613 | -3.86% | -0.54 | date | 0.5939 | 0.8728 |
| V214 | ticket | w2 | random | 5 | mid_maker | train | 160,000 | 58.74% | 0.582 | +1.35% | 0.18 | date | 0.86 | 0.9605 |
| V215 | ticket | w2 | random | 5 | mid | train | 160,000 | 58.74% | 0.577 | +2.10% | 0.27 | date | 0.7849 | 0.9191 |
| V216 | ticket | w2 | random | 5 | mid_maker_AS | train | 160,000 | 58.74% | 0.582 | -9.35% | -1.37 | date | 0.1741 | 0.445 |
| V217 | ticket | w2 | random | 5 | mid_exec_maker | train | 160,000 | 58.74% | 0.568 | +3.75% | 0.48 | date | 0.6317 | 0.8801 |
| V218 | ticket | w2 | random | 5 | mid_exec_maker_AS | train | 160,000 | 58.74% | 0.568 | -7.21% | -1.03 | date | 0.3045 | 0.621 |
| V219 | ticket | w2 | random | 5 | ask_taker | test | 94,000 | 56.36% | 0.604 | -6.75% | -2.31 | date | 0.02534 | 0.1082 |
| V220 | ticket | w2 | random | 5 | mid_maker | test | 94,000 | 56.36% | 0.569 | -0.96% | -0.31 | date | 0.7578 | 0.9114 |
| V221 | ticket | w2 | random | 5 | mid | test | 94,000 | 56.36% | 0.564 | -0.21% | -0.07 | date | 0.947 | 0.9916 |
| V222 | ticket | w2 | random | 5 | mid_maker_AS | test | 94,000 | 56.36% | 0.569 | -9.68% | -3.39 | date | 0.001428 | 0.01178 |
| V223 | ticket | w2 | random | 5 | mid_exec_maker | test | 94,000 | 56.36% | 0.559 | +0.69% | 0.22 | date | 0.8283 | 0.9485 |
| V224 | ticket | w2 | random | 5 | mid_exec_maker_AS | test | 94,000 | 56.36% | 0.559 | -8.19% | -2.83 | date | 0.006847 | 0.03884 |
| V225 | ticket | w2 | random | 5 | ask_taker_ceil | test | 94,000 | 56.36% | 0.607 | -7.23% | -2.49 | date | 0.01641 | 0.07943 |
| V226 | ticket | w2 | random | 5 | mid_maker_ceil | test | 94,000 | 56.36% | 0.574 | -1.96% | -0.64 | date | 0.5277 | 0.8226 |
| V227 | ticket | w2 | random | 5 | mid_maker_AS_lo081 | test | 94,000 | 56.36% | 0.569 | -5.38% | -1.81 | date | 0.07607 | 0.2422 |
| V228 | ticket | w2 | random | 5 | mid_maker_AS_hi219 | test | 94,000 | 56.36% | 0.569 | -12.55% | -4.58 | date | 3.576e-05 | 0.0007411 |
| V229 | ticket | w2 | random | 5 | ask_taker | holdout | 46,000 | 56.43% | 0.612 | -7.68% | -2.73 | date | 0.01212 | 0.06286 |
| V230 | ticket | w2 | random | 5 | mid_maker | holdout | 46,000 | 56.43% | 0.576 | -1.88% | -0.63 | date | 0.5351 | 0.8269 |
| V231 | ticket | w2 | random | 5 | mid | holdout | 46,000 | 56.43% | 0.572 | -1.14% | -0.38 | date | 0.7077 | 0.9078 |
| V232 | ticket | w2 | random | 5 | mid_maker_AS | holdout | 46,000 | 56.43% | 0.576 | -10.17% | -3.74 | date | 0.00114 | 0.009624 |
| V233 | ticket | w2 | random | 5 | mid_exec_maker | holdout | 46,000 | 56.43% | 0.568 | -0.37% | -0.12 | date | 0.9035 | 0.9674 |
| V234 | ticket | w2 | random | 5 | mid_exec_maker_AS | holdout | 46,000 | 56.43% | 0.568 | -8.81% | -3.19 | date | 0.004243 | 0.02656 |
| V235 | ticket | w2 | random | 5 | ask_taker_ceil | holdout | 46,000 | 56.43% | 0.616 | -8.17% | -2.92 | date | 0.007874 | 0.04331 |
| V236 | ticket | w2 | random | 5 | mid_maker_ceil | holdout | 46,000 | 56.43% | 0.582 | -2.85% | -0.97 | date | 0.344 | 0.6572 |
| V237 | ticket | w2 | random | 5 | mid_maker_AS_lo081 | holdout | 46,000 | 56.43% | 0.576 | -6.25% | -2.20 | date | 0.03897 | 0.1459 |
| V238 | ticket | w2 | random | 5 | mid_maker_AS_hi219 | holdout | 46,000 | 56.43% | 0.576 | -13.33% | -5.07 | date | 4.468e-05 | 0.0008535 |
| V239 | ticket | w2 | random | 8 | ask_taker | train | 100,000 | 46.13% | 0.453 | +1.61% | 0.12 | date | 0.9022 | 0.9674 |
| V240 | ticket | w2 | random | 8 | mid_maker | train | 100,000 | 46.13% | 0.418 | +10.23% | 0.72 | date | 0.4745 | 0.7901 |
| V241 | ticket | w2 | random | 8 | mid | train | 100,000 | 46.13% | 0.414 | +11.36% | 0.79 | date | 0.4321 | 0.7505 |
| V242 | ticket | w2 | random | 8 | mid_maker_AS | train | 100,000 | 46.13% | 0.418 | -7.42% | -0.62 | date | 0.5376 | 0.827 |
| V243 | ticket | w2 | random | 8 | mid_exec_maker | train | 100,000 | 46.13% | 0.403 | +14.29% | 0.97 | date | 0.3358 | 0.6543 |
| V244 | ticket | w2 | random | 8 | mid_exec_maker_AS | train | 100,000 | 46.13% | 0.403 | -4.02% | -0.33 | date | 0.7465 | 0.9093 |
| V245 | ticket | w2 | random | 8 | ask_taker | test | 78,000 | 39.77% | 0.441 | -9.89% | -2.08 | date | 0.04418 | 0.1595 |
| V246 | ticket | w2 | random | 8 | mid_maker | test | 78,000 | 39.77% | 0.402 | -1.05% | -0.20 | date | 0.8422 | 0.9547 |
| V247 | ticket | w2 | random | 8 | mid | test | 78,000 | 39.77% | 0.398 | -0.01% | -0.00 | date | 0.9991 | 0.9991 |
| V248 | ticket | w2 | random | 8 | mid_maker_AS | test | 78,000 | 39.77% | 0.402 | -14.22% | -3.11 | date | 0.003544 | 0.0237 |
| V249 | ticket | w2 | random | 8 | mid_exec_maker | test | 78,000 | 39.77% | 0.392 | +1.44% | 0.27 | date | 0.7886 | 0.9199 |
| V250 | ticket | w2 | random | 8 | mid_exec_maker_AS | test | 78,000 | 39.77% | 0.392 | -12.08% | -2.59 | date | 0.01369 | 0.06903 |
| V251 | ticket | w2 | random | 8 | ask_taker_ceil | test | 78,000 | 39.77% | 0.444 | -10.52% | -2.23 | date | 0.03175 | 0.1274 |
| V252 | ticket | w2 | random | 8 | mid_maker_ceil | test | 78,000 | 39.77% | 0.408 | -2.48% | -0.48 | date | 0.6328 | 0.8801 |
| V253 | ticket | w2 | random | 8 | mid_maker_AS_lo081 | test | 78,000 | 39.77% | 0.402 | -8.03% | -1.65 | date | 0.107 | 0.3058 |
| V254 | ticket | w2 | random | 8 | mid_maker_AS_hi219 | test | 78,000 | 39.77% | 0.402 | -18.93% | -4.42 | date | 8.052e-05 | 0.001461 |
| V255 | ticket | w2 | random | 8 | ask_taker | holdout | 46,000 | 40.22% | 0.453 | -11.04% | -2.55 | date | 0.01813 | 0.08661 |
| V256 | ticket | w2 | random | 8 | mid_maker | holdout | 46,000 | 40.22% | 0.413 | -2.37% | -0.50 | date | 0.6207 | 0.8801 |
| V257 | ticket | w2 | random | 8 | mid | holdout | 46,000 | 40.22% | 0.409 | -1.36% | -0.29 | date | 0.7783 | 0.9173 |
| V258 | ticket | w2 | random | 8 | mid_maker_AS | holdout | 46,000 | 40.22% | 0.413 | -15.29% | -3.74 | date | 0.001127 | 0.009624 |
| V259 | ticket | w2 | random | 8 | mid_exec_maker | holdout | 46,000 | 40.22% | 0.403 | +0.07% | 0.01 | date | 0.9894 | 0.9949 |
| V260 | ticket | w2 | random | 8 | mid_exec_maker_AS | holdout | 46,000 | 40.22% | 0.403 | -13.20% | -3.15 | date | 0.004627 | 0.02822 |
| V261 | ticket | w2 | random | 8 | ask_taker_ceil | holdout | 46,000 | 40.22% | 0.456 | -11.63% | -2.70 | date | 0.01293 | 0.06613 |
| V262 | ticket | w2 | random | 8 | mid_maker_ceil | holdout | 46,000 | 40.22% | 0.419 | -3.74% | -0.80 | date | 0.4305 | 0.7505 |
| V263 | ticket | w2 | random | 8 | mid_maker_AS_lo081 | holdout | 46,000 | 40.22% | 0.413 | -9.24% | -2.10 | date | 0.04724 | 0.1633 |
| V264 | ticket | w2 | random | 8 | mid_maker_AS_hi219 | holdout | 46,000 | 40.22% | 0.413 | -19.96% | -5.15 | date | 3.675e-05 | 0.0007411 |
| V265 | ticket | w2 | safest | 3 | ask_taker | train | 115 | 80.87% | 0.814 | -0.60% | -0.13 | date | 0.8956 | 0.9674 |
| V266 | ticket | w2 | safest | 3 | mid_maker | train | 115 | 80.87% | 0.791 | +2.35% | 0.50 | date | 0.619 | 0.8801 |
| V267 | ticket | w2 | safest | 3 | mid | train | 115 | 80.87% | 0.788 | +2.73% | 0.58 | date | 0.5649 | 0.8411 |
| V268 | ticket | w2 | safest | 3 | mid_maker_AS | train | 115 | 80.87% | 0.791 | -3.96% | -0.90 | date | 0.3721 | 0.6848 |
| V269 | ticket | w2 | safest | 3 | mid_exec_maker | train | 115 | 80.87% | 0.781 | +3.70% | 0.78 | date | 0.4399 | 0.7531 |
| V270 | ticket | w2 | safest | 3 | mid_exec_maker_AS | train | 115 | 80.87% | 0.781 | -2.69% | -0.60 | date | 0.5482 | 0.8352 |
| V271 | ticket | w2 | safest | 3 | ask_taker | test | 51 | 72.55% | 0.865 | -16.08% | -2.20 | date | 0.03229 | 0.1274 |
| V272 | ticket | w2 | safest | 3 | mid_maker | test | 51 | 72.55% | 0.838 | -13.37% | -1.77 | date | 0.08215 | 0.2552 |
| V273 | ticket | w2 | safest | 3 | mid | test | 51 | 72.55% | 0.835 | -13.12% | -1.74 | date | 0.08875 | 0.2685 |
| V274 | ticket | w2 | safest | 3 | mid_maker_AS | test | 51 | 72.55% | 0.838 | -17.25% | -2.39 | date | 0.02041 | 0.09375 |
| V275 | ticket | w2 | safest | 3 | mid_exec_maker | test | 51 | 72.55% | 0.832 | -12.76% | -1.68 | date | 0.09907 | 0.29 |
| V276 | ticket | w2 | safest | 3 | mid_exec_maker_AS | test | 51 | 72.55% | 0.832 | -16.67% | -2.30 | date | 0.02573 | 0.1086 |
| V277 | ticket | w2 | safest | 3 | ask_taker | holdout | 23 | 73.91% | 0.866 | -14.64% | -1.35 | date | 0.1893 | 0.4613 |
| V278 | ticket | w2 | safest | 3 | mid_maker | holdout | 23 | 73.91% | 0.838 | -11.87% | -1.06 | date | 0.2991 | 0.621 |
| V279 | ticket | w2 | safest | 3 | mid | holdout | 23 | 73.91% | 0.836 | -11.62% | -1.04 | date | 0.3106 | 0.6299 |
| V280 | ticket | w2 | safest | 3 | mid_maker_AS | holdout | 23 | 73.91% | 0.838 | -15.75% | -1.47 | date | 0.1544 | 0.4062 |
| V281 | ticket | w2 | safest | 3 | mid_exec_maker | holdout | 23 | 73.91% | 0.833 | -11.27% | -1.00 | date | 0.3267 | 0.6488 |
| V282 | ticket | w2 | safest | 3 | mid_exec_maker_AS | holdout | 23 | 73.91% | 0.833 | -15.18% | -1.41 | date | 0.1717 | 0.4422 |
| V283 | ticket | w2 | safest | 5 | ask_taker | train | 80 | 68.75% | 0.700 | -1.60% | -0.21 | date | 0.8323 | 0.9501 |
| V284 | ticket | w2 | safest | 5 | mid_maker | train | 80 | 68.75% | 0.667 | +3.24% | 0.41 | date | 0.6842 | 0.894 |
| V285 | ticket | w2 | safest | 5 | mid | train | 80 | 68.75% | 0.663 | +3.85% | 0.48 | date | 0.631 | 0.8801 |
| V286 | ticket | w2 | safest | 5 | mid_maker_AS | train | 80 | 68.75% | 0.667 | -7.18% | -1.01 | date | 0.3169 | 0.639 |
| V287 | ticket | w2 | safest | 5 | mid_exec_maker | train | 80 | 68.75% | 0.653 | +5.54% | 0.68 | date | 0.497 | 0.8021 |
| V288 | ticket | w2 | safest | 5 | mid_exec_maker_AS | train | 80 | 68.75% | 0.653 | -5.12% | -0.70 | date | 0.4842 | 0.7917 |
| V289 | ticket | w2 | safest | 5 | ask_taker | test | 47 | 61.70% | 0.784 | -21.22% | -2.32 | date | 0.02489 | 0.1075 |
| V290 | ticket | w2 | safest | 5 | mid_maker | test | 47 | 61.70% | 0.744 | -16.91% | -1.75 | date | 0.08646 | 0.266 |
| V291 | ticket | w2 | safest | 5 | mid | test | 47 | 61.70% | 0.741 | -16.53% | -1.70 | date | 0.09498 | 0.2826 |
| V292 | ticket | w2 | safest | 5 | mid_maker_AS | test | 47 | 61.70% | 0.744 | -22.81% | -2.54 | date | 0.0145 | 0.07208 |
| V293 | ticket | w2 | safest | 5 | mid_exec_maker | test | 47 | 61.70% | 0.735 | -16.00% | -1.64 | date | 0.1078 | 0.3058 |
| V294 | ticket | w2 | safest | 5 | mid_exec_maker_AS | test | 47 | 61.70% | 0.735 | -21.98% | -2.42 | date | 0.01935 | 0.09121 |
| V295 | ticket | w2 | safest | 5 | ask_taker | holdout | 23 | 69.57% | 0.785 | -11.50% | -0.92 | date | 0.3669 | 0.6795 |
| V296 | ticket | w2 | safest | 5 | mid_maker | holdout | 23 | 69.57% | 0.746 | -6.88% | -0.52 | date | 0.6057 | 0.8795 |
| V297 | ticket | w2 | safest | 5 | mid | holdout | 23 | 69.57% | 0.743 | -6.46% | -0.49 | date | 0.6292 | 0.8801 |
| V298 | ticket | w2 | safest | 5 | mid_maker_AS | holdout | 23 | 69.57% | 0.746 | -14.04% | -1.16 | date | 0.2595 | 0.5755 |
| V299 | ticket | w2 | safest | 5 | mid_exec_maker | holdout | 23 | 69.57% | 0.736 | -5.65% | -0.42 | date | 0.6751 | 0.894 |
| V300 | ticket | w2 | safest | 5 | mid_exec_maker_AS | holdout | 23 | 69.57% | 0.736 | -12.92% | -1.05 | date | 0.3045 | 0.621 |
| V301 | ticket | w2 | safest | 8 | ask_taker | train | 50 | 50.00% | 0.544 | -6.76% | -0.50 | date | 0.6214 | 0.8801 |
| V302 | ticket | w2 | safest | 8 | mid_maker | train | 50 | 50.00% | 0.505 | +0.73% | 0.05 | date | 0.9605 | 0.9916 |
| V303 | ticket | w2 | safest | 8 | mid | train | 50 | 50.00% | 0.501 | +1.63% | 0.11 | date | 0.9132 | 0.9693 |
| V304 | ticket | w2 | safest | 8 | mid_maker_AS | train | 50 | 50.00% | 0.505 | -14.79% | -1.19 | date | 0.2402 | 0.559 |
| V305 | ticket | w2 | safest | 8 | mid_exec_maker | train | 50 | 50.00% | 0.488 | +4.23% | 0.28 | date | 0.7823 | 0.919 |
| V306 | ticket | w2 | safest | 8 | mid_exec_maker_AS | train | 50 | 50.00% | 0.488 | -11.84% | -0.92 | date | 0.362 | 0.6795 |
| V307 | ticket | w2 | safest | 8 | ask_taker | test | 39 | 38.46% | 0.677 | -43.28% | -3.72 | date | 0.0006436 | 0.006148 |
| V308 | ticket | w2 | safest | 8 | mid_maker | test | 39 | 38.46% | 0.622 | -38.16% | -3.01 | date | 0.004665 | 0.02822 |
| V309 | ticket | w2 | safest | 8 | mid | test | 39 | 38.46% | 0.618 | -37.74% | -2.95 | date | 0.005356 | 0.03184 |
| V310 | ticket | w2 | safest | 8 | mid_maker_AS | test | 39 | 38.46% | 0.622 | -44.60% | -3.92 | date | 0.0003579 | 0.004479 |
| V311 | ticket | w2 | safest | 8 | mid_exec_maker | test | 39 | 38.46% | 0.612 | -37.24% | -2.89 | date | 0.0063 | 0.0363 |
| V312 | ticket | w2 | safest | 8 | mid_exec_maker_AS | test | 39 | 38.46% | 0.612 | -43.80% | -3.80 | date | 0.0005149 | 0.00545 |
| V313 | ticket | w2 | safest | 8 | ask_taker | holdout | 23 | 60.87% | 0.674 | -10.30% | -0.67 | date | 0.5089 | 0.8121 |
| V314 | ticket | w2 | safest | 8 | mid_maker | holdout | 23 | 60.87% | 0.623 | -2.84% | -0.17 | date | 0.8658 | 0.9617 |
| V315 | ticket | w2 | safest | 8 | mid | holdout | 23 | 60.87% | 0.619 | -2.20% | -0.13 | date | 0.8966 | 0.9674 |
| V316 | ticket | w2 | safest | 8 | mid_maker_AS | holdout | 23 | 60.87% | 0.623 | -14.60% | -1.00 | date | 0.3289 | 0.6488 |
| V317 | ticket | w2 | safest | 8 | mid_exec_maker | holdout | 23 | 60.87% | 0.609 | -0.75% | -0.04 | date | 0.9653 | 0.9916 |
| V318 | ticket | w2 | safest | 8 | mid_exec_maker_AS | holdout | 23 | 60.87% | 0.609 | -12.77% | -0.86 | date | 0.4012 | 0.7139 |
| V319 | leg | all | single_leg | 1 | ask_taker | train | 2,929 | 88.73% | 0.907 | -2.22% | -2.27 | date | 0.02448 | 0.1071 |
| V320 | leg | all | single_leg | 1 | mid | train | 2,929 | 88.73% | 0.878 | +1.23% | 1.34 | date | 0.1811 | 0.4526 |
| V321 | leg | all | single_leg | 1 | mid_maker | train | 2,929 | 88.73% | 0.880 | +1.01% | 1.11 | date | 0.2695 | 0.5842 |
| V322 | leg | all | single_leg | 1 | mid_maker_AS | train | 2,929 | 88.73% | 0.880 | -0.97% | -1.07 | date | 0.2855 | 0.6095 |
| V323 | leg | all | single_leg | 1 | mid_exec_maker_AS | train | 2,929 | 88.73% | 0.876 | -0.53% | -0.59 | date | 0.5577 | 0.84 |
| V324 | leg | all | single_leg | 1 | ask_taker | test | 30,301 | 88.42% | 0.910 | -2.85% | -7.75 | date | 1.297e-10 | 4.706e-08 |
| V325 | leg | all | single_leg | 1 | mid | test | 30,301 | 88.42% | 0.885 | +0.01% | 0.04 | date | 0.9688 | 0.9916 |
| V326 | leg | all | single_leg | 1 | mid_maker | test | 30,301 | 88.42% | 0.887 | -0.19% | -0.56 | date | 0.5797 | 0.8589 |
| V327 | leg | all | single_leg | 1 | mid_maker_AS | test | 30,301 | 88.42% | 0.887 | -1.71% | -5.13 | date | 3.337e-06 | 0.0001514 |
| V328 | leg | all | single_leg | 1 | mid_exec_maker_AS | test | 30,301 | 88.42% | 0.884 | -1.38% | -4.10 | date | 0.0001256 | 0.001982 |
| V329 | leg | all | single_leg | 1 | ask_taker | holdout | 16,792 | 89.34% | 0.909 | -1.71% | -4.09 | date | 0.0004541 | 0.005151 |
| V330 | leg | all | single_leg | 1 | mid | holdout | 16,792 | 89.34% | 0.891 | +0.26% | 0.58 | date | 0.5649 | 0.8411 |
| V331 | leg | all | single_leg | 1 | mid_maker | holdout | 16,792 | 89.34% | 0.893 | +0.07% | 0.15 | date | 0.8788 | 0.9638 |
| V332 | leg | all | single_leg | 1 | mid_maker_AS | holdout | 16,792 | 89.34% | 0.893 | -1.46% | -3.32 | date | 0.002988 | 0.02086 |
| V333 | leg | all | single_leg | 1 | mid_exec_maker_AS | holdout | 16,792 | 89.34% | 0.890 | -1.14% | -2.59 | date | 0.01631 | 0.07943 |
| V334 | leg | w1 | single_leg | 1 | ask_taker | train | 1,963 | 90.12% | 0.907 | -0.77% | -0.78 | date | 0.4391 | 0.7531 |
| V335 | leg | w1 | single_leg | 1 | mid | train | 1,963 | 90.12% | 0.896 | +0.47% | 0.46 | date | 0.6449 | 0.8821 |
| V336 | leg | w1 | single_leg | 1 | mid_maker | train | 1,963 | 90.12% | 0.898 | +0.29% | 0.28 | date | 0.7774 | 0.9173 |
| V337 | leg | w1 | single_leg | 1 | mid_maker_AS | train | 1,963 | 90.12% | 0.898 | -2.17% | -2.21 | date | 0.02891 | 0.1201 |
| V338 | leg | w1 | single_leg | 1 | mid_exec_maker_AS | train | 1,963 | 90.12% | 0.893 | -1.63% | -1.65 | date | 0.1017 | 0.2954 |
| V339 | leg | w1 | single_leg | 1 | ask_taker | test | 11,953 | 89.03% | 0.905 | -1.57% | -3.04 | game | 0.002374 | 0.01724 |
| V340 | leg | w1 | single_leg | 1 | mid | test | 11,953 | 89.03% | 0.893 | -0.31% | -0.60 | game | 0.5516 | 0.8352 |
| V341 | leg | w1 | single_leg | 1 | mid_maker | test | 11,953 | 89.03% | 0.895 | -0.50% | -0.95 | game | 0.3403 | 0.657 |
| V342 | leg | w1 | single_leg | 1 | mid_maker_AS | test | 11,953 | 89.03% | 0.895 | -2.94% | -5.79 | game | 8.488e-09 | 1.541e-06 |
| V343 | leg | w1 | single_leg | 1 | mid_exec_maker_AS | test | 11,953 | 89.03% | 0.890 | -2.40% | -4.70 | game | 2.803e-06 | 0.0001453 |
| V344 | leg | w1 | single_leg | 1 | ask_taker | holdout | 6,754 | 89.18% | 0.906 | -1.57% | -2.50 | date | 0.02015 | 0.09375 |
| V345 | leg | w1 | single_leg | 1 | mid | holdout | 6,754 | 89.18% | 0.895 | -0.33% | -0.51 | date | 0.6142 | 0.8801 |
| V346 | leg | w1 | single_leg | 1 | mid_maker | holdout | 6,754 | 89.18% | 0.896 | -0.51% | -0.80 | date | 0.4321 | 0.7505 |
| V347 | leg | w1 | single_leg | 1 | mid_maker_AS | holdout | 6,754 | 89.18% | 0.896 | -2.95% | -4.74 | date | 8.852e-05 | 0.001484 |
| V348 | leg | w1 | single_leg | 1 | mid_exec_maker_AS | holdout | 6,754 | 89.18% | 0.891 | -2.41% | -3.86 | date | 0.0008054 | 0.007309 |
| V349 | leg | w2 | single_leg | 1 | ask_taker | train | 2,396 | 89.98% | 0.908 | -1.00% | -1.03 | date | 0.3045 | 0.621 |
| V350 | leg | w2 | single_leg | 1 | mid | train | 2,396 | 89.98% | 0.896 | +0.33% | 0.34 | date | 0.7335 | 0.9093 |
| V351 | leg | w2 | single_leg | 1 | mid_maker | train | 2,396 | 89.98% | 0.898 | +0.15% | 0.16 | date | 0.8754 | 0.9638 |
| V352 | leg | w2 | single_leg | 1 | mid_maker_AS | train | 2,396 | 89.98% | 0.898 | -2.02% | -2.10 | date | 0.03776 | 0.1428 |
| V353 | leg | w2 | single_leg | 1 | mid_exec_maker_AS | train | 2,396 | 89.98% | 0.894 | -1.57% | -1.63 | date | 0.1048 | 0.3018 |
| V354 | leg | w2 | single_leg | 1 | ask_taker | test | 19,327 | 89.23% | 0.907 | -1.62% | -3.91 | date | 0.0002354 | 0.003052 |
| V355 | leg | w2 | single_leg | 1 | mid | test | 19,327 | 89.23% | 0.894 | -0.17% | -0.41 | date | 0.6834 | 0.894 |
| V356 | leg | w2 | single_leg | 1 | mid_maker | test | 19,327 | 89.23% | 0.895 | -0.36% | -0.85 | date | 0.3976 | 0.711 |
| V357 | leg | w2 | single_leg | 1 | mid_maker_AS | test | 19,327 | 89.23% | 0.895 | -2.21% | -5.36 | date | 1.392e-06 | 8.419e-05 |
| V358 | leg | w2 | single_leg | 1 | mid_exec_maker_AS | test | 19,327 | 89.23% | 0.892 | -1.88% | -4.55 | date | 2.7e-05 | 0.0006126 |
| V359 | leg | w2 | single_leg | 1 | ask_taker | holdout | 12,165 | 89.31% | 0.908 | -1.64% | -3.42 | date | 0.002317 | 0.01716 |
| V360 | leg | w2 | single_leg | 1 | mid | holdout | 12,165 | 89.31% | 0.895 | -0.17% | -0.34 | date | 0.7358 | 0.9093 |
| V361 | leg | w2 | single_leg | 1 | mid_maker | holdout | 12,165 | 89.31% | 0.896 | -0.35% | -0.72 | date | 0.4791 | 0.7905 |
| V362 | leg | w2 | single_leg | 1 | mid_maker_AS | holdout | 12,165 | 89.31% | 0.896 | -2.11% | -4.36 | date | 0.0002272 | 0.003052 |
| V363 | leg | w2 | single_leg | 1 | mid_exec_maker_AS | holdout | 12,165 | 89.31% | 0.894 | -1.81% | -3.75 | date | 0.00105 | 0.0093 |
