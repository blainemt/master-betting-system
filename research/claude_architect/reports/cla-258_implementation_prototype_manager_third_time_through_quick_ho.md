# CLA-258: Implementation prototype — manager third-time-through quick-hook index (MLB-04)

Chief Quant & Pre-Live Auditor (Claude). Written 2026-12-27 (PT). Research, spec and prototype only: no database, production module, order path, RFQ, daemon or git state was touched. Scope is MLB, one of the six core sports.

## Executive summary

1. **The prototype is built and has been run.** `CLA-258_scripts/qh3_index.py` (684 lines) computes the index from the starter box files on disk, keeps an as-of state, and writes shadow rows and leg annotations. 53 unit tests pass. This is the first time the per-start test owed since CLA-031, CLA-070 and CLA-168 has been executed (19,174 starts, 2023–2026).
2. **The index is real.** A team's quick-hook tendency repeats year to year (r = 0.41, 90 team pairs), carries over to pitchers new to the team (r = 0.33), and predicts the next quick hook out of sample: 12.3% / 15.7% / 18.9% across the bottom, middle and top third of teams (z = 7.1 on 12,766 starts).
3. **It does not reach the legs this program buys.** On 5,241 real 2026 Kalshi NO strikeout ceilings at 90c or more with a quote under 5c wide, the long-leash flag moved hit-minus-ask by +0.20 points (SE 1.07). The veto hypothesis left open by CLA-168 is not supported.
4. **Why:** quick hooks happen to starters who are pitching well. YES strikeout floors lost in 3.3% of quick-hook starts against 8.0% overall; floors are lost to knock-outs and openers. NO ceilings lose at about the same rate in normal (9.8%), quick-hook (9.1%) and long (11.5%) outings.
5. **Two defects in the specification pre-registered in CLA-168 were found and fixed.** Its index is not centred (league observed/expected 1.18 in 2024), so its quick-hook flag fired on 54% of 2024 starts. The feed now uses rank thirds across the 30 teams.
6. **Verdict: do not promote.** Ship the shadow tag and the `exit_class` post-mortem label only. No probability adjustment, no veto, no selector.
7. **One lead, not a finding:** teams that run many starts under 10 outs see YES strikeout floors hit less than the Kalshi mid implies (slope z = −3.2 on 3,399 legs at 85c or more; one season; borderline after correcting for the number of tests). Forward gate in section 9.
8. **Not verified:** manager identity (no manager table on disk, so every row is keyed on team); MLB legs on Dabble; Kalshi pitcher-outs ladders; anything after 2026-09-27.

Evidence labels: **[W]** chronological walk-forward on test seasons 2024, 2025, 2026 (14,392 starts); **[K]** real 2026 Kalshi strikeout-ladder quotes joined to results; **[D]** arithmetic derived from those; **[A]** assumption; **[H]** hypothesis, not tested.

---

## 1. Verdict and gates

The gates are the ones CLA-168 fixed before any per-start file had been read (its section 8). The 2024–2026 scores are therefore out-of-sample for the index definition.

| Gate | Test | Result | Pass? |
|---|---|---|---|
| **G0 existence** | Year-over-year correlation of the team-season quick-hook rate, r ≥ 0.25 | Quick hook: 0.45 raw rate, 0.41 observed/expected (95% interval 0.19–0.54, resampling teams). Long leash: 0.30 (0.07–0.48) | **Pass** for quick hook. Long leash is mostly a pitcher trait (section 5.3) |
| **G1 score** | Brier of base + index against base on 90%+ legs, negative every season and 2 SE below zero pooled | Change ×10⁻⁴ on 90%+ legs: outs floors 10–12 +0.17, 13–15 −0.17, outs ceilings 19–21 −0.06, strikeout floors −0.18, strikeout ceilings +0.01, none beyond 1 SE. The 760 NO legs at outs 16–18 got worse: +1.88 (z 9.3) | **Fail** |
| **G2 calibration** | 90%+ classes within ±0.5 point pooled | Unchanged by the index: floors 10–12 outs gap −1.52 → −1.54; strikeout floors −1.37 → −1.27; outs ceilings +0.89 → +1.03 | **Fail** (no probability use) |
| **G3 sorting** | NO ceilings: residual in the top long-leash third minus bottom third ≤ −1.5 points, z ≤ −2.5, same sign every season | Outs ceilings 19–21: −1.79 points, z −2.44; by season −4.31, −0.83, −0.28. Strikeout ceilings 8–10: +0.65 (wrong sign) | **Fail** (misses on z, fading, and reversed on strikeouts) |
| **G4 market** | Flagged NO strikeout ceilings at least 1.0 point worse against the ask than unflagged, z ≤ −2, on ≥ 300 flagged legs and ≥ 30 dates | 2026: 1,032 flagged legs on 184 dates, flagged minus unflagged +0.20 points (SE 1.07) | **Fail** (run retrospectively on 2026; CLA-168 had specified 2027) |
| **Hygiene** | Prior dates only, openers excluded, constants frozen, manager changes reset | Verified by test for the first three. Manager resets are implemented and tested but inactive: no manager table | Partial |

Decision by use:

| Pipeline in the brief | Decision | Basis |
|---|---|---|
| Protected YES floors (*PROT strikeouts 2+, 3+) | **No use** | Index slope on the mid: −0.07 per SD (z −0.9). Quick-hook starts lose floors less often than average |
| NO ceilings (8+ to 12+ strikeouts) | **No veto** | G4 fail: +0.20 (SE 1.07). Ceilings run 1.86 points under the ask in every third of the index |
| Right-tail breakouts (YES on a high rung) | **No use** | Same contracts as the NO ceilings seen from the other side; no sorting |
| Tail-total and spread boosters | **No use** | Not testable here; `research/live_snipe/tail_total_boosters.py` has no MLB branch (0 matches for `mlb`); CLA-168's reject stands |
| Dabble 16-leg accuracy | **No use** | Middle rungs: Brier change +1.0 ×10⁻⁴ (outs 16–18) and −0.4 ×10⁻⁴ (strikeouts 4–7), both inside 1.3 SE. No MLB Dabble legs on disk |
| Combo multiplier efficiency | **No effect** | No probability moves |
| Pre-bet audit and post-mortem | **Adopt as annotation** | `exit_class` separates how a pitcher leg lost with no judgment call (section 5.7) |

