# CLA-930 — Walk-forward validation, pass 4: charted transition and half-court possession types

Claude Architect, Worker 3. Written December 30, 2026, 5:38 to about 6:20 AM PT. Catalog row NCAAB-06, tested where the player legs are (NBA). Research and shadow spec only: no bets, no RFQs, no production edits, no SQLite file opened, no commit, no push. No result for a game on December 27, 2026 or later was opened. Dollar impact: $0 staked, $0 changed.

Labels: [M] measured in this run, [C] computed from measured values, [V] read from an earlier report.

## 0. Read this first

**Verdict: reject, for the fourth time, and this pass removes the one lead the family still had.** Possession-type features do not improve hit rate or calibration on 90%+ legs, protected-style floors, NO ceilings, tail totals or 16-leg slips. Nothing qualifies for promotion. Do not build a charted-data scraper.

**What is new in this pass.** Earlier passes had one NBA season to date (344 games) and one NCAAB season to date. This pass adds a full, untouched NBA season:

| New in pass 4 | Size |
|---|---|
| Possession-type classifier run on 2025-26 NBA play-by-play | 1,231 games, 2,462 team-games, about 247,000 possessions [M] |
| Season-forward leg test (fit on 2025-26, apply to 2026-27) plus five monthly expanding folds | 88,131 synthetic points legs, 87,279 with features; 160 test dates [M] |
| The CLA-349 veto lead "S1" tested out of sample | 1,475 flagged floor legs in its price band, against 53 when it was found [M] |
| Prior-season coefficients applied unchanged to real Kalshi legs against the mid | 8,646 tight-quote legs, 106 games, Dec 3–25, 2026 [M] |
| Opponent-defence and pace controls on the strongest cell | 3-regressor fits with date-clustered errors [M] |
| A data fault that affects any cross-season use of this family | The two seasons' play-by-play files time-stamp rebounds differently [M]; sibling brief CLA-929 found the same fault independently the same morning [V] |

**What was not run, and why.**

| Not run | Reason |
|---|---|
| True charted data (Synergy, CBB Analytics, Barttorvik) | Still not on disk [V, CLA-164]. Web access is withheld in this runner |
| NCAAB beyond CLA-164 | CLA-164 used every game through Dec 23. Games from Dec 27 are sealed. There is no new unsealed NCAAB sample worth a test |
| 2025-26 legs against a market price | The 2025-26 play-by-play file carries no odds. Those legs are scored against a walk-forward model, not a book |
| Rebound, assist and threes floors in 2025-26 | The 2025-26 file has no box score; only points were rebuilt (they match the final score in 99.3% of team-games [M]) |
| Minutes mechanism from CLA-443 | No minutes in the 2025-26 file |
| NFL, NHL, NCAAF, MLB | The construct does not exist there. CLA-535 tested the nearest analogues and found nothing [V] |
| Python, DuckDB | Refused in this runner. Every number is from inline `jq`. The Python file in §13 was written and not executed |

## 1. Bottom line

1. **The S1 veto lead does not reproduce. Its sign is reversed.** CLA-349 found that Protected YES floors under 96c on "transition-dependent" scorers hit 37 of 53 (69.8%) against 85.4% for others, a 15.9-point gap. On 1,475 flagged points floors in the same price band across two seasons, flagged legs hit 92.4% against a predicted 91.0%; unflagged legs hit 90.9% against 90.9%. The contrast is +1.4 points ± 0.8 [M]. A harm larger than 0.2 points is outside two standard errors [C]. On real tracked Kalshi points floors in that band, flagged legs hit 37 of 40 against an 88.8c mid [M].
2. **The player feature does not survive walk-forward.** Fitted on earlier folds and applied to the next, the transition-share offset changed Brier by between −0.35 and +0.42 (×10⁻⁴) on floors and between −0.10 and +1.49 on NO ceilings. The promotion bar is −5. The fitted coefficient changed sign across folds in both families [M].
3. **On 90%+ floors there is a small positive in-sample slope, and it is too small to matter even if real.** Transition-dependent scorers' 90%+ floors hit slightly more often than the baseline says: +0.127 logit per SD in 2025-26 (z 2.2), +0.112 in 2026-27 (z 1.1). At a 93% leg that is worth 0.7 ×10⁻⁴ Brier, a seventh of the bar [C]. On the 103 real Kalshi points floors at 90c+ the slope is −0.13 ± 0.40 [M].
4. **The one strong cell is opponent defence and pace, not possession type.** Against opponents that allow more transition, players score more than a player-only baseline expects: NO ceilings −0.137 logit per SD (z −4.7 on 53,488 legs), floors +0.079 (z 3.0). Add the opponent's points allowed per possession and pace, and the transition term falls to −0.038 (z −1.1) and +0.002 (z 0.1) [M]. Against the Kalshi mid the pooled slope is +0.075 ± 0.052 (z 1.4) and fades to +0.027 in the later half of December [M]. The market already has it.
5. **Tail totals: an early-season pattern that reversed.** From Oct 28 to Nov 24, 2026, low-transition games finished 6.0 points under the close and high-transition games 7.6 over (gap 13.6 ± 3.4). From Nov 25 to Dec 25 the gap was −4.6 ± 3.6. A rule learned on the first half lost in the second [M]. Dispersion does not vary with the transition tier in either season (correlation with the absolute miss 0.02 to 0.05) [M]. No booster rule.
6. **16-leg slips: no gain.** On 33 slates of the cross-season fold, the top 16 legs by baseline probability hit 481 of 528. Re-ranked with the walk-forward offset they hit 479 of 528 [M].
7. **Data fault found, and confirmed by a second brief.** The 2025-26 file stamps a defensive rebound a few seconds after the miss. The 2026-27 file stamps the rebound at the same clock as the miss. The same 8-second rule therefore calls 22.9% of possessions transition in 2025-26 and 15.9% in 2026-27 [M]. CLA-929 measured the same two shares on its own build [V]. Any raw-share threshold frozen in one season is wrong in the other. Centred flags survive; raw cuts do not. Whether the feed changed or the file writer did is not established.

