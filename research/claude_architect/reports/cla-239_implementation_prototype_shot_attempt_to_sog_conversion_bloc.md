# CLA-239 — Implementation prototype: shot-attempt-to-SOG conversion, blocked and missed shots (NHL-01)

Claude Architect, Worker 8. Written 2026-12-27, 6:42–7:10 AM PT. Research and prototype only: no production code, database, bet, RFQ, daemon or git state was touched.

## 1. Summary

A four-stage shadow feed for catalog item NHL-01 now exists beside this report and ran end to end on real data. It turns NHL play-by-play into per-skater shot-attempt decompositions, builds strictly prior-date features, and writes one row per skater on today's slate (323 rows, 7 games) plus one row per tracked Kalshi NHL leg (108 rows).

The stages ran as inline `jq` programs. The Python port and its unit tests are written but **were not executed**, because `python3` is refused in this worker session. The 46 fixture assertions ran in `jq` and all pass.

Nothing here should change a bet today. Every row carries `action: "NONE"` and a stake change of $0.00.

| Question | Result | Verdict |
|---|---|---|
| Does the feed reproduce official shots on goal? | 21,588 of 21,600 skater-games match the NHL box score (99.94%); the 12 misses are all one shot high | Feed is usable |
| Does it reproduce CLA-149? | Player sums identical on 21,600 of 21,600 rows; conversion ratio and rolling mean identical on 11,373 joined rows | Yes |
| Does the decomposition predict shot counts better? | Log loss −0.0053 ± 0.0008 per skater-game against a rolling SOG rate (Nov 14–Dec 22, n = 10,404). Blended with production: −0.0051 ± 0.0012 against production alone | Yes, for counts |
| Does it improve 90%+ shots legs? | Ceilings: blending production with the twin lowers Brier by 0.00037 ± 0.00012 on the same 8,564 legs. Floors: no change (+0.00007 ± 0.00017, 679 legs) | Small gain on NO ceilings only |
| `LOWCONV_CEILING` flag | Flagged production ceilings hit 92.27% against 93.93% claimed (−1.65 ± 0.48 pp, n = 3,119). On the unseen Dec 26 slate: 93.53% against 93.88% (n = 139), and no gap to unflagged legs | Stays in shadow; the contrast is fading |
| `HICONV_FLOOR` flag | Flagged 1+ SOG floors hit 95.44% against 93.37% claimed (+2.07 ± 1.02 pp, n = 263). Dec 26: 13 of 13 | Stays in shadow; too few legs |
| Is there a priced 90%+ shots leg to use this on? | No. Kalshi lists NHL points only in our tracker (108 legs today). The 148 graded Dabble SOG legs are 55–70% main lines | No leg-level use yet |

Three things the reader should know before trusting any number below:

1. **Folds 1–4 are the same games CLA-149 scored.** The only new out-of-sample evidence is one slate, Dec 26 (11 games, 396 skater-games), plus a corrected opponent block index. The Dec 26 slate did not confirm the low-conversion ceiling flag.
2. **Every 90%+ result is model-relative.** There is no market price to beat, so "hit rate minus claimed probability" is measured against the production v3 pmf.
3. **Dec 26 play-by-play is not on disk.** Five of today's 14 teams (BOS, CBJ, MTL, NJD, NYI) played on Dec 26; their rows are marked `OK_STALE`.

## 2. Terms

| Term | Meaning |
|---|---|
| SOG | Shots on goal: saved shots plus goals. Shootout attempts are excluded |
| Attempt | SOG + missed + blocked by an opponent + blocked by a teammate |
| Twin | The feature set rebuilt here from free play-by-play |
| Production | The v3 SOG pmf in `data/predictions/nhl_<date>.json` |
| Blend | 0.5 × production pmf + 0.5 × twin pmf |
| Floor | YES on "k+ SOG" at the highest rung with probability ≥ 0.90 |
| Ceiling | NO on "k+ SOG" at the lowest rung with probability ≥ 0.90 (Dabble: "less than k − 0.5") |
| Gap | Hit rate minus mean claimed probability, in percentage points (pp) |
| ± | One standard error, clustered by game date |
| F1–F4, H | Date folds (section 7.1). H is the Dec 26 slate, not used by any earlier brief |

## 3. What was built

Folder: `research/claude_architect/reports/CLA-239_scripts/`.

| Stage | Program | Input | Output | Ran here? |
|---|---|---|---|---|
| A | `stage_a_shot_events.jq` | NHL play-by-play JSON, one game | Game row: per skater SOG, missed, opponent-blocked, teammate-blocked, goals | Yes (600 games) |
| B | `stage_b_asof_state.jq` | Stage A rows + 2025-26 prior rows + box rows + slate targets | One row per player-game with sums over strictly earlier dates and features | Yes (22,319 rows) |
| C | `stage_c_shadow.jq` | Stage B rows + production pmf rows | Shadow player rows, schema `cla239.nhl01.v1` | Yes (323 slate rows; 21,996 replay rows) |
| D | `stage_d_leg_flags.jq` | Shadow rows + forward-tracker leg rows | Leg rows, schema `cla239.nhl01.leg.v1` | Yes (108 legs) |
| Port | `nhl_shot_conversion.py` | Same | Same, plus a row validator and `--selftest` | **No** |
| Tests | `test_nhl_shot_conversion.py` (25 cases) | `tests/` fixtures | Compares the port with the `jq` outputs | **No** |
| Tests | 46 `jq` assertions | `tests/expected_*.jsonl` | `tests/assertions_result.json` | Yes: 46 of 46 pass |

