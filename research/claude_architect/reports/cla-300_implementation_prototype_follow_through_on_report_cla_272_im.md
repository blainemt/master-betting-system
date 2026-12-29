# CLA-300 — Implementation Prototype: follow-through on CLA-272 (Source status)

Worker 6, 2026-12-27 (run started 2:10 PM PT). Research and prototype only. No bets, no RFQs, no production code changed, no database opened. No result for a game on or after December 27 was read.

## 1. Verdict

CLA-272 found that input-health flags (quote age, model age, quote width) say nothing about whether a leg hits, and that one input has content: an injury label predicts **voids**. It left six items open. This brief closes four of them with executed code and narrows the other two.

1. **A better label source is already on disk.** The ESPN injury snapshots in `data/raw/nba_v2/injuries/` are time-stamped and carry the beat note for each player. Read as of one hour before tip, with the note parsed into a tier, they separate void risk far more sharply than the tracker's label:

   | ESPN tier at tip − 60 min, Dec 3–25 | Player-games | Voided | Rate |
   |---|---:|---:|---:|
   | Out or Doubtful | 16 | 15 | 94% |
   | Questionable, note under 24 h old | 20 | 9 | 45% |
   | Questionable, note 24 h or older | 14 | 0 | 0% |
   | Probable | 6 | 0 | 0% |
   | Not listed | 1,432 | 10 | 0.7% |

   The tracker's label had put 4 of the 16 Out-or-Doubtful players down as "Not listed". All 4 voided.

2. **It passes the walk-forward test and beats the tracker label.** At the player-game level (1,234 test player-games, 12 test dates), the tier table lowers the void Brier score from 0.02220 (base rate) to 0.01770, date-clustered z = −3.3. The tracker-label table reaches 0.01985 (z = −2.9). Paired against the tracker label, the tier-by-freshness table is better on 11 of 12 test dates (z = −2.2).

3. **Legs of listed players who do play still hit at or above their price.** Questionable players' settled legs hit 85.5% against a mid of 81.8% (n 207). The flag stays a void flag. It is not a hit-rate veto.

4. **The swap-player rule costs nothing measurable.** For 336 legs on flagged players, the engine found a different, unflagged player in the same stat and side at the same or a safer price for 335. The replacement's mid was 0.6 points higher and its ask 0.3 points lower. Of the original legs, 71% voided; of the replacements, 1.2% voided and the rest hit 84.6% against a mid of 83.0%.

5. **Voids on real tickets come in two kinds, and only one is predictable before tip.** On 228 graded tickets (Dec 3–26), 16 ticket-players voided because the player did not play, and 22 were Protected Picks legs that settled "at the pre-tipoff fair price" after the player left a game he had started. The label caught 7 of the 16 absences one hour before tip. It cannot see the second kind, and none of those players was listed.

6. **What a void costs a Kalshi combo is now observed once.** One combo on disk had a void and no miss: 16 hits and one void paid $4.41 of a $4.91 maximum (90%). CLA-272 and CLA-209 had reported no such ticket.

Nothing here is promoted. The sample is one sport and 22 slates, the forward day (Dec 26) holds one void, and the standing bar is a forward t of 3.0. Everything ships as shadow output.

**What ran.** Python is refused in this runner, as in CLA-272. Every number comes from inline `jq` stages that ran on real files. The saved stage files reproduce the report's outputs byte for byte. A Python port and 31 unit tests are saved beside the report and have **not been executed**.

## 2. What CLA-272 left open, and where it stands now

| Open item in CLA-272 | Status after this brief |
|---|---|
| The tracker's label can be stale, because the label is not part of the tracker's change test (ticket T2) | Worked around. The label now comes from the time-stamped ESPN snapshot, which does not depend on the tracker writing a row (sections 4, 5.2) |
| Void table under-predicted listed players and could not separate Day-To-Day from Questionable | Replaced by five tier cells with a freshness split. Ranking is clean. The shrunk probabilities still under-predict (section 5.3) |
| Dec 26 voids were not on disk | Still absent from tracker results. Recovered from ESPN box scores, after checking that "did not play" matches a tracker void on 816 of 816 player-games (sections 5.1, 5.4) |
| Promotion gate 5: replacement cost of a swap unknown | Measured: +0.6 points of mid, −0.3 points of ask, 99.7% availability (section 5.7) |
| Promotion gate 6: dollar cost of a void in a Kalshi combo "not measurable on disk" | One ticket found. Ten are required (section 5.8) |
| History scored at one decision time only | Three horizons scored. The label works earlier only when the snapshot is recent (section 5.5) |
| Python port never executed | Still not executable here. A second port is saved with jq-built fixtures (section 8) |
| Forward-test marker for Dec 27 | Not opened. Results from Dec 27 onward stay closed under the holdout lock |

## 3. Data, tooling and what ran

| Input | Rows | Use |
|---|---:|---|
| `data/raw/nba_v2/injuries/*.json`, Dec 1 through Dec 27 11:16 AM PT | 16,475 athlete rows, 139 snapshot stamps | Availability label with fetch time and note time |
| `CLA-272_scripts/in2_hist_t60.jsonl`, `shadow_hist_t60.jsonl` | 15,686 NBA legs, 1,588 player-games, 18 slates | Tracker label, quotes and results at tip − 60 min |
| `data/raw/grading/espn_nba_*.json`, game ids through Dec 26 | 140 box scores | Who played; Dec 26 outcome |
| `data/real_kalshi_combos.jsonl`, `leg_grades` and settlement rows, legs dated through Dec 26 | 737 rows, 572 unique graded combos | Void legs on real tickets, void kind, the one scalar payout |
| `CLA-272_scripts/shadow_placed_ticket_legs.jsonl` | 11,130 ticket-legs, 294 tickets | Label at placement time |
| `research/forward_tracker/log.jsonl`, `runs.jsonl`, rows stamped at or before 11:20 AM PT Dec 27 | 4,653 quote rows | Today's pre-tip board |

Scope. The label is built for the NBA only. NHL, NFL, NCAAB, NCAAF and MLB legs pass through the new stages with a null label, exactly as in CLA-272. An NFL snapshot feed of the same shape is on disk but sparse (ticket T6). No sport outside the six core sports is read.

Tooling. `python3 -c` was refused at the start of the run. All computation is single-line inline `jq`. Unparseable snapshot files are skipped by `fromjson?`. A forked worker saved the stage programs, built fixtures by running the stages, and wrote the port.