**Decision.** Reject NCAAB-06 as a probability input, gate, veto or booster in every sport. Downgrade S1 from shadow veto to a plain tag and drop its fallback exposure caps S2–S4 (§10). Keep the scraper item closed. Add the feed-stamp guard of §12 to any feed that still writes possession-type rows.

## 2. What the earlier passes left open

| Brief | Finding | Left open |
|---|---|---|
| CLA-164 (validation) | NCAAB twin not too noisy; 176 walk-forward tests null; closing line holds every feature [V] | One season only |
| CLA-254 (prototype) | NBA shadow feed `cla254.ptype.v1`; one NO lead failed on unseen slates [V] | One season only |
| CLA-349 (leg rules) | S1: Protected YES under 96c on `TR_DEP_HI` players, −15.9 points, z −2.6 by game, resting on two of five slates [V] | Never tested outside December 2026 |
| CLA-443 (post-mortem) | S1 gap is on placed legs, not in the tracked universe; mechanism looked like minutes [V] | No independent sample |
| CLA-628 (live and sharp) | Null against steam, news, quote age and halftime state [V] | Coefficients fitted inside one month |

The gap common to all five is a second, independent season. That is what this pass supplies.

## 3. Data and build

### 3.1 Sources (read-only)

| Source | Used for |
|---|---|
| `data/nba_factors/summary_slim/*.json` | 2025-26 NBA play-by-play: 1,237 files; 4 All-Star exhibitions (ids 401838140–143) and 2 misfiled October 2026 games removed, leaving 1,231 games [M] |
| `CLA-628_scripts/half_nba.jsonl` | 2026-27 possession-type table from the CLA-254 classifier, 344 games through Dec 25 [V] |
| `CLA-911_scripts/s5_floor_*.jsonl`, `s5_ceil_*.jsonl` | 88,131 out-of-fold points leg rows with a walk-forward baseline probability [V] |
| `CLA-628_scripts/j628.jsonl` | 9,027 real Kalshi NBA legs with last pre-game mid and CLA-254 features, Dec 3–25 [V] |
| `CLA-628_scripts/g628_nba.jsonl` | DraftKings closing total and final score, 344 games [V] |

### 3.2 Classifier port and parity

The 2025-26 file has a different layout from the 2026-27 file (no `shootingPlay` or `scoreValue` flags). I ported the CLA-254 classifier to it: a shot is a play whose text contains "makes", "misses" or "blocks"; points come from the change in the running score. Everything else is unchanged: possessions change on team or period change, the start type is steal, defensive rebound, opponent make or other, and the first action within 8 seconds makes a steal or rebound start "transition".

Two games from October 20, 2026 sit in both sources. On those four team-games the port reproduces the CLA-254 table exactly: all six type counts and all type point totals [M]. Rebuilt team points equal the final score in 2,444 of 2,462 team-games of 2025-26 (99.3%) [M].

### 3.3 The rebound time-stamp change

| Measure | 2025-26 | 2026-27 |
|---|---:|---:|
| Defensive rebounds stamped at the same clock as the previous event | 4.7% (every month between 4.4% and 5.1%) | 100% (140 of 140, the two games available in this layout) [M] |
| First action within 4 s of a defensive rebound | 22.6% (132 of 584, ten games) | 4.3% (6 of 140) [M] |
| First action within 8 s | 53.9% | 30.7% [M] |
| Transition off a defensive rebound, share of possessions | 16.66% | 9.76% [M] |
| Transition off a steal | 6.19% | 6.10% [M] |
| All transition | 22.9% | 15.9% [M] |
| Late-clock half court | 28.45% | 31.37% [M] |
| Points per possession: steal transition / rebound transition / late clock | 1.386 / 1.205 / 1.101 | 1.346 / 1.195 / 1.097 [M] |

The steal row is unchanged because a steal has no rebound stamp. The rebound row falls by 6.9 points of share. In 2026-27 the 8-second clock starts at the shot, not at the rebound, so the rule keeps only the fastest breaks. The two-game direct measure is thin, but the season-wide share over 344 games shows the same shift.

Cross-check. CLA-929 (possession length and transition frequency, pass 4) finished while this report was being written and reports the same fault from the full 2026-27 file: the rebound shares the miss's clock in 99.8% of pairs against 3.4% in 2025-26, the gap is about 2.6 seconds, and re-timing 2025-26 from the miss brings its transition share to 15.9% [V]. Its counting rule differs slightly from mine (4.7% here), and the two builds agree on both season shares. Re-timing every possession from the miss is therefore a second valid repair, alongside centring within a season. I do not know whether ESPN changed its feed or the 2025-26 file was written with a different rule; neither brief established that.

