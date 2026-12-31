# CLA-918 — Walk-Forward Validation: PP1 time-on-ice share (pass 4)

**Author:** Claude Architect (Worker 7) · **Run:** 2026-12-30, 04:44–05:10 AM PT · **Catalog item:** NHL-04 in `research/discovery/niche_micro_stats_catalog.md` · **Sport:** NHL only (the feature does not exist in the other five core sports; CLA-523 covered the cross-sport analogue)

Research only. No bet, no RFQ, no production edit, no daemon touched, no SQLite file opened, nothing committed. No outcome for a game on or after December 27, 2026 was read (section 2.3).

## 1. Verdict

**Reject for promotion, and close the family.** This is the seventh brief on NHL-04. It adds four tests the earlier six did not run, and all four come back null against the price.

| # | New test in this pass | Result | Decision |
|---|---|---|---|
| 1 | Per-date expanding walk-forward, pre-game mid as offset, 6 as-of arms × 2 training regions, 1,370 out-of-fold legs on 10 test dates | No arm beats the raw mid beyond noise in any of 48 cells. The best of the 32 power-play cells is −0.00010 Brier (t −0.28). Trained on all legs, every arm at mid ≥ 0.90 is within ±0.0003 of the mid's 0.0531 | **Reject** |
| 2 | Perfect-foresight ceiling: the same walk-forward given tonight's realised PP share, PP minutes and team PP minutes | Even with the answer known, the gain is at most −0.0012 Brier on PP1 legs (t −0.89) and at most −0.0003 at mid ≥ 0.90 (t −1.22). A pre-game forecast can capture only a fraction of that | **Family ceiling is below the noise** |
| 3 | New as-of feature: expected PP minutes = share × (team PP time drawn + opponent PP time conceded) | Null as a slope (t 0.02 at mid ≥ 0.90). One post-hoc tercile cell is negative (section 5.3), and it fades after December 10 | **Shadow tag only** |
| 4 | Dabble NHL legs from the full ledger (562 distinct legs through Dec 26), walk-forward against the model probability | The "less" under-bias (−9.1 ± 3.8 pp) is present in every PP class. A PP1 term makes the walk-forward worse (t 1.16) | **Reject PP1 as the explanation** |

What changes for tickets: nothing. The current candidate pool holds no NHL player series at all (section 8), and player NO ceilings are banned by the standing orders. The topic's remaining uses are an audit tag and a post-mortem field.

What I am confident in: the null against the mid. Six as-of arms, three oracle arms, bucket tables and a top-16 selection test agree. What I am less sure of: effects under about 3 points per standard deviation of share at 90c+ cannot be excluded on 15 slate dates (section 6).

**Recommendation:** do not queue a pass 5. Reopen only on one of the two triggers in section 10.3.

## 2. Data

### 2.1 Sources read

| Source | Content | Rows used |
|---|---|---|
| `CLA-616_scripts/j616.jsonl` | Graded Kalshi NHL player legs with as-of PP share (`sh10`), last-game share, PP class, last pre-game quote, realised PP seconds | 2,871 legs, all ≤ Dec 26 |
| `CLA-523_scripts/nhl_sg523.jsonl` | ESPN skater-games with PP seconds, goals, assists, shots | 11,412 skater-games, 317 games, Oct 28 – Dec 26 |
| `data/iteration/dabble_2026-12-29/dabble_ledger.csv` | Graded Dabble legs with the model probability | 562 distinct NHL legs, Oct 28 – Dec 26, after the date filter |
| `data/prewarm_pool/latest_pool.json` | Series names only (no outcomes) | NHL series census |
| `research/nhl/oos_toi_pp_alt_2026-12-25/results.json` | An independent model-side test of PP usage | Cross-check (section 7.3) |

Files written by this pass are in `research/claude_architect/reports/CLA-918_scripts/` (section 11).

### 2.2 Analysis panel

Tracked Kalshi points NO legs (`KXNHLPTS`), one row per leg, with a pre-game mid and an as-of share:

| Sample | Legs | Dates | Hit | Mid | Residual ± SE | Brier (mid) |
|---|---:|---:|---:|---:|---:|---:|
| All | 2,100 | 15 | 83.0% | 82.1% | +0.9 ± 1.0 | 0.131 |
| Mid ≥ 0.85 | 974 | 15 | 90.2% | 89.8% | +0.5 ± 1.1 | 0.087 |
| Mid ≥ 0.90 | 473 | 15 | 93.2% | 92.2% | +1.0 ± 1.5 | 0.063 |

