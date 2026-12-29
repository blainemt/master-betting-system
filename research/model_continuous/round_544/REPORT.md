# Round 544 report — fresh un-scored residual real-Kalshi slice (served model vs near-tip ask) + served-model line-responsiveness audit

**Date:** 2026-12-26 PT (~5:10 PM PT)
**Work item:** Queue order step 5 / HARD RULE 2026-12-26 PT follow-up. With CURRENT 9 and CURRENT 10 OPEN / WAITING (no unioned historical-tier ledger; no new eligible live-clock capture), P1–P6 BLOCKED/DONE (P1 locked, not picked), the Nov 29 holdout at 0 qualifying held-out OOS, round 450 CBB sealed, and **no post-Dec-25 settled real-Kalshi data on disk** (`forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`; `chalk_capture/data/settled.jsonl` max date code `26DEC25`; Dec 26 quote snapshots are pregame only), this round found and scored a **fresh, un-scored residual settled real-Kalshi slice** in `quote_time_log` and ran an outcome-free **served-model line-responsiveness + net-lock audit**.

**Pre-registration:** [PREREG.md](PREREG.md). **Status:** PARTIAL — 3 registered looks on 1,370 exposed real-Kalshi canonical YES legs are all null; the audit confirms the new `alt_dist-v1` NFL models and the NCAAB shadow model are line-responsive and that the retired old NFL serve was the only flat model; **0 promotions, 0 production changes**.

## Strongest counterargument to this round's result (lead)

This is an **exposed diagnostic on a non-random residual subset**, not held-out OOS and not a tradable-edge test. The 1,370 tickers are the `quote_time_log` settled tickers that the **forward tracker never logged** (0 overlap with `forward_tracker/log.jsonl`; all settle in `chalk_capture` only). That selection is exactly the kind of subset that can be unrepresentative: tickers the forward tracker skipped may be lower-liquidity, differently priced, or exclude the core legs the team actually bets. Every outcome was already settled before PREREG was written (the author had file access to settlement results, although no outcome arithmetic was run before registration). Only **4 PT dates** (Dec 18, 21, 22, 23) and **91 games** support 1,370 legs that are strongly correlated within games, and 1,130 of the 1,370 legs are NBA props. The registered pooled look is null (ΔBrier +0.0040 [−0.0027, +0.0124], Holm p 0.577), and the NBA-props look only leans model-better (ΔBrier −0.0040 [−0.0094, +0.0003], Holm p 0.319) with a CI touching zero after Holm. The NCAAB descriptive gap (+0.0418 Brier on 153 legs / 45 games) is not a registered look and pools three different markets; the NFL 16-leg slice is **one game and two nested ladders** (effective n ≈ 2), so its cluster CI and p-value are undefined and not reported. The audit is outcome-free, so it is immune to outcome leakage, but the residual-slice scoring establishes no edge over any executable price (ROI at ask+ceil fee is −26.7% pooled).

## Queue and data checks

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/`.
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture; the daily reliability refresh already exists.
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Prospective post-Dec-23 shadow validation is NOT newly scoreable:** no `26DEC26` settled ticker exists on disk; Dec 25 was scored by rounds 532/534/539 and Dec 24 by round 540.
- **OPEN Scout #225 (CBB underdog cushion × prequote main-spread size) remains not scoreable:** the scout's rule needs a bookmaker prequote main spread, and no authenticated prequote bookmaker main-spread source matched to a settled exact-side Kalshi cohort with remaining family capacity exists (same blocker as round 488). The residual NCAAB spread slice has only 43 legs (below the scout's n≥1,000 kill-rule design), and `quote_time_log` `main_line_rank` is a Kalshi main line, not the bookmaker prequote main spread. No Scout #225 look was registered.
- **Fresh residual slice (0 prior exposure):** settled `quote_time_log` tickers with `game_date_pt >= 2026-12-18` and non-null served `model_p` that are **not** in `forward_tracker/log.jsonl` (0 overlap), **not** in `round_534/events_testA.csv` or `legs_testB.csv`, **not** in `round_539/legs.csv`, and **not** in `round_540/legs_dec24.csv`. Result: **1,370 tickers / 91 games / 4 PT dates** (Dec 18, 21, 22, 23); all settle in `chalk_capture`, 0 in `forward_tracker/results.jsonl`.
- `research/model_continuous/round_544/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## What was tried

Per [PREREG.md](PREREG.md), all numbers verified by [verify_round544.py](verify_round544.py): **146/146 checks PASS** ([verification.json](verification.json)). Inputs are read-only: `quote_time_log/log/snap_*.parquet`, `chalk_capture/data/settled.jsonl`, `forward_tracker/{log,results}.jsonl`, round 534/539/540 leg files, and `engine/shadow_fixes.py` fee functions.