Consequences. (a) Every flag in this family must be centred on the league value of the same season and feed, as CLA-254 already does. (b) A raw cut such as "team transition share ≥ 0.18" is not portable. (c) Cross-season tests here use per-SD coefficients, with each season standardised on its own rows. (d) A charted label would not have this fault, which is the only argument for one that this pass found; it does not change the verdict because the signal is absent, not hidden by the stamp.

### 3.4 Trait stability

Player share of points scored in transition (players with 150+ points in each sample): cross-season correlation 0.573 on 189 players; first half against second half of 2025-26, 0.634 on 262 players [M]. It is a moderately stable trait, far below self-created share (0.92 [V, CLA-911]). The cross-season figure is a lower bound because of §3.3.

## 4. Feature definitions and thresholds (all strictly as-of; cuts frozen from CLA-254 and CLA-443)

| Feature | Definition | Flag cut |
|---|---|---|
| `trp_c` | (player transition points + 60 × league share) / (player points + 60), minus the league share; season to date, 5+ earlier games | `TR_DEP_HI` ≥ 0.05 |
| `tr_c` | team offence transition share + opponent allowed share − 2 × league; each shrunk with 150 league possessions; 4+ earlier games per team | `TR_TIER_HI` ≥ 0.021, `TR_TIER_LO` ≤ −0.021 |
| `hl_c` | same construction for late-clock share (first action after 16 s) | `LATE_CLOCK_HI` ≥ 0.045 |
| `opp_allow_c` | opponent allowed transition share − league | `OPP_TR_ALLOW_HI` ≥ 0.014, `OPP_TR_DENY` ≤ −0.014 |
| `ts_c` | steal-transition share, same construction | none |
| `g_tr_c` | mean of the two teams' `tr_c` | terciles; 2025-26 cuts −0.0055 and +0.0058 |
| Controls (new) | `opp_def_c` = opponent points allowed per possession − league; `opp_pace_c` = opponent possessions per game − league | none |

Spread of each feature is similar in the two seasons: `trp_c` SD 0.051 and 0.046 (16.1% and 14.6% of player-games flagged); `tr_c` 0.020 and 0.021; `hl_c` 0.046 and 0.045; `opp_allow_c` 0.012 and 0.014 [M].

**Legs.** From CLA-911: points rungs 5 to 40 in steps of 5; z = (rung − 0.5 − last-20 mean) / (1.6 × √(mean + 1)); floors are rungs with z ≤ −0.7, ceilings 0.7 ≤ z ≤ 4. The baseline probability is a walk-forward logistic on the player's own last-20 mean, spread and recent free throws. Test folds: December 2025 to April 2026 by month (expanding), then all of 2025-26 applied to Nov 4–Dec 25, 2026. "Hit" for a NO ceiling means the player stayed under the rung.

**Statistics.** Contrast = (hit − predicted) for flagged legs minus the same for unflagged legs. Standard errors cluster by date. Slopes are the one-step estimate of an added logit term on the standardised feature, with the baseline as offset. Brier changes are in units of 10⁻⁴; negative is better; the bar is −5.

## 5. Protected-style points floors

### 5.1 Flag cells: `TR_DEP_HI` against other players

| Season | Baseline band | Flagged n | Hit | Predicted | Other n | Hit | Predicted | Contrast | z |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025-26 | 0.75–0.85 | 751 | 80.4 | 80.0 | 4,310 | 79.7 | 80.3 | +1.0 ± 1.6 | 0.6 |
| 2025-26 | 0.85–0.90 | 468 | 87.2 | 87.5 | 2,683 | 87.6 | 87.6 | −0.4 ± 1.5 | −0.3 |
| 2025-26 | 0.90–0.96 | 740 | 94.9 | 93.3 | 4,129 | 92.8 | 93.1 | +2.0 ± 1.1 | 1.9 |
| 2025-26 | 0.96+ | 517 | 98.6 | 98.0 | 4,233 | 98.2 | 98.1 | +0.6 ± 0.6 | 1.0 |
| 2026-27 | 0.75–0.85 | 181 | 81.2 | 80.1 | 931 | 80.3 | 80.3 | +1.1 ± 3.2 | 0.4 |
| 2026-27 | 0.85–0.90 | 115 | 93.0 | 87.7 | 575 | 88.7 | 87.5 | +4.2 ± 2.7 | 1.5 |
| 2026-27 | 0.90–0.96 | 152 | 96.1 | 93.2 | 874 | 93.9 | 93.3 | +2.2 ± 1.9 | 1.2 |
| 2026-27 | 0.96+ | 117 | 97.4 | 97.9 | 919 | 98.6 | 98.1 | −1.0 ± 1.4 | −0.7 |

All values [M]. Seven of eight contrasts are zero or positive. None is negative by one standard error.

### 5.2 The S1 band (0.85 to under 0.96)