Dates: December 3–12, 16–18, 21 and 26. Standard errors are clustered by slate date throughout. "Residual" is hit rate minus mean mid, in percentage points.

### 2.3 What limits the data, and holdout hygiene

- **No new unsealed games exist.** `data/raw/grading/` now holds 338 ESPN NHL files against 317 in CLA-152. I read only the header date of each file. All 21 new files are games of December 27–29 PT, which are sealed. They were not opened further.
- **Capture gap.** There is no ESPN file for December 12–15 or December 18–25 PT. Features for the December 26 slate are 9–11 days old. Section 4 shows the class survives that gap.
- **The Dabble ledger dated December 29 contains sealed rows.** The jq program drops every row with `event_date ≥ 2026-12-27` before anything is emitted.
- **One hygiene flag for Blaine.** A memory note written by another lane quotes a December 28 hit rate. I did not use it. It is a leak of a sealed number into shared notes and is worth cleaning up.
- **Tracked legs are points NO only.** NHL has no `*PROT` series, so there is no protected-floor panel to test.
- **One partial season, 15 slate dates.** Every promotion gate in this repo needs more dates than that (section 6).
- `python3` is refused in this runner. Every number comes from inline `jq`. The prototype in section 9 is unexecuted Python written against the jq.

## 3. Feature definitions

All features for a leg use only games that started before the leg's slate date.

| Name | Exact definition |
|---|---|
| Team PP seconds (game) | Sum of the team's skater PP seconds ÷ 5 |
| `sh10` (`pp_share_l10`) | Player PP seconds ÷ team PP seconds, summed over the player's last 10 dressed games on file with this team; needs 5+ games |
| `shl` | Same ratio in the player's last game on file |
| PP1 / PP2 / noPP | PP1: team rank ≤ 5 over the last 5 team games and `sh10 ≥ 0.45`. PP2: not PP1 and `sh10 ≥ 0.15`. noPP: below 0.15. Cuts are CLA-152's and were not retuned |
| `tpp10` | Mean of the team's PP seconds over its last 10 games on file |
| `con10` | Mean PP seconds the opponent conceded over its last 10 games on file |
| **`exp_pp_min`** (new) | `sh10 × (tpp10 + con10_opponent) / 2 / 60`. Panel terciles cut at 1.63 and 2.91 minutes |
| `HVPP_NO90` tag (new, post hoc) | NO leg, mid ≥ 0.90, `exp_pp_min ≥ 2.91` |
| `stale_days` | Slate date minus the team's last game on file |
| Oracle fields (post-game only) | Realised share minus `sh10`; realised player PP minutes; realised team PP minutes |

One correction to a sibling extract: `j616.st.team_pp_sec` is the skater sum ÷ 4, not ÷ 5 (the ratio to my team table is exactly 1.25 on all 2,192 matched legs). Realised share here is `1.25 × pp_sec / team_pp_sec`, capped at 1, so it is on the same scale as `sh10`.

## 4. Is the feature still valid across the capture gap?

Unique player-games behind the tracked legs, by age of the feature:

| Feature age | PP1-class player-games | Mean `sh10` | Realised share | Played ≥ 0.45 that night | Mean abs. error |
|---|---:|---:|---:|---:|---:|
| 0–3 days | 510 | 0.677 | 0.678 | 88.2% | 0.141 |
| 4–7 days | 110 | 0.693 | 0.674 | 88.2% | 0.135 |
| 8+ days (Dec 26) | 117 | 0.686 | 0.677 | 94.0% | 0.131 |

The class is as accurate after an 11-day gap as after 2 days. PP roles are that stable. So the December 26 slate is a fair forward day for the class even though its features are old.

## 5. Walk-forward results (Devon's build, Maya's reading)

### 5.1 Design

