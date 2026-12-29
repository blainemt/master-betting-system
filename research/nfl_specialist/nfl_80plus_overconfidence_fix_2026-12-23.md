# NFL 80–90%+ raw overconfidence (−24.4 pp): drivers and walk-forward fix

NFL Specialist, Wed Dec 23 2026 (PT). Research only. `master.db` was opened read-only (`file:...?mode=ro`). No tracked source, recorder, :8787 app or live DB was changed. Nothing was pushed.
Script: `research/nfl_specialist/ns5_overconfidence_fix.py`. Outputs: `research/nfl_specialist/ns5_work/` (`ns5_results.json`, `legs_80plus_context.csv`, `ns5_wf_preds.pkl`, `ns5_multiseason_preds.pkl`).
Handoff target: **Model Researcher, agent ID `dca3a397-cf1d-43a2-8605-f3c0103e656d`**.

## 1. What the −24.4 pp flag is (commit 982257f9b, Nightly Deep 2026-12-23)
- Source: `research/nightly_deep_2026-12-23/REPORT.md` Step 2 and `run_step2_fast.py`. Rows come from `scripts.fit_cal_blend.load()`: `pick_log` joined to `events`, graded win/loss, `model_prob` not null, `shown_at < start_utc`, not placed in-game, selection over/under. It keeps the first row per (event, player, market, selection, line) and drops copied book probabilities.
- NFL: **n=2,965**, 22 slates, **2026-10-22 → 2026-12-10**. This is **one season of logged picks only**. The commit has no multi-season NFL backtest table.
- Buckets on raw `model_prob`:

| bucket | n | mean raw p | hit | gap |
|---|---:|---:|---:|---:|
| 80–90% | 184 | 0.8414 | 0.5978 | **−24.36 pp** |
| 90–95% | 43 | 0.9224 | 0.6744 | −24.80 pp |
| 95%+ | 20 | 0.9641 | 0.6000 | −36.41 pp |
| 80%+ (all) | 247 | 0.8654 | 0.6113 | −25.41 pp |

- Brier: raw 0.26552 vs market 0.24880 (market scored on the 2,235 rows with a logged no-vig price).
- I rebuilt this row set exactly (n=2,965, same buckets).
- Because selection is over/under and `model_prob` must be present, **the set is player props only**. Kalshi NFL SPREAD/TOTAL rows have no `model_prob`, so spreads, totals and alt game lines are not part of the flag.
- targets6 never reaches 80%.

## 2. What drove the misses (247 legs at raw ≥80%)
"Excess misses" = Σ(p − y). The total over 80%+ legs is 62.76.

| segment | n | hit | raw p | gap | market | excess misses |
|---|---:|---:|---:|---:|---:|---:|
| Dabble (main lines) | 183 | 57.9% | 86.8% | −28.9 pp | 55.8% | 52.9 |
| Kalshi (alt/ticket legs, 58 of 63 from the Nov 1 week) | 63 | 71.4% | 85.8% | −14.3 pp | 83.6% (ask) | 9.0 |
| Underdog | 1 | 0% | 82.1% | | | 0.8 |
| unders (all venues) | 180 | 56.1% | 87.1% | −31.0 pp | 57.2% | 55.8 |
| overs (all venues) | 67 | 74.6% | 85.0% | −10.4 pp | 78.2% | 7.0 |
| Dabble receptions UNDER | 125 | 63.2% | 88.0% | −24.8 pp | 56.7% | 31.0 |
| **Dabble reception_yds UNDER** | 24 | **25.0%** | 84.3% | **−59.3 pp** | 53.9% | 14.2 |
| Dabble pass_yds UNDER | 8 | 37.5% | 82.6% | −45.1 pp | 52.5% | 3.6 |
| Dabble rush_yds UNDER | 14 | 64.3% | 83.9% | −19.6 pp | 54.2% | 2.7 |
| Kalshi reception_yds OVER | 35 | 71.4% | 84.8% | −13.4 pp | 82.5% | 4.7 |
| Kalshi receptions UNDER | 8 | 50.0% | 92.1% | −42.1 pp | 85.0% | 3.4 |

