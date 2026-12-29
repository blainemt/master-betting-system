# CLA-308: Implementation prototype — follow-through on CLA-258 (MLB-04, manager third-time-through quick-hook index)

Chief Quant & Pre-Live Auditor (Claude). Written 2026-12-27 (PT). Research, spec and prototype only: no database, production module, order path, RFQ, daemon or git state was touched. Scope is MLB, one of the six core sports.

## Executive summary

1. **CLA-258 closed the quick-hook index and left one lead: teams that run many starts under 10 outs see YES strikeout floors hit less often than the Kalshi mid implies.** This brief builds the prototype for that lead and the evaluator for the forward gate CLA-258 froze. Both ran: 19,174 starts, 3,399 real 2026 gate legs, 52 unit tests passing, CLA-258's figures reproduced exactly (slope −0.124, z −3.2).
2. **The lead is weaker than z −3.2.** The feature is a team-level series, so the sample is 30 teams, not 182 dates. Clustered by team the z is −2.86. A team-label permutation gives p = 0.013 one-sided (about z −2.5). After 229 tests on these legs, that is a candidate, not a finding.
3. **It is not confirmed outside 2026.** On box-file strikeout floors (2+ strikeouts, rated 90%+ by a walk-forward base model), flagged teams ran 1.1 points worse in 2024, 1.0 in 2025 and 2.7 in 2026; each earlier season is about z −1. Within 2026 the first half is z −1.1 and the second half z −3.0.
4. **The mechanism is coherent.** The effect is the team's, not the pitcher's: with the starter's own starts removed the slope is unchanged (−0.131, z −3.2), and the pitcher's own short-start rate adds nothing (−0.007). Starters on flagged teams reached the 22nd batter in 57% of games against 68%, and every point of their extra floor losses came from starts that ended by the 21st batter.
5. **On the legs this program buys (90c+), the flag is not distinguishable from zero:** −1.25 points (SE 1.7), with opposite signs in the two half-seasons. The signal sits at 85–90c, where flagged floors hit 81.8% at an 87.0c ask.
6. **Verdict: no promotion.** Ship the shadow tag and the exit-class post-mortem only. The frozen gate is kept and made stricter in three ways: team-clustered z, permutation p, and the standing forward t ≥ 3.0 rule. The evaluator refuses to treat 2026 as a forward result.
7. **Expect two forward seasons, not one.** At the 2026 effect size one season reaches forward t ≥ 3.0 with about 45% probability and two seasons with about 82%. If the true effect is half that, 9% and 20%.
8. **Not verified:** manager identity (no manager table; rows are keyed on team), whether a `KXMLBKSPROT` series exists, MLB legs on Dabble, anything after 2026-09-27.

Evidence labels: **[W]** chronological walk-forward on box files, test seasons 2024–2026; **[K]** real 2026 Kalshi strikeout quotes joined to results (the season the lead was found on, so in-sample for the lead); **[D]** arithmetic derived from those; **[H]** hypothesis, not tested.

---

## 1. Verdict

### 1.1 What changed since CLA-258

| Question | CLA-258 | This brief |
|---|---|---|
| Slope of floor hits on the team short-start rate, against the mid | −0.124 per SD, z −3.2 (date-clustered) | Same estimate. z −2.86 clustered by team; permutation p 0.013 one-sided, 0.017 two-sided |
| Is it one or two teams? | Not tested | No. Dropping any one team leaves the slope between −0.107 and −0.158; weakest z −2.38 |
| Team or pitcher? | Not tested | Team. Pitcher left out: −0.131 (z −3.2). Pitcher's own rate: −0.007 |
| Seen before 2026? | Not tested | Direction only. Box-file contrast −1.1 (2024), −1.0 (2025), −2.7 (2026) |
| Stable within 2026? | Not tested | No. First half −0.070 (z −1.1), second half −0.166 (z −3.0) |
| The frozen top-six flag on 2026 | Not computed (the fixed 0.15 flag was) | −2.22 points (SE 1.54) at 85c+; −1.25 (SE 1.71) at 90c+ |
| Placebo on NO ceilings | Frozen as F3, not run | Run: slope +0.003 (z 0.07) on 7,375 legs |
| Forward gate | Frozen in prose | Coded, tested, replayed; three stricter checks added |

### 1.2 Decision by use

| Pipeline in the brief | Decision | Basis |
|---|---|---|
| Protected YES floors (*PROT strikeouts 2+, 3+) | **Shadow tag only.** No veto, no probability change | Section 5. Not confirmed outside 2026; null at 90c+ |
| NO ceilings | **No use** | Placebo: slope +0.003 (z 0.07); flag contrast +0.52 points (SE 1.11) |
| Right-tail breakouts | **No use** | Same contracts as the NO ceilings, seen from the other side |
| Tail-total and spread boosters | **No use** | Not testable here; `research/live_snipe/tail_total_boosters.py` has no MLB branch (0 matches for `mlb`, re-checked today) |
| Dabble 16-leg accuracy | **Log the tag** beside pitcher picks; the slip stays at exactly 16 legs and no ranking changes | No MLB Dabble legs on disk |
| Combo multiplier efficiency | **No effect** | No probability moves |
| Pre-bet audit and post-mortem | **Adopt the print line and the exit-class table** | Section 5.7: early exits are 8% of floor games and 24% of floor losses |

---

## 2. What was built

Everything is in `research/claude_architect/reports/CLA-308_scripts/`. The CLA-258 library is imported, not edited.

