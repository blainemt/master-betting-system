# CLA-231 — Implementation Prototype: Wide-open 3PA frequency (6+ ft)

**Author:** Claude Architect (Worker 5) · **Date:** 2026-12-27 · **Catalog item:** NBA-04
(`research/discovery/niche_micro_stats_catalog.md:58`) · **Follows:** CLA-141 (walk-forward validation, verdict reject)

Evidence tags: **[V]** computed in this session by an executed program · **[R]** read from a repo file ·
**[U]** not verified here.

---

## 1. Summary

**A working shadow pipeline exists and ran end to end on today's slate. It changes no pick, no probability and no
stake ($0 at risk). The feature itself stays rejected: nothing measured here supports giving it weight.**

1. **What was built.** Four executed stages (A shot classes, B strictly prior features, C leg-level shadow rows,
   D exact-tracking merge) plus a Python port. Today's file `shadow_nba04_2026-12-27.jsonl` holds 3,756 rows:
   313 players × 6 rungs × 2 sides across 12 games, written at 6:02 AM PT, 6.5 hours before the first tip [V].
2. **What ran.** The jq programs. Python is refused in this runner, so the Python port and its 29 unittest
   methods have **never been executed**; they assert equality with the jq outputs (§6).
3. **Tests.** 58 fixture assertions pass (10 + 17 + 22 + 9). After a final change that makes `team_last_game_missing`
   a strict boolean, the stage C and D golden files and both shadow files were regenerated; stage C re-passed 22 of 22
   and stage D passed a fresh 12-check comparison against its stage C twin. A replay of Dec 21 through the live-slate program
   reproduces the walk-forward features to 1e-9 for 205 of 206 players; the other changed teams (§6) [V].
4. **The true metric is still not on disk.** No closest-defender data exists locally. Rows carry a play-by-play
   twin (set-jumper threes) and three null `*_exact` fields. Stage D fills them when NBA Stats snapshots are
   collected, and is tested on a synthetic fixture only (§5.4, §14).
5. **Walk-forward, box outcomes** (14,669 rung rows, 31 test dates). The ladder the rows carry is calibrated
   within 2.2 points in every band: 92.3% rated vs 93.6% hit at 90–95% (204 rows). The opponent term lowers Brier
   by 0.00009 (z = −1.4). The wide-open twin adds 0.00002 on top (z = −1.2) (§7) [V].
6. **Against real prices the ladder loses.** On 812 tight-quote Kalshi threes YES legs, Brier is 0.1491 for the
   shadow ladder vs 0.1444 for the mid (z = +3.1). Taking the lower of the two is also worse than the mid
   (z = +2.1). The row field `p_ref` is display only (§8.1) [V].
7. **Placed protected legs** (`KXNBA3PTPROT`, Dec 21–25 game dates, pipeline replayed with coefficients fitted
   before Dec 17): 92 graded legs hit 85.9% at an average ask of 87.0%; the shadow ladder rated them 83.2%.
   Brier 0.1196 vs 0.1145 for the ask. The 12 legs it rated 90%+ all hit (§8.2) [V].
8. **One pattern worth a forward test, and it is volume, not openness.** Protected YES legs on high
   wide-open-volume shooters hit 43 of 46 (93.5%, ask 86.3%); the rest hit 36 of 46 (78.3%, ask 87.7%).
   Naive z ≈ 2.1, four dates, one of about a dozen splits examined. The twin correlates 0.989 with plain
   attempts per 36 minutes and scores worse than it where they differ (§7.4, §8.2, §13) [V].
9. **Data freshness is the operational finding.** Only 344 of 466 scheduled regular-season games have a summary
   on disk; Dec 22–26 has 2 of 31. On today's slate 20 of 24 teams are missing their latest game, so 3,458 of
   3,756 rows carry `WARN` (§3, §9) [V].

Standing rules are restated in the schema, not relaxed: every YES row names the `KXNBA3PTPROT` series and sets
`prot_required`; Dabble slips stay at exactly 16 legs; a capped rung is replaced by another player's row, never
by a tighter rung of the same player.

---

## 2. Deliverables

All under `research/claude_architect/reports/CLA-231_scripts/` (README has commands, golden values, traps).

| Item | File | Status |
|---|---|---|
| Stage programs | `stage_a_shot_classes.jq`, `stage_b_asof_upcoming.jq`, `stage_b_history.jq`, `stage_c_shadow_rows.jq`, `stage_d_exact_merge.jq` | Executed (pasted inline; `jq -f` is refused) |
| Python port | `cla231_wide_open_3pa.py` (stages A–D, `ShadowIndex`, `audit_line`, CLI) | **Never executed** |
| Unit tests | `test_cla231_wide_open_3pa.py` (29 methods) against `tests/expected_{a,b,c,d}.jsonl` | **Never executed**; the jq assertions ran |
| Fixtures | `tests/fixture_a_summary.json`, `fixture_b_inputs.jsonl`, `fixture_c_inputs.jsonl`, `fixture_d_snapshots.jsonl` | Used |
| Shadow file | `shadow_nba04_2026-12-27.jsonl` (3,756 rows, schema `cla231.nba04.v1`) | Written |
| Coefficients | `coef231.json` (final fit), `tests/coef_fold5.json` (replays) | Written |
| Backtest outputs | `feat231.jsonl`, `wf231_v2.json`, `res_real_legs.json`, `res_prot_replay.json`, `res_dabble.json` | Written |
| Replays | `tests/replay_12{21,22,23,25}.jsonl`, `tests/replay_shadow_1221_1225.jsonl` (10,380 rows) | Written |

Nothing outside that folder and this report was created or edited. No database was opened.

---

## 3. Data

| Source | Use | Coverage [V] |
|---|---|---|
| `data/raw/nba_v2/summary/*.json` | Box lines, play-by-play shot type, coordinates, previous play | 344 final games, Oct 20 – Dec 25; 7,578 player-games; 25,872 three-point attempts after dropping heaves |
| `data/raw/nba_v2/scoreboard/2026-1*.json` | Slate, tip times, DraftKings total and spread, schedule for coverage counts | 89 daily files; 466 regular-season games through Dec 26 |
| `data/raw/nba_v2/injuries/2026-12-28_T0001.json` | Injury status at 08:01 UTC Dec 27 | 21 listed players Out, 17 other listings on today's slate |
| `CLA-141_scripts/legs141.jsonl` | Real Kalshi `KXNBA3PT` legs, last pre-tip bid and ask, result | 3,420 threes legs, Dec 3–25 |
| `research/loss_autopsy/legs_all.jsonl` | Placed `KXNBA3PTPROT` legs with ask and result | 102 unique tickers, 99 graded |
| `CLA-141_scripts/dab141.jsonl` | Graded Dabble threes legs | 196 legs |