**Stale-snap bug window vs other weeks.** The window is legs served Nov 12 → Nov 23 1:33 PM PT, when the cached snap counts stopped at week 6 (Issues Bot root cause, `research/issues_bot/nfl_rec_rootcause/README.md`).
- In the bug window: 152 legs, hit 57.2%, raw 87.3%, **−30.0 pp**. These are 151 Dabble legs, **72.8% of all excess misses**.
- Outside the window: 95 legs, hit 67.4%, raw 85.4%, −18.0 pp. Kalshi accounts for 62 of them.
- By week (Sunday label), 80%+ legs:

| week | n | hit |
|---|---:|---:|
| Nov 1 | 78 | 67.9% |
| Nov 15 | 71 | 50.7% |
| Nov 22 | 81 | 63.0% |
| Nov 29 | 11 | 45.5% |
| Dec 6 | 5 | 100% |

- Fresh-input counterfactual (Issues Bot `legs_fresh.csv`, the same frozen artifact re-scored with complete snaps), on the 243 served-80%+ legs it covers:
  - Mean p falls from 0.865 to 0.715.
  - Inside the bug window it falls from 0.872 to 0.639 (hit 56.4%). Outside it barely moves, 0.854 → 0.836 (hit 67.0%).
  - Even with fresh inputs, 87 legs stay at 80%+ and hit 62.1% against a mean p of 0.879 (−25.8 pp). **Fixing the inputs alone does not fix the 80%+ tail.**

**Model vs market gap** is the cleanest separator:

| raw − market | n | hit | raw p |
|---|---:|---:|---:|
| ≤ 0 | 30 | **83.3%** | 83.9% (calibrated) |
| 0–10 pts | 24 | 62.5% | 86.8% |
| 10–20 pts | 16 | 62.5% | 86.9% |
| 20–30 pts | 78 | 61.5% | 83.4% |
| > 30 pts | 98 | **53.1%** | 89.7% |

- By market price: legs where the market itself was ≤60% (n=152) hit 54.6%. Legs where the market was >80% (n=44, mostly Kalshi alts) hit 77.3%.
- Last-3 average on the leg's side of the line: 195 legs hit 56.9%. Last-3 against the leg: 51 legs hit 76.5%.

**Game context does not explain the misses:**
- Injury designation: none 233 legs, 61.4% hit. Questionable 14 legs, 57.1%.
- Spread regime: |spread| ≥ 7 hit 60.5% (n=86), |spread| ≤ 3 hit 57.3% (n=82), mid hit 65.8% (n=79).
- Team role: favored by 7+ hit 60.9%, dog by 7+ hit 60.0%.
- Weather: indoor 61.2% (n=85), outdoor 61.1% (n=162). nflverse `wind` is empty for every 2026 game in these rows, so wind could not be tested on the logged set.
- Total regime: **low total ≤ 41 hit 45.2% (n=42, −40.9 pp)**, vs 62.8% for mid and 66.3% for high. 30 of those 42 are Dabble legs from the bug window, so this is mostly the bug period, not an independent effect. Treat it as a watch item only.

**Worst individual misses** (raw p, market, served projection, prior-weeks season average, actual):
- Jauan Jennings rec U2.5, Nov 22: 96.9%, market 55.8%, projection 0.64 vs season average 1.00, actual 3.
- Zay Flowers rec U6.5, Nov 22: 96.1%, projection 2.79 vs 5.44, actual 8.
- CeeDee Lamb rec U7.5, Nov 22: 93.7%, projection 3.77 vs 7.70, actual 11.
- Emmett Johnson rush yds U87.5, Nov 22: 95.5%, market 50.2%, actual 105.
- Efton Chism III rec U4.5, Kalshi, Nov 1: 97.8%, ask 91.5%, actual 5.

**What would have avoided them:**
1. An input-freshness gate. This removes most of the bug-window inflation.
2. Never trusting a raw NFL prop p that sits far above the market price at a main line. Every calibrated variant below pulls these legs to about 56–63%.
3. The last-3-against-the-leg signal as a shadow rule only. The evidence is weak.