Scoring rules.

- Prediction time is tip minus 60 minutes unless stated. Only snapshots fetched at or before that time are used.
- The unit for void tests is the player-game. All of a player's legs void together, so legs are not independent.
- Standard errors are clustered by slate date.
- Walk-forward: dates in order, the first five dates only train, each later date is predicted from strictly earlier dates.
- Reference probability for hit-rate work is the tracker mid.

Holdout. `results.jsonl` was last written on Dec 26 at 2:05 AM PT and holds no Dec 26 ticker. Dec 26 outcomes below come from box scores. Today's files use only rows stamped before the first tip of the day (12:00 PM PT).

## 4. Prototype design

### 4.1 Stages

The new stages sit on top of CLA-272's. They read its `cla272.source_status.v3` rows and add an availability overlay, so anything that reads v3 fields keeps working.

| Stage | File | Input → output |
|---|---|---|
| L1 | `stage_l1_espn_extract.jq`, `stage_l1b_label.jq` | Raw ESPN snapshot → one label row per listed athlete: fetch time, team code, name key, status, note time, **tier** |
| L2 | `stage_l2_asof_avail.jq` | Label rows + v3 leg rows → each leg row plus `avail` (tier, freshness, snapshot age) as of the row's own as-of time |
| B4 | `stage_b4_overlay.jq` | Row with `avail` → `cla300.source_status.v4` (void cell, `void_p`, swap priority, revised flags, status, audit word, builder hint) |
| C4 | `stage_c4_player_board.jq` | v4 rows → `cla300.player_status.v2`, one row per player |
| F | `stage_f_swap.jq` | v4 rows of one slate at one as-of → `cla300.swap_plan.v1`, one row per leg that should be swapped |
| D4 | `stage_d4_ticket.jq` | v4 ticket-leg rows → `cla300.ticket_status.v2`, one row per ticket or slip |
| E4 | `stage_e4_void_postmortem.jq` | Graded combo legs + player-game table → `cla300.void_postmortem.v1` |

### 4.2 Feature definitions

```
name_key        upper-case the full name, drop everything but letters and spaces,
                drop the tokens JR, SR, II, III, IV, then first letter of the first
                word + all remaining words joined          ("Jabari Smith Jr." -> JSMITH)
ticker key      player token of the ticker (segment 3) minus its 3-letter team code
                and digits; if no label matches, retry with a trailing PG|SG|SF|PF removed
join            sport + team code + name_key
snapshot        the latest snapshot fetched at or before the row's as-of time
snap_age_min    (asof - snapshot fetch time) / 60
note_age_h      (asof - note time) / 3600
fresh           note_age_h < 24
tier            from the note text (lower-cased), first match wins:
  OUT           status is Suspension, or the note matches
                ruled out | won.t play | will not play | is out for | out for  | will miss |
                sidelined | will sit | is expected to miss | re-evaluated | out indefinitely |
                remains out | not expected to play | unavailable
  DOUBTFUL      doubtful
  QUESTIONABLE  questionable | game-time | uncertain
  PROBABLE      probable | available | will play | expected to play | will return |
                will start | cleared | off the bench | good to go | will be active
  OUT           status is Out and nothing above matched
  DTD_OTHER     anything else (a game recap, a practice note)
  NOT_LISTED    the player has no row in the snapshot
```

The word lists were written after reading about 45 sample notes and before any void outcome was tabulated. The 24-hour freshness cut and the 180-minute snapshot age cap were also fixed before their own tables were read. Each is counted in the ledger of section 10.

### 4.3 Void cell, void probability and swap priority

```
if snapshot exists and snap_age_min <= 180:          # avail_src = "espn_snapshot"
    OUT or DOUBTFUL  -> "OUT"            (or "OUT_OLD" if the note is 24 h or older)
    QUESTIONABLE     -> "QUESTIONABLE_FRESH" or "QUESTIONABLE_OLD"
    otherwise        -> the tier itself  (PROBABLE, NOT_LISTED, DTD_OTHER)
else fall back to the tracker label of CLA-272 stage A2:    # avail_src = "tracker_label"
    "Not listed" -> TRK_NOT_LISTED, "Day-To-Day" -> TRK_DAY_TO_DAY,
    "Questionable" -> TRK_QUESTIONABLE, any other label -> TRK_OTHER_LISTED, none -> null
```

Frozen table, fitted on Dec 3–25 with CLA-272's estimator `(voids + 20 × base rate) / (player-games + 20)`, base rate 34 / 1,489:

| Void cell | Player-games | Voids | Raw rate | `void_p` | `swap_priority` |
|---|---:|---:|---:|---:|---|
| `OUT` | 15 | 15 | 100% | 0.4416 | must |
| `QUESTIONABLE_FRESH` | 20 | 9 | 45% | 0.2364 | should |
| `QUESTIONABLE_OLD` | 14 | 0 | 0% | 0.0134 | none |
| `PROBABLE` | 6 | 0 | 0% | 0.0176 | none |
| `NOT_LISTED` | 1,432 | 10 | 0.7% | 0.0072 | none |
| `OUT_OLD`, `DTD_OTHER` | 1 each | 0 | — | 0.276 (default) | should |
| `TRK_DAY_TO_DAY` | 36 | 15 | 42% | 0.2760 | should |
| `TRK_QUESTIONABLE` | 11 | 2 | 18% | 0.0792 | should |
| `TRK_NOT_LISTED` | 1,334 | 13 | 1.0% | 0.0099 | none |
| `TRK_OTHER_LISTED` | — | — | — | 0.276 (default) | should |

Cells with fewer than five player-games take the tracker Day-To-Day value and a "should" priority instead of their own fitted number. The shrinkage weight of 20 was fixed in CLA-272 and is kept. It under-predicts the listed cells badly (section 5.3), so read `swap_priority` as the decision field and `void_p` as a conservative rank.

### 4.4 Flags, status and consumer fields

| Change from v3 | Rule |
|---|---|
| `VOID_RISK_OUT` (new) | `swap_priority` is "must". Status AMBER, audit word `FLAG`, builder hint `swap_player` |
| `VOID_RISK_INJ` (redefined) | `swap_priority` is "should". Same status, audit word and hint |
| A v3 `VOID_RISK_INJ` that the fresh snapshot does not support | Dropped. The leg returns to GREEN if it carries no other flag |
| `prot_exit_cover` (new) | True for a YES player prop on a `*PROT` series. An in-game exit settles such a leg at the pre-tip fair price, not as a miss (section 5.8) |
| RED, tipping, untracked, no-quote flags and all telemetry | Unchanged from CLA-272 |

