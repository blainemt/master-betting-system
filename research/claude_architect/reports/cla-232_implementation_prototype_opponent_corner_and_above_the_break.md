# CLA-232: Implementation prototype for opponent corner and above-the-break three allowance (catalog item NBA-05)

Claude Architect, Worker 8. Written 2026-12-27, 6:40 AM PT. Research and prototype only: no production code, database, order, RFQ, daemon or git state was touched. Dollars moved by this report: $0.

## 1. Summary

**The prototype works and writes a shadow feed for today's slate. The signal it carries should stay at zero weight.** New evidence gathered while building it weakens the one positive result the validation study (CLA-142) left open.

What was built, all under `research/claude_architect/reports/CLA-232_scripts/`:

- Four stage programs that turn the ESPN game files on disk into a pre-game feed: shot-zone counts per game, as-of opponent and player state for any date, shadow rows per player and per game, and leg-level rows for quoted Kalshi threes legs.
- Today's output: 436 shadow rows for the 12-game Dec 27 slate (424 players, 12 games) and 303 leg rows for the tracked threes quotes, written at 6:23 AM PT, six hours before the first tip.
- A test suite: two synthetic fixtures, 32 assertions (all pass) and a look-ahead canary (passes).
- A Python port with 28 unit tests. **The Python was not executed**: Python is refused in this worker session. Every number below came from the `jq` programs; the Python tests compare against the `jq` outputs and must be run before the port is trusted.

What the build found:

1. **The builder is exact.** It reproduces the validation study's as-of sums on 3,965 of 3,965 player-games and its game extract byte for byte.
2. **The pre-registered threes flag did not hold on legs the first study never saw.** The flag marks a YES 1+ threes leg priced 90c to 92c against an opponent that concedes many three-point attempts. On the legs CLA-142 analysed it went 34 of 34. Among the 22 legs in that price band that CLA-142 could not join (Dec 22, 23 and 25), the 6 flagged ones went 4 of 6. Across all 90c+ threes YES legs on games the first study did not analyse, tracked and protected together, flagged legs hit 10 of 13 (77%) against roughly 92c asks; unflagged legs hit about 90%.
3. **Real protected threes contracts show no usable gradient.** On 104 settled `KXNBA3PTPROT` contracts, legs against high-allowance opponents hit 81.8% (ask 87.8c), middle 88.7% (87.4c), low-allowance 90.0% (84.9c). Of those, 42 are on games the first study did not analyse: there the high-allowance group hit 6 of 9, the middle 26 of 27 and the low 6 of 6. The direction is the opposite of the hypothesis; the sample is too small to call it a reversal.
4. **A chronological correction rule never beats the ask.** Learning a shift from earlier flagged legs and applying it to later ones made the Brier score worse in 8 of 8 cells that had enough history.
5. **The feed is built on 74% of the games.** 344 of 466 scheduled games are on disk; the Dec 22, 23 and 26 slates are missing entirely. Tonight's opponents average 23 games on disk and 8 missing. The feed reports this on every row, and the vendor snapshot (which has every game) still agrees with it at r = 0.94.

Recommendation: ship the feed as a zero-weight annotation, keep both hypotheses logging under the pass marks in section 9, and add a hard stop for the threes flag at its seventh miss. No leg, rung, stake or gate changes.

## 2. Terms

- **Corner three / above-the-break three:** a three-point attempt from the straight section of the line near the baseline, or from anywhere else behind the arc.
- **Allowance:** what a defence gives up. Here it always means attempt frequency: the share of opponents' field-goal attempts that are corner threes or above-the-break threes. Accuracy allowed is deliberately excluded (CLA-142 found it carries no forward information and enters with the wrong sign).
- **As-of:** computed only from games whose slate date is strictly before the slate being predicted.
- **Slate date:** tip time in UTC minus 10 hours, as a date.
- **Twin:** the vendor's statistic rebuilt from local play-by-play, so it can be computed as-of any date.
- **Zone index:** the opponent's allowance in each zone relative to the league, weighted by where the player takes his threes (section 4). Its natural log is `log_idx_zone`.
- **Floor / ceiling:** a YES leg on a low rung, or a NO leg on a high rung. "90c+" means the ask is 0.90 or higher.
- **Protected leg:** a leg on a Kalshi `*PROT` series. Every YES player prop must be one.
- **H1, H2:** the two shadow hypotheses CLA-142 pre-registered. H1: YES 1+ threes, ask 0.90 to under 0.93, quote under 5c wide, `log_idx_zone` at least +0.03. H2: YES Over (closing total minus 20) when the two defences' three-point frequency deviations sum to at least +0.015.
- **Brier score:** mean squared difference between a probability and the 0/1 result; lower is better.

## 3. What was built

| Stage | Program | Input | Output |
|---|---|---|---|
| A | `stage_a_zone_counts.jq` | `data/raw/nba_v2/summary/*.json` | `stage_a_games.jsonl`: per game, team and player corner / above-the-break / heave attempts and makes with box lines |
| B | `stage_b_asof_state.jq` | stage A rows, schedule rows, target rows | `stage_b_asof.jsonl`: per target (slate date, player, opponent), sums over strictly earlier games and the derived indices |
| C | `stage_c_shadow.jq` | stage B slate rows, vendor team rows | `shadow_nba05_2026-12-27.jsonl`: schema `cla232.nba05.v1` |
| D | `stage_d_leg_flags.jq` | stage C rows, tracker quotes | `shadow_legs_nba05_2026-12-27.jsonl`: schema `cla232.nba05.leg.v1` |