---

## 2. What was built

Everything is in `research/claude_architect/reports/CLA-258_scripts/`.

| File | What it is | Status |
|---|---|---|
| `qh3_index.py` | The library and command line: labels, as-of state, index, rank, flags, shadow row, validator, leg annotator, Kalshi ticker parser | Executed |
| `test_qh3_index.py` | 53 unit tests (synthetic fixtures plus invariants on the real files) | 53 passed |
| `run_qh3_walkforward.py` | Existence, mechanism, model-leg and real-leg tests; writes `out/wf_results.json` | Executed twice; second run reproduced every summary figure byte for byte |
| `summarize_results.py` | Prints the figures quoted here from `wf_results.json` | Executed |
| `fixtures/probables_demo_2027-04-01.csv`, `fixtures/managers_template.csv` | Input examples for the forward command and the manager table | — |
| `run_cla168_asis/` | Output of the CLA-168 script run unchanged | Executed, exit code 0 |
| `out/shadow_mlb04_2026.jsonl` | 4,802 shadow rows, one per 2026 start, with the result block filled | Validated |
| `out/shadow_mlb04_20270401.jsonl` | Two rows from the forward command on a made-up 2027 slate | Validated |
| `out/kalshi_k_legs_2026_85c_plus.jsonl` | 13,221 annotated real legs at 85c or more on the side bought, graded | — |
| `out/team_open_2027.jsonl` | Opening index, rank and flags for each of the 30 teams | — |
| `out/state_final.json` | State through 2026-09-27; the input for a 2027 slate | — |
| `out/qh_starts.parquet`, `out/team_season_oe.jsonl`, `out/cuts_through_*.json`, `out/summary.txt` | Per-start features, team-season table, cut points, printed figures | — |

Run order:

```sh
S=research/claude_architect/reports/CLA-258_scripts
python3 -m pytest -q $S/test_qh3_index.py -p no:cacheprovider
python3 $S/qh3_index.py build --src research/freebuff_runs/fbq529_work --out $S/out
python3 $S/run_qh3_walkforward.py --src research/freebuff_runs/fbq529_work --out $S/out
python3 $S/summarize_results.py
python3 $S/qh3_index.py slate --state $S/out/state_final.json --cuts $S/out/cuts_through_2026.json \
        --probables $S/fixtures/probables_demo_2027-04-01.csv --date 2027-04-01 --out $S/out
```

Two things to know about the folder:

- `out/kalshi_k_legs_2026.jsonl` (72 MB) and `out/qh_starts.jsonl` (39 MB) are full-size twins of the slim extract and the parquet file. I tried to delete them and the deletion was refused by the session's permissions, so they are still there. Their content is correct; they are safe to delete.
- The CLA-168 script ran first time with no change. The new module reproduced its features to 1e-15 on all 19,174 starts when first built; the code for those columns was not edited afterwards.

---

## 3. Data and as-of discipline

| Source | Content | Use |
|---|---|---|
| `research/freebuff_runs/fbq529_work/box_starters_2023..2026.parquet` | 19,174 starter lines (first pitcher listed per side): outs, batters faced, pitches, runs, strikeouts, team | Labels and state |
| `…/games_2023..2026.parquet` | Game date, home team, game type (all regular season) | Dates |
| `…/kalshi_k_quotes.parquet` | 31,815 Kalshi `KXMLBKS` strikeout-ladder contracts for 2026 with the last pre-game bid and ask and the result | Real-leg test |

Checks made [verified by execution]:

- No duplicate game-team rows; no missing batters-faced or pitch counts; the listed starter equals the schedule's probable pitcher in 99.85% of rows.
- 31,676 of 31,815 quote rows have a two-sided quote stamped before first pitch (median 15 minutes before, minimum 5). 31,310 join to the pitcher who actually started (4,433 pitcher-games on 184 dates). The 366 that do not join are markets on a pitcher who did not start; they are dropped.
- Kalshi's settled result equals "box strikeouts ≥ rung" on 100% of joined rows.
- Every feature of a start uses dates strictly before it. `QuickHookState.apply_date` (`qh3_index.py:314`) computes the features of every start of a date first and adds that date's outcomes afterwards, so a doubleheader cannot see its own first game. Three tests cover this, one of them on the real files (features through 2024-06-15 are identical with and without later dates in the input).

No manager table is on disk. Web access is withheld in this runner by design and I did not route around it. Every row is tagged `mgr_source = "team_proxy"`. The code path for a manager table exists and is tested (section 4.6).

---

## 4. Exact definitions

Constants are at `qh3_index.py:39-53`. Those marked **P** were pre-registered in CLA-168 and are unchanged.

### 4.1 Start labels (`classify_start`, line 66)

From the starter's final box line:

| Label | Definition | Constant |
|---|---|---|
| `opener` | batters faced ≤ 9 and pitches ≤ 40 | P |
| `elig` | not an opener and batters faced ≥ 18 | P |
| `exit_w3` | `elig` and batters faced ≤ 21 (left before the fourth batter of the third pass) | P |
| `qh3` quick hook | `exit_w3`, runs ≤ 2, pitches ≤ 95 | P |
| `ko3` knock-out | `exit_w3`, runs ≥ 3 | P |
| `pc3` pitch-count exit | `exit_w3`, runs ≤ 2, pitches > 95 | new label for the remainder |
| `long3` long leash | `elig` and batters faced ≥ 25 | P |
| `short10` | outs < 10 | P |