**Cohort.** Each residual ticker gets **one canonical YES side** at the pre-declared near-tip quote row: `side == 'yes'`, `pregame == True`, `ask_valid == True`, finite `ask` and `model_p`, `5 <= minutes_to_tip <= 240`; closest to 30 minutes to tip, ties later. All 1,370 tickers have a qualifying row (0 missing). Mean `minutes_to_tip` 23.08 (min 17.04, median 23.81, max 86.86).

| Sport / market | n | games | model source |
|---|---:|---:|---|
| NBA prop_assists | 330 | 38 | `nba-p0-cv-selected|v3_glm` |
| NBA prop_points | 175 | 34 | `nba-p0-cv-selected|v3_glm_empirical` |
| NBA prop_rebounds | 237 | 37 | `nba-p0-cv-selected|v3_glm_empirical` |
| NBA prop_threes | 388 | 38 | `nba-p0-cv-selected|v3_glm` |
| NCAAB moneyline | 28 | 23 | `ncaab_shadow:cbb_track_travel_v1_2026-11-30` |
| NCAAB spread | 43 | 20 | same |
| NCAAB total | 82 | 25 | same |
| NFL spread | 9 | 1 | `game_model:v2-games-frozen:nfl:spreads:elo` |
| NFL total | 7 | 1 | `game_model:v2-games-frozen:nfl:totals:elo` |
| NHL prop_points | 71 | 7 | `nhl-p0-cv-selected|v3_glm` |

## Results — exposed real-Kalshi scoring

### Registered looks (3; Holm; positive Δ = served model WORSE than ask)

| Look | n | games | Δ | 95% game-cluster CI | raw p | Holm p |
|---|---:|---:|---:|---|---:|---:|
| `residual_all_model_minus_ask_brier` | 1,370 | 91 | **+0.004031** | [−0.002705, +0.012364] | 0.289 | 0.577 |
| `residual_all_model_minus_ask_logloss` | 1,370 | 91 | **+0.001233** | [−0.018323, +0.023507] | 0.908 | 0.908 |
| `residual_nba_props_model_minus_ask_brier` | 1,130 | 38 | **−0.004025** | [−0.009439, +0.000279] | 0.106 | 0.319 |

Pooled descriptive: Brier model **0.104981** vs ask **0.100950**; log loss model **0.329751** vs ask **0.328518**; hit **0.215328** (295/1,370), mean model **0.267669**, mean ask **0.280190**; ROI buying at ask + ceil fee **−0.267445**. All three registered looks are null after Holm; none shows a model edge over the closing ask.

### Descriptive by sport (not registered)

| Sport | n | games | dates | hit | mean model | mean ask | Brier model vs ask | ΔBrier | Δlog-loss | ROI ceil |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| NBA props | 1,130 | 38 | 4 | 0.2044 | 0.2548 | 0.2804 | 0.0993 vs 0.1034 | −0.004025 | −0.018853 | −0.3047 |
| NCAAB | 153 | 45 | 4 | 0.3268 | 0.4103 | 0.3442 | 0.1557 vs 0.1139 | **+0.041774** | +0.097287 | −0.0929 |
| NHL points | 71 | 7 | 2 | 0.1549 | 0.1184 | 0.1492 | 0.0610 vs 0.0558 | +0.005218 | −0.007914 | −0.0376 |
| NFL (old flat serve) | 16 | 1 | 1 | 0.1875 | 0.4764 | 0.2363 | 0.2132 vs 0.0064 | **+0.206825** | +0.541848 | −0.2386 |

- **NCAAB (descriptive):** cluster CI on ΔBrier [+0.00987, +0.07146], raw p 0.009 (not a registered look). By market: moneyline n=28 +0.00151; spread n=43 +0.02481; total n=82 **+0.06442** (mean model 0.4973 vs mean ask 0.3723, hit 0.3659). The served NCAAB shadow model was worse than the closing ask on this residual slate, driven by totals and spreads.
- **NFL (descriptive):** the 16 legs are the old flat `v2-games-frozen` serve on one game (Dec 21, 9 spread + 7 total rungs). Mean model 0.4764 vs mean ask 0.2363, hit 3/16 = 0.1875. Because there is **1 game cluster**, the registered-style cluster bootstrap CI and p are undefined and are reported as `None` in `result.json`; treat this as a fresh-game replication of round 540's flat-serve failure, not an inferential result.
- **NBA props by market (descriptive):** assists n=330 ΔBrier +0.00047 / ΔLL −0.00310; points n=175 −0.00238 / −0.00488; rebounds n=237 −0.00640 / −0.02840; threes n=388 −0.00714 / −0.03272. Every market's Brier change is within ±0.008.
- **By date (descriptive):** Dec 18 n=257 ΔBrier −0.00635; Dec 21 n=383 +0.01229; Dec 22 n=59 −0.00137; Dec 23 n=671 +0.00377. Mixed signs, no date-stable edge.
- **Ask buckets (descriptive):** `[0,.2)` n=764 hit 0.0301 vs model 0.0499 vs ask 0.0581 (ΔBrier +0.00633); `[.2,.4)` n=144 0.1667 vs 0.3747 / 0.3223 (+0.02405); `[.4,.6)` n=242 0.3264 vs 0.4772 / 0.4901 (−0.00983); `[.6,.8)` n=119 0.6303 vs 0.5664 / 0.6621 (+0.00886); `[.8,1]` n=101 0.9307 vs 0.9086 / 0.9475 (−0.01435).

