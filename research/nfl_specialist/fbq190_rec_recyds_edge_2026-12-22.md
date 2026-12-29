# NFL FBQ-190 receptions + receiving yards: real-ask edge audit (NS-3)

NFL Specialist, Tue Dec 22 2026, ~10:30 PM PT. Everything here was read-only. The live DBs were opened only through `file:...?mode=ro`. No protected process or tracked source file was touched, and nothing was bet or sent.
Scripts and outputs: `research/nfl_specialist/fbq190_work/`. Scratch copies, including the nflverse week-15 stats download, are in `/workspace/nfl_fbq190/`.

## Bottom line
- **The correlation is real and reproduces exactly.** I recomputed FBQ-190's NFL rec+recyds numbers from its own panel and matched them to 3 decimals (section 1).
- **On real Kalshi asks, a 2-leg same-player combo priced at the product of the two asks would have been strongly +EV on main lines.** Across weeks 8–15 (1,112 player-games, 91 games):
  - OO hit 38.3% against a mean ask product of 0.2434, for **+45.9% ROI after the taker fee**.
  - UU hit 42.9% against 0.2711, for **+47.4% ROI**.
- **But that edge is not shown to be executable.**
  - No 2-leg (or other small) same-player rec+recyds combo quote or fill exists anywhere in our records.
  - Kalshi did accept same-player rec+recyds legs together, but only inside 22–150-leg combos.
  - Those big combos filled at 0.010–0.688 of the posted multiple. That is far below the ~0.63 break-even H for main-line pairs, though the haircut can't be split out per pair.
  - So the edge depends entirely on whether Kalshi's combo makers price the same-player correlation into a 2-leg quote. That needs a quote-only RFQ on a 2-leg pair, which I did not send.
