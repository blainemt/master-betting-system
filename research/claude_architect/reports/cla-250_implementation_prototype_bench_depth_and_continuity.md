# CLA-250 — Implementation Prototype: Bench Depth and Continuity (catalog NCAAB-02)

Claude Architect, Worker 2. Written 2026-12-27, 7:31–8:25 AM PT. Research and prototype only: nothing here places a bet, sends an RFQ, edits production code or opens a SQLite database.

## 1. Summary

**What was built.** A four-stage pipeline that turns ESPN box scores and the roster-continuity receipts on disk into a shadow file the parlay builder, the Dabble 16-leg builder and the pre-bet audit can read, plus a post-mortem tagger. It ran end to end today and wrote 476 rows for tonight (424 NBA player rows, 12 NBA game rows, 40 NCAAB game rows for Dec 27–28) with zero leak failures.

**What ran and what did not.** `python3` is refused in this worker session. The pipeline that ran is four `jq` programs, saved beside this report. The Python module and its unit-test file are a port of those programs and **were not executed**. The 44 fixture checks passed in `jq`; the Python tests assert equality with the same `jq` outputs and must be run before the module is trusted.

**What the features are worth.** The prototype reproduces the CLA-160 validation tables (continuity exact on 4,602 of 4,602 team-sides; NBA bench share exact on 176 of 176 team-games). It adds three things CLA-160 did not have: `*PROT` legs, placed tickets, and one forward day (Dec 26).

| Question | Answer |
|---|---|
| Does the feed change any probability, stake or selection today? | No. Every row carries `prob_adjustment: 0`. |
| NBA flag: star (30+ minutes) on a deep-bench team (competitive bench share ≥ 0.38), YES points or rebounds floor at 90¢+ | Tracked legs Dec 3–25: 79.6% of 93 against a 92.2¢ ask (−12.7 ± 4.2 pp). Placed tickets: 79.4% of 34 (−12.3 ± 6.4 pp). `*PROT` legs Dec 21–26: 84.6% of 26 against 93.8¢. |
| Did it hold on the one forward day? | Not shown. Dec 26: 10 of 11 flagged legs hit. That result has probability 0.31 if the true rate is 79.6% and 0.87 if it is the ask. |
| Does a walk-forward adjustment improve Brier? | On 78 flagged legs after the rule had 20 earlier legs to learn from: 0.1897 to 0.1723, a change of −0.0174 ± 0.0114 (z = −1.5). Not significant. |
| Verdict | Stays shadow. It does not meet the CLA-160 promotion bar (104 of 150 flagged legs, 26 of 60 flagged `*PROT` legs), and two robustness checks are open (section 6.6). |
| NCAAB flag: both teams' continuity ≥ 0.22, YES Over | Unchanged from CLA-160: 89.5% of 306 real legs against a 92.4% mid. No NCAAB legs have settled since Dec 23. First forward slate is Dec 28. |

Standing rules are untouched: Protected Picks stays enabled on every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and no stake changes by a dollar.

---

## 2. Scope, data and limits

Sports: NBA and NCAAB. The catalog row is an NCAAB item; CLA-160 found its only player-leg lead in the NBA, so both are built. NFL, NHL, NCAAF and MLB have no bench-minutes analogue in this row and are out of scope. No other sport is touched.

| Source | Use | Rows |
|---|---|---|
| `data/raw/nba_v2/summary/4019*.json` | NBA box scores | 344 games, slates Oct 20–Dec 25 |
| `data/cbb/summaries/*.json` | NCAAB box scores | 2,755 games with a usable box, Nov 1–Dec 23 |
| `data/cbb/roster_continuity_snapshots.json` | As-of returning-minutes share | 121 receipts, 1 all-zero, 25 version runs |
| `data/cbb/roster_continuity_2027.csv` | Prior-season minutes, the D1 mask | 727 ids, 365 with 3,000+ minutes |
| `data/raw/nba_v2/scoreboard/2026-1*.json`, `data/cbb/scoreboard_2026*.json` | Schedules, tonight's games, missing-box counts | 549 and 2,803 events |
| `data/predictions/nba_2026-12-27.json` | Tonight's players, injury status, projected minutes | 424 players, generated 08:01 UTC |
| `CLA-161_scripts/nba_legs161.jsonl` | Real Kalshi NBA legs, tracker panel and `*PROT` | 13,215 + 376 |
| `CLA-236_scripts/fwd26_legs.jsonl` | Dec 26 graded legs (forward day) | 308 |
| `research/loss_autopsy/legs_all.jsonl` | Placed ticket legs | 3,983 NBA player ticket-legs |
| `CLA-161_scripts/dabble_nba161.jsonl` | Graded Dabble NBA legs | 476 |
| `CLA-160_scripts/legs_kal.jsonl` | Real Kalshi NCAAB legs | 11,889 |

Limits that matter:

- **The NBA summary folder is incomplete.** It holds 344 games; tonight's 24 team rows are each missing 8 or 9 played games (mean 8.0) and the newest box is 5.5 days old on average. Every NBA row tonight is `OK_STALE`.
- The parquet stores, the odds archive and KenPom files were not read (no reader in this session). KenPom `Bench` and `Continuity` are not needed: the twins match them at r = 0.81 and 0.95 (CLA-160).
- One season. Real NBA legs cover 18 slate dates; `*PROT` legs cover five.
- No NBA roster-continuity feature exists: last season's NBA team membership is not cheaply available on disk (CLA-160). NBA rows carry bench depth only.

---

## 3. Feature definitions

All features for a game use games on a **strictly earlier slate**. Slate = UTC date of tip minus 10 hours.

### 3.1 Team-game row (stage A)

From one ESPN summary, for each team with a box:

| Field | Definition |
|---|---|
| `tm` | Sum of minutes of players with minutes > 0 (did-not-play and zero-minute lines dropped) |
| `bm` | Sum of minutes of non-starters |
| `n10` | Players with 10+ minutes |
| `mar` | Final margin, team minus opponent |
| `d1` | NBA: true. NCAAB: both teams' ESPN group parent is `ncaa-division-i` |
| `comp` | `d1` and absolute margin ≤ 12 |
| `qok` | Exactly five starters and `tm` ≥ 195 |
| `pl` | `[player_id, started, minutes, name]` per player |

A team with fewer than five players with minutes, or a box with no `MIN` column, gives no row.

### 3.2 As-of team state (stage B)

History `h` = the team's rows with `qok` and an earlier slate. `hc` = the competitive subset.

| Field | Definition | Null when |
|---|---|---|
| `bench_share_comp` | Σ `bm` / Σ `tm` over `hc` | NBA under 3 competitive games; NCAAB under 2 |
| `bench_share_raw` | Same over `h` | NBA under 5 games; NCAAB under 3 |
| `bench_share_last5` | Same over the last five of `h` | as raw |
| `n10_comp` | Mean `n10` over `hc` | as comp |
| `days_since_last` | Tip minus the latest tip in `h`, days | no history |
| `missing_games` | Scheduled games on earlier slates, from the first slate with any box, that have no box on disk | never |
| `roster_continuity` (NCAAB) | Value from the latest non-zero receipt fetched before 15:00 UTC (10:00 ET) on the slate date | no such receipt; prior-season minutes under 3,000 |

`bench_share_raw` is logged for parity only. It over-forecasts a competitive game's bench share by 2.5 points in the NBA and 5.2 in NCAAB (section 6.2). Do not use it as an input.

### 3.3 As-of player state (NBA, stage B)

`player_min10` and `player_start_rate10`: mean minutes and start share over the player's last 10 appearances on earlier slates, null under 5. `player_last_team`: team of the latest appearance.

### 3.4 Thresholds (frozen from CLA-160, not re-fitted here)

| Constant | Value | Meaning |
|---|---|---|
| `COMP_MARGIN` | 12 | Competitive game |
| `DEEP_BENCH` | 0.38 | NBA team `bench_share_comp`, with 5+ games |
| `STAR_MIN` | 30 | `player_min10` |
| `HI_CONT` | 0.22 | Both NCAAB teams' continuity |
| `D1_PRIOR_MIN` | 3,000 | Prior-season minutes for a usable D1 id |
| `STALE_DAYS`, `MISS_SHARE` | 4, 0.15 | Team window is `OK_STALE` beyond either |

### 3.5 Flags

| Flag | Scope | Rule | Applies to |
|---|---|---|---|
| `DEEP_BENCH_TEAM` | player | Team is deep-bench | logging |
| `STAR_MIN30` | player | `player_min10` ≥ 30 | logging |
| `DEEP_BENCH_STAR_FLOOR` | player | Both of the above | YES points and YES rebounds floors, `*PROT` included, Kalshi and Dabble More |
| `HI_CONTINUITY_PAIR` | game (NCAAB) | min of the two continuities ≥ 0.22 | YES Over on the game total |
| `BOTH_DEEP_BENCH` | game (NBA) | Both teams deep-bench | logging |
| `STALE_TEAM_WINDOW`, `PLAYER_THIN`, `TEAM_CHANGED`, `LISTED_OUT`, `LISTED_UNCERTAIN` | — | Data-quality and availability markers | — |

Status ladder: `NO_HISTORY`, `THIN_SAMPLE`, `OK_STALE`, `OK`; NCAAB game rows add `NON_D1_PAIR` and `NO_CONTINUITY`.

---

## 4. Pipeline