`exit_class` is one of `opener`, `early_ko` (under 18 batters, 3+ runs), `early_short` (under 18 batters, ≤ 2 runs), `qh3`, `ko3`, `pc3`, `normal` (22–24 batters), `long3`.

Share of all starts [verified]:

| Season | Starts | Opener | Eligible | Quick hook | Knock-out | Long leash | Under 10 outs |
|---|---|---|---|---|---|---|---|
| 2023 | 4,782 | 4.7% | 88.0% | 11.0% | 11.5% | 30.0% | 11.0% |
| 2024 | 4,790 | 3.2% | 89.8% | 13.9% | 11.5% | 28.3% | 8.9% |
| 2025 | 4,800 | 2.7% | 89.7% | 14.4% | 12.1% | 26.4% | 8.8% |
| 2026 | 4,802 | 5.3% | 86.6% | 13.2% | 12.1% | 26.1% | 11.9% |

CLA-168's one-day estimate of 13.8% for the quick-hook rate was right.

### 4.2 Expected rate (`QuickHookState.expected`, line 198)

```
leash bucket = mean pitches over the pitcher's last 10 starts before the date:
               <80 | 80–89.9 | 90–97.9 | 98+ | unknown (fewer than 3 earlier starts)
e_qh   = (league quick hooks in the bucket before the date + 20 × league rate) / (eligible in bucket + 20)
e_long = the same with long-leash starts
```

The league table is expanding over all earlier dates. Until 200 eligible starts exist (the first weeks of 2023) the league rate is a placeholder (0.14 and 0.35) and rows carry `prior_placeholder = 1`.

### 4.3 The index (`shrunk_index`, line 105)

For a team (or team-manager pair) on a date, from earlier dates only:

```
O, E            = quick hooks and expected quick hooks over the key's eligible starts this season
O_prev, E_prev  = the same for the previous season under the same key
r_prev          = (O_prev + 20) / (E_prev + 20)
index           = (O + 10 × r_prev) / (E + 10)          # 1.0 = typical, above 1 = quicker hook
```

The long-leash index is the same with `long3`. Three variants are also produced, none pre-registered:

- **leave-pitcher-out** (`idx_lpo`): the same ratio with the probable starter's own starts removed from O and E in both seasons. It asks what the manager does with his other pitchers.
- **pitcher own** (`pitcher.qh3_idx`): (O + 5) / (E + 5) over all of the pitcher's earlier eligible starts.
- **unconditional team rates** (`u_tto3`, `u_short10`, `u_outs`): share reaching the 19th batter, share under 10 outs, outs per start, shrunk as in `starter_features_v3.py:32-45`.

### 4.4 Defect 1: the pre-registered index is not centred

The expected rates come from an all-history table and the league got quicker after 2023. League observed over expected, eligible starts [verified]:

| Season | Quick-hook rate | Observed / expected, as pre-registered | After recalibration |
|---|---|---|---|
| 2023 | 12.5% | 1.15 | 1.09 |
| 2024 | 15.5% | 1.18 | 0.95 |
| 2025 | 16.1% | 1.12 | 0.97 |
| 2026 | 15.2% | 1.03 | 0.96 |

So "1.0" did not mean league-typical. With cut points fitted on earlier seasons, as CLA-168 specified, the top quick-hook "third" held 54% of 2024 starts and the pre-registered quick-hook flag fired on 54%, 36% and 24% of starts in 2024, 2025 and 2026.

Fix (`features`, lines 289-302): each start's expected rate is also stored multiplied by the league's own observed/expected ratio as of that date (`e_qh_c`), and the centred index is observed over that. Dividing the finished index by the league ratio is not equivalent and I tried it first: the league ratio is barely shrunk and a team ratio is, so the quotient over-corrected (mean log index −0.115 in 2024).

### 4.5 Defect 2: fixed cut points drift even after centring

The recalibrated ratio still sits 3–5% from 1 (table above), and with fixed cuts the 2026 thirds were 50% / 30% / 20%. A within-season trend that an expanding ratio lags would produce this [H; not tested]. The same drift is visible in the third pre-registered flag: `u_short10 > 0.15` fired on 6.5%, 6.2% and 16.1% of starts in 2024–2026 as short starts rose league-wide.

Fix (`team_pct_table`, line 221; `flags_for`, line 407): the feed ranks each team's centred index among all 30 teams as of the slate date (mid-rank percentile) and uses thirds of that rank. Rank thirds are 33% / 33% / 33% in every season by construction. Flag rates with ranks: long-leash 21%, 24%, 19%; quick-hook 33% every season.

### 4.6 Flags

| Flag | Rule in the feed | Pre-registered wording (kept as `flags_uncentred_prereg`) |
|---|---|---|
| `long_leash_no_ceiling_caution` | long-leash rank in the top third and quick-hook rank in the bottom third | same, on the uncentred index against fixed cuts |
| `quick_hook_mid_floor_caution` | quick-hook rank in the top third | same |
| `short_start_team_floor_caution` | `u_short10` > 0.15 | same. Drifts; section 9 replaces it with a rank for the forward test |

A manager change resets O, E and the prior, because the key is `team|manager`. Input: a CSV with `team_id, manager_id, from_date, to_date` (inclusive ISO dates; template in `fixtures/`). Test `test_manager_change_resets_the_index` covers the reset and the fallback to the team key.

---

## 5. Results

### 5.1 The CLA-168 script, unchanged [W]

It ran to completion. Its conditional arm against its base arm showed no consistent sign: for outs ≥ 18 the Brier change ×10⁻⁴ was +2.6, −3.9, +3.9 in 2024, 2025, 2026. Its year-over-year correlation of raw team rates was 0.446 (quick hook) and 0.392 (long leash) on 90 pairs. Output is in `run_cla168_asis/`.

### 5.2 Existence (gate G0) [W]

