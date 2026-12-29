# NFL 80%+ leg calibration audit — Tue Dec 8 2026 (written 4:08 PM PST)

Owner: NFL Specialist. Research only: nothing promoted, no model source touched, master.db opened read-only (`file:...?mode=ro`), no live services touched.
Scripts (run from repo root, in order): `extract_nfl_graded.py` -> `calibration_audit.py` -> `veto_rules_oos.py` -> `proj_ratio_check.py` -> `role_signals.py` -> `l3_rule_oos.py` -> `designation_play_rates.py`. Every number below is printed by those scripts; tables are in `audit_out/`.

## 1. Data
- Source: `pick_log` (master.db, read-only), league nfl, result win/loss: 27,185 rows. Kept the FIRST pre-kickoff row per (venue, leg_key): 11,144 legs.
- Rows with a model probability and a market price: **Dabble props n=2,168** (market = Dabble no-vig `market_nv`), weeks of Oct 25 -> Dec 6 (Sunday labels: 29 / 381 / 57 / 431 / 463 / 523 / 284 legs).
- Kalshi NFL rows with a model probability are only legs from real tickets (deduped by date/player/stat/side/line): 63 legs at 80%+, 58 of them from the Nov 1 week, 17 games.
- **Spreads and totals cannot be audited:** of 3,661 Kalshi NFL SPREAD rows and 2,706 TOTAL rows, 0 have `model_prob`; `blended_prob` is a 0.5 placeholder on 3,579 and 2,576 of them. Only ML has a model number (88 rows with model_prob, 144 with blended_prob). NFL is not wired into `research/forward_tracker` (README "Known gaps"), and the Kalshi NFL pool p (`data/predictions/nfl_<date>_v4.json` via `scripts/nfl_pool.py`) is never logged per leg. **This is the biggest blind spot for NFL alt spreads/totals.**
- Role/usage data: free nflverse 2026 releases (weekly player stats, snap counts, injury reports, weeks 1-13) joined by name + NFL week; the week mapping matched the graded `actual` exactly on 2,168/2,168 Dabble legs. Only weeks BEFORE the leg's week are used as features.

## 2. The miscalibration, reproduced (Dabble NFL, all weeks)
| raw model bucket | n | hit | mean model | mean market (no-vig) |
|---|---:|---:|---:|---:|
| <=50% | 1,058 | 49.6% | 34.5% | 52.8% |
| 50-60% | 386 | 55.2% | 54.8% | 53.8% |
| 60-70% | 306 | 56.5% | 64.9% | 54.6% |
| 70-80% | 243 | 62.6% | 74.9% | 54.8% |
| 80-85% | 80 | 55.0% | 82.4% | 55.5% |
| 85-90% | 48 | 52.1% | 87.3% | 56.4% |
| 90%+ | 47 | 63.8% | 93.5% | 56.2% |

**All 80%+: n=176 legs (48 games), hit 56.8% vs model 86.7% (-29.9 pts); the market said 56.0%.** This reproduces the calibration report (Nov 15-Dec 7: 80-85% 56.0% vs 82.2%, 85-90% 60.9% vs 87.4%, 90%+ 61.8% vs 93.8%).

By leg type at 80%+ (n / hit / model / market):
- receptions UNDER 121 / 62.0% / 87.7% / 56.8%
- reception_yds UNDER 22 / **22.7%** / 84.3% / 54.3%
- rush_yds UNDER 13 / 61.5% / 84.1% / 54.5%
- pass_yds UNDER 8 / **37.5%** / 82.6% / 52.5%
- all OVERS (receptions, rec yds, rush, pass) 12 / 75.0% (n too small to judge)
164 of the 176 legs (93%) are unders. Every one of these is a main Dabble line (market ~50-60%), not an alt line.

Kalshi real-ticket prop legs at 80%+: n=63, hit 71.4% vs model 85.8% vs ask 82.3% (receptions 11 legs 63.6% vs model 90.7%; rec yds 35 legs 71.4% vs 84.8%; rush yds 10 legs 70.0% vs 85.4%; pass yds 7 legs 85.7% vs 83.1%). One week dominates, so treat this as a single-slate read. Kalshi NFL ML (blended_prob): 80%+ bucket 12/12 hit (ask 94.4%).

## 3. The legs that missed, why, and what would have avoided them
76 of the 176 Dabble 80%+ legs missed (`audit_out/dabble_80plus_legs_with_role.csv` lists all of them with projection, season and last-3 averages, snap%, injury tag). Highest-confidence misses:

