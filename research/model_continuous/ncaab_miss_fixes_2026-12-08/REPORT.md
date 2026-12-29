# NCAAB miss fixes — REPORT (Dec 8 2026, ~19:10 PT; PREREG commit 04dd07f8e)

**Bottom line:** the NCAAB paper model's total/spread **means carry almost no information beyond the market line** (best fit weight on model mean: totals 0.10, spreads 0.00), so its deep-rung p (.96-.99) was too high. Replacing the model mean by the market line (arm f) passed the pre-registered OOS test and is promoted (only lowers p_cal). Fat tails (a), tail caps (b), over shifts (c), p_cal>ask gate (d) all failed. Ticket cap (e) cannot be scored (0 winning CBB tickets in the sample).

## 1. How the model priced the legs
- Forecaster: `research/cbb_track_2026-11-30/shadow_capture.py` -> `shadow/forecasts.jsonl`: mean_total, mean_margin from the v2 ridge (no odds) with **constant sd_total 16.8, sd_margin 11.8** (17.8/15.5 for young teams; historical parquet had per-game 16.6-17.7 / 11.7-15.6).
- Rung p: normal, continuity corrected: total over X = P(T > floor(X)+.5); spread "team wins by over X" = P(M > X) with ties removed; NO = 1 - YES. Pool: `live_snipe/dec0X_hp/cbbpool.py` maps model_p through the regular-season reliability table (`research/cbb/regular_cohort.py`) to **p_cal**; `build5.py`: cal_use = min(ask, p_cal) (-0.02 spread/total); floor on cal_use.
- Bucknell@UMBC overs: model mean 151.4 vs DK 142.5; final 100. Rungs 119.5/120.5/122.5: model_p .971/.967/.957, **p_cal .988** (reliability bucket for p>=.96 maps UP), asks .92/.90/.88. Market-anchored p: .91/.90/.88 (so the asks were fair; the model said 'near-certain').

## 2. True residual sd vs sd used (finals - model mean; L1 = 2024-2027 historical games)
| set | n | total resid sd | used | bias | margin resid sd | used | kurt (tot) | z<-3 tot (normal .0013) |
|---|---|---|---|---|---|---|---|---|
| 2024 | 4826 | 16.84 | 16.86 | -1.09 | 12.03 | 12.33 | .44 | .0008 |
| 2025 | 6292 | 16.62 | 16.82 | -0.54 | 12.76 | 12.62 | .84 | .0005 |
| 2026 | 6300 | 17.44 | 16.85 | +0.65 | 12.90 | 12.64 | .25 | .0003 |
| 2027 Nov | 1504 | 18.00 | 17.49 | +0.70 | 14.86 | 14.72 | .41 | 0 |
| live Dec 3-8 (200 games) | 200 | 17.0 | 16.8 | | 12.6 | 11.8 | | |
Residual vs closing line: total sd 16.2-16.9 (bias ~0), margin sd 11.1-12.0. **The sd the model uses is right on average and tails are not fat** (kurtosis <1; z<-3 frequency at or below normal). Bucknell's 100 was a ~3 sigma draw vs the model and ~2.6 sigma vs the line. The live margin sd 11.8 is ~1 pt under the 2027 realized 14.9 (early-season), small for p>=.75 spread legs. The real problem is the **mean**: model-mean minus close has sd 3.5 (totals) and 5.5 (margin) points of pure noise.

## 3. Main table. S75 = baseline p >= .75. dLL = arm minus baseline log loss (negative = better), game-clustered bootstrap 2000, seed 20261203
| Arm | L1 2027 holdout (39,046 rung-sides, 1,504 games) dLL [95% CI], Holm p | L2 live Dec 6-8 (64 games) dLL [CI] (min-composed with p_cal) | Verdict |
|---|---|---|---|
| a Student-t / inflated sd (fit nu=20, scale .956/.951) | -0.00014 [-0.00035,+0.00005], .17 | -0.0039 [-0.0116,+0.0016] | **FAIL** (no fat tails; scale<1) |
| b tail miss-multiplier | m fit = 1.0000 (degenerate, 0 effect) | -0.0036 (this is only min(p_cal,p_model); acts as the control) | **FAIL** (ignore Holm .007: 1e-9 differences) |
| c over/under shift (d_o +0.29, d_u +0.11, d_spread -2.72) | +0.0012 [+0.0008,+0.0016] (worse), .002 | -0.0037 [-0.0114,+0.0018] | **FAIL** |
| f market-anchored mean (w_total .10, sd 16.53; w_spread 0.00, sd 11.17) | **-0.0210 [-0.0252,-0.0167], .002**; bands all within 0.35pp | **-0.0185 [-0.0432,+0.0008]**; Dec3-5-fit params -0.0182 [-0.042,+0.0002]; LODO Dec3-8 -0.0071 [-0.017,+0.0018] | **PASS prereg** (L2 CI touches 0) |
Baseline L1 hit minus p by band: .75-.85 -0.55pp, .85-.92 -0.90, .92-.96 -0.97, .96+ -0.68. Arm f on its own p: -0.32, +0.25, -0.22, -0.33pp. Live Dec 3-8 p_cal bands (n=3081): +3.3, +1.8, 0.0, **-4.6pp** (p_cal>=.96, n=138); total OVER legs -3.4pp, total UNDER +4.3pp, spread NO +2.1pp. p_f bands on the same live legs: +1.3, +0.5, +0.9, -0.4pp.
Live control: arm b = min(p_cal, p_model) alone gives -0.0036; f's gain over that control is about -0.015.