120 team-seasons, 141 eligible starts each on average.

| Measure | Quick hook | Long leash |
|---|---|---|
| Year-over-year r, raw rate (90 pairs) | 0.45 | 0.39 |
| Year-over-year r, observed/expected | 0.41 (95% interval 0.19–0.54) | 0.30 (0.07–0.48) |
| By pair of seasons | 0.43, 0.37, 0.50 | 0.23, 0.38, 0.30 |
| **Pitchers new to the team** this season against the team's ratio last season (84 pairs, 55 starts each) | **0.33** (0.14–0.48) | 0.12 (−0.08–0.32) |
| Returning pitchers (89 pairs) | 0.33 (0.09–0.47) | 0.23 (−0.06–0.47) |
| Same season, two disjoint halves of the pitching staff (113 team-seasons) | 0.39 (0.24–0.53) | 0.24 (0.08–0.40) |
| Implied true spread of the ratio between teams (SD) | 0.24 | 0.14 |

Intervals resample whole teams. The quick-hook tendency is a property of the team: it shows up on pitchers who were not there the year before, and in two halves of a staff that share no pitcher. The long-leash tendency is weaker and does not clearly carry to new pitchers.

"Team" may be the manager, the front office or the pitching plan. The data cannot separate them without a manager table.

### 5.3 Mechanism: does the index predict the event? [W]

12,766 eligible starts in 2024–2026. Teams are placed in thirds by rank as of the date.

| | Bottom third | Middle | Top third | Top minus bottom, after expected | By season |
|---|---|---|---|---|---|
| Quick-hook rate | 12.3% | 15.7% | 18.9% | +5.5 points (SE 0.8, z 7.1) | +6.0, +6.8, +3.7 |
| Expected | 15.7% | 16.3% | 16.8% | | |
| Long-leash rate | 26.0% | 29.5% | 35.3% | +8.1 points (SE 1.0, z 8.5) | +7.4, +9.3, +7.6 |
| Expected | 28.8% | 29.2% | 30.0% | | |

Brier score for predicting the event, change against the league expected rate (×10⁻⁴; negative is better):

| Predictor | Quick hook | Long leash |
|---|---|---|
| League expected rate (level) | 0.1285 | 0.2050 |
| × team index | −9.5 (z −3.6) | −7.4 (z −1.4) |
| × team index, pitcher left out | −6.3 (z −2.5) | **+23.3 (z +4.4, worse)** |
| × pitcher's own ratio | −1.9 (z −0.7) | −36.0 (z −5.5) |
| Fitted on earlier seasons: team (pitcher left out) + pitcher | −11.6 (z −4.0) | −35.6 (z −5.7) |

Fitted weights on earlier seasons, team (pitcher left out) against pitcher: quick hook 0.24, 0.55, 0.61 against 1.42, 1.08, 0.93; long leash −0.07, 0.07, 0.14 against 1.78, 1.34, 1.30.

Reading: **the quick hook has a real team component; the long leash is the pitcher's.** A long-leash "team" index mostly restates which pitchers are on the staff. That matters because the flag CLA-168 left open was the long-leash one.

### 5.4 Model legs, walk-forward [W]

Design as pre-registered: train on seasons before T, test on T, ridge logistic per rung. Base = the pitcher's as-of form (outs, batters faced, pitches, strikeouts and runs per batter over the last 10 starts, career starts, home). 302,232 leg rows from 14,392 starts. Standard errors are date-clustered bootstraps (400 draws, seed 258).

This base is a seven-feature stand-in. The specialist's fitted models cannot be re-run (its data folders are empty on disk). It over-predicts floors by 1.4–2.2 points, so read the columns as differences, not levels.

Brier change against base, ×10⁻⁴ (z in brackets):

| Leg class | Legs | Base Brier | + team index, centred | + team index, as pre-registered | + pitcher own | + specialist-style team rates |
|---|---|---|---|---|---|---|
| Outs ≥ 10–12 (YES floors) | 43,176 | 0.0855 | +0.41 (1.0) | +0.84 (2.2) | −1.20 (−3.6) | −0.31 (−0.3) |
| Outs ≥ 13–15 | 43,176 | 0.1675 | +0.37 (1.3) | +1.00 (2.0) | +0.57 (1.4) | +2.63 (1.8) |
| Outs ≥ 16–18 | 43,176 | 0.2241 | +1.01 (1.2) | −0.13 (−0.1) | +4.10 (1.8) | +2.72 (1.8) |
| Outs ≥ 19–21 (NO ceilings) | 43,176 | 0.1162 | +0.76 (1.3) | +0.26 (0.3) | +7.06 (3.9) | +2.65 (3.2) |
| Strikeouts ≥ 2–3 (YES floors) | 28,784 | 0.1050 | −1.42 (−2.3) | −0.31 (−0.8) | −0.74 (−1.9) | +0.60 (1.5) |
| Strikeouts ≥ 4–7 | 57,568 | 0.2007 | −0.44 (−0.6) | +1.48 (2.8) | −0.05 (−0.1) | +0.78 (1.4) |
| Strikeouts ≥ 8–10 (NO ceilings) | 43,176 | 0.0720 | +0.38 (1.6) | +0.63 (3.2) | +2.38 (4.4) | +0.01 (0.0) |

The largest change is 0.0007 Brier. The pre-registered, uncentred index makes four of seven classes worse at z ≥ 2.

Legs the base model rated 90% or higher (not folded: YES legs and NO legs separately):

| Class and side | Legs | Predicted | Hit, base | Gap (SE) | Hit with index | Gap with index |
|---|---|---|---|---|---|---|
| YES outs ≥ 10–12 | 29,824 | 94.88% | 93.36% | −1.52 (0.23) | 93.32% | −1.54 |
| YES outs ≥ 13–15 | 4,699 | 91.88% | 89.64% | −2.25 (0.53) | 89.79% | −2.09 |
| NO outs ≥ 19–21 | 12,260 | 93.52% | 94.41% | +0.89 (0.32) | 94.53% | +1.03 |
| YES strikeouts ≥ 2–3 | 16,065 | 94.84% | 93.46% | −1.37 (0.21) | 93.54% | −1.27 |
| NO strikeouts ≥ 8–10 | 28,895 | 95.41% | 95.84% | +0.43 (0.14) | 95.82% | +0.39 |