| File | What it is | Status |
|---|---|---|
| `floor_exit_risk.py` (419 lines) | As-of state, team short-start rate and rank, top-six flag, decomposition features, shadow row, validator, leg annotation, post-mortem table, `update` and `slate` commands | Executed |
| `forward_gate.py` | Evaluator for the frozen gate F1–F4 and the added checks F1b, F1c, F5; permutation; power table | Executed |
| `run_floor_risk_walkforward.py` | Parity, mechanism, box-file floors, Kalshi replay, decomposition, mediation; writes `out/` | Executed five times; identical figures each time |
| `summarize_results.py` | Prints the figures quoted here from `out/results.json` | Executed |
| `test_floor_exit_risk.py` | 52 unit tests | 52 passed, 8 seconds |
| `fixtures/probables_demo_2027-04-01.csv` | Input example for `slate` | — |
| `out/results.json`, `out/summary.txt` | Every figure in this report | — |
| `out/frozen_constants.json` | Mean 0.08881 and SD 0.04565 of the team rate over 2023–2026 starts; top six of 30; 85c; 5c | Frozen today |
| `out/state_final.json` | State through 2026-09-27, the input for the first 2027 slate (497 KB of JSON, not a database) | — |
| `out/team_short_open_2027.jsonl` | Opening rate, rank and flag for the 30 teams | — |
| `out/shadow_mlb04b_2026.jsonl` | 4,802 validated shadow rows for 2026 with results | — |
| `out/kalshi_k_gate_legs_2026.jsonl` | 10,774 graded annotations: 3,399 gate legs and 7,375 placebo legs. This is the pooled-prior input the gate needs in 2027 | — |
| `out/team_table_2026.json` | The as-of team rate for 30 teams on 184 dates (permutation input) | — |
| `out/test_ledger.jsonl` | The 110 test statistics computed here | — |

Run order (from the repository root):

```sh
S=research/claude_architect/reports/CLA-308_scripts
python3 $S/run_floor_risk_walkforward.py
python3 $S/summarize_results.py > $S/out/summary.txt
python3 -m pytest -q $S/test_floor_exit_risk.py -p no:cacheprovider
python3 $S/floor_exit_risk.py slate --state $S/out/state_final.json --constants $S/out/frozen_constants.json \
        --probables $S/fixtures/probables_demo_2027-04-01.csv --date 2027-04-01 --out $S/out
```

Python ran in this session, so everything above was executed rather than desk-checked. Inline scripts holding braces next to quotes were refused by the session's permissions; the analysis was run from saved script files instead.

---

## 3. Data and as-of discipline

| Source | Content | Use |
|---|---|---|
| `research/freebuff_runs/fbq529_work/box_starters_2023..2026.parquet` | 19,174 starter lines: outs, batters faced, pitches, runs, strikeouts, team | Labels and state |
| `…/games_2023..2026.parquet` | Game date, home team | Dates |
| `…/kalshi_k_quotes.parquet` | 31,815 Kalshi `KXMLBKS` strikeout contracts for 2026 with the last pre-game bid and ask and the result | Real-leg replay |
| `CLA-258_scripts/out/qh_starts.parquet` | CLA-258's per-start features | Parity check only |

Checks [verified by execution]:

- The new state reproduces CLA-258's team rate on all 19,174 starts with a maximum absolute difference of 0.0, both against its formula and against its saved file.
- 31,676 quote rows have a two-sided quote stamped before first pitch; 31,310 join to the pitcher who started (4,433 pitcher-games, 184 dates). Kalshi's result equals "box strikeouts ≥ rung" on 100% of joined rows.
- Every feature of a start uses dates strictly before it. `FloorRiskState.apply_date` (`floor_exit_risk.py:161`) computes the features of every start of a date and only then adds that date's outcomes. Three tests cover this; one rebuilds the real files truncated at 2024-06-15 and compares 6,000+ rows field by field.
- No file dated on or after 2026-12-27 was opened. The MLB files end on 2026-09-27. The untouched holdout for this lead is the 2027 season.

No manager table is on disk. Every row is tagged `mgr_source = "team_proxy"`. The manager lookup that CLA-258 built is passed through unchanged, so a manager table would re-key this feed as well.

---

## 4. Exact definitions

### 4.1 Frozen by CLA-258 (unchanged)

```
short10       = the start recorded fewer than 10 outs
r_prev        = (team short10 last season + 30 × 0.10) / (team starts last season + 30)
u_short10     = (team short10 this season + 15 × r_prev) / (team starts this season + 15)     # prior dates only
u_short10_z   = (u_short10 − 0.08881) / 0.04565                 # constants in out/frozen_constants.json
flag          = team is in the top six of 30 by u_short10 as of the slate date
gate legs     = Kalshi YES strikeout floors, ask ≥ 85c, bid-ask under 5c (rounded to cents), last quote before first pitch
```

Code: `u_rate` (`floor_exit_risk.py:57`), `team_short_table` (`:111`). Ties are broken by team id, so exactly six teams are flagged on every date once all 30 are known. Before that (the first days of 2023 only) a fifth of known teams, rounded down, is flagged.

The flag fired on 19.9%, 20.2%, 20.2% and 20.0% of starts in 2023–2026. It is not sticky: of the teams flagged on their first game of a season (five in 2024, six in 2025 and in 2026), three were still flagged on their last in each season, and they carried the flag on about half of their dates. Fourteen different teams carried it at some point on 2026 gate legs.