**Coverage hole.** 344 of 466 scheduled games (73.8%) have a summary. Two gaps explain most of it: Nov 14–30
(27 of 120) and Dec 22–26 (2 of 31). Every feature below is built from the games that are on disk; a team's
"prior games" can therefore skip real games. Stage B measures this per team and stage C flags it.

**Not on disk.** Closest-defender data (`data/raw/nba_tracking/` is one archive notice) [R, CLA-141 §2]. Kalshi
quotes for Dec 27: `research/forward_tracker/log.jsonl` ends at 7:14 PM PT on Dec 26, so today's rows carry
`NO_QUOTE` [V].

Parity with the CLA-141 extract (`pgx.jsonl`): player-games 7,578, attempts 25,872, set jumpers 17,138, box 3PA
25,876 and 3PM 9,193 are identical. The strict twin count differs by design, 6,935 here vs 7,107 there: the
corner cut is `y ≤ 9` (the geometric corner, per CLA-142) and a missing coordinate no longer counts as a corner [V].

---

## 4. Feature definitions

### 4.1 Shot classes (per three-point attempt, heaves and "No Shot" dropped)

| Class | Rule |
|---|---|
| `set` | ESPN `type.text` is `Jump Shot` or `Jump Shot Bank` (the wide-open twin: a catch-and-shoot proxy) |
| `pullup` | type matches `Pullup` or `Step Back` |
| `corner` | `coordinate.y ≤ 9` (missing coordinate is not a corner) |
| `trans` | previous play in the same period is a defensive rebound by the shooting team, or a turnover by the other team, at most 7 game-clock seconds earlier |
| `kick` | previous play is an offensive rebound by the shooting team, at most 5 seconds earlier |
| `strict` | `set` and (`corner` or `trans` or `kick`) |

### 4.2 As-of features (only games that tipped before the run time; history mode: earlier Pacific dates only)

Player sums over his prior games: minutes `MIN`, attempts `T3`, set attempts `S3`, strict `O3`, pull-up `PU3`,
box makes `M3`, box attempts `A3`. League sums `L.*` and team-allowed sums `T.*` over the same window.

| Field | Formula |
|---|---|
| `wo_share` | `(S3 + 10·L.s3/L.t3) / (T3 + 10)` |
| `wo_strict_share`, `pullup_share` | same with `O3`, `PU3` |
| `wo36` | `36·(S3 + 100·L.s3/L.min) / (MIN + 100)` — twin of "wide-open 3PA per 36" |
| `wo_strict36`, `tpa36` | same with `O3`, `T3` |
| `fg3_shrunk` | `(M3 + 30·L.m3/L.t3) / (A3 + 30)` |
| `proj_min` | mean minutes over his last five games on disk |
| `mu3` | `proj_min · tpa36 / 36 · fg3_shrunk` (expected made threes) |
| `opp_3pa_allowed` | `((Σ allowed T3 + 5·lg per game) / (n + 5)) / lg per game − 1`, over the opponent's prior games |
| `opp_wo_allowed` | same with allowed set attempts — twin of "opponent wide-open threes allowed" |
| `opp_wo_share_allowed` | `(Σ allowed S3 + 100·lg share) / (Σ allowed T3 + 100) − lg share` |
| `z_opp_3pa`, `z_opp_wo`, `z_wo36` | standardised with the training-window mean and SD stored in the coefficient file |

Final-fit centring [V]: `opp_3pa_allowed` mean −0.0005, SD 0.0485; `opp_wo_allowed` −0.0013, 0.0803;
`wo36` 3.767, 1.363.

### 4.3 Reference probabilities (rung k = 1…6, YES = at least k made threes)

```
P      = P(Poisson(mu3) >= k)                      rated only if 0.02 <= P <= 0.98
x      = logit(P)
p_base = sigmoid(a0 + b0·x)                        recalibrated ladder
p_opp  = sigmoid(a1 + b1·x + c1·z_opp_3pa)         plus plain opponent 3PA allowed
p_wo   = sigmoid(logit(p_opp) + d·z_opp_wo)        plus the wide-open twin on top
p_ref  = min(p_opp, mid)                           only with a two-sided quote under 5c wide
NO side = 1 − YES side
```

Final coefficients (all 4,555 eligible player-games through Dec 25) [V]: `a0 = −0.0505`, `b0 = 0.9002`;
`a1 = −0.0506`, `b1 = 0.9010`, `c1 = 0.0692`; `d = 0.0109`. A slope under 1 means the raw Poisson is too
confident at both ends. One SD of opponent allowance moves a 90% floor by about 0.6 points. The twin's
increment `d` is one sixth of that.

A row is `rated` only when the player has 5+ prior games, the opponent has 5+, projected minutes are 12+, and P
is inside the fit band. Unrated rows carry null probabilities, never an unfitted number.

---

## 5. Pipeline

### 5.1 Stage A — shot classes (`stage_a_shot_classes.jq`)

One ESPN summary in, one game row out: Pacific date, tip epoch, two team rows (`f` own counts, `al` allowed), and
one row per player with minutes: box line plus `t3, m3, s3, s3m, o3, pu3, c3`. Non-final games emit nothing.

### 5.2 Stage B — strictly prior features (`stage_b_asof_upcoming.jq`, `stage_b_history.jq`)

Upcoming mode reads one stream: game rows, a clock `{now, horizon_s}`, scoreboard files, the injury file.

```
G      = game rows with tip < now                       # a game that has not tipped is never read
slate  = regular-season events with now < tip <= now + horizon
for each slate game, each team:
    roster = players whose latest game on disk was for this team
             and falls inside the team's last 3 games on disk
    for each roster player: §4.2 features from all of his games in G
    coverage = {scheduled, missing, last_missing} over past events for the team
               (an event that tipped 3+ hours ago with no summary is missing)
    injury status by name; DraftKings total and spread passed through
```