## 4. Misses vs hits removed (re-gate at floor .75 on arm p)
- L1 holdout: f drops 6.1% of S75 legs; those hit 63%; removes **28.2% of misses vs 4.2% of hits**; survivors hit .939 vs .920 baseline. c: 3.4% vs 1.8%.
- L2 Dec 6-8: f drops 64 legs (hit 61%); misses removed 21.0% vs hits 4.6%; survivors .896 vs .878. Dec 3-8: 18.2% vs 4.9%, survivors .909 vs .896.
- **Placed tickets, CBB legs (L3, 489 instances / 246 unique, Dec 3, 4, 8 only)**: f at floor .75 drops 67 instances: **23.0% of misses vs 13.2% of hits**, survivors .853 vs .837 (lift +1.6pp, CI [-0.7,+4.4]) — directionally right, not significant. Dec 8 alone: 7 dropped (hit 43%), 14.3% of misses vs 3.0% of hits. Smaller on placed legs because the builder's gap veto already removes the model-far-above-ask legs.
- (d) gate keep p_cal>ask: NCAAB placed: removes 39.2% of misses vs **44.9% of hits**, survivors .825 vs .838 (CI [-6.9,+4.0]) -> **FAIL**. Pooled all sports (1,039 instances): misses removed 33.7% vs hits 56.9%, survivors .736 vs .811, CI [-14.8,-1.1] -> clearly harmful (NBA: survivors .56). Note: cal_use <= ask by construction (min(ask,p)-haircut), so literal cal_use>ask is never true; tested p_cal>ask instead. Caveat: only legs with a settled result are graded.
- (e) ticket cap: all 46 placed CBB tickets Dec 3/4/8 lost (0 wins), so caps k=1/2/3/5 remove 43/36/33/23 tickets, all losers, and the cost (winners lost) is unmeasurable. Concentration: one game was in 21 tickets, others 16, 13, 10; one missed game killed 6 tickets. A cap diversifies variance; it does not raise expected wins. **Not promoted: cannot pass.**

## 5. Honest caveats
- Dec 3-8 is not blind (I was told the failures first); L1 is. L1 line = closing line (a slightly better line than a 2-6 h pre-tip build sees); live L2 used Kalshi-implied lines from ladder mids (DK vs Kalshi-implied agree to sd 0.85 pts on 20 games). Both agree in sign.
- Arm f makes p market-consistent: it improves calibration and drops model-extreme legs, but it does NOT create edge over the ask (p_f ~ market). Placed-leg lift is not significant (CI crosses 0). Confidence: **high (85-90%)** that fat tails, tail caps and over shifts are not worth it on history; **moderate-high (75-80%)** that f improves selection on the legs we would use; **low** that it alone changes ticket win rate (legs of 85-92% x 20-40 legs still win ~1-5%).
- Post-hoc, not tested: placed legs with p_cal - ask > .05 hit 75-77% (n=51) vs 82-85% otherwise; CBB placed legs hit 1-3.5pp below their asks. Candidate for a future prereg: veto when p_cal - ask > .05 (build5 uses .15).
- 56 tracked spread rungs lacked a shadow model_p (name-match gaps) and were excluded from L2; ML rungs were not part of any arm (ML -10.9pp overconfidence from MR-39 is untouched).

## 6. Promotion (arm f)
- `research/cbb/market_anchor.py` + `market_anchor_params.json` (audit fields), hooked into `research/live_snipe/dec08_hp/build5.py` right after `CB=json.load(open('cbbpool.json'))` (cbbpool p_cal is replaced by min(p_cal, anchored p) for TOTAL/SPREAD legs; adds p_cal_preanchor, p_mkt_anchor, mkt_anchor_src to the leg log). **Kill switch: `NCAAB_MKT_ANCHOR=0`.** Failure path: any exception in the hook prints SKIPPED and leaves p_cal unchanged.
- Tests: `tests/test_cbb_market_anchor.py` (5), plus research/cbb tests and tests/test_live_snipe_dry_run.py: 41 passed. build5.py was syntax-checked only (not run; Bet Placer holds the lock). On the current dec08 pool: 1,330 of 1,746 legs anchored, 668 lowered; Bucknell overs p_cal .988 -> .93/.92/.90.
- Later dated builder dirs must carry the same hook (copying build5.py from dec08_hp does).

## 7. How this helps the next ticket win
Deep-rung overs and favorite-margin NOs now carry the market's own probability instead of a model number that was 5-10 points too high, so a 30-leg ticket is built from legs that are as likely as they are priced; the only way to a higher win rate is fewer legs or legs of 95%+ true probability, and the gate for that is this p_f.

Files: panel builders `build_panel.py`, `build_used.py`; fits `l1.py`, `l2.py`, `l3.py`, `lib.py`; results `results_L1_served.json`, `results_L1_sens.json`, `results_L2.json`, `results_L3.json`; logs `l2.out`, `l3.out`; finals `espn_finals.json` (ESPN public scoreboard, fetched 19:00 PT; unfinished games excluded).