### 4.2 Decomposition features (new, exploratory, never flags)

| Field | Definition |
|---|---|
| `u_short10_lpo` | The team rate with the probable starter's own starts removed from both seasons |
| `u_early18` | Team share of starts facing fewer than 18 batters, shrunk the same way (placeholder 0.11) |
| `u_open` | Team share of opener starts (≤ 9 batters and ≤ 40 pitches), placeholder 0.04 |
| `p_short10`, `p_early18`, `p_open` | The pitcher's own rate over all earlier starts on disk: (events + 5 × league rate) / (starts + 5) |
| `last_pit`, `last_bf`, `n_starts`, `n_starts_team` | His previous start's pitch count and batters faced; starts on disk; starts for this team this season and last |

### 4.3 Flag and caution

One flag exists: `short_start_team_top6_floor_caution`. A leg annotation sets `shadow_veto = true` only when the leg is a gate leg and the team carries the flag. It is a log entry. `action` is always `none_shadow_only`, and the validator rejects any other value.

---

## 5. Results

### 5.1 Does the flag predict short starts? [W]

14,392 starts in 2024–2026; 2,894 on flagged teams. "After pitcher expected" subtracts a walk-forward logistic prediction built from the pitcher's own form and his own early-exit history (trained on earlier seasons only), so it asks what the team adds.

| Next-start event | Flagged | Unflagged | After pitcher expected: difference (SE by date; by team) | 2024, 2025, 2026 | Slope per SD, pitcher left out (z by date / team) |
|---|---|---|---|---|---|
| Under 10 outs | 14.9% | 8.6% | +2.18 points (0.67; 0.86) | +0.85, +1.71, +3.99 | 0.119 (4.1 / 2.9) |
| Under 18 batters | 16.4% | 10.0% | +1.78 (0.67; 1.01) | +0.87, +1.23, +3.25 | 0.097 (3.5 / 2.5) |
| Opener | 7.4% | 2.8% | +1.32 (0.37; 0.61) | +0.27, +1.69, +2.01 | 0.258 (4.3 / 2.8) |
| Fewer than 2 strikeouts | 12.5% | 7.4% | +2.23 (0.67; 0.74) | +0.74, +2.18, +3.76 | 0.081 (2.7 / 2.9) |
| Fewer than 3 strikeouts | 24.6% | 17.5% | +2.58 (0.85; 1.34) | −0.74, +3.21, +5.27 | 0.049 (2.2 / 1.9) |

Reading: most of the raw gap is the pitchers themselves (the expected rates already differ, 11.6% against 7.4% for short starts). About two points remain that belong to the team, and they survive removing the pitcher's own starts. The team part grew every season and is largest in 2026, the year short starts rose league-wide (CLA-258, section 4.1: 8.8% to 11.9%).

Pitchers making their first start for a flagged team: +5.6 points on short starts (SE 4.2, 160 starts). Too thin to read.

### 5.2 Strikeout floors in the box files, by season [W]