Stage B is keyed by date, not by game. That one design choice does three jobs: it scores an upcoming slate, it attaches features to legs from games whose box score is not on disk, and it makes look-ahead structurally impossible (every filter is `slate date < target date`).

A target row is `{tg, slate, opp}` plus any one player key: an ESPN id, a display name, or the player segment of a Kalshi ticker. That is how the same program served today's forecast players, tracked legs, settled contracts and Dabble legs.

Execution status, stated plainly:

- The four stage programs ran as inline one-line `jq` calls. The `.jq` files are those programs re-flowed over several lines by hand; the files themselves were not executed, because `jq -f` is refused here.
- `zone3_allowance.py` and `test_zone3_allowance.py` were written but never run. Run `python3 zone3_allowance.py --selftest` and `python3 -m unittest test_zone3_allowance -v` first.

## 4. Feature definitions

Zone rule on ESPN shot coordinates (basket at x = 25, y = 0, in feet): a three-point attempt is a **corner three when y ≤ 9**, a **heave when y > 33, y < −8 or the coordinate is missing**, and **above the break** otherwise. Heaves are dropped. Free throws are excluded.

For opponent B on slate date d, with `S(x)` the sum over B's games before d of what the offences facing B did, and the same sums over all team-games before d for the league:

```
c3f_B  = S(corner 3PA) / S(FGA)             ab3f_B = S(above-break 3PA) / S(FGA)
idx_corner = c3f_B / c3f_league             idx_atb   = ab3f_B / ab3f_league
idx_flat   = (c3f_B + ab3f_B) / (c3f_league + ab3f_league)
dev3_B     = (c3f_B + ab3f_B) - (c3f_league + ab3f_league)
```

For player i, over his last 20 games played before d:

```
corner_share_i = (corner 3PA_i + 2.76) / (corner 3PA_i + above-break 3PA_i + 10)
idx_zone       = corner_share_i * idx_corner + (1 - corner_share_i) * idx_atb
log_idx_zone   = ln(idx_zone)
```

The 2.76 and 10 shrink a thin sample toward the league corner share of 27.6%. They are frozen at CLA-142's values so that H1 is tested on the rule as registered.

Game level: `game_xtf = dev3(home defence) + dev3(away defence)`.

Mechanical upper bound, an annotation for the pre-bet audit and never a model input:

```
ub_attempt_mult  = 1 + 0.61 * (idx_flat - 1)              0.61 = team-level carry-over measured in CLA-142
ub_dp_yes_1plus  = P(Poisson(mu3 * ub_attempt_mult) >= 1) - P(Poisson(mu3) >= 1)
ceil_rung        = smallest k >= 2 with P(Poisson(mu3) >= k) <= 0.10
ub_dp_no_ceiling = P(Poisson(mu3) >= ceil_rung) - P(Poisson(mu3 * ub_attempt_mult) >= ceil_rung)
```

`mu3` is the player's mean made threes over the window. The measured player-level pass-through in CLA-142 was about a third of the team figure, so the true effect is smaller than this bound. On today's slate the bound runs from −2.8 to +2.5 points on a 1+ floor and from −1.9 to +2.3 points on a NO ceiling.

Thresholds and flags:

| Flag | Rule | Purpose |
|---|---|---|
| `ZONE_HI` / `ZONE_LO` | status OK or OK_STALE and `log_idx_zone` ≥ +0.03 / ≤ −0.03 | Top 27% / bottom 32% of player-games in the box panel (SD of the log index is 0.067) |
| `H1_PLAYER` | `ZONE_HI`, at least 1 three-point attempt and 15 minutes per game in the window | Player side of H1; the leg rule adds side, rung, ask band and quote width |
| `H2_GAME` | both defences have 8+ games and `game_xtf` ≥ +0.015 | H2 |
| `CORNER_SPECIALIST` | 20+ classified threes in the window, 45%+ from the corners | Information only |
| `TWIN_VENDOR_SPLIT` | twin says HI and the vendor log index is below zero, or the reverse | Data-quality check |
| `STALE_OPP_WINDOW`, `STALE_PLAYER_WINDOW` | more than 3 days since the last game on disk | Data quality |
| `INCOMPLETE_OPP_WINDOW` | more than 25% of the opponent's scheduled games are not on disk | Data quality |
| `TEAM_CHANGED`, `LISTED_OUT` | last team on disk differs from tonight's team; injury status "Out" | Context |

Status: `NO_HISTORY` (no earlier game), `THIN_SAMPLE` (player or opponent under 8 games; no hypothesis flag is set), `OK_STALE`, `OK`.

Vendor tier: the Cleaning the Glass defence frequency file dated Dec 26 is carried as `vendor_idx_corner`, `vendor_idx_atb`, `vendor_idx_flat` and `vendor_log_idx_zone`, **only when the slate date is strictly after the snapshot date**. For any earlier slate the fields are null. CLA-142 showed that joining this snapshot to earlier games fakes a result (slope 0.82 against 0.05 as-of).

## 5. Data