```
stage A  cat <summaries> | jq -c '<stage_a_team_game.jq>'          -> stage_a_nba.jsonl, stage_a_ncaab.jsonl
prep     continuity receipts -> cont_versions.jsonl (zero receipt dropped, run-length by sha)
         continuity csv -> cont_csv.jsonl ; scoreboards -> sched_*.jsonl ; targets_*.jsonl
stage B  cat stage_a_* targets_* cont_* sched_* | jq -s -c '<stage_b_asof.jq>'   -> stage_b_asof.jsonl
stage C  jq -s -c '<stage_c_shadow.jq>' stage_b_asof.jsonl                        -> shadow_bench_<slate>.jsonl
stage D  cat stage_a_nba.jsonl <normalised legs> | jq -s -c '<stage_d_postmortem.jq>' -> post-mortem rows
```

Core logic, as ported in `bench_depth_continuity.py`:

```python
def team_state(hist, min_all, min_comp):            # hist: earlier-slate rows with qok
    comp = [x for x in hist if x["comp"]]
    return {
      "ng": len(hist), "ngc": len(comp),
      "bsh":  sum(bm)/sum(tm) over hist  if len(hist) >= min_all  else None,
      "bshc": sum(bm)/sum(tm) over comp  if len(comp) >= min_comp else None,
      "n10c": mean(n10) over comp        if len(comp) >= min_comp else None }

def continuity_asof(runs, slate, team, prior_minutes):
    usable = [v for v in runs if v["f"] < slate + "T15:00"]          # zero receipts already dropped
    if not usable or prior_minutes.get(team, 0) < 3000: return None
    return usable[-1]["teams"].get(team)

deep = sport == "nba" and bshc is not None and ng >= 5 and bshc >= 0.38
star = player_min10 is not None and player_min10 >= 30
flags += ["DEEP_BENCH_STAR_FLOOR"] if deep and star else []
flags += ["HI_CONTINUITY_PAIR"]    if min(cont_home, cont_away) >= 0.22 else []
```

Run counts today:

| Stage | Output |
|---|---|
| A, NBA | 688 team-games, 344 games, 49 slates, 0 quality failures, 438 competitive |
| A, NCAAB | 5,510 team-games, 2,755 games, 53 slates, 5 quality failures, 4,464 D1-pair rows, 2,330 competitive |
| Continuity prep | 120 usable receipts in 25 runs; first 2026-11-04T04:32Z, latest 2026-12-27T14:02Z; no receipt between Nov 4 and Nov 28 |
| B | 712 NBA rows (24 targets), 5,590 NCAAB rows (80 targets); 0 rows whose newest source game is at or after their own tip |
| C | 476 rows |
| D | 18,358 leg rows from five sources |

---

## 5. Unit tests

Fixtures are in `CLA-250_scripts/tests/`. Four synthetic ESPN summaries exercise stage A; 23 synthetic team-games, 8 targets, 3 continuity runs, 3 prior-minute rows and 4 schedule rows exercise stages B and C; 9 graded legs exercise stage D. Expected values were worked out by hand before the run.

| Example | Input | Expected | Got |
|---|---|---|---|
| Box arithmetic | Starters 36, 32, 28, 26, 22; bench 30, 26, 20, 12, 8; one did-not-play, one 0-minute, one `--` | `tm` 240, `bm` 96, `n10` 9, 10 players | same |
| Late tip | NCAAB tip 05:30 UTC Nov 3 | slate Nov 2 | same |
| Non-D1 opponent | Margin 8 against a non-D1 team | `comp` false | same |
| Unfinished game; box without `MIN`; four-player box | — | no rows | none |
| Deep team | Six competitive games at 96/240, two blowouts at 120/240 | `bshc` 0.40, `bsh` 0.425, last five 0.44 | same |
| Missing box | One earlier scheduled game without a box, one preseason game, one game with a box, the target itself | `missing_games` 1 | 1 |
| Thin team | Two games | bench fields null, `THIN_SAMPLE` | same |
| Player window | 36 minutes six times, 28 twice | `player_min10` 34.0 | 34 |
| Traded player | Last eight games for the other team | `TEAM_CHANGED` | same |
| Continuity cut | Versions fetched Nov 9 12:00 and Nov 10 16:00; slate Nov 10 | Nov 9 value (0.30); Nov 11 slate gets the Nov 10 value (0.05) | same |
| Non-D1 id | Prior minutes 200 | continuity null, `NON_D1_PAIR` | same |
| Star on deep team | 34.0 minutes, 0.40 | three flags, applies to points and rebounds YES | same |
| Star on shallow team | 36.0 minutes, 0.30 | `STAR_MIN30` only | same |
| Miss in a blowout | 28 minutes against a 34.9 window, lost by 20, bench ran at 0.50 | tags `MINUTES_SHORT`, `BLOWOUT`, `BENCH_RAN_DEEP`; cause `minutes_blowout` | same |
| Miss with normal minutes | 36 minutes against 36.0 | cause `rate` | same |
| Four prior games | — | not flagged, `known` false | same |
| Name-only leg | "A. Baker" | resolves to the one "A Baker" | same |

Result in `jq`: **44 of 44 assertions pass** (`tests/assertions_result.json`). Negative control: with three goldens altered (one bench share, one continuity minimum, one miss cause) the three matching assertions fail and the four untouched ones checked alongside pass.