This is the only test with seasons the lead was not found on. No prices exist before 2026, so the yardstick is a walk-forward base model (CLA-258's seven pitcher-form features, trained on earlier seasons). Legs are "2+ strikeouts" on starts the base model rated 90% or higher.

| Season | Legs | Flagged legs | Hit, flagged | Hit, unflagged | Predicted, flagged / unflagged | Flagged − unflagged residual (SE by date; by team) | Slope per SD (z) |
|---|---|---|---|---|---|---|---|
| 2024 | 3,873 | 694 | 92.8% | 94.9% | 95.0% / 95.9% | −1.12 points (1.07; 1.49) | −0.022 (−0.3) |
| 2025 | 3,868 | 706 | 93.2% | 94.6% | 95.0% / 95.5% | −0.97 (1.05; 1.27) | +0.115 (+1.4) |
| 2026 | 3,829 | 663 | 91.4% | 95.0% | 94.6% / 95.4% | −2.74 (1.22; 1.20) | −0.192 (−3.5) |
| All | 11,570 | 2,063 | | | | −1.60 (0.64; 0.91) | −0.065 (−1.6) |

- The flag contrast has the same sign in all three seasons. 2024 and 2025 together come to −1.04 points with an SE of about 0.75 by date or 0.98 by team [D], so z is −1.4 or −1.1. That is direction, not confirmation.
- The slope, which is what gate F1 measures, is absent in 2024 and reversed in 2025.
- Adding the pitcher's own early-exit history to the base model changes nothing: −1.31, −1.04, −2.94.
- "3+ strikeouts" legs rated 90%+ (4,495): −0.41, −2.60, −0.71, each inside one SE. "4+" (548 legs) is too thin.

A base model is cruder than a market. A team effect the market misses should show at least as strongly against the base model, and in 2026 it does (−0.192 against the base, −0.134 against the mid). Its near-absence in 2024–2025 therefore counts against a stable effect.

### 5.3 The frozen gate replayed on 2026 Kalshi legs [K]

These are the legs the lead was found on. The replay checks the code and the inference; it cannot confirm the lead.

**Gate legs: 3,399 YES floors at 85c+ with a tight quote (2,947 pitcher-games, 182 dates, 30 teams).** Hit 88.97%, ask 90.19%, mid 89.17%.

| Inference for the slope of −0.1335 per SD | SE | z |
|---|---|---|
| Clustered by date (as CLA-258 froze it) | 0.0417 | −3.20 |
| Clustered by pitcher | 0.0429 | −3.11 |
| Clustered by team | 0.0466 | −2.86 |
| Team-label permutation, 2,000 draws: each team is given another team's whole feature path | 0.0544 | about −2.46; p = 0.013 one-sided, 0.017 two-sided |
| One leg per pitcher-game (2,947 legs; slope −0.124) | 0.0424 | −2.92 |
| Leave one team out, 30 fits | slope −0.107 to −0.158 | weakest −2.38 (95 legs removed), next −2.80 and −2.83 |

With CLA-258's scaling (mean and SD from 2023–2025) the same fit returns −0.124 with z −3.20, its published figure.

The permutation is the honest yardstick. Thirty teams carry the feature, a team's rate moves slowly, and a few teams with a good or bad run of floors can produce a slope by themselves. Under that yardstick the 2026 result is about 2.5 standard errors from zero, not 3.2.

**The top-six flag** (the frozen F2 rule, first computed here):

| Cell | Flagged legs | Hit / ask, flagged | Hit / ask, unflagged | Flagged − unflagged, hit − ask (SE by date; by team) | Half-seasons | Return per $100 staked, flagged / unflagged |
|---|---|---|---|---|---|---|
| 85c+ (gate cell) | 593 on 160 dates | 87.0% / 90.1% | 89.4% / 90.2% | −2.22 points (1.54; 1.78) | −1.77, −2.45 | −$3.39 / −$0.93 |
| 90c+ | 341 on 144 dates | 90.9% / 92.4% | 92.3% / 92.5% | −1.25 (1.71; 2.15) | +0.50, −2.46 | −$1.58 / −$0.23 |

### 5.4 Where the signal sits [K, descriptive]

| Split of the gate cell | Legs | Hit | Ask | Hit − ask | Hit − mid |
|---|---|---|---|---|---|
| 85–90c, flagged | 252 | 81.75% | 86.96% | −5.21 | −4.30 |
| 85–90c, unflagged | 1,189 | 85.45% | 87.14% | −1.69 | −0.76 |
| 90c+, flagged | 341 | 90.91% | 92.37% | −1.46 | −0.38 |
| 90c+, unflagged | 1,617 | 92.27% | 92.48% | −0.21 | +0.88 |
| Before July 1 | 1,472 | | | slope −0.070 (z −1.1) | |
| From July 1 | 1,927 | | | slope −0.166 (z −3.0 by date, −2.3 by team) | |
| Team rank 1–6 (flagged) | 593 | 87.02% | 90.07% | −3.06 | −2.05 |
| Rank 7–12 | 690 | 86.81% | 90.34% | −3.52 | −2.48 |
| Rank 13–18 | 692 | 89.02% | 90.26% | −1.25 | −0.23 |
| Rank 19–24 | 719 | 90.13% | 90.12% | +0.01 | +1.04 |
| Rank 25–30 | 705 | 91.49% | 90.15% | +1.33 | +2.35 |

Three things follow.

- The legs this program buys are 90c+. There the flag contrast is −1.25 with an SE of 1.7 and the two half-seasons disagree in sign. Nothing here supports removing a 90c+ floor.
- The 85–90c band carries the result, and every group in it loses to its ask. Floors priced 85–90c are poor legs with or without the flag.
- The pattern is a gradient across all 30 teams, not a top-six effect: ranks 7–12 were as bad as ranks 1–6. I have not re-cut the flag. Moving the cut after seeing these legs would spend the one clean forward test.

### 5.5 Team or pitcher? [K]

Slope on the mid, gate cell, one fit per row unless marked joint.

| Variable | Slope per SD | z by date | z by team |
|---|---|---|---|
| Team short-start rate (the frozen feature) | −0.134 | −3.20 | −2.86 |
| Same, probable starter left out | −0.131 | −3.24 | −3.17 |
| Team rate, with the pitcher's own rate in the fit (joint) | −0.133 | −3.16 | −2.89 |
| Pitcher's own short-start rate, in that joint fit | −0.007 | −0.08 | −0.09 |
| Pitcher's own short-start rate, alone | −0.031 | −0.37 | −0.37 |
| Team opener rate | −0.120 | −2.71 | −2.81 |
| Team under-18-batters rate | −0.123 | −2.69 | −2.30 |
| Pitcher's own opener share | −0.165 | −1.64 | −2.12 |
| Pitcher has under 5 starts on disk (0/1) | −0.436 | −1.40 | −1.71 |

The market prices the pitcher's own early-exit history: its slope is zero. What it did not price in 2026 was the team he pitches for. The three team rates are too correlated to rank, so the frozen one stays. The two pitcher-level rows at the bottom are weak and are logged as fields, not flags.

### 5.6 Placebo on NO ceilings [K]

Frozen as F3: if the same slope shows on NO ceilings, the feature is tracking something other than floors.

| Cell | Legs | Slope per SD (z by date) | Permutation p, two-sided | Top-six flag contrast (SE) |
|---|---|---|---|---|
| NO ceilings 85c+, tight | 7,375 | +0.003 (0.07) | 0.96 | +0.52 points (1.11) |
| NO ceilings 90c+, tight | 5,241 | −0.014 (−0.26) | 0.83 | +0.47 (1.13) |

The placebo passes. NO ceilings still lose to their ask everywhere (−1.54 points at 85c+, −1.86 at 90c+, as CLA-258 found), and the team rate does not sort them.

### 5.7 How flagged floors lose: exit class [K, descriptive]

One row per pitcher-game in the gate cell (the highest rung). Flagged: 517 games, 13.9% lost, mid 88.5%. Unflagged: 2,430 games, 11.1% lost, mid 88.6%. The 2.8-point gap splits as follows; "loss points" is losses in the class divided by all games in the group.

| How the start ended | Share of games, flagged / unflagged | Loss rate, flagged / unflagged | Loss points, flagged / unflagged | Contribution to the gap |
|---|---|---|---|---|
| Opener | 1.7% / 1.0% | 66.7% / 62.5% | 1.16 / 0.62 | +0.54 |
| Under 18 batters, 3+ runs | 4.1% / 3.3% | 52.4% / 40.0% | 2.13 / 1.32 | +0.81 |
| Under 18 batters, ≤ 2 runs | 4.8% / 3.4% | 20.0% / 16.9% | 0.97 / 0.58 | +0.39 |
| Third-pass knock-out | 15.9% / 11.3% | 19.5% / 19.3% | 3.09 / 2.18 | +0.91 |
| Third-pass quick hook | 15.1% / 12.2% | 10.3% / 7.8% | 1.55 / 0.95 | +0.60 |
| Pitch-count exit | 1.0% / 1.2% | 20.0% / 6.7% | 0.19 / 0.08 | +0.11 |
| Normal (22–24 batters) | 32.9% / 36.7% | 6.5% / 9.0% | 2.13 / 3.29 | −1.16 |
| Long (25+) | 24.6% / 30.9% | 11.0% / 6.8% | 2.71 / 2.10 | +0.61 |
| All | | 13.9% / 11.1% | 13.93 / 11.11 | +2.82 |

Starts that ended by the 21st batter account for +3.37 points of the gap; starts that went 22 or more gave back 0.56. Flagged teams' starters reached the 22nd batter in 57.4% of games against 67.6%. That is the mechanism a workload story predicts: fewer batters faced, fewer strikeouts, more lost floors. The cells are small (nine flagged opener games), so this describes the gap; it does not prove its cause.

Across all 2,947 games, early exits (opener and both under-18 classes) are 8.2% of games and 24.3% of the 342 floor losses. Third-pass knock-outs are another 12.1% and 20.2%. This is the post-mortem table `postmortem_by_exit_class` produces.

### 5.8 Opening table for 2027

`out/team_short_open_2027.jsonl` lists all 30 teams. Each opening rate is last season's rate shrunk toward 10%. The six teams that open with the flag, from the on-disk 2026 box files: Washington (43 of 162 starts under 10 outs), Chicago White Sox (41 of 160), Toronto (37 of 159), San Diego (29 of 162), Pittsburgh (28 of 159), Houston (25 of 161). Seattle is last with 2 of 162. A manager or front-office change over the winter makes a row stale, and the file cannot know about one.

---

## 6. Shadow output schema

Four record types. None places, sizes, vetoes or re-prices anything.

### 6.1 Shadow row: `cla308.mlb04b.floor_exit_risk.shadow.v1`

One JSON line per probable starter per slate. Built by `shadow_row` (`floor_exit_risk.py:216`), checked by `validate_shadow_row` (`:241`).

| Field | Type | Meaning |
|---|---|---|
| `schema`, `sport` | string | Version tag; always `MLB` |
| `slate_date`, `game_pk`, `team_id`, `pitcher_id`, `pitcher_name`, `player_norm` | | Keys. `player_norm` is the letters-only lowercase name, accents folded (same as CLA-258) |
| `built_at_utc`, `asof`, `state_through` | string | Build time; always `prior_dates_only`; last date in the state. The validator rejects a state that is not before the slate |
| `mgr_key`, `mgr_source` | string | `team|manager` or `team|team`; `manager` or `team_proxy` |
| `team.u_short10`, `.u_short10_z` | float | The frozen feature and its z with the frozen constants |
| `team.short_rank`, `.n_teams`, `.short_pct` | int, int, float | Rank (1 = most short starts), teams ranked, mid-rank percentile |
| `team.u_short10_lpo`, `.u_early18`, `.u_open`, `.n_cur`, `.n_prev` | | Decomposition rates; team starts this season and last |
| `pitcher.n_starts`, `.n_starts_team`, `.p_short10`, `.p_early18`, `.p_open`, `.last_pit`, `.last_bf`, `.mean_pit_l10` | | The pitcher's own history |
| `cla258.qh3_pct`, `.long3_pct`, `.prior_placeholder` | | The CLA-258 rank fields, carried so one row serves both feeds |
| `flags` | array | Empty or `["short_start_team_top6_floor_caution"]`. The validator checks the flag against the rank |
| `p_base`, `p_adj` | null | Reserved. The validator rejects a non-null value: no probability use is supported |
| `action` | string | Always `none_shadow_only` |
| `result` | object or null | After the game: `outs`, `bf`, `pitches`, `runs`, `k`, `exit_class` |

Example (the `slate` command, state through 2026-09-27, abridged):

```json
{"schema": "cla308.mlb04b.floor_exit_risk.shadow.v1", "sport": "MLB", "slate_date": "2027-04-01", "game_pk": 900002,
 "team_id": 120, "pitcher_id": 999001, "player_norm": "demonewcomer", "asof": "prior_dates_only",
 "state_through": "2026-09-27", "mgr_key": "120|team", "mgr_source": "team_proxy",
 "team": {"u_short10": 0.23958, "u_short10_z": 3.303, "short_rank": 1, "n_teams": 30, "short_pct": 0.9833,
          "u_short10_lpo": 0.23958, "u_early18": 0.28281, "u_open": 0.13125, "n_cur": 0, "n_prev": 162},
 "pitcher": {"n_starts": 0, "n_starts_team": 0, "p_short10": 0.1014, "p_open": 0.0395, "last_pit": null},
 "flags": ["short_start_team_top6_floor_caution"], "p_base": null, "p_adj": null,
 "action": "none_shadow_only", "result": null}
```

### 6.2 Leg annotation: `cla308.mlb04b.floor_exit_risk.leg.v1`

One line per leg and side. Built by `annotate_floor_leg` (`:282`).

| Field | Meaning |
|---|---|
| `leg_key` | `<ticker>|<side>`, or `<player_norm>_<stat>_<rung>|<side>` for a leg without a ticker (Dabble) |
| `gate_key` | `chcsimanaga18|KXMLBKS|3|yes`: the key `canonical_player_market_key` builds (`research/live_snipe/preplacement_gate.py:429`), with a `PROT` suffix stripped as the gate does (`:424`) |
| `stat` (`k` or `outs`), `rung`, `side` | The leg is "stat ≥ rung", bought on `side` |
| `side_ask`, `side_bid`, `side_mid`, `width`, `tight` | Prices of the side bought; `tight` is width under 5c after rounding |
| `leg_class` | CLA-258's classes (`yes_floor`, `no_ceiling`, `mid`, …) |
| `gate_leg` | YES strikeout leg, ask ≥ 85c, tight: the frozen leg set |
| `placebo_leg` | NO strikeout leg, ask ≥ 85c, tight: the F3 set |
| `prot_required` | `true` for every YES leg. The annotation never relaxes *PROT |
| `u_short10`, `u_short10_z`, `short_rank`, `short_flag`, `flags` | Copied from the shadow row |
| `shadow_veto`, `veto_reasons` | `true` only for a gate leg on a flagged team |
| `replacement_rule` | Always `different_pitcher_same_leg_class` |
| `asof`, `state_through`, `action` | Hygiene fields; `action` is always `none_shadow_only` |
| After grading | `hit`, `lead_min`, `graded_from`, `exit_class`, `k_actual`, `bf_actual` |

I did not confirm that a `KXMLBKSPROT` series exists; the 2026 quotes on disk are all `KXMLBKS`. The key maps either to the same value.

### 6.3 Gate verdict: `cla308.mlb04b.forward_gate.v1`

Written by `forward_gate.evaluate` (`forward_gate.py:168`): `season`, `n_gate_legs`, `n_placebo_legs`, one block each for `F1_slope`, `F1b_team_cluster`, `F1c_permutation`, `F2_flag`, `F3_placebo`, `F4_hygiene`, `F5_standing_order_forward_t3`, then `pass_frozen_F1_F4`, `pass_with_cla308_additions`, `promotable_under_standing_orders` and `verdict`. Verdict values: `insufficient_data`, `not_promoted`, `frozen_gate_passed_but_team_inference_failed`, `gate_passed_forward_t_under_3_keep_shadow`, `eligible_for_blaine_review`, `in_sample_replay_not_a_forward_result`. The strongest outcome is a request for Blaine's review; the evaluator has no path to a live change.

### 6.4 State and constants

`cla308.mlb04b.floor_exit_risk.state.v1` wraps CLA-258's state plus three small sum tables. `FloorRiskState.from_json` refuses any other schema tag, and a JSON round trip reproduces features exactly (tested). `cla308.mlb04b.constants.v1` holds the frozen mean, SD and thresholds; do not refit it.

### 6.5 How each consumer reads it

Nothing below is wired. Each is the smallest read that lets the consumer log the tag.

| Consumer | Join | What it may do with the row |
|---|---|---|
| **Kalshi parlay builder / pre-placement gate** (`research/live_snipe/preplacement_gate.py`) | `gate_key`, or ticker and side | Copy `short_flag`, `short_rank`, `shadow_veto` into the ticket receipt as tags. No pass/fail effect. Protected Picks stays enabled and every YES player prop stays *PROT |
| **Dabble 16-leg builder** (`research/dabble16_daily/`) | `player_norm` + `slate_date` + stat | Log `short_rank` and `short_flag` beside pitcher strikeout picks. The slip stays at exactly 16 legs; the tag changes no ranking |
| **Pre-bet audit** | `game_pk` + `pitcher_id`, or `player_norm` + date | Print one line per pitcher leg: flag, rank, `mgr_source`, `state_through`. Warn when the row is missing or `state_through` is more than two days old in season |
| **Post-mortem** | same | Fill `result.exit_class` and report floor losses by class with `postmortem_by_exit_class` (section 5.7) |

If the tag is ever promoted, the standing rules apply unchanged: a cautioned floor is replaced by the same class of leg on a **different pitcher**, never by a lower or tighter rung on the same pitcher, and the same holds when a safer rung is at its exposure cap. Selection stays on hit probability, not on quote value.

---

## 7. Daily job (pseudocode)

```
# after the last game of day D-1 is final   (command: floor_exit_risk.py update)
state = FloorRiskState.from_json(read("state.json"))
state.apply_date(D-1, finished_starts(D-1), manager_lookup)        # raises if D-1 <= state.last_date
write("state.json", state.to_json())

# before the first pitch of day D           (command: floor_exit_risk.py slate)
table = state.team_short_table(season(D), manager_lookup, D)       # rank of all 30 teams, exactly six flagged
team_table[D] = {team: row.u_short10 for team, row in table}       # kept for the permutation check
for p in probable_starters(D):
    f   = state.features(p.team_id, p.pitcher_id, season(D), manager_lookup(p.team_id, D), table)
    row = shadow_row(D, p.game_pk, p.team_id, p.pitcher_id, p.name, f, state.last_date, frozen_constants)
    assert validate_shadow_row(row) == []
    emit(row)
    for leg in pitcher_legs(p):                                    # Kalshi rungs at the last pre-game quote, Dabble lines
        emit(annotate_floor_leg(row, leg.stat, leg.rung, leg.side, leg.yes_bid, leg.yes_ask, leg.ticker))

# after the game: add hit, lead_min, graded_from="box", exit_class to each annotation

# at each checkpoint                         (command: forward_gate.py)
verdict = evaluate(graded_legs_2027, 2027, pooled_prior=kalshi_k_gate_legs_2026,
                   team_table=team_table_2027, zconst=frozen_constants)
```

Inputs for the first block are one box line per starter: batters faced, pitches, runs, outs, strikeouts.

---

## 8. Unit tests

`test_floor_exit_risk.py`, 52 cases, 8 seconds.

| Group | Examples |
|---|---|
| Arithmetic (3) | The team rate on a hand example ((3 + 15 × 23/130) / 25); no history gives 0.10; opener, under-18 and under-10-outs boundaries |
| As-of (9) | The new rate equals CLA-258's on every row; truncating the input does not change earlier rows; a doubleheader's second game cannot see the first; dates must increase; leaving the pitcher out removes only his starts; pitcher rates shrink to the league placeholder; a new season opens from last season's rate; state round trip and schema guard |
| Rank and flag (4) | Exactly six of 30 flagged; ties broken by team id; ten known teams flag two; an unknown team is neutral |
| Shadow row (11) | A valid row passes with null probabilities; ten corruptions are each rejected, among them `action` ≠ shadow-only, sport ≠ MLB, state not before slate, a flag that contradicts the rank, a non-null `p_adj` |
| Leg annotation (4) | A flagged 91c YES floor gets the caution and keeps *PROT; no caution under 85c, at exactly 5c wide, on an outs leg, on an unflagged team or unpriced; a NO leg is a placebo leg and never cautioned; a Dabble-style leg without a ticker |
| Statistics and gate (14) | The fit recovers a planted slope; a planted effect passes in a forward season; no effect is not promoted; **2026 can never be a forward result**; a missing pooled file is not a pass; too few flagged legs fails F2; a planted placebo effect fails F3; four hygiene faults block the gate; a gate pass with forward t under 3 stays shadow; two forward seasons pool; the permutation sees a team effect and not noise; the power table is monotone |
| Command line (1) | `update` then `slate` on a temporary state; applying the same date twice raises; a slate not after the state is refused |
| Real files and saved outputs (5) | 19,174 rows with exact CLA-258 parity; the flag covers a fifth of starts and never more than six teams on a date; no leak through 2024-06-15; the final state opens 2027 with six flagged teams; the saved results hold 3,399, 1,958 and 5,241 legs, the −0.124 slope and 4,802 valid shadow rows |

---

## 9. Promotion criteria

Nothing is promoted now. The feed costs nothing to run in shadow from Opening Day 2027.

### 9.1 The gate CLA-258 froze (unchanged, now coded)

| Gate | Rule | 2026 replay (in-sample, not a result) |
|---|---|---|
| F1 slope | Slope on the mid ≤ −0.06 per SD with date-clustered z ≤ −2.0 on the forward season alone, **and** pooled with 2026 z ≤ −3.5 | −0.1335, z −3.20; pooled not applicable |
| F2 flag | Flagged − unflagged hit − ask ≤ −1.5 points on ≥ 400 flagged legs over ≥ 60 dates, same sign in each half-season | −2.22 on 593 legs over 160 dates; halves −1.77, −2.45 |
| F3 placebo | The same slope on NO ceilings has \|z\| < 2 | z 0.07 |
| F4 hygiene | Prior dates only, rank flag, quote before first pitch, graded from the box | Clean on 10,774 rows |

Note on F2: it has no significance requirement, and the 2026 replay clears it at z −1.4. It is a consistency check. F1 decides.

### 9.2 Added today, before any 2027 data (each makes the gate stricter)

| Addition | Rule | Why |
|---|---|---|
| F1b | The F1 slope with errors clustered by team: z ≤ −2.0 | The feature is a team series; date clustering overstates the evidence (−3.20 against −2.86) |
| F1c | Team-label permutation, 2,000 draws: one-sided p ≤ 0.05 | The direct test of "could 30 teams produce this by chance" |
| F5 | Team-clustered z ≤ −3.0 on **forward legs only** (one season or several pooled) | The standing order: promotion needs a forward t-stat of 3.0 or better. The pooled z in F1 includes the discovery season and cannot stand in for it |
| Pooled file | A missing 2026 file fails F1 instead of being skipped | The frozen rule requires both |
| Discovery guard | Any evaluation that includes 2026 returns `in_sample_replay_not_a_forward_result` | The replay above would otherwise have read as a pass |
| Half-season split | Slate date before July 1 against the rest | CLA-258 left the split undefined |

Checkpoints stay as frozen: 2027-07-15 and 2027-10-05. Failing F1 at the second check retires the lead.

### 9.3 What one season can show [D]

The permutation gives the sampling spread of a one-season slope: SD 0.054. F1 needs a slope of −0.083 or lower; F1 with F1b needs −0.093; F5 needs −0.140 in one season or about −0.099 over two.

| True slope | Pass F1 in 2027 | Pass F1 and F1b | Reach F5 in one season | Reach F5 in two seasons |
|---|---|---|---|---|
| 0 (no effect) | 6.3% | 4.3% | 0.5% | 0.5% |
| −0.067 (half the 2026 estimate) | 38% | 31% | 9% | 20% |
| −0.1335 (the 2026 estimate) | 82% | 77% | 45% | 82% |

The table is `false_pass_and_power` (`forward_gate.py:262`), saved under `forward_power` in `out/results.json`.

The 2026 estimate was picked out of roughly 200 tests, so the true effect is probably smaller than it. Plan on the 2027 season answering "retire or keep in shadow", and on 2028 being needed before any promotion.

### 9.4 If it ever passes

Blaine sees it first. The only action on the table is a caution on YES strikeout floors of flagged teams, replaced by a floor on a different pitcher. Never a stake change, never a new leg, never a tighter rung, and *PROT stays mandatory on every YES player prop.

Size of the prize [D], at the in-sample 2026 numbers and so an upper bound: swapping a flagged 85c+ floor (87.0% at a 90.1c ask) for an unflagged one (89.4% at 90.2c) raises that leg by 2.4 points and a ticket's win probability by about 2.7% relative, roughly $0.65 on a $25 ticket that carries one such leg. At 90c+ the gain is 1.4 points on the leg and inside its own error.

---

## 10. Multiple-testing ledger

| Family | Tests in this brief | Largest \|z\| |
|---|---|---|
| Kalshi legs (2026) | 31, many of them the same slope under a different clustering | 3.34 (joint decomposition, date-clustered) |
| Box-file floors | 54 | 4.38 (2026 only, team-clustered) |
| Mechanism | 25 | 8.68 (raw opener rate; not a leg test) |
| Total | 110 (`out/test_ledger.jsonl`) | |

CLA-258 ran about 198 tests on the same Kalshi legs, so the running count for MLB-04 on these legs is about 229. A two-sided 5% level across 229 tests needs z near 3.7. The lead's honest z is 2.5 to 2.9. It stays a pre-registered forward candidate and nothing more. The untouched holdout is the 2027 season.

---

## 11. Limits

- **One season of prices.** Every Kalshi figure is 2026, the season the lead was found on. Sections 5.3 to 5.7 describe that season; they cannot confirm it.
- **The earlier seasons have no prices.** Section 5.2 uses a seven-feature base model as the yardstick. It over-predicts floors by about one point (95.5% predicted, 94.4% hit), so read its columns as differences between groups.
- **No manager identity.** The team effect may be the manager, the front office, the pitching plan or the bullpen. The data cannot say, and a winter change can void a team's opening rank.
- **The flag churns.** Half of the opening top six lose the flag during a season. A consumer must read the day's row, not the opening table.
- **Mediation is descriptive.** Exit class is known only after the game, and the flagged cells are small.
- **Thirty clusters.** Team-clustered errors with 30 clusters are themselves a little optimistic; the permutation is the figure to trust.
- **Power figures are normal approximations** built on the 2026 spread.
- **Not verified:** a `KXMLBKSPROT` series; MLB legs on Dabble; Kalshi pitcher-outs ladders; anything after 2026-09-27.
- **Boosters and totals were not tested.** No game-total data enters this pipeline.
- **Housekeeping.** `out/summary_prev.txt` is the previous run's printout kept as rerun evidence, and `__pycache__/` folders were created by the test run; both are safe to delete. CLA-258's two oversized duplicate files are still in its folder.

---

## 12. Code references

| Claim | Where |
|---|---|
| Frozen constants (top six, 30, 85c, 5c) | `CLA-308_scripts/floor_exit_risk.py:31-34` |
| Team rate, same form as CLA-258 | `floor_exit_risk.py:57`; CLA-258 original `CLA-258_scripts/qh3_index.py:238` (`features`, the `u_short10` line) |
| Rank table and tie-break | `floor_exit_risk.py:111` |
| As-of features, pitcher left out, pitcher-own rates | `floor_exit_risk.py:130` |
| Outcomes added only after the date is featurised | `floor_exit_risk.py:161` |
| Shadow row, validator | `floor_exit_risk.py:216`, `:241` |
| Leg annotation, post-mortem table | `floor_exit_risk.py:282`, `:322` |
| `slate` and `update` commands | `floor_exit_risk.py:352`, `:380` |
| Gate thresholds F1–F5 | `forward_gate.py:24-34` |
| Offset logit with cluster sandwich; permutation; bootstrap contrast | `forward_gate.py:55`, `:116`, `:99` |
| Gate evaluator, discovery guard, power table | `forward_gate.py:168`, `:262` |
| Mechanism, box-file floors, Kalshi replay | `run_floor_risk_walkforward.py:114`, `:144`, `:211` |
| Gate's canonical player-market key and PROT strip | `research/live_snipe/preplacement_gate.py:429`, `:424` |
| The gate CLA-258 froze | `cla-258_implementation_prototype_manager_third_time_through_quick_ho.md`, section 9 |

Line numbers in `preplacement_gate.py` are as read at 14:52 PT on 2026-12-27; other agents edit that file during the day.