- For each test date D (the 6th date onward: Dec 8, 9, 10, 11, 12, 16, 17, 18, 21, 26), fit on all legs dated before D and score D. Ten folds, 1,370 out-of-fold legs.
- Model: `logit(p) = logit(mid) + a + c·x`, two parameters, Newton steps. The mid is an offset, so an arm can only win by adding information to the price.
- Arms. **R**: recalibrated mid (`a + b·logit(mid)`). **Z**: shift only. **S**: `sh10 − 0.45`. **C**: PP1 dummy. **D**: `shl − sh10` (role change). **P**: `exp_pp_min − 2`.
- Oracle arms (realised data, 7 test dates): **O**: realised share minus `sh10`. **V**: realised player PP minutes. **T**: realised team PP minutes.
- Two training regions: all legs, or legs at mid ≥ 0.85 only.
- Score: Brier of the arm minus Brier of the raw mid on the same legs. Negative means the arm is better. The SE is on the paired difference, clustered by date.

Out-of-fold legs: hit 83.9% against mid 82.0% (all); 91.9% against 89.9% (mid ≥ 0.85); 94.4% against 92.3% (mid ≥ 0.90).

### 5.2 Arm minus mid, Brier (trained on all legs)

| Arm | All (n 1,370; mid 0.1267) | Mid ≥ 0.85 (629; 0.0744) | Mid ≥ 0.90 (306; 0.0531) | PP1 legs (719; 0.1378) |
|---|---:|---:|---:|---:|
| R recalibrated mid | +0.00021 (t 0.57) | −0.00006 (t −0.29) | −0.00027 (t −0.90) | −0.00015 (t −0.33) |
| Z shift | +0.00017 (t 0.64) | +0.00012 (t 0.78) | −0.00011 (t −0.64) | −0.00012 (t −0.36) |
| S share | +0.00048 (t 0.77) | +0.00034 (t 0.97) | +0.00024 (t 0.49) | −0.00007 (t −0.31) |
| C PP1 class | +0.00045 (t 1.42) | +0.00030 (t 1.13) | +0.00006 (t 0.20) | +0.00028 (t 1.24) |
| D role change | +0.00027 (t 0.94) | +0.00015 (t 0.99) | −0.00005 (t −0.36) | −0.00010 (t −0.28) |
| P expected PP minutes | +0.00029 (t 0.82) | +0.00018 (t 0.89) | 0.00000 (t 0.02) | −0.00002 (t −0.10) |
| **Oracle** O realised share change | +0.00032 (t 0.36) | +0.00091 (t 1.87) | −0.00001 (t −0.06) | −0.00118 (t −0.89) |
| **Oracle** V realised PP minutes | +0.00052 (t 1.57) | +0.00003 (t 0.15) | −0.00027 (t −1.22) | +0.00071 (t 1.75) |
| **Oracle** T team PP minutes | +0.00035 (t 0.37) | −0.00008 (t −0.19) | +0.00012 (t 0.54) | +0.00019 (t 0.14) |

Arm D has 1,343 legs (27 lack a last-game share). Oracle arms have 1,012–1,023 legs on 7 dates.

Trained on mid ≥ 0.85 legs only, every arm is **worse** than the mid at mid ≥ 0.85 (+0.0007 to +0.0014; t 0.8 to 2.3) and flat at mid ≥ 0.90 (−0.00004 to +0.00099). A narrower training set does not rescue anything.

Reading:

- **No as-of arm helps.** Among the four power-play arms (S, C, D, P) the most favourable of 32 cells is −0.00010 (role change on PP1 legs, t −0.28). The two control arms that carry no power-play information (R, Z) do no better than −0.00076 (recalibrated mid on PP1 legs, trained at 85c+, t −1.11). All of it is inside noise.
- **Fold weights are not evidence.** The share coefficient was positive in all 10 folds (0.12 to 0.64) and still lost forward. The sign flips when training on 85c+ legs. CLA-904 and CLA-916 saw the same pattern.
- **The oracle bounds the family.** Realised share change has the expected sign in all 7 folds (−0.54 to −0.97): when a player gets more PP time than usual, his points NO leg misses more. But knowing it in advance is worth at most −0.0012 Brier on PP1 legs, and that is not distinguishable from zero.
- **What a pre-game source could capture.** CLA-152 measured the correlation between last game's deviation and tonight's surprise at 0.25. That is about 6% of the oracle's variance, or roughly −0.0001 Brier. Arm D, which is exactly that forecast, came in at −0.00010 on PP1 legs. A projected-lines scraper (NHL-05) would sit between the two and still below anything measurable here.

### 5.3 Bucket tables (15 dates; hit vs mid; residual ± SE in points)