## 3. Walk-forward fixes, strictly out of sample
### 3a. Logged 2026 picks (the flagged set), week-by-week expanding window
- Each week's parameters are fit only on earlier weeks. Evaluation covers weeks Nov 8 → Dec 13 (Sunday labels), **n=2,341, 66 games**. The first two weeks are warm-up because they have fewer than 300 prior rows.
- Market price is the logged no-vig price, or the Kalshi ask where no-vig is missing. 468 eval rows (Dabble, mostly targets6) have no price at all. For those, the market baseline and the market-anchored methods fall back to the prior-fold Platt recalibration of raw p, never to 0.5.
- Methods:
  - (a) raw.
  - (b) shrink to market: p = m + k·(raw − m), with k chosen on prior weeks. Fitted k = 0.13–0.23.
  - (c) Platt, Platt by side, beta, isotonic, isotonic by side.
  - (d) fresh-input p. Fresh p shrunk to market (k = 0.23–0.41). Guard = fresh-shrink plus a stale-projection rule (under with projection/season-avg below a threshold goes to market) and a model-market gap cap, with thresholds picked on prior weeks. The prior-week search chose "no guard" in 5 of 6 weeks, so guard ≈ fresh-shrink.

| method | Brier | log loss | ECE | legs still ≥80% after fix: n / mean p / hit |
|---|---:|---:|---:|---|
| raw | 0.26470 | 0.73805 | 0.1092 | 169 / 0.8715 / 0.5799 (80–90%: 116, gap −29.9 pp) |
| market price (Platt fallback) | 0.24814 | 0.68965 | 0.0122 | 12 / 0.8746 / 0.7500 |
| **shrink to market** | **0.24647** | **0.68610** | 0.0096 | 9 / 0.8729 / 0.6667 |
| Platt by side | 0.24757 | 0.68833 | 0.0078 | 0 |
| Platt | 0.24805 | 0.68926 | 0.0061 | 0 |
| beta | 0.24828 | 0.68971 | 0.0063 | 0 |
| isotonic | 0.24948 | 0.69456 | 0.0264 | 1 |
| isotonic by side | 0.25020 | 0.69621 | 0.0381 | 2 |
| fresh inputs | 0.25667 | 0.71045 | 0.0699 | 44 / 0.8620 / 0.5909 |
| fresh + shrink | 0.24958 | 0.69273 | 0.0184 | 11 / 0.8723 / 0.6364 |
| guard | 0.24974 | 0.69307 | 0.0175 | 11 / 0.8723 / 0.6364 |

Priced rows only (n=1,873):

| method | Brier |
|---|---:|
| raw | 0.26585 |
| market | 0.24672 |
| **shrink** | **0.24463** |
| Platt | 0.24661 |
| fresh + shrink | 0.24597 |

Game-clustered bootstrap, ΔBrier vs raw (negative is better):
- shrink −0.01823 [−0.02774, −0.00896]
- Platt by side −0.01712 [−0.02886, −0.00648]
- fresh −0.00803 [−0.01847, +0.00226]

ΔBrier vs market on priced rows:
- shrink −0.00209 [−0.00495, +0.00063]
- Platt −0.00011
- fresh +0.00811 [+0.00023, +0.01595], which is worse than the market

On the 169 raw-80%+ legs in the eval weeks (hit 58.0%), mean probability and Brier by method:

| method | mean p | Brier |
|---|---:|---:|
| raw | 0.8715 | 0.32831 |
| market | 0.5690 | 0.23963 |
| shrink | 0.6324 | 0.24209 |
| Platt by side | 0.5928 | 0.23975 |
| fresh | 0.6601 | 0.26961 |

Brier by week:

| week | raw | shrink | Platt by side | market |
|---|---:|---:|---:|---:|
| Nov 8 | 0.2325 | 0.2457 | 0.2609 | 0.2502 |
| Nov 15 | 0.2820 | 0.2502 | 0.2476 | 0.2524 |
| Nov 22 | 0.2774 | 0.2450 | 0.2431 | 0.2466 |
| Nov 29 | 0.2576 | 0.2464 | 0.2551 | 0.2460 |
| Dec 6 | **0.2324** | 0.2422 | 0.2345 | 0.2474 |
| Dec 13 (Thursday, n=46) | 0.2760 | 0.2533 | 0.2602 | 0.2495 |

- Raw beats every fix in the Nov 8 and Dec 6 weeks.
- Outside the stale-snap window (n=1,172): raw 0.24877, shrink 0.24526, Platt 0.24643, market 0.24682. The gain is smaller but still there.
- The pooled gain is concentrated in the bug-window weeks (Nov 15 and Nov 22).
- **No method beats the market price by a significant margin.** The fixes remove overconfidence; they do not create an edge.

