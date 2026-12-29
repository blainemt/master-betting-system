# NBA blowout-minutes and teammate-availability mixtures: paper walk-forward report

NBA Specialist, Wednesday Dec 16 2026, about 5:45 PM PT. Paper only. Preregistration: [2026-12-16_blowout_and_teammate_mixture_prereg.md](2026-12-16_blowout_and_teammate_mixture_prereg.md), committed locally as f6a2fa9d1 **before** any December box score was fetched or joined. Code: `blowout_mixture/common.py`, `fetch_summaries.py`, `evaluate.py`; machine results: `blowout_mixture/results.json`. No database file was opened (no master.db, snapshots.db, odds_hist.db, pm.db, and no other *.db either). No model, app, recorder or live placement was touched.

Reproduce: `cd research/nba_specialist/blowout_mixture && python3 fetch_summaries.py && python3 evaluate.py` (~1 min; the ESPN cache is gitignored, so it is refetched on a fresh box).

## Verdicts

| Item | Verdict | One line |
|---|---|---|
| Test 1, blowout-minutes (formal, Oct 21 prereg) | **NEEDS MORE LOGGING** | 0 eligible rows: `pregame_starter` is null in every December forecast row. |
| Test 1, top-5-projected-minutes starter proxy | **KEEP OFF** | Makes all legs worse (log loss +0.0035, 95% CI +0.0006 to +0.0063); no gain on 85–95% NO legs. |
| Test 2, teammate-availability mixture | **KEEP OFF, NEEDS MORE LOGGING** | Flat on all 85–95% NO legs. On legs with a Q/DTD teammate, improves the 2 held-out dates (−0.0114 log loss) but the CI crosses 0, and it is slightly worse over all 9 dates. The volume gate fails. |

No item passes the preregistered promotion gate. Held-out games: 14, against the required 100.

## Data inventory (exact)

- **Legs:** `data/leg_prob_sidecar.jsonl` (Kalshi KXNBAPTS/REB/AST/3PT alt strikes, source `research/forward_tracker/log.jsonl`). Latest snapshot per (ticker, side) strictly before tip: 6,261 legs, 45 games, 9 tip dates in PT: Dec 4, 5, 6, 7, 8, 10, 11, 12, 13. There are no Dec 9 legs, and no legs before Dec 4 in this sidecar. All 6,261 legs matched a player and a PMF.
- **Forecasts:** `data/predictions/nba_2026-12-*.json`, 95 distinct snapshot files indexed by `generated`. Each leg's `model_generated` matched exactly one file. Recomputing P(side) from that file's PMF reproduces the logged model_p to within 5.05e-5 at most, so the baseline is the served raw distribution.
- **Outcomes:** 275 final ESPN game summaries (public site API), fetched after preregistration into `blowout_mixture/cache/summary/`. That covers the leg games plus every game in canonical pregame files from Nov 1 to Dec 13. Local `data/raw/nba_v2/box` covered only part of December; for example, Dec 1 had 0 of 8 games and Dec 13 had 0 of 6.
- **Scored:** 6,096 legs. Excluded: 95 where the player was not in the box and 70 where the player did not play (0 minutes). Primary slice (NO legs, baseline p 85–95%): 1,684 legs, 45 games, 9 dates. Held-out (Dec 12–13): 510 legs, 14 games.
- **Primary legs per date (legs / games / legs with a Q/DTD teammate):** Dec 4 78/2/18, Dec 5 86/2/5, Dec 6 253/7/73, Dec 7 145/4/50, Dec 8 94/2/23, Dec 10 488/13/144, Dec 11 30/1/14, Dec 12 297/8/81, Dec 13 213/6/93.
- **Market context, primary slice:** mean raw model p 0.900, mean cal_p 0.909, mean Kalshi ask 0.911.
- **Pregame spread:** `blowout_spread` / `blowout_prob` with `blowout_asof` before tip on 5,975 of 6,096 scored legs (121 had none). P(|margin| ≥ 15) ranged 0.205 to 0.492, median 0.243. This is the latest main line at forecast time, not a captured close.
- **Pregame starter role:** `pregame_starter` is null in 100% of rows in every December snapshot. The engine's `pregame_role()` reads `lineup_snapshot` from the recorder store, which is snapshots.db (protected, not opened). `data/lineups.db` exists but was not opened under this run's archived-files-only rule.
- **Q/DTD history:** 346 player-games from Nov 1 to Dec 13 (status from the canonical pregame file, played = more than 0 box minutes). Day-To-Day: 324 rows, 174 played (53.7%). Questionable: 22 rows, 3 played (13.6%). Doubtful and GTD: 0 rows.
- **Prior research:** `research/VACATED_USAGE_RESULTS.md` used box-score absences as a proxy for "known pregame", with no live adjustment. `research/blowout/RESULTS.md` (Oct 21) found 0 eligible rows.