**Class × mid band**

| Mid band | PP1 | PP2 | noPP |
|---|---|---|---|
| under 0.80 | 71.5 vs 73.1, −1.6 ± 2.5 (432) | 66.0 vs 68.5, −2.5 ± 3.8 (150) | 72.5 vs 70.7, +1.8 ± 4.4 (138) |
| 0.80–0.85 | 89.3 vs 82.4, **+6.9 ± 1.8** (280) | 87.0 vs 82.9, +4.1 ± 3.8 (92) | 8 of 8 |
| 0.85–0.90 | 87.7 vs 87.1, +0.6 ± 2.5 (235) | 86.4 vs 87.8, −1.4 ± 2.6 (235) | 93.1 vs 88.3, +4.8 ± 4.2 (29) |
| 0.90–0.95 | 91.0 vs 92.1, −1.1 ± 2.0 (144) | 94.7 vs 91.8, +3.0 ± 1.6 (209) | 91.8 vs 92.4, −0.7 ± 3.6 (85) |
| 0.95+ | 13 of 14 | 10 of 10 | 4 of 4 |

The 0.80–0.85 band runs above the mid in both PP classes. That is the price-band effect CLA-337 and CLA-616 already reported; it is not a PP contrast.

**Mid ≥ 0.90 by share band:** under 0.15, +0.1 ± 3.2 (96); 0.15–0.45, +2.7 ± 1.6 (205); 0.45–0.65, +6.0 ± 2.0 (45); 0.65 and up, −2.8 ± 2.7 (127). No monotone pattern, same as CLA-152 with December 26 added.

**Expected PP minutes (new feature)**

| Tercile | Mid ≥ 0.85 | Mid ≥ 0.90 |
|---|---|---|
| Low (under 1.63 min) | 93.1 vs 90.8, +2.3 ± 1.7 (403) | 93.8 vs 92.3, +1.6 ± 1.9 (260) |
| Middle | 89.3 vs 88.8, +0.4 ± 2.0 (336) | 98.1 vs 91.9, +6.2 ± 1.7 (108) |
| High (2.91 min and up) | 86.8 vs 89.5, −2.7 ± 1.9 (235) | **86.7 vs 92.5, −5.8 ± 2.9 (105)** |

The high cell at 90c+ is the one negative worth a second look. It is 105 legs on 44 players and 23 teams; 101 of them are "NO 3+ points" on first-unit players.

| Check on the `HVPP_NO90` cell | Result |
|---|---|
| December 3–10 | 56 of 67 (83.6%) against a 92.3% mid |
| December 11–26 | 35 of 38 (92.1%) against a 92.8% mid |
| Concentration | 14 misses in 11 team-games; three games hold 2 each |
| Walk-forward as a flag (trained on mid ≥ 0.85) | Flag coefficient negative in all 10 folds (−0.42 to −0.58). Brier at 90c+ improves by 0.00107 ± 0.00063, **t −1.70**. Flagged test legs: 57 of 66 (86.4%) against a 92.5% mid and an 88.2% arm |
| Walk-forward trained on mid ≥ 0.90 only | −0.00109 ± 0.00081, t −1.36 |

It does not reach t 3.0, it was picked out of about 60 bucket cells, and it came from the first week. It is logged as a shadow tag (section 9). Its practical message is one the standing orders already carry: do not sell 3+ point ceilings on heavy power-play players.

**Feature age:** with fresh features (0–3 days), PP1 legs are −0.2 ± 1.4 (784) and other legs −0.6 ± 1.5 (663). At 90c+: −1.3 ± 2.5 (109) and −0.2 ± 1.4 (220). Stale features are not hiding an effect.

**December 26 forward day:** PP1 85.5% vs 83.0% (124); PP2 85.1% vs 83.6% (101); noPP 77.6% vs 77.2% (49). At 90c+: PP1 27 of 28, PP2 38 of 38, noPP 7 of 7.

A caution on the cells with tiny error bars: when nearly every leg hits, the sample SE collapses. Judge those cells by counts, not by the ± value.

### 5.4 Does it help pick legs? (top 16 per slate)

Each test date, take the 16 highest-probability legs on distinct players, ranked by the arm or by the mid.