### 3b. Multi-season check of the underlying p0 model (2021–2025)
- Data: `models/v2/nfl/artifacts/p0/*_cv.npz` (expanding CV, 2021–2024) and `*_p0_v2_ensemble_no_dvp_holdout.npz` (2025 holdout). I joined them to `artifacts/features.pkl` for the lines and context; 0 rows unmatched.
- Lines are **pseudo-lines**: the player's own last-10-game mean + 0.5, plus a fixed line per market. They are not sportsbook lines. Each row is scored as both over and under.
- 80%+ calibration by season:

| season | 80%+ gap |
|---|---:|
| 2021 | −1.9 pp |
| 2022 | −1.3 pp |
| 2023 | +0.07 pp |
| 2024 | +0.01 pp |
| 2025 | −0.11 pp |

- Pooled 2021–2025: 80–90% gap −0.01 pp (n=9,532); 90%+ gap −0.95 pp.
- Weak spots at 80%+:
  - pass_yds over: 68.2% hit vs 85.1% predicted (n=192)
  - pass_yds under: 77.7% vs 86.5% (n=175)
  - reception_yds over: 77.0% vs 84.1% (n=152)
- Context splits at 80%+ are all within about 1 pp: spread regime, total regime, indoor/outdoor, wind ≥ 15.
- Season walk-forward (fit on seasons before s, test s = 2023, 2024, 2025; n=117,508):

| method | Brier | 80%+ gap |
|---|---:|---:|
| raw | 0.18343 | −0.01 pp |
| Platt | 0.18364 | +1.35 pp |
| beta | 0.18364 | |
| isotonic | 0.18361 | |
| temperature tail-damping (T = 1.10–1.15) | 0.18363 | |
| Platt by market × side | 0.18348 | |

- Every recalibration is slightly worse than raw. Platt vs raw: +0.00020 [+0.00007, +0.00033].
- **Conclusion: the p0 distribution is not intrinsically overconfident at 80%+.** The −24 pp is a 2026 serving problem: stale snap inputs, plus raw p being read against sharp main lines exactly where the model disagrees with them.

## 4. Implementation spec for Model Researcher (proposal only; nothing applied)
1. **Input gate (prerequisite).** NFL prop forecasts must come through the freshness gate (`scripts/nfl_predict_gated.py` / `data/raw/nfl_v2/INPUTS_CHECK.json`, as in Issues Bot `scripts/nfl_props_fixed.py`). If snap counts do not cover the prior week, fail closed and emit no NFL prop p. Also flag served rows where `snap3 == 0` but the player's prior snap share was above 0.3.
2. **NFL prop calibrated probability**, applied after the gate:
   - If a market price m exists (Dabble no-vig, or Kalshi price at that line): `p_nfl = m + k·(p_served − m)`, with **k = 0.21** (the walk-forward median; range 0.13–0.23). Refit k weekly on all prior graded NFL prop rows by Brier, on rows with a price.
   - If no market price exists: use prior-fold Platt, `sigmoid(0.18·logit(p_served) + 0.10)`. Refit weekly (walk-forward coefficients were 0.15–0.22, intercepts 0.05–0.21).
   - Venue-aware alternative with the same OOS Brier: Platt by side.
3. **Floor rule.** NFL player props never count as 80%+ legs on raw `model_prob`. `pick_log.cal_p` is effectively a no-op here: its mean on the 80%+ legs is 0.868. Use `p_nfl`, and cap it at **0.70 on Dabble main lines** and **0.75 on Kalshi alt lines**, and never above the Kalshi ask. This matches the Issues Bot Dec 9 recommendation. After the fix, only 9 legs stay at 80%+ before the caps, and they hit 66.7% (n too small to rely on). With the floor caps applied, 0 legs stay at 80%+.
4. **Disagreement flag.** If raw − market > 10 pts, the leg is a model-market disagreement, not a lock. If raw − market > 30 pts, it hit 53.1% (n=98). Log the flag; do not boost.
5. **Do not add** distribution tail-damping or variance inflation to p0. Multi-season OOS it slightly hurts.
6. **Where it plugs in: standalone shadow log only (approved Dec 23 for paper/shadow logging, zero live wiring).**
   - **`leg_floor_nfl_props.patch` is dropped from this spec.** Model Researcher (MR-68) found that `research/issues_bot/nfl_prop_calib_fix/leg_floor_nfl_props.patch` makes NFL prop legs read only `nfl_props_fixed_p` and fail closed when it is missing. That is a different mechanism from `p_nfl`, and it neither logs nor uses a separate `p_nfl` shadow column. The patch stays unapplied.
   - `engine/leg_floor.py` is not edited. `model_prob` is never overwritten.
   - `p_nfl` is written only by the standalone logger `research/nfl_specialist/shadow_p_nfl.py`, as separate fields (`p_nfl_raw_shrink`, `p_nfl`, `p_nfl_capped`, `disagreement_pp`, `flag_10pp`, `veto_30pp`) in the append-only file `research/nfl_specialist/shadow_logs/p_nfl_shadow.jsonl`. See §6.