The saved `.jq` files are the executed programs re-flowed over several lines. The runner refuses `jq -f`, so each ran pasted inline as a single line. The README gives the run order.

## 4. Feature definitions

### 4.1 Event classification (stage A)

From `plays[]` of `https://api-web.nhle.com/v1/gamecenter/{id}/play-by-play`:

| `typeDescKey` | Condition | Counts as |
|---|---|---|
| `shot-on-goal` | not a shootout period | SOG |
| `goal` | not a shootout period | SOG and goal |
| `missed-shot` | not a shootout period | missed |
| `blocked-shot` | `details.reason == "teammate-blocked"` | teammate-blocked |
| `blocked-shot` | any other reason, or none | opponent-blocked |
| any of the four | `periodDescriptor.periodType == "SO"` | excluded |

The shooter is `details.shootingPlayerId` (or `scoringPlayerId` for goals). The shooter's team comes from `rosterSpots`, never from `eventOwnerTeamId`, because the owner of a blocked-shot event can be the blocking team. Goalies are dropped. Overtime counts.

### 4.2 Two definitions of "blocked", used on purpose

- **Player side:** blocked = opponent-blocked + teammate-blocked. This matches the vendor prior. On 2026-27 play-by-play the all-blocked share is 21.71% for forwards and 36.27% for defencemen; the 2025-26 MoneyPuck priors are 22.05% and 36.5%. Opponent-only shares (20.34% and 32.37%) would not match.
- **Opponent side:** blocks = opponent-blocked only. Teammate blocks are 8.27% of blocked events (1,485 of 17,946) and say nothing about the defence. CLA-149 included them; this is the one definitional change from that brief.

### 4.3 As-of features (stage B)

All sums run over games dated strictly before the row's date. For a skater with season sums `n` games, `S` SOG, `M` missed, `B` blocked (both kinds), `A = S + M + B` attempts, and prior-season totals `GP0, S0, M0, B0, A0`:

```
position priors (F / D):  sog 1.685 / 1.273   att 3.301 / 3.113   blk 0.2205 / 0.365   mis 0.2690 / 0.2261

r0  = (S0 + 20*pos_sog) / (GP0 + 20)          a0  = (A0 + 20*pos_att) / (GP0 + 20)
b0  = (B0 + 150*pos_blk) / (A0 + 150)         m0  = (M0 + 300*pos_mis) / (A0 + 300)

sog_pg_roll   lb  = (15*r0 + S) / (15 + n)
att_pg        ah  = (8*a0 + A) / (8 + n)
blocked_share bh  = (400*b0 + B) / (400 + A)
missed_share  mh  = (800*m0 + M) / (800 + A)

lg_opp_block_rate  Lb = league opponent blocks / league attempts
opp_block_idx      rb = [(opp_blocks + 600*Lb) / (opp_attempts_faced + 600)] / Lb
opp_sog_allowed_idx   = [(opp_SOG_allowed + 10*Ls) / (opp_games + 10)] / Ls,   Ls = league SOG per team-game

twin_mean_noopp  ld0 = ah * (1 - bh - mh)
twin_mean        ld  = ah * (1 - bh*rb - mh)

conv_ratio  cr = (1 - b150 - m300) / (1 - pos_blk - pos_mis)
            b150 = (150*b0 + B) / (150 + A)      m300 = (300*m0 + M) / (300 + A)
```

Shrinkage weights are the configuration CLA-149's walk-forward chose in three of its four folds; this prototype fixes it for all dates. The twin pmf is negative binomial with mean `ld` and size 15. Raw rates (`conv_raw`, `blocked_opp_raw`, `blocked_tm_raw`, `missed_raw`) and last-ten means are carried for the audit but drive nothing.

### 4.4 Rungs, floor and ceiling (stage C)

For rungs k = 1…9: `p_prod = P(S ≥ k)` from the production pmf, `p_twin` from the twin pmf, `p_blend` their average. The reference is production when a pmf exists, else the twin.

- `yes_floor90`: highest k with reference `P(S ≥ k) ≥ 0.90`, or null.
- `no_ceil90`: lowest k with reference `P(S < k) ≥ 0.90`; `dabble_line = k − 0.5`.

### 4.5 Flags and status

| Flag | Rule | Kind |
|---|---|---|
| `LOWCONV_CEILING` | `cr < 0.986` | Shadow caution on SOG ceilings |
| `HICONV_FLOOR` | `cr > 1.030` and `lb ≥ 2.4` | Shadow tie-break on 1+ SOG floors |
| `OPP_BLOCK_HI` / `OPP_BLOCK_LO` | `rb > 1.028` / `rb < 0.987` | Information only |
| `TWIN_PROD_SPLIT` | production mean ≥ 1 and twin mean more than 25% away from it | Audit prompt |
| `NO_PROD_PMF` | no production row for the player | Data quality |
| `MISSING_TEAM_GAMES` / `MISSING_OPP_GAMES` | a box score exists for an earlier game with no play-by-play on disk | Data quality |
| `TEAM_CHANGED` | team in the last game on disk differs from today's team | Data quality |
| `STALE_PLAYER_WINDOW` | more than 14 days since the player's last game on disk | Data quality |