| Sample | Flagged n | Hit | Predicted | Other n | Hit | Predicted | Contrast | z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025-26 | 1,208 | 91.9 | 91.0 | 6,812 | 90.7 | 90.9 | +1.0 ± 0.9 | 1.1 |
| 2026-27 | 267 | 94.8 | 90.8 | 1,449 | 91.9 | 91.0 | +3.1 ± 1.8 | 1.7 |
| Pooled | 1,475 | 92.4 | 91.0 | 8,261 | 90.9 | 90.9 | +1.4 ± 0.8 | 1.7 |
| Pooled, one leg per player-game | 1,464 | 92.4 | 91.0 | 8,090 | 90.8 | 90.8 | +1.5 ± 0.8 | 1.8 |
| Pooled, stars (last-20 mean 18+) | 409 | 92.2 | 91.7 | 3,129 | 91.4 | 91.2 | +0.3 ± 1.4 | 0.2 |
| Pooled, role players | 1,066 | 92.5 | 90.7 | 5,132 | 90.7 | 90.8 | +1.9 ± 1.0 | 1.9 |
| Pooled, 5+ and 10+ rungs only | 1,361 | 92.7 | 91.1 | 6,970 | 90.9 | 91.1 | +1.7 ± 0.9 | 1.9 |

All values [M]. S1 assumed a shift of −0.19 on the probability scale. That would put flagged legs near 72%. They hit 92.4%. In CLA-349 the points cell was the worst of S1 (7 of 14) [V]; points is the stat tested here.

Real Kalshi legs, tracked universe, last mid 0.85 to under 0.96, quote at most 5c wide [M]:

| Legs | n | Games | Hit | Mid | Hit − mid |
|---|---:|---:|---:|---:|---:|
| Points YES, flagged | 40 | 37 | 92.5 | 88.8 | +3.7 ± 4.2 |
| Points YES, other | 265 | 101 | 88.7 | 88.8 | −0.1 ± 2.0 |
| Points, threes and assists YES, flagged | 132 | 66 | 89.4 | 89.5 | −0.1 ± 2.6 |
| Points, threes and assists YES, other | 850 | 106 | 90.8 | 89.3 | +1.5 ± 1.2 |

This agrees with CLA-443: the market shows no gap on these players. The S1 gap belonged to the legs placed on Dec 21 and Dec 26, where ten player-games carried most of the misses [V]. The standing finding that `*PROT` YES under 96c under-performs its ask is separate evidence and is not touched by this result.

### 5.3 Slopes on floors (logit per SD, date-clustered)

| Feature | 2025-26 all (19,666) | 2025-26 90%+ (9,619) | 2026-27 all (4,206) | 2026-27 90%+ (2,062) |
|---|---:|---:|---:|---:|
| `trp_c` player transition share | +0.017 (z 0.7) | +0.127 (z 2.2) | +0.098 (z 1.8) | +0.112 (z 1.1) |
| `tr_c` matchup transition | +0.036 (1.4) | +0.012 (0.2) | +0.103 (1.9) | +0.124 (1.2) |
| `hl_c` matchup late clock | +0.007 (0.3) | +0.005 (0.1) | −0.041 (−0.8) | +0.109 (0.9) |
| `opp_allow_c` | +0.079 (3.0) | +0.045 (0.8) | +0.112 (1.9) | +0.219 (1.8) |
| `ts_c` steal transition | +0.015 (0.6) | −0.047 (−0.9) | +0.044 (0.7) | +0.158 (1.2) |

All values [M]. The only repeatable player-level entry is `trp_c` at 90%+, and it points the opposite way from S1. §7 shows it gives no out-of-sample gain.

## 6. NO ceilings and right-tail breakouts

| Season | Band | Flagged n | Hit | Predicted | Other n | Hit | Predicted | Contrast | z |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025-26 | 0.75–0.85 | 1,047 | 79.2 | 80.9 | 5,031 | 80.9 | 81.2 | −1.4 ± 1.4 | −1.1 |
| 2025-26 | 0.85–0.90 | 971 | 86.2 | 87.6 | 5,245 | 86.9 | 87.6 | −0.7 ± 1.1 | −0.7 |
| 2025-26 | 0.90–0.96 | 2,037 | 93.5 | 93.4 | 10,433 | 93.1 | 93.4 | +0.4 ± 0.6 | 0.8 |
| 2025-26 | 0.96+ | 4,633 | 98.4 | 98.4 | 22,890 | 98.4 | 98.4 | +0.1 ± 0.2 | 0.3 |
| 2026-27 | 0.75–0.85 | 149 | 79.9 | 81.2 | 899 | 78.1 | 81.0 | +1.6 ± 4.2 | 0.4 |
| 2026-27 | 0.85–0.90 | 160 | 88.8 | 87.9 | 942 | 86.1 | 87.8 | +2.5 ± 2.7 | 0.9 |
| 2026-27 | 0.90–0.96 | 392 | 94.4 | 93.3 | 2,048 | 92.5 | 93.4 | +2.0 ± 1.5 | 1.4 |
| 2026-27 | 0.96+ | 871 | 98.6 | 98.4 | 4,214 | 98.4 | 98.3 | +0.1 ± 0.5 | 0.3 |

All values [M].

Slopes on NO ceilings (logit per SD on the chance the ceiling holds):