| Ranked by | Legs | Hits by arm | Hits by mid | Shared picks |
|---|---:|---:|---:|---:|
| S share | 158 | 149 | 149 | 146 |
| C class | 158 | 150 | 149 | 148 |
| P expected PP minutes | 158 | 149 | 149 | 149 |
| D role change | 158 | 146 | 147 | 154 |
| Oracle O | 112 | 106 | 107 | 98 |
| Oracle V | 112 | 107 | 107 | 108 |

The mid alone picks 149 of 158 (94.3%). No arm, including the oracle, picks better.

## 6. Power: what 15 dates can and cannot see

In-sample offset slopes at mid ≥ 0.90 (473 legs, 15 dates; date-clustered):

| Feature | Slope ± SE | z | Smallest effect detectable at 3 SE | Dates needed for t 3.0 if the point estimate were true |
|---|---:|---:|---|---:|
| Share (`sh10`) | −0.54 ± 0.54 | −1.00 | 3.0 points per SD of share | about 135 |
| PP1 class | −0.51 ± 0.27 | −1.93 | 5.7 points, PP1 vs not | about 36 |
| Role change | −0.83 ± 0.67 | −1.24 | 2.3 points per SD | about 88 |
| Expected PP minutes | −0.15 ± 0.12 | −1.26 | 3.1 points per SD | about 85 |
| Oracle: realised share change | −2.49 ± 1.28 | −1.94 | — | — |

The in-sample signs at 90c+ all lean the same way (first-unit NO ceilings a little weak). None is significant, and the walk-forward says they earn nothing. In-sample z-values overstate, so the "dates needed" column is a floor. The NHL season has roughly 100 more slate dates (my estimate, not a schedule count); only the class contrast could plausibly be settled this season, and only if it is real.

## 7. Dabble 16-leg accuracy (new ledger, 562 distinct NHL legs)

### 7.1 Against the model probability (403 legs with one)

Classes for Dabble legs use the share cuts only (PP1 at `sh10 ≥ 0.45`, PP2 at 0.15, unknown under 5 games on file), without the team-rank condition. Of the 562 legs, 40 are from December 26, which no earlier brief on this topic had.

| Side, class | Legs | Dates | Hit | Model | Residual ± SE |
|---|---:|---:|---:|---:|---:|
| Less, PP1 | 99 | 15 | 58.6% | 65.2% | −6.6 ± 4.3 |
| Less, PP2 | 63 | 15 | 69.8% | 72.1% | −2.2 ± 5.6 |
| Less, noPP | 43 | 14 | 62.8% | 72.7% | −9.9 ± 3.0 |
| Less, unknown role | 89 | 12 | 55.1% | 71.5% | −16.4 ± 8.3 |
| **Less, all** | 294 | 23 | 60.5% | 69.7% | **−9.1 ± 3.8** |
| More, PP1 | 89 | 10 | 66.3% | 58.3% | +8.0 ± 4.9 |
| **More, all** | 109 | 13 | 67.0% | 58.8% | **+8.2 ± 3.4** |

Shots plus points "less": 55.7% against 67.2% on 221 legs, which reproduces the overnight December 30 pass exactly.

Raw hit rates on all 562 legs still order the way CLA-431 said: "less" on noPP 77.3% (88), PP2 75.0% (112), PP1 64.3% (126), unknown role 57.7% (104). But among legs that carry a model probability, noPP "less" hit 62.8%, about the same as PP1 "less". The class ordering is mostly leg type and line, which the model already ranks.

### 7.2 Walk-forward (model probability as offset, 5+ training dates)

| Comparison, "less" legs (231 test legs, 18 dates) | Brier difference ± SE | t |
|---|---:|---:|
| Learned shift vs model | +0.00136 ± 0.00863 | 0.16 |
| PP1 dummy vs learned shift | +0.00236 ± 0.00204 | 1.16 |
| Share slope vs learned shift | +0.00739 ± 0.00752 | 0.98 |
| Unknown-role dummy vs learned shift | −0.00235 ± 0.00437 | −0.54 |

- The under-bias is real but shrinking. The learned shift went from −0.84 to −0.41 across folds, and it over-corrects: test legs hit 61.9% against a 68.6% model and a 56.2% shifted model.
- A PP1 term makes it worse. PP class does not explain the Dabble under-bias.
- Only the unknown-role dummy keeps its sign in all 18 folds (−0.36 to −0.91). It is a coverage flag (fewer than 5 games on file), not a power-play signal, and it is not significant.
- "More" legs (95 test legs, 8 dates): the PP1 dummy is worse than the model (+0.0172, t 2.13).