| Source | Use | Size |
|---|---|---|
| `data/raw/nba_v2/summary/*.json` | ESPN box scores and play-by-play with shot coordinates | 344 games, slates Oct 20 to Dec 25 |
| `data/raw/nba_v2/scoreboard/2026-1*.json` | Regular-season schedule, to count games not on disk | 482 events; 466 before Dec 27 |
| `data/predictions/nba_2026-12-27.json` | Slate players, injury status, projected minutes (built 12:01 AM PT) | 424 players in 12 games |
| `data/_guardian_paid_feeds/cleaning_the_glass/2026-12-26/league_defense_shooting_frequency_12_26_2026.csv` | Vendor tier, post-snapshot slates only | 30 teams |
| `research/forward_tracker/log.jsonl` | Today's tracked threes quotes | 303 legs, one 6:08 AM PT slot |
| `CLA-147_scripts/legs147x.jsonl` | Tracked Kalshi legs with ask, bid, result (plain series) | 6,890 threes and points legs, Dec 3 to 25 |
| `CLA-057_scripts/dataset_a_dedup.jsonl` | Settled placed Kalshi contracts with ask and result | 2,107 threes and points contracts, of which 105 `KXNBA3PTPROT` and 126 `KXNBAPTSPROT` |
| `CLA-142_scripts/oof142.jsonl` | Out-of-fold box-score rung probabilities | 18,037 threes rungs |
| `CLA-088_scripts/legs_u.jsonl` | Graded Dabble legs | 196 NBA threes legs |

### 5.1 Completeness

| Measure | Value |
|---|---|
| Scheduled regular-season games before Dec 27 | 466 |
| On disk | 344 (73.8%) |
| Missing, Nov 18 to Nov 30 | 93 |
| Missing, Dec 22 / Dec 23 / Dec 25 / Dec 26 | 3 / 15 / 3 / 8 |
| Tonight's 24 opponents: mean games on disk / missing | 23.0 / 8.0 |
| Player rows flagged `INCOMPLETE_OPP_WINDOW` | 301 of 424 |
| Player rows with status OK / OK_STALE | 18 / 305 |

This is the main operational gap. The index is a season-long rate, so missing games add noise without bias, and the vendor comparison in section 6.3 shows the damage is modest. But a live feed should not run on a quarter of the schedule missing, and the Dec 22 to 26 hole means every window built this morning is two to seven days old.

## 6. Verification

### 6.1 Parity with the validation study

| Check | Result |
|---|---|
| Stage A output against `CLA-142_scripts/g142.jsonl` | identical (`cmp`), 344 games |
| Opponent block, all earlier games | 3,965 of 3,965 equal |
| Opponent block, last ten games | 3,965 of 3,965 |
| League block | 3,965 of 3,965 |
| Player 20-game window sums, window length, games played | 3,965 of 3,965 each |
| Tracked threes YES legs at 90c+ in the CLA-142 join | 127 legs, 8 misses: same as CLA-142 section 7.1 |

The date-keyed builder joins 6,677 of the 6,890 tracked legs (players and opponents with 8+ games), against 5,377 for CLA-142's game-keyed join. The 1,300 extra legs are almost all from Dec 22, 23 and 25, and serve as a holdout in section 7.

### 6.2 Fixtures and assertions

- `tests/fixture_summary.json`: one synthetic game with 14 plays, one per branch: a corner make, a miss on the y = 9 boundary, a y = 10 attempt, a negative-y corner, a heave, an out-of-range coordinate, a missing coordinate, a two-pointer, a free throw, a player who did not play. Expected counts were worked out by hand before the run and matched.
- `tests/fixture_stage_b_inputs.jsonl`: 36 synthetic games among three teams, three phantom schedule rows, and 11 targets covering: a full window, a thin window, a slate before any game, an unknown player, a name-only target, two Kalshi-prefix targets (hyphenated surname, curly apostrophe), a player whose last team differs from tonight's, and a player listed out.
- `tests/assertions.jq`: 32 assertions over the three stage outputs, including four values recomputed by hand (corner share 12.76/92, the log zone index, `game_xtf`, the Poisson upper bound). **32 of 32 pass.**
- Look-ahead canary: stage B was re-run with every game from Nov 10 on deleted. The rows for the Oct 30 and Nov 9 slates are identical in both runs; the Dec 7 rows differ, as they should.
- Row-level guards in the validator: feature date strictly before the slate date, vendor snapshot strictly before the slate date, no accuracy-allowed field, `promoted = false`, `action = "NONE"`, stake change $0.00.

### 6.3 Twin against the vendor on today's slate

Today is the first slate on which the Dec 26 snapshot may legally be used. For the 24 opponents:

| Index | Correlation, twin vs vendor |
|---|---:|
| Corner | 0.981 |
| Above the break | 0.893 |
| All threes (flat) | 0.938 |
| Player-level log zone index (323 eligible players) | 0.941 |

Of 85 players the twin flags `ZONE_HI`, the vendor index puts 75 at +0.03 or higher; of 72 `ZONE_LO`, 70. Three players get opposite signs (`TWIN_VENDOR_SPLIT`). The twin is good enough to carry the hypothesis log, with the vendor value alongside as a cross-check.

## 7. Walk-forward results

### 7.1 Design