Hit rates move by 0.15 point at most.

Sorting inside those 90%+ legs (gate G3), top rank third minus bottom third, residual in points:

| Legs | Sorted by | Hit top / bottom | Difference (SE) | z | 2024, 2025, 2026 |
|---|---|---|---|---|---|
| NO outs ≥ 19–21 | long leash | 93.19% / 94.73% | −1.79 (0.73) | −2.44 | −4.31, −0.83, −0.28 |
| NO strikeouts ≥ 8–10 | long leash | 96.30% / 95.65% | +0.65 (0.37) | +1.78 | +1.25, +0.22, +0.55 |
| YES outs ≥ 10–12 | quick hook | 93.61% / 93.25% | +0.85 (0.56) | +1.51 | +0.46, +0.67, +1.40 |
| YES outs ≥ 13–15 | quick hook | 88.45% / 89.98% | −1.54 (1.60) | −0.97 | −5.52, −1.29, +1.77 |
| YES strikeouts ≥ 2–3 | quick hook | 93.89% / 93.41% | +0.58 (0.52) | +1.10 | −0.01, +1.17, +0.61 |

The one cell with the predicted sign and size is outs NO ceilings by long leash. It misses the z bar, it shrank from −4.3 to −0.3 over three seasons, and the strikeout ceilings go the other way. The 2026 Kalshi pull holds one pitcher-outs market per start at about 50% (CLA-168, section 4.6), so there is no 90%+ outs ceiling to protect in any case.

### 5.5 Real Kalshi strikeout legs, 2026 [K]

Legs are priced at the last quote before first pitch. "Tight" means bid-ask under 5c, with the width rounded to cents before the comparison. NO ask = 1 − YES bid. Flags and thirds are the rank version; nothing about 2026 was used to set them.

**NO ceilings at 90c or more, tight: 5,241 legs, 3,805 pitcher-games, 184 dates.**

| | Legs | Hit | Ask | Mid | Hit − ask (SE) |
|---|---|---|---|---|---|
| All | 5,241 | 92.18% | 94.04% | 93.11% | −1.86 (0.43) |
| Long-leash third: bottom | 1,698 | 91.99% | 94.02% | | −2.03 (0.73) |
| middle | 1,736 | 92.28% | 94.03% | | −1.74 (0.71) |
| top | 1,807 | 92.25% | 94.06% | | −1.81 (0.72) |
| **Long-leash flag: flagged** | 1,032 | 92.34% | 94.04% | | flagged − unflagged **+0.20 (1.07)** |
| unflagged | 4,209 | 92.14% | 94.04% | | |
| Pre-registered flag: flagged | 1,202 | 92.35% | 94.01% | | +0.25 (0.98) |
| Quick-hook flag: flagged | 1,728 | 92.59% | 94.02% | | +0.65 (0.88) |

By rung, hit − ask: 7+ −1.41, 8+ −1.42 (SE 0.64), 9+ −3.50 (0.74), 10+ −1.70 (0.85), 11+ −1.59 (1.42), 12+ −0.09. This repeats the shortfall CLA-168 reported from a different pull. In dollars: a NO ceiling bought at the average 94.04c returned 92.18c, a loss of $1.98 per $100 staked.

The shortfall is the same in every third of the index. Slope of the hit on the long-leash index with the mid as an offset: −0.078 per SD (z −1.5); with the pitcher left out −0.059 (z −1.2); pitcher's own ratio +0.021 (z 0.3). At any quote width the shortfall is larger (−3.01, SE 0.48) and the flag still does nothing (+0.18, SE 1.18).

What this test can and cannot exclude [D]: the flag contrast has an SE of 1.07 points in one season. It gives no support to a veto, but a true 1-point effect would need about four to five seasons to show at z = 2. Section 5.7 explains why I do not expect one.

**YES floors at 90c or more, tight: 1,958 legs, 1,929 pitcher-games, 177 dates.**

| | Legs | Hit | Ask | Mid | Hit − ask (SE) |
|---|---|---|---|---|---|
| All | 1,958 | 92.03% | 92.46% | 91.37% | −0.43 (0.67) |
| 2+ strikeouts | 867 | 93.31% | 92.63% | | +0.68 (0.87) |
| 3+ | 762 | 91.47% | 92.36% | | −0.89 (1.03) |
| 4+ | 247 | 88.66% | 92.27% | | −3.61 (2.13) |
| Quick-hook flag: flagged | 693 | 91.77% | 92.51% | | flagged − unflagged −0.48 (1.38) |
| Short-start flag: flagged | 291 | 90.38% | 92.33% | | −1.79 (1.90) |
| Long-leash flag: flagged | 349 | 94.27% | 92.33% | | +2.88 (1.43) |

The long-leash flag looks helpful on floors here (+2.9, z 2.0; +3.3, z 2.8 at any width). In the next band down, 85–90c, the same flag reads −4.1 (z −1.9). Two adjacent bands with opposite signs is noise, and 48 flag contrasts were computed in all; none clears the z of about 3.1 that many tests require.

**Whole ladder, YES result against the YES mid, tight: 27,233 legs.** Hit 42.67%, mid 42.46%. Slope per SD: long leash +0.045 (z 1.6), quick hook −0.012 (z −0.4). The mid already holds whatever the index knows.

### 5.6 The one lead: short-start teams and YES strikeout floors [K, H]

`u_short10` is the team's shrunk share of starts under 10 outs. It is an opener and early-exit measure, not a third-pass one. On YES floors:

| Cell | Legs | Slope per SD on the mid (SE) | z | Flag (`u_short10` > 0.15): flagged − unflagged, hit − ask |
|---|---|---|---|---|
| 85c or more, tight | 3,399 | −0.124 (0.039) | −3.2 | −2.18 (1.65) on 494 flagged |
| 90c or more, tight | 1,958 | −0.124 (0.061) | −2.0 | −1.79 (1.90) on 291 |
| 85–90c, tight | 1,441 | | | −2.81 (2.63) on 203 |
| Ladder rungs 2–3, tight | 4,288 | −0.083 (0.038) | −2.2 | |

The sign is the same in all six YES-floor cells (−1.79, −1.19, −2.81, −1.24, −2.18, −1.21). A slope of −0.124 on a 90% leg is about 1.1 points per standard deviation [D]. It is one season, and roughly 150 slopes were computed, so z = −3.2 is at the edge of what chance alone produces. It fits the post-mortem below: openers and early knock-outs are where floors die. It is a lead to test forward, not a rule.

### 5.7 Why the third-pass index does not reach these legs [K]

One row per pitcher-game with a tight 90c+ leg, by how the start ended.

| Exit class | NO ceilings: games | lost | YES floors: games | lost |
|---|---|---|---|---|
| Opener | 49 | 0.0% | 20 | 60.0% |
| Early, 3+ runs | 125 | 0.8% | 68 | 30.9% |
| Early, ≤ 2 runs | 140 | 3.6% | 62 | 9.7% |
| Third-pass knock-out | 475 | 2.7% | 220 | 13.6% |
| **Third-pass quick hook** | 507 | **9.1%** | 246 | **3.3%** |
| Pitch-count exit | 46 | 21.7% | 24 | 4.2% |
| Normal (22–24 batters) | 1,373 | 9.8% | 696 | 7.0% |
| Long leash (25+) | 1,090 | 11.5% | 593 | 4.7% |
| All | 3,805 | 8.8% (334) | 1,929 | 8.0% (155) |

- **Floors.** A quick hook is, by definition, the removal of a starter who allowed two runs or fewer. He has usually banked his strikeouts already: floors lost in 3.3% of quick-hook starts. Openers, early knock-outs and third-pass knock-outs are 16% of games and 41% of floor losses. A quick-hook index points at the wrong exits.
- **Ceilings.** A NO ceiling loses when the pitcher is striking batters out. That happens in normal outings (40% of losses), long ones (37%) and quick-hook ones (14%) at similar rates: 9.8%, 11.5%, 9.1%. Pulling him three batters earlier removes little of the risk.

### 5.8 Opening index for 2027

`out/team_open_2027.jsonl` lists each team's previous-season ratio shrunk toward 1, its rank and its flags. Six teams open with the long-leash flag, ten with the quick-hook flag, and five of those ten also carry the short-start flag (counted from the file). These are 2026 tendencies under the team key. A manager change over the winter voids a row, and the file cannot know about one.

---

## 6. Shadow output schema

Three record types. None places, sizes or vetoes anything: `action` is always `none_shadow_only` and the validator rejects any other value.

### 6.1 Shadow row: `cla258.mlb04.quick_hook.shadow.v1`

One JSON line per probable starter per slate. Built by `shadow_row` (line 434), checked by `validate_shadow_row` (line 471).

| Field | Type | Meaning |
|---|---|---|
| `schema`, `sport` | string | Version tag; always `MLB` |
| `slate_date`, `game_pk`, `team_id`, `pitcher_id`, `pitcher_name`, `player_norm` | | Keys. `player_norm` is the letters-only lowercase name with accents folded |
| `built_at_utc`, `asof`, `state_through` | string | Build time; always `prior_dates_only`; last date in the state. The validator rejects a row whose state is not before its slate |
| `mgr_key`, `mgr_source` | string | `team|manager` or `team|team`; `manager` or `team_proxy` |
| `qh3.idx`, `qh3.idx_raw`, `qh3.idx_lpo`, `qh3.league` | float | Centred index; the pre-registered uncentred value; pitcher left out; league ratio used for centring |
| `qh3.num`, `qh3.exp`, `qh3.elig`, `qh3.num_prev`, `qh3.exp_prev` | | Inputs: observed, expected and eligible this season; previous season |
| `qh3.pct`, `qh3.tercile` | float, 0/1/2 | Mid-rank percentile among the 30 teams; its third |
| `long3.*` | | The same block for the long leash |
| `pitcher.leash_bucket`, `.mean_pit_l10`, `.n_starts`, `.qh3_idx`, `.long3_idx`, `.e_qh`, `.e_long` | | The pitcher's own bucket, pitch count, ratios and expected rates |
| `u_tto3`, `u_short10`, `u_outs` | float | Unconditional team rates |
| `prior_placeholder` | 0/1 | 1 while league rates are placeholders |
| `flags`, `flags_uncentred_prereg` | array | Rank-based flags; the CLA-168 wording for comparison |
| `p_base`, `p_adj`, `leg_refs` | null, null, [] | Reserved. Stay null: no probability use is supported |
| `result` | object or null | After the game: `outs`, `bf`, `pitches`, `runs`, `k`, `exit_class` |

Example (forward command, state through 2026-09-27, abridged):

```json
{"schema": "cla258.mlb04.quick_hook.shadow.v1", "sport": "MLB", "slate_date": "2027-04-01", "game_pk": 900001,
 "team_id": 147, "pitcher_id": 608331, "player_norm": "maxfried", "asof": "prior_dates_only",
 "state_through": "2026-09-27", "mgr_key": "147|team", "mgr_source": "team_proxy",
 "qh3": {"idx": 0.9704, "idx_raw": 1.0057, "idx_lpo": 0.9198, "league": 1.0333, "num_prev": 19.0,
         "exp_prev": 18.779, "pct": 0.4167, "tercile": 1},
 "long3": {"idx": 0.9383, "idx_lpo": 0.887, "pct": 0.2833, "tercile": 0},
 "pitcher": {"leash_bucket": "b0", "mean_pit_l10": 78.3, "n_starts": 94, "qh3_idx": 0.991, "long3_idx": 1.3785},
 "u_short10": 0.0695, "u_tto3": 0.8706, "flags": [], "action": "none_shadow_only", "result": null}
```

