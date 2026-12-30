# FBQ-945 — 16-leg Dabble slips versus Kalshi combos: correlated blocks, flex payouts and venue choice

**Verdict: NO EDGE.** Confidence: moderate-high against EDGE for matched 16-leg Dabble Hedge slips built from near-even historical NCAAB game contracts; low-moderate for the actual Dabble correlated same-game multiplier and for the real Kalshi 16-leg combo market.

**Strongest counterargument first:** the market vig/fee and Dabble's own 16-leg Hedge table already dominate any block-correlation lift. The published 16-leg Hedge table needs a per-leg hit probability of **52.92%** to break even, while our matched consensus near-even legs average roughly 50%; even with two positive same-game blocks the model expected standard-table payout is **0.774x per $1 stake**, still below 1. The real 16-leg Kalshi combo market is thin in local logs (12 real-priced combos, 10 dates; all 12 lost because all-or-nothing requires 16/16 hits), and Dabble's actual correlated same-game multiplier is unpublished and was unavailable for every logged slip. Any real-world haircut can only reduce the Dabble returns modeled here.

## Preregistered primary test

Registered in the script before scoring (`PREREGISTRATION` in `fbq945_strat_dabble16_vs_kalshi_correlated_blocks.py`):

- **Primary cell:** historical OOS fold **H2** (train through 2024-25 -> test 2025-26): mean realized Dabble 16-leg Hedge ROI of matched slips with **2 positive same-game moneyline+spread blocks** minus the price-matched **0-block placebo** ROI.
- **Both directions tested:** positive block = partner side with the higher train-estimated same-game pair lift; negative block = lower lift. Historical pair types were fixed structurally in fold H1 (no 2023-24 NCAAB game contracts for fitting): same-side moneyline+spread is positive, opposite-side is negative.
- **Matched design:** each ET date contributes 16 legs from 16 distinct games for the 0-block slip; 1-block adds a same-game moneyline+spread partner in one game and drops a price-matched leg from another game; 2-block does that in two games and drops two price-matched legs. The 0-block slip is the price-matched placebo.
- **No benchmark abuse:** all ROI/cost uses real-vig consensus/book rows (`price_source` not `translated_main_fair`) or real Kalshi asks. The constructed Kalshi combo price uses the median markup over real 16-leg combos (1.152 from 7 complete-ask combos) and is **diagnostic only**, not an executable SGP quote.

## Data, coverage and fixed split

- Parent reports read: FBQ-936 (INCONCLUSIVE, NHL PP1 lift), FBQ-923 (NO EDGE, same-player RFQ haircut), FBQ-FS-20261228-1901-0035 (positive-correlation stacks not promoted), plus FBQ-621, FBQ-180, DISC-003 context.
- Payout source verified from `dabble_payouts.py`, `data/dabble_payouts.json` and `docs/DABBLE_PRICING.md`:
  - 16-leg All-In table is **absent**; 16-leg Hedge table is `0 misses 10000x`, `1:250x`, `2:20x`, `3:8x`, `4:3x`, `5:1x`, `6:0.5x`, 7+ misses 0x.
  - Rules: `min_teams=2`, `one_stat_per_player=true`, `hedge_only_from=13`, `max_legs=16`, `void_reduces_leg_count=true`.
  - Source is the Oct-20-2026 saved Help Center table, not in-app verified. It states that correlated same-game combos change the betslip multiplier, which always wins. The 3 logged real Dabble 16-leg entries show saved multipliers 1000, 1000 and 2500 versus the 10000 table all-hit; the Dec-29 local summary has 118 slips (97 hedge), 0 with `actual_return_x`. Thus all Dabble ROI results below are **standard-table best-case**; correlated haircuts and actual returns are unavailable.
- Historical matched-slate pool: `research/runpod_gpu/payload/fs_parlay_legs.parquet` filtered to `price_source='book_game_contract'` (NCAAB real-vig book game contracts; `translated_main_fair` excluded), `hit in {0,1}`, `fair 0.30-0.70`, `ask 0.30-0.80`, `ask-fair <= 0.05`: **57,010 rows**, 2024-25 (151 dates, 115 with >=16 games and >=2 block-capable games) and 2025-26 (147 dates, 111 eligible).
  - Fixed split: H1 = train 2023-24 -> test 2024-25. The 2023-24 file has no NCAAB game contracts and NBA+NFL+NHL combined dates peak below 16 games, so a clean 0-block 16-distinct-game slate cannot be built in 2023-24; H1 therefore uses a structural prior (same-side positive/opposite negative) and lift=1 for expected payout, while its realized OOS ROI is evaluated. H2 = train 2024-25 -> test 2025-26, with pair lifts fitted on 2024-25 only.
  - Fitted 2024-25 lifts: `ml_NO_sp_NO 1.503`, `ml_YES_sp_YES 1.355`, `ml_YES_sp_NO 0.664`, `ml_NO_sp_YES 0.471`. Pooled 2024-25+2025-26: 1.549 / 1.387 / 0.613 / 0.451.