| Feature | 2025-26 all (53,488) | 2025-26 90%+ (39,993) | 2026-27 all (9,919) | 2026-27 90%+ (7,525) |
|---|---:|---:|---:|---:|
| `trp_c` | −0.020 (z −0.8) | −0.008 (−0.2) | +0.079 (1.3) | +0.117 (1.4) |
| `tr_c` | −0.052 (−2.3) | −0.046 (−1.3) | −0.018 (−0.4) | +0.039 (0.6) |
| `hl_c` | +0.052 (2.4) | +0.030 (0.9) | +0.004 (0.1) | −0.051 (−0.8) |
| `opp_allow_c` | −0.137 (−4.7) | −0.162 (−4.1) | −0.088 (−1.7) | −0.054 (−0.7) |
| `ts_c` | −0.030 (−1.2) | −0.041 (−1.1) | +0.002 (0.0) | −0.013 (−0.2) |

All values [M].

**Right-tail reading.** "Transition scorers rarely break out" (CLA-443) shows on real Kalshi points NO legs at 90c+ this December (+0.307 ± 0.155, z 2.0, 549 legs) and on the 2026-27 synthetic legs (+0.117, z 1.4). Those two samples share the same player-games. The independent season, with 39,993 legs, gives −0.008 ± 0.034 [M]. It is noise, and player NO ceilings are barred from live tickets by standing order in any case.

### 6.1 Opponent transition allowed, with controls

Joint fit of three opponent terms (2025-26; coefficient and z):

| Family | `opp_allow_c` | `opp_def_c` | `opp_pace_c` |
|---|---:|---:|---:|
| NO ceilings, all (53,488) | −0.038 (−1.1) | −0.096 (−3.0) | −0.114 (−3.7) |
| NO ceilings, 90%+ (39,993) | −0.070 (−1.5) | −0.092 (−1.8) | −0.104 (−2.4) |
| Floors, all (19,666) | +0.002 (0.1) | +0.096 (2.6) | +0.060 (2.3) |
| Floors, 90%+ (9,619) | −0.046 (−0.6) | +0.126 (1.7) | +0.055 (0.9) |

All values [M]. `opp_allow_c` correlates 0.59 with opponent points allowed per possession and 0.37 with opponent pace [M]. Once both are present, the possession-type term is gone in the large season. In the 9,919-leg 2026-27 ceiling sample it stays at −0.147 (z −1.9) while the defence term flips sign, which is what collinear terms do in a sample a fifth the size. The baseline here knows nothing about the opponent; the market does (§8). CLA-929 reached the same answer on a different leg table: its raw opponent-transition effect on points (z 6.4) fell to z 0.6 once opponent defensive rating and pace were added [V].

## 7. Walk-forward offset on the player feature

Coefficient fitted on all earlier folds (ridge 1, baseline as offset), then applied to the next fold. Brier change ×10⁻⁴ ± date-clustered SE.

| Test fold | Train legs | Coef | Floors, all | Floors, 90%+ | Floors, flagged |
|---|---:|---:|---:|---:|---:|
| Jan 2026 | 4,379 | −0.067 | +0.19 ± 0.74 (5,139) | +0.61 ± 0.36 (2,541) | +4.91 ± 4.05 (685) |
| Feb 2026 | 9,518 | −0.030 | +0.42 ± 0.61 (3,334) | +0.27 ± 0.22 (1,556) | +2.27 ± 2.65 (467) |
| Mar 2026 | 12,852 | −0.007 | +0.03 ± 0.09 (4,984) | +0.03 ± 0.04 (2,323) | +0.22 ± 0.43 (658) |
| Apr 2026 | 17,836 | +0.005 | −0.10 ± 0.13 (1,830) | −0.07 ± 0.06 (850) | −0.40 ± 0.33 (278) |
| 2026-27 (cross-season) | 19,666 | +0.017 | −0.35 ± 0.22 (4,206) | −0.07 ± 0.08 (2,062) | −1.96 ± 1.03 (600) |

| Test fold | Train legs | Coef | NO ceilings, all | NO ceilings, 90%+ | NO ceilings, flagged |
|---|---:|---:|---:|---:|---:|
| Jan 2026 | 10,778 | +0.075 | +1.49 ± 0.56 (13,631) | +0.30 ± 0.14 (10,079) | +2.17 ± 1.42 (2,314) |
| Feb 2026 | 24,409 | −0.019 | −0.01 ± 0.16 (9,702) | −0.02 ± 0.05 (7,399) | −0.57 ± 0.57 (1,572) |
| Mar 2026 | 34,111 | −0.022 | −0.09 ± 0.12 (14,127) | +0.02 ± 0.04 (10,745) | −0.85 ± 0.61 (2,226) |
| Apr 2026 | 48,238 | −0.016 | −0.10 ± 0.18 (5,250) | +0.02 ± 0.04 (3,967) | −1.67 ± 0.99 (829) |
| 2026-27 (cross-season) | 53,488 | −0.020 | +0.17 ± 0.13 (9,919) | +0.08 ± 0.05 (7,525) | −0.02 ± 0.49 (1,612) |

All values [M]. Baseline Brier is 0.088 to 0.100 on floors and 0.034 to 0.046 on 90%+ floors. The best cell (cross-season floors, −0.35) is 7% of the bar. On 90%+ legs the best is −0.07, about 1% of the bar. The coefficient starts negative and drifts to zero as data accumulates, on both families. In the cross-season fold, 10 of 14,125 legs move by one point of probability or more; the largest move is 1.4 points [M].

## 8. Real Kalshi legs against the mid, with prior-season coefficients