- Every feature is as-of (section 3). Flags use the fixed cut of ±0.03 chosen in CLA-142, so nothing is tuned here.
- Leg results are compared with the ask at the logged quote time. Tracked legs need a quote under 5c wide. Placed contracts carry no bid, so no width filter applies to them.
- Standard errors are clustered on slate date for tracked legs and on game for placed contracts (which span only five or six dates).
- "Analysed" legs are those CLA-142 joined and reported on. "Newly joined" legs are the ones only the date-keyed builder reaches. CLA-142's thresholds were chosen on the analysed legs, so the out-of-sample evidence is the newly joined legs plus the placed contracts on games CLA-142 did not analyse. A protected contract and the plain leg on the same player, game and rung settle on the same event, so section 7.4 splits the protected contracts by whether CLA-142 had already analysed that event.
- Caveat on the newly joined legs: they sit on Dec 22, 23 and 25, where windows were 2 to 4 days stale and 6 to 8 opponent games were missing. A feed run live on those days would have had the same gaps.

### 7.2 Box-score panel (out-of-fold rungs from CLA-142, threes)

Baseline probability from the player's own last-20 mean; floors are rungs rated 0.90+, ceilings are NO legs rated 0.90+.

| Set | Zone class | Rungs (player-games) | Hit rate | Mean predicted | Brier |
|---|---|---:|---:|---:|---:|
| Floors | HI | 35 (34) | 0.9429 | 0.9242 | 0.05507 |
| Floors | MID | 70 (60) | 0.9286 | 0.9304 | 0.06579 |
| Floors | LO | 44 (42) | 0.9318 | 0.9259 | 0.06242 |
| Ceilings (NO) | HI | 2,537 (667) | 0.9728 | 0.9729 | 0.02562 |
| Ceilings (NO) | MID | 3,837 (1,009) | 0.9726 | 0.9728 | 0.02585 |
| Ceilings (NO) | LO | 3,022 (795) | 0.9782 | 0.9733 | 0.02080 |

Floors are flat across classes. NO ceilings against low-allowance opponents hit half a point more than predicted, the direction the mechanism implies and well inside its upper bound. An expanding correction (shift learned only from earlier dates, applied from the 20th flagged rung on) does not help:

| Set, flag | Rungs scored | Hit | Baseline Brier | Brier with correction |
|---|---:|---:|---:|---:|
| Floors, HI | 15 | 0.9333 | 0.06166 | 0.06672 |
| Floors, LO | 23 | 0.9130 | 0.07919 | 0.08232 |
| Ceilings, HI | 2,363 | 0.9725 | 0.025946 | 0.026030 |
| Ceilings, LO | 2,884 | 0.9785 | 0.020529 | 0.020625 |

### 7.3 Tracked Kalshi threes legs (plain series, quote under 5c)

YES legs at 90c+:

| Set | Zone class | Legs | Dates | Misses | Hit | Ask | Hit − ask (SE) | Brier vs ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Analysed | HI | 39 | 12 | 0 | 1.0000 | 0.9128 | +0.087 (0.002) | 0.00776 |
| Analysed | MID | 59 | 12 | 4 | 0.9322 | 0.9137 | +0.019 (0.027) | 0.06594 |
| Analysed | LO | 29 | 12 | 4 | 0.8621 | 0.9148 | −0.053 (0.067) | 0.12327 |
| Newly joined | HI | 11 | 3 | 2 | 0.8182 | 0.9200 | −0.102 (0.101) | 0.15393 |
| Newly joined | MID | 23 | 3 | 4 | 0.8261 | 0.9196 | −0.094 (0.059) | 0.15012 |
| Newly joined | LO | 6 | 2 | 0 | 1.0000 | 0.9217 | +0.078 (0.008) | 0.00642 |

The H1 cell exactly as registered (ask 0.90 to under 0.93):

| Set | Zone class | Legs | Misses | Hit | Ask |
|---|---|---:|---:|---:|---:|
| Analysed | HI (flagged) | 34 | 0 | 1.0000 | 0.9088 |
| Analysed | MID / LO | 49 / 25 | 2 / 4 | 0.9592 / 0.8400 | 0.9088 / 0.9112 |
| Newly joined | HI (flagged) | 6 | 2 | 0.6667 | 0.9067 |
| Newly joined | MID / LO | 13 / 3 | 3 / 0 | 0.7692 / 1.0000 | 0.9100 / 0.9067 |

The ordering HI > MID > LO in the analysed legs reverses in the newly joined legs. The two flagged misses are Tyrese Maxey 1+ against Houston and LaMelo Ball 2+ against Milwaukee, both on Dec 23. Ball's leg is a 2+ rung, so under the strict 1+ wording the flagged count is 4 of 5.

NO legs at 90c+ (for a NO leg the favourable class is LO):

| Set | Zone class | Legs | Hit | Ask | Hit − ask (SE) |
|---|---|---:|---:|---:|---:|
| Analysed | HI | 156 | 0.9551 | 0.9344 | +0.021 (0.019) |
| Analysed | MID | 266 | 0.9361 | 0.9354 | +0.001 (0.015) |
| Analysed | LO | 211 | 0.9336 | 0.9366 | −0.003 (0.018) |
| Newly joined | HI | 45 | 0.9778 | 0.9336 | +0.044 (0.017) |
| Newly joined | MID | 49 | 0.9388 | 0.9353 | +0.004 (0.023) |
| Newly joined | LO | 46 | 0.8478 | 0.9448 | −0.097 (0.066) |

On tracked NO legs the gradient runs against the mechanism in both sets (pooled: 96.0% of 201 against permissive opponents, 91.8% of 257 against stingy ones). On placed plain NO contracts (next section) it runs with it. The three leg sources disagree in sign, which is what an absent effect looks like.