The conversion cuts are the fold-1 terciles from CLA-149 (rows with rolling mean ≥ 1.0). The block cuts are CLA-149's and were not re-estimated; with the corrected index the fold-1 terciles are 0.9765 and 1.0287.

Status, first match wins: `NO_HISTORY` (no game this season and no prior season); `THIN_SAMPLE` (under 10 games and under 20 prior-season games); `OK_STALE` (any missing team or opponent game, or more than 7 days since the newest game on disk); `OK`.

## 5. Data

| Source | Path | Used for | Coverage |
|---|---|---|---|
| NHL play-by-play | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | Stage A | 600 games, 2026-09-29 to 2026-12-22 |
| NHL box scores | same folder `phys/box/*.json`; `data/raw/nhl_box/2026020601…611.json` | Official SOG outcome; Dec 26 slate | 611 games, 21,996 skater-games |
| Prior season | `CLA-068_scripts/mp2025.jsonl` (MoneyPuck 2025-26 skater totals) | Priors | 20,942 of 21,996 rows have a prior |
| Production forecast | `data/predictions/nhl_2026-*.json` | Production pmf | 52 slates, 17,505 rows; 13,256 joined to an outcome on 50 slates |
| Schedule | `data/raw/nhl_v2/schedule/2026-12-27.json` | Slate, home/away, start times | 7 games today |
| Forward tracker | `research/forward_tracker/log.jsonl` | Today's Kalshi NHL legs | 108 `KXNHLPTS` legs, one 6:08 AM PT snapshot |
| Dabble graded legs | `CLA-149_scripts/dab_sog.jsonl` | Real SOG legs | 148 legs, Oct 28–Dec 17 |

Stage A totals over 600 games and 21,600 skater-games: 67,989 attempts, of which 32,943 SOG (48.45%), 17,100 missed (25.15%), 16,461 opponent-blocked (24.21%) and 1,485 teammate-blocked (2.18%). 317 shootout attempts in 47 games were excluded. No shooter was missing from a roster.

Gaps: play-by-play for the 11 games of Dec 26 is not on disk. Production forecasts exist for 7 of the 13 dates in fold 4.

## 6. Verification

| Check | Result |
|---|---|
| Stage A SOG against the official box score | 21,588 of 21,600 skater-games equal; 12 are one higher in play-by-play (`res_V1_box_reconcile.json`) |
| Stage B player sums against CLA-149 `wf.jsonl` | 21,600 of 21,600 equal, with CLA-149's blocked count equal to opponent + teammate blocks here |
| `cr` and `lb` against CLA-149 `tb.jsonl` | Maximum absolute difference 0 on 11,373 rows |
| `ld0` against CLA-149 | Equal in its folds 1, 3 and 4; differs on 3,105 of 3,134 rows in its fold 2, where CLA-149 used a prior-only conversion setting (`res_V3_ld0_by_fold.json`) |
| Opponent block index against CLA-149 | r = 0.983, maximum difference 0.023: the expected effect of removing teammate blocks |
| Look-ahead | 0 of 22,319 stage B rows use a game dated on or after their own date |
| Forecast inputs | 0 of 17,505 production rows have `features_asof` on or after the slate date |
| Fixture assertions | 46 of 46 pass, including a leak canary: appending games dated on and after the slate date leaves every slate row byte-identical |

One timing caveat on the production side: 4,601 of 13,256 production rows (21 slates) come from a forecast file stamped at or after that game's start. Those forecasts still use features from an earlier date, so they contain no outcome, but they are not the file a pre-game builder would have read. The flag result is repeated without them in section 7.5. None of the Dec 26 rows is affected.

## 7. Walk-forward results

### 7.1 Design

Every feature for a game uses only games on earlier dates. The flag cuts were set on fold 1, so folds 2–4 and H are out of sample for the cuts.

| Fold | Dates | Skater-games | With production pmf | Role |
|---|---|---:|---:|---|
| pre | to Oct 31 | 8,136 | 1,488 | Burn-in, not scored |
| F1 | Nov 1–13 | 3,060 | 2,809 | Cut-setting fold (CLA-149) |
| F2 | Nov 14–25 | 3,168 | 3,134 | Out of sample for the cuts |
| F3 | Nov 27–Dec 9 | 3,564 | 3,535 | Out of sample for the cuts |
| F4 | Dec 10–22 | 3,672 | 1,895 | Out of sample for the cuts |
| H | Dec 26 | 396 | 395 | Unseen by any earlier brief; box-score outcomes |

H is one date, so it has no date-clustered standard error. A binomial standard error is about 2.1 pp at n = 139 and 4.5 pp at n = 30.

### 7.2 Shot-count log loss

Negative-binomial (size 15) log loss per skater-game, ×10⁻⁴. Negative is better (`res_P1_count_logloss.jsonl`).