- F3 Dec-2026 secondary execution panel built from the **full** `research/model_continuous/quote_time_log/log/*.parquet` snapshots (closest to T-60, 50-70 min window) joined to `research/forward_tracker/results.jsonl` (`status='finalized'`, yes/no), real `ask` with `ask_valid`, `ask>bid`, `ask-bid<=0.05`, `ask in 0.05-0.97`; UTC `game_start_utc` converted to **America/New_York ET date**. Result: **37,485 settled ticker-side rows, 19,101 distinct tickers, 20 ET dates 2026-12-03..2026-12-27** (exceeds the 15-date / 23k-leg coverage gate). NCAAB game-line blocks use markets with at least 2 sides; NBA/NHL props fill single-game slots.
  - Canonical FBQ-911 Design B folds: fold 1 train 12-03..06 -> test 12-07..13 (eligible matched-slate test dates: 12-08..13, 6 dates); fold 2 train 12-03..13 -> test 12-14..19 (panel has 12-16..18, 3 dates); fold 3 train 12-03..18 (12-19 absent) -> test 12-21..27 (12-21, 12-22, 2 dates). Total **11 eligible matched-slate test dates**, 176 slips per cell; below 15 dates for the F3 matched subset. No fitting on Nov 28-29, 2026.
- Real 16-leg Kalshi combos: `kalshi_combo_legs.parquet` has 17 combos with exactly 16 legs; 12 have real prices in `real_kalshi_combos.jsonl` across 10 placed dates; 7 have all 16 leg `side_ask` values and a real `yes_price`, giving markup `yes_price / product(leg_side_ask)` median **1.152** (values 0.887, 1.119, 1.116, 1.467, 1.752, 2.261, 1.152). Observed real combo `fees/cost` median fee-to-price ratio is **6.96%** (~0.07*(1-p)). The brief's canonical per-contract ceil fee `ceil(0.07*p*(1-p)*100)/100` is ~$0.01 for these tiny combo prices and makes combo EV ≈ -99.7%; both fee treatments are reported.
- Guardrails: no SQLite DB was opened; no translated_main_fair rows are used; no maker-ROI claim (G3 not applicable); no independent product used as an executable SGP baseline; no bets/APIs/live changes; target report/JSON checked with `git ls-files --error-unmatch` and were not git-tracked before creation.

## Methods

For each slip, hit-count distribution is convolved from single-leg Bernoulli probabilities (`fair` historical; Kalshi `mid` F3) plus pair joint distributions `P11 = clip(lift * p_i * p_j, bounds)` for the designated blocks. Realized outcomes use the actual binary `hit` of each selected leg. Dabble returns use the 16-leg Hedge table (standard, and sensitivities multiplying correlated-slip returns by lambda in {1, 0.75, 0.5, 0.25, 0.1}). Kalshi equivalent expected payout per $1 stake uses the diagnostic combo price `p_allhit_ind * 1.152` plus observed fee pattern, with the canonical ceil fee as stress; realized Kalshi all-or-nothing ROI is shown only for the 12 real-priced combos. All CIs use 600-resample cluster bootstrap by game anchor and by ET date; p-values are two-sided bootstrap; BH and Holm corrections cover all 100 ledger tests, including all feature candidates.

## Results

### 1. Matched 16-leg historical slates (NCAAB game contracts, real-vig consensus)