### 7.4 Settled placed contracts

Protected threes YES (`KXNBA3PTPROT`), every contract with features, five dates from Nov 10 to Dec 25:

| Ask band | Zone class | Contracts | Games | Misses | Hit | Ask | Hit − ask (SE) | Brier vs ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| All | HI | 22 | 13 | 4 | 0.8182 | 0.8780 | −0.060 (0.106) | 0.15845 |
| All | MID | 62 | 21 | 7 | 0.8871 | 0.8740 | +0.013 (0.054) | 0.09255 |
| All | LO | 20 | 12 | 2 | 0.9000 | 0.8488 | +0.051 (0.061) | 0.07801 |
| All | all | 104 | 29 | 13 | 0.8750 | 0.8700 | +0.005 (0.039) | 0.10369 |
| 90c+ | HI | 10 | 6 | 2 | 0.8000 | 0.9270 | −0.127 (0.191) | 0.16789 |
| 90c+ | MID | 26 | 15 | 1 | 0.9615 | 0.9287 | +0.033 (0.041) | 0.03919 |
| 90c+ | LO | 3 | 3 | 0 | 1.0000 | 0.9133 | +0.087 (0.003) | 0.00753 |
| H1 cell (1+, 0.90–0.93) | HI | 4 | 4 | 1 | 0.7500 | 0.9075 | | |
| H1 cell (1+, 0.90–0.93) | MID + LO | 12 | 10 | 0 | 1.0000 | 0.9146 | | |

Protected threes legs as a whole are priced right (87.5% against 87.0c). The flag does not find the safer ones: the flagged group is the worst of the three in every band.

Sixty-two of the 104 contracts (56 of the 60 dated Dec 21) are on a player, game and rung that CLA-142 had already analysed as a plain leg, so they are not new evidence. Split on that:

| Event | Zone class | Contracts | Misses | Hit | At 90c+: contracts, misses |
|---|---|---:|---:|---:|---|
| Already analysed by CLA-142 | HI | 13 | 1 | 0.923 | 7, 0 |
| Already analysed by CLA-142 | MID | 35 | 6 | 0.829 | 15, 1 |
| Already analysed by CLA-142 | LO | 14 | 2 | 0.857 | 2, 0 |
| Not analysed before | HI | 9 | 3 | 0.667 | 3, 2 |
| Not analysed before | MID | 27 | 1 | 0.963 | 11, 0 |
| Not analysed before | LO | 6 | 0 | 1.000 | 1, 0 |

The already-analysed events repeat the first study's pattern (flagged group best). The 42 new events reverse it (flagged group worst). In the H1 cell, three of the four flagged contracts are Dec 21 events from the analysed set, and all three hit; the one new event, Ayo Dosunmu on Dec 23, missed.

Other placed sets at 90c+:

| Series, side | HI: n, hit, ask | MID: n, hit, ask | LO: n, hit, ask |
|---|---|---|---|
| `KXNBA3PT` YES | 24, 0.9167, 0.9190 | 31, 0.8710, 0.9158 | 26, 0.9615, 0.9204 |
| `KXNBA3PT` NO | 85, 0.8941, 0.9326 | 127, 0.8976, 0.9349 | 82, 0.9512, 0.9318 |
| `KXNBAPTSPROT` YES (all asks) | 20, 0.8500, 0.8617 | 58, 0.7414, 0.8698 | 26, 0.6538, 0.8569 |

The protected points row repeats a known problem (protected points floors hit 74% against 86.5c asks across 104 contracts). Their shortfall is smaller against high-allowance opponents (−1 point) than against low-allowance ones (−20 points). With 20 and 26 contracts on three dates the difference is about 1.6 standard errors, CLA-142 found no points effect on 12,375 box-score rungs, and this is one of roughly 40 cells read in this report. It is logged, not acted on.

### 7.5 Independent count for H1

Pooling the newly joined tracked legs with the protected contracts on events not analysed before, and counting each player-game-rung once among flagged legs (the Ball leg appears in both sets):

| Group, YES threes at 90c+ | Legs | Misses | Hit |
|---|---:|---:|---:|
| Flagged (`log_idx_zone` ≥ +0.03) | 13 distinct | 3 | 76.9% |
| Not flagged | 41 (29 tracked + 12 protected, not de-duplicated) | 4 | about 90% |

Under H1's strict wording (1+ rung, ask 0.90 to under 0.93) there are 6 new flagged legs with 2 misses: five tracked legs with one miss (Maxey) and one protected contract that missed (Dosunmu). If flagged legs truly missed only 4% of the time, two or more misses in 6 has a 2.2% chance; if they are simply priced at their asks (9% misses), 9.5%. These legs predate the registered test window (games after Dec 26), so the formal count starts tonight at zero. They are still the best available read, and they say the 34-of-34 was luck.

### 7.6 Chronological correction rule against the ask

For each date, a logit shift is estimated from flagged legs on earlier dates only (zero until 20 exist) and applied to that date's flagged legs.