History mode emits the same features for every played player-game from each player's second game on, using
only earlier dates, plus the outcome. It feeds the walk-forward fit.

### 5.3 Stage C — shadow rows (`stage_c_shadow_rows.jq`)

As-of rows plus a coefficient file, optionally a quotes file in forward-tracker layout
(`market, game_id, player, threshold, side, ask, bid, ticker, logged_at`). Emits player × rung × side rows with
§4.3 probabilities, flags and an audit status (§10). Every row is zero-weight.

### 5.4 Stage D — exact tier (`stage_d_exact_merge.jq`)

Merges normalised NBA Stats snapshots (§14) into the rows. A snapshot is used only if its `date_to` is before
the slate date **and** it was captured before tip; a later one is ignored and flagged
`EXACT_SNAPSHOT_NOT_ASOF`. With a valid snapshot the row gets `wo3a_freq_exact`, `wo3a_per36_exact`,
`opp_wo3a_allowed_exact`, `source = nba_stats_ptshot`, `is_true_tracking = true`. No probability reads these
fields; they are logged so the exact metric can be tested once enough dates exist.

---

## 6. Tests

All run with jq against the fixtures; the Python unittest file encodes the same checks plus parity with the
stored jq outputs.

| Test | Assertions | Result [V] |
|---|---|---|
| Stage A fixture (14 plays, 5 box athletes) | 10: date and tip; set / corner / transition / kick-out / pull-up counts; heave dropped; DNP and zero-minute players excluded; allowed mirrors for | 10 of 10 |
| Stage B fixture (2 past games, 1 future "canary" game, 6 events) | 17: hand-computed `mu3, wo_share, wo36, tpa36, wo_strict36`, three opponent indices; canary not read; only the slate game emitted; preseason excluded from coverage; injury join; tip after run time | 17 of 17 |
| Stage C fixture (4 players, 3 quotes) | 22: 48 unique legs; zero weight; YES rows on the protected series; YES + NO = 1; monotone ladder; hand-computed `p_base, p_opp, p_wo`; price anchor; wide quote; BP-59 flag; unrated rows null; injury block; Dabble line mapping | 22 of 22 |
| Stage D fixture (valid, leaking and opponent snapshots) | 9: exact values; leaking snapshot ignored and flagged; missing stays twin; still zero weight | 9 of 9 |
| Replay parity, Dec 21 | Upcoming-mode features vs history-mode features for the same player-games | 205 of 206 equal to 1e-9 on 17 fields |
| Leak counters | History rows whose last input date ≥ game date; upcoming rows whose last input tip ≥ run time | 0 and 0 |

Replay detail [V]: 217 players played on Dec 21 with a history row; the roster rule listed 262; 206 are in both
(95% of those who played). 56 listed players did not play (21%). The one mismatch is a player whose first game
for a new team was against his old one: the roster rule still listed him under the old team.

---

## 7. Walk-forward backtest of what the rows carry

Design: 4,555 eligible player-games, 39 dates. Eight burn-in dates, then six consecutive folds of five dates
(the last takes six). Each fold fits `a, b, c` and the offsets on all earlier dates only, standardises with
earlier-date means, and scores the next block. Rungs 1–6 inside the fit band: 14,669 rung rows on 31 test dates.
Errors are clustered by date. Only players who played are scored (see §15).

### 7.1 By fold [V]

| Fold | Test from | Train rows | Test rows | Hit | `p_opp` | Brier `p_base` | Brier `p_opp` |
|---|---|---|---|---|---|---|---|
| 0 | Nov 8 | 4,010 | 2,494 | 35.2% | 33.1% | 0.1556 | 0.1558 |
| 1 | Nov 13 | 6,504 | 2,533 | 34.3% | 34.1% | 0.1581 | 0.1580 |
| 2 | Dec 1 | 9,037 | 1,790 | 32.2% | 34.5% | 0.1522 | 0.1520 |
| 3 | Dec 6 | 10,827 | 1,988 | 32.2% | 34.3% | 0.1477 | 0.1479 |
| 4 | Dec 12 | 12,815 | 2,916 | 33.6% | 33.9% | 0.1488 | 0.1486 |
| 5 | Dec 17 | 15,731 | 2,948 | 34.6% | 33.9% | 0.1469 | 0.1466 |

Fitted slope 0.872–0.887 and opponent weight 0.042–0.064 in every fold: stable.

### 7.2 Calibration of `p_opp` (YES side) [V]

| Rated band | Rows | Mean rated | Hit rate |
|---|---|---|---|
| under 5% | 1,459 | 3.9% | 3.9% |
| 5–10% | 2,130 | 7.3% | 8.1% |
| 10–20% | 2,483 | 14.4% | 13.5% |
| 20–40% | 3,225 | 29.3% | 27.1% |
| 40–60% | 2,290 | 49.8% | 51.2% |
| 60–80% | 2,031 | 69.5% | 70.4% |
| 80–90% | 807 | 84.6% | 86.1% |
| 90–95% | 204 | 92.3% | 93.6% |
| 95%+ | 40 | 95.8% | 95.0% |

Largest gap 2.2 points (20–40% band). The 95%+ band has 40 rows on 22 dates: too few to certify a 96% floor.

### 7.3 By leg region [V]

Regions use the mean of `p_base` and `p_opp` so neither arm picks its own test set.

| Region | Rows | Hit (YES) | Raw Poisson | `p_base` | `p_opp` | Brier base → opp | Δ (z) |
|---|---|---|---|---|---|---|---|
| All | 14,669 | 33.8% | 33.8% | 33.9% | 33.9% | 0.1515 → 0.1514 | −0.00009 (−1.4) |
| YES floor 90%+ | 237 | 93.7% | 95.2% | 92.9% | 93.0% | 0.0600 → 0.0597 | −0.00030 (−1.9) |
| YES 80–90% | 807 | 86.4% | 88.0% | 84.7% | 84.7% | 0.1162 → 0.1162 | −0.00005 (−0.2) |
| Middle 20–80% | 7,555 | 46.0% | 47.2% | 46.4% | 46.4% | 0.2134 → 0.2133 | −0.00013 (−0.9) |
| NO 80–90% (YES 10–20%) | 2,488 | 13.8% | 12.3% | 14.4% | 14.4% | 0.1175 → 0.1174 | −0.00009 (−1.0) |
| NO ceiling 90%+ (YES ≤ 10%) | 3,582 | 6.3% | 4.5% | 6.0% | 6.0% | 0.0584 → 0.0584 | −0.00002 (−0.5) |