7. **Forward check.** Grade `p_nfl` on the next NFL slates (shadow only). The Dec 13–15 re-check asked for on Dec 8/9 is still not in `master.db`: NFL rows stop at Dec 10.

## 5. Caveats
- Logged NFL predictions cover one season (Oct 22 → Dec 10, 2026). The multi-season evidence is on pseudo-lines, not market lines, and tests distribution calibration only.
- The Kalshi subset is 76 rows, mostly one slate. 615 Dabble rows have no market price.
- Weather/wind could not be tested on 2026 logged legs because `wind` is empty.
- ~~One background rerun of the script with the fallback fix was still running under heavy box load when I wrapped up. The OOS numbers in §3a were recomputed directly from the saved walk-forward predictions (`ns5_wf_preds.pkl`) with the Platt fallback, so they are verified. `ns5_results.json` may hold the earlier run, where the market baseline filled missing prices with 0.5 (market Brier 0.24738 on all eval rows).~~ Superseded Dec 23: that sentence was wrong about the shrink row. See §6.

## 6. MR-68 reconciliation and shadow-only setup (Dec 23 2026, ~11:30 AM PT)

### 6a. Cause of the markdown vs saved-artifact discrepancy
Model Researcher (MR-68, `research/model_researcher/cos059_and_specialist_reviews_2026-12-23/REPORT.md`, Part C) found that this report gave shrink Brier 0.24772, ECE 0.0177 and 10 legs still at ≥80% hitting 70%, while `ns5_wf_preds.pkl`, `ns5_results.json` and MR-68's own recompute gave **0.24647 / 0.0096 / 9 legs at 66.7%**.

**Cause: two different fallbacks for rows with no market price, mixed inside one table.**
- The `ns5_results.json` committed in `b88ad107c` (09:09 AM PT) came from an earlier run. In that run the market baseline filled missing prices with 0.5 (market Brier 0.24738). The shrink used the **raw served p** on the 468 eval rows with no market price (all Dabble, 288 of them targets6). That gives shrink **0.24772**, log loss 0.68869, ECE **0.0177**, **10** legs ≥80% hitting **70.0%**.
- After that, the script was changed so that unpriced rows use the prior-fold **Platt** fallback, which is what §3a says. The background rerun finished at 09:10–09:13 AM PT and overwrote `ns5_wf_preds.pkl` and `ns5_results.json` with the Platt-fallback results: shrink **0.24647**, log loss 0.68610, ECE **0.0096**, **9** legs hitting **66.7%**. The script on disk is identical to the committed one and already uses the Platt fallback.
- The markdown took the market row from the rerun (0.24814, Platt fallback) but kept the shrink row and every shrink-derived number from the earlier raw-fallback run. The §5 caveat said the §3a numbers had been recomputed from the pickle with the Platt fallback. That was not true for the shrink numbers.
- Check: scoring the saved pickle's rows with the raw fallback on unpriced rows reproduces the old markdown exactly: Brier 0.24772, ECE 0.0177, 10 legs at 70.0%, raw-80%+ mean p 0.6341 and Brier 0.24127, the by-week shrink Briers, outside-bug-window shrink 0.24456, and ΔBrier vs raw −0.01697. Scoring them with the saved `q_shrink` (Platt fallback) reproduces 0.24647 / 0.0096 / 9 at 66.7%.