**For 16-leg slips:** keep CLA-337's rule to skip unknown-role NHL legs, because it costs nothing. Drop the claim that PP1 "less" is specifically worse than other NHL "less" legs; the data do not separate them once the model probability is taken into account. The general NHL "less" haircut belongs to the Dabble calibration owner, not to this feature.

### 7.3 Independent cross-check

A model-side lane ran its own test on December 25 (`research/nhl/oos_toi_pp_alt_2026-12-25/results.json`: 49 slates split 33 discovery / 13 holdout / 3 forward, game-clustered bootstrap). Its PP-usage contrasts for points NO at 80–97% and shots unders all failed, and `any_promoted` is false. Two lanes with different code reach the same answer.

## 8. Tail-total and team-total boosters

Games with 5+ earlier games on file for both teams: 230 games, 32 dates. Goals exclude the shootout winner.

| Split | Games | Realised PP seconds | Goals | 8+ goals | 10+ goals | A team scores 6+ |
|---|---:|---:|---:|---:|---:|---:|
| Expected PP time, low third | 76 | 498 | 5.59 | 23.7% | 6.6% | 13.2% |
| middle third | 77 | 542 | 6.66 | 29.9% | 14.3% | 24.7% |
| high third | 77 | 563 | 6.46 | 26.0% | 9.1% | 20.8% |
| **Oracle:** realised PP time, low third | 76 | 306 | 5.76 | 17.1% | 6.6% | 15.8% |
| middle third | 71 | 509 | 6.37 | 29.6% | 8.5% | 16.9% |
| high third | 83 | 765 | 6.57 | 32.5% | 14.5% | 25.3% |

- Expected PP time correlates 0.073 with realised PP time and 0.101 with total goals. CLA-152 had 0.07 and 0.11 on the same 230 games; nothing moved.
- Even realised PP time correlates only 0.119 with total goals. Against the DraftKings close (69 games) the expected-PP correlation with the residual is 0.10.
- Team level (460 team-games), against a Poisson baseline built from recent scoring (baseline 10.8% for 6+ goals, realised 10.2%): slope per +40 s of expected PP time is +0.29 ± 0.18 (z 1.64) for 6+ and +0.11 ± 0.11 (z 0.95) for 5+. The oracle is weaker still (z 1.15 and 0.79).

**No booster rule.** "NO over 9.5" and "NO team over 5.5" legs get no veto and no boost from power-play features. The z 1.64 cell is logged as context only; it has no price baseline.

**Pool census.** The current candidate pool lists four NHL series: `KXNHLTEAMTOTAL` (53 legs), `KXNHLSPREAD` (25), `KXNHLTOTAL` (6), `KXNHLGAME` (1). There is no NHL player series and no NHL `*PROT`. So NHL-04 has no Kalshi ticket leg to act on today, whatever its merit.

## 9. Shadow output (log only)

Nothing here changes a probability, a ticket or a slip. The leg probability stays the last fresh mid.

**Schema `cla918.nhl04.wf.v1`** (one JSON row per NHL player leg seen pre-game):

| Field | Type | Meaning |
|---|---|---|
| `ts_utc`, `slate_date`, `leg` | string | Build time, Pacific slate date, `ticker:side` |
| `team`, `opp`, `player`, `stat`, `rung`, `side` | string/int | Parsed from the ticker |
| `mid`, `ask`, `width`, `quote_age_min` | number | Last pre-game quote |
| `pp_share_l10`, `pp_share_last`, `pp_class` | number/string | Section 3 |
| `exp_team_pp_sec`, `exp_pp_min` | number | `(tpp10 + con10)/2` and share × that ÷ 60 |
| `feat_stale_days` | number | Informational; the class holds to 11 days |
| `tags` | array | `HVPP_NO90`, `ROLE_UNKNOWN`, `PP1`, `STALE_8PLUS` |
| `p_leg` | number | Equals `mid` |
| `p_shadow` | number | `sigmoid(logit(mid) − 0.45)` when `HVPP_NO90`, else `mid`. Never used for selection |
| `verdict` | string | Always `LOG_ONLY` |
| `result`, `realised_pp_share`, `realised_pp_min`, `deploy_delta` | number/null | Filled after grading |