The recalibration is what matters: raw Poisson rates NO ceilings 95.5% when they hit 93.7%. The opponent term
never reaches z = −2.

### 7.4 Does the wide-open twin add anything? [V]

Each feature fitted as one extra weight on top of `p_opp`, earlier dates only. ΔBrier (z); negative is better.

| Feature on top of `p_opp` | All | YES 90%+ | YES 80–90% | NO ceiling 90%+ |
|---|---|---|---|---|
| `opp_wo_allowed` (twin of opponent wide-open allowed) | −0.00002 (−1.2) | 0.00000 (−0.2) | +0.00001 (+0.2) | 0.00000 (+0.6) |
| `opp_wo_share_allowed` | 0.00000 (−0.1) | −0.00003 (−0.9) | +0.00005 (+1.0) | +0.00001 (+0.6) |
| `wo36` (twin of wide-open 3PA per 36) | −0.00021 (−0.5) | +0.00030 (+0.7) | +0.00050 (+0.9) | −0.00033 (−3.0) |
| `wo_share` (twin of wide-open 3PA / 3PA) | −0.00056 (−1.9) | −0.00031 (−0.8) | −0.00078 (−1.8) | +0.00001 (+0.2) |
| `wo_strict36` | +0.00005 (+0.3) | +0.00008 (+0.5) | +0.00039 (+1.6) | −0.00006 (−1.7) |
| `wo36 × opp_wo_allowed` | −0.00001 (−0.4) | +0.00006 (+1.6) | −0.00003 (−0.5) | +0.00001 (+0.7) |
| Control: `tpa36` (plain attempts per 36) | −0.00093 (−1.2) | +0.00016 (+0.2) | −0.00052 (−0.7) | −0.00064 (−3.0) |

Reading:

- Opponent side: the twin adds nothing to plain opponent 3PA allowed. Swapped in as the single opponent term it
  is 0.00006 better (z = −1.3). This repeats CLA-141.
- Player side: the only cell past z = 2 is NO ceilings, and plain attempt volume does the same job at the same z.
  `wo36` and `tpa36` correlate 0.989. Head to head on NO ceilings the twin is **worse** than plain volume by
  0.00031 (z = +2.4).
- What that cell is: the ladder under-uses volume in the tail. NO ceilings on high-volume shooters bust 8.6% of
  the time against a rated 6.0% (1,264 rows); on low-volume shooters 3.5% against 5.9% (967 rows). That is a
  baseline dispersion defect, not an openness effect. §8.1 shows the market already prices it.

---

## 8. Real legs

### 8.1 Kalshi threes legs against the mid (plain `KXNBA3PT`, last pre-tip quote) [V]

3,420 legs in the panel; 2,695 join to an out-of-fold rated row; 2,573 have a quote under 4.5c wide. Dec 3–25,
15 dates. Probabilities come from the fold fitted before each date.

| Group | Legs | Hit | Ask | Mid | Shadow `p_opp` | Brier mid | Brier shadow (z vs mid) | Brier min(shadow, mid) | Brier production |
|---|---|---|---|---|---|---|---|---|---|
| YES, all | 812 | 81.5% | 81.0% | 80.1% | 78.5% | 0.1444 | 0.1491 (+3.1) | 0.1477 (+2.1) | 0.1443 |
| YES, mid 90%+ | 86 | 90.7% | 92.0% | 91.2% | 89.9% | 0.0853 | 0.0862 (+0.4) | 0.0855 | 0.0856 |
| YES, mid 80–90% | 332 | 88.6% | 85.6% | 84.8% | 83.1% | 0.0999 | 0.1019 (+0.9) | 0.1028 | 0.0994 |
| NO, all | 1,761 | 84.3% | 84.4% | 83.6% | 82.8% | 0.1246 | 0.1248 (+0.1) | 0.1248 | 0.1244 |
| NO, mid 90%+ | 518 | 94.4% | 94.0% | 93.2% | 91.5% | 0.0529 | 0.0535 (+0.3) | 0.0534 | 0.0526 |
| NO, mid 80–90% | 668 | 85.8% | 86.1% | 85.3% | 84.1% | 0.1204 | 0.1201 (−0.2) | 0.1202 | 0.1203 |

- The shadow ladder is a worse probability than the mid on YES legs and no better on NO legs. It must not rank,
  cap or veto anything. The production calibrated probability matches the mid.
- `p_wo` vs `p_opp` on these legs: ΔBrier between −0.00002 and +0.00010 in all six groups; never helps.
- YES legs at mid 90%+ split by whether the shadow also rates 90%+: 46 legs hit 91.3% (mid 91.5%) vs 40 legs
  hit 90.0% (mid 90.9%). The shadow floor flag does not separate winners.
- NO legs at 80c+ are refused by BP-59 (`research/live_snipe/preplacement_gate.py:160`,
  `NBA3PT_NO_VETO_PRICE = 0.80`, checked at lines 349–350 [R, this session]), so the two NO rows above 80% are
  information, not candidates.

Hit minus mid by flag tercile (points ± date-clustered SE):

| Legs | Flag | Low tercile | Middle | High tercile |
|---|---|---|---|---|
| YES, mid 85%+ (251) | `opp_3pa_allowed` | +4.5 ± 3.9 (87) | +6.3 ± 2.1 (79) | +0.6 ± 3.4 (85) |
| YES, mid 85%+ | `opp_wo_allowed` | +5.2 ± 3.3 (98) | +5.8 ± 2.9 (54) | +1.2 ± 3.2 (99) |
| YES, mid 85%+ | `wo36` | −0.4 ± 3.7 (68) | +4.2 ± 2.2 (54) | +5.7 ± 2.2 (129) |
| NO, mid 90%+ (518) | `opp_3pa_allowed` | −0.3 ± 1.7 (212) | +4.3 ± 1.0 (153) | +0.3 ± 2.7 (153) |
| NO, mid 90%+ | `wo36` | −0.9 ± 2.0 (143) | +0.9 ± 1.7 (168) | +3.0 ± 1.6 (207) |