Tight-quote legs (width ≤ 5c, mid 0.50 to 0.99): 8,646 in all, 3,143 points legs, 106 games, 17 slates [M]. Slopes are per SD with game-clustered errors. "Frozen" applies the 2025-26 coefficient unchanged to the mid.

| Legs | n | `trp_c` slope | `opp_allow_c` slope | Frozen `opp_allow_c`: Brier change ×10⁻⁴ |
|---|---:|---:|---:|---:|
| Points YES, all | 1,086 | +0.030 ± 0.084 | +0.078 ± 0.077 | −1.57 ± 3.33 |
| Points YES, mid ≥ 0.85 | 306 | +0.167 ± 0.188 | +0.092 ± 0.158 | n/a |
| Points YES, mid ≥ 0.90 | 103 | −0.128 ± 0.404 | +0.119 ± 0.351 | −0.73 ± 3.48 |
| Points NO, all | 2,057 | +0.047 ± 0.062 | −0.073 ± 0.060 | +0.60 ± 3.73 |
| Points NO, mid ≥ 0.90 | 549 | +0.307 ± 0.155 | −0.145 ± 0.188 | −0.88 ± 2.70 |
| All three markets YES, mid ≥ 0.90 | 447 | +0.067 ± 0.189 | +0.167 ± 0.182 | n/a |
| All three markets NO, mid ≥ 0.90 | 1,705 | +0.161 ± 0.090 | +0.040 ± 0.111 | n/a |

All values [M]. Frozen `trp_c` coefficient (+0.127) on points YES at 90c+: Brier change +3.84 ± 6.67, worse and inside noise [M].

Pooled across sides, signed so that "opponent allows transition" means "player scores more": points +0.075 ± 0.052 (z 1.4 by game, 1.8 by slate); points at 90c+ +0.137 ± 0.162; all three markets +0.028 ± 0.038; all at 90c+ +0.003 ± 0.098. By half: Dec 3–13 +0.128 ± 0.084, Dec 16–25 +0.027 ± 0.064 [M]. The matchup transition tier gives +0.023 ± 0.054 and the player share −0.017 ± 0.056 [M].

Read: nothing reaches two standard errors against the mid, the frozen coefficients buy no Brier, and even a true slope of 0.08 would be worth about 1.4 ×10⁻⁴ [C], under a third of the bar.

## 9. Tail totals and spreads (game level)

Tiers are terciles of `g_tr_c`. 2025-26 has no closing line on disk in a readable form, so it is scored against a pace × efficiency model with the season bias removed; that test can show whether dispersion varies with the tier, not whether the market misprices it.

| Season, reference | Tier | Games | Mean miss | SD | ≥ +15 | ≥ +20 | ≤ −15 | ≤ −20 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2025-26, model | Low | 389 | −3.62 | 18.4 | 16.5% | 10.0% | 28.0% | 17.7% |
| 2025-26, model | Mid | 389 | +0.13 | 19.8 | 22.6% | 15.7% | 23.7% | 16.2% |
| 2025-26, model | High | 390 | +3.48 | 19.4 | 26.4% | 20.3% | 16.7% | 10.8% |
| 2026-27, DraftKings close | Low | 94 | −3.00 | 16.0 | 12.8% | 8.5% | 25.5% | 11.7% |
| 2026-27, DraftKings close | Mid | 94 | +1.81 | 16.6 | 26.6% | 11.7% | 14.9% | 6.4% |
| 2026-27, DraftKings close | High | 94 | +2.61 | 18.1 | 24.5% | 17.0% | 13.8% | 9.6% |

All values [M]. The tier predicts the realised transition share only weakly (correlation 0.31 and 0.25) and correlates 0.43 with the closing total. Correlation with the signed miss against the close is 0.087 (z 1.5); with the absolute miss 0.039 (2026-27) and 0.019 (2025-26 model) [M]. So the tier shifts the mean a little and the width not at all.

The mean shift against the close does not hold through time. With the tier cuts frozen from 2025-26:

| Period | Tier | Games | Total − close | NO Over close+15 hit | NO Over close+20 hit | YES Over close−15 hit |
|---|---|---:|---:|---:|---:|---:|
| Oct 28–Nov 24 | Low | 52 | −6.00 ± 2.02 | 92.3% | 96.2% | 71.2% |
| Oct 28–Nov 24 | Mid | 48 | 0.00 ± 2.41 | 75.0% | 89.6% | 85.4% |
| Oct 28–Nov 24 | High | 48 | +7.60 ± 2.71 | 68.8% | 72.9% | 91.7% |
| Nov 25–Dec 25 | Low | 47 | +1.56 ± 2.49 | 78.7% | 85.1% | 80.9% |
| Nov 25–Dec 25 | Mid | 51 | +2.25 ± 2.24 | 74.5% | 88.2% | 84.3% |
| Nov 25–Dec 25 | High | 36 | −3.00 ± 2.64 | 83.3% | 94.4% | 77.8% |

All values [M]. High minus low: +13.6 ± 3.4 in the first period, −4.6 ± 3.6 in the second [C]. A booster rule built on Nov 24 ("NO Over in low-transition games") would have hit 78.7% at close+15 afterwards, the same as the 78.7% all-game rate. This matches CLA-628, which found the NCAAB open under-prices transition environment and the move corrects it [V]. It is logged as a calendar-gated observation for the first five weeks of 2027-28 (§11), not as a lead for today.

