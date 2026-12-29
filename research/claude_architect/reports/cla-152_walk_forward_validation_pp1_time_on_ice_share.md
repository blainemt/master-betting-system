# CLA-152 — Walk-Forward Validation: PP1 time-on-ice share

**Author:** Claude Architect (Worker 2) · **Run:** 2026-12-26/27 PT · **Catalog item:** NHL-04 in `research/discovery/niche_micro_stats_catalog.md` · **Sport in scope:** NHL only (the feature does not exist in the other five core sports)

## 1. Verdict

**Reject for promotion.** A skater's share of his team's power-play ice time is a real, persistent role signal, and it explains a visible calibration error in a naive own-rate ladder. It adds nothing on top of the production NHL model, and nothing on top of real Kalshi prices. It does not predict game-total tails. Keep it as a logged audit field only.

| Use case | Result | Decision |
|---|---|---|
| 90%+ legs (points, goals, shots NO ceilings; shots YES floors) | Production model: walk-forward Brier 0.0346 with or without the PP class shift (difference +0.00002 ± 0.00001, 22,298 test legs). Real Kalshi legs at ask ≥ 0.90: Brier 0.0725 without, 0.0731 with (+0.00068 ± 0.00031, 349 test legs) | **Reject** |
| NO-ceiling veto on first-unit players | Real NO legs on first-unit players hit 81.9% against an 81.7% ask (987 legs). Slope of hit on PP share after the mid: +0.06 ± 0.30 | **Reject** |
| Protected star floors (YES 1+ point) | Production under-rates stars with share ≥ 0.80 (78.4% hit vs 65.8% predicted, 116 player-games), but these are 65–80% legs, only 37 real YES legs exist, and no NHL `*PROT` contract appears in any panel | **Shadow tag only** |
| Right-tail breakouts after a PP promotion | Against production: points NO legs under-hit when last game's share is above the 10-game share (slope −0.99 ± 0.42). Against the Kalshi mid: +0.12 ± 0.27 (1,780 legs) | **Shadow tag only** |
| Tail-total boosters | Expected PP seconds correlate 0.07 with realized PP seconds and 0.11 with total goals (230 games); tercile differences are within noise | **Reject** |
| Dabble 16-leg accuracy | 313 graded legs with features; no cell differs from its anchor by more than its standard error; the only 90%+ Dabble NHL leg type (goals Less 0.5) hit 29 of 30 regardless of class | **Reject** |
| Combo multiplier efficiency | No price signal. One exposure fact: two first-unit teammates' 2+ point games co-occur (phi 0.18) | **Audit rule** (section 7.4) |
| Pre-bet and post-mortem audit | Useful as a descriptive field and as a provenance check on ladder-only probabilities | **Log it** (section 7) |

What I am confident in: the null against real prices and against production, because it shows up the same way in class tables, continuous slopes and walk-forward Brier. What I am less sure of: effects smaller than about 2 points per standard deviation of share at asks of 0.90+ cannot be excluded on 505 real legs (section 9).

## 2. Data

### 2.1 Sources actually read

| Source | Content | Coverage |
|---|---|---|
| `data/raw/grading/espn_nhl_*.json` | ESPN game summaries with per-skater `powerPlayTimeOnIce`, total ice time, goals, assists, shots on goal | 317 final games, 2026-10-28 to 2026-12-26 PT; 11,412 skater-games |
| `research/claude_architect/reports/CLA-090_scripts/legs_fl.jsonl` | Tracked real Kalshi NHL points legs: last pre-game ask, mid, production `cal_p`, result | 1,879 legs, 14 slate dates, Dec 3–21 |
| `research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl` | Placed real Kalshi NHL points, goals and assists legs with ask and result | 1,516 legs, Oct 13–Dec 22 |
| `research/claude_architect/reports/CLA-068_scripts/joined.jsonl` | Production v3 shots and points probability tables per skater-game, with outcomes | 12,861 skater-games, 50 slates |
| `research/claude_architect/reports/CLA-083_scripts/nhl_legs.jsonl` | Closed-form ladder on the player's own prior rate (shots, points, goals), with the older PP shot-attempt proxy | Nov 12–Dec 17 after the join |
| `research/claude_architect/reports/CLA-089_scripts/dabble_nhl_states.jsonl` | Graded Dabble NHL legs with model probability and market anchor | 445 legs, Oct 28–Dec 17 |

### 2.2 Why this is the first real test of the item

CLA-068 tested NHL-04 with stand-ins (prior-season 5-on-4 ice time and in-season PP shot share) because shift charts are not on disk, and wrote "true in-season PP ice time not buildable locally". That was wrong in one respect: the ESPN summaries saved for grading carry exact per-game PP ice time for every skater. The NHL API box scores in `data/raw/nhl_box` do not. This report uses the ESPN field.

### 2.3 What limits the data