| Leg set, flag | Legs scored | Dates | Hit | Mean ask | Mean corrected | Brier, ask | Brier, corrected |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tracked threes YES 90c+, HI | 30 | 6 | 0.9333 | 0.9163 | 0.9407 | 0.06122 | 0.06394 |
| Tracked threes YES 90c+, LO | 14 | 6 | 1.0000 | 0.9186 | 0.8078 | 0.00690 | 0.03914 |
| Tracked threes YES all asks, HI | 246 | 13 | 0.7967 | 0.8153 | 0.7993 | 0.15142 | 0.15237 |
| Tracked threes NO 90c+, HI | 172 | 13 | 0.9593 | 0.9334 | 0.9400 | 0.03926 | 0.03980 |
| Tracked threes NO 90c+, LO | 236 | 15 | 0.9110 | 0.9383 | 0.9213 | 0.08138 | 0.08190 |
| Tracked points YES 90c+, HI | 16 | 3 | 0.8750 | 0.9156 | 0.7916 | 0.10994 | 0.11638 |
| Placed threes NO 90c+, HI | 60 | 9 | 0.9000 | 0.9307 | 0.8409 | 0.09109 | 0.09720 |
| Placed threes NO 90c+, LO | 55 | 8 | 0.9455 | 0.9285 | 0.9212 | 0.05217 | 0.05353 |

Eight of eight cells are worse than the raw ask. Protected threes had only two flagged contracts after the 20-leg warm-up, too few to score.

### 7.7 Dabble

Of 196 graded Dabble NBA threes legs, 86 join with 8+ games on both sides (the rest fall in October and the thin November stretch). "Favourable" is a More leg against a high-allowance opponent or a Less leg against a low-allowance one.

| Class | Legs | Dates | Hit | Mean model probability | Brier |
|---|---:|---:|---:|---:|---:|
| Favourable | 21 | 10 | 0.667 | 0.625 | 0.2277 |
| Neutral | 37 | 11 | 0.595 | 0.638 | 0.2475 |
| Unfavourable | 28 | 10 | 0.643 | 0.630 | 0.2424 |

No gradient (favourable minus unfavourable is 2.4 points with a standard error near 14). Points legs: 23 joined, too few to read.

### 7.8 What this means for each leg class

| Leg class | Evidence | Decision |
|---|---|---|
| Protected star floors (`KXNBA3PTPROT`, `KXNBAPTSPROT` YES) | No gradient on 104 protected threes contracts; H1 fails out of sample; points cell unexplained and thin | No selection change. Annotate only |
| Right-tail breakouts and NO ceilings | Sign flips between tracked and placed NO legs; correction rule worse than the ask; `KXNBA3PT` NO at 80c+ is refused by gate rule BP-59 anyway | No change. `bp59_blocked` recorded on each leg row |
| Tail-total and spread boosters | CLA-142 found no residual against the close; H2 rests on 47 games with no mechanism | Log `game_xtf` and `H2_GAME`; no booster change |
| Dabble 16-leg slips | No gradient on 86 legs | No change. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | A flag that does not move hit rate against the ask cannot raise multiplier per unit of risk | No change |
| Pre-bet audit and post-mortem | The feed gives a bounded, sourced annotation and a clean log for the two open hypotheses | Adopt as zero-weight annotation |

## 8. Today's output (Dec 27 slate, written 6:23 AM PT)

| Item | Value |
|---|---|
| Player rows / game rows | 424 / 12 |
| Status | OK 18, OK_STALE 305, THIN_SAMPLE 69, NO_HISTORY 32 |
| `ZONE_HI` / `ZONE_LO` | 85 / 72 |
| `H1_PLAYER` | 57 (50 not listed out) |
| `H2_GAME` games | 4: OKC at HOU (+0.059), BKN at NYK (+0.063), MIL at ORL (+0.019), IND at DEN (+0.017) |
| Most permissive defences tonight (flat index) | OKC 1.116, NYK 1.110, BKN 1.037, MIL 1.035 |
| Least permissive | SAS 0.876, MIN 0.925, POR 0.933, DET 0.939 |
| Tracked threes legs / joined to a player row | 303 / 290 |
| YES 1+ legs in the H1 ask band | 16: 3 HI, 11 MID, 2 LO |
| H1-flagged legs | Trey Murphy III (BKN at NYK) 92c, Fred VanVleet (OKC at HOU) 91c, Darius Acuff Jr. (UTA at SAC) 92c |
| NO threes legs refused by BP-59 | 141 of 195 |

The tracker has no `KXNBA3PTPROT` quote for today, so each leg row records the protected twin ticker with `prot_ask: null`. H1 is scored against the protected ask; until that quote is captured the three flagged legs count toward the log on the plain ask only. Nothing is placed, changed or sized from these rows.

## 9. Promotion and kill criteria

The feed stays at zero weight. The table fixes, in advance, what would change that.

| Item | Rule, fixed now | Pass mark on games after 2026-12-26 | Stop rule |
|---|---|---|---|
| H1 (from CLA-142, unchanged) | YES 1+ threes, ask 0.90 to under 0.93, quote under 5c wide, `H1_PLAYER`, not listed out; score against the `*PROT` ask | At least 150 flagged legs on 25+ slate dates with at most 6 misses; unflagged legs in the same band no better than ask + 1 point; same direction in both date halves | **New:** close H1 at the 7th flagged miss, whenever it comes |
| H2 (from CLA-142, unchanged) | YES Over (close − 20), `H2_GAME` | At least 60 flagged games with at most 2 finishing 20+ under the close; unflagged rate at least 8%; hit at least 2 points above the Kalshi ask | Close at the 3rd flagged game finishing 20+ under |
| Any other use on player legs | `log_idx_zone` logged before tip | 600+ settled legs at 90c+ under 5c wide on 25+ dates; walk-forward Brier change against the ask of −0.0005 or better and more than 2 standard errors below zero; top-minus-bottom class gap of 2+ points at clustered z ≥ 2.5; same sign in both halves and in the 0.85–0.90, 0.90–0.93 and 0.93+ bands | After 600 legs, gap under 1 point or a sign change between halves: stop logging and close NBA-05 |