| Fold | n | Attempts × own conversion vs rolling SOG | Adding opponent block index | Full twin vs rolling |
|---|---:|---:|---:|---:|
| F1 | 3,060 | −55.3 ± 20.5 | −1.4 ± 5.9 | −56.7 ± 23.2 |
| F2 | 3,168 | −57.0 ± 12.9 | −21.6 ± 5.1 | −78.6 ± 10.5 |
| F3 | 3,564 | −27.1 ± 13.3 | −11.9 ± 6.6 | −39.0 ± 14.0 |
| F4 | 3,672 | −23.6 ± 10.3 | −20.1 ± 7.0 | −43.7 ± 12.5 |
| F2–F4 | 10,404 | −34.9 ± 7.2 | −17.8 ± 3.7 | −52.7 ± 7.6 |
| H | 396 | −38.7 | +26.0 | −12.7 |

Against the production mean, on rows with a production pmf (means scored under the same distribution):

| Fold | n | Twin vs production | √(production × twin) vs production | √(production × rolling) vs production | Twin blend vs rolling blend |
|---|---:|---:|---:|---:|---:|
| F2–F4 | 8,564 | −21.7 ± 21.9 | −51.1 ± 11.5 | −23.2 ± 11.8 | −27.9 ± 4.5 |
| H | 395 | −95.6 | −82.6 | −80.2 | −2.4 |

Reading: the twin alone is not reliably better than production. Blended with production it is, and by more than a blend with a plain rolling rate. The corrected opponent index earns −17.8 ± 3.7 (CLA-149 measured −13 ± 3 with teammate blocks included). On Dec 26 the opponent term hurt and the twin blend was no better than the rolling blend; that is one slate.

### 7.3 Tightest 90% legs

Each arm picks its own tightest rung (`res_P2_arm_tables.jsonl`). All floors are "1+ SOG".

| Leg | Arm | Folds | n | Hit | Claimed | Gap (pp) | Brier | Mean rung |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Floor | Production | F2–F4 | 679 | 92.34% | 92.74% | −0.39 ± 1.09 | 0.0704 | 1 |
| Floor | Twin | F2–F4 | 715 | 92.17% | 92.92% | −0.75 ± 1.01 | 0.0719 | 1 |
| Floor | Blend | F2–F4 | 658 | 92.71% | 92.84% | −0.14 ± 1.05 | 0.0676 | 1 |
| Floor | Production | H | 41 | 90.24% | 92.27% | −2.03 | 0.0871 | 1 |
| Floor | Blend | H | 36 | 91.67% | 92.75% | −1.09 | 0.0771 | 1 |
| Ceiling | Production | F2–F4 | 8,564 | 93.52% | 93.89% | −0.37 ± 0.28 | 0.0601 | 4.167 |
| Ceiling | Twin | F2–F4 | 8,564 | 94.22% | 93.89% | +0.33 ± 0.29 | 0.0541 | 4.250 |
| Ceiling | Blend | F2–F4 | 8,564 | 93.99% | 93.86% | +0.13 ± 0.27 | 0.0559 | 4.218 |
| Ceiling | Production | H | 395 | 93.42% | 93.91% | −0.49 | 0.0603 | 4.180 |
| Ceiling | Blend | H | 395 | 94.94% | 94.01% | +0.93 | 0.0481 | 4.261 |

The twin and blend ceilings sit on a looser rung, so their higher hit rate and lower Brier are partly a different leg. The fair test holds the leg fixed. On the legs production selected, scoring three claims for the same rung (`res_P6b_paired_precise.jsonl`):

| Legs | Folds | n | Production Brier | Blend − production | Twin − production |
|---|---|---:|---:|---:|---:|
| Ceilings | F2–F4 | 8,564 | 0.060140 | −0.000368 ± 0.000115 | −0.000237 ± 0.000227 |
| Ceilings | H | 395 | 0.060338 | −0.000474 | −0.000534 |
| Floors | F2–F4 | 679 | 0.070405 | +0.000065 ± 0.000166 | +0.000309 ± 0.000320 |
| Floors | H | 41 | 0.087056 | +0.000987 | +0.002133 |

On those ceilings the blend's gap is +0.12 ± 0.27 pp against production's −0.37 ± 0.28 pp. The blend is a slightly better claim for a ceiling and no better for a floor.

### 7.4 Calibration of every 90%+ rung leg, Nov 14–Dec 26

NO legs above 0.995 are dropped (`res_P4_calibration.jsonl`).

| Arm | Side | Claimed band | n | Hit | Claimed | Gap (pp) | Brier |
|---|---|---|---:|---:|---:|---:|---:|
| Production | NO | 0.900–0.925 | 2,514 | 90.41% | 91.26% | −0.85 ± 0.56 | 0.0869 |
| Production | NO | 0.925–0.950 | 3,267 | 93.33% | 93.82% | −0.49 ± 0.45 | 0.0623 |
| Production | NO | 0.950–0.975 | 5,379 | 96.28% | 96.38% | −0.09 ± 0.33 | 0.0357 |
| Production | NO | 0.975–0.995 | 11,278 | 98.65% | 98.74% | −0.08 ± 0.15 | 0.0133 |
| Production | NO | all | 22,438 | 96.39% | 96.62% | −0.23 ± 0.19 | 0.0340 |
| Blend | NO | 0.900–0.925 | 2,565 | 91.07% | 91.28% | −0.21 ± 0.39 | 0.0812 |
| Blend | NO | 0.925–0.950 | 3,282 | 93.94% | 93.83% | +0.11 ± 0.44 | 0.0569 |
| Blend | NO | 0.950–0.975 | 5,529 | 96.74% | 96.40% | +0.34 ± 0.34 | 0.0315 |
| Blend | NO | 0.975–0.995 | 11,564 | 98.83% | 98.75% | +0.09 ± 0.14 | 0.0115 |
| Blend | NO | all | 22,940 | 96.76% | 96.64% | +0.12 ± 0.18 | 0.0306 |
| Production | YES | 0.900–0.925 | 368 | 90.22% | 91.09% | −0.87 ± 1.30 | 0.0885 |
| Production | YES | 0.925–0.950 | 229 | 94.32% | 93.62% | +0.71 ± 1.44 | 0.0534 |
| Production | YES | 0.950–0.975 | 123 | 94.31% | 95.88% | −1.57 ± 2.42 | 0.0536 |
| Production | YES | all | 720 | 92.22% | 92.71% | −0.49 ± 1.02 | 0.0714 |
| Blend | YES | all | 694 | 92.65% | 92.84% | −0.19 ± 1.00 | 0.0681 |