| date | player | leg | model | market | model projection | season avg (prior wks) | last-3 avg | actual |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Nov 22 | Jauan Jennings | rec U2.5 | 96.9% | 55.8% | 0.64 | 1.00 | 1.33 | 3 |
| Nov 15 | Gunnar Helm | rec U3.5 | 96.2% | 59.6% | 1.17 | 2.43 | 2.67 | 4 |
| Nov 22 | Zay Flowers | rec U6.5 | 96.1% | 56.0% | 2.79 | 5.44 | 3.00 | 8 |
| Nov 15 | Konata Mumpfield | rec U2.5 | 96.0% | 56.9% | 0.71 | 1.38 | 1.00 | 3 |
| Nov 22 | Emmett Johnson | rush yds U87.5 | 95.5% | 50.2% | 32.6 | 23.6 | 50.0 | 105 |
| Nov 22 | T.J. Hockenson | rec U5.5 | 95.0% | 60.3% | n/a | 4.38 | 4.00 | 6 |
| Nov 22 | CeeDee Lamb | rec U7.5 | 93.7% | 52.5% | 3.77 | 7.70 | 8.00 | 11 |
| Nov 15 | Ja'Marr Chase | rec U8.5 | 93.6% | 63.2% | n/a | 6.63 | 8.67 | 11 |
| Nov 15 | George Pickens | rec U4.5 | 90.2% | 50.5% | n/a | 4.88 | 4.00 | 11 |
| Nov 15 | George Kittle | rec U5.5 | 90.6% | 57.7% | 2.88 | 4.75 | 5.67 | 6 |
Misses by type: receptions 47, reception_yds 17, rush_yds 7, pass_yds 5. Only 5 of 76 misses carried an injury tag (Questionable), so injury designation is not what sank these.

**Why they missed (three causes, all from the data):**
1. **The projection is far too low.** For 80%+ receptions legs the model's `projected_stat` is a median **0.55x** the player's own season-to-date average (IQR 0.49-0.67, n=110); for <80% receptions legs it is 0.81x. CeeDee Lamb was projected 3.8 catches with a 7.7 season average. Across all legs, actual minus projection averages +27.0 pass yds, +8.4 rush yds, +7.4 rec yds and +0.64 receptions (`projection_bias.csv`). The weekly median ratio slid from 1.02 (Oct 25) to 0.87, 0.79, 0.71, 0.69 (Nov 22), then 1.06 on Nov 29: something in the projection pipeline suppressed volume through November.
2. **The model ignores what the line knows.** Model minus market was more than 10 pts on 175 of 176 legs (avg about +31 pts). Legs with model >30 pts above market hit 51.1% (n=92) vs 63.1% (n=84) for <=30 pts. The market was the better forecaster (section 5).
3. **It chases a recent dip.** At 80%+, when the player's last-3 average already sat on the leg's side of the line (e.g. a low last-3 for an under), the leg hit 49.6% (n=127); when the last-3 average was on the OTHER side of the line, it hit 75.5% (n=49). Plain reading: when the book sets a line above a player's recent output, it is pricing a role/usage change the model does not see (Emmett Johnson: season 23.6 rush yds, line 87.5, actual 105).
Kalshi misses were different: low alt overs on secondary receivers and backs that finished at or near zero (Tre Tucker 0 rec yds twice, Chris Godwin 0, Keon Coleman 4 twice, DK Metcalf 4, Bam Knight 8 rush yds vs 9.5, J.K. Dobbins 13 vs 14.5) plus Efton Chism III receptions UNDER 2.5/3.5/4.5 all lost on 5 catches. Those are zero-target/role-floor risks; checklist §3 covers them. Not tested (n too small).

## 4. Fixes tested out of sample (Dabble NFL)
Split A: fit on weeks through Nov 22 (n=1,361), test Nov 29 + Dec 6 (n=807). Split B: walk-forward, refit each week on all prior weeks, score Nov 22 / Nov 29 / Dec 6 (n=1,270, 43 games), 2,000-draw game-clustered bootstrap for the gain vs raw.