| Consumer | Reads | Meaning |
|---|---|---|
| Parlay builder | `builder_hint`, `swap_priority`, swap-plan rows | `swap_player` with "must": the leg will almost certainly void. With "should": about one chance in two. Take the swap-plan replacement or drop the leg. Never a tighter rung on the same player |
| Parlay builder | `p_use` | The tracker mid, as in CLA-272. Unchanged by the overlay |
| Dabble 16-leg builder | player board `swap_priority`, `void_p` | A void re-tiers the slip onto fewer legs. A "must" player breaks the 16-leg structure |
| Pre-bet audit | leg `audit_check`; ticket `rule_flags` | Adds `DABBLE_OUT_PLAYER` (a Dabble slip holding a "must" player) to `DABBLE_NOT_16`, `YES_PROP_NOT_PROT`, `LEG_COUNT_MISMATCH` |
| Post-mortem | `cla300.void_postmortem.v1` | Void legs split into `dnp` (player did not play) and `protected_exit` |

Every shadow row carries `action: "none"` and `stake_usd: 0`.

### 4.5 Swap engine (stage F)

```
for each leg X with swap_priority in (must, should), or rung_capped == true,
        that is a player prop with a mid:
    pool = legs at the same as-of and sport where
             cls == X.cls                      # floor stays floor, ceiling stays ceiling
             player_key != X.player_key        # always a different player
             status == GREEN and phase == pre  # unflagged, game not started
             capped != true                    # player not at an exposure cap
             p_ref >= X.p_ref - 0.005          # same or safer price
    level 1 = pool restricted to X's stat series (PROT suffix ignored)
    level 2 = whole pool, used only if level 1 is empty
    choose the candidate with the smallest |p_ref - X.p_ref|,
           then the narrowest quote, then ticker order
    plan = "swap" if a candidate exists else "drop_leg"
    swap_needs_prot_twin = (X.cls == floor)    # a YES prop must be placed on its *PROT series
```

`rung_capped` and `capped` are optional inputs from the builder. They carry the standing rule that a capped safer rung means a different player, not a tighter rung. Exposure caps are not on disk, so that path is covered by a fixture only.

### 4.6 Known behaviours of the stages as executed

The saved stage files are exactly what ran. Four behaviours need care from whoever wires them up. None was changed after the fixtures were built, so the fixtures, the port and the numbers in section 5 all describe the same code.

1. **A stale snapshot that said Out is ignored.** Past the 180-minute cap, stage B4 uses the tracker label alone. A player ESPN had as Out three hours ago and the tracker has as "Not listed" comes out GREEN with `avail_tier` OUT and `void_cell` `TRK_NOT_LISTED`. Section 5.5 shows stale risk tiers still void 17% to 20% of the time, so this is too lenient. Proposed v4.1 rule, not yet run: when the snapshot is stale and its tier is OUT, DOUBTFUL, QUESTIONABLE or DTD_OTHER, set `void_cell` to `STALE_RISK`, `swap_priority` to "should" and `void_p` to 0.276. Until then, ticket T1 (fetch at build time) removes the case.
2. **Stage F writes a swap row for a RED leg.** A leg bought in play on an Out player gets both `exclude` and a swap row. Consumers should ignore swap rows for legs whose status is RED.
3. **Stage F treats every input row as a candidate.** Feed it candidate rows only (`ticket` null), one slate and one as-of at a time.
4. **Stage C4 groups by sport and player.** Mixed as-of times in one input merge into one player row. Feed it one as-of at a time.

## 5. Results

### 5.1 Join quality and the did-not-play check

- Name join against box scores: 798 of 798 graded player-games found, after two fixes (suffix tokens such as "Jr."; position suffixes in tickers such as `BINGRAMSF`). The first attempt matched 734.
- A tracker void means the player did not play: of 18 voided player-games with a box score on disk, 9 were marked did-not-play and 9 were absent from the box. None logged minutes. All 798 graded player-games logged minutes. So "did not play" in the box is used as the void outcome for Dec 26.
- Snapshot age at tip − 60 min: median 15 minutes, maximum 24. The fetcher runs shortly before each tip window. At tip − 180 min the median snapshot is 6.4 hours old, and at tip − 360 min it is 10.9 hours old. This drives section 5.5.

### 5.2 Void rate by tier

NBA, Dec 3–25, 1,489 player-games with an outcome, 34 voids. Label as of tip − 60 min.

| ESPN tier | Player-games | Voided | Rate | Wilson 95% |
|---|---:|---:|---:|---|
| Out | 14 | 13 | 93% | |
| Doubtful | 2 | 2 | 100% | |
| Out or Doubtful | 16 | 15 | 94% | 72% to 99% |
| Questionable, fresh note | 20 | 9 | 45% | 26% to 66% |
| Questionable, old note | 14 | 0 | 0% | 0% to 22% |
| Probable | 6 | 0 | 0% | |
| Other Day-To-Day note | 1 | 0 | | |
| Not listed | 1,432 | 10 | 0.7% | 0.4% to 1.3% |

For comparison, the tracker label on the same player-games: Day-To-Day 15 of 36, Questionable 2 of 11, Not listed 13 of 1,334, no row yet 4 of 108. The tier's risk cells hold 24 of the 34 voids in 51 player-games. The tracker's listed cells hold 17 in 47.

By chronological third (risk = Out, Doubtful, Questionable or other note):

| Slates | Risk: voided / player-games | Not listed: voided / player-games |
|---|---:|---:|
| Dec 3–10 | 7 / 15 | 2 / 450 |
| Dec 11–18 | 9 / 20 | 8 / 558 |
| Dec 19–25 | 8 / 16 | 0 / 424 |

Where the two labels disagree (player-games, voids):

| Tracker label | ESPN tier | Player-games | Voided |
|---|---|---:|---:|
| Not listed | Out | 4 | 4 |
| Not listed | Questionable | 3 | 2 |
| Day-To-Day | Out or Doubtful | 9 | 9 |
| Day-To-Day | Questionable | 16 | 5 |
| Day-To-Day or Questionable | Not listed or Probable | 12 | 1 |
| Questionable | Questionable | 7 | 0 |
| no row yet | Questionable | 8 | 2 |