| Fold | Direction / blocks | n bets / dates | Realized std ROI | Game-cluster 95% CI | ET-date 95% CI | Model expected flex payout | Model Kalshi exp payout (obs fee) |
|---|---|---:|---:|---|---|---:|---:|
| H1 test 2024-25 | 0-block | 1,840 / 115 | -69.4% | [-74.5%, -63.2%] | [-75.3%, -63.0%] | 0.525 | 0.811 |
| H1 | +1 positive | 1,840 / 115 | -53.9% | [-71.2%, -22.3%] | [-71.8%, -23.9%] | 0.520* | 0.811 |
| H1 | +2 positive | 1,840 / 115 | -51.1% | [-69.3%, -18.8%] | [-69.1%, -20.9%] | 0.518* | 0.811 |
| H1 | +1 negative | 1,840 / 115 | -71.2% | [-76.3%, -65.5%] | [-76.2%, -65.8%] | 0.525 | 0.811 |
| H1 | +2 negative | 1,840 / 115 | -72.9% | [-77.1%, -68.0%] | [-77.7%, -67.6%] | 0.525 | 0.811 |
| H2 test 2025-26 | 0-block | 1,776 / 111 | -67.7% | [-73.0%, -62.5%] | [-72.8%, -62.4%] | 0.529 | 0.811 |
| H2 | +1 positive | 1,776 / 111 | -50.0% | [-68.4%, -19.0%] | [-68.6%, -19.8%] | 0.634 | 1.161 |
| H2 | +2 positive | 1,776 / 111 | **-21.5%** | **[-63.7%, +32.2%]** | **[-62.2%, +32.1%]** | **0.774** | 1.660 |
| H2 | +1 negative | 1,776 / 111 | -69.0% | [-74.9%, -63.3%] | [-74.4%, -62.8%] | 0.419 | 0.464 |
| H2 | +2 negative | 1,776 / 111 | -70.9% | [-76.0%, -65.9%] | [-75.5%, -66.4%] | 0.340 | 0.263 |

\*H1 expected payout uses the structural prior lift=1 (no 2023-24 NCAAB game-contract training data). Realized H1/H2 outcomes use actual hits.

- **Preregistered primary cell (H2, +2 positive vs 0-block placebo):** paired realized ROI difference **+46.1pp** (game CI [+6.8pp, +98.5pp], ET-date CI [+5.4pp, +98.3pp], p=0.0017, BH q=0.0030, **Holm q=0.167**); absolute ROI is **-21.5%** (p=0.35) with both CI lower bounds far below zero. The positive-block contrast improves relative payout versus the 0-block placebo (consistent positive sign in H1 +18.3pp), but absolute ROI remains negative and the primary absolute-ROI test has BH q=0.416, Holm q=1.0. The heavy-tail 16-leg payouts (rare 250x/10000x tiers) make realized ROI noisy; the model expected standard payout is still only 0.774x per $1 at +2 positive blocks, below the 1.0 break-even and before any correlated same-game haircut.
- **Hypothesis direction (“Dabble changes more than Kalshi”):** At the fixed independent-product Kalshi benchmark, **Kalshi's expected payout is more sensitive to blocks than Dabble's flex payout**: H2 +2 positive changes Dabble expected flex by +0.245 (0.529 -> 0.774) but changes Kalshi expected payout by +0.841 (0.811 -> 1.660; difference-in-differences -0.604, CI [-0.612, -0.596]); negative blocks show the reverse sign but again Kalshi moves more (DiD +0.360) because all-or-nothing depends on the joint 16/16 event while flex also pays partial tiers. If Kalshi RFQ reprices blocks fully to fair, Kalshi EV stays near the markup/fee cost (~-19% under observed combo fee; ~-99.7% under canonical ceil fee) while Dabble's fixed table still stays below 1. So neither mechanism gives positive EV to Dabble flex in this matched near-even pool.

### 2. F3 Dec-2026 secondary execution check (real Kalshi asks, canonical folds)

| Direction / blocks | n bets / dates | Realized std ROI | Game-cluster 95% CI | ET-date 95% CI | Model expected flex payout | Model Kalshi exp payout (obs fee) |
|---|---:|---:|---|---|---:|---:|
| 0-block | 176 / 11 | -72.4% | [-83.5%, -59.0%] | [-83.3%, -59.4%] | 0.592 | 0.811 |
| +1 positive | 176 / 11 | -77.8% | [-85.8%, -69.1%] | [-85.8%, -68.7%] | 0.635 | 0.938 |
| +2 positive | 176 / 11 | -76.7% | [-85.9%, -67.5%] | [-85.2%, -67.0%] | 0.670 | 1.072 |
| +1 negative | 176 / 11 | -68.5% | [-82.4%, -53.2%] | [-82.4%, -53.4%] | 0.553 | 0.710 |
| +2 negative | 176 / 11 | -67.9% | [-81.3%, -53.9%] | [-83.8%, -48.3%] | 0.517 | 0.627 |