| method | A Brier | A LogLoss | B Brier | B LogLoss | B Brier gain vs raw, 95% CI | B Brier on raw-80%+ legs (n=86) |
|---|---:|---:|---:|---:|---|---:|
| raw model | 0.2529 | 0.7003 | 0.2645 | 0.7373 | - | 0.3088 |
| market no-vig only | 0.2465 | 0.6869 | 0.2463 | 0.6863 | +0.0015 to +0.0358 | 0.2405 |
| Platt on logit(model) | 0.2463 | 0.6858 | 0.2464 | 0.6860 | +0.0049 to +0.0315 | 0.2387 |
| logistic blend model+market | 0.2462 | 0.6855 | 0.2463 | 0.6857 | +0.0045 to +0.0338 | 0.2385 |
| **shrink to market p = mkt + w(model - mkt), w fit (A: w=0.23)** | **0.2449** | **0.6832** | **0.2452** | **0.6837** | **+0.0072 to +0.0324** | 0.2393 |
| cap model at market +/-10 pts | 0.2474 | 0.6881 | 0.2475 | 0.6885 | +0.0065 to +0.0292 | 0.2411 |
| isotonic | 0.2459 | 0.6849 | 0.2482 | 0.6928 | +0.0038 to +0.0290 | 0.2426 |
| Platt per side (over/under) | **0.2446** | **0.6822** | 0.2457 | 0.6846 | +0.0058 to +0.0335 | 0.2383 |
| blend + last-3 form feature | 0.2482 | 0.6895 | 0.2468 | 0.6866 | +0.0037 to +0.0326 | 0.2365 |

Calibration after the fix (split A test, `oos_bucket_calibration.csv`): raw 70-80% bucket 62.9% hit on 74.1% mean p, raw 80%+ 54.5% on 83.8%; after shrink-to-market, 60-70% hits 59.4% on 62.7% and 70-80% hits 3/4; Platt puts 753 of 807 test legs at 50-60% (mean 53.5%), and they hit 55.6%.
**Honest caveats:** (a) the pooled gain comes mostly from the Nov 22 week (raw Brier 0.2848 vs shrink 0.2452). In the Dec 6 week raw was best (0.2305 vs shrink 0.2417, Platt per side 0.2387), which matches the projection ratio recovering to about 1.0 from Nov 29. The model may already have improved, so re-check on the Dec 13-15 slate before promoting anything. (b) Split A has only 12 raw-80%+ legs in its test window. (c) Every legal recalibration pulls these legs to about 55-65%, so **no method creates a set of NFL Dabble main-line legs that truly hits 80%**. After recalibration, 0-1 test legs stay at 80%+.

Pre-game veto rules on raw-80%+ legs (walk-forward, thresholds chosen on prior weeks only):
- gap cap (model - market <= 30 pts; 30 was picked every week): kept 27/42 = 64.3% hit, vetoed 25/44 = 56.8%.
- projection/line ratio >= 0.6 for unders (0.6 picked every week): kept 25/38 = 65.8%, vetoed 27/48 = 56.3%.
- type veto (types under 60% hit in prior weeks): 49/81 = 60.5% kept vs 3/5 vetoed. No help.
- **last-3 rule** (take an 80%+ leg only when the last-3 average sits on the other side of the line). The direction was chosen on weeks before Nov 22 (75-vs-45% split there) and scored on Nov 22+: **kept 18/24 = 75.0% (Wilson 55-88%, 9 games) vs dropped 34/62 = 54.8% (42-67%, 24 games)**. All 24 kept test legs are from the Nov 22 week, so the evidence is weak. Bucketing the test legs by this rule (rates from training) gives Brier 0.2384 vs raw 0.3088 and market 0.2405.

## 5. Recommendation (how to raise per-leg hit rate)
1. **Don't count NFL main-line Dabble legs as 80% legs.** Recalibrate before ranking with shrink-to-market (w about 0.23) or Platt-by-side. Evidence: **moderate**. It beats raw Brier and log loss in both splits (CI excludes 0 over 43 games), but one week drives it and the latest week favors raw. The existing `nfl_served_haircut` flat 2-pt cut is far too small for 80%+ legs, which run 15-30 pts high.
2. **Get 80%+ NFL legs from alt lines where the market itself is about 80%+, and use the model only as a veto or tie-breaker.** Kalshi 80%+ legs hit 71.4% (n=63, one slate, ask 82.3%), so even there use the >10-pt disagreement flag and the role checks.
3. **Add the last-3 vs line rule and the gap>30 veto as preregistered shadow rules for Dec 13-15** (log KEEP/DROP before kickoff, grade after). Evidence: **weak** (direction held OOS, one test week).
4. **Root-cause fix (for the model owner / Issues Bot, not done here):** NFL `projected_stat` volume suppression (80%+ receptions legs at 0.55x season average; drift Nov 1-22). Check the usage/role inputs and any per-game averaging that counts missed games or partial games. Fixing projections should do more than any recalibration.
5. **Close the data gap:** log the NFL Kalshi pool p per leg (spreads, totals, alt lines, props) into a forward-tracker-style file so game lines can be calibrated at all. Right now there is zero graded model p for NFL spreads/totals.