- The ESPN folder holds 317 of roughly 600 games played in its window, with no files for Dec 13–16 and Dec 19–25. Windows are "the last 10 games on file", not the last 10 games played.
- One partial season. The real-leg panel covers 14 dates.
- Tracked real legs are points only. Goals and assists legs exist only in the placed panel, which is selected by the production gate.
- Shift charts, MoneyPuck game files and the odds parquet were not read. `python3` and DuckDB are refused in this runner, so every number comes from inline `jq`; the programs are in `CLA-152_scripts/README.md`.
- Not read, by rule: `master.db`, `pm.db`, `snapshots.db`, any other SQLite file.

## 3. Feature definitions

All features for a game use only games that started earlier. The build reads its state before adding the current game.

| Name | Definition |
|---|---|
| Team PP seconds (game) | Sum of the team's skater PP seconds ÷ 5. Mean 277 s per team-game over 634 team-games |
| `pp_share_l10` | Player PP seconds ÷ team PP seconds, summed over the player's last 10 dressed games with this team |
| `pp_share_l3`, `pp_share_last` | Same over the last 3 games and the last game |
| `pp_rank5` | Rank within the team by summed PP seconds over the team's last 5 games (1 = most) |
| **PP1** class | `pp_rank5 ≤ 5` and `pp_share_l10 ≥ 0.45` |
| **PP2** class | not PP1 and `pp_share_l10 ≥ 0.15` |
| **noPP** class | `pp_share_l10 < 0.15` |
| `pp_share_delta_last` | `pp_share_last − pp_share_l10`; "up" at ≥ +0.25, "down" at ≤ −0.25 |
| Star tag | `pp_share_l10 ≥ 0.80` |
| Eligibility | At least 5 earlier dressed games on file; otherwise class = unknown |
| Staleness | Days from the player's last game on file to the scheduled start; flagged above 4 days |

The 0.45 and 0.15 cuts were fixed from the share distribution before any leg was scored (quartiles 0.011 / 0.223 / 0.568; 90th percentile 0.728). They were not tuned.

## 4. Is the feature valid?

Sample: 7,077 skater-games in 240 games, with 5+ earlier games and at least 120 s of team PP time in the game being predicted.

| Predictor of tonight's realized PP share | Correlation | Mean absolute error |
|---|---:|---:|
| Last 10 games | 0.878 | 0.096 |
| Last 3 games | 0.879 | 0.096 |
| Last game only | 0.837 | 0.114 |
| Season to date | 0.878 | — |
| Average of last 3 and last 10 | 0.887 | — |

| Prior rank on team | n | Prior share | Realized share | Realized ≥ 0.45 | Realized ≤ 0.15 |
|---|---:|---:|---:|---:|---:|
| 1–5 | 2,061 | 0.667 | 0.660 | 87.5% | 1.8% |
| 6–10 | 1,858 | 0.302 | 0.310 | 22.0% | 22.9% |
| 11+ | 3,158 | 0.036 | 0.041 | 2.0% | 90.8% |