The tracker label misses players ESPN has already ruled out (4 of 4 voided) and keeps flagging players ESPN has cleared (1 of 12 voided).

### 5.3 Walk-forward void Brier score

Player-game level, 1,234 test player-games on 12 dates, 28 voids. Difference is model minus base rate, × 10⁵. Negative is better.

| Table | Brier | Difference | SE | z |
|---|---:|---:|---:|---:|
| Base rate | 0.02220 | | | |
| Tracker label (four cells, including "no row") | 0.01985 | −235 | 82 | −2.9 |
| ESPN tier, tip − 60 | 0.01770 | −450 | 138 | −3.3 |
| ESPN tier × freshness, tip − 60 | 0.01719 | −501 | 153 | −3.3 |
| Same two tables with a shrinkage weight of 5 | 0.01544, 0.01434 | −676, −786 | 203, 238 | −3.3, −3.3 |
| ESPN tier, tip − 180 (with freshness) | 0.02131 (0.02124) | −89 (−96) | 61 (51) | −1.5 (−1.9) |
| ESPN tier, tip − 360 (with freshness) | 0.02113 (0.02098) | −107 (−122) | 70 (77) | −1.5 (−1.6) |

Paired against the tracker-label table on the same rows: tier −215 (SE 112, z −1.9, better on 9 of 12 dates); tier × freshness −266 (SE 120, z −2.2, better on 11 of 12).

CLA-272 reported 0.02074 against 0.01814 on 1,134 rows. The rows differ because "no row yet" player-games are scored here as their own cell, so every table is judged on the same 1,234.

Calibration of the walk-forward tier × freshness table:

| Cell | Test player-games | Predicted | Realised |
|---|---:|---:|---:|
| Not listed | 1,186 | 0.7% | 0.8% |
| Out, fresh | 9 | 34% | 100% |
| Questionable, fresh | 20 | 13% | 45% |
| Questionable, old | 11 | 1.7% | 0% |
| Probable | 6 | 2% | 0% |

The ranking is right and the listed probabilities are far too low. That is the shrinkage weight of 20 meeting cells of 9 and 20. The weight-of-5 rows show the gain from shrinking less, but that weight was not fixed in advance, so the frozen table keeps 20.

### 5.4 Forward day, Dec 26

99 player-games, outcome from box scores. One player did not play: Anthony Davis, whom ESPN showed as Questionable at tip − 60 and ruled out seven minutes later.

| Label at tip − 60 | Flagged | Voided | Unflagged | Voided |
|---|---:|---:|---:|---:|
| ESPN tier (fresh risk cells) | 2 | 1 | 97 | 0 |
| Tracker label | 3 | 1 | 96 | 0 |

Brier scores with tables frozen on Dec 3–25: base rate 0.01016, tracker label 0.00627, tier 0.00723, tier × freshness 0.00650. Both tables beat the base rate on the day, and the tracker table edges the tier table. With one void this decides nothing. It is the first row of the forward sample.

### 5.5 Earlier decision times and snapshot age

The weak rows for tip − 180 and tip − 360 in section 5.3 are a snapshot-age effect, not a horizon effect. Splitting the same player-games by the age of the snapshot in force (risk = any tier other than Not listed or Probable):

| Decision time | Snapshot age | Risk: voided / player-games | Clear: voided / player-games |
|---|---|---:|---:|
| tip − 180 | 180 min or less | 9 / 22 (41%) | 4 / 597 (0.7%) |
| tip − 180 | over 180 min | 6 / 35 (17%) | 15 / 835 (1.8%) |
| tip − 360 | 180 min or less | 5 / 14 (36%) | 4 / 238 (1.7%) |
| tip − 360 | over 180 min | 9 / 46 (20%) | 16 / 1,191 (1.3%) |

With a recent snapshot the label separates risk three and six hours before tip about as well as at one hour. With a stale one it loses half its strength and the "clear" group picks up late scratches. Two consequences:

- The 180-minute cap in stage B4 is supported. Beyond it the stage falls back to the tracker label and says so in `avail_src`.
- A builder that runs early needs its own fetch. The snapshots on disk cluster about 75 minutes before each tip window (ticket T1).

### 5.6 Do listed players' legs lose when they play?

Settled NBA legs, Dec 3–26, tier at tip − 60 min.

| Tier | Legs | Mean mid | Hit rate | Hit − mid (pp) | SE (pp) |
|---|---:|---:|---:|---:|---:|
| All | 14,230 | 0.822 | 0.826 | +0.4 | 0.4 |
| Not listed | 13,954 | 0.822 | 0.825 | +0.4 | 0.4 |
| Questionable | 207 | 0.818 | 0.855 | +3.7 | 3.0 |
| Questionable, fresh note | 99 | 0.828 | 0.859 | +3.1 | 2.7 |
| Probable | 57 | 0.824 | 0.842 | +1.9 | 2.3 |
| Not listed, mid 0.90+ | 3,372 | 0.932 | 0.932 | +0.1 | 0.5 |
| Questionable, mid 0.90+ | 47 | 0.925 | 0.979 | +5.3 | 2.2 |

By side, for any listed tier: YES floors 107 legs, 85.0% against 81.6%; NO ceilings 169 legs, 86.4% against 82.1%. The tracker-listed group reproduces CLA-272 exactly (315 legs, 83.2% against 81.7%).

No tier shows a shortfall. A first draft of this pass scored the market result instead of the leg's side and returned a 43% hit rate; the table above is the corrected run.

### 5.7 Swap engine on history

Flagged legs are those on players in the `OUT` or `QUESTIONABLE_FRESH` cells at tip − 60 min, Dec 3–26: 336 legs with a quote, 33 player-games, 14 dates. To keep the test clean, a candidate had to be in a game tipping in the hour up to the flagged leg's own tip, so its quote was already known.

| | Legs | Voided | Settled | Hit rate | Mean mid (settled) |
|---|---:|---:|---:|---:|---:|
| Original flagged legs | 336 | 237 (71%) | 99 | 85.9% | 0.828 |
| Replacement, level 1 only (same stat) | 330 | 4 | 326 | 84.4% | 0.829 |
| Replacement, level 1 then level 2 | 335 | 4 (1.2%) | 331 | 84.6% | 0.830 |
| Upper bound: any game on the slate | 336 | 1 | 335 | 87.2% | 0.826 |