### 6.2 Leg annotation: `cla258.mlb04.quick_hook.leg.v1`

One line per leg and side. Built by `annotate_leg` (line 544).

| Field | Meaning |
|---|---|
| `leg_key` | `<ticker>|<side>`, or `<player_norm>_<stat>_<rung>|<side>` for a leg without a ticker (Dabble) |
| `gate_key` | `chcsimanaga18|KXMLBKS|6|yes`: the key `canonical_player_market_key` builds from a four-segment ticker (`research/live_snipe/preplacement_gate.py:429-458`), with a `PROT` suffix stripped as the gate does (`:424`) |
| `ticker`, `stat` (`k` or `outs`), `rung`, `side` | The leg is "stat ≥ rung", bought on `side` |
| `side_ask`, `side_bid`, `side_mid`, `width`, `tight` | Prices of the side bought; `tight` is width under 5c after rounding to cents |
| `leg_class` | `yes_floor` or `no_ceiling` at a side ask of 90c or more; `yes_right_tail` or `no_longshot` at 15c or less; `mid`; `unpriced` |
| `prot_required` | `true` for every YES leg. The annotation never relaxes *PROT |
| `flags`, `qh3_idx`, `long3_idx`, `qh3_tercile`, `long3_tercile` | Copied from the shadow row |
| `shadow_veto`, `veto_reasons` | Whether a caution applies to this leg class (rules below) |
| `replacement_rule` | Always `different_pitcher_same_leg_class` |
| `action` | Always `none_shadow_only` |

Caution rules, as pre-registered: a NO ceiling with the long-leash flag; a YES outs floor at 13–18 outs with the quick-hook flag; any YES floor with the short-start flag. On the evidence above the first two carry no information; they are logged so the forward record exists.

I did not confirm that a `KXMLBKSPROT` series exists. The parser accepts one and maps it to the same key.

### 6.3 How each consumer reads it

Nothing below is wired. Each is the smallest read that would let the consumer log the tag.

| Consumer | Join | What it may do with the row |
|---|---|---|
| **Kalshi parlay builder / pre-placement gate** (`research/live_snipe/preplacement_gate.py`; `scripts/place_combo.py`) | `gate_key`, or ticker and side | Copy `flags`, `shadow_veto` and `leg_class` into the ticket receipt as tags. No pass/fail effect. Protected Picks stays enabled and every YES player prop stays *PROT |
| **Dabble 16-leg builder** (`research/dabble16_daily/`) | `player_norm` + `slate_date` + stat | Log `qh3.tercile`, `long3.tercile`, `u_short10` beside pitcher more/less picks. The slip stays at exactly 16 legs; the tag changes no ranking |
| **Pre-bet audit** | `game_pk` + `pitcher_id`, or `player_norm` + date | Print one line per pitcher leg: flags, rank, `mgr_source`, `state_through`. Warn when `prior_placeholder` is 1 or the row is missing |
| **Post-mortem** | same | Fill `result.exit_class` from the box line and report losses by class, as in section 5.7 |

If a tag is ever promoted to a veto, the standing rules apply unchanged: a vetoed leg is replaced by the same class of leg on a **different pitcher**, never by a tighter rung on the same pitcher, and the same holds when a safer ceiling rung is at its exposure cap. Selection stays on hit probability, not on quote value.

### 6.4 State file: `cla258.mlb04.quick_hook.state.v1`

A JSON object, not a database (395 KB after four seasons). It holds each pitcher's last 10 starts, league tables, team-season and team-season-pitcher sums, and each team's latest key. `QuickHookState.from_json` refuses any other schema tag, and a round trip reproduces features exactly (`test_state_json_round_trip`).

---

## 7. Daily job (pseudocode)

```
# after the last game of day D-1 is final
state = QuickHookState.from_json(read("state.json"))
state.apply_date(D-1, finished_starts(D-1), manager_lookup)     # raises if D-1 <= state.last_date
write("state.json", state.to_json())

# before the first pitch of day D
pct = state.team_pct_table(season(D), manager_lookup, D)
for p in probable_starters(D):
    f   = state.features(p.team_id, p.pitcher_id, season(D), manager_lookup(p.team_id, D), pct)
    row = shadow_row(D, p.game_pk, p.team_id, p.pitcher_id, p.name, f, cuts, state.last_date)
    assert validate_shadow_row(row) == []
    emit(row)
    for leg in pitcher_legs(p):                                  # Kalshi rungs, Dabble lines
        emit(annotate_leg(row, leg.stat, leg.rung, leg.side, leg.yes_bid, leg.yes_ask, leg.ticker))

# after the game: fill row.result from the box line (classify_start) for the post-mortem
```

`qh3_index.py slate` is this second block for a probables CSV. Inputs for the first block are one box line per starter: batters faced, pitches, runs, outs, strikeouts.

---

## 8. Unit tests

`test_qh3_index.py`, 53 cases, 2.7 seconds.