## Test 1: blowout-minutes adjustment

**Formal (Oct 21 prereg, explicit pregame starter required): 0 eligible rows.** Not evaluable. This is not evidence of no effect.

**Exploratory proxy.** Starter = top 5 projected minutes among the team's non-Out players. Variant A: starters −6 × P15, bench +3 × P15. Variant B: −8 / +4. The stat mean is scaled by adjusted/projected minutes. The table shows paired deltas (adjusted − baseline; negative = better) with game-clustered bootstrap 95% CIs (B = 2000, seed 20261216).

| Slice | Variant | n / games | LL base → adj | ΔLL [95% CI] | Brier base → adj | ΔBrier [95% CI] | Cal gap base → adj |
|---|---|---|---|---|---|---|---|
| 85–95% NO, all dates | A | 1684 / 45 | 0.3061 → 0.3086 | +0.00245 [−0.00102, +0.00581] | 0.0840 → 0.0843 | +0.00038 [−0.00024, +0.00097] | +0.63 → −0.07 pt |
| 85–95% NO, held-out Dec 12–13 | A | 510 / 14 | 0.3588 → 0.3617 | +0.00291 [−0.00434, +0.00988] | 0.1022 → 0.1027 | +0.00045 [−0.00083, +0.00171] | −1.62 → −2.27 pt |
| All legs, all dates | A | 6096 / 45 | 0.4491 → 0.4526 | **+0.00352 [+0.00059, +0.00630]** | 0.1414 → 0.1425 | **+0.00112 [+0.00028, +0.00200]** | +1.69 → +1.39 pt |
| 85–95% NO, all dates | B | 1684 / 45 | 0.3061 → 0.3102 | +0.00406 [−0.00074, +0.00869] | 0.0840 → 0.0846 | +0.00063 [−0.00020, +0.00143] | +0.63 → −0.33 pt |
| 85–95% NO, held-out | B | 510 / 14 | 0.3588 → 0.3637 | +0.00490 [−0.00503, +0.01435] | 0.1022 → 0.1030 | +0.00073 [−0.00098, +0.00242] | −1.62 → −2.50 pt |
| All legs, all dates | B | 6096 / 45 | 0.4491 → 0.4547 | **+0.00561 [+0.00165, +0.00937]** | 0.1414 → 0.1431 | **+0.00177 [+0.00062, +0.00295]** | +1.69 → +1.29 pt |

Results by |spread|, variant A:

| Bucket | Slice | n / games | ΔLL [95% CI] | ΔBrier [95% CI] |
|---|---|---|---|---|
| < 5 | 85–95% NO | 920 / 27 | +0.00006 [−0.00420, +0.00478] | −0.00014 [−0.00091, +0.00070] |
| 5–9.5 | 85–95% NO | 635 / 20 | +0.00492 [−0.00070, +0.01022] | +0.00094 [−0.00002, +0.00184] |
| ≥ 10 | 85–95% NO | 110 / 4 | +0.00870 [−0.00173, +0.01651] | +0.00156 [−0.00063, +0.00351] |
| < 5 | all legs | 3332 / 27 | +0.00006 [−0.00289, +0.00323] | −0.00004 [−0.00091, +0.00087] |
| 5–9.5 | all legs | 2257 / 20 | **+0.00772 [+0.00259, +0.01255]** | **+0.00260 [+0.00108, +0.00406]** |
| ≥ 10 | all legs | 386 / 4 | **+0.00984 [+0.00013, +0.02090]** | +0.00290 [−0.00018, +0.00709] |

Calibration gap (actual − mean p, points) by baseline-p band, 85–95% NO, variant A, all dates:

| Band | n | Hit | Gap base [CI] | Gap adj [CI] | ΔLL [CI] |
|---|---|---|---|---|---|
| 85–87.5 | 408 | 88.0% | +1.76 [−1.1, +4.7] | +0.77 [−2.2, +3.7] | +0.00052 [−0.00499, +0.00622] |
| 87.5–90 | 402 | 87.8% | −0.92 [−3.8, +1.8] | −1.80 [−4.6, +0.9] | +0.00522 [−0.00259, +0.01278] |
| 90–92.5 | 462 | 91.8% | +0.54 [−2.5, +3.2] | −0.11 [−3.2, +2.5] | +0.00074 [−0.00416, +0.00660] |
| 92.5–95 | 412 | 94.9% | +1.13 [−1.1, +3.1] | +0.82 [−1.5, +2.9] | +0.00359 [−0.00178, +0.00957] |

Reading: the harm is largest exactly where the adjustment is largest (|spread| ≥ 5), so a fixed starter-loss / bench-gain rule on top-5 projected minutes makes the props worse. The likely cause is that projected minutes already price some blowout risk, and the bench "gain" lifts low-minute players' means too much. The baseline on 85–95% NO legs is already close to calibrated: +0.6 pt [−0.7, +2.0] over 9 dates.

## Test 2: teammate-availability mixture (85–95% alt-line NO legs)

Mixture = q × baseline (teammate plays) + (1 − q) × "sits" projection. Material teammates are same-team Q/DTD players with ≥ 15 projected minutes, top 3 at most. "Sits" scales the leg player's mean by 1 + ρ × (teammate's share of same-market team mean); ρ = 0.5 is primary. q is a walk-forward Beta posterior by status, using only earlier dates. Used values: Dec 4 Q 0.333 / DTD 0.545; Dec 13 Q 0.286 / DTD 0.544 (prior Q 0.50, DTD 0.70, strength 10). Primary legs with at least one material Q/DTD teammate: 501 legs, 33 games (held-out 174 legs, 10 games). Teammate statuses on those legs: 443 DTD and 241 Q teammate-slots.

| Slice | n / games | LL base → mix | ΔLL [95% CI] | Brier base → mix | ΔBrier [95% CI] | Cal gap base [CI] → mix [CI] |
|---|---|---|---|---|---|---|
| All 85–95% NO, all dates | 1684 / 45 | 0.3061 → 0.3066 | +0.00049 [−0.00169, +0.00278] | 0.0840 → 0.0840 | +0.00010 [−0.00037, +0.00060] | +0.63 [−0.7, +2.0] → +1.18 [−0.2, +2.6] |
| All 85–95% NO, held-out | 510 / 14 | 0.3588 → 0.3549 | −0.00390 [−0.00907, +0.00152] | 0.1022 → 0.1015 | −0.00079 [−0.00190, +0.00040] | −1.62 [−3.2, +0.2] → −0.95 [−2.6, +0.9] |
| With Q/DTD teammate, all dates | 501 / 33 | 0.3319 → 0.3336 | +0.00165 [−0.00585, +0.00942] | 0.0936 → 0.0939 | +0.00032 [−0.00127, +0.00199] | −0.63 [−3.4, +2.2] → +1.20 [−1.6, +4.1] |
| With Q/DTD teammate, held-out | 174 / 10 | 0.4460 → 0.4345 | −0.01144 [−0.02244, +0.00396] | 0.1338 → 0.1315 | −0.00231 [−0.00475, +0.00114] | **−5.45 [−9.8, −0.9]** → −3.48 [−7.9, +1.3] |
| All legs (both sides) | 6096 / 45 | 0.4491 → 0.4488 | −0.00029 [−0.00191, +0.00113] | 0.1414 → 0.1412 | −0.00012 [−0.00061, +0.00031] | +1.69 → +1.98 |

Calibration gap by band, legs with a Q/DTD teammate, all dates (ρ = 0.5):

| Band | n / games | Hit | Gap base [CI] | Gap mix [CI] | ΔLL [CI] |
|---|---|---|---|---|---|
| 85–87.5 | 112 / 29 | 85.7% | −0.43 [−8.2, +5.8] | +1.96 [−5.9, +8.2] | +0.00095 [−0.01502, +0.01475] |
| 87.5–90 | 124 / 31 | 86.3% | −2.48 [−8.4, +2.9] | −0.72 [−6.5, +4.6] | −0.00160 [−0.01009, +0.00758] |
| 90–92.5 | 149 / 32 | 91.3% | +0.15 [−4.0, +4.4] | +1.90 [−2.2, +6.1] | +0.00479 [−0.00488, +0.01447] |
| 92.5–95 | 116 / 30 | 94.0% | +0.17 [−4.7, +4.9] | +1.61 [−3.2, +6.2] | +0.00176 [−0.00780, +0.01146] |