- Price cost: the replacement's mid is 0.6 points above the original's and its ask is 0.3 points below. Flagged players carry wider quotes, so the swap is slightly cheaper to buy.
- At a mid of 0.90 or more: 73 flagged legs, 47 voided. Of 72 replacements, 1 voided and 71 settled at 94.4% against a mid of 0.932.
- By side: 211 NO ceilings, all replaced, 82.7% against 0.835; 125 YES floors, 124 replaced, 87.8% against 0.823.
- Share of legs that settle and hit: 25% for the originals, 84% for the replacements.

CLA-272's gate 5 asked that the replacement's mid be no more than 1.0 point below the original's. That holds by construction (the rule allows half a point). The informative numbers are the 99.7% availability and the replacement hit rate, which sits within one standard error of its mid.

### 5.8 Voids on real tickets

**Two kinds of void.** Graded combos through Dec 26 hold 572 unique tickets. For the 228 with NBA props in the tracker universe (Dec 3–26; 5,134 ticket-players):

| Cell at tip − 60 | Ticket-players | Player-games | Did not play | Protected exit |
|---|---:|---:|---:|---:|
| `NOT_LISTED` | 5,104 | 1,011 | 9 (5 player-games) | 22 (4 player-games) |
| `OUT` | 6 | 2 | 6 | 0 |
| `QUESTIONABLE_FRESH` | 12 | 5 | 1 | 0 |
| `QUESTIONABLE_OLD` | 8 | 5 | 0 | 0 |
| `PROBABLE` | 4 | 1 | 0 | 0 |

- 15 tickets held a player who did not play. The tier flagged 7 of them one hour before tip; the tracker label flagged 5. None of the 15 won; each also had a miss elsewhere.
- One absent player sat on five tickets on Dec 25. ESPN had him Out at tip − 60 and the tracker label said "Not listed".
- A "protected exit" is a `*PROT` YES leg whose settlement text reads, for example, "0 made three-pointers; protected pre-tipoff fair price". The player started, left, and the leg settled at a fair price instead of losing. 22 tickets held one. None of those players was listed before tip, so no pre-game label can flag them. The trigger rule itself was not found in the repo and is described here only from the settlement text.

**How often protection fired.** YES player props on real tickets through Dec 26, unique legs:

| Series | Unique legs | Hit | Miss | Void | of which protected exit |
|---|---:|---:|---:|---:|---:|
| NBA standard | 1,953 | 1,639 | 306 | 8 | 0 |
| NBA `*PROT` | 831 | 691 | 128 | 12 | 7 (four players) |
| NFL standard | 455 | 299 | 155 | 1 | 0 |
| NFL `*PROT` | 149 | 106 | 39 | 4 | 4 (one player) |
| NHL standard | 77 | 48 | 29 | 0 | 0 |

Protection turned 7 of 135 would-be-losing NBA `*PROT` legs (5%) and 4 of 43 NFL ones into fair-price settlements. Across both leagues 25 tickets held such a leg (22 of them are in the NBA table above). All 25 lost on other legs, so the dollar value of protection is still unobserved.

**What a void costs a combo.** One ticket had a void and no miss: Oct 29, 17 legs, 16 hits and one void (an NBA rebounds floor bought at 0.97, standard series). It settled "scalar" and paid $4.41 on a $4.91 maximum, 89.8%. Stake $1.39, profit $3.02. A void therefore does not kill a combo and does not pay it in full. One ticket cannot say how the 89.8% is set; it is not the leg's 0.97 ask.