| Group | Examples |
|---|---|
| Labels (15) | Opener bounds inclusive (9 batters, 40 pitches); window 18–21; 95 pitches is a quick hook and 96 a pitch-count exit; three runs is a knock-out; window exits split exactly three ways |
| Arithmetic (10) | Leash bucket edges; the index on a hand example ((8 + 10 × 44/39) / 15); no history gives 1.0; name folding for accents and hyphens |
| As-of (9) | Truncating the input does not change earlier features; a doubleheader's second game cannot see the first; dates must increase; openers stay out of the denominator; a new season starts from the previous ratio; a manager change resets; leaving the pitcher out removes only his starts; state round trip; centring pulls a league-wide shift back toward 1 |
| Rank and flags (4) | Mid-rank percentiles with ties; an unknown team is neutral; the upper third is strict; the default flags ignore drift that trips the pre-registered ones |
| Shadow row and legs (11) | A valid row passes; eight corruptions are each rejected, among them `action` ≠ shadow-only, sport ≠ MLB, state not before slate, unknown flag; ticker parse and `gate_key`; a 5c width is not tight; *PROT required on every YES leg |
| Real files (4) | 19,174 rows; label rates in range each season; centred league ratio within 6% of 1; rank flags near one third every season; no leak through 2024-06-15 |

---

## 9. Promotion criteria

Nothing is promoted now. The feed costs nothing to run in shadow from Opening Day 2027.

**Retired as rule candidates** (kept as logged tags only): the long-leash NO-ceiling veto, the quick-hook floor caution, and any probability adjustment from the index.

**One candidate carried forward: short-start teams on YES strikeout floors.** Frozen here, before any 2027 data:

| Item | Rule |
|---|---|
| Feature | `u_short10`, z-scored on 2023–2026 |
| Flag | Team in the top six of 30 by `u_short10` as of the slate (a rank, replacing the fixed 0.15) |
| Legs | Kalshi YES strikeout floors with ask ≥ 85c and width under 5c at the last pre-game quote |
| F1 slope | Offset-logit slope on the mid ≤ −0.06 per SD with date-clustered z ≤ −2.0 on 2027 alone; pooled 2026–2027 z ≤ −3.5 |
| F2 flag | Flagged minus unflagged hit − ask ≤ −1.5 points on ≥ 400 flagged legs over ≥ 60 dates, same sign in each half-season |
| F3 placebo | The same test on NO ceilings shows nothing (\|z\| < 2); otherwise it is a team effect, not a floor effect |
| F4 hygiene | Prior dates only; rank flag; quotes before first pitch; results graded from the box |
| Checks | 2027-07-15 and 2027-10-05. Fail F1 at the second check: retire |
| If it passes | A veto tag on YES floors only. Replacement is a floor on a different pitcher. Never a stake change, never a new leg |

Power [D]: the 2026 flag contrast had an SE of 1.65 points on 494 flagged legs. At the measured −2.2 points one more season cannot reach z = −2.5 on the flag alone, so F1 (the slope, z −3.2 in 2026) is the deciding gate and F2 is a consistency check.

**Manager table.** Before the index is read as a manager index: a table of team, manager, start and end dates for 2023 onward, checked against two sources. Then rerun `run_qh3_walkforward.py --managers`. I expect little change in the leg results [H].

Size of the prize [D]: the index cannot move a 90%+ leg by a measurable amount. For scale, CLA-168 put a one-point gain on one leg of a six-leg ticket at about $0.27 per $25 ticket.

---

## 10. Limits

- **No manager identity.** "Manager" is a team proxy throughout. The new-pitcher and split-staff results show a team-level tendency; they cannot say whose it is.
- **One season of prices, one market.** The real-leg test is 2026 Kalshi strikeout ladders. No Kalshi outs ladder, no sportsbook pitcher props, no MLB Dabble legs are on disk.
- **G4 was run on 2026, not 2027.** CLA-168 specified a forward test. The index definition predates any per-start read, so 2026 is out-of-sample for it, but the rank version of the flags was designed in this session. The pre-registered flag gives the same answer (+0.25, SE 0.98).
- **Weak base model.** The model-leg arms sit on a seven-feature logistic that over-predicts floors by 1.4–2.2 points. Results there are differences between arms.
- **Box-line conditioning.** "Clean" uses the final line, so a starter pulled after a two-run rally counts as a quick hook. CLA-168's stage 2 (state at the 18th batter) needs pitch-level data that is not on disk.
- **Many tests.** 48 flag contrasts (12 cells × 4 flags) and about 150 slopes (12 cells × 9, plus 4 ladder blocks × 10) on the Kalshi legs. I have treated z near 3 as borderline and z near 2 as noise.
- **Centring is approximate.** The recalibrated league ratio is 0.95–0.97. The rank thirds do not depend on it; the `idx` values do.
- **Boosters and totals were not tested.** No game-total data enters this pipeline.
- **Two oversized duplicate files remain** in `out/` because deletion was refused (section 2).

---

## 11. Code references

| Claim | Where |
|---|---|
| Pre-registered constants | `CLA-258_scripts/qh3_index.py:39-54` |
| Start labels and exit class | `qh3_index.py:66-93` |
| Expected rates by leash bucket | `qh3_index.py:198-212` |
| Index, centring, leave-pitcher-out, pitcher own | `qh3_index.py:238-312` |
| Outcomes added only after the date is featurised | `qh3_index.py:314-365` |
| Rank across teams | `qh3_index.py:221-236` |
| Flags (rank and pre-registered) | `qh3_index.py:407-427` |
| Shadow row and validator | `qh3_index.py:434-510` |
| Ticker parser, gate key, leg annotation | `qh3_index.py:513-585` |
| Existence, mechanism, model legs, Kalshi legs | `run_qh3_walkforward.py:183`, `:239`, `:298`, `:372` |
| Date-clustered bootstrap and offset logit with sandwich errors | `run_qh3_walkforward.py:54`, `:67`, `:100` |
| The specialist's unconditional hook features | `research/mlb_specialist/features/starter_features_v3.py:32-45` |
| Gate's canonical player-market key | `research/live_snipe/preplacement_gate.py:429-458` |
| Starter box and schedule builders | `research/freebuff_runs/fbq529_work/fetch_box.py`, `fetch_schedule.py` |

Line numbers in production files are as read at about 08:10 PT on 2026-12-27; other agents edit those files during the day.