A leaky perimeter defence does not help YES floors (+0.6 against +4.5 for stingy: wrong sign for the catalog's
idea). High-volume shooters' NO ceilings out-hit the mid by 3.0 points, the opposite of the box effect in §7.4:
the market over-corrects for volume if anything. High-volume YES floors out-hit by 5.7 ± 2.2; high minus low is
6.2 ± 4.3 (z = 1.4).

### 8.2 Placed protected threes legs (`KXNBA3PTPROT`) [V]

The full pipeline was replayed for the Dec 21, 22, 23 and 25 slates: clock set 60 seconds before each date's
first tip, coefficients from fold 5 (fitted on dates before Dec 17), no injury file (none is archived as-of).
10,380 shadow rows. Ledger legs are joined on the ticker's date, player code and rung.

102 unique tickers; 99 graded (hit 86.9%, ask 87.1%); 92 join to a rated row. Seven do not: five share an
initial-plus-surname code with another player on the slate, two carry a suffix in the ticker code. All seven hit.

| Group | Legs | Hit | Ask | Production `cal_p` | Shadow `p_opp` | Brier ask | Brier shadow |
|---|---|---|---|---|---|---|---|
| All rated | 92 | 85.9% | 87.0% | 86.2% | 83.2% | 0.1145 | 0.1196 |
| Shadow rates 90%+ | 12 | 100% | 93.8% | 93.1% | 92.2% | 0.0040 | 0.0063 |
| Shadow 80–90% | 53 | 84.9% | 88.3% | 87.3% | 85.5% | 0.1280 | 0.1300 |
| Shadow under 80% | 27 | 81.5% | 81.4% | 80.9% | 74.8% | 0.1372 | 0.1495 |
| Rung 1+ | 78 | 88.5% | 87.5% | 86.6% | 84.0% | 0.0979 | 0.1003 |
| Rung 2+ and up | 14 | 71.4% | 84.3% | 83.7% | 78.8% | 0.2069 | 0.2268 |
| Ask 90c+ (rated) | 36 | 91.7% | 92.6% | 91.2% | 88.2% | 0.0753 | 0.0771 |
| Team's latest game missing at replay | 17 | 88.2% | 87.6% | 86.2% | 85.9% | 0.0968 | 0.1031 |
| Team box current | 75 | 85.3% | 86.9% | 86.1% | 82.6% | 0.1185 | 0.1233 |

| Flag split | Legs | Hit | Ask |
|---|---|---|---|
| Opponent 3PA allowed: stingy / middle / leaky | 34 / 12 / 46 | 88.2% / 91.7% / 82.6% | 87.0% / 87.9% / 86.7% |
| `wo36`: low / middle / high | 24 / 22 / 46 | 79.2% / 77.3% / 93.5% | 88.3% / 87.0% / 86.3% |

- The ask out-predicts the shadow ladder here too, and the ladder runs 2.7 points low.
- Opponent allowance again points the wrong way for floors (leaky 82.6% vs stingy 88.2%). No veto.
- The volume split is the one result with any size: high 43 of 46 against 36 of 46 for the rest, a 15.2-point
  gap at similar asks. Naive standard error 7.1 points (z ≈ 2.1) before allowing for four dates and for this
  being one of about a dozen splits read off two tables. §8.1 shows the same sign at a third of the size. It is
  recorded as a forward test (§13), not a finding. Because `wo36` is 0.989-correlated with plain attempts per 36,
  a pass would promote a **volume** flag, not NBA-04.
- Rung 2+ protected legs hit 10 of 14 at an 84c ask. Fourteen legs prove nothing; it matches the CLA-215 note
  that protected legs priced under 90c run short.

### 8.3 Dabble threes legs [V]

196 graded threes legs; 96 join to an out-of-fold rated row (the rest fall in games without a summary or fail
eligibility); 83 carry the slip's own probability.

| Measure | Value |
|---|---|
| Hit rate; slip probability; shadow `p_opp` (83 legs, 13 dates) | 61.4%; 63.3%; 62.1% |
| Brier, slip vs shadow | 0.2354 vs 0.2377 (Δ +0.0024, z = +0.3) |
| Less legs (63) / More legs (20) hit | 61.9% / 60.0% |
| Top vs bottom third by shadow probability (32 each) | 68.8% vs 46.9% |
| Top vs bottom third by slip probability (27 each) | 63.0% vs 55.6% |
| Less legs by opponent 3PA allowed: stingy / middle / leaky | 61.5% (13) / 61.5% (26) / 63.6% (33) |
| Shadow rates 70%+ | 15 legs, 73.3% |

No Brier difference. The shadow ladder orders these legs a little better than the slip's own number, on 32 legs
per group: not evidence. The opponent flag is flat. Threes legs sit near 62%, far from what a 16-leg slip
needs, and the builder already treats NBA threes Less as a chronic leak market
(`research/dabble_tracking/build_dabble16_v2.py:15, 533–534` [R]).

---

## 9. Dec 27 shadow run [V]

Generated 2026-12-27 14:02:55 UTC (6:02 AM PT). First tip 20:30 UTC (12:30 PM PT). Coefficients: final fit,
data through Dec 25.