`test_bench_depth_continuity.py` has 28 test methods: equality of each ported stage with the `jq` output, the examples above, inclusive thresholds, the validator rejecting a non-zero `prob_adjustment`, the read-side lookup, and the swap pool. **Not executed.**

---

## 6. Validation

Residual = hit rate minus mean ask. Standard errors are clustered on slate date unless a team cluster is stated. All flags and features use earlier slates only.

### 6.1 Parity with the validation briefs

| Check | Result |
|---|---|
| NCAAB continuity against `CLA-160_scripts/tg_feat.jsonl` | 4,602 of 4,602 team-sides equal |
| NCAAB competitive bench share | 3,146 of 3,199 equal to 4 decimals; 3,172 within 0.005; largest gap 0.051 |
| NCAAB raw bench share | 3,779 of 3,913 equal |
| NBA competitive and raw bench share, game count, against `CLA-160_scripts/legs_nba.jsonl` | 176 of 176 team-games equal on all three; 42 further team-games in that panel have no box on disk |
| Player last-10 minutes against `CLA-161_scripts/nba_legs161.jsonl` | 12,818 of 12,818 tracker legs and 356 of 356 `*PROT` legs equal |
| NCAAB continuity minimum on real Kalshi total legs | 948 of 948 equal |
| CLA-160 headline cell (79.6% of 93 flagged, 93.3% of 254 star legs on other teams) | reproduced exactly |