Alt spreads: not retested. CLA-164 and CLA-349 found nothing [V], and no feature here moved a game-level mean after November.

## 10. Dabble 16-leg accuracy, combo multiplier efficiency, and S1's cost

**16-leg replay [M].** Cross-season fold, legs with baseline probability 0.75 to under 0.93, one leg per player-game, the 16 most probable per slate, 33 slates:

| Ranking | Hits of 528 | Perfect slips | 15-of-16 slips |
|---|---:|---:|---:|
| Baseline probability | 481 (91.1%; 486.7 expected) | 8 | 9 |
| With walk-forward transition offset | 479 (90.7%) | 7 | 9 |

The offset swapped 29 legs on 21 slates and lost two hits. CLA-443 found no cell on 240 matched real Dabble legs [V]. No Dabble rule.

**Combo multiplier efficiency.** No feature changes a leg probability by a usable amount, so no leg selection changes and the posted multiple (the reciprocal of the product of asks) is unchanged. The one rule that would have changed tickets is S1. On the Dec 27 Protected wave it flagged 75 leg slots on all 15 tickets ($41.76 staked) [V, CLA-349]. Swapping 75 legs for no expected accuracy gain costs price whenever the replacement has a lower ask, and its fallback caps S2–S4 were sized from a per-leg win-chance factor of 0.82 that this pass measures at about 1.02 (92.4 / 90.9) on points [C].

**Recommendation on S1.** Keep CLA-349's pre-registered forward tally running to its scheduled read, since that was the commitment. Until then treat `S1_TRDEP_PROT_UNDER_96` as a tag, not a shadow veto, and retire S2, S2B, S3 and S4. The anchor rule "`*PROT` YES at 96c+ first" needs no possession flag and stays as it is. If a safer rung is capped, the switch-player rule still applies; this report gives no reason to prefer or avoid transition-dependent players when switching.

## 11. Multiple-testing ledger and observations

About 200 statistical looks were made in this pass [C]: 16 floor and ceiling flag cells, 9 S1-band cells, 40 slopes, 30 walk-forward cells, 36 control coefficients, 42 real-leg cells, 24 game-level cells, 1 slip replay, 2 stability figures. By chance alone about 9 would exceed |z| = 2 and fewer than 1 would exceed 3.

| Result at |z| ≥ 3 | Status |
|---|---|
| `opp_allow_c` on NO ceilings (−4.7, −4.1) and floors (+3.0) against a player-only baseline | Explained by opponent defence and pace (§6.1); null against the mid (§8) |
| Opponent defence and pace controls (−3.0, −3.7) | Not this topic; already in every market price |
| Model residual of totals against transition tier (correlation 0.164, z 5.6) | A defect of my naive model, not of the close |
| Early-season totals gap against the close (z 4.0 on a post hoc split) | Reversed in the second period (§9) |

Promoted: 0. New shadow rules: 0. Retired: S1 as a veto, S2–S4.

Calendar-gated observation `O930-EARLY-TOTALS` (no stake, no rule): in the first five weeks of 2027-28, record total minus close by `g_tr_c` tier with cuts −0.0055 and +0.0058 after the stamp check of §12. Before that read, a Python-enabled runner should score October and November 2025 against the stored Odds API closes; if that earlier season shows no gap, drop the observation.

## 12. Pre-bet and post-mortem auditing: the feed-stamp guard

The practical output of this pass is a data-quality check. Any consumer of possession-type rows (the CLA-254 shadow feed, the CLA-443 post-mortem tagger) should run it before trusting a flag.

```
for each slate, on the last 30 final games before the slate:
    same = share of non-team defensive rebounds whose clock equals the previous shot's clock
    regime = "rebound_at_shot" if same >= 0.50 else "rebound_at_secure"
    league_tr = league transition share, same 30 games
if regime differs from the regime of the rows used to centre the flags:
    tag every row PTYPE_FEED_STAMP_DRIFT, emit no flags, re-centre from the new regime only
if abs(league_tr - league_tr_used_for_centring) > 0.02:
    tag PTYPE_LEVEL_DRIFT, re-centre
never compare a raw share with a fixed number; compare centred values only
```

Measured reference values: `same` 0.047 in 2025-26 and 1.00 in 2026-27; league transition share 0.229 and 0.159 [M]. An equivalent repair is to time every rebound-start possession from the miss in both regimes, which CLA-929 showed brings the two seasons to the same share [V]; the guard is still needed to detect which regime a file is in.

Post-mortem use: a missed leg on a flagged player is tagged with the flag for the record, and the tag carries no diagnosis. CLA-349 found 81% of misses had no possession-type signal [V]; this pass gives no reason to read more into the other 19%.

## 13. Shadow output schema and prototype

One row per player-game, written at $0, schema `cla930.ptype_wf4.v1`:

```json
{"schema": "cla930.ptype_wf4.v1", "sport": "nba", "slate": "2026-12-25", "game_id": "4019xxxxx",
 "team": "DET", "opp": "BOS", "player_id": "5107199",
 "feed": {"dreb_same_stamp_share": 1.0, "regime": "rebound_at_shot", "league_tr_asof": 0.158, "league_trp_asof": 0.174, "games_in_window": 30},
 "x": {"trp_c": 0.074, "tr_c": 0.009, "hl_c": -0.035, "opp_allow_c": 0.020, "opp_def_c": 0.011, "opp_pace_c": 0.6, "g_tr_c": 0.004},
 "flags": ["TR_DEP_HI", "OPP_TR_ALLOW_HI"],
 "tags": [],
 "shift_logodds": 0.0, "gate": "NONE", "veto": false,
 "evidence": "CLA-930 reject; S1 tag only", "asof_ok": true, "sealed_ok": true}
```