| Item | Count |
|---|---|
| Rows / players / games | 3,756 / 313 / 12 |
| Rated rows | 1,966 |
| Audit status INFO / WARN / BLOCK_INJ_OUT | 46 / 3,458 / 252 |
| `STALE_BOX_TEAM` (team's latest game has no summary) | 3,132 rows, 20 of 24 teams |
| `COVERAGE_GAP_TEAM` (over 25% of the team's games missing) | 2,712 rows |
| `INJ_OUT` / `INJ_LISTED` | 252 rows (21 players) / 204 rows (17 players) |
| `LOW_MINUTES` / `LOW_SAMPLE_PLAYER` / `OUT_OF_FIT_BAND` | 744 / 192 / 1,514 |
| `YES_FLOOR_90` / `NO_CEILING_90` | 23 / 242 |
| `NO_QUOTE` | 3,756 (no Dec 27 quotes on disk) |
| Rows with non-zero shift, stake or `promoted` | 0 |

Teams on the slate are missing 6–10 of their 29–34 scheduled games; the latest box is Dec 20 or 21 for 20 teams
and Dec 25 for four (DEN, GS, MIN, OKC). The WARN count is the pipeline working: these rows are six days stale.

Rows rated 90%+ on the YES side (display only; none is a recommendation, and none is priced):

| Player | Game | Rung | `p_base` | `p_opp` | `wo36` | `z_opp_3pa` | Status |
|---|---|---|---|---|---|---|---|
| Desmond Bane | ORL vs MIL | 1+ | 96.4% | 96.7% | 5.03 | +1.28 | WARN (stale) |
| Klay Thompson | MIA vs CHA | 1+ | 96.3% | 96.1% | 7.87 | −0.91 | WARN (stale) |
| Bones Hyland | MIN at GS | 1+ | 95.3% | 95.3% | 4.83 | +0.13 | BLOCK (Out) |
| Toumani Camara | POR at DET | 1+ | 95.2% | 94.8% | 6.23 | −1.36 | WARN (stale) |
| Grayson Allen | CHA at MIA | 1+ | 94.4% | 94.7% | 5.68 | +0.89 | WARN (day-to-day) |
| Tristan da Silva | ORL vs MIL | 1+ | 94.1% | 94.6% | 7.27 | +1.28 | WARN (stale) |
| Luka Doncic | LAL vs MEM | 2+ | 94.5% | 94.5% | 4.07 | +0.06 | WARN (day-to-day) |
| Mikel Brown Jr. | BKN at NY | 1+ | 93.4% | 94.0% | 3.82 | +1.46 | WARN (stale) |
| Jamal Murray | DEN vs IND | 1+ | 93.5% | 93.8% | 2.78 | +0.58 | WARN (coverage gap) |
| Duncan Robinson | DET vs POR | 1+ | 94.1% | 93.6% | 5.74 | −1.34 | WARN (stale) |
| Nickeil Alexander-Walker | ATL at SA | 1+ | 93.8% | 92.9% | 6.14 | −1.95 | WARN (stale) |
| 12 more between 90.5% and 92.2% | | | | | | | 11 WARN, 1 BLOCK (Landry Shamet, Out) |

The opponent term moves these floors by at most 1.4 points (Fred VanVleet, 89.3% → 90.7% against OKC's index of
+2.18). The twin moves them by at most 0.2 more.

---

## 10. Shadow-output schema (`cla231.nba04.v1`)

One JSON object per line; one line per player × rung × side; 79 keys. File
`shadow_nba04_<slate_date>.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `feature_set`, `mode` | string | `cla231.nba04.v1`, `nba04_wide_open_3pa`, `shadow` |
| `generated_at_utc`, `data_through` | string | run time; last game date behind the coefficients |
| `sport`, `slate_date`, `game_id`, `tip_utc` | string | `NBA`; Pacific date; ESPN event id; always after `generated_at_utc` |
| `team`, `opponent`, `home_away` | string | ESPN abbreviations |
| `player_id`, `player_name`, `player_key` | string | ESPN id; display name; lowercase letters only |
| `market`, `rung`, `line_equiv`, `side`, `dabble_side` | string, int, float, string, string | `player_threes`; k; k − 0.5; `yes` (at least k) or `no`; `more` / `less` |
| `leg_key` | string | `NBA\|player_threes\|<player_id>\|<rung>\|<side>`; unique |
| `kalshi_series`, `prot_required`, `kalshi_ticker` | string, bool, string or null | YES rows: `KXNBA3PTPROT`, true. NO rows: `KXNBA3PT`, false. Ticker only when a quote row supplied it |
| `source`, `is_true_tracking` | string, bool | `espn_pbp_twin`, false; stage D sets `nba_stats_ptshot`, true |
| `wo3a_freq_exact`, `wo3a_per36_exact`, `opp_wo3a_allowed_exact`, `exact_date_to` | float or null | the catalog metric; null until stage D has a valid snapshot |
| `prior_games`, `prior_min`, `prior_3pa`, `player_last_game` | number, string | sample behind the player features |
| `proj_min`, `mu3` | float | §4.2 |
| `wo_share`, `wo_strict_share`, `pullup_share`, `wo36`, `wo_strict36`, `tpa36`, `fg3_shrunk` | float | §4.2 |
| `opp_prior_games`, `opp_wo_allowed`, `opp_3pa_allowed`, `opp_wo_share_allowed` | number | §4.2 |
| `z_opp_3pa`, `z_opp_wo`, `z_wo36` | float | standardised features |
| `rated` | bool | sample, minutes and fit-band conditions all met |
| `p_poisson`, `p_base`, `p_opp`, `p_wo` | float or null | §4.3, for this side; null when not rated |
| `ask`, `bid`, `mid`, `quote_width`, `quote_ok`, `quote_ts` | float or null, bool, string | quote for this side; `quote_ok` = two-sided and under 5c wide |
| `p_ref`, `gap_to_ask` | float or null | lower of `p_opp` and mid (tight quotes only); `p_opp − ask` |
| `injury_status`, `injury_ts` | string | ESPN status by name; snapshot time |
| `team_games_sched`, `team_games_missing`, `team_last_game_missing`, `opp_games_missing` | int, bool | summary coverage |
| `dk_total`, `dk_spread` | float, string | scoreboard pass-through |
| `flags` | array | below |
| `applies_to` | array | `["player_threes"]` |
| `promoted`, `action`, `p_shift`, `stake_delta_usd` | bool, string, number, number | `false`, `NONE`, `0`, `0` on every row |
| `audit_status` | string | `INFO`, `WARN` or `BLOCK_INJ_OUT` |
| `outcome`, `graded_utc` | int, string or null | filled after settlement in a copy |

| Flag | Condition | Status effect |
|---|---|---|
| `LOW_SAMPLE_PLAYER`, `LOW_SAMPLE_OPP`, `LOW_MINUTES` | under 5 prior games; opponent under 5; projected minutes under 12 | WARN; row unrated |
| `OUT_OF_FIT_BAND` | Poisson tail outside 2–98% | WARN; row unrated |
| `INJ_OUT` / `INJ_LISTED` | status `Out` / any other listing | BLOCK / WARN |
| `STALE_BOX_TEAM`, `STALE_BOX_OPP` | latest past game has no summary | WARN (team) / none (opponent) |
| `COVERAGE_GAP_TEAM` | over 25% of the team's past games missing | WARN |
| `OPP_3PA_LEAKY` / `OPP_3PA_STINGY` | `z_opp_3pa > 0.43` / `≤ −0.43` | none (display) |
| `WO_VOLUME_HIGH` | `z_wo36 > 0.43` (today: `wo36 > 4.35`) | none (display; forward test §13) |
| `PROT_REQUIRED` | YES side | none; restates the rule |
| `YES_FLOOR_90` / `NO_CEILING_90` | rated and `p_opp ≥ 0.90` on that side | none (display) |
| `BP59_NO_REFUSED` / `BP59_NO_LIKELY_REFUSED` | NO side with ask or mid at 80c+ / no quote and `p_opp ≥ 0.80` | none; the gate refuses these |
| `NO_QUOTE` / `WIDE_QUOTE` | no quote row / one-sided or 5c+ wide | none / WARN |
| `EXACT_MISSING`, `EXACT_SNAPSHOT_NOT_ASOF` | stage D only | none |

---

## 11. How each consumer reads it

`ShadowIndex` in the Python port implements the lookups. A lookup that finds nothing returns "no row", and "no
row" is never a pass. Hook locations were checked against the working tree at about 6:23 AM PT on Dec 27 [R].

**Kalshi parlay builder.** Keys: `(game_id, player_key, rung, side)` from a forward-tracker row, or a ticker
(`for_kalshi_ticker`: date token, first-initial-plus-surname code, trailing rung).

- Read-only. `p_shift` is 0 and `stake_delta_usd` is $0; nothing is added to a probability or a stake.
- A YES threes leg resolves only through a `KXNBA3PTPROT` ticker. `for_kalshi_ticker` returns nothing for a YES
  leg on the plain series. Protected Picks stays enabled on every parlay.
- Exposure cap: when a rung is at its cap, `swap_candidates(leg_key)` returns other players' rows on the same
  side with `p_opp` at least as high, never another rung of the capped player:

```
cands = rows where side == capped.side and player_id != capped.player_id
              and rated and audit_status != "BLOCK_INJ_OUT" and p_opp >= capped.p_opp
rank by the builder's own probability; if none, add no threes leg
```

- NO rows at 80c+ are flagged because BP-59 refuses them; the feed does not re-open that market.

**Dabble 16-leg builder** (`research/dabble_tracking/build_dabble16_v2.py`: `DABBLE_SPORTS` line 65 includes
`nba`; `N_LEGS = 16` line 79; `N_BACKUPS = 6` line 80; `norm` line 126; `player_threes` markets lines 84–88).
Key: slate date, folded player name, line, side (`more 1.5` → YES row at rung 2; `less 1.5` → NO row at rung 2).
Use `for_dabble_leg`, which folds diacritics; `player_key` does not. The slip stays at exactly 16 legs: the feed
never adds or removes one, and a leg dropped for another reason is refilled from the builder's backups. Log
`p_opp`, `z_wo36`, `z_opp_3pa` and `flags` beside any threes leg the builder already chose. Do not rank by
`p_opp` (§8.3).

**Pre-bet audit** (`research/preflight/prebet_audit.py`: `_RANK` line 76; `PLAYER_PROP_SERIES` lines 92–93 list
`KXNBA3PT`; `load_context` line 736; `_lookup_game_state` line 767). `audit_line(row)` returns status, reasons,
`p_base`, `p_opp`, `p_ref`, `ask`, `gap_to_ask`, `wo36`, the exact field and a zero shift. Print beside a threes leg:

- `BLOCK_INJ_OUT`: the player is listed Out in the feed's injury snapshot.
- `WARN` with reasons; the useful ones are `STALE_BOX_TEAM`, `COVERAGE_GAP_TEAM`, `INJ_LISTED`, `WIDE_QUOTE`.
- `NO_ROW`: uncovered. Not a pass, and not `UNVERIFIED` either: the feed is optional and does not move the
  audit's own status rank.

**Post-mortem.** After settlement write `outcome` and `graded_utc` into a copy; never rewrite a feature. For a
missed threes leg the row shows whether it was a rung 2+ leg, a low-volume shooter, a stale box, or unrated.

---

## 12. Thresholds

| Item | Value | Basis |
|---|---|---|
| Player / opponent minimum history | 5 games each | as in CLA-141; walk-forward here |
| Minimum projected minutes | 12 | walk-forward here |
| Fit band | Poisson tail in 2–98% | fit rows |
| Shrinkage: share / per-minute / accuracy / team games / team share | 10 3PA / 100 min / 30 3PA / 5 games / 100 3PA | CLA-141 §3.2, unchanged |
| Corner | `y ≤ 9` | CLA-142 geometry |
| Transition / kick-out window | 7 s / 5 s | CLA-141 |
| Roster rule | latest game for the team, inside its last 3 games on disk | 95% recall, 79% precision on Dec 21 |
| Tercile flags | `z > 0.43` / `≤ −0.43` | upper and lower thirds |
| Tight quote | two-sided, under 5c | CLA-125 |
| Stale box grace | 3 hours after tip | operating choice, not tested |
| Coverage gap | over 25% of past games missing | operating choice, not tested |
| BP-59 flag | 80c | `preplacement_gate.py:160` |
| Probability shift; stake change | 0; $0 | this report |

---

## 13. Promotion criteria

Nothing is promoted now. All of the following must hold before any row may carry a non-zero `p_shift`.

1. **Code.** The Python port passes its 29 tests and reproduces `shadow_nba04_2026-12-27.jsonl` from the same
   inputs and clock to five decimal places.
2. **Data.** Summary coverage at 95%+ of scheduled games for four straight weeks, and no team with its latest
   game missing at run time on at least 90% of slates. Today's figures are 74% and 4 of 24 teams.
3. **Coverage of legs.** For four straight weeks 95%+ of Kalshi threes tickers resolve to a row, and no row has
   a tip at or before its run time.
4. **Market.** On at least 1,500 out-of-sample real legs over 25+ dates, quotes under 5c, the candidate
   probability lowers Brier against the mid with a date-clustered z of −2.5 or better. The current figure is
   +3.1 the wrong way on 812 YES legs.
5. **Exact metric.** For NBA-04 itself: stage D rows on 25+ dates, and the exact field beats both the twin and
   plain `tpa36` / `opp_3pa_allowed` in a paired Brier test at z ≤ −2.
6. **Shadow time.** At least 30 slate dates logged with `p_shift` at 0.

**Pre-registered forward test F1 (volume flag on protected floors).** One cell, fixed now:

- Legs: `KXNBA3PTPROT` YES, rung 1+, placed or tracked, last pre-tip ask 0.80–0.95, team box current
  (no `STALE_BOX_TEAM`), from Dec 28 2026 to the end of the 2026-27 regular season.
- Arms: `WO_VOLUME_HIGH` (`z_wo36 > 0.43` under the coefficient file in force) against the rest.
- Pass: hit minus ask at least 5 points higher in the flagged arm, date-clustered z ≥ 2.5, 300+ legs per arm
  over 30+ dates, same sign in both halves by date.
- Control: repeat with `tpa36` in place of `wo36`. If the control does as well (paired difference inside one
  standard error), any action is a **volume** preference for protected floors and NBA-04 is closed as rejected.
- Action if passed: prefer flagged players when choosing between protected threes floors, and when a rung is
  capped take a flagged different player. Never a tighter rung, never a plain-series YES.
- Fail and close: gap under 2 points or wrong sign at 300 legs per arm. At about 25 protected threes legs per
  slate date (99 over four dates) that is roughly 25–30 slate dates.

**Reject triggers (any one):** F1 fails; the exact field fails criterion 5; or the opponent term stays inside
±0.00010 Brier against the mid after 1,500 legs.

---

## 14. Exact tier: collection contract

Stage D reads normalised JSONL, one row per player (or team) per snapshot:

```
{"src":"nba_stats_ptshot","date_to":"YYYY-MM-DD","captured_at_utc":"...Z","player_name":"...","team":"...",
 "gp":10,"fg3a_wide_open":24,"fg3m_wide_open":10,"fg3a_total":60,"min_total":300}
{"src":"nba_stats_oppptshot","date_to":"YYYY-MM-DD","captured_at_utc":"...Z","team":"BBB","gp":10,
 "fg3a_wide_open":180,"fg3m_wide_open":70}
```

Rules that make a snapshot usable: `date_to` strictly before the slate date; `captured_at_utc` before tip; totals,
not per-game; one pull per slate morning with `DateTo` = yesterday, stored and never overwritten. A season-to-date
pull made later and joined to earlier games is a leak (CLA-142 measured a fake gain at t ≈ −2.9 from exactly that).

Source per the catalog line [R]: NBA Stats `leaguedashplayerptshot` with
`CloseDefDistRange=6+ Feet - Wide Open` for the player counts. From memory of the public endpoint, not checked
in this session (web access is withheld from the runner) [U]: the same call without the range gives total 3PA;
`leaguedashoppptshot` gives the opponent-allowed version; minutes come from `leaguedashplayerstats`; and
`FG3A_FREQUENCY` in a filtered response is a share of all field-goal attempts, so wide-open share of threes must
be computed from two pulls as stage D does. Confirm header names on the first real pull before trusting the
adapter. Collection is a data-engineering task outside this brief; nothing here fetches anything.

---

## 15. Limitations

- **Python never ran.** The port mirrors the jq programs and has parity tests, but until they pass it is
  unverified code. The saved `.jq` files were transcribed from the commands that ran and cannot be executed
  with `jq -f` here; the outputs on disk are from the pasted commands.
- **The metric is a twin.** Set-jumper threes are not "closest defender 6+ ft". ESPN label shares drift by
  season (CLA-141), so thresholds are z-scores inside one season, not fixed shares.
- **One partial season.** 344 of 466 games, 31 test dates; real-leg tests cover 15 dates and the protected-leg
  replay four. Date clusters are few, so z-values near 2 are weak.
- **Played-only scoring.** The box walk-forward scores players who played. A late scratch is a void on Dabble
  and a miss risk on Kalshi; that risk is not in `p_opp`.
- **No minutes or injury model.** `proj_min` is a five-game mean (mean absolute error 4.7 minutes). The
  production model has real projections and scores better (§8.1). `p_opp` is a reference, not a rival.
- **Replays have no as-of injury file** and use last pre-tip quotes on Dec 21 only as a join demonstration
  (300 of 305 quote rows attached, 285 tight, 282 with `p_ref`, 144 NO rows flagged for BP-59).
- **Roster rule.** A traded player is listed under his old team until he plays; a player back from a long
  absence gets no row (11 of 217 on Dec 21).
- **Ticker codes collide** for players sharing initial and surname (5 of 99 ledger legs). The ticker lookup
  drops both rather than guess; the tracker-row lookup by game and full name is unaffected.
- **Multiple comparisons.** §8 reads about a dozen tercile splits. The volume split in §8.2 is the largest of
  them; that is why it is a forward test and not a rule.
- **Slate date** is a fixed UTC−8 offset.

---

## 16. Reproduce

From the repo root; `<...>` means paste the body of the named `.jq` file between single quotes (`jq -f` is
refused in this runner). Paths are relative to `research/claude_architect/reports/CLA-231_scripts/`.

```
cat data/raw/nba_v2/summary/*.json | jq -c '<stage_a_shot_classes.jq>' > ga231.jsonl
jq -s -c '<stage_b_history.jq>' ga231.jsonl > feat231.jsonl
#   fit: README "walk-forward fit" -> wf231_v2.json ; jq -c '.final' wf231_v2.json > coef231.json
jq -n -c '{now: (now | floor), horizon_s: 86400}' > clock_run.json
cat ga231.jsonl clock_run.json data/raw/nba_v2/scoreboard/2026-1*.json data/raw/nba_v2/injuries/2026-12-28_T0001.json \
  | jq -n -c '<stage_b_asof_upcoming.jq>' > asof_upcoming.jsonl
cat asof_upcoming.jsonl coef231.json | jq -n -c '<stage_c_shadow_rows.jq>' > shadow_nba04_2026-12-27.jsonl
cat tests/fixture_c_inputs.jsonl | jq -n -c '<stage_c_shadow_rows.jq>'      # compare with tests/expected_c.jsonl
python3 -m unittest test_cla231_wide_open_3pa -v                             # not yet run anywhere
python3 cla231_wide_open_3pa.py --coef coef231.json --injuries <file> --out shadow_nba04_<date>.jsonl
```

Session facts: about 35 minutes of wall clock; jq only; two background fits of about two minutes each.