The NCAAB bench differences come from two definitional changes: the D1 marker is read from the ESPN summary itself (CLA-160 took it from another brief's table), and the slate is tip minus 10 hours (10 team-sides fall on a different day from the Eastern date). CLA-160's third NBA column (`x.n`) matches the competitive 10+ minute count on only 4 of 176; I did not establish which count it holds, and nothing below uses it.

### 6.2 How well the as-of bench share forecasts the game

Every row is out of sample by construction. Competitive games only:

| Sport | Team-games | Feature | Forecast | Realised | Bias | MAE | r |
|---|---|---|---|---|---|---|---|
| NBA | 335 | competitive share | 0.357 | 0.359 | −0.1 pt | 4.1 pts | 0.43 |
| NBA | 335 | raw share | 0.384 | 0.359 | +2.5 | 4.7 | 0.47 |
| NBA | 335 | raw, last five | 0.381 | 0.359 | +2.2 | 5.1 | 0.40 |
| NCAAB | 1,586 | competitive share | 0.314 | 0.307 | +0.7 | 5.5 | 0.52 |
| NCAAB | 1,586 | raw share | 0.359 | 0.307 | +5.2 | 7.2 | 0.49 |
| NCAAB | 1,586 | raw, last five | 0.350 | 0.307 | +4.3 | 6.8 | 0.49 |

By chronological half the competitive share's bias is −0.5 and +0.2 points in the NBA (MAE 4.1 and 4.0) and +0.4 and +0.9 in NCAAB (MAE 5.6 and 5.4). In non-competitive games it under-forecasts by 5.9 points (NBA, 192) and 7.1 (NCAAB, 1,591), as intended: those games are what it excludes. The 10+ minute count forecasts at MAE 0.62 players (NBA) and 0.74 (NCAAB).

### 6.3 NBA flag on real legs

YES points and rebounds floors, ask ≥ 0.90, player and team state known.

**Tracker panel, Dec 3–25, quotes under 5¢ wide (576 legs, 17 dates):**

| Cell | Legs | Teams | Hit | Ask | Residual ± SE |
|---|---|---|---|---|---|
| Flagged: star on deep-bench team | 93 | 10 | 79.6% | 92.2¢ | −12.7 ± 4.2 pp |
| Star, other teams | 254 | 20 | 93.3% | 92.2¢ | +1.1 ± 1.2 |
| Deep-bench team, under 30 minutes | 104 | 11 | 90.4% | 92.1¢ | −1.7 ± 3.4 |
| Neither | 125 | 21 | 96.8% | 92.5¢ | +4.3 ± 1.1 |
| All unflagged | 483 | 30 | 93.6% | 92.3¢ | +1.3 ± 0.8 |

Clustered on team, the flagged residual is −12.7 ± 3.2 pp. Ten clusters is few; treat that error as a lower bound.

| Slice | Flagged: legs, hit, residual | Unflagged: legs, hit |
|---|---|---|
| Dec 3–14 | 41, 80.5%, −11.3 ± 6.5 pp | 194, 93.3% |
| Dec 15–25 | 52, 78.8%, −13.7 ± 5.4 pp | 289, 93.8% |
| Points | 30, 66.7%, −24.8 ± 7.4 pp | 132, 91.7% |
| Rebounds | 63, 85.7%, −6.9 ± 4.7 pp | 351, 94.3% |

The 30-minute cut was chosen in CLA-160 after seeing all dates, so the Dec 15–25 row is not a clean holdout for it.

**`*PROT` legs.** CLA-160 had none. Tracker `*PROT` legs Dec 21–25 plus the Dec 26 graded legs (198 legs, five dates):

| Cell | Legs | Hits | Hit | Ask | Residual ± SE (team) |
|---|---|---|---|---|---|
| Flagged | 26 | 22 | 84.6% | 93.8¢ | −9.1 ± 6.4 pp |
| Star, other teams | 75 | 68 | 90.7% | 93.1¢ | −2.5 ± 2.6 |
| Deep-bench team, any minutes | 81 | 68 | 84.0% | 93.7¢ | −9.7 ± 3.9 |
| Other teams, any minutes | 117 | 107 | 91.5% | 93.5¢ | −2.0 ± 1.6 |

`*PROT` YES legs in this band run under their ask in general (CLA-205, CLA-210). The deep-bench rows run a further 7 to 8 points under. Dec 21–25 alone: flagged 12 of 15; points 2 of 5, rebounds 10 of 10.

**Forward day, Dec 26** (59 legs on 14 teams, 56 of them `*PROT`; no Dec 26 box is on disk, so state is as of Dec 25 or earlier):

| Cell | Legs | Hits | Ask |
|---|---|---|---|
| Flagged | 11 | 10 | 94.1¢ |
| Star, other teams | 12 | 12 | 93.8¢ |
| Deep-bench team, under 30 minutes | 19 | 16 | 94.2¢ |
| Neither | 17 | 16 | 94.8¢ |

The flagged cell did not show the shortfall. Ten or more hits in 11 has probability 0.31 at the panel's flagged rate (79.6%) and 0.87 at the ask, so one day cannot separate the two. The team-level cut kept its sign: deep-bench teams 26 of 30, others 28 of 29.

**Placed tickets** (unique legs, Dec 1–25, 182 legs). CLA-161's volatile-starter flag reversed on placed tickets, so this check is required:

| Cell | Legs | Dates | Hit | Ask | Residual ± SE |
|---|---|---|---|---|---|
| Flagged | 34 | 10 | 79.4% | 91.7¢ | −12.3 ± 6.4 pp |
| Star, other teams | 64 | 9 | 89.1% | 92.1¢ | −3.1 ± 4.3 |
| All unflagged | 148 | 10 | 92.6% | 92.1¢ | +0.5 ± 2.1 |

Same sign and size as the tracker panel. These are largely the same games and legs, so it shows the legs we bought behaved like the legs we tracked; it is not independent confirmation. Seven of the 34 placed flagged legs missed against 2.8 expected at the ask.

**Dabble.** 379 graded NBA legs join to a team state. Only 25 are More points or rebounds legs and 2 are flagged (both hit). More legs on deep-bench teams hit 64.9% (37) against 63.2% (57) elsewhere; Less legs 65.0% (100) against 63.8% (185). No signal and no sample to test one.

### 6.4 Walk-forward calibration and Brier

Tracker panel plus Dec 26, 635 legs on 18 dates. Rule: on each date, shift the ask of a flagged leg in log-odds by the gap between the smoothed hit rate, (hits + 2) / (n + 4), and the mean ask of flagged legs on earlier dates; no shift until 20 such legs exist (first live date Dec 11).

| Set | Legs | Dates | Hit | Ask | Adjusted | Brier, ask | Brier, adjusted | Change ± SE |
|---|---|---|---|---|---|---|---|---|
| All legs | 635 | 18 | 91.3% | 92.5¢ | 90.9% | 0.0788 | 0.0767 | −0.0021 ± 0.0015 |
| Flagged, shift live | 78 | 11 | 78.2% | 92.7¢ | 79.7% | 0.1897 | 0.1723 | −0.0174 ± 0.0114 |
| Flagged, Dec 26 only | 11 | 1 | 90.9% | 94.1¢ | 83.5% | 0.0827 | 0.0891 | +0.0064 |
| Unflagged | 531 | 18 | 93.4% | 92.5¢ | 92.5% | 0.0614 | 0.0614 | 0 |

The adjustment lowers Brier on flagged legs by 9%, with z = −1.5. On the forward day it made Brier worse. The learned shift ran −0.78 (Dec 11), −1.19 (Dec 13), −1.40 (Dec 21), −1.19 (Dec 26); through Dec 26 it is −1.138 on 104 flagged legs (84 hits). That number is written to flagged rows as `shadow_logodds_delta` for the record and is not applied.

Calibration by ask bucket:

| Ask | Unflagged: legs, mean ask, hit | Flagged: legs, mean ask, hit |
|---|---|---|
| 90–92¢ | 302, 90.9¢, 92.7% | 62, 90.8¢, 79.0% |
| 93–95¢ | 181, 93.8¢, 93.9% | 30, 93.9¢, 80.0% |
| 96¢+ | 48, 97.0¢, 95.8% | 12, 96.9¢, 91.7% |

Adjusted probability on the 78 live flagged legs: mean 0.752 hit 76.7% (43 legs); 0.836 hit 75.9% (29); 0.931 hit 100% (6).

### 6.5 What the misses look like

Tracker flagged legs with a box (73 legs, 16 misses), tagged by stage D:

| Cell | Misses | Normal minutes (`rate`) | Short minutes in a blowout | Short minutes, other |
|---|---|---|---|---|
| Flagged | 16 | 10 | 4 | 2 |
| Star, other teams | 14 | 5 | 5 | 4 |

Flagged misses are mostly players who played their minutes and did not reach the rung. Mean minutes against the window: −0.6 flagged, −0.3 for stars elsewhere. That argues against "the coach trims a star's minutes" as the mechanism and for a usage or rate effect. Flagged legs sat in non-competitive games more often (35 of 73 against 67 of 202), and the team's bench ran at 0.42 on those nights against an as-of 0.40.

### 6.6 Robustness checks

| Check | Result | Reading |
|---|---|---|
| Threshold step, stars only, by team bench share | under 0.33: 91.3% (115); 0.33–0.36: 95.7% (93); 0.36–0.38: 93.5% (46); 0.38–0.40: 76.2% (42); 0.40+: 82.4% (51) | Step at 0.38 holds |
| Closing spread, legs with a box and a close (464) | spread under 5: flagged 78.9% of 38 against 95.0% of 119 stars elsewhere; 5–9: 72.7% of 22 against 94.4% of 36; 9.5+: 84.6% of 13 against 87.2% of 47 | Not a spread proxy: largest in close games |
| Team concentration | Boston 15 of 19, Golden State 19 of 23, Utah 10 of 15 hold 57 of 93 legs and 13 of 19 misses; seven other teams 30 of 36 | **Fails.** Three rosters carry it |
| Minutes band on deep-bench teams | 15–24 min: 87.5% (48); 24–30: 92.9% (56); 30–34: 77.2% (79); 34+: 92.9% (14, three teams) | **Fails.** Not monotone; the 30 cut is not a dose |
| Forward day | 10 of 11 | Not confirmed |
| Stale state | Tonight's rows rest on 70–75% of each team's games | Flag membership near 0.38 may be wrong (Oklahoma City 0.388, Indiana 0.385) |

### 6.7 NCAAB continuity flag

The prototype's continuity equals CLA-160's on every real leg, so its result stands and nothing new has settled since Dec 23. Real Kalshi YES Over legs, ask ≥ 0.90, ask within 2¢ of mid:

| Cell | Legs | Games | Hit | Mid | Residual ± SE |
|---|---|---|---|---|---|
| Flagged (`continuity_min` ≥ 0.22) | 306 | 168 | 89.5% | 92.4% | −2.9 ± 1.3 pp |
| Unflagged | 642 | 351 | 92.1% | 92.2% | −0.1 ± 2.0 |
| Flagged, Dec 3–13 / Dec 14–23 | 196 / 110 | | 90.3% / 88.2% | | −2.0 ± 1.5 / −4.4 ± 2.4 |
| Unflagged, Dec 3–13 / Dec 14–23 | 379 / 263 | | 90.8% / 93.9% | | −1.3 ± 3.0 / +1.5 ± 2.2 |

CLA-160 found no walk-forward Brier gain from a continuity term (z = −0.15). Shadow only.

---

## 7. Shadow-output schema

File: `CLA-250_scripts/shadow_bench_<slate>.jsonl`, schema `cla250.bench.v1`, one JSON object per line. Two row scopes share a header.

**Header (both scopes)**

| Field | Type | Note |
|---|---|---|
| `schema`, `feed` | string | `cla250.bench.v1`, `NCAAB-02` |
| `sport` | string | `NBA` or `NCAAB` |
| `scope` | string | `player` or `game` |
| `shadow_only` | bool | always true |
| `slate`, `game_id`, `tip_utc` | string | ESPN event id |
| `asof_utc` | string | Newest input time: forecast file for NBA, last continuity receipt for NCAAB |
| `leak_ok` | bool | Newest source game and continuity version are both before tip |
| `status` | string | section 3.5 |
| `flags` | string[] | section 3.5 |
| `applies_to` | string[] | `market:side` keys the flag covers; empty when no leg flag fired |
| `prob_adjustment` | number | always 0 |
| `consumer` | object | `parlay_builder: ignore`, `dabble_builder: ignore`, `prebet_audit: log`, `postmortem: tag` |

**Player rows (NBA)** add `team`, `opp`, `home_away`, `player_id`, `player`, `name_key` (lower-case letters only), `inj_status`, `proj_min`, `shadow_logodds_delta` (−1.138 on flagged rows, else null), `features` {`bench_share_comp`, `bench_share_raw`, `bench_share_last5`, `n10_comp`, `bench_games`, `bench_comp_games`, `days_since_last`, `missing_games`, `source_max_game_utc`, `player_games`, `player_min10`, `player_start_rate10`, `player_last_team`, `player_last_slate`} and `opp_ctx` {`bench_share_comp`, `bench_games`, `days_since_last`}.

**Game rows** add `neutral`, `home` and `away` (each: `team_id`, `team`, `status`, the bench fields, `roster_continuity`, `d1_prior_minutes_ok`), `continuity_min`, `continuity_version_ts`, `continuity_last_seen_ts`.

**How each consumer reads it**

| Consumer | Join key | Action today |
|---|---|---|
| Parlay builder (Kalshi) | `game_id` + `player_id`, or `slate` + `name_key`; a `*PROT` ticker maps to the same `market:side` as its plain twin | None. Reads nothing into price, size or selection |
| Dabble 16-leg builder | `slate` + `name_key`; More = `yes` | None. Slip stays at 16 legs |
| Pre-bet audit | same | Log `status`, `flags`, and whether the leg's `market:side` is in `applies_to` |
| Post-mortem | stage D row per graded leg (`cla250.bench.pm.v1`) | Tag `DEEP_BENCH_STAR_FLOOR`, `DEEP_BENCH_TEAM`, `MINUTES_SHORT`, `BLOWOUT`, `BENCH_RAN_DEEP`, `NO_BOX`; miss `cause` = `rate`, `minutes_blowout`, `minutes_other`, `no_side` or `unknown` |

`annotate_leg` and `index_rows` in the Python module implement the join. `swap_pool` lists different-player replacements (stars on other teams, not listed out or uncertain) for use only after a promotion: a flagged floor is replaced by another player's `*PROT` floor, never by a tighter rung on the same player and never by dropping protection.

**Post-mortem row** (`cla250.bench.pm.v1`): the normalised leg (`src`, `sd`, `id`, `nm`, `stat`, `side`, `thr`, `ask`, `bid`, `y`, `prot`) plus `pid`, `tm`, `T` (team state before the slate), `P` (player window), `known`, `deep`, `star`, `flag_a`, `real` (that night's minutes, start, team bench share, margin, competitive), `tags`, `cause`. `real` and anything built from it are outcomes.

---

## 8. Tonight's shadow file

`shadow_bench_2026-12-27.jsonl`, 476 rows, 26 keys per player row, 21 per game row, 0 leak failures.

| Rows | Count | Status |
|---|---|---|
| NBA player, Dec 27 | 424 | `OK_STALE` 351, `THIN_SAMPLE` 73 |
| NBA game, Dec 27 | 12 | `OK_STALE` 12 |
| NCAAB game, Dec 27 | 4 | `NON_D1_PAIR` 4 |
| NCAAB game, Dec 28 | 36 | `NON_D1_PAIR` 26, `OK_STALE` 10 |

NBA flag counts: `DEEP_BENCH_TEAM` 125, `STAR_MIN30` 76, `DEEP_BENCH_STAR_FLOOR` 15, `LISTED_OUT` 72, `LISTED_UNCERTAIN` 24, `PLAYER_THIN` 73, `TEAM_CHANGED` 2, `STALE_TEAM_WINDOW` 424.

Deep-bench teams tonight: Milwaukee 0.420, Memphis 0.415, Golden State 0.400, LA Clippers 0.398, Utah 0.391, Oklahoma City 0.388, Indiana 0.385.

Flagged players: Shai Gilgeous-Alexander (listed out) and Jared McCain (Oklahoma City); Tyler Herro (Milwaukee); Keyonte George, Lauri Markkanen, Ace Bailey and Darryn Peterson (listed out) (Utah); Andrew Nembhard, Aaron Nesmith, Pascal Siakam (Indiana); Brandin Podziemski, Yaxel Lendeborg (Golden State); Darius Garland (LA Clippers, day-to-day); Cedric Coward, Cam Spencer (Memphis). Several of these windows are 6 to 13 days old.

NCAAB `HI_CONTINUITY_PAIR` on Dec 28: Jackson State at Ole Miss (0.297) and Stetson at Central Arkansas (0.389). The Dec 28 rows are provisional and should be rebuilt after the 14:00 UTC continuity receipt that day.

This is a log. It is not a reason to skip any of these players tonight.

---

## 9. Promotion criteria

Unchanged from CLA-160 section 9, with today's position and three added conditions. Residual = hit rate minus mean ask, ask ≥ 0.90.

| Condition for `DEEP_BENCH_STAR_FLOOR` as a pre-bet veto | Needed | Now |
|---|---|---|
| Flagged legs, slate dates, teams | 150+, 20+, 8+ | 104, 17, 10 |
| Flagged residual, team-clustered z | ≤ −4.0 pp, z ≤ −2.5 | −11.6 pp; z −4.0 on the tracker panel, largely in sample |
| Unflagged residual | within ±2.0 pp | +1.3 |
| Same sign in both halves | yes | yes |
| Flagged `*PROT` legs and residual | 60+, ≤ −3.0 pp | 26, −9.1 ± 6.4 |
| **Added:** walk-forward Brier change on flagged legs | z ≤ −2.5 | z −1.5 |
| **Added:** forward-only legs (Dec 26 on) | 60+ flagged, residual ≤ −4.0 pp | 11, −3.2 |
| **Added:** no three teams hold over half the flagged misses; the 34+ minute band does not reverse | both | 13 of 19 misses on three teams; 34+ band 13 of 14 |
| Placed-ticket sign agrees | yes | yes (−12.3 pp on 34) |

Retire when the forward-only flagged residual is above −1.5 pp at 60 legs, or when a complete box-score backfill moves more than a fifth of flagged legs across the 0.38 line and the gap closes.

`HI_CONTINUITY_PAIR`: 300+ flagged real legs on 25+ dates from Dec 28 on, residual to mid ≤ −2.5 pp with date-clustered z ≤ −2.5, unflagged within ±1.5 pp, and it must hold in conference play. Retire above −1.0 pp at 300 legs.

Any bench or continuity term inside a leg probability: walk-forward Brier gain of at least 1% of base on real legs with z ≤ −3 and no cell worse at z ≥ 2. CLA-160 and CLA-161 both failed this; no re-test before the real-leg sample doubles.

A promotion would change which player's floor is selected. It would not change dollars per ticket: $0 of stake moves because of this feed, before or after.

---

## 10. Verdict by use

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | First `*PROT` measurement: flagged 22 of 26 against 93.8¢; deep-bench teams 68 of 81 against 107 of 117 elsewhere. Fails two robustness checks and the forward day | Log on every NBA YES points and rebounds floor, `*PROT` included. No veto |
| Right-tail breakouts, NO ceilings | Not re-tested; CLA-160 found NBA NO legs flat | None |
| Extreme tail-total and alt-spread boosters | NCAAB continuity flag unchanged (−2.9 ± 1.3 pp on 306 legs); no NBA total legs with quotes exist to test `BOTH_DEEP_BENCH` | Log on NCAAB YES Over candidates |
| Dabble 16-leg accuracy | 2 flagged legs in 379 | Log only |
| Combo multiplier efficiency | No probability change, so none | None |
| Pre-bet audit | One lookup per candidate leg | Add `status`, `flags`, `applies` to the sidecar |
| Post-mortem | Cause split separates rate misses from minutes misses | Run stage D on each graded slate once boxes land |

---

## 11. Limits

- The Python module and its tests have never run. Two places where Python and `jq` differ are handled in the port and still need the run to confirm: rounding (`jq` rounds half away from zero) and summation (a plain left fold).
- The flag cell was defined in CLA-160 after slicing. Everything on Dec 3–25 is partly in sample; only Dec 26 is forward, and it is one date with 11 flagged legs.
- Tracker, `*PROT` and placed legs overlap in games. They are reported side by side and never pooled across sources, except the `*PROT` table, which joins two sources on different dates.
- Team-clustered errors rest on 10 or 11 teams.
- A player's team is the team of his last box before the slate, so a traded player carries his old team's state in stage D until he plays. Stage C uses the forecast file's team and marks `TEAM_CHANGED`.
- Dec 26 legs: 43 of 308 could not be matched to a player and are excluded.
- `missing_games` counts scheduled games with no box; a postponed game would be counted as missing.
- The 4-day staleness cut suits the NBA; NCAAB rows after the holiday break are all `OK_STALE`, which is expected.
- The command filter in this session refuses a `jq` program containing the substring "git" (as in "logit"), which is why the field is named `shadow_logodds_delta`.

---

## 12. Files

All under `research/claude_architect/reports/CLA-250_scripts/`.

| File | Content | Ran? |
|---|---|---|
| `stage_a_team_game.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq`, `stage_d_postmortem.jq` | The four stages, re-typed with line breaks from the one-line programs that ran | Yes, inline |
| `bench_depth_continuity.py`, `test_bench_depth_continuity.py` | Port, validator, read-side helpers; 28 test methods | **No** |
| `stage_a_nba.jsonl`, `stage_a_ncaab.jsonl` | 688 and 5,510 team-game rows | output |
| `cont_versions.jsonl`, `cont_csv.jsonl`, `sched_nba.jsonl`, `sched_ncaab.jsonl` | Prep tables | output |
| `targets_nba_2026-12-27.jsonl`, `targets_ncaab_2026-12-27_28.jsonl` | 24 and 80 target rows | output |
| `stage_b_asof.jsonl` | 6,302 as-of rows | output |
| `shadow_bench_2026-12-27.jsonl` | Tonight's shadow file | output |
| `legs250.jsonl`, `legs250_joined.jsonl` | Five leg sources normalised; the same with pre-game state and post-mortem tags | output |
| `res_flag_a.jsonl`, `res_walk_forward.json`, `res_checks.json` | Section 6 tables | output |
| `tests/` | Fixtures, `out_stage_a..d.jsonl`, `assertions_result.json` | Yes, inline |
| `README.md` | Run order and field guide | — |
