# CLA-247 — Implementation prototype: offensive-zone start %

**Worker:** Claude Architect (Worker 7) · **Run:** 2026-12-27, from 7:17 AM PT (about 35 minutes) · **Catalog item:** NHL-09 in `research/discovery/niche_micro_stats_catalog.md`
**Builds on:** CLA-157 (walk-forward validation of the same feature, verdict "reject, log only").
**Scope:** NHL only. Offensive-zone starts exist in no other core sport, and no other sport was touched.
**Status:** research prototype and shadow feed. No production file was edited, no order or RFQ was sent, no database was opened, nothing was committed or pushed.

---

## 1. Outcome

**The prototype runs end to end and the feature stays shadow-only.** Five jq stages turn play-by-play on disk into a per-skater zone-start index, a pre-game shadow feed, a leg annotation for the parlay builder, the Dabble builder and the pre-bet audit, and a graded post-mortem. They reproduce CLA-157's counts exactly and its index at r = 0.998. Tonight's feed (Dec 27, 323 skaters, 7 games) and the Dec 26 feed, annotation and post-mortem are written beside this report.

**The one unseen slate does not support promoting anything.** Dec 26 is the only slate played since CLA-157's data ended. On it:

| Watch item from CLA-157 | Before Dec 26 (the window CLA-157 saw) | Dec 26 (unseen) | Reading |
|---|---|---|---|
| S1: Kalshi points NO at 90c+, tight quote, on a low-index forward | Dec 3–21: 92 legs, hit 87.0% at a 92.2c ask: −5.3 ± 2.1 points | 16 legs, 15 hit (93.8%) at 92.5c: +1.3 | Did not repeat. An expanding haircut learned on earlier dates makes Brier worse by 0.0009 ± 0.0033 over Dec 8–26 |
| S2: production 90%+ shots floors on low-index skaters beat their claim | Nov 8–Dec 22: 261 legs, +2.2 ± 1.5 (model-relative) | 13 legs, 11 hit (84.6%) against a 92.1% claim | Did not repeat; 13 legs decide nothing |
| S3: home side with a zone-share edge rarely loses by 3+ | Nov 8–Dec 22: 111 games, 8.1% against 12.9% implied (CLA-157's figure, not recomputed) | 3 flagged games, none lost by 3+; nor did any of the other 8 home sides | No information |

In dollars, a $100 stake on the average S1-flagged leg returned $95.34 in expectation across all 15 dates, $98.50 on the eight dates after Dec 9, and $101.35 on Dec 26. The loss sits in the week of Dec 3–9, as CLA-157 found.

**Two defects in the CLA-157 shadow specification surfaced when it was run, and both are fixed here.**

1. The S2 flag as written ("index tercile 0") selects 30 of 783 production shots floors (3.8%), not the 275-leg cell the evidence came from. That evidence used thirds among floor legs, whose lower cut sits at +0.052 because floor skaters are sheltered scorers. The feed now carries a second flag at that cut.
2. The index used a position mean taken over "skaters playing that date", which makes a skater's value depend on which other teams play and on a dressed list nobody has before the game. The prototype uses the league-wide as-of mean. Tercile agreement with CLA-157 is 97.2%.

**What did not run:** the Python port (`ozs_shadow.py`) and its unit tests. Every `python3` form is refused in this runner. All numbers in this report come from the jq stages; the port mirrors them and its tests assert equality with jq outputs on fixtures (section 7.3).

**Recommended next steps, in order**

1. Run `python3 -m unittest test_ozs_shadow -v` in `CLA-247_scripts/` on a machine that allows Python. Nothing else should use the port until it passes.
2. Restore a nightly play-by-play pull. Play-by-play on disk ends Dec 22, so 114 of tonight's 323 rows carry `STALE_STATE` (five teams played Dec 26). This is the only dependency the feed has that production does not already satisfy.
3. Let the pre-bet audit print `audit_note` for NHL skater legs and let the post-mortem group misses by `ozs_label`. Neither changes a probability, a stake or a leg.
4. Leave the placer, the gate, the Protected-floor selector, the NO-ceiling selector, the boosters and the Dabble engine untouched. Re-score S1 when 200 new flagged legs exist (about four weeks at 7 per slate).

No standing rule changes. Protected Picks stay enabled on every Kalshi parlay, *PROT stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a ceiling rung at its exposure cap is replaced by a different player, never by a tighter rung. The feed gives no ranking for that replacement, because the index does not rank legs (section 9).

---

## 2. What ran, what did not, and what was not re-tested

| Item | Status |
|---|---|
| Stages 1–5 (`stage1_faceoffs.jq` … `stage5_leg_annotate.jq`) on real files | Ran. `jq -f` is refused, so each one-line body was pasted inline; the `.jq` files are those bodies |
| Stages 1–5 on synthetic fixtures, saved as goldens in `tests/` | Ran (section 7.2) |
| Analysis programs behind sections 7 and 8 | Ran; outputs saved as `res_*.json` |
| `ozs_shadow.py`, `test_ozs_shadow.py` | Written, **not executed** |
| Parquet, SQLite, network | None read or opened |
| Right-tail breakouts, tail totals, Dabble leg accuracy | **Not re-tested.** CLA-157 found nothing on 9,592 tail legs, 324 games and 359 Dabble legs, and no new data exists for them except one slate. Its nulls stand |
| Shots-on-goal legs against a price | Still impossible: every NHL line in the tracker is `KXNHLPTS`. Shots results below are against the production model only |

Elapsed time is from `date`. The fixtures, goldens and the Python port were written by a forked copy of this session working from the same stage files; its outputs were checked as described in section 7.

---

## 3. Data

| Source | Coverage | Used for |
|---|---|---|
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | 600 games, Sep 29–Dec 22, 2026 | Stage 1: faceoff zones, event participants, dressed skaters (`rosterSpots`) |
| `research/freebuff_runs/ext007_work/cache/moneypuck_skaters_2025.csv` | 940 skaters, five-on-five rows, 2025-26 | Prior-season zone starts (columns 70–71), the shrinkage target |
| `data/predictions/nhl_2026-12-26.json`, `nhl_2026-12-27.json` | 491 and 323 roster candidates; stamped 03:33 UTC Dec 26 and 08:00 UTC Dec 27 | Stage 3: who to write rows for; production shots and points distributions |
| `data/raw/nhl_v2/schedule/2026-12-2[4-7].json` | One week from each file date | Stage 3: opponent, home flag, start time, games missing from the state |
| `data/raw/nhl_box/2026020601…611.json` | The 11 games of Dec 26 | Stage 4: shots, points, ice time, final score |
| `research/forward_tracker/log.jsonl` | 1,337 rows, 299 Kalshi `KXNHLPTS` legs for Dec 26 | Stage 5 input; last pre-game quote per leg (median 166 minutes before the start, range 46–705) |
| `data/real_kalshi_combos.jsonl` | 12 placed combo tickets holding 21 NHL legs on Dec 26 | Annotation and grading of placed legs |
| CLA-157 extracts (`zs_games.jsonl`, `zs_idx.jsonl`, `kl157.jsonl`, `pl157.jsonl`, `legs157.jsonl`) | 600 games; 2,136 Kalshi legs Dec 3–21; 113,535 production rung legs | Parity checks and the replication in section 8 |

Not on disk: play-by-play after Dec 22 (the Dec 26 games have box scores only), shift charts, the NHL Edge zone-time endpoint. No games were played Dec 23–25, so a state built from games through Dec 22 is the complete as-of state for the Dec 26 slate. It is one slate short for Dec 27.

The tracker holds no `KXNHLPTS` legs for Dec 22 and `results.jsonl` has no graded Dec 26 rows, so Dec 26 legs were graded here from box-score points. Seven legs on skaters who did not play are excluded.

---

## 4. Feature definitions

**Faceoff zone.** Each faceoff's `zoneCode` is written from the winner's side (`eventOwnerTeamId`). It is converted to the home side's view (O and D swapped when the away team wins) and swapped again for an away skater.

**Twin credit (stage 1).** Shift charts are not on disk, so on-ice presence is sampled through events. After each faceoff a skater is credited once, in the zone seen from his own team, if he is named in any event from the faceoff itself up to 40 seconds later and before the next faceoff. Named means faceoff taker, shooter, scorer, assister, blocker, hitter, player hit, giveaway or takeaway player, penalty taker or drawer. Five-on-five faceoffs (`situationCode` 1551) feed `o`, `d`, `n`; other strengths feed `xo`, `xd` and are not used by the index. Shootout plays are dropped. Every dressed skater gets a row, with zeros if never named.

**As-of state (stage 2).** Sums over final games dated strictly before the cutoff date: per skater `g` (games dressed), `o`, `d`, `n`, `xo`, `xd`, `fo`, `fd` (five-on-five faceoffs taken by zone), last team, last position group, last game date; per team the exact five-on-five faceoff counts by zone, games, last game date. Position group is `D` for defencemen and `F` otherwise.

**Index (stage 3).**

```
n          = o + d
rel_twin   = o / n − league_mean_twin[pos]          (0 when n = 0)
rel_prior  = prior_oz / (prior_oz + prior_dz) − league_mean_prior[pos]
             (null unless prior_oz + prior_dz >= 40)
ozs_idx    = n/(n+30) · rel_twin + 30/(n+30) · (rel_prior or 0)
             (null when n = 0 and rel_prior is null, or under the leak guard)
tercile    = 0 if ozs_idx < −0.033, 1 if ozs_idx < +0.057, else 2
```

`league_mean_twin[pos]` is the pooled share `sum(o) / sum(o + d)` over every skater of that position group in the state; `league_mean_prior[pos]` is the same over those skaters' prior-season rows. At the Dec 26 cutoff they are 0.5103 (F) and 0.5728 (D) for the twin and 0.5311 (F) and 0.4696 (D) for the prior. The nine-point gap between the two defence means is why the index is position-relative: defencemen are named in more offensive-zone events than defensive-zone ones.

The window (40 s), shrinkage (30 counts), prior minimum (40 starts) and tercile cuts (−0.033, +0.057) are CLA-157's, unchanged. The tercile is taken on the unrounded index; printed values are rounded to four decimals by `floor(x·10⁴ + 0.5) / 10⁴`, written that way so the Python port cannot differ by rounding mode.

**Team fields.** `team_oz_share` and `opp_oz_share` are each team's offensive share of its five-on-five end-zone faceoffs (null under five games). `team_edge` is the difference, from the skater's side.

**Flags** (all false when the index is null):

| Flag | Rule | Watch |
|---|---|---|
| `flag_low_ozs_points_no_watch` | Forward and tercile 0 | S1 base. The price conditions are applied in stage 5 |
| `flag_low_ozs_sog_floor_note` | Tercile 0 | S2 as CLA-157 wrote it; kept for continuity, nearly empty on floors |
| `flag_low_ozs_sog_floor_rel` | A production shots floor exists and `ozs_idx` < +0.052 | S2 as the evidence defined it (section 8.2) |
| `flag_home_edge_watch` | Home skater and `team_edge` ≥ +0.017 | S3 |

**Status codes.** `OK`; `THIN` (fewer than 30 twin counts, so the prior outweighs the twin); `NO_DATA` (no counts and no usable prior); `STALE_STATE` (the schedule shows a game for the skater's team before the slate that the state does not hold); `TEAM_CHANGED` (forecast team differs from the last team in the state); `NO_SCHEDULE` (the forecast's game is not in the schedule files, or the team is not in that game); `LEAK_GUARD` (the state's cutoff is after the slate or its last game is on or after it: index, team fields and flags are withheld).

---

## 5. Pipeline

| Stage | Program | Input | Output |
|---|---|---|---|
| 0 | one-line `jq -R` in the README | MoneyPuck 2025 CSV | `prior_2025.jsonl`, 940 rows |
| 1 | `stage1_faceoffs.jq` (`jq -c`, one object per file) | play-by-play files | `fo247.jsonl`, schema `cla247.nhl09.game.v1`, one row per game |
| 2 | `stage2_state.jq` (`jq -s -c`) | stage 1 rows + prior rows + `{"cutoff": "YYYY-MM-DD"}` | `state247_<cutoff>.jsonl`, schema `cla247.nhl09.state.v1`: 1 league row, skater rows, 32 team rows |
| 3 | `stage3_shadow.jq` (`jq -s -c`) | state + forecast file + schedule files (+ optional `{"asof_utc": …}`) | `shadow_nhl09_<slate>.jsonl`, schema `cla247.nhl09.v1`, one row per forecast skater |
| 4 | `stage4_postmortem.jq` (`jq -s -c`) | shadow rows + box files (+ optional stage 1 rows of the slate's games) | `postmortem_nhl09_<slate>.jsonl`, schema `cla247.nhl09.pm.v1` |
| 5 | `stage5_leg_annotate.jq` (`jq -c -n`) | shadow rows, then leg rows (tracker, ledger or Dabble layout) | `cla247.nhl09.leg.v1`, one row per input leg row |

Exact commands are in `CLA-247_scripts/README.md`. None of the calls was timed precisely; each returned in well under two minutes, including stage 1 over all 600 games.

Daily order once play-by-play is current: stage 1 on last night's games (append), stage 2 with today's date as the cutoff, stage 3 after the forecast file is written and before the first puck drop, stage 5 whenever a builder or the audit has candidate legs, stage 4 the next morning.

---

## 6. Shadow-output schema and consumer contract

### 6.1 Feed row, `cla247.nhl09.v1` (one per forecast skater per slate)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `slate`, `generated_at_utc` | string | Version, slate date, build time. A consumer should ignore a row whose build time is not before `start_utc` |
| `state_cutoff`, `state_last_game_date` | date | What the state held |
| `game_id`, `player_id` | int | League ids; the primary join key |
| `name_key`, `player`, `team`, `opp`, `is_home`, `start_utc` | | `name_key` is the forecast's lower-case ASCII name; team codes are the league's (`LAK`, `NJD`, `SJS`, `TBL`, `UTA`) |
| `pos_group`, `games` | `F`/`D`, int | From the state; `F` when unknown |
| `twin_oz`, `twin_dz`, `twin_nz`, `n_twin` | int | As-of counts; `n_twin` = offensive + defensive |
| `prior_oz`, `prior_dz` | number / null | Prior-season zone starts |
| `rel_twin`, `rel_prior` | float / null | Shares relative to the league position mean |
| `ozs_idx`, `ozs_tercile`, `ozs_label`, `cuts` | float, 0–2, `low`/`mid`/`high`/`na`, pair | The index, its tercile and the cuts in force |
| `sog_floor_rel_cut` | float | +0.052, the floor-relative cut behind `flag_low_ozs_sog_floor_rel` |
| `fo_share` | float / null | Offensive share of five-on-five end-zone faceoffs the skater took himself (needs 30) |
| `team_oz_share`, `opp_oz_share`, `team_edge` | float / null | Section 4 |
| `team_games_missing` | int | Scheduled games for the team before the slate that the state lacks |
| `status` | list | Section 4; `["OK"]` when nothing applies |
| the four flags | bool | Section 4 |
| `sog_rungs`, `pts_rungs` | list of `[rung, p]` | Production probability of reaching shots 1+…6+ and points 1+…3+, copied from the forecast, never altered |
| `hooks.sog_floor` | object / null | Highest shots rung with p ≥ 0.90: `{rung, side: "YES", prot: true, p}` |
| `hooks.sog_no_ceiling`, `hooks.pts_no_ceiling` | object / null | Lowest rung with p ≤ 0.10: `{rung, side: "NO", prot: false, p}` where `p` is the NO probability |
| `hooks.pts_floor` | object / null | Points 1+ when p ≥ 0.55: `{rung: 1, side: "YES", prot: true, p}` |
| `audit_note` | string | One line for a human, for example `OZS F idx -0.0414 low n=180 status OK shadow-only` |
| `prob_delta`, `action`, `shadow_only` | 0, `"none"`, `true` | Constants. They exist so that a consumer that honours them cannot gate on the row |

`prot: true` on every YES hook restates the standing rule that a YES player prop must be a *PROT leg; the feed does not check tickers.

### 6.2 Leg row, `cla247.nhl09.leg.v1` (stage 5)

Input rows need `player`, `team`, `side` and, for Kalshi, `ticker`, `market`, `threshold`, `ask`, `bid`. `side` may be `yes`/`no` (Kalshi) or `more`/`less` (Dabble). The join is on the accent-folded, letters-only player name plus team, falling back to the name alone when it is unique. Kalshi team codes `LA`, `NJ`, `SJ`, `TB`, `UTAH` are mapped to the league's.

| Field | Meaning |
|---|---|
| `leg`, `ticker`, `logged_at`, `market`, `side`, `threshold`, `player`, `team`, `ask`, `bid` | Echo of the input |
| `joined`, `join` | Whether a feed row was found, and how: `name_team`, `name_only` (the unique-name fallback, which can cross a team mismatch and deserves a second look), or null |
| `game_id`, `player_id`, `pos_group`, `ozs_idx`, `ozs_tercile`, `ozs_label`, `status` | From the feed; `status` is `["NO_JOIN"]` when the skater is not found |
| `watch_s1` | The S1 base flag and all of: market `player_points`, side `no`, ask ≥ 90c, quote under 5c wide |
| `watch_s1_out_of_scope` | The base flag is set but the leg is not an S1 leg: a price condition fails, or it is another market or a Dabble row |
| `yes_player_prop`, `prot_ok` | `prot_ok` is false for a YES leg whose ticker is not in a PROT series |
| `audit_note` | The feed's note plus `S1 watch, log only` and, when `prot_ok` is false, a reminder of the standing rule |
| `prob_delta`, `action`, `shadow_only` | 0, `"none"`, `true` |

### 6.3 Post-mortem row, `cla247.nhl09.pm.v1` (stage 4)

Identity, index, tercile, team edge, status and flags are copied from the feed. Added: `grade_status` (`GRADED`, `DNP` when ice time is zero or the skater is absent from the box, `NO_BOX` when the game is not final), `sog`, `points`, `toi_s`, `team_margin` (the skater's team's goal margin), `graded` (each hook with `hit` 1/0, or null when not graded), and `real_oz`, `real_dz` (the skater's twin counts in that game, when stage 1 rows for it are supplied; null for Dec 26).

### 6.4 What each consumer may do

| Consumer | Reads | Join | May | Must not |
|---|---|---|---|---|
| Kalshi parlay builder | leg rows | ticker + side | Copy `ozs_label`, `watch_s1`, `status` into its leg log | Change a probability, a stake, a rung, eligibility or leg order. Protected Picks stay enabled; *PROT stays on every YES player prop |
| Dabble 16-leg builder | leg rows with `more`/`less` | name + team | Log `ozs_label` beside each NHL skater leg | Drop, swap or re-rank a leg on it. The slip is exactly 16 legs with or without this field |
| Pre-bet audit | leg rows | ticker + side | Print `audit_note`; count `watch_s1` legs per ticket; warn on `STALE_STATE`, `NO_JOIN`, `prot_ok` false | Block a ticket on any OZS field |
| Post-mortem | post-mortem rows | `game_id` + `player_id` | Group misses by `ozs_label` and by flag | Credit the index for a bad week without the split in section 8.3 |
| Exposure-cap switch | none | — | — | Use the index to pick the replacement player. CLA-157 found no ranking power, and nothing here changes that |

Suggested location once a scheduler owns it: `research/shadow/nhl_ozs/<slate>.jsonl` for the feed, `…/<slate>.legs.jsonl` and `…/<slate>.pm.jsonl` for the other two.

---

## 7. Checks and unit-test examples

### 7.1 Parity with CLA-157 on real data

| Check | Result |
|---|---|
| Stage 1 totals over 600 games | 26,424 five-on-five faceoffs (8,772 / 8,221 / 9,431 offensive / defensive / neutral from the home side) and 7,815 at other strengths: identical to CLA-157 |
| Internal symmetry | Five-on-five end-zone faceoffs taken: 16,993 offensive and 16,993 defensive, one of each per faceoff (8,772 + 8,221) |
| Stage 1 per skater against `zs_games.jsonl` | 20,988 skater-games compared on seven counts: 0 mismatches. Team counts: 0 mismatches in 600 games. Stage 1 adds 612 dressed skaters who were never named, all zeros |
| Index against `zs_idx.jsonl` `i30` | 17,629 skater-games from Oct 15: r = 0.9983, mean absolute difference 0.0041, largest 0.076; 6.0% differ by more than 0.01; tercile agreement 97.2%. On the 2,136 Kalshi legs: 97.0% |
| Does the index predict deployment? | Next-game realised offensive share by as-of tercile, Nov 8–Dec 22: 42.2% / 55.0% / 61.7% (3,437 / 3,480 / 3,356 skater-games). Correlation with the realised share: 0.277 for forwards (6,858) and 0.205 for defencemen (3,415), every skater-game with at least one end-zone credit. CLA-157 reported 0.384 and 0.242 on a smaller filtered sample (3,917 and 1,386); the filter was not reproduced, so the two are not comparable |
| Coverage | 18.4% of skater-games in that window are `THIN` (2,145 of 11,664); 65 have no index |

The index differs from CLA-157's only through the position mean (section 1, defect 2). The 3% of legs that change tercile are skaters within 0.01 of a cut.

### 7.2 Fixtures and goldens (ran, jq)

Synthetic fixtures in `tests/`: four small games among teams AAA, BBB and CCC (two final games before the cutoff, one dated on the cutoff, one still live), six prior-season rows, a forecast of 11 skaters, a schedule with an unlogged earlier game, a postponed game and a preseason game, one box score, and seven leg rows. The five stages were run on them with the bodies on disk and the outputs saved as goldens: `expected_games.jsonl` (4 rows), `expected_state.jsonl` and `expected_state_late.jsonl` (17 each), `expected_shadow.jsonl`, `expected_shadow_leak.jsonl` and `expected_shadow_g5.jsonl` (11 each; the last uses a hand-edited state with five team games so that the team edge exists), `expected_pm.jsonl` (11) and `expected_legs.jsonl` (7).

Worked examples, each checked by hand against the golden:

| Case | Input | Expected and observed |
|---|---|---|
| Window edge | Events 40 s and 41 s after a faceoff | 40 s credited, 41 s not |
| Exclusions | A goalie named in an event; a shootout play; a non-1551 faceoff | Goalie not emitted; shootout dropped; the faceoff goes to `xo`/`xd` and the team `x` counts only |
| Zone flip | Away side wins an offensive-zone draw | Home skaters credited `d`, away skaters `o` |
| Game 1, skater 101 | — | `o` 1, `d` 1, `n` 1, `xo` 1, `fo` 1, `fd` 1 |
| Cutoff | Game 3 dated on the cutoff; game 4 live | Neither enters the state |
| League means | Forwards hold 7 offensive of 11 end-zone credits | Twin F 0.6364, D 0.4; prior F 110/210 = 0.5238, D 0.2 |
| Index, skater 101 | `o` 2, `d` 2, prior share 0.8 | 4/34 × (0.5 − 0.6364) + 30/34 × (0.8 − 0.5238) = 0.2277, high |
| Terciles and flags | 201: −0.2652, forward. 203: −0.0875, defenceman. 102: +0.0227 | 201 low with the S1 base flag and the S2 note; 203 low with the S2 note only; 102 middle |
| Floor-relative flag | 102: +0.0227 with a 2+ shots floor. 101: +0.2277 with a floor | True for 102, false for 101 |
| Statuses | Unlogged earlier game for BBB and CCC; a skater whose forecast team differs from his state team; a forecast game absent from the schedule; a skater with no counts and no prior | `STALE_STATE` on 5 rows (the postponed and preseason games do not fire it); `TEAM_CHANGED`; `NO_SCHEDULE`; `NO_DATA` |
| Team edge | Five-game state | BBB edge +0.05, `flag_home_edge_watch` true for its home skaters; null on the two-game state |
| Leak guard | Cutoff after the slate | 11 of 11 rows `LEAK_GUARD`; every count 0, index and prior null, no flag |
| Grading | 102: 2+ shots floor, 1 shot. 101: 2+ floor, 3 shots. 104: no ice time | Hit 0; hit 1; `DNP` with hit null. Skaters whose game has no final box: `NO_BOX` |
| Leg annotation | NO at 92c/90c on low forward 201; the same skater at 85c; YES in `KXNHLPTS`; YES in `KXNHLPTSPROT`; a Dabble `less` row; an unknown player; a NO leg with a 7c-wide quote | `watch_s1`; out of scope; `prot_ok` false; `prot_ok` true; joined, out of scope; `NO_JOIN`; no watch |

A Dabble row has no ticker, so its `leg` field comes out as `:less` unless the caller supplies its own `leg` id; callers should.

### 7.3 Python port (not run)

`ozs_shadow.py` (747 lines, standard library only) ports the five stages as subcommands `games`, `state`, `shadow`, `postmortem` and `annotate`. `test_ozs_shadow.py` (405 lines) holds 31 test methods:

- 21 unit tests on the pure functions: zone flip, window credit, index, tercile, team edge, missing-games count, hook selection, grading, the floor-relative flag, the leak-guard counts, accent folding (including ď to d) and each `join` value.
- 10 golden tests asserting that the port's output equals each `tests/expected_*.jsonl` after `json.loads`.

Neither file has been executed. The goldens were checked by hand as above; the Python was written by the forked session from the stage files and I did not review it line by line. Places where it could differ from jq, as recorded when it was written:

- the number-to-string step in `audit_note` (the port's formatter against jq `tostring`);
- a forecast row with a null `team` (jq raises an error, the port returns null);
- tail sums use a plain loop on purpose, because the built-in `sum()` is compensated from Python 3.12 and could differ in the last bit.

Rounding is `floor(x·10ⁿ + 0.5) / 10ⁿ` in both, and terciles are taken on the unrounded index in both.

```
cd research/claude_architect/reports/CLA-247_scripts
python3 -m unittest test_ozs_shadow -v
```

A golden test that fails means the port is wrong, not the golden.

---

## 8. Results

± is a date-clustered standard error unless stated. Dec 26 is one date, so its errors are clustered by game (10 or 11 clusters) and understate the uncertainty; read its rows as counts.

### 8.1 Feeds written

| Slate | Rows | Games | Status occurrences | Low / mid / high / none | S1 base flag | Shots floors (of which under +0.052; in tercile 0) | S3 home sides |
|---|---:|---:|---|---|---:|---|---|
| Dec 26 | 491 | 11 | OK 428, THIN 57, NO_DATA 6 | 157 / 167 / 161 / 6 | 96 | 42 (14; 1) | CAR, MIN, CGY |
| Dec 27 | 323 | 7 | OK 163, STALE_STATE 114, THIN 59, NO_DATA 4 | 107 / 102 / 110 / 4 | 64 | 18 (4; 0) | CHI, NJD, NYI, ANA |

The Dec 27 feed was built at 7:39 AM PT, more than four hours before the first puck drop (noon PT). Tonight's four skaters with `flag_low_ozs_sog_floor_rel` are Connor McDavid (index −0.033, shots 1+ at 94.3%), Jimmy Snuggerud (+0.040, 90.9%), Timo Meier (+0.048, 91.3%) and Matthew Schaefer (+0.049, 95.0%); the flag is a log entry, not a recommendation. Its stale teams are BOS, CBJ, MTL, NJD and NYI, which played on Dec 26. One missing game moves a regular skater's index by a few thousandths (he gains two to five end-zone credits on a base of 100 to 200), so the rows are usable, but the flag is there so nobody has to take that on trust. Two of tonight's four S3 games (NJD–BOS, NYI–OTT) involve a stale team.

### 8.2 Production legs, Nov 8–Dec 22, under the prototype index

One leg per player-game per class, 9,592 player-games, production v3 probabilities. Gap is hit rate minus the mean claimed probability, in points.

| Class | All | Tercile 0 | Tercile 1 | Tercile 2 |
|---|---|---|---|---|
| Shots floor, highest rung at 90%+ (YES) | 783: −0.04 ± 0.95 | 30: +1.34 ± 4.48 | 251: +2.71 ± 1.30 | 502: −1.50 ± 1.20 |
| Shots NO ceiling, lowest rung at 10% or less | 9,290: −0.55 ± 0.25 | 3,186: −0.44 ± 0.35 | 3,168: −0.91 ± 0.48 | 2,936: −0.28 ± 0.51 |
| Points NO ceiling | 9,425: −0.54 ± 0.26 | 3,189: −0.29 ± 0.38 | 3,206: −1.11 ± 0.39 | 3,030: −0.19 ± 0.40 |
| Points 1+ floor at 55%+ (YES) | 971: +3.05 ± 1.81 | 51: +5.22 ± 6.48 | 295: +4.48 ± 2.54 | 625: +2.19 ± 2.32 |

Three things follow.

- **CLA-157's conclusions hold under the prototype's index.** Ceilings are flat across terciles and floors show no usable ordering. On production points ceilings the S1 base flag reads −0.50 ± 0.50 (1,999 legs) against −0.77 ± 0.37 for other forwards (4,234): no difference.
- **The S2 flag was mis-specified.** Skaters with a 90%+ shots floor are sheltered scorers: 502 of 783 sit in the top tercile and 30 in the bottom. Thirds taken among the floor legs themselves have cuts at +0.052 and +0.121; the lower third reads +2.17 ± 1.48 (261 legs) and the upper −1.19 ± 1.19 (261), which is CLA-157's +2.4 ± 1.4 finding. The feed's `flag_low_ozs_sog_floor_rel` uses +0.052. That cut was learned on the same window as the evidence, so the +2.17 is in-sample; it is a legitimate as-of cut only from Dec 26 on.
- **YES legs are placed where the index is high.** 64% of production points floors and 64% of shots floors are top-tercile. The index cannot rank Protected floors because the candidates barely vary on it.

### 8.3 Real Kalshi points legs: S1

NO legs with an ask of 90c or more and a quote under 5c wide; result minus ask, in points. "Flagged" is a low-tercile forward.

| Dates | Flagged: n, ask, hit, gap | Other forwards: n, gap | Flagged minus other |
|---|---|---|---|
| Dec 3–9 (7 dates) | 41, 91.98c, 82.93%, −9.05 ± 2.98 | 177, −1.61 ± 1.60 | −7.44 ± 4.08 |
| Dec 10–21 (7 dates) | 51, 92.41c, 90.20%, −2.22 ± 2.49 | 155, +1.21 ± 1.72 | −3.43 ± 3.40 |
| **Dec 26 (unseen)** | **16, 92.50c, 93.75%, +1.25** | 55, +3.82 | −2.57 ± 7.30 (game clusters) |
| Dec 10–26 (8 dates) | 67, 92.43c, 91.04%, −1.39 ± 2.11 | 210, +1.90 ± 1.37 | −3.28 ± 2.58 |
| All 15 dates | 108, 92.26c, 87.96%, −4.30 ± 1.97 | 387, +0.29 ± 1.14 | −4.59 ± 2.29 |

For comparison with CLA-157's table 6.1 (all low-tercile skaters, Dec 3–21): 129 legs, −3.42 ± 1.74 here against −3.58 ± 2.16 there; middle 214 legs −0.86 ± 2.34; high 246 legs +0.76 ± 2.07.

How to read it:

- Flagged legs have under-hit in each period before Dec 26, but the size fell from 9 points to 2 and the contrast with other forwards has not reached two standard errors in any period after the first week. Over all 15 dates it is exactly two standard errors, and half of that sample is the week that produced the hypothesis.
- **Walk-forward haircut.** For each date with at least 30 earlier flagged legs, the mean gap on those earlier legs was added to the ask of that date's flagged legs. On 77 legs over 10 dates (Dec 8–26) the Brier score of the ask is 0.0938 and the haircut changes it by **+0.0009 ± 0.0033**: worse, and nowhere near the paired z ≤ −2 that CLA-157's promotion rule requires. The haircut it would have applied on Dec 26 was −5.3 points, to 16 legs of which 15 won.
- By date, flagged legs went 8/9, 3/3, 9/11, 4/5, 2/3, 6/8, 2/2 in the first week, then 14/16, 5/5, 15/17, 2/3, 5/5, 1/1, 4/4, and 15/16 on Dec 26.
- In dollars, ignoring fees: $100 on the average flagged leg returned $95.34 in expectation over all dates (a $4.66 loss), $98.50 over Dec 10–26 (a $1.50 loss) and $101.35 on Dec 26. $100 on the average other-forward leg returned $100.33.

All 278 tight-quoted Dec 26 NO legs together hit 83.8% against a mean ask of 83.4c (+0.4 ± 2.6), so the day's quotes were calibrated. The seven YES legs (mean ask 70.7c) went 6 of 7; five were high-tercile, two middle, none low, which repeats CLA-157's observation that the index has nothing to rank among YES legs.

The 299 Dec 26 legs joined 294 of 299 on a plain lower-case name and 299 of 299 after accent folding (Slafkovský, Lekkerimäki, Brandsegg-Nygård). Stage 5 folds accents.

### 8.4 Dec 26 production hooks (395 skaters graded, 96 did not dress)

| Hook | Tercile 0 | Tercile 1 | Tercile 2 |
|---|---|---|---|
| Shots floor (YES) | 1 leg, hit | 14 legs, 12 hit (85.7% vs 92.4% claimed) | 26 legs, 24 hit (92.3% vs 92.3%) |
| Shots NO ceiling | 128: 93.8% vs 93.9% | 129: 96.1% vs 94.1% | 127: 89.8% vs 93.7% |
| Points NO ceiling | 128: 99.2% vs 96.3% | 132: 94.7% vs 95.8% | 129: 94.6% vs 95.2% |
| Points 1+ floor (YES) | 2 legs, 1 hit | 12 legs, 8 hit | 26 legs, 19 hit (73.1% vs 61.4%) |

- Shots floors under the floor-relative cut: 13 legs, 11 hit (84.6% against 92.1% claimed); between the cuts 16 of 16; above +0.121, 10 of 12. All 41 floors: 37 hit (90.2% against 92.3%). The S2 direction did not repeat, on a sample that cannot say anything.
- Production points ceilings on S1-flagged forwards: 80 of 80 hit, against 95.5% for other forwards (178). On the unseen day the flag pointed the wrong way on production legs too.
- Of 814 production hooks claimed at 90% or more, 45 missed: 9 of 257 low-tercile (3.5%), 14 of 275 middle (5.1%), 22 of 282 high (7.8%). The high-tercile shots ceilings (13 misses in 127) are the bulk. Over Nov 8–Dec 22 the same class reads −0.28 ± 0.51 on 2,936 legs, so this is one night of sheltered scorers shooting, not a pattern. It is not a registered watch and should not become one on this evidence.

### 8.5 Dec 26 placed tickets

Twelve combo tickets placed on Dec 26 held NHL legs: 21 distinct legs, one or two per ticket, all points NO at 90–93c. Stakes were $4.92 to $5.00 per ticket, $59.80 in total.

- Index mix of the 21 legs: 13 high, 5 middle, 3 low.
- Three legs carried `watch_s1`: Fraser Minten NO 2+ at 92c, Jordan Staal NO 2+ at 90c, Mikael Backlund NO 2+ at 91c. All three won.
- All 21 NHL legs won. Had S1 been a veto, three winning legs would have been swapped for other players.

One observation outside this brief's topic, reported because it touches a standing rule: the ledger field `protected_picks` is `false` on all 12 of these `combo_fill` rows and on their legs. I did not trace what writes that field or whether it reflects the Kalshi Protected Picks setting at placement, so this is a pointer for whoever owns the placer, not a finding.

### 8.6 S3 on Dec 26

Flagged home sides: CAR (edge +0.066, won 8–2), MIN (+0.032, lost 2–3), CGY (+0.043, won 2–1). None lost by three or more. Neither did any of the eight unflagged home sides; home teams went 10–1 on the day. Three games carry no information. No price for a home +2.5 leg is on disk.

---

## 9. What this means for each pipeline

- **Protected star floors.** No change. Two-thirds of YES candidates are top-tercile, no real YES leg has ever been low-tercile, and the correction CLA-157 tried made Brier worse. *PROT stays on every YES player prop.
- **NO ceilings.** No veto and no haircut. The only real-leg signal is one week old, shrank by three-quarters afterwards, missed on the unseen slate and fails the walk-forward Brier test. If a ceiling rung is at its exposure cap, switch to a different player as the standing rule says; do not use the index to choose that player.
- **Right-tail breakouts.** Not re-tested; CLA-157's null on 9,592 tail legs stands. The feed carries no tail hook.
- **Tail-total and spread boosters.** No booster. `flag_home_edge_watch` is logged for S3 and nothing else. It is a team-strength reading that correlates 0.60 with the moneyline, so it would not be independent of the moneyline-based boosters.
- **Dabble 16-leg.** No change to selection or to the slip size of 16. Stage 5 accepts Dabble-layout rows so the label can be logged.
- **Combo multiplier efficiency.** `prob_delta` is 0 on every row, so there is nothing to re-price and no reason to accept a different multiplier or drop a leg.
- **Pre-bet audit and post-mortem.** This is the one use. The annotation costs one pass over files we already hold, and it lets a post-mortem ask whether a cluster of NO-leg losses sits in low-index forwards before anyone credits a new feature for it. Three earlier briefs each explained the Dec 3–9 losses with a different feature.

---

## 10. Promotion criteria

### 10.1 The prototype itself (shadow feed → standing audit annotation)

All must hold. None concerns betting value.

| Criterion | Threshold | Now |
|---|---|---|
| Python tests pass where Python runs | Every test in `test_ozs_shadow.py`; golden equality with jq | Not run |
| State is current | `STALE_STATE` on under 5% of rows for 10 consecutive slates | 35% tonight (play-by-play ends Dec 22) |
| Feed precedes the first puck drop | 10 consecutive slates | 1 of 1 (Dec 27) |
| Leg join rate | 99% or more of NHL skater legs over 10 slates | 299 of 299 on Dec 26 |
| Parity | Index r ≥ 0.99 against an independent rebuild | 0.998 against CLA-157 |
| Leak guard | A state cut after the slate yields no index and no flag | Passes on the fixture |

### 10.2 The watches (annotation → anything that touches a bet)

CLA-157's rules, unchanged except for the corrected S2 flag. Counts are of legs or games after Dec 22, 2026.

| Watch | Promote only if all hold | Kill if | Progress |
|---|---|---|---|
| S1 `watch_s1` | 400 flagged legs on 30 dates; gap to ask ≤ −2.0 with date-clustered z ≤ −2.5; negative in 3 of 4 consecutive date blocks; Brier of (ask + walk-forward haircut) below Brier of the ask with paired z ≤ −2 | Gap zero or positive after the first 200 flagged legs | 16 legs on 1 date, gap +1.3. At about 7 flagged legs per slate, 200 legs is roughly four weeks away and 400 roughly eight |
| S2 `flag_low_ozs_sog_floor_rel` | A priced shots market exists (Kalshi, or 300 Dabble shots legs); gap to the price ≥ +2.0 with z ≥ 2.5; a correction learned on earlier dates lowers Brier | No priced market by the end of the 2026-27 regular season, or gap to price under +1 on 300 legs | No priced market. 13 model-relative legs on Dec 26: 11 hit |
| S3 `flag_home_edge_watch` | 250 flagged games with a recorded Kalshi price for the home +2.5 leg; hit rate above that price by 3 points with z ≥ 2.5; holds in 3 of 4 blocks and with the moneyline as a regressor at z ≥ 2 | Residual to the moneyline inside ±2 points after 150 flagged games | 3 games, no price on disk |

At 400 legs and a 92% hit rate one standard error is about 1.4 points, so S1 needs a true gap near −3.4 to pass. The post-Dec 9 estimate is −1.4. If S1 ever passed, the action would be a veto on the flagged player with a switch to a different player, never a move to a tighter rung, with stakes in dollars under the existing sizing rule.

---

## 11. Corrections to the CLA-157 specification

| # | CLA-157 section 10 | Prototype | Why |
|---|---|---|---|
| 1 | Position mean over the slate's skaters | League-wide as-of mean, stored in the state's league row | A skater's index should not depend on which other teams play, and the dressed list is unknown before the game. r = 0.998, tercile agreement 97.2% |
| 2 | `flag_low_ozs_sog_floor_note` = tercile 0 | Kept, plus `flag_low_ozs_sog_floor_rel` at index < +0.052 on skaters with a floor hook | The original selects 3.8% of floors; the evidence came from thirds among floor legs |
| 3 | S1 flag in the skater row | Base flag in the feed; price conditions in the leg annotator (`watch_s1`, `watch_s1_out_of_scope`) | Ask and quote width are not known when the skater row is built |
| 4 | Who dressed came from a CLA-150 extract | `rosterSpots` in the play-by-play | Stage 1 is self-contained; 612 dressed-but-unnamed skater-games now count as games |
| 5 | No staleness or leak handling | `STALE_STATE`, `team_games_missing`, `LEAK_GUARD`, `TEAM_CHANGED` | Play-by-play on disk already lags the slate by one game day |
| 6 | Name joins not specified | Accent folding, Kalshi team-code mapping and a `join` marker in stage 5 | 5 of 299 Dec 26 legs failed a plain join. With the fold, all 299 tracker legs and all 21 placed legs join on name and team |
| 7 | `graded` object inside the feed row | Separate post-mortem schema | The feed is written before the game and should never be rewritten |

One defect was in this prototype's own first draft and was caught by the fixture review: under `LEAK_GUARD` the index and flags were withheld but the skater's counts, prior and the `n=` in `audit_note` still came from the too-late state. Stage 3 now drops the skater's state row entirely under the guard, so those rows show zero counts, a null prior and position group `F`.

---

## 12. Limits

- One unseen slate. Dec 26 adds 16 S1 legs, 13 S2 legs and 3 S3 games. Nothing in section 8 that rests on Dec 26 alone is evidence for or against the feature; it shows only that the three watches did not repeat on the first day they could have.
- Dec 26 standard errors are clustered over 10 or 11 games within one date and are too small.
- The S1 rows for Dec 3–21 are the sample that produced the hypothesis, re-scored under a slightly different index. They are replication of arithmetic, not confirmation.
- The +0.052 floor-relative cut is in-sample for Nov 8–Dec 22.
- The twin samples on-ice skaters through events (r = 0.88 forwards, 0.81 defence against MoneyPuck, from CLA-157). It is not a shift chart.
- `missing games` only sees games after a team's last game in the state; a hole earlier in the season would go unnoticed.
- Dec 26 legs were graded here from box-score points, not from Kalshi settlements. Seven legs on scratched skaters are excluded; how Kalshi settled them was not checked.
- The MoneyPuck prior is a file from an earlier research pull; whether a scheduled job refreshes it was not checked. It changes once a year.
- A production distribution shorter than the rung range would give a tail of zero and a NO hook at p = 1. The v3 forecast files carry 10 shots cells and 6 points cells, so rungs 1–6 and 1–3 are in range; a consumer of a different forecast file should check.
- `THIN` also fires on a skater with no twin counts and a usable prior (his index is the prior alone).
- The Python port and its tests are unexecuted.
- All arithmetic ran in jq.

---

## Appendix A. Files

Everything is in `research/claude_architect/reports/CLA-247_scripts/`; `README.md` there has the commands as run.

| File | Rows | Content |
|---|---:|---|
| `stage1_faceoffs.jq` … `stage5_leg_annotate.jq` | | The five stage bodies |
| `ozs_shadow.py`, `test_ozs_shadow.py` | | Python port and tests, unexecuted |
| `fo247.jsonl` | 600 | Stage 1 output for every 2026-27 game on disk |
| `prior_2025.jsonl` | 940 | Prior-season five-on-five zone starts |
| `state247_20261226.jsonl`, `state247_20261227.jsonl` | 1,052 each | State at those cutoffs (same 600 games) |
| `shadow_nhl09_20261226.jsonl`, `shadow_nhl09_20261227.jsonl` | 491, 323 | Feeds |
| `postmortem_nhl09_20261226.jsonl` | 491 | Dec 26 graded (395 graded, 96 did not dress) |
| `legs_annot_nhl09_20261226.jsonl` | 1,337 | Stage 5 on every Dec 26 tracker row (299 legs; 17 legs with `watch_s1` at some snapshot, 16 at the last pre-game quote) |
| `placed_nhl_legs_20261226.jsonl`, `placed_annot_nhl09_20261226.jsonl` | 21, 21 | NHL legs on Dec 26 placed tickets and their annotation |
| `idx247.jsonl` | 21,600 | As-of index replay for every skater-game (`i`, `t`, team edge, realised counts `R`) |
| `kl247_hist.jsonl`, `kl247_dec26.jsonl`, `ft_legs_dec22_26.jsonl` | 2,136, 299, 299 | Kalshi legs with the prototype index; last pre-game quote per Dec 26 leg |
| `res_parity_idx.json`, `res_asof_validity.json` | | Section 7.1 |
| `res_prod_legs_by_tercile.json` | | Section 8.2 |
| `res_s1_real_legs.json` | | Section 8.3 |
| `res_fwd_dec26_prod.json`, `res_fwd_dec26_floors.json` | | Sections 8.4, 8.6 |
| `res_placed_dec26.json` | | Section 8.5 |
| `analysis_programs.md` | | The nine analysis programs behind sections 7 and 8, as run |
| `tests/` | | Fixtures, goldens, cutoff files |