### 6b. Resolution
The primary numbers are now the saved-artifact numbers (Platt fallback on unpriced rows), which match `ns5_wf_preds.pkl`, `ns5_results.json` and MR-68:

| shrink quantity | old markdown (raw fallback on unpriced rows) | reconciled (saved artifact, Platt fallback) |
|---|---:|---:|
| Brier | 0.24772 | **0.24647** |
| log loss | 0.68869 | **0.68610** |
| ECE | 0.0177 | **0.0096** |
| legs still ≥80% after fix: n / mean p / hit | 10 / 0.8767 / 0.7000 | **9 / 0.8729 / 0.6667** |
| ΔBrier vs raw, game CI | −0.01697 [−0.02636, −0.00819] | **−0.01823** [−0.02774, −0.00896] (MR-68: −0.01823 [−0.02727, −0.00892]) |
| raw-80%+ legs (n=169): mean p / Brier | 0.6341 / 0.24127 | **0.6324 / 0.24209** |
| by week Nov 8 / 15 / 22 / 29 / Dec 6 / Dec 13 | 0.2451 / 0.2534 / 0.2484 / 0.2451 / 0.2417 / 0.2548 | **0.2457 / 0.2502 / 0.2450 / 0.2464 / 0.2422 / 0.2533** |
| outside stale-snap window (n=1,172) | 0.24456 | **0.24526** |
| shrink + floor caps (≤0.70 Dabble/other, ≤0.75 Kalshi, ≤ Kalshi ask), Brier / legs ≥80% | – | **0.24654 / 0** (matches MR-68) |

The by-week and outside-window **market** columns in the old markdown also came from the earlier 0.5-fill run. They now use the saved Platt-fallback market baseline. Priced-only numbers did not change, because the fallback only affects unpriced rows. The conclusions do not change: the shrink clearly beats raw, and it is not significantly better than the market price. `ns5_results.json` in the working tree already holds the rerun values, so it is committed as is. `ns5_overconfidence_fix.py` needed no change.

### 6c. Standalone shadow logger
- Script: `research/nfl_specialist/shadow_p_nfl.py`. Output: `research/nfl_specialist/shadow_logs/p_nfl_shadow.jsonl`, append-only and idempotent. Usage notes are in the script docstring. Run from the repo root: `python3 research/nfl_specialist/shadow_p_nfl.py --date YYYY-MM-DD [--dry-run] [--out PATH] [--single-day]`.
- It opens `master.db` read-only (`file:...?mode=ro` plus `PRAGMA query_only`). It does not import or edit `engine/leg_floor.py`, does not use `leg_floor_nfl_props.patch`, and never writes `model_prob`.
- Freshness gate: the same rule as `scripts/nfl_predict_gated.py`. Snap counts, weekly player stats and the weekly roster must each reach week ≥ W−1 for slate week W. Each row records `gate_passed`, `gate_reason`, `slate_week`, `snap_max_week`, `stats_max_week` and `roster_max_week`. If the gate fails, the row is still logged, but `p_nfl_raw_shrink`, `p_nfl` and `p_nfl_capped` are null.
- Fit: `k` and Platt `(a, b)` are fit on graded NS-5-set rows whose PT slate date is before the first day of the target NFL week.
- Smoke tests (all written to `/tmp/test_p_nfl_shadow.jsonl`, so the real shadow log stays untouched):
  - Dec 6 (Week 13): gate passed. k=0.19, Platt a=0.1724, b=0.1033, n_train=2,595, the same as the NS-5 Dec 6 fold. 398 legs scored. A rerun appended 0 rows.
  - Dec 17 (Week 15): gate passed. k=0.23, 57 legs scored.
  - Dec 24/25 (Week 16): with the current inputs the gate **passes**. Snap counts and weekly stats now reach week 15 (refreshed 6:22 AM PT today), so the lag is 1, which is allowed. The "Week 14 staleness" in the task brief is out of date. No Week 16 NFL prop rows with `model_prob` are logged yet, so the run writes one `run_no_rows` audit record.
  - Stale inputs simulated in a `/tmp` copy: snaps and stats cut at week 14 give `gate_passed: false` for Dec 25 (lag 2). Cut at week 12, the Dec 17 slate logs all 57 legs with `gate_passed: false` and `p_nfl` / `p_nfl_capped` null.