The −0.45 is the last-fold flag coefficient from section 5.3. The fold intercept is left at zero because learned intercepts lose to the raw mid (arm Z).

**Pseudocode** (the Python port is `CLA-918_scripts/cla918_pp1_wf_shadow.py`, unexecuted here):

```
for leg in nhl_player_legs(slate):
    hist  = player_games(leg.player, leg.team, before=slate.date)[-10:]
    share = sum(pp_sec) / sum(team_pp_sec) if len(hist) >= 5 else None
    exp_team = (mean(team_pp_sec, last 10) + mean(opp_pp_conceded, last 10)) / 2
    exp_min  = share * exp_team / 60 if share is not None else None
    tags = []
    if share is None:                                   tags += ["ROLE_UNKNOWN"]
    if leg.side == "no" and leg.mid >= 0.90 and exp_min is not None and exp_min >= 2.91:
                                                        tags += ["HVPP_NO90"]
    p_shadow = sigmoid(logit(leg.mid) - 0.45) if "HVPP_NO90" in tags else leg.mid
    emit(row with p_leg = leg.mid, p_shadow, tags, verdict = "LOG_ONLY")
```

**Audit uses that are safe today**

- Pre-bet: an NHL Dabble leg tagged `ROLE_UNKNOWN` is skipped when another leg is available (existing CLA-337 rule).
- Post-mortem: `deploy_delta ≥ +0.25` on a missed leg is recorded as a deployment surprise. Section 5.2 says such misses could not have been priced in advance.

## 10. Promotion criteria and ledger

### 10.1 Multiple-testing count

This pass scored about 234 cells: 72 walk-forward cells, 27 in-sample slopes, 59 bucket cells, 6 flag checks, 9 selection rows, 34 Dabble cells and 27 game or team cells. **Promoted: 0.** With that many looks, about 11 cells beyond ±2 SE are expected by chance. CLA-616 alone counted about 210 more on this topic. Rows are in `CLA-918_scripts/multiple_testing_ledger.jsonl`.

### 10.2 What a promotion would need

All of the following, on dates not used here:

1. Paired Brier difference against the fresh mid with date-clustered t ≤ −3.0, on legs at mid ≥ 0.90.
2. At least 30 unseen slate dates and 300 affected legs.
3. Same sign in both halves of the forward window.
4. For the `HVPP_NO90` tag specifically: 150+ flagged legs on 25+ unseen dates hitting at least 4 points under their mid.
5. A single-contract paper test first, a ledger entry for every version tried, and Blaine's sign-off.

At the December rate of roughly 7 flagged legs per slate, item 4 takes about 22 slates. Because player NO ceilings are banned, clearing it would confirm the ban, not open a bet.

### 10.3 Reopen triggers

- Kalshi lists an NHL `*PROT` player series or the pool starts carrying NHL player legs. Then the star-floor lead from CLA-152 (first-unit YES 1+ point) has a price to be tested against.
- Blaine opens results for December 27 onward and at least 25 further slate dates are on disk.

Until one of those happens, more passes on these 15 dates only add to the multiple-testing count.

## 11. Files

Folder `research/claude_architect/reports/CLA-918_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `tgraw918.jsonl` | 634 | Team-games: PP seconds drawn and conceded, goals for and against |
| `p918.jsonl` | 2,871 | Leg panel with `tpp10`, `con10`, staleness and realised PP fields |
| `wf918.jsonl` | 22,502 | Out-of-fold rows for 9 arms × 2 training regions, with fold weights |
| `res_wf918.jsonl` | 18 | Walk-forward cells |
| `res_slopes918.jsonl` | 7 | In-sample slopes with date-clustered SE |
| `res_buckets918.json` | 1 | Bucket tables |
| `d918.jsonl` | 562 | Distinct Dabble NHL legs with as-of share and realised PP fields |
| `res_dabble_wf918.json` | 1 | Dabble walk-forward |
| `multiple_testing_ledger.jsonl` | 9 | Cell counts by pass |
| `cla918_pp1_wf_shadow.py` | — | Shadow tagger and walk-forward helper, unexecuted |
| `README.md` | — | The jq programs and golden values |

No heavy compute was needed; every pass ran in seconds on the box and nothing was sent to a cloud provider.