What the H1 pass mark means: if flagged legs are simply priced at their asks (about 9% misses), the chance of passing is 1.5%; at a true 4% miss rate it is 61%; at 2% it is 97%. The test is hard to pass by luck.

Data preconditions before any of the counts above are trusted:

1. The summary folder is backfilled so that no team has more than 2 scheduled games missing, and `INCOMPLETE_OPP_WINDOW` appears on under 5% of rows.
2. The Python port passes its self-test and all 28 unit tests, and its output on a real slate matches the `jq` output row for row.
3. The protected-series quote is captured for flagged legs.

Hard rules regardless of outcome:

- Never add an accuracy-allowed or makes-allowed field. The validator rejects any feature key containing `acc` or `pct`.
- Never use a vendor snapshot for a slate on or before its own date. The builder nulls the fields; the validator rejects a row that carries them.
- A row with status `THIN_SAMPLE` or `NO_HISTORY` never carries a hypothesis flag.

## 10. Shadow-output schema

Files are JSON Lines. Suggested production path: `research/shadow/nba05_zone_allowance/<slate>.jsonl` and `<slate>_legs.jsonl` (nothing was created there).

### 10.1 Player row (`schema_version: "cla232.nba05.v1"`, `row_type: "player"`, 32 keys)

| Field | Type | Meaning |
|---|---|---|
| `generated_at_utc` | string | Write time; must precede `tip_utc` |
| `sport`, `slate_date`, `espn_event_id`, `tip_utc` | string | Game identity |
| `team`, `opponent`, `home_away` | string | ESPN team codes |
| `kalshi_teams` | string | Away code then home code, as in the ticker (for example `OKCHOU`) |
| `player_id`, `player_name` | string | ESPN athlete id and display name |
| `player_key` | string | Lower-case name, suffix and punctuation removed (Dabble join) |
| `kalshi_player_prefix` | string | Team code + first initial + surname, as in the ticker before the jersey number |
| `position`, `tier`, `status` | string | `tier` is `pbp_twin` or `none`; status as in section 4 |
| `asof_last_player_slate`, `asof_last_opp_slate`, `feature_max_game_date` | string | Latest games used; all strictly before `slate_date` |
| `days_since_player_game`, `days_since_opp_game` | int | Staleness of the windows on disk |
| `features` | object | 37 keys, below |
| `context` | object | `injury_status`, `projected_minutes`, `forecast_generated` |
| `flags` | array | Section 4 |
| `applies_to` | array | `KXNBA3PTPROT`, `KXNBA3PT`, `KXNBAPTSPROT`, `KXNBAPTS`, `dabble:player_threes`, `dabble:player_threes_alternate`, `dabble:player_points` |
| `promoted`, `action`, `leg_adjust_pp`, `max_stake_change_usd` | false, `"NONE"`, 0.0, 0.0 | Constant while in shadow |
| `notes` | string | Plain-language scope statement |

`features`: `opp_games_prior`, `opp_games_scheduled`, `opp_games_missing`, `opp_fga_allowed`, `opp_c3a_allowed`, `opp_ab3a_allowed`, `opp_c3_freq_allowed`, `opp_ab3_freq_allowed`, `lg_c3_freq`, `lg_ab3_freq`, `lg_team_games`, `idx_corner`, `idx_atb`, `idx_flat`, `idx_flat_l10`, `player_games_window`, `player_3pa_window`, `player_corner_3pa_window`, `player_corner_share`, `idx_zone`, `log_idx_zone`, `log_idx_zone_l10`, `threes_made_mean_l20`, `threes_att_mean_l20`, `minutes_mean_l20`, `pts_from_threes_share`, `own_def_3freq_dev`, `game_xtf`, `ub_attempt_mult`, `ub_dp_yes_1plus`, `ceil_rung`, `ub_dp_no_ceiling`, `vendor_snapshot_date`, `vendor_idx_corner`, `vendor_idx_atb`, `vendor_idx_flat`, `vendor_log_idx_zone`. Rates and indices are rounded to four decimals; flags are computed before rounding.

### 10.2 Game row (`row_type: "game"`, 20 keys)

Identity fields as above plus `home`, `away`; `features`: `home_def_games_prior`, `away_def_games_prior`, `home_def_games_missing`, `away_def_games_missing`, `home_def_3freq_dev`, `away_def_3freq_dev`, `lg_3_freq`, `game_xtf`, `vendor_snapshot_date`, `vendor_game_xtf`; `flags`: `H2_GAME`, `STALE_DEF_WINDOW`; `applies_to`: `KXNBATOTAL`, `KXNBATEAMTOTAL`. The vendor's frequencies use a different denominator, so `vendor_game_xtf` is not comparable with the 0.015 cut and sets no flag.

### 10.3 Leg row (`schema_version: "cla232.nba05.leg.v1"`, 34 keys)