## Outcome-free served-model audit (descriptive)

Population: the 536 `quote_time_log` snapshot files recorded in `result.json` (`snap_20261203T0610Z.parquet` … `snap_20261227T0040Z.parquet`; PREREG noted 535 files and the live logger appended one snapshot during the round; the recorded file list fixes the audit population). No outcomes used.

### Within-ladder line slopes (NCAAB/NFL spread & total YES rows, ≥3 distinct lines)

| Sport | Market | Model source | Groups | Rows | Median model slope /pt | Median ask slope /pt | Median `model_p` span | Wide (≥10pt) ladders with span < 0.05 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| NCAAB | spread | `ncaab_shadow` | 22,715 | 174,007 | **−0.02061** | −0.01875 | 0.499 | 1.43% |
| NCAAB | total | `ncaab_shadow` | 14,296 | 220,122 | **−0.01903** | −0.01935 | 0.799 | 0.0% |
| NFL | spread | old `v2-games-frozen` | 2,742 | 35,255 | **−0.00433** | −0.02395 | 0.065 | 0.0% |
| NFL | total | old `v2-games-frozen` | 1,371 | 26,049 | **−0.00144** | −0.02383 | 0.061 | 0.0% |
| NFL | spread | new `alt_dist-v1` | 38 | 513 | **−0.02046** | −0.02063 | 0.398 | 0.0% |
| NFL | total | new `alt_dist-v1` | 136 | 2,584 | **−0.02334** | −0.02398 | 0.880 | 0.0% |

- The **old NFL `v2-games-frozen` serve** is the only flat model: spread `model_p` spans a median 0.065 over wide ladders (slope −0.00433 vs ask −0.02395; 5.5× too shallow), total spans 0.061 (slope −0.00144 vs ask −0.02383; 16.5× too shallow). It covered snapshots from 2026-12-03T06:18Z to **2026-12-26T17:05Z**, with `model_p` ranges 0.3734–0.5366 (spread) and 0.4173–0.5571 (total) and **20,722/35,255 (58.78%)** and **14,268/26,049 (54.77%)** YES rows off the same-snapshot ask by more than 0.20.
- The **new `alt_dist-v1` models** (from 2026-12-26T18:38Z) are line-responsive with slopes nearly equal to the market's: spread −0.02046 vs ask −0.02063 (off-ask >0.20 on 6/513 = 1.17%), total −0.02334 vs ask −0.02398 (off-ask 0/2,584). This reproduces round 540's boundary on 536 snapshots with a team-split spread grouping.
- The **NCAAB shadow model** (`ncaab_shadow:cbb_track_travel_v1_2026-11-30`) is also line-responsive: spread and total median slopes within ~0.002 of the ask, median spans 0.50/0.80, and ≤1.43% of wide ladders have a span below 0.05.
- Other served model sources (off-ask >0.20 share): NBA props 0.88–2.88%; NHL points 0.29%; NCAAB moneyline 12.15%; NFL moneyline (`v2-games-frozen:nfl:h2h:glm`, 3,014 rows, no ladder) 4.98%, `model_p` range 0.132–0.868.
- **Net-lock scan (hidden-lock / negative-arb check):** across **1,550,745** snapshot-ticker pairs with finite `yes_ask`, `no_ask`, `yes_bid`, `no_bid`, **0** had `yes_ask + no_ask < 1.00` and **0** had a fee-adjusted sum below 1.00. No Kalshi reciprocal-side lock exists in the recorded quotes.

## Counts and verification