All F3 matched cells lose badly and all model expected flex payouts are below 1.0. F3 matched-slate coverage is only 11 test dates because requiring 16 distinct games and ≥2 same-game block-capable games on each date excludes Dec 23/25/26/27 (few games or no NCAAB game lines); the underlying F3 leg panel itself passes the 15-date/23k-leg coverage gate (20 dates, 37,485 rows). F3 pair lifts fitted on fold-train dates (356 / 920 / 1,074 pairs) did not generalize to better calibration: F3 pooled pair-model delta Brier **+0.00531** and delta log-loss **+0.01289** versus market independence (negative would be better), whereas H2 delta Brier was **-0.01484** and delta log-loss **-0.04191** versus consensus-fair independence. The model therefore fails the calibration gate on the F3 Kalshi-mid side; exact B1_market_close and real Kalshi 16-leg combo mids are not available for a complete Brier/log-loss comparison.

### 3. Real 16-leg Kalshi combos (descriptive real-price venue evidence)

- 17 settled combos with exactly 16 legs; none went 16/16. Hits ranged 9-15 (misses 1-7); 15/17 had <=6 misses (would pay under Dabble's standard Hedge table), with standard returns distribution 0x/0.5x/3x/8x/20x/250x; median 8x, mean +20.9x; max 250x (no 10000x all-hit).
- 12 combos have real `yes_price` and cost/fees; **all 12 lost** the all-or-nothing Kalshi payout -> mean realized Kalshi ROI per $1 outlay **-100%** over 10 placed dates. Real combo prices were tiny (yes_price 0.0009 to 0.243); observed fees were ~6.96% of cost, while the canonical ceil-per-contract fee would be ~$0.01 per contract and make these combos ~-99.7% EV even before outcome risk.
- The 15/17 hypothetical Dabble payouts vs 0/12 real Kalshi payouts show the fixed-table vs all-or-nothing structural difference, but these real combos were selected tickets with much higher per-leg hit rates (often 13-15/16) than our matched near-even pool; they are not a matched sample and do not establish an executable Dabble edge (especially with unknown same-game multiplier adjustments).

### 4. Feature discovery (local PBP-derived features, strict WF OOS, all in BH/Holm)

`research/feature_mart/pbp/nhl_player_toi.parquet` was verified at 801 rows / 2 ET dates (2026-03-28..29), too narrow for multi-season WF. We therefore invented four candidate variables from the verified local PBP-derived prior features in `fs_parlay_legs.parquet` (NHL `f_toi`, `f_pp_toi`, `f_pp_share`, `f_shifts`, `f_toi_trend`, `f_b2b`, `f_opp_b2b`):

1. `C1 = f_pp_share * f_toi_trend`
2. `C2 = (1 - f_b2b) * f_pp_share`
3. `C3 = (f_shifts / (|f_toi|+1)) * f_toi_trend`
4. `C4 = f_opp_b2b * f_pp_share`

WF logistic recalibration on market logit-fair plus standardized candidate, trained 2023-24 -> test 2024-25 (6,070 test rows) and trained 2023-25 -> test 2025-26 (6,186 test rows):

- Fold 1 improvements were tiny (delta Brier -7e-8 to -9.1e-7; delta log-loss -3.3e-8 to -1.9e-6), with naive bootstrap p 0.013-0.043 and BH q 0.022-0.063 but **Holm q 0.55-1.0**.
- Fold 2 did not replicate: deltas were ~0 to +1e-8 (worse); p 0.19-0.95, except C4 Brier p=0.0017 with a numerically positive (worse) delta Brier and log-loss p=0.30.
- **0/4 candidates promoted**; 0/100 ledger tests survive Holm q<=0.05 (67/100 have BH q<=0.05, mostly dominant tiny expected-payout differences and minimum bootstrap p).

## Pass/Fail Gate

| Gate condition | Result |
|---|---|
| Fee-adjusted OOS ROI at real prices > 0 | **FAIL** — primary abs ROI -21.5% (H1 -51.1%; F3 -76.7%) |
| Game-clustered 95% CI lower bound > 0 | **FAIL** — -63.7% (primary) |
| ET-date-clustered 95% CI lower bound > 0 | **FAIL** — -62.2% (primary) |
| BH q <= 0.05 | **FAIL** for absolute ROI (q=0.416); paired positive-block diff q=0.003 but that is not an absolute positive ROI |
| Holm <= 0.05 | **FAIL** — primary diff Holm q=0.167; absolute ROI Holm q=1.0; 0/100 Holm significant |
| n >= 50 bets over >= 15 ET dates | **PASS** for H1/H2 (1,776-1,840 bets, 111-115 dates); F3 matched subset 176 bets over 11 dates fails the 15-date matched subset |
| Consistent direction across full-season folds | **PASS** for the paired +2 positive diff sign (H1 +18.3pp, H2 +46.1pp), but absolute ROI negative in both |
| Model beats B1_market_close and Kalshi mid on Brier/log-loss | **FAIL / INCOMPLETE** — H2 beats consensus-fair independence (-0.0148 Brier, -0.0419 logloss) but F3 is worse than Kalshi-mid independence (+0.0053 Brier, +0.0129 logloss); exact B1 close not available |
| Price-matched placebo comparison | Done via matched 0-block slip; positive block diff beats placebo in realized ROI (BH q=0.003, Holm 0.167) but remains negative absolute EV and below 1.0 model expected payout |

**Conclusion: NO EDGE.** The historical OOS evaluation is adequately powered in bets/dates, and the best-case standard Hedge table (zero same-game haircut) still yields negative absolute ROI and model expected payout below 1.0 for every block design and both directions; the missing actual correlated multiplier would lower Dabble payouts further. F3 real-ask execution confirms negative ROI and no calibration improvement over Kalshi mid. The real 16-leg Kalshi sample (12 priced combos, 10 dates, all lost) is too small and selected to support any positive venue claim.

## Limitations

- Variable/full payout uncertainty: Dabble 16-leg All-In table is not published locally; only the 16-leg Hedge standard table exists, fetched from a saved Help Center snapshot; 0/118 logged slips have actual returns, and the 3 real 16-leg entries show 1000/1000/2500x vs table 10000x. Same-game correlated multiplier adjustments are unknown, so all Dabble ROI is an optimistic upper bound.
- Historical 2023-24 has no NCAAB game contracts and insufficient games/date for 0-block 16-distinct-game slates, so H1 uses a structural block prior and lift=1 for expected payout; H2 is the first fold with fitted NCAAB block lifts.
- Matched-slate pool uses NCAAB game contracts, not player-prop same-player pairs (illegal on Dabble for one-stat-per-player anyway); same-player RFQ/player-prop correlated blocks from FBQ-923/936 are not directly represented.
- F3 matched-slate folds have only 11 test dates (<15) and small samples (176/cell); F3 pair lift estimates have small n (356/920/1074 train pairs), and F3 uses Kalshi mid not a true B1 close.
- Constructed Kalshi combo prices are diagnostic modeled benchmarks using median markup of 7 real 16-leg combos (range 0.887-2.261), not real RFQ quotes; canonical ceil fee is catastrophic for tiny combo prices while real logged fees are ~7% of cost. No real 16-leg combo quotes exist for arbitrary matched slates; real 16-leg combos n=12 over 10 dates are selected tickets.
- No maker-ROI claim; no DB opened; no secrets read; all work files are under `research/freebuff_runs/`.

## Next branches

1. **Acquire real in-app Dabble correlated same-game payout logs and Kalshi 16-leg RFQ/combo quotes:** >=50 real matched 16-leg combos/slips over >=15 ET dates with saved adjusted multipliers, actual settlement, real combo asks/fees and B1 close. Re-run the preregistered matched positive/negative block test on those real prices; only that can decide whether the RFQ markup exceeds or trails empirical block lift.
2. **Shift the fixed-payout search to leg selection / other leg counts:** our near-even consensus legs average ~50% and fail the 52.9% 16-leg Hedge break-even even with +2 positive blocks; test whether a genuinely calibrated leg-selection model (or 13-15 leg Hedge tables where break-even/payout tiers differ) can clear its break-even after the unknown same-game haircut, with the same matched-block and clustered-bootstrap gates.

## Artifacts

- Script: `research/freebuff_runs/fbq945_strat_dabble16_vs_kalshi_correlated_blocks.py` (reruns in ~23s; reads only derived parquet/json; rebuilds F3 panel from `quote_time_log` + `results.jsonl`).
- Metrics: `research/freebuff_runs/fbq945_strat_dabble16_vs_kalshi_correlated_blocks.json`.
- Multiple-testing ledger and derived F3 panel: `research/freebuff_runs/fbq945_work/multiple_testing_ledger.csv` and `fbq945_work/f3_dec2026_legs.parquet`.
- OOS predictions CSV: **not written** because verdict is NO EDGE (kept only for EDGE/DEPLOYABLE FIX per brief).
- No intermediate raw prediction dumps; no tracked report/JSON overwritten; no git commit/push.