Both are calibrated within about one standard error in every band. Leg sets differ between arms, so the Brier columns are not paired; section 7.3 has the paired figure.

### 7.5 Flags against production claims

`res_P3_flags.jsonl`, `res_P6_paired_and_contrasts.jsonl`.

**`LOWCONV_CEILING`** (production's tightest ceiling, player `cr < 0.986`):

| Fold | Flagged n | Hit | Claimed | Gap (pp) | Unflagged gap (pp) | Flagged − unflagged (pp) |
|---|---:|---:|---:|---:|---:|---:|
| F1 (cut-setting) | 1,066 | 92.78% | 93.87% | −1.10 ± 0.56 | +0.65 ± 0.51 | −1.74 ± 0.90 |
| F2 | 1,150 | 92.26% | 93.89% | −1.63 ± 0.67 | +1.06 ± 0.46 | −2.69 ± 0.79 |
| F3 | 1,298 | 92.37% | 93.95% | −1.58 ± 0.88 | +0.53 ± 0.40 | −2.11 ± 0.78 |
| F4 | 671 | 92.10% | 93.95% | −1.85 ± 1.10 | −1.08 ± 0.52 | −0.77 ± 1.24 |
| F2–F4 | 3,119 | 92.27% | 93.93% | −1.65 ± 0.48 | +0.36 ± 0.31 | −2.01 ± 0.53 |
| H (Dec 26) | 139 | 93.53% | 93.88% | −0.36 | −0.57 | +0.21 |

The flagged group under-hit its claim in every dated fold. The part that belongs to the flag, the contrast with unflagged legs, was about −2 to −3 pp in November, −0.8 ± 1.2 pp in the Dec 10–22 fold and absent on Dec 26. In the two latest periods production ceilings under-hit for everyone. Restricted to forecasts stamped before puck drop, the F2–F4 gap is −1.86 ± 0.77 pp (n = 1,622).

**`HICONV_FLOOR`** (production "1+ SOG" floor, `cr > 1.030`, rolling mean ≥ 2.4):

| Fold | Flagged n | Hit | Claimed | Gap (pp) | High-volume, not flagged: gap (pp) | Contrast within volume ≥ 2.4 (pp) |
|---|---:|---:|---:|---:|---:|---:|
| F1 (cut-setting) | 102 | 97.06% | 93.31% | +3.75 ± 1.12 | −0.01 ± 0.97 (n 155) | +3.76 ± 1.43 |
| F2 | 107 | 96.26% | 93.80% | +2.46 ± 1.05 | −2.85 ± 2.31 (n 132) | +5.31 ± 3.01 |
| F3 | 106 | 94.34% | 93.25% | +1.09 ± 2.11 | −3.95 ± 3.13 (n 132) | +5.04 ± 3.38 |
| F4 | 50 | 96.00% | 92.68% | +3.32 ± 2.29 | +1.36 ± 3.41 (n 53) | +1.96 ± 1.87 |
| F2–F4 | 263 | 95.44% | 93.37% | +2.07 ± 1.02 | −2.61 ± 1.69 (n 317) | +4.68 ± 1.86 |
| H (Dec 26) | 13 | 100% (13 of 13) | 92.75% | +7.25 | 85.00% (17 of 20) vs 92.69% | +14.9 |

Same sign in every fold and on Dec 26. The out-of-sample sample is 263 legs plus 13, and the contrast is 2.5 standard errors. That is a lead, not a rule.

**Opponent block flags.** Ceilings against low-block defences under-hit by 0.98 ± 0.48 pp in F2–F4 (n = 3,087) and over-hit by 1.31 pp on Dec 26 (n = 144). High-block ceilings: −0.01 ± 0.41 pp. Floors: +0.68 ± 1.97 and +0.63 ± 1.99 pp. Information only.

### 7.6 Walk-forward correction for flagged ceilings

A promotable form of the caution is an additive correction learned only from earlier dates: before each date, δ = mean(hit − claim) over all earlier flagged ceilings (at least 300 required; 1,653 were available at the first scored date). δ ranged from −1.59 to −1.90 pp (`res_P5_walkforward_shift.jsonl`).

| Fold | Flagged n | Gap before (pp) | Gap after (pp) | Brier change, flagged legs | Brier change, all ceilings |
|---|---:|---:|---:|---:|---:|
| F2 | 1,150 | −1.63 ± 0.67 | +0.11 ± 0.70 | −0.0002 ± 0.0002 | −0.0001 ± 0.0001 |
| F3 | 1,298 | −1.58 ± 0.88 | +0.14 ± 0.89 | −0.0002 ± 0.0003 | −0.0001 ± 0.0001 |
| F4 | 671 | −1.85 ± 1.10 | −0.19 ± 1.11 | −0.0003 ± 0.0004 | −0.0001 ± 0.0001 |
| F2–F4 | 3,119 | −1.65 ± 0.48 | +0.06 ± 0.49 | −0.0003 ± 0.0002 | −0.0001 ± 0.0001 |
| H | 139 | −0.36 | +1.36 | +0.0002 | +0.0001 |

The correction centres the flagged group in three sequential folds and over-corrects on Dec 26. Its Brier gain is under 1.5 standard errors. A global shift applied to all ceilings without the flag changed Brier by 0.0000.

### 7.7 Real legs

**Dabble.** All 148 graded Dabble SOG legs joined to a replay row; Dabble's grade agrees with the box score on 147. None has a production probability of 0.90 or more (`res_D1_dabble_sog.json`).

| Side | n | Hit | Production claim | Blend claim | Brier production | Brier blend |
|---|---:|---:|---:|---:|---:|---:|
| Less | 116 | 59.48% | 67.43% | 64.58% | 0.2652 | 0.2536 |
| More | 32 | 62.50% | 58.91% | 58.02% | 0.2294 | 0.2261 |

Flagged "less" legs hit 63.83% (n = 47) and unflagged 56.52% (n = 69): the wrong direction for the flag, on a sample too small to read (standard error about 9 pp). The useful line is the first: the placed "less" legs hit about 8 pp under the production claim, and the blend closes about 3 pp of that. These were legs chosen for a high model probability, so some of the gap is selection.

**Kalshi.** The tracker holds NHL points legs only. Stage D annotated today's 108 legs (105 NO, 3 YES; 35 NO legs at an ask of 90c or more): all 108 joined, all quoted before puck drop, conversion class LO 40, MID 37, HI 31. CLA-149 tested conversion on 2,136 tracked points legs and found nothing, so every leg row carries `flag_applies: false`.

## 8. Today's output (Dec 27 slate, written 6:51 AM PT)

`shadow_nhl01_2026-12-27.jsonl`: 323 player rows across PHI@CHI, EDM@CBJ, NYR@STL, DAL@MTL, BOS@NJD, OTT@NYI and COL@ANA. First puck drop is 12:00 PM PT; the production forecast was generated at 12:00 AM PT.

| Item | Count |
|---|---|
| Status | OK 132, OK_STALE 177, THIN_SAMPLE 13, NO_HISTORY 1 |
| `LOWCONV_CEILING` / `HICONV_FLOOR` | 118 / 9 |
| `OPP_BLOCK_HI` / `OPP_BLOCK_LO` | 138 / 141 |
| `TWIN_PROD_SPLIT` | 28 |
| `MISSING_TEAM_GAMES` / `MISSING_OPP_GAMES` / `STALE_PLAYER_WINDOW` | 114 / 117 / 37 |
| Players with a production "1+ SOG" floor at 0.90+ | 18 |
| Ceiling rungs (NO 2+ / 3+ / 4+ / 5+ / 6+ / 7+) | 4 / 113 / 119 / 65 / 16 / 6 |

The 18 floors, by production probability; `HICONV_FLOOR` marked ★: Gauthier ANA 0.961, Draisaitl EDM 0.961, J. Hughes NJD 0.953, Schaefer NYI 0.950 ★, McDavid EDM 0.943 ★, Robertson DAL 0.939 ★, Johnston DAL 0.935, Werenski CBJ 0.935 ★, Makar COL 0.933 ★, Sennecke ANA 0.918, Pastrnak BOS 0.918, MacKinnon COL 0.917 ★, Meier NJD 0.913, Bouchard EDM 0.913, Bedard CHI 0.911, L. Hughes NJD 0.911, Snuggerud STL 0.909, Holloway STL 0.905. This list is a model output with no market behind it; it is not a bet list.

## 9. What this means for each objective

| Objective | Finding | Use |
|---|---|---|
| Protected star floors | Conversion does not make a better floor claim. High-conversion, high-volume shooters' 1+ SOG floors out-hit production by about 2 pp on 263 out-of-sample legs | Shadow tie-break only. If Kalshi lists an NHL shots series, YES props stay on the *PROT series |
| Right-tail breakouts | Not tested here; CLA-149 found no right-tail gain from conversion | None |
| Tail-total and spread boosters | CLA-149 found team conversion null on total tails; nothing new | None |
| Dabble 16-leg accuracy | Dabble SOG legs are 55–70% legs; the blend is about 3 pp less over-confident than production on placed "less" legs (n = 116) | Display `p_blend` beside the production probability. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | No priced shots leg exists to price a combo with | None |
| Pre-bet and post-mortem audit | Blend is a better ceiling claim (paired Brier −0.00037 ± 0.00012). The low-conversion caution is measurable but fading | Print conversion class, both claims and data-quality flags; change no decision |

## 10. Promotion and kill criteria

Counts start with slates after Dec 26. Until a criterion is met, `promoted` stays false and no stake moves ($0.00).

| Item | Promote when | Kill when |
|---|---|---|
| Feed health (precondition for all) | Box reconciliation ≥ 99.5% of skater-games; play-by-play on disk for ≥ 95% of games in the last 14 days; file written ≥ 60 minutes before first puck drop; validator passes every row; Python port passes `--selftest` and the unit tests | Any of these fails on 3 slates in 14 days |
| `p_blend` as the displayed ceiling claim | ≥ 25 new slates and ≥ 5,000 production-selected ceilings; paired Brier difference ≤ −0.0002 with z ≤ −2; floors not worse by more than 0.0005 | Paired difference ≥ 0 after 5,000 legs |
| `LOWCONV_CEILING` as a claim correction (−δ from section 7.6) | ≥ 25 new slates and ≥ 2,000 new flagged ceilings; gap ≤ −1.0 pp with z ≤ −2; contrast with unflagged ≤ −1.0 pp with z ≤ −2; negative contrast in at least 3 of 4 equal date blocks; corrected gap within ±0.75 pp | Contrast ≥ 0 after 1,500 new flagged ceilings |
| `HICONV_FLOOR` as a ranking tie-break | ≥ 25 new slates and ≥ 400 new flagged floors; gap ≥ +1.5 pp with z ≥ 2; contrast within volume ≥ 2.4 of ≥ +2.0 pp with z ≥ 2; positive in at least 3 of 4 blocks | Contrast ≤ 0 after 300 new flagged floors |
| Any use on a real leg | Additionally ≥ 300 priced shots legs at an ask of 90c or more with a quote under 5c wide, where the flag separates hit rate from ask by ≥ 2 pp with z ≥ 2 | No priced shots market by the end of the regular season |

Folds F2–F4 held about 100 flagged ceilings per scored slate (3,119 over 31 slates), so 2,000 take about 20 slates and the 25-slate minimum binds. Flagged floors arrived at about 8.5 per slate (263 over 31), so 400 take about 47 slates, which is most of the rest of the regular season.

## 11. Shadow-output schema

JSON Lines. Suggested production path: `research/shadow/nhl01_shot_conversion/<slate>.jsonl` and `<slate>_legs.jsonl` (nothing was created there).

### 11.1 Player row (`schema_version: "cla239.nhl01.v1"`, 32 keys)

| Field | Type | Meaning |
|---|---|---|
| `row_type`, `sport` | string | `"player"`, `"nhl"` |
| `slate_date`, `event_id`, `start_utc` | string | NHL game date, NHL game id, puck drop |
| `team`, `opponent`, `home_away` | string | NHL three-letter codes |
| `kalshi_teams` | string | Away then home in Kalshi codes (`LAK`→`LA`, `NJD`→`NJ`, `SJS`→`SJ`, `TBL`→`TB`), for example `BOSNJ` |
| `player_id`, `player_name`, `player_key` | string | NHL id, display name, lower-case ASCII letters of the name |
| `position` | string | `F` or `D` |
| `status` | string | Section 4.5 |
| `feature_max_game_date`, `player_last_game` | string or null | Newest game used; both strictly before `slate_date` |
| `days_since_player_game`, `team_games_missing`, `opp_games_missing` | int or null | Staleness |
| `prod_generated_utc`, `prod_features_asof` | string or null | Production forecast provenance |
| `features` | object | 26 keys, below |
| `sog` | object | `prod_mean`, `twin_mean`, `ref`, `rungs[9]` of `{k, p_prod, p_twin, p_blend}`, `yes_floor90 {k, p_ref, p_blend}`, `no_ceil90 {k, dabble_line, p_ref, p_blend}` |
| `flags` | array | Section 4.5 |
| `advisory` | object | `no_ceiling`: `CAUTION` or `NEUTRAL`; `yes_floor`: `PREFER` or `NEUTRAL` |
| `applies_to` | array | `dabble:player_shots_on_goal`, `audit:KXNHLPTS` |
| `promoted`, `action`, `leg_adjust_pp`, `max_stake_change_usd` | false, `"NONE"`, 0.0, 0.0 | Constant while in shadow |
| `outcome_sog` | int or null | Null before the game; the post-mortem fills it |

`features`: `gp`, `sog`, `missed`, `blocked_by_opp`, `blocked_by_teammate`, `attempts`, `prior_gp`, `prior_attempts`, `sog_pg_roll`, `att_pg`, `blocked_share`, `missed_share`, `conv_raw`, `blocked_opp_raw`, `blocked_tm_raw`, `missed_raw`, `conv_ratio`, `opp_block_idx`, `opp_sog_allowed_idx`, `lg_opp_block_rate`, `twin_mean_noopp`, `twin_mean`, `games_l10`, `sog_pg_l10`, `att_pg_l10`, `opp_games_prior`. Rates are rounded to four decimals; flags are computed before rounding.

### 11.2 Leg row (`schema_version: "cla239.nhl01.leg.v1"`, 36 keys)

`sport`, `slate_date`, `ticker`, `series`, `side`, `rung`, `market`, `player_name`, `team`, `tip_local`, `quote_logged_at`, `quote_before_tip`, `ask`, `bid`, `width`, `cal_p`, `model_p`, `is_prot`, `joined`, `event_id`, `player_id`, `status`, `conv_ratio`, `opp_block_idx`, `sog_prod_mean`, `sog_twin_mean`, `player_flags`, `conv_class` (`LO`, `MID`, `HI`, `NA`), `flag_applies`, `promoted`, `action`, `gate_decision_changed`, `leg_adjust_pp`, `max_stake_change_usd`, `result` (null until settlement).

### 11.3 How each consumer reads it

| Consumer | Join | Reads | Must not |
|---|---|---|---|
| Kalshi parlay builder | `kalshi_teams` + Kalshi team code + `player_key` (the tracker's `player` field through the same key function) | `status`, `flags`, `conv_class`, written beside each candidate leg in its own log | Add, drop, re-rung or re-size a leg while `promoted` is false. Protected Picks stays enabled and every YES player prop stays on its *PROT series. If a ceiling rung is at its exposure cap, switch to another player; `no_ceil90.k` is never a reason to move to a tighter rung |
| Dabble 16-leg builder | `slate_date` + `player_key`; SOG line = `rungs[k].k − 0.5` | `p_prod` and `p_blend` for the offered line, `advisory`, `status` | Change the slip. Slips stay at exactly 16 legs |
| Pre-bet audit | Leg row by `ticker`, or player row as above | One line per NHL skater leg: conversion class, production and blend claim, and data-quality flags. `MISSING_*`, `STALE_*` and `OK_STALE` are warnings about the feed, not about the bet | Pass or fail a ticket on this feed |
| Post-mortem | Player row by `event_id` + `player_id`; leg row by `ticker` | Fills `outcome_sog` and `result`; keeps running counts for the criteria in section 10 | Attribute a miss to conversion while the feature is unpromoted |

## 12. Run order (pseudocode)

```
A:  for each play-by-play file            -> stage_a_games.jsonl          (one row per game)
    box scores                            -> box_rows_all.jsonl           (official SOG; also marks games with no play-by-play)
    schedule + production forecast        -> targets_slate_<date>.jsonl   (one row per forecast skater)
B:  games + priors + box rows + targets   -> stage_b_asof.jsonl
      for date in ascending order:
          emit every target of that date from the current state
          then fold that date's games into the state
C:  stage B rows + production pmf rows    -> shadow_nhl01_<date>.jsonl
D:  shadow rows + tracker rows for the slate -> shadow_legs_nhl01_<date>.jsonl
```

Exact commands are in the README. Stage A over 600 files takes under a minute; stage B about a minute; C and D seconds.

## 13. Standing rules

- NHL only; no soccer, tennis, UFC or other sports appear anywhere in the feed.
- Every Kalshi parlay keeps Protected Picks enabled; *PROT stays mandatory on every YES player prop.
- Dabble slips are always exactly 16 legs.
- A ceiling rung at its exposure cap means a different player, not a tighter rung.
- The feed ranks by hit probability and calibration, not quote EV; it reads no price to form a feature.
- Stakes: this feed changes no stake. `max_stake_change_usd` is $0.00 on every row.

## 14. Limitations

- One season, and folds F1–F4 reuse the games CLA-068 and CLA-149 already scored. Dec 26 is the only slate no earlier brief saw, and it is one date.
- No market price exists for a 90%+ shots leg, so nothing here is tested against an ask.
- The Python port and its unit tests have not been run. Two places need care when they are: `jq` rounds half away from zero, and one fixture ceiling sits exactly on the 0.90 boundary, so the pmf must be summed left to right.
- 4,601 production rows come from forecast files stamped at or after puck drop (section 6).
- Production forecasts are missing for 6 of 13 dates in fold 4.
- Play-by-play for Dec 26 is missing, so today's rows for five teams are one game stale.
- The block-index cuts were not re-estimated for the corrected index.
- The negative-binomial size is fixed at 15 for every skater.
- Blocked-shot coordinates are the block location, so no shot-location split was attempted.

## 15. Files

All in `research/claude_architect/reports/CLA-239_scripts/`; details in its `README.md`.

| File | Rows | Content |
|---|---:|---|
| `stage_a_shot_events.jq`, `stage_b_asof_state.jq`, `stage_c_shadow.jq`, `stage_d_leg_flags.jq` | | The four stage programs |
| `nhl_shot_conversion.py`, `test_nhl_shot_conversion.py` | | Unexecuted Python port, validator and 25 unit tests |
| `tests/` | | Fixtures, `jq` goldens, `assertions_result.json` (46 of 46) |
| `stage_a_games.jsonl` | 600 | Game rows |
| `box_rows_all.jsonl` | 22,032 | Official box rows for 611 games (game 600 appears twice; stage B removes duplicates) |
| `prod_all.jsonl` | 17,505 | Production SOG pmfs, 52 slates |
| `targets_slate_2026-12-27.jsonl` | 323 | Slate targets |
| `stage_b_asof.jsonl` | 22,319 | As-of rows: 21,600 history, 396 Dec 26, 323 slate |
| `shadow_nhl01_2026-12-27.jsonl` | 323 | Today's player rows |
| `shadow_legs_nhl01_2026-12-27.jsonl`, `trk_pts_2026-12-27.jsonl` | 108 | Today's leg rows and their tracker source |
| `replay_compact.jsonl` | 21,996 | Every historical player-game through stage C, compacted, with outcome |
| `dabble_sog_replay.jsonl` | 148 | Dabble SOG legs joined to the replay |
| `res_V1…V3`, `res_P1…P6b`, `res_D1` | | Verification and scoring outputs cited above |