The all-NO-leg bands (ρ = 0.5, all dates) are in `results.json` → `test2.p_mix.primary_bands`. The largest |ΔLL| there is +0.00155 (90–92.5), and every CI includes 0.

Sensitivity on legs with a Q/DTD teammate, ΔLL, all dates → held-out:

| Setting | All dates | Held-out |
|---|---|---|
| ρ 0.25 | +0.00030 [−0.00364, +0.00430] | −0.00683 [−0.01259, +0.00112] |
| ρ 1.0 | +0.00673 [−0.00714, +0.02161] | −0.01649 [−0.03717, +0.01376] |
| fixed q 0.3 | +0.00397 [−0.00519, +0.01399] | −0.01099 [−0.02530, +0.01065] |
| fixed q 0.5 | +0.00222 [−0.00451, +0.00949] | −0.00897 [−0.01933, +0.00650] |
| fixed q 0.7 | +0.00093 [−0.00323, +0.00537] | −0.00611 [−0.01249, +0.00317] |

Reading: the sign flips between the 7 earlier dates and the 2 held-out dates, and no CI excludes 0. This is consistent with noise at 33 games. One fragile pattern is worth tracking: on Dec 12–13, 85–95% NO legs with a Q/DTD teammate hit only 84.5% against a mean model p of 89.9% (gap −5.45 pts, CI −9.8 to −0.9). Over all 9 dates that gap was −0.6 pt. It is one weekend and is not promotable.

## Caveats

- 9 slates and 45 games in total; 14 held-out games against a gate of 100. The proxy-harm finding for Test 1 is the only result whose CI excludes 0.
- The "sits" projection is a proportional-share proxy with a fixed, unfitted ρ, not a model rerun with the teammate set to Out.
- Q history is thin (22 rows, 3 played). The 13.6% Questionable play rate in our ESPN-status archive is far below commonly cited NBA norms; the label may be applied differently in this feed. DTD (324 rows, 53.7%) drives most mixtures.
- Spreads are forecast-time lines (`blowout_asof`), not verified closes. 121 legs had no spread.
- 95 legs were dropped because the player was missing from the box, and 70 because he did not play. Kalshi void/DNP settlement is not modeled.
- Scoring uses raw model p (pre-calibration), because both adjustments act before calibration. Served cal_p ran about 0.9 pt above raw p on this slice.
- Duplicate snapshot files (hardlinks) were deduplicated by `generated` stamp. The Dec 16 and Dec 17 files were excluded because those games had no finals.

## What to log going forward (to make both tests cleanly testable and lift per-leg hit rate)

1. **Explicit pregame starter (Test 1 blocker).** Stamp `pregame_starter`, `pregame_starter_source` and `pregame_starter_asof` into each `data/predictions/nba_<date>_<HHMM>.json` player row from the confirmed starting five, only when the as-of time is before tip. Alternatively, write a research JSONL (for example `research/nba_specialist/logs/lineups_<date>.jsonl`: event_id, team, athlete_id, player, starter 0/1, status, source, fetched_at) at T−60, T−30 and T−5 min.
2. **Closing main spread and total.** Append event_id, home_spread, total, book, fetched_at at T−5 min per game to a JSONL (for example `research/nba_specialist/logs/close_lines_<date>.jsonl`). This separates close from forecast-time line.
3. **Counterfactual "teammate sits" PMFs (Test 2 blocker).** For each material Q/DTD/Doubtful teammate, rerun the forecast with that teammate set to Out. Log `markets.<m>.pmf_if_out[<athlete_id>]` (or a sidecar `nba_<date>_<HHMM>.cond.json`) in the same snapshot as the served PMF. This replaces the ρ proxy with the model's own availability features.
4. **Status timeline plus outcome.** For every listed player: status at T−90, T−30 and T−5 min, and played (minutes > 0) from the final box. This gives play rates by status and by how late the status was set. At about 40 listed players per night, Questionable reaches 100+ rows in roughly 3 weeks.
5. **Volume.** At the Dec rate of about 5 Kalshi-legged games per date, the 100-held-out-game gate needs about 20 more slates if the holdout is the next 20 dates. A fresh forward holdout from Dec 17 onward is the cleanest path.
6. **Hit-rate angle to watch, not act on.** Track 85–95% NO legs with a DTD/Q teammate as a separate cohort in the forward tracker. If the Dec 12–13 shortfall (−5.5 pt) persists over 10+ more slates, the cheaper fix is to avoid those legs in parlays rather than to model them.