**A trap in the placed-leg extract.** `shadow_placed_ticket_legs.jsonl` (from CLA-185's extract) contains no voided leg at all: 0 of 5,047 ticket-players with a known outcome. Void legs were dropped upstream. Some of the 57 tickets CLA-272 listed as "missing leg rows" may simply hold void legs. Ticket-level void work must start from the `leg_grades` rows.

### 5.9 Label at placement time

Stages L2, B4 and D4 ran on all 11,130 placed ticket-legs, with each leg's placement time as the as-of.

- NBA prop ticket-legs: 6,565. Label source `espn_snapshot` for 5,817, `tracker_label` for 198, none for 550 (placed before the first snapshot on disk).
- Snapshot age at placement: quartiles 22, 34 and 77 minutes; 90th percentile 164 minutes. So 90% of placements had a snapshot inside the 180-minute cap.
- 7 tickets ($20.75 staked) held a "should swap" player at placement. No ticket shows a "must swap" player, but that count is unreliable because the extract drops the legs that voided (section 5.8).
- For the 86 tickets whose every player has a `void_p`, the chance that no player is absent runs from 0.45 to 0.98, median 0.79.
- 2,516 of 4,052 YES-prop ticket-legs were on a `*PROT` series and so carried exit cover.

### 5.10 Today's slate (Dec 27), as of 11:20 AM PT

Built at about 2:25 PM PT from tracker rows stamped at or before 11:20 AM PT and the ESPN snapshot fetched at 11:16 AM PT. First tips were 12:00 PM PT (NHL) and 12:30 PM PT (NBA). Because the file was written after those tips, it is a replay of what was knowable, not a pre-registered marker. CLA-272's 09:22 AM file remains the only pre-tip write.

| | NBA | NHL |
|---|---:|---:|
| Legs | 1,274 | 139 |
| Players | 135 | 124 |
| Label source | ESPN snapshot, 4 min old | none (null) |
| `OUT` (must swap) | 1 player, 11 legs | — |
| `PROBABLE` | 1 player, 12 legs | — |
| `NOT_LISTED` | 133 players, 1,251 legs | — |

- The one "must swap" player was ruled out in a note 1.2 hours old. The tracker label for him said "Not listed".
- The tracker label marked five players Day-To-Day (49 legs, all AMBER under v3). At 11:16 AM ESPN no longer listed four of them and had the fifth as Probable. Under v4 those 49 legs return to GREEN and 11 legs turn AMBER. Net: 1,402 GREEN, 11 AMBER, 0 RED.
- 332 legs had a mid of 0.90 or more; 2 were on the flagged player.
- Swap plan: all 11 flagged legs received a level-1 replacement within half a point of the original mid, from pools of 5 to 181 candidates.

## 6. What this means for each target

| Target | Finding | Shadow action |
|---|---|---|
| Protected star floors (YES, `*PROT`) | A star ruled out an hour before tip voids 15 times in 15. Stars who play hit at or above their mid. `*PROT` adds cover for in-game exits that no label can see | Swap on "must" and "should". Keep `*PROT` on every YES prop; `swap_needs_prot_twin` reminds the builder |
| Right-tail breakouts (NO ceilings) | Same void risk. Replacement ceilings hit 82.7% against 83.5% (within noise). No exit cover exists for NO legs | Same swap rule. No ceiling-specific rule |
| Extreme tail totals and spreads | Game-level legs carry no player label. Unchanged from CLA-272 | None |
| Dabble 16-leg accuracy | 16 unlisted players: 89% chance nobody is absent. One fresh-Questionable player: 69% with the frozen table, about 50% at the raw rate. One Out player: 50% frozen, about 6% raw | Player board v2. `DABBLE_OUT_PLAYER` is a rule flag |
| Combo multiplier efficiency | A void cut one combo's payout by 10%. The swap costs no price | Swap instead of carrying a likely void. No multiplier rule |
| Pre-bet audit and post-mortem | The audit can read `void_cell` and `swap_priority` per leg. The post-mortem needs the two void kinds kept apart | `audit_check` FLAG. `cla300.void_postmortem.v1` |

## 7. Shadow-output schemas

JSON lines. Suggested location `research/shadow/source_status/<slate>/`.

### 7.1 `cla300.source_status.v4` — one row per candidate leg or ticket-leg

Every v3 field of CLA-272 section 7.1 is kept. Added or redefined:

| Field | Type | Meaning |
|---|---|---|
| `avail_src` | string or null | `espn_snapshot`, `tracker_label`, or null when the sport has no label |
| `avail_tier` | string or null | OUT, DOUBTFUL, QUESTIONABLE, PROBABLE, DTD_OTHER, NOT_LISTED |
| `avail_fresh`, `avail_note_age_h` | bool, number | Note under 24 h old; its age in hours |
| `avail_snap_utc`, `avail_snap_age_min` | string, number | Snapshot fetch time and age at the as-of |
| `void_cell` | string or null | Section 4.3 |
| `void_p` | number or null | Probability the player is absent, frozen table (redefined) |
| `swap_priority` | string | must, should, none |
| `prot_exit_cover` | bool | YES prop on a `*PROT` series |
| `flags`, `status`, `audit_check`, `builder_hint` | | Recomputed with `VOID_RISK_OUT` and the redefined `VOID_RISK_INJ` |
| `inj_label` | string or null | Still the tracker label, kept for comparison |

### 7.2 `cla300.player_status.v2` — one row per player

`schema, asof_utc, slate, sport, player_key, player, team, game, tip_utc, min_to_tip, inj_label, avail_src, avail_tier, avail_fresh, avail_note_age_h, avail_snap_age_min, void_cell, void_p, swap_priority, n_legs, n_floor, n_ceil, status, builder_hint, action`. The Dabble builder joins on player and team.

### 7.3 `cla300.swap_plan.v1` — one row per leg to be swapped

| Field | Meaning |
|---|---|
| `asof_utc`, `slate`, `sport`, `leg`, `player_key`, `player`, `cls`, `series`, `p_ref` | The leg being replaced |
| `void_cell`, `void_p`, `swap_priority`, `swap_reason` | Why: `void_risk` or `rung_capped` |
| `swap_leg`, `swap_player_key`, `swap_player`, `swap_p_ref`, `swap_void_p` | The replacement, or null |
| `swap_level`, `n_candidates`, `d_mid` | 1 = same stat, 2 = any stat on the same side; pool size; replacement mid minus original mid |
| `swap_needs_prot_twin` | True for a floor: place the YES prop on the `*PROT` series |
| `plan` | `swap` or `drop_leg` |
| `action`, `stake_usd` | Always `none` and 0 |

### 7.4 `cla300.ticket_status.v2` — one row per Kalshi ticket or Dabble slip

CLA-272's ticket fields, plus `n_players_must_swap`, `n_players_should_swap`, `n_yes_prop_exit_covered`, and the rule flag `DABBLE_OUT_PLAYER`. `p_no_void` is now the chance that no player is absent under the v2 table; it does not include protected exits.

### 7.5 `cla300.void_postmortem.v1` — one object per run

`tickets, ticket_players, by_cell[] {cell, ticket_players, player_games, dnp_void, dnp_player_games, protected_exit, pe_player_games}, by_trk[], tickets_dnp {n, won, caught_all_t60, caught_any_t60, caught_any_trk, other_miss}, tickets_pe {n, other_miss}, tickets_flag_t60 {n, with_dnp}, dnp_pg_list[]`.

## 8. Unit-test examples

Fixtures live in `CLA-300_scripts/tests/`. The expected files were produced by running the saved jq stages on hand-built inputs. `test_cla300_availability.py` asserts that the Python port returns the same rows. It holds 31 tests: 7 file-parity tests and 24 direct rule and helper tests. **None has been executed.**

| Fixture | Rows | Stage under test |
|---|---:|---|
| `fixture_tier_cases.jsonl` → `fixture_expected_tiers.jsonl` | 25 | L1b: tier parsing and name keys |
| `fixture_label_raw.jsonl` → `fixture_labels.jsonl` | 14 | L1b: label rows in two snapshots |
| `fixture_v3_rows.jsonl` → `fixture_expected_l2.jsonl` → `fixture_expected_v4.jsonl` | 78 | L2 and B4 |
| `fixture_v4_candidates.jsonl` → `fixture_expected_swaps.jsonl` | 36 → 16 | F |
| `fixture_expected_board.jsonl` | 20 | C4 |
| `fixture_v3_ticket_legs.jsonl` → `fixture_expected_tickets.jsonl` | 42 → 5 | D4 |

The saved stage files were also re-run against this report's real outputs: stage B4 on today's 1,413 rows, stage F on the 11 swap rows and stage C4 on the 259 player rows each came back byte-identical.

I checked the expected ticket, swap and status rows against the rules of section 4. Cases covered:

| Case | Expected |
|---|---|
| Note "has been ruled out for Monday's game" | tier OUT |
| Note with "unavailable" or "not expected to play" | tier OUT, not PROBABLE |
| Note "is doubtful" / "is questionable" / "game-time decision" | DOUBTFUL / QUESTIONABLE / QUESTIONABLE |
| Note "is listed as probable" / "is available" | PROBABLE |
| Status Out with a "questionable" note | QUESTIONABLE (the note wins) |
| Status Out with a recap note | OUT |
| Status Day-To-Day with a recap note, "won't return", or "did not practice" | DTD_OTHER |
| "Doubtful" and "probable" in one note; "out" and "questionable" in one note | DOUBTFUL; OUT (the more severe word wins) |
| Out, note 2 h old, snapshot 10 min old | cell `OUT`, must, `VOID_RISK_OUT`, AMBER, FLAG, `swap_player`, `void_p` 0.4416 |
| Questionable, note 3 h old | `QUESTIONABLE_FRESH`, should, `VOID_RISK_INJ`, `void_p` 0.2364 |
| Questionable, note 30 h old | `QUESTIONABLE_OLD`, none, GREEN, `void_p` 0.0134 |
| Probable | none, GREEN, `void_p` 0.0176 |
| Player in the older snapshot only | `NOT_LISTED` (cleared), `void_p` 0.0072 |
| Tracker says Day-To-Day, fresh snapshot says Not listed | v3 flag removed, GREEN |
| Snapshot 200 min old, tracker says Day-To-Day | `avail_src` `tracker_label`, `TRK_DAY_TO_DAY`, should, 0.276 |
| Snapshot 200 min old, tracker label "Doubtful" | `TRK_OTHER_LISTED`, should, 0.276 |
| Ticker key with a position suffix | Matches the label row without the suffix |
| NHL prop | `avail_src` null, `void_cell` null, v3 status unchanged |
| RED leg on a listed player | Stays RED, BLOCK, `exclude` |
| Flagged leg with same-stat candidates | `swap`, level 1, closest mid at or above original − 0.005 |
| Flagged leg with only other-stat candidates | `swap`, level 2 |
| Flagged leg with no candidate | `drop_leg` |
| Closest candidate marked `capped` | Skipped; next candidate chosen |
| Unflagged leg with `rung_capped` | `swap` to a different player, reason `rung_capped` |
| Two candidates at the same mid | The narrower quote is chosen |
| Flagged `*PROT` floor | Replacement comes from the standard series at level 1; `swap_needs_prot_twin` true |
| Dabble slip, 16 legs, one `OUT` player | `dabble_16_ok` true, `DABBLE_OUT_PLAYER`, `rule_check` BLOCK, `p_no_void` 0.501 |
| Dabble slip, 15 legs declared 16 | `DABBLE_NOT_16`, `LEG_COUNT_MISMATCH`, BLOCK, `p_no_void` 0.897 |
| Kalshi ticket with a non-PROT YES prop | `YES_PROP_NOT_PROT`, BLOCK |
| Clean Kalshi ticket of `*PROT` floors and NO ceilings | PASS, `n_yes_prop_exit_covered` equals the floor count |
| Kalshi ticket with a RED leg and a listed player | `worst_status` RED, `audit_check` BLOCK, one "should swap" player |

Parity already demonstrated on real data: stages L2 and B4, run on CLA-272's v3 history rows, reproduce the player-game table that was computed independently from the raw join (Out 15 of 15, fresh Questionable 9 of 20, old Questionable 0 of 14, Probable 0 of 6, Not listed 10 of 1,432).

## 9. Promotion criteria

Nothing is promoted by this report. Gates apply to player-games settled after 2026-12-27 and replace CLA-272's gates for `VOID_RISK_INJ` and the void table.

**Shadow feed (no behaviour change).** The Python tests pass against the jq fixtures; seven consecutive slates with one v4 leg file, one player board and one swap plan each and no schema errors; snapshot age at build time 180 minutes or less on 95% of runs.

**Label source: ESPN tier replaces the tracker label.** On at least 15 new slate dates: the tier × freshness table beats the base rate on void Brier at the player-game level with date-clustered z of −3.0 or lower (the standing forward bar), and beats the tracker-label table in the paired test with z of −2.0 or lower.

**`VOID_RISK_OUT` → "must swap".** At least 20 new `OUT` player-games that still had a quote; void rate 80% or more with a Wilson lower bound of 60% or more. Stop rule: under 50% after 20 retires the cell to "should".

**`QUESTIONABLE_FRESH` → "should swap".** At least 40 new player-games on 15 dates; void rate 15% or more with a Wilson lower bound of 10% or more and at least ten times the unlisted rate; 10% or more in each chronological third. Stop rule: under 8% after 40 retires the hint.

**Swap engine.** At least 300 shadow swaps: replacement found for 95% or more; mean replacement mid no more than 1.0 point below the original; replacement void rate 2% or less; replacement hit rate no more than 2 points under its mid.

**Void table.** Refit at the gate. Listed cells must sit within 5 points of the realised rate on 40 or more player-games before `p_no_void` is shown as a number rather than a rank. Reconsider the shrinkage weight then, counting the change in the ledger.

**Kalshi dollar case.** CLA-272's gate stands: ten graded combos whose only non-hit leg was a void. One is on disk. Until then promote for Dabble first, where a void is known to re-tier the slip.

**Hit-rate use of any tier.** Closed. No tier showed a shortfall; reopening needs CLA-182's bar.

## 10. Multiple-testing ledger for this brief

Rows are also saved as `CLA-300_scripts/ledger_rows.jsonl` for the owner of the ledger to append.

| # | Test | Result | Fixed in advance? |
|---|---|---|---|
| 1 | ESPN tier table vs base rate, tip − 60 | z −3.3 | Yes (primary) |
| 2 | Tier × 24 h freshness, tip − 60 | z −3.3 | Cut fixed before the void table was read |
| 3–4 | Shrinkage weight 5, both tables | z −3.3, −3.3 | No (sensitivity) |
| 5–8 | Tip − 180 and tip − 360, with and without freshness | z −1.5 to −1.9 | Yes |
| 9 | Tracker-label table with a "no row" cell | z −2.9 | Replication |
| 10–11 | Paired tier and tier × freshness vs tracker label | z −1.9, −2.2 | Yes |
| 12 | Dec 26 forward day | One void | Descriptive |
| 13 | Snapshot age split at 180 min | Table in 5.5 | Cap fixed before the split |
| 14 | Hit − mid by tier (three cells, two bands) | Null | Yes |
| 15–16 | Swap replacement cost, strict pool and any-game pool | +0.6 / +0.1 points of mid | Rule fixed before the run |

Sixteen rows. With a Bonferroni factor of 16 the two-sided 5% bar is about |z| = 2.95. Rows 1 and 2 clear it; the paired comparisons do not. The tier word lists are a seventeenth, unscored choice.

## 11. Proposed tickets for the owners (no code was changed)

| ID | Proposal | Evidence | Acceptance test |
|---|---|---|---|
| T1 | Fetch an ESPN injury snapshot whenever a builder or the pre-bet audit runs | Label strength halves when the snapshot is over 180 minutes old; snapshots cluster about 75 minutes before tips | Every build has a snapshot 180 minutes old or less |
| T2 | Take the availability label from the snapshot, not from the tracker's last row (supersedes CLA-272 T2) | 4 players "Not listed" in the tracker and Out on ESPN, 4 voided; 12 tracker-listed players ESPN had cleared, 1 voided | v4 rows show `avail_src` `espn_snapshot` |
| T3 | Keep void legs in the placed-leg extract and the loss-autopsy ledger, with `void_kind` of `dnp` or `protected_exit` | The extract holds 0 void legs among 5,047 ticket-players | Void legs appear with a kind |
| T4 | Record the payout ratio of every scalar-settled combo | One case on disk: $4.41 of $4.91 | A table of scalar tickets with void leg, ask and payout ratio |
| T5 | Find and record the Protected Picks trigger rule | Inferred here from settlement text only | Rule text with source in the placer notes |
| T6 | Extend stage L1 to the NFL snapshots, and find an availability source for NHL skaters and goalies (carried from CLA-272 T5) | `data/raw/nfl_v4/injuries_current_*.json` has the same shape with statuses Active, Questionable, Doubtful, Out and Injured Reserve (800 athlete rows in the Dec 26 file), but it is fetched only a few times a week, so the 180-minute cap would rarely be met. Not tested here: graded tickets hold one NFL leg voided by an absence. No snapshot directory exists under `data/raw/nhl_v2` | Non-null `avail_src` for NFL and NHL legs |
| T7 | Pre-bet audit attaches `void_cell` and `swap_priority` to each receipt; Dabble builder reads player board v2 | Sections 5.2 and 5.8 | Receipts carry the fields; shadow slips hold no "must" player |
| T8 | Grade Dec 26 onward in tracker results, voids included (carried) | `results.jsonl` last written Dec 26 2:05 AM PT | Dec 26 void rows exist |
| T9 | Quarantine unparseable injury snapshots (carried from CLA-058) | Skipped silently here | A manifest of bad files |

## 12. Limits

- One sport and 22 days. The Out-or-Doubtful cell is 16 player-games and the fresh-Questionable cell is 20.
- The forward day holds one void.
- The tier word lists, the 24-hour cut and the 180-minute cap were set in this session. They were fixed before their own outcome tables were read, but not before the data existed.
- The frozen `void_p` values under-predict listed cells by a wide margin. They are ranks.
- The name join uses team, first initial and surname. Two such players on one team would collide; none was seen in the box-score check, which covers 816 player-games.
- The history swap test uses each candidate's quote at its own tip − 60 inside a one-hour window. The production stage uses one as-of for all legs. Players already on a ticket and exposure caps were not modelled.
- Dec 26 outcomes are "did not play" from box scores. Protected exits do not appear in tracker results at all; the tracker holds standard series only.
- The void cost rests on one ticket. The value of exit cover is unobserved, because every ticket that held a protected exit lost elsewhere.
- Today's board was built after first tip from rows stamped before it.
- The Python port (506 lines) and its 31 tests have not been executed. Treat the port as unverified until the parity tests pass.
- Stage B4 as executed ignores a stale snapshot that said Out (section 4.6, item 1). No row in today's file or the history panel is affected, because every snapshot there is under 25 minutes old. Among placed ticket-legs, 198 fell back to the tracker label and one of those (one ticket) had a stale snapshot that said Out.
- NHL, NFL, NCAAB, NCAAF and MLB legs get no availability label. The NFL feed on disk was inspected for shape only.

## 13. Files

All under `research/claude_architect/reports/CLA-300_scripts/`. The README there lists row counts and the exact programs.

| File | Content |
|---|---|
| `stage_l1_espn_extract.jq`, `stage_l1b_label.jq`, `stage_l2_asof_avail.jq`, `stage_b4_overlay.jq`, `stage_c4_player_board.jq`, `stage_f_swap.jq`, `stage_d4_ticket.jq`, `stage_e4_void_postmortem.jq` | The executed stage programs |
| `build_pgx.jq`, `wf_void_tables.jq`, `wf_paired.jq`, `hit_by_tier.jq`, `eval_swap_hist.jq`, `eval_swap_hist_summary.jq`, `snapshot_age_split.jq`, `combo_grades_extract.jq`, `prot_outcome_table.jq` | The executed analysis programs |
| `cla300_availability.py`, `test_cla300_availability.py` | Python port (506 lines) and unittest (31 tests); neither executed |
| `tests/fixture_*.jsonl`, `tests/parity_*.jsonl` | Fixture inputs, jq-built expected outputs, and the three parity re-runs |
| `espn_inj_raw.jsonl`, `espn_labels.jsonl` | 16,475 athlete rows; the same rows with team code, name key and tier |
| `pg.jsonl`, `pgx.jsonl`, `nba_legs_t60.jsonl` | 1,588 player-games (with tiers at three horizons and box outcome); 15,686 NBA legs |
| `box_played.jsonl`, `tokg.jsonl` | Who played in 140 games; game token to ESPN id |
| `shadow_hist_t60_v4_nba.jsonl` | 15,686 v4 history rows |
| `swap_eval_t60.jsonl` | 336 flagged legs with their replacements and outcomes |
| `combo_grades.jsonl`, `void_postmortem_tickets.json` | 737 graded combo rows through Dec 26; the ticket void post-mortem |
| `l2_placed_ticket_legs.jsonl`, `shadow_placed_ticket_legs_v4.jsonl`, `shadow_tickets_placed_v2.jsonl` | 11,130 placed ticket-legs with label at placement; 294 ticket rows |
| `stage_a_quotes_2026-12-27_1120.jsonl`, `in2_today_1120.jsonl`, `shadow_v3_today_1120.jsonl`, `l2_today_1120.jsonl` | Today's inputs as of 11:20 AM PT |
| `shadow_source_status_v4_2026-12-27_1120.jsonl`, `player_board_v2_2026-12-27_1120.jsonl`, `swap_plan_2026-12-27_1120.jsonl` | 1,413 v4 leg rows; 259 player rows; 11 swap rows |
| `ledger_rows.jsonl` | The sixteen ledger rows of section 10 |
| `README.md` | File notes, contracts, how to run each stage, check values, traps |