`ticker`, `series`, `side`, `rung`, `espn_event_id`, `player_name`, `kalshi_player_prefix`, `tip_local`, `quote_logged_at`, `quote_before_tip`, `ask`, `bid`, `width`, `cal_p`, `model_p`, `is_prot`, `prot_twin_ticker`, `prot_ask`, `joined`, `status`, `log_idx_zone`, `zone_class` (`HI`, `MID`, `LO`, `NA`), `player_flags`, `flag_h1`, `bp59_blocked`, `promoted`, `action`, `gate_decision_changed`, `max_stake_change_usd`, `result` (null until settlement), plus `schema_version`, `generated_at_utc`, `sport`, `slate_date`.

### 10.4 How each consumer reads it

| Consumer | Join | Reads | Must not |
|---|---|---|---|
| Kalshi parlay builder | `espn_event_id` + `kalshi_player_prefix` (ticker player segment without the jersey number); `kalshi_teams` for game rows | `status`, `flags`, `log_idx_zone`; writes `zone_class` next to each candidate leg in its own log | Add, drop, re-rung or re-size a leg while `promoted` is false. YES props stay on the `*PROT` series; `ceil_rung` is never a reason to move to a tighter rung. If a ceiling rung is at its exposure cap, the builder switches player as today |
| Dabble 16-leg builder | `slate_date` + `player_key` | `flags`, `idx_flat` as an annotation on threes and points legs | Change the slip. Slips stay at exactly 16 legs |
| Pre-bet audit | leg row by `ticker`, or player row as above | One line per threes or points leg: zone class, flat index, upper-bound change, and data-quality flags. `STALE_*` and `INCOMPLETE_OPP_WINDOW` are warnings about the feed, not about the bet | Fail or pass a ticket on this feed |
| Post-mortem | leg row by `ticker` | Fills `result`; keeps running counts of H1 flagged legs and misses, H2 flagged games, and class-by-class hit minus ask | Attribute a miss to the opponent index while the feature is unpromoted |

## 11. Standing rules

- **Scope:** NBA only, one of the six core sports. No soccer, tennis, UFC or other sport was read.
- **Protected Picks and `*PROT`:** unchanged. Every Kalshi parlay keeps Protected Picks enabled and every YES player prop stays on a `*PROT` series. H1 concerns a YES threes prop, so it is scored on `KXNBA3PTPROT`; the leg row carries the protected twin ticker.
- **Exposure caps:** no rung is proposed. If a safer ceiling rung is at its cap, the rule remains to switch to a different player.
- **Dabble:** slips stay at exactly 16 legs.
- **Priority:** every test scores hit rate and calibration against the ask, not quote EV.
- **Stakes:** $0.00 change on every row. No bet, RFQ, commit or push was made.

## 12. Limitations

- The Python port and its tests have never run. The `.jq` files are hand re-flowed copies of the executed one-line programs and were not themselves executed.
- One partial season, 344 of 466 games. The out-of-sample evidence is small: 40 newly joined tracked threes YES legs at 90c+ on three dates, and 42 protected threes contracts on events the first study had not analysed (the other 62 of the 104 repeat its events on a different series). It is enough to say the in-sample 34-of-34 does not replicate; it is not enough to estimate a true effect.
- Newly joined legs were scored with stale, incomplete windows. That matches what a live feed would have had on those days, but a complete feed could behave differently.
- Placed contracts are a selected sample (the builder chose them) with no bid on record, so wide quotes cannot be filtered out. Asks are as recorded at placement.
- The twin has no garbage-time filter and a different denominator from the vendor (correlation 0.94 on the flat index today).
- Defence rates are not adjusted for the strength of offences faced.
- About 40 leg-outcome cells were read in section 7. The protected-points gradient (about 1.6 standard errors) is the only one that stands out, which is what chance produces at that count.
- 13 of today's 303 tracked legs did not join a player row (prefix mismatch); two protected threes tickers in the settled-contract file did not fit the ticker pattern.
- Line numbers for gate rule BP-59 (`research/live_snipe/preplacement_gate.py:159-160`, `NBA3PT_NO_VETO_PRICE = 0.80`) are as read at 6:13 AM PT on Dec 27; the file had 4,060 lines at 6:36 AM.

## 13. Files

All under `research/claude_architect/reports/CLA-232_scripts/`; `README.md` there has the run order, golden values, scoring helpers and traps.

| File | Rows | Content |
|---|---:|---|
| `stage_a_zone_counts.jq`, `stage_b_asof_state.jq`, `stage_c_shadow.jq`, `stage_d_leg_flags.jq` | | The four stage programs |
| `zone3_allowance.py`, `test_zone3_allowance.py` | | Python port and 28 unit tests (not executed) |
| `tests/` | | Two fixtures, four golden outputs, `assertions.jq` (32 checks) |
| `shadow_nba05_2026-12-27.jsonl` | 436 | Today's player and game rows |
| `shadow_legs_nba05_2026-12-27.jsonl` | 303 | Today's leg rows |
| `stage_a_games.jsonl`, `sched.jsonl`, `stage_b_asof.jsonl` | 344, 482, 7,136 | Stage outputs and schedule |
| `legs232.jsonl` | 8,997 | Tracked and placed legs with features (`in142` marks CLA-142's join) |
| `vendor_def_2026-12-26.jsonl`, `targets_*.jsonl`, `stage_b_dabble.jsonl`, `trk_3pt_2026-12-27.jsonl` | | Inputs and intermediate extracts |