- **The high-hit-rate version does not hold up.** Soft UU pairs (both legs' side ask ≥0.75, one safest pair per player-game) hit 92.7%, but the ask product was 0.9489. ROI was **−3.3%** (game-clustered CI −4.9% to −1.7%). Soft OO pairs were +4.3% with a CI that crosses 0.
- **The projection-bug fix is only partly verified.** The input fix shows up in the Dec 10 and Dec 17 forecasts. The calibration layer was never served. There are no graded NFL props for Dec 13–15 or for week 15. The gate log doesn't exist.

## 1. What FBQ-159 and FBQ-190 actually found

### FBQ-190 (`research/freebuff_runs/fbq190_correlated_core_maker_breakeven.md`, Dec 21)
NFL panel: `fs_nfl_contracts_features.parquet`, main lines only (`modal==True`). Leg prices are **book no-vig probabilities, not Kalshi asks**. Folds are F1 = 2024 season and F2 = 2025 season, with Nov 28–29 excluded.

| Core | Fold | n | J_model [gid CI] | J_freq | ROI @ H_obs (taker) | BH q | H*_taker | H*_maker |
|---|---|---|---|---|---|---|---|---|
| rec+recyds OO | F1 | 2,116 | 1.553 [1.468, 1.636] | 1.604 | +41.4% | 0.0038 / 0.0040 | 0.679 | 0.661 |
| rec+recyds OO | F2 | 2,355 | 1.548 [1.466, 1.633] | 1.690 | +40.8% | 0.0038 / 0.0040 | 0.682 | 0.664 |
| rec+recyds UU | F1 | 2,116 | 1.605 [1.534, 1.681] | 1.557 | +46.3% | 0.0038 / 0.0040 | 0.655 | 0.639 |
| rec+recyds UU | F2 | 2,355 | 1.695 [1.608, 1.774] | 1.561 | +54.6% | 0.0038 / 0.0040 | 0.619 | 0.604 |

Definitions:
- J_model = joint hit rate / mean(product of no-vig leg probabilities).
- H = all-in combo multiplier / posted multiplier, so cost = product / H.
- H* is the lowest H at which ROI is still 0.

Caveats FBQ-190 states itself:
- H_obs for 2 legs is **0.983, from a single K=2 fill**. I checked `rfq_fills.csv`: that fill is the Dec 3 `QDa` ticket, a 2-leg college-basketball spread+total combo, not an NFL or same-player pair.
- No forward real-ask check was run.
- Cross-side controls (OU/UO) have J < 1.

My reproduction (`fbq190_work/hist_repro.py`):

| Season | OO n | OO J_model | OO hit | UU n | UU J_model | UU hit |
|---|---|---|---|---|---|---|
| 2023 (train) | 1,883 | 1.6918 | 0.4180 | 1,883 | 1.5276 | 0.3866 |
| 2024 (F1) | 2,116 | 1.5530 | 0.3847 | 2,116 | 1.6051 | 0.4050 |
| 2025 (F2) | 2,355 | 1.5476 | 0.3800 | 2,355 | 1.6951 | 0.4314 |

### FBQ-159 (`research/freebuff_runs/fbq159_nfl_pass_stack_and_gamescript_copula_vs_rfq_tax.{md,json,py}`, Dec 17)
- Reported: archetype (a), same-player receptions + receiving yards, lift ≈ **1.59**. It clears the 1.135 RFQ-tax hurdle, but **BH q = 1.0**, so the verdict is DEPLOYABLE FIX, not EDGE.
- **Do not rely on FBQ-159's numbers.** They show signs of a broken computation:
  - `lift_train` equals `lift_test` exactly (1.5916532544481554) for a_OO and a_UU in both folds.
  - a_OO and a_UU are identical.
  - `n_train` is 32,524.
  - The date-clustered CIs are NaN.
  - The code builds one frame and returns it for both `a_OO` and `a_UU`, with the comment "yA/yB vary across rows".
- The J = 1.55–1.70 and BH q = 0.004 figures come from **FBQ-190**, not FBQ-159.

## 2. Availability on Kalshi
- **Both legs exist for the same player.** `master.db` `quotes` (book=Kalshi, league=nfl) holds:
  - `PROP:player_receptions`: 411,984 rows
  - `PROP:player_reception_yds`: 639,786 rows
  - Both run from Oct 28 to Dec 21 4:35 PM PT, across 91 events (weeks 8–15).
  - `quotes.price` is the side ask: over ask + under ask averages 1.0125 (receptions) and 1.0137 (receiving yards), and is never below 1.01.
- **Series names** (from combo receipts): `KXNFLREC`, `KXNFLRECYDS`, plus the Protected variants `KXNFLRECPROT` and `KXNFLRECYDSPROT`.
- `pm.db` `pm_markets` holds only Kalshi NFL passing props, spreads, totals and moneylines, with no receptions or receiving-yards tickers. `snapshots.db` `kalshi_ladder_snapshot` has 0 rows.
- **Kalshi allows the two legs in one combo.** In `data/real_kalshi_combos.jsonl`, 13 tickets contain at least one same-player rec+recyds pair, covering 31 pair instances. They are listed in `fbq190_work/pairs_in_combos.out`.
  - Oct 25: one 31-leg ticket.
  - Dec 21: NE@KC tickets.
  - Dec 22: D22_LOCK tickets for Dec 25 games.
  - **The smallest of these tickets has 22 legs.** No 2-leg same-player combo was ever quoted or filled.
- **Combo pricing on those tickets:** filled all-in multiple / posted multiple ranged from 0.0096 (D21_P90_YN_1000, 150 legs) to 0.6884 (D22_LOCK_100, 36 legs). This is ticket-level. It can't be attributed to the pair, but it shows big-combo haircuts that swamp a per-pair lift.
- Some pairs mix Protected and standard contracts, or pair YES with NO. For example, D22_LOCK_100 has Burden `KXNFLREC-26DEC25GBCHI-CHILBURDEN10-7` NO at 0.80 with `KXNFLRECYDS-26DEC25GBCHI-CHILBURDEN10-30` YES at 0.80, a cross-side pair. FBQ-190's cross-side controls have J < 1. Protected contracts settle differently on early exits (FBQ-184).

## 3. Real-ask test on 2026 Kalshi prices (forward of FBQ-190's 2023–2025 seasons)
Method (`fbq190_work/build_pairs.py`, `grade_main.py`):
- For each event and market, take the last pregame Kalshi snapshot.
- Main line = the rung whose no-vig P(over) is closest to 0.50.
- Pair receptions and receiving yards for the same player and game.
- Outcomes come from nflverse `stats_player_week_2026` (downloaded tonight; it includes week 15).

Sample:
- 1,122 same-player main-line pairs.
- 47 players had no stats row but did play snaps; these were graded as 0 catches and 0 yards.
- 10 pairs had no stats row and no snaps. They were treated as DNP/void and dropped.
- That leaves **1,112 graded pairs in 91 games**.

Naive combo cost = product of the two side asks. Taker fee = ceil(0.07·c·(1−c)·100)/100 per $1-payout contract.

| Set | Pair | n | Joint hit | Mean ask product | J vs ask | ROI after taker fee | Game-clustered 95% CI | Break-even H |
|---|---|---|---|---|---|---|---|---|
| All, wk 8–15 | OO | 1,112 | 0.3831 | 0.2434 | 1.574 | **+45.9%** | +34.1% to +57.5% | 0.635 |
| All, wk 8–15 | UU | 1,112 | 0.4290 | 0.2711 | 1.582 | **+47.4%** | +37.3% to +57.4% | 0.632 |
| wk 8–13 | OO | 1,044 | 0.3736 | 0.2437 | 1.533 | +42.0% | | 0.652 |
| wk 8–13 | UU | 1,044 | 0.4330 | 0.2705 | 1.600 | +49.0% | | 0.625 |
| wk 14–15 | OO | 68 (5 games) | 0.5294 | 0.2380 | 2.225 | +106.0% | | 0.450 |
| wk 14–15 | UU | 68 (5 games) | 0.3676 | 0.2803 | 1.312 | +22.4% | | 0.762 |
| Main, cross-side | OU | 1,112 | 0.0818 | 0.2572 | 0.318 | −70.5% | | |
| Main, cross-side | UO | 1,112 | 0.1061 | 0.2547 | 0.417 | −61.3% | | |

By week, every week from 8 to 15 is positive after the taker fee for both OO and UU (`fbq190_work/main_pairs_summary.csv`):
- OO taker ROI ranges from +30.2% (week 9) to +113.3% (week 15).
- UU taker ROI ranges from +18.4% (week 15) to +59.2% (week 9).

The lift measured against real asks (J ≈ 1.57–1.58) matches FBQ-190's J_model of 1.55–1.70. **The correlation is not priced into the single-leg asks.** Whether it is priced into the combo quote is still unknown.

### Worked examples: NE@KC, Mon Dec 21 (last snapshot Dec 21, 4:34–4:35 PM PT; kickoff 5:15 PM PT)
Kalshi tickers are built from the receipt naming pattern and were not looked up individually.

| Player | Pair | Side asks | Ask product | + taker fee | All-in cost | Break-even multiple | Actual rec / yds | OO | UU |
|---|---|---|---|---|---|---|---|---|---|
| Travis Kelce | 4+ rec / 40+ yds (`KXNFLREC-26DEC21NEKC-KCTKELCE87-4` + `KXNFLRECYDS-...-40`) | 0.56 / 0.55 | 0.3080 | 0.02 | 0.3280 | 3.05x | 5 / 62 | hit | miss |
| Romeo Doubs | U2.5 rec / U24.5 yds | 0.54 / 0.46 | 0.2484 | 0.02 | 0.2684 | 3.73x | 3 / 27 | hit | miss |
| Josh Downs | U3.5 rec / U39.5 yds | 0.44 / 0.47 | 0.2068 | 0.02 | 0.2268 | 4.41x | 1 / 6 | miss | hit |

Across all 14 graded NE@KC pairs, OO hit 7 and UU hit 6. The mean ask product was 0.2533 for OO and 0.2562 for UU.

### Upcoming: Dec 25 games (from D22_LOCK receipts placed Dec 22, ~8:06–8:08 PM PT)
- Kalif Raymond `KXNFLREC-26DEC25GBCHI-CHIKRAYMOND14-2` YES 0.80 + `KXNFLRECYDS-26DEC25GBCHI-CHIKRAYMOND14-10` YES 0.80.
  - Product 0.640, plus 0.02 fee = 0.660 all-in (1.52x).
  - Historical OO rung pairs with both legs' ask in [0.70, 0.85) had J = 1.120, for +8.4% taker ROI.
- Jaxon Smith-Njigba `KXNFLRECPROT-26DEC25LARSEA-SEAJSMITHNJIGBA11-4` YES 0.93 + `KXNFLRECYDSPROT-26DEC25LARSEA-SEAJSMITHNJIGBA11-60` YES 0.82.
  - Product 0.7626, plus 0.02 fee = 0.7826 (1.28x).
  - This is a Protected contract, so the settlement differs from the standard one.
  - Rung pairs with both legs' ask ≥0.85 had J = 1.018 and −0.7% taker ROI, so there is no edge at this price level.

### Alt-rung and high-hit variants (`rung_pairs_summary.csv`, `dedupe_summary.csv`)
Rung pairs overlap heavily within a player-game.

| Bucket (both legs' side ask) | OO n | OO J | OO taker ROI | UU n | UU J | UU taker ROI |
|---|---|---|---|---|---|---|
| [0, 0.30) | 21,217 | 3.022 | +85.6% | 1,558 | 3.612 | +187.4% |
| [0.30, 0.50) | 2,294 | 1.765 | +63.0% | 1,797 | 1.899 | +75.4% |
| [0.50, 0.70) | 1,643 | 1.396 | +32.2% | 2,031 | 1.438 | +36.2% |
| [0.70, 0.85) | 982 | 1.120 | +8.4% | 2,077 | 1.124 | +8.8% |
| [0.85, 1.01) | 199 | 1.018 | −0.7% | 11,475 | 1.001 | −1.3% |

One pair per player-game:

| Rule | Pair | n | Joint hit | Ask product | J [CI] | Taker ROI [CI] |
|---|---|---|---|---|---|---|
| Safest pair, both ≥0.75 | OO | 465 | 0.7785 | 0.7266 | 1.071 [1.015, 1.123] | +4.3% [−1.1%, +9.3%] |
| Safest pair, both ≥0.75 | UU | 1,102 | 0.9265 | 0.9489 | 0.976 [0.960, 0.993] | **−3.3% [−4.9%, −1.7%]** |
| Product closest to 0.50 | OO | 1,112 | 0.5090 | 0.4031 | 1.263 | +20.5% [+13.0%, +27.7%] |
| Product closest to 0.50 | UU | 1,112 | 0.5531 | 0.5005 | 1.105 | +6.3% [+0.7%, +12.2%] |

The correlation lift is largest near 50/50 main lines and long-shot alt overs. It disappears for soft high-probability unders, where the vig and fee eat it. **"High hit rate" and "edge" do not come together here.**

### Break-even for the combo quote
If a 2-leg combo is quoted at cost c, it breaks even when c plus the fee equals the joint hit rate.
- Main OO: break-even all-in cost ≈ 0.383, which is H ≈ 0.635 of the ask product.
- Main UU: ≈ 0.429, H ≈ 0.632.
- If makers price the pair at its true joint probability, the edge is gone. If they price near the product (H ≈ 0.95–0.98, as in the single generic 2-leg fill), most of the edge survives.

## 4. Dabble vs Kalshi
- `dabble_board.db` has NFL receptions (4,863 rows) and reception_yds (10,777 rows), but only through Nov 17.
- 175 player-games in weeks 8–10 have both a Dabble line and a Kalshi main line (`dabble_compare.csv`).
  - Dabble receptions lines matched the Kalshi main line 82.9% of the time. Receiving-yards lines matched only 17.1%, because Dabble's yards lines differ from the Kalshi rung nearest 50/50.
  - Dabble overround (1/over + 1/under) is about 0.9997 for receptions and 0.9974 for yards, against about 1.013–1.015 on Kalshi.
  - On Dabble's own lines the pair lift is also present: OO J = 1.509, UU J = 1.928.
- **But Dabble is a pick'em with fixed multipliers, and the standing Dabble rules say "no repeated players" on a slip.** A same-player rec+recyds entry is therefore not a usable Dabble construction under current rules. I found no Dabble same-player combo pricing data.
- Kalshi is the only venue where this pair can be combined, through RFQ combos.

## 5. Did the projection-bug fix resolve weeks 14–16?
- **Root cause (Issues Bot, Dec 8):** stale snap counts were filled with 0, which pulled receptions projections down to about 0.55x the season average.
- **`scripts/nfl_predict_gated.py` (commit `73a6955b1`, Dec 8 4:33 PM PT)** refreshes the inputs, checks freshness and aborts if they are stale. It writes aborts to `data/logs/issues_nfl_gate.log`.
  - **`data/logs/issues_nfl_gate.log` does not exist today.** `data/logs/` holds only capture and CBB logs.
  - The Dec 16 recheck says the log then held one gate line, a Dec 8 dry run. That log has since disappeared.
- **Callers:**
  - `app.py:917` still calls `models/v2/nfl/predict_daily.py` directly.
  - `scripts/weekend_football_slate.py` was repointed to the gate with `--no-refresh` (`a54ac03b6`).
  - crontab is not installed.
- **Inputs are stale now:**
  - `data/raw/nfl_v2/snap_counts_2026.csv` reaches week 14.
  - `data/raw/nfl_week_2026.csv` reaches week 14.
  - `INPUTS_CHECK.json` was last checked Dec 15 9:11 PM PT.
  - nflverse itself has week-15 stats (my download tonight).
  - For a week-16 slate the gate needs inputs through week 15, so a refresh has to run first.
- **Forecast quality:**
  - `data/predictions/nfl_2026-12-10.json` has snap3 = 0 on 0.0% of rows, and pbp_available = 1.
  - `nfl_2026-12-17.json` (week 15 Thursday SF@LAC only) has snap3 = 0 on 1.7% of rows, and pbp_available = 1.
  - So the input fix is visible in the served forecasts.
- **No forecast exists** for Dec 13–15, Dec 18–21, or any Dec 24+ date.
- **Calibration layer:** `scripts/nfl_props_fixed.py` has never produced output (`nfl_prop_calib_fix/out` doesn't exist), and the `leg_floor` patch was not applied.
- **Grading:**
  - Issues' Dec 16 recheck found no graded NFL props for Dec 13–15. Its week-14 substitute (Dec 10, 33 Dabble legs) had Brier 0.2727 served vs 0.2557 fixed vs 0.2494 market.
  - `pick_log` NFL reception/receiving-yards rows: Dec 11 (week 14) had 1 leg at model ≥0.80; Dec 17 (week 15) had 1. None of the Dec 17 rows are graded.
  - **Weeks 14–16 calibration is therefore not verified out of sample.**

## 6. Weekly audit status, Dec 8–16, and readiness for the Christmas slate
- `research/nfl_specialist/` holds only the Dec 8 deliverables: `CHECKLIST.md`, `calibration_audit_2026-12-08.md`, the audit scripts and `audit_out/`. They were committed as `9539d689c`.
- Nothing was added for the week-15 or week-16 slates. Chief of Staff's OPEN_ITEMS notes the NFL Specialist was "6.5d quiet (missed Week 16 ...)".
- **Week numbering:** `data/raw/nfl_games.csv` puts **Dec 24–28 in NFL week 16** and week 17 on Dec 31–Jan 4. The "Week 17 (Dec 25–28)" label in the request matches week 16 in the schedule file.

Week 16 schedule (gametime is ET; PT is 3 hours earlier):

| Day | Game | ET | PT | ESPN id |
|---|---|---|---|---|
| Thu Dec 24 | HOU @ PHI | 20:15 | 5:15 PM | 401873140 |
| Fri Dec 25 | GB @ CHI | 13:00 | 10:00 AM | 401873141 |
| Fri Dec 25 | BUF @ DEN | 16:30 | 1:30 PM | 401873142 |
| Fri Dec 25 | LA @ SEA | 20:15 | 5:15 PM | 401873143 |
| Sat Dec 26 | CIN @ IND | 16:30 | 1:30 PM | 401873145 |
| Sat Dec 26 | WAS @ MIN | 20:00 | 5:00 PM | 401873147 |
| Sun Dec 27 | TB @ ATL, CLE @ BAL, LAC @ MIA, ARI @ NO, NE @ NYJ, CAR @ PIT | 13:00 | 10:00 AM | 401873146, 149, 150, 148, 151, 144 |
| Sun Dec 27 | TEN @ LV | 16:05 | 1:05 PM | 401873152 |
| Sun Dec 27 | SF @ KC | 16:25 | 1:25 PM | 401873153 |
| Sun Dec 27 | JAX @ DAL | 20:20 | 5:20 PM | 401873154 |
| Mon Dec 28 | NYG @ DET | 20:15 | 5:15 PM | 401873155 |

Readiness:
- **Kalshi week-16 rec/recyds legs are listed.** The D22_LOCK receipts from Dec 22 evening carry Dec 25 tickers.
- But `master.db` quotes stop at Dec 21 4:36 PM PT, and `events` lists only HOU@PHI among upcoming NFL games. So the checklist's real-ask and >10-point gap checks for Dec 25–28 need a fresh capture.
- Before any NFL forecast, the inputs must be refreshed: snaps and weekly stats are at week 14, and week 15 is needed.

## 7. Recommended next steps (paper / quote-only; no bets)
1. Get a **quote-only 2-leg RFQ** for several same-player main-line OO and UU pairs on the Dec 24–28 slate, and log quoted price vs ask product. This is the one missing number. It decides whether H > 0.63. Sending RFQs is an external action, so it needs the owning bot or approval.
2. Keep NFL rec+recyds pairs out of big parlays as an "edge" source until (1) is measured. The ticket-level haircuts on 22–150-leg tickets are far below 0.63.
3. Don't use soft UU pairs (both ≥0.75) as a high-hit-rate core. They were −3.3% after the fee.
4. Refresh the NFL inputs and confirm the gate log is written before the week-16 forecasts.
5. Creative construction ideas to test, not promote:
   - A 2-leg main-line OO or UU core as a stand-alone small ticket.
   - Stacking cores only across different games, which SLQ-013 found fragile once H_core ≤ 0.75.
   - Avoid cross-side same-player pairs (J 0.32–0.42) and mixed Protected/standard pairs.