- The PP1 class is right 88.8% of the time (1,736 of 1,955 play ≥ 0.45 of the team's PP time that night). Only 3.2% fall below 0.25.
- 10.5% of skaters outside the PP1 class (538 of 5,122) play ≥ 0.45 that night.
- The share "surprise" (realized minus `pp_share_l10`) has a standard deviation of 0.149. Jumps of +0.25 or more occur in 5.4% of skater-games, drops of 0.25 or more in 4.2%.
- Last game's deviation predicts tonight's surprise only weakly (correlation 0.25).
- Against the older proxy (PP shot-attempt share, CLA-083): correlation 0.889 over 6,788 skater-games. Of 1,325 proxy-flagged first-unit games, 1,208 are PP1 by ice time; the proxy misses 36% of the 1,889 ice-time PP1 games, mostly low-volume passers.

So the feature measures what it claims to, and it is stable. Whether it improves leg probabilities is a separate question.

## 5. Results

Terms used below. **Ask**: the last pre-game price to buy the leg. **Mid**: midpoint of that quote. **`cal_p`**: the production calibrated probability logged with the quote. **Gap**: hit rate minus mean probability, in probability units. **± value**: one standard error, clustered by slate date. **Brier**: mean squared error of the probability (lower is better). **Slope**: change in the log-odds of the leg hitting per 1.0 of PP share, after taking the baseline probability as given; a negative slope on NO legs means high-share players' NO legs hit less often than the baseline says.

### 5.1 The information hierarchy

One number per baseline, for NO legs (the bulk of NHL 90%+ volume). The same feature is tested against three baselines of increasing quality.

| Baseline probability | Legs | n (dates) | Slope on `pp_share_l10` | z |
|---|---|---:|---:|---:|
| Own-rate ladder (CLA-083) | points NO, p ≥ 0.90 | 6,395 (29) | −0.875 ± 0.190 | −4.6 |
| Own-rate ladder | points NO 2+, p ≥ 0.90 | 3,882 (29) | −1.791 ± 0.370 | −4.8 |
| Own-rate ladder | goals NO 1+, p ≥ 0.90 | 2,258 (29) | −0.684 ± 0.273 | −2.5 |
| Own-rate ladder | shots NO, p ≥ 0.90 | 11,228 (29) | −0.249 ± 0.183 | −1.4 |
| Production v3 | points NO, p ≥ 0.90 | 12,032 (33) | −0.215 ± 0.200 | −1.1 |
| Production v3 | shots NO, p ≥ 0.90 | 12,967 (33) | +0.120 ± 0.180 | +0.7 |
| Production v3 | shots YES 1+, p ≥ 0.90 | 655 (32) | −0.669 ± 1.506 | −0.4 |
| Kalshi mid, tracked | points NO, all asks | 1,793 (14) | +0.058 ± 0.301 | +0.2 |
| Kalshi mid, tracked | points NO, ask ≥ 0.90 | 505 (14) | −0.112 ± 0.528 | −0.2 |
| Production `cal_p`, tracked | points NO, all asks | 1,793 (14) | +0.007 ± 0.303 | 0.0 |
| Kalshi ask, placed | points/goals/assists NO | 1,022 (14) | +0.105 ± 0.395 | +0.3 |
| Kalshi ask, placed | NO, ask ≥ 0.90 | 334 (13) | +1.014 ± 0.522 | +1.9 |

Reading: against a ladder built on the player's own scoring rate, PP share carries real extra information. A slope of −0.875 means a first-unit regular (share about 0.5 higher than a non-PP skater) has a points NO leg near 92.5% where the ladder says 95%. Production already absorbs most of it: CLA-068 reports that the production model carries `pp_rank` and `pp_team_share`, and `research/nhl/refresh_forward.py` computes a `pp_share` column (player PP time over the team maximum). I did not trace how the live model weights it. The market absorbs all of it. The one positive slope near significance (placed legs at ask ≥ 0.90) runs against a veto: high-share NO legs beat their ask in that sample.

The production slope is not stable either: −0.785 ± 0.305 through Nov 22 and +0.107 ± 0.223 from Nov 23 on.

### 5.2 Own-rate ladder panel (23,039 legs at 0.90 ≤ p < 0.985, 29 dates)

| Leg | Class | n | Hit | Ladder p | Gap | ± |
|---|---|---:|---:|---:|---:|---:|
| Points NO 2+ | PP1 | 264 | 87.5% | 92.7% | −5.2 | 1.9 |
| Points NO 2+ | PP2 | 1,223 | 91.9% | 94.0% | −2.0 | 0.8 |
| Points NO 2+ | noPP | 2,395 | 97.0% | 95.4% | +1.6 | 0.5 |
| Points NO 3+ | PP1 | 1,464 | 94.5% | 95.4% | −0.9 | 0.5 |
| Points NO 3+ | PP2 | 802 | 96.5% | 96.9% | −0.4 | 0.5 |
| Points NO 3+ | noPP | 226 | 99.1% | 97.9% | +1.2 | 0.6 |
| Goals NO 1+ | PP1 | 199 | 87.4% | 93.2% | −5.8 | 2.1 |
| Goals NO 1+ | PP2 | 469 | 88.9% | 93.9% | −4.9 | 1.4 |
| Goals NO 1+ | noPP | 1,590 | 93.1% | 95.0% | −1.8 | 0.6 |
| Goals NO 2+ | PP1 | 1,334 | 95.7% | 95.4% | +0.3 | 0.5 |
| Goals NO 2+ | noPP | 459 | 99.3% | 97.5% | +1.9 | 0.4 |
| Shots NO 4+ | PP1 | 314 | 90.1% | 93.1% | −2.9 | 1.3 |
| Shots NO 4+ | PP2 | 1,070 | 94.8% | 94.3% | +0.5 | 0.6 |
| Shots NO 4+ | noPP | 2,328 | 96.5% | 95.6% | +0.9 | 0.5 |
| Shots NO 5+ | PP1 | 1,172 | 94.5% | 94.3% | +0.1 | 0.6 |
| Shots YES 1+ | PP1 | 453 | 93.2% | 92.7% | +0.4 | 1.3 |

(Gaps in points of probability.) The pattern holds in both halves of the window: points NO for PP1 −1.6 ± 0.7 then −1.3 ± 0.9; for noPP +1.9 ± 0.5 then +0.7 ± 1.1. Goals NO 1+ for PP players −5.0 ± 1.3 then −5.7 ± 3.0.

Walk-forward (class shift learned on earlier date blocks, applied to blocks 2–4, 15,840 test legs, 20 dates):

| Arm | Brier | Gap |
|---|---:|---:|
| Ladder as is | 0.0448 | −0.07 |
| + one shift per leg type | 0.0447 | +0.02 |
| + shift per leg type × PP class | 0.0446 | −0.09 |
| Class arm minus leg-type arm | −0.00007 ± 0.00006 | |

The class shift removes the class gaps (noPP +0.62 → −0.37, PP2 −0.41 → +0.13) and the Brier gain is in the right direction for points NO (−0.00018 ± 0.00015), but it does not reach two standard errors. The ladder finding is a provenance warning, not a model: **a 90%+ NO probability that comes from an own-rate ladder with no PP term is 2 to 6 points too high for a PP1 or PP2 skater on points NO 2+ and goals NO 1+.**

### 5.3 Production model panel (7,131 skater-games, 33 dates; 25,387 legs at p ≥ 0.90)

| Leg | Class | n | Hit | Production p | Gap | ± | Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| Points NO 2+ | PP1 | 250 | 92.0% | 92.3% | −0.3 | 1.6 | 0.0742 |
| Points NO 2+ | PP2 | 1,509 | 92.5% | 94.1% | −1.6 | 0.7 | 0.0692 |
| Points NO 2+ | noPP | 3,129 | 97.0% | 96.9% | +0.2 | 0.4 | 0.0289 |
| Points NO 3+ | PP1 | 1,854 | 95.2% | 96.0% | −0.8 | 0.4 | 0.0451 |
| Points NO 3+ | PP2 | 2,023 | 98.0% | 98.7% | −0.7 | 0.3 | 0.0192 |
| Points NO 3+ | noPP | 3,141 | 99.7% | 99.7% | 0.0 | 0.1 | 0.0032 |
| Shots NO 3+ | PP2 | 211 | 89.6% | 92.0% | −2.5 | 1.9 | 0.0937 |
| Shots NO 3+ | noPP | 1,741 | 93.1% | 93.5% | −0.5 | 0.4 | 0.0643 |
| Shots NO 4+ | PP1 | 284 | 89.1% | 92.7% | −3.6 | 1.5 | 0.0975 |
| Shots NO 4+ | PP2 | 1,292 | 93.7% | 94.4% | −0.7 | 0.7 | 0.0588 |
| Shots NO 4+ | noPP | 3,061 | 96.6% | 97.0% | −0.5 | 0.4 | 0.0326 |
| Shots NO 5+ | PP1 | 1,174 | 94.8% | 94.5% | +0.3 | 0.7 | 0.0494 |
| Shots NO 5+ | PP2 | 1,929 | 96.7% | 96.9% | −0.3 | 0.6 | 0.0318 |
| Shots NO 5+ | noPP | 3,140 | 99.0% | 99.1% | −0.1 | 0.2 | 0.0094 |
| Shots YES 1+ | PP1 | 578 | 93.1% | 92.9% | +0.2 | 1.3 | 0.0644 |
| Shots YES 1+ | PP2 | 63 | 92.1% | 91.9% | +0.2 | 3.2 | 0.0709 |

All legs by class: PP1 −0.54 ± 0.37 (4,148), PP2 −0.81 ± 0.28 (7,027), noPP −0.13 ± 0.22 (14,212). Production is slightly overconfident on its 90%+ legs for skaters with PP time, by less than a point.

Walk-forward (five date blocks, test on blocks 2–5, 22,298 legs, 26 dates):

| Arm | Brier | Gap |
|---|---:|---:|
| Production as is | 0.0346 | −0.43 |
| + one shift per leg type | 0.0346 | −0.18 |
| + shift per leg type × PP class | 0.0347 | −0.20 |
| Class arm minus leg-type arm | +0.00002 ± 0.00001 | |

By leg type the class arm changes Brier by between −0.00001 and +0.00003, except shots YES 1+ where it is worse (+0.00016 ± 0.00006, 541 legs). **No gain.** The two cells that look off in-sample (shots NO 4+ for PP1, −3.6 ± 1.5; points NO 2+ for PP2, −1.6 ± 0.7) do not survive as a walk-forward improvement.

### 5.4 Real Kalshi legs, tracked (1,830 points legs with features, 14 dates, Dec 3–21)

1,860 of 1,879 legs joined to a feature row; 1,830 had 5+ earlier games and a usable quote. Median feature age 2.0 days. Every quote was under 5 cents wide, so the wide-quote trap from CLA-125 does not apply.

| Leg | Class | n | Hit | Ask | Gap vs ask | ± | Gap vs mid | Gap vs `cal_p` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NO 2+ points | PP1 | 773 | 81.0% | 79.7% | +1.3 | 1.6 | +2.1 | −0.2 |
| NO 2+ points | PP2 | 494 | 88.9% | 88.6% | +0.3 | 1.8 | +1.2 | −0.3 |
| NO 2+ points | noPP | 112 | 92.0% | 92.0% | 0.0 | 3.6 | +0.9 | −0.4 |
| NO 3+ points | PP1 | 206 | 86.4% | 90.0% | −3.6 | 1.5 | −2.9 | −4.5 |
| NO 1+ point | PP2 | 89 | 60.7% | 67.1% | −6.4 | 6.2 | −5.7 | −8.4 |
| NO 1+ point | noPP | 105 | 74.3% | 71.2% | +3.1 | 5.7 | +4.0 | +2.2 |
| YES 1+ point | PP1 | 37 | 81.1% | 75.6% | +5.5 | 4.1 | +6.2 | +8.5 |

Legs at ask ≥ 0.90 (505 legs):

| Class | n | Hit | Ask | Gap vs ask | ± | Gap vs mid |
|---|---:|---:|---:|---:|---:|---:|
| PP1 | 167 | 90.4% | 92.4% | −2.0 | 2.1 | −1.1 |
| PP2 | 247 | 92.7% | 92.1% | +0.6 | 1.7 | +1.5 |
| noPP | 91 | 92.3% | 93.1% | −0.8 | 3.3 | +0.2 |

NO legs at ask ≥ 0.90 by share band: under 0.15, −0.9 ± 3.3 (90); 0.15–0.45, +0.1 ± 1.9 (231); 0.45–0.65, +2.9 ± 3.3 (58); 0.65 and up, −2.9 ± 2.5 (125). No monotone pattern.

Two cells need a comment.

- **NO 3+ points under-hit by 3.6 points.** 206 of the 212 NO 3+ legs are on PP1 players, so this is a property of the leg type, not a PP contrast. It came entirely from Dec 3–10 (85.2% vs 90.1%, −4.9 ± 1.5, 142 legs); Dec 11–21 was 90.0% vs 89.8% (70 legs). The placed panel shows the opposite sign (section 5.5). I do not treat it as a finding.
- **PP1 at ask ≥ 0.90** was −3.8 ± 2.9 in Dec 3–10 (114 legs) and +2.1 ± 2.4 in Dec 11–21 (53 legs).

Walk-forward with the mid as the base probability (test blocks 2–5):

| Sample | n (dates) | Mid | + leg-type shift | + class shift | Class minus leg-type |
|---|---:|---:|---:|---:|---:|
| All test legs | 1,302 (11) | 0.1302 | 0.1314 | 0.1322 | +0.00074 ± 0.00046 |
| Ask ≥ 0.90 | 349 (11) | 0.0722 | 0.0725 | 0.0731 | +0.00068 ± 0.00031 |

Both learned shifts make the mid worse. This matches CLA-116 ("refits hurt prices").

### 5.5 Real Kalshi legs, placed (1,051 with features, 17 dates, Nov 10–Dec 22)

| Leg | Class | n | Hit | Ask | Gap | ± |
|---|---|---:|---:|---:|---:|---:|
| Points NO 2+ | PP1 | 350 | 82.3% | 81.5% | +0.8 | 2.8 |
| Points NO 2+ | PP2 | 234 | 88.9% | 87.5% | +1.4 | 2.0 |
| Points NO 2+ | noPP | 38 | 97.4% | 92.0% | +5.4 | 2.8 |
| Points NO 3+ | PP1 | 108 | 94.4% | 89.3% | +5.2 | 2.2 |
| Goals NO 1+ | PP1 | 33 | 87.9% | 83.7% | +4.2 | 3.8 |
| Goals NO 1+ | PP2 | 59 | 88.1% | 88.6% | −0.4 | 4.5 |
| Goals NO 1+ | noPP | 74 | 93.2% | 90.7% | +2.6 | 2.6 |
| Assists NO 2+ | PP1 | 52 | 88.5% | 91.4% | −2.9 | 6.7 |
| Points YES 1+ | PP1 | 23 | 69.6% | 59.1% | +10.5 | 6.4 |

NO legs at ask ≥ 0.90: PP1 94.8% vs 92.4% (+2.4 ± 1.7, 134); PP2 91.8% vs 92.1% (−0.3 ± 2.5, 122); noPP 92.3% vs 93.0% (−0.7 ± 2.5, 78). First-unit NO legs did not under-hit. The assists cell covers 3 dates.

### 5.6 Protected star floors (YES 1+ point)

No skater reaches 90% for a point, so there is no 90% NHL points floor to protect. The nearest legs are YES 1+ point at production p ≥ 0.60 (410 skater-games, almost all with share above 0.60).

| `pp_share_l10` | n | Hit | Production p | Gap | ± |
|---|---:|---:|---:|---:|---:|
| under 0.70 | 82 | 53.7% | 63.7% | −10.0 | 6.4 |
| 0.70–0.80 | 212 | 70.8% | 64.8% | +5.9 | 2.5 |
| 0.80 and up | 116 | 78.4% | 65.8% | +12.6 | 3.5 |

Slope on share within this group: +4.55 ± 1.84 (z 2.5; fitted on 414 rows, four of which lack a last-game share and are left out of the band table). By half: +7.3 ± 2.0 through Nov 22 (173), +2.7 ± 3.9 after (237). In the 0.50–0.60 band the gap is +1.0 ± 1.8 for share ≥ 0.60 (679).

This is the most interesting positive in the report and I am not promoting it, for four reasons. It is a 78% leg, not a 90% floor. It was found among about 40 slopes and band tables. It is measured against production, not against a price; the only real YES legs are 37 tracked (+5.5 ± 4.1 vs ask) and 23 placed (+10.5 ± 6.4). And the standing rule requires `*PROT` on every YES player prop, while no NHL protected series appears in the tracked or placed panels. It goes to shadow as a report-only tag (section 7).

### 5.7 Role changes and the value of knowing tonight's power-play units (NHL-05)

**As-of role change** (last game's share minus the 10-game share):

| Baseline | Legs | n | Slope on the change | z |
|---|---|---:|---:|---:|
| Production | points NO, p ≥ 0.90 | 11,906 | −0.989 ± 0.415 | −2.4 |
| Production | shots NO, p ≥ 0.90 | 12,840 | −0.358 ± 0.527 | −0.7 |
| Kalshi mid | points NO, all asks | 1,780 | +0.117 ± 0.266 | +0.4 |
| Kalshi mid | points NO, ask ≥ 0.90 | 504 | +0.187 ± 0.858 | +0.2 |
| Kalshi ask, placed | NO legs | 993 | +0.165 ± 0.511 | +0.3 |

Real NO legs on players whose share jumped by 0.25 or more hit 86.7% against an 82.7% ask (150 legs). Drops of 0.25 or more: 88.1% against 84.9% (118 legs). Production lags a promotion a little; the market does not.

**Perfect foresight** (using tonight's realized share, which nobody has before the game):

| Baseline | Legs | n | Slope on realized minus prior share | z |
|---|---|---:|---:|---:|
| Production | points NO, p ≥ 0.90 | 11,147 | −1.615 ± 0.439 | −3.7 |
| Production | shots NO, p ≥ 0.90 | 12,018 | −1.689 ± 0.356 | −4.7 |
| Production | shots YES 1+, p ≥ 0.90 | 585 | +2.601 ± 0.842 | +3.1 |
| Kalshi mid | points NO, all asks | 1,294 | −0.812 ± 0.523 | −1.6 |
| Kalshi mid | points NO, ask ≥ 0.90 | 367 | −1.210 ± 1.645 | −0.7 |

Against production, a full promotion (+0.5 of share) is worth about −0.8 in log-odds: a 95% points NO leg becomes about 89.5%. Against the mid the estimate is half that and not significant. Two cautions. Realized share is partly an outcome (a skater who leaves hurt loses share and shots together), so these slopes overstate what any pre-game source could deliver. And a lines scraper would recover only part of the surprise.

Implication for catalog item NHL-05 (projected PP1 unit snapshots): it could matter for production probabilities, but there is no evidence yet that it beats the price. It stays a capture ticket (timestamped snapshots, no modelling) as CLA-068 Job D proposed.

### 5.8 Tail-total boosters

230 games in which both teams had 5+ earlier games on file (Nov 10–Dec 26). Expected PP seconds for a team = average of its own last-10 PP seconds and the opponent's last-10 PP seconds conceded; the game value is the two-team sum.

| Correlation | Value |
|---|---:|
| Expected vs realized PP seconds (game) | 0.073 |
| Expected PP seconds vs total goals | 0.113 |
| Realized PP seconds vs total goals | 0.117 |
| Top-unit concentration (mean share of the top five) vs total goals | −0.008 |

| Tercile of expected PP seconds | n | Mean total | Total ≥ 9 | Total ≥ 10 | Total ≤ 4 |
|---|---:|---:|---:|---:|---:|
| Low (499 s) | 76 | 5.67 | 14.5% | 6.6% | 30.3% |
| Middle (559 s) | 77 | 6.73 | 23.4% | 14.3% | 19.5% |
| High (621 s) | 77 | 6.58 | 19.5% | 9.1% | 13.0% |

NO Over 8.5 would have hit 85.5% in the low tercile against 78.6% elsewhere: a difference of 6.9 points with a standard error of about 5.2. NO Over 9.5: 93.4% against 88.3%, difference 5.1 ± 3.9. The tercile cuts are in-sample, and expected PP time does not even predict realized PP time, so there is no mechanism behind the difference. This agrees with CLA-120 (expected and realized power-play goals correlate 0.04). **Reject.** No spread test was run; the feature has no spread interpretation.

### 5.9 Dabble 16-leg slips

313 graded Dabble NHL legs joined with 5+ earlier games (24 dates).

| Leg | Class | n | Hit | Anchor |
|---|---|---:|---:|---:|
| Assists Less 0.5 | PP1 | 17 | 76.5% | 74.4% |
| Assists Less 0.5 | PP2 | 71 | 76.1% | 77.4% |
| Assists Less 0.5 | noPP | 33 | 84.8% | 77.2% |
| Points More 0.5 | PP1 | 33 | 69.7% | 63.2% |
| Points Less 1.5 | PP1 | 23 | 65.2% | 65.6% |
| Shots Less 2.5 | PP1 | 28 | 53.6% | 58.4% |
| Goals Less 0.5 | all | 30 | 96.7% | 91.5% |

By side and class against the anchor: Less PP1 +1.5 ± 6.1 (78), Less PP2 +1.5 ± 3.9 (101), Less noPP +2.3 ± 3.5 (66), More PP1 +5.9 ± 5.4 (56). Nothing separates. The noPP assists-Less cell (+7.6 on 33 legs) and the PP1 points-More cell (+6.5 on 33 legs) are each about one standard error. Dabble NHL legs are 55–80% legs apart from goals Less 0.5, so the feature cannot lift 16-leg accuracy in any measurable way here.

### 5.10 Combo multiplier efficiency and independence

The feature does not identify legs whose ask is too high or too low, so it gives no multiplier edge. It does mark one dependence that matters for exposure. Same-team pairs over 474 team-games:

| Pair | Pairs | P(2+ points) each | P(both 2+) | If independent | phi |
|---|---:|---:|---:|---:|---:|
| PP1 with PP1 | 3,868 | 19.3% | 6.6% | 3.7% | 0.18 |
| PP2 with PP2 | 4,419 | 9.2% | 1.4% | 0.9% | 0.07 |
| noPP with noPP | 10,886 | 2.9% | 0.25% | 0.08% | 0.06 |

For 1+ point the PP1-pair phi is 0.16; for 1+ goal it is −0.005. Two NO 2+ legs on first-unit teammates both hit 67.9% of the time against 65.1% under independence, and both miss together 6.6% of the time against 3.7%. Part of this is team strength rather than same-shift scoring. Mixed-class phi values in `res_pairs.json` use a pooled marginal and should not be quoted; for PP1 with noPP the joint 2+ rate is 0.68% against a product of 0.56%.

In dollars: a six-leg parlay of 0.92 asks has a price product of 0.606, so a $10 stake returns about $16.49 at that product. If one leg were truly 0.90 instead of 0.92, the win probability falls to 0.593 and the expected return falls by about $0.22 per $10 staked. The largest PP-share effect the real-leg data cannot rule out at asks of 0.90+ is about that size per standard deviation of share (section 9), and its sign is unknown.

## 6. Why the answer is no

1. **The market already prices PP role.** Mean ask for NO 2+ points falls from 92.0% (noPP) to 88.6% (PP2) to 79.7% (PP1), and hit rates follow within 1.3 points in every class.
2. **Production already carries it.** Its inputs include a PP role term (per CLA-068 and the `pp_share` column in `refresh_forward.py`); the residual slope is −0.21 ± 0.20 and changes sign across the season.
3. **What is left is role change, and that is news.** Tonight's deployment matters against production, but last game's deviation predicts only a quarter of it, and the price shows no trace of lagging it.
4. **Team PP time is not forecastable** (0.07), so there is no route from this feature to game totals.

## 7. Shadow specification

Nothing below changes a probability, a gate, a stake or a ticket. It adds fields to logs.

### 7.1 Output schema (`cla152_pp1_share_shadow_v1`, one JSON line per skater per slate)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla152_pp1_share_shadow_v1` |
| `slate_date` | string | Pacific date |
| `asof_ts` | number | Epoch seconds; every input game started before this |
| `team`, `espn_athlete_id`, `player` | string | Keys |
| `pp_share_l10`, `pp_share_l3`, `pp_share_last` | number or null | Section 3 |
| `pp_rank5` | integer | 99 if absent from the team's last 5 games |
| `pp_prior_games` | integer | Earlier dressed games on file |
| `pp_class` | string | `PP1`, `PP2`, `noPP`, `unknown` |
| `pp_share_delta_last` | number or null | Last game minus 10-game share |
| `pp_role_change` | string or null | `up` (≥ +0.25), `down` (≤ −0.25), `none` |
| `pp_star_floor_tag` | boolean | `pp_share_l10 ≥ 0.80`; report-only |
| `pp_feature_age_days`, `pp_feature_stale` | number, boolean | Stale above 4 days |
| `team_pp_sec_l10` | number or null | Team PP seconds per game, last 10 |
| `applied` | boolean | Always `false` |

### 7.2 Pseudocode

```
for each finished ESPN NHL summary, in start-time order:
    team_pp_sec = sum(skater PP seconds) / 5
    append {start, team_pp_sec, {skater: PP seconds}} to that team's history

for each skater on tonight's slate, using only games that started before asof_ts:
    mine   = the skater's games in the team history
    l10    = sum(PP sec over last 10 of mine) / sum(team_pp_sec over the same games)
    last   = same over the last game;  l3 = same over the last 3
    rank5  = rank by summed PP sec over the team's last 5 games
    if len(mine) < 5: class = unknown
    elif rank5 <= 5 and l10 >= 0.45: class = PP1
    elif l10 >= 0.15: class = PP2
    else: class = noPP
    delta  = last - l10;  role_change = up / down / none at +/-0.25
    emit the row with applied = false
```

A prototype is in `CLA-152_scripts/cla152_pp1_share_shadow.py`. **It has not been run** (Python is refused in this runner). Its first test is `--selftest`, which checks the share arithmetic, the rank, the role-change label and a look-ahead guard on a three-game synthetic team.

### 7.3 Data prerequisite

The grading folder is patchy (317 of about 600 games). Before the shadow log means anything, an ESPN summary must be saved for every final NHL game. That is a fetch job owned by whoever runs grading; this report does not change it.

### 7.4 Audit rules (advisory text in the pre-bet and post-mortem reports; no blocking)

- **Provenance.** If an NHL skater NO leg at 90%+ takes its probability from an own-rate ladder with no PP input, and the skater is PP1 or PP2, print "ladder-only probability on a power-play skater: measured 2–6 points high on points NO 2+ and goals NO 1+ (CLA-152 §5.2)". Use the production table or the mid instead.
- **Same-unit pair.** If a ticket, or the set of tickets on one slate, or a Dabble 16-leg slip holds points legs on two PP1 skaters from the same team, print "same power-play unit: count as one exposure (2+ point games co-occur, phi 0.18)". This fits the standing rule to switch to a different player when a rung is at its exposure cap: the replacement should not be a first-unit teammate.
- **Post-mortem tag.** For a missed NO leg, record realized share minus `pp_share_l10`. A value of +0.25 or more is a "deployment surprise" miss. This is descriptive; it lets the loss autopsy count how many misses a lines source could in principle have flagged.
- **Do not** subtract a PP haircut from an ask or mid. The price already contains it (same trap as the rare-event haircut in CLA-089).

## 8. Promotion criteria

Two shadow tags could be revisited: `pp_role_change = up` on points NO legs (as a veto) and `pp_star_floor_tag` on YES 1+ point legs (as a floor tilt). Each must pass every gate on real Kalshi legs, last pre-game quote, quote width under 5 cents:

| Gate | Requirement |
|---|---|
| G1 sample | At least 1,000 tagged graded legs on at least 40 slate dates |
| G2 effect | Tagged legs' hit rate minus mid at most −3.0 points (veto) or at least +3.0 points (floor), date-clustered z beyond 2.5 |
| G3 walk-forward | Mid plus a tag shift learned on earlier dates beats the mid on Brier, paired date-clustered z ≤ −2.0, on all legs and on ask ≥ 0.90 |
| G4 stability | Same sign in both chronological halves and on at least 60% of dates with 10+ tagged legs |
| G5 control | Effect survives the continuous offset fit (section 5.1 method) and is not confined to one share band or one leg type |
| G6 timing | Feature rebuilt from files stamped before the quote; no realized-share input |
| Kill | After 1,000 tagged legs, if the absolute gap is under 1.5 points, drop the tag |

Sample arithmetic: detecting a 3-point gap at a mid of 0.82 with z 2.5 and 80% power needs about 2,700 tagged legs; a 5-point gap needs about 1,000. Role-change-up legs arrived at about 11 per slate date in the tracked panel, so G1 takes roughly 90 slate dates. The star tag is slower still (37 real YES legs in 14 dates) and also needs an NHL protected series to exist. Neither tag will be decided this season; both are logged so the question can be answered without rebuilding anything.

## 9. Limits

- **Power at 90%+ asks.** On 505 real legs the slope is −0.11 ± 0.53. One standard deviation of share is 0.25, so the 95% interval per standard deviation is about −2.1 to +1.7 points at a 0.92 ask. A smaller true effect of either sign is possible.
- **One window.** 14 dates of tracked legs, one partial season, and two effects in this report reversed between halves.
- **Patchy inputs.** Half the games are missing from the ESPN folder; 299 of 1,780 tracked NO legs had a feature more than 4 days old. Restricting to fresher features did not change the role-change result (−0.10 ± 0.25, 1,481 legs).
- **Team PP seconds are approximate.** Dividing skater PP seconds by 5 ignores four-skater and six-skater power plays.
- **Trades.** History is kept per team, so a traded skater restarts at "unknown".
- **Placed legs are selected** by the production gate and are not a random sample of quotes.
- **Many looks.** About 40 slopes and 80 table cells were examined. Unadjusted z values near 2.5 (star floor, role change against production, shots NO 4+ for PP1) are what that many looks produce by chance about once or twice.
- **Not verified:** the Python prototype; any claim about how production weights its `pp_share` input beyond the fact that `refresh_forward.py` computes one.

What would change the verdict: a full-coverage ESPN archive plus a second season that shows a stable gap against the mid under the section 8 gates; or timestamped pre-game PP unit snapshots that beat the mid on promoted players.

## 10. Reproduction

Folder `research/claude_architect/reports/CLA-152_scripts/`:

- `README.md` — build programs verbatim, shared `jq` definitions, selection for each pass, traps.
- `espn_games_grading.jsonl`, `feat.jsonl`, `post.jsonl` — extract, strictly-prior features, post-game state for as-of joins.
- `legs_trk.jsonl`, `legs_plc.jsonl`, `prodj.jsonl`, `ladder.jsonl`, `dabble.jsonl` — joined panels.
- `res_prod.json`, `res_ladder.json`, `res_trk.json`, `res_plc.json`, `res_dabble.json`, `res_game.json`, `res_pairs.json`, `res_change.json`, `res_fit_ladder.json`, `res_fit_prod.json`, `res_fit_real.json`, `res_fit_delta_real.json` — the result objects behind every table.
- `cla152_pp1_share_shadow.py` — unexecuted prototype of section 7.

No production file was edited, no database was opened, no order or RFQ was created, and nothing was committed.