- **Exposed real-Kalshi comparisons: 1,370 canonical YES legs / contracts** (1,370 unique tickers, 91 games, 4 dates); per-look n: 1,370 / 1,370 / 1,130.
- **Newly scored prospective real-Kalshi comparisons: 0. Qualifying November 29 held-out OOS: 0. New clock snapshots: 0. Timed live-ask comparisons: 0. Promotions: 0.**
- `verify_round544.py`: **146/146 checks PASS** — raw settlement reload (31,141 forward-tracker finalized, 57,023 chalk finalized), cohort counts/sport-market/model-source composition, 0 overlap with `forward_tracker/log.jsonl` (32,672-log-ticker universe recomputed) and prior-round leg files, y matches settlement for all 1,370 legs, every leg matches a raw snapshot YES quote row, canonical near-tip selection reproduces for all 1,370 tickers, all registered effects/CIs/p-values/Holm and per-sport descriptive metrics and ROI recomputed from `legs_residual.csv` (exact match), look-ledger rows match, and the full 536-file raw-scan audit recomputes model-source counts/off-ask, net-lock totals (1,550,745 checked, 0 raw and 0 fee-adjusted below 1), and every ladder group/row/median slope.
- 3 looks registered in `research/model_continuous/LOOK_LEDGER.jsonl` under `qtl_residual_post_dec18_exposed_2026` (round 544). The sample is now closed at 3 of 3 looks; do not rescore it.
- **Nothing was promoted; production, models, calibrators, blends, floors and scripts are unchanged.** No bets, orders, RFQs, spending, Firecrawl use, live-database writes or daemon changes.

## What to do next

1. **Do not rescore `qtl_residual_post_dec18_exposed_2026`** (3 of 3 looks used, exposed outcomes).
2. **Score the new `alt_dist-v1` NFL alt-rung model prospectively** on the first settled Dec 26+ PT quote-log slice once `forward_tracker/results.jsonl` or `chalk_capture/data/settled.jsonl` updates (one canonical YES side per contract, frozen metrics, pre-registered before settlement). This is the main pending lead from rounds 540 and 544.
3. **Keep the line-responsiveness guard**: for any served spread/total ladder (≥3 rungs, ≥10-point span), require monotone `model_p` in line, a span floor (e.g. ≥0.30 on a ≥10-point ladder) and a slope of at least ~0.5× the same-snapshot ask slope. Current audit: NCAAB shadow and new NFL `alt_dist-v1` pass; the retired old NFL `v2-games-frozen` serve fails. No production change was made by this round.
4. **NCAAB totals descriptive gap (+0.064 Brier, n=82, 25 games) is a lead only**; it needs a fresh pre-registered cohort with more dates before any rule or calibration change, and it is not a registered look.
5. **CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED.**

Files: [PREREG.md](PREREG.md), [score_round544.py](score_round544.py), [result.json](result.json), [legs_residual.csv](legs_residual.csv), [audit_ladders.csv](audit_ladders.csv), [verify_round544.py](verify_round544.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered exposed looks on a fresh un-scored residual real-Kalshi slice of 1,370 canonical YES legs / 91 games / 4 dates (Dec 18/21/22/23, 2026 PT; 0 overlap with forward_tracker log and rounds 534/539/540) and 0 promotions — pooled model-minus-ask Brier +0.004031 [−0.002705, +0.012364] (Holm p 0.577; Brier model 0.104981 vs ask 0.100950), pooled log-loss +0.001233 [−0.018323, +0.023507] (Holm p 0.908), NBA props Brier −0.004025 [−0.009439, +0.000279] (n=1,130/38 games, Holm p 0.319), descriptive NCAAB +0.041774 Brier (n=153/45 games) and one-game old-flat-NFL +0.206825 Brier (n=16/1 game, CI/p undefined), pooled hit 0.215328 vs mean ask 0.280190 with ROI ceil −0.267445, plus an outcome-free audit of 536 recorded quote_time_log snapshots showing the old NFL v2-games-frozen serve was the only flat model (spread median model slope −0.00433 vs ask −0.02395, 35,255 rows; total −0.00144 vs ask −0.02383, 26,049 rows; 58.78%/54.77% off ask by >0.20) while NCAAB shadow (spread −0.02061 vs ask −0.01875; total −0.01903 vs −0.01935) and new NFL alt_dist-v1 (spread −0.02046 vs ask −0.02063, 513 rows; total −0.02334 vs ask −0.02398, 2,584 rows) are line-responsive and 0/1,550,745 snapshot-tickers show a raw or fee-adjusted yes_ask+no_ask<1 lock, 146/146 verification checks PASS, 1,370 exposed real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: the residual slice is an exposed non-random chalk-only subset with only 4 dates and 91 games, so it is a diagnostic replication and not OOS or a tradable edge); confidence: high (in the counts, arithmetic, verification and outcome-free audit), moderate (in the residual-slice descriptive comparison), low (in any general or tradable-edge claim)