Rules the writer must keep: `shift_logodds` is always 0.0; `gate` is always `NONE`; `asof_ok` is false if any input game is on or after the slate; `sealed_ok` is false if any input game is dated December 27, 2026 or later while the holdout is sealed.

Prototype Python (written, not executed): `CLA-930_scripts/cla930_ptype_guard.py` holds `stamp_share()`, `regime()`, `centred_flags()` and `build_row()`. The executed logic is the inline `jq` in `CLA-930_scripts/stage_a_slim.jq` (classifier for the 2025-26 layout) and `stage_b_asof2.jq` (as-of features with controls); `jq -f` is refused in this runner, so those files are records of the programs that ran, pasted inline.

## 14. Promotion criteria (pre-registered, unchanged bars)

A possession-type rule may be proposed to Blaine only if all of these hold on data it was not fitted on:

1. Brier change against the last pre-game Kalshi mid of −0.0005 or better on legs at 90c+, with date-clustered forward t of 3.0 or more.
2. At least 300 legs, 20 slates and 60 games, with the same sign in both halves.
3. The effect survives opponent points allowed per possession, opponent pace and the player's minutes status as controls.
4. The stamp guard of §12 passes on every slate used.
5. The test is counted in the multiple-testing ledger and paper-tested on single contracts first.

Nothing in this family is within a factor of seven of bar 1. I do not recommend spending another brief on it unless a charted file appears on disk at no cost; the stamp fault (§3.3) is the only finding here that a charted label would fix, and it hides no signal.

## 15. EE² coverage

| Axis | What was done |
|---|---|
| Horizontal | NBA, two seasons, floors, ceilings, totals, slips. NCAAB: no new unsealed data since CLA-164. NFL, NHL, NCAAF, MLB: no such construct; CLA-535 null [V] |
| Vertical | Data (stamp fault, parity) → features (stability) → calibration (bucket tables) → price (mid) → ticket (slip replay, S1 cost) → audit (guard) |
| Mirror | Floors and NO ceilings both tested for every feature; S1's inverse (flagged legs safer) is +1.4 ± 0.8, not a rule either |
| Book reaction | Close holds the environment (0.43); early-season gap closed by late November; Kalshi mid shows no slope |
| Automation | Guard and schema in §12–13; zero-cost shadow only |

## 16. Limits

- 2025-26 legs are synthetic points rungs scored against a model, not Protected quotes against an ask. The S1 result therefore says the possession trait does not make a points floor fragile; it cannot speak to rebounds, assists or threes floors, which were 39 of S1's 53 legs.
- My direct 2026-27 stamp measure rests on two games; the season-level share and CLA-929's full-file count (99.8%) support it.
- Real Kalshi points floors at 90c+ number 103, so the mid test at that band has wide errors.
- The baseline has no opponent or minutes term, which is why §6.1 and §8 are needed to read §5 and §6.
- Tier and SD scaling within a season uses that season's full spread, a small look-ahead in scale only; no outcome enters it.

## 17. Files (all under `research/claude_architect/reports/CLA-930_scripts/`)

| File | Content |
|---|---|
| `s1b_2526.jsonl` | 2,466 team-game rows of 2025-26 (type counts and points, player points and transition points, rebound stamp counters); includes the two misfiled 2026-27 games, tagged `s: "2627"` |
| `s1_2627.jsonl` | 688 team-game rows of 2026-27 in the same shape, from the CLA-254 table |
| `s2b_asof.jsonl` | 35,894 strictly as-of rows: `rt: "t"` team-game features, `rt: "p"` player-game features, both seasons |
| `legs930b.jsonl` | 88,131 leg rows (CLA-911 baseline joined to features and controls) |
| `a1_cells.jsonl`, `a4_s1band.json` | Flag cells (§5.1, §5.2, §6) |
| `a2_wf.jsonl` | Walk-forward offset by fold (§7) |
| `a3_slopes.jsonl`, `a5_controls.jsonl` | Slopes and 3-regressor controls (§5.3, §6, §6.1) |
| `t1_real_legs.json`, `t2_real_aligned.json` | Real Kalshi legs against the mid (§5.2, §8) |
| `b1_totals.json`, `b2_totals_close_frozen.json` | Game-level tails (§9) |
| `d1_slip16.json`, `m1_persistence.json` | Slip replay and trait stability |
| `stage_a_slim.jq`, `stage_b_asof2.jq`, `cla930_ptype_guard.py`, `README.md` | Programs as run, unexecuted Python port, notes |

Three superseded scratch files from this run were deleted after use: `s1_2526.jsonl` (first classifier run, which valued made threes from the play text and under-counted them), `s2_asof.jsonl` and `legs930.jsonl` (the same rows as the `b` versions without the control columns). The cells in `a1`–`a4` were computed from `legs930.jsonl`; recomputing the §5.2 cells from `legs930b.jsonl` gave an identical file.
