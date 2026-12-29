# CLA-087 — Cross-Sport Booster Independence, Correlation and Exposure-Cap Engine

- **Author:** Claude Architect (Worker 6). **Date:** 2026-12-26 PT. **Type:** research, specification and prototype only.
- **Nothing was changed outside `research/claude_architect/reports/`.** No SQLite database, WAL or SHM file was opened. No production file was edited, no RFQ was created or accepted, no bet was placed, no daemon was restarted, nothing was committed or pushed.
- **Code references** are to the working tree at HEAD `093b45bf6`: `research/live_snipe/preplacement_gate.py` (4,060 lines), `research/live_snipe/tail_total_boosters.py` (1,281 lines). Other agents edit these files during the day, so anchor on function names.
- **Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB. No soccer, tennis, UFC or other sports appear in any rule, table or test.

## Executive summary

1. **Legs from different games on the same slate fail independently.** On 7,675 settled Kalshi legs (46 dates) the same-date, different-game correlation of leg residuals is −0.001 (SE 0.001). On 3,127 tracked NO ceilings priced 90–96c (19 dates) it is −0.001 (SE 0.002). Different sports on the same date: +0.001 (SE 0.001).
2. **Game totals show no league-wide scoring nights.** Same-slate correlation of (final total − closing total) is −0.013 (NBA), 0.000 (NFL, 588 weeks), +0.005 (MLB, 834 dates), −0.012 (NHL), +0.007 (NCAAB) and +0.020 (NCAAF). None is more than 1.6 standard errors from zero. Across sports on the same date it is +0.007 (SE 0.008).
3. **Dependence sits inside the game and inside the player.** Same-game leg pairs: +0.022 (SE 0.005). Two NO ceilings on the same player: +0.091 (SE 0.023). These are the cells the engine blocks.
4. **Weather moves games in one direction without tying them together.** NFL outdoor games with wind of 15 mph or more finish 0.16 standard deviations under the closing total on average (684 games), but pairs of such games in the same week show no extra co-movement (+0.002, SE 0.044). Two cluster cells are worth a cap: NCAAB same-conference same-day totals (+0.039, SE 0.018) and MLB same-region same-date totals (+0.017, SE 0.011).
5. **December tickets were concentrated.** Of 2,986 distinct NO legs per slate, 1,047 sat on two or more tickets, up to 15. The 351 missed NO legs caused 653 ticket breaks; a one-ticket cap makes that 351. One missed leg carried $32.79 across 8 tickets, and one player's night carried $41.79 across 13 tickets.
6. **Almost no booster-type leg was independent.** Of 3,578 ticket-leg rows that were unprotected team lines or NO props at 88–99c, 438 (12%) were alone in their game on the ticket. Seven of 158 tickets had all such legs independent.
7. **Switching players beats tightening the rung.** On 2,270 settled NO ladders, the safest in-band rung hit 92.7% (ask 93.1c). The next tighter rung on the same player hit 76.3% (ask 77.7c). A different player's safest in-band rung hit 93.2% (ask 93.0c). With the safe rung on one ticket and the tighter rung on another, both tickets broke together 7.3% of the time; with a switched player, 0.3%. The tighter rung never survived when the safer one failed (0 of 2,270).
8. **Inside the 90–96c band, neither the ask nor a walk-forward estimate ranks legs.** On 2,441 walk-forward candidates the Brier score was 0.0738 for the conservative estimate and 0.0737 for the ask; a constant gives 0.0735. The top bucket was predicted at 94.5% and hit 90.1% (n = 243). So spreading across players costs no measurable accuracy.
9. **What the caps buy is concentration control, not extra hits.** In a walk-forward replay (14 slates, three tickets, four boosters each) the engine used 141 distinct legs with no repeats and no leg broke two tickets. The repeat-everything baseline used 52 legs three times each and lost all three booster blocks together on 2 of 14 slates. The engine had more broken blocks in total (11 of 39 against 6 of 42); its selected legs hit 90.8% against 94.2% for the baseline, a gap of 0.8 standard errors.
10. **Deliverables:** the selection algorithm (§5), exposure caps in dollars (§5.4), key and schema definitions (§4, §7), an unexecuted Python prototype and the jq programs behind every number (`CLA-087_scripts/`), tests with golden values from settled legs (§8), and promotion criteria (§9).

---

## 0. Scope, labels and limits

**Standing rules carried through.**

| Rule | Where enforced here |
|---|---|
| Six core sports only | Sport whitelist, check C0 (§5.2) |
| Protected Picks on for every Kalshi parlay; `*PROT` mandatory on every YES player prop | Check C1; the engine never emits a booster-only ticket and never converts a YES prop to a standard series |
| Dabble slips are exactly 16 legs | §5.7; the engine returns `NO_SLIP` instead of a short slip |
| Safer ceiling rung at its cap → switch players, never tighten | Rule S1–S3 (§5.5), test T7 |
| No repeated NO legs across tickets | Caps R and F (§5.4) |
| Hit probability and calibration rank ahead of quote EV | §5.3; no EV term appears in the ranking |
| Stakes in dollars | §5.4 uses $5 tickets; caps are stated in tickets and dollars |

**Labels.** **[V]** read from the cited file in this session. **[C]** computed in this session. **[X]** quoted from another report, not re-derived. **[H]** design choice or hypothesis for shadow testing.

**Limits of this session.**

- `python3` and `duckdb` were refused by the runner. Every number comes from single-line inline `jq`. The Python prototype in `CLA-087_scripts/booster_exposure_engine.py` was **written but not executed**. The algorithm itself was replayed in `jq` (§6.4).
- Correlations are means of products of standardized residuals over pairs, with standard errors clustered by slate. Leg residuals are centred within sport × side × ask-band cells using the whole sample, so these are descriptive estimates, not forecasts. The centring pulls every estimate down by about 1/N, which is under 0.001 here.
- The placed panel holds legs the bot or the owner chose. The tracked panel is the forward tracker's candidate board: NBA and NHL player props only, Dec 3–25.
- MLB evidence is game lines from 2021–2025. No priced, settled Kalshi MLB leg exists on disk. NCAAF leg evidence is 53 legs on 4 dates.
- The three-season NHL game file has no closing total, so the NHL game-level test uses raw non-empty-net goals standardized by season. A 163-game ESPN odds extract exists (`CLA-073_scripts/nhl_espn_odds.jsonl`) and was not used.
- Weather clusters are proxied by home-team region and the recorded game-time wind. No forecast or storm-track data was read.

**Conflict to flag.** The live gate refuses every NCAAB leg by default (`NCAAB_PREFIXES`, `allow_ncaab=False`, CoS-037; `preplacement_gate.py:16-17`, `:82`) [V]. This brief lists NCAAB as a core sport. The engine handles NCAAB legs in its keys, caps and shadow rows, and live NCAAB placement stays blocked until the owner lifts CoS-037. Nothing here relaxes that gate.

---

## 1. What exists today [V]

| Piece | Location | Behaviour |
|---|---|---|
| NO reuse (BP-87) | `validate_no_leg_slate_reuse`, `MAX_TICKETS_PER_NO_LEG_SLATE = 1` | A NO leg may sit on one ticket per slate. Identity is the `*PROT`-stripped ticker or player, series, **line**, side. A neighbouring rung is a different leg |
| Extreme-tail NO (BP-87) | `BP87_EXTREME_TAIL_NO_MIN_RUNG` | `KXNBAREB` NO needs rung 16+, `KXNBAPTS` NO needs rung 35+, each with ask and model at 0.92 or more |
| Wave leg cap | `DEFAULT_MAX_WAVE_EXPOSURE_PER_LEG = 2`, `HARD_MAX_WAVE_EXPOSURE_PER_LEG = 2` | Any leg on at most two tickets of a wave |
| Wave game cap | `wave_game_exposure_cap_exceeded`; `DEFAULT_MAX_LEGS_PER_GAME = None` | A per-game wave cap exists as a parameter (its default was not read); the legs-per-game default is unset |
| Booster independence (BP-88) | `tail_total_boosters.select_tail_total_boosters`, `game_identity` | A tail-total booster is dropped if its game holds a core leg; one booster per game. Covers `KXNHLTOTAL`, `KXNBATOTAL`, `KXNFLTOTAL` only |
| Mandatory `*PROT` | `enforce_mandatory_prot_on_yes_player_props` | Fails closed when a YES player prop has no `*PROT` market; off unless the flag is passed |

Gaps this engine closes:

- **G1.** Independence is checked for three total series. Spreads, team totals, NCAAB, NCAAF, MLB and every NO ceiling have no check.
- **G2.** NO reuse is rung-level. A tighter or looser rung on the same player passes on a second ticket, although one big game breaks both (CLA-078 gap G2 [X]; measured in §3.5).
- **G3.** No cap by player across stats, and no dollar cap by player or game.
- **G4.** Nothing says what to do when a rung is capped. The owner's rule is to switch players; the code has no path for it.
- **G5.** Cross-game correlation was assumed zero (CLA-078 §11 [X]). §2 measures it.

---

## 2. Residual cross-game correlation

### 2.1 Method [C]

For a set of outcomes with residuals `z` standardized to mean 0 and variance 1, the statistic is the mean of `z_i · z_j` over all pairs of a given type inside a slate:

```
rho = Σ_slates C_d ÷ Σ_slates P_d      C_d = sum of z_i·z_j over the pairs in slate d,  P_d = number of pairs
SE  = sqrt( D/(D−1) · Σ_d (C_d − rho·P_d)² ) ÷ Σ_d P_d      D = number of slates
```

For binary legs `z = (y − m) ÷ sqrt(m(1−m))`, where `m` is the hit rate of the leg's cell, so `rho` is the phi correlation of hit indicators. For games `z` is (final total − closing total) standardized, or a standardized tail indicator.

### 2.2 Game totals, same slate [C]

| Sport and sample | Games | Slates | Pairs | ρ, residual (SE) | ρ, over-tail indicator (SE) |
|---|---|---|---|---|---|
| NBA 2026-27, total − DraftKings close | 344 | 49 dates | 1,383 | −0.013 (0.017) | 20+ over: −0.028 (0.017) |
| NFL 1999–2026, total − close, by week | 7,504 | 588 weeks | 51,052 | −0.000 (0.004) | 21+ over: −0.007 (0.005) |
| NFL, by calendar date | 7,504 | 1,473 dates | 38,014 | −0.002 (0.005) | — |
| NFL 2015–2026, by date | — | 705 dates | 15,514 | −0.014 (0.006) | — |
| MLB 2021–2025, runs − closing total | 10,453 | 834 dates | 63,991 | +0.005 (0.004) | 8+ over: +0.008 (0.004) |
| NHL 2024-25 to 2026-27, non-empty-net goals, season-standardized | 3,224 | 428 dates | 13,969 | −0.012 (0.008) | 9+ goals: −0.014 (0.008) |
| NCAAB 2026-27, total − DraftKings close | 2,233 | 53 days | 62,235 | +0.007 (0.005) | 20+ over: +0.002 (0.004) |
| NCAAF 2026, total − close | 311 | 36 dates | 5,959 | +0.020 (0.027) | 21+ over: +0.017 (0.012) |
| Five sports pooled, fall 2026, **different sports** on the same date | 3,716 | 99 dates | 55,900 | +0.007 (0.008) | — |

Readings:

- No sport shows a slate-wide scoring factor. The largest positive value is NCAAF at +0.020 with a standard error of 0.027.
- MLB is the only large sample on the positive side: +0.005 to +0.008 at 1.1 to 1.7 standard errors. CLA-073 found the same shape as 5–10% extra variance in daily bust counts [X].
- The NFL 2015–2026 by-date value is negative at 2.2 standard errors. No mechanism is proposed; it is treated as zero.
- This agrees with the prior studies quoted in CLA-002: cross-game ρ of 0.000 for NBA, −0.004 for NFL and +0.011 for NHL, each with an interval covering zero [X].

### 2.3 Weather systems and other clusters [C]

Regions are home-team proxies. NFL Northeast: BUF, NE, NYG, NYJ, PHI, BAL, WAS, PIT, CLE. NFL Midwest: CHI, GB, CIN, KC, DEN. MLB Northeast: NYY, NYM, BOS, PHI, BAL, WSH. MLB Midwest: CHC, CWS, MIL, MIN, DET, CLE, CIN, STL, KC, PIT.

| Cluster | Games | Pairs | ρ (SE) | Note |
|---|---|---|---|---|
| NFL outdoor, wind ≥ 15 mph, same week | 684 | 617 | +0.002 (0.044) | Mean residual −0.161 SD: windy games run under the close |
| NFL outdoor, wind ≥ 12 mph, same date, same region | 1,304 | 451 | +0.001 (0.051) | Mean residual −0.111 SD |
| NFL outdoor, wind ≥ 12 mph, same date, different region | — | 1,082 | −0.020 (0.034) | — |
| NFL outdoor, November–January, same date, same region | 3,151 | 1,899 | −0.020 (0.024) | Different region: −0.001 (0.009), 9,753 pairs |
| NFL outdoor, all months, same date, same region | 5,622 | 3,425 | −0.012 (0.017) | Different region: +0.006 (0.007), 18,047 pairs |
| MLB same date, same region | 10,453 | 8,380 | +0.017 (0.011) | Different region: +0.003 (0.005), 55,611 pairs |
| NCAAB same day, same home conference | 2,233 | 3,218 | +0.039 (0.018) | Different conference: +0.005 (0.005), 59,017 pairs |

Readings:

- **Wind is a shared direction, not a shared shock.** The windy-game products include the squared mean shift (0.161² = 0.026), so after removing it the pairwise term is about −0.024, inside one standard error of zero. For NO Over ceilings wind helps. For YES Over floors it is a common headwind, which is a vetting matter (one veto condition applied to each game), not a correlation matter.
- **NCAAB same-conference totals** are the one cluster above two standard errors (+0.039, z = 2.2). Seven cluster cells were tested here, so one result at this level is close to what chance gives. It gets a cap of one total-direction booster per conference per ticket, which costs almost nothing.
- **MLB same-region** is positive at 1.5 standard errors. It gets a cap of two same-direction total boosters per region per ticket, to be re-measured with real weather data before Opening Day.
- The MLB home-team codes were not audited against the region lists (the file holds 32 distinct codes, so some franchises appear under two spellings). The MLB region figure may be slightly diluted.

### 2.4 Settled Kalshi legs [C]

**Placed panel.** `CLA-057_scripts/dataset_a_dedup.jsonl`: 7,675 unique priced and settled contracts, 2026-10-21 to 2026-12-25, 46 dates (NBA 4,776; NHL 1,321; NFL 845; NCAAB 680; NCAAF 53).

| Pair type | Pairs | phi (SE) |
|---|---|---|
| Same game, all sports | 102,818 | +0.022 (0.005) |
| Different game, same date, all sports | 1,300,181 | −0.001 (0.001) |
| Different sport, same date | 525,225 | +0.001 (0.001) |
| Different game, same date — NBA | 640,038 | −0.003 (0.002) |
| — NHL | 54,485 | −0.003 (0.006) |
| — NFL | 44,454 | −0.003 (0.003) |
| — NCAAB | 35,439 | −0.007 (0.004) |
| — NCAAF | 540 | −0.016 (0.020) |
| Same game — NBA / NHL / NFL | 79,020 / 9,682 / 12,933 | +0.018 (0.006) / +0.036 (0.013) / +0.023 (0.007) |
| Same game — NCAAB / NCAAF (mostly team lines and their rungs) | 1,136 / 47 | +0.188 (0.059) / +0.210 (0.182) |

NO legs at an ask of 90c or more (1,850 legs, 124 misses, 27 dates):

| Pair type | Pairs | phi (SE) |
|---|---|---|
| Same game | 10,463 | +0.021 (0.013) |
| Different game, same date | 119,876 | −0.003 (0.002) |
| Different sport, same date | 42,947 | +0.000 (0.003) |
| Different game — NBA / NHL | 64,045 / 7,066 | −0.006 (0.003) / −0.015 (0.005) |
| Different game — NFL (6 dates) / NCAAB (9 dates) | 3,474 / 2,323 | +0.028 (0.012) / +0.020 (0.015) |

**Tracked panel.** Last pre-tip quote per tracked leg joined to the tracker's results (`CLA-087_scripts/tracked.jsonl`, 16,477 settled leg-sides). NO side at an ask of 90–96c: 3,127 legs, 256 misses, 19 dates, five series (`KXNBA3PT` 753, `KXNBAPTS` 680, `KXNBAREB` 597, `KXNHLPTS` 587, `KXNBAAST` 510).

| Pair type | Pairs | phi (SE) |
|---|---|---|
| Same player (another stat or another rung) | 1,747 | **+0.091 (0.023)** |
| Same game | 31,205 | +0.014 (0.010) |
| Same game, one leg per player | 8,875 | +0.021 (0.016) |
| Different game, same date | 339,779 | −0.001 (0.002) |
| Different game, one leg per player | 119,354 | −0.004 (0.002) |
| NBA, different game | 244,418 | −0.001 (0.003) |
| NHL, different game | 14,306 | −0.013 (0.006) |
| NBA leg with NHL leg, same date | 81,055 | −0.000 (0.002) |

Readings:

- Every pooled cross-game or cross-sport estimate lies between −0.004 and +0.001. The upper 95% bound is +0.0002 on the placed panel and +0.003 on the tracked NO ceilings. Per-sport cells run from −0.015 to +0.028.
- NHL NO ceilings are negative in both panels (−0.015 and −0.013, at 2 to 3 standard errors). No cause was investigated. At that size four NHL NO legs on one ticket lose about 0.7% of their all-hit probability, which is too small to act on.
- The NFL NO cell (+0.028, SE 0.012) is the only cross-game cell above two standard errors, on six dates and one of ten cells in the table. It is flagged for the monitor in §5.6 and not treated as established.
- The same-player value (+0.091) is on the binary scale; CLA-002 reports latent correlations of 0.22–0.58 for the same player across stats [X]. Either way, two NO ceilings on one player are one bet.

### 2.5 What a small slate factor does to a ticket [C]

For `B` legs from different games with equal hit probability `p` and pairwise phi `φ`, the all-hit probability is the product times about `1 + C(B,2) · φ · (1−p)/p`.

| Case | φ | Effect on the all-hit probability |
|---|---|---|
| 8 boosters at 92%, tracked interval | −0.005 to +0.003 | −1.2% to +0.7% |
| 12 boosters at 92%, tracked interval | −0.005 to +0.003 | −2.9% to +1.7% |
| 8 boosters, all in games that hold another leg | +0.02 | +4.9% |
| 12 boosters, same-game | +0.02 | +11.5% |
| 51-leg ticket, placed upper bound | +0.0002 | +2.2% |

- A cross-game factor of the size the data allow moves an 8-booster block by about 1%. The independent product is an adequate joint for boosters from different games.
- Same-game dependence is positive, so the fair joint is above the product and a maker pays less than the product for it. That matches the 93.8% median credit GB-145 measured for same-game additions (CLA-078 §3.1 [X]).
- The per-sport cap in §5.4 is therefore insurance against a class being miscalibrated, not against correlation. Six legs believed to be 95% that are truly 92% multiply the ticket's hit chance by 0.82.

---

## 3. Audit of December tickets [C]

Source: `research/loss_autopsy/legs_all.jsonl`, 8,392 graded ticket-leg rows, 224 placed tickets, 20 slates (Dec 1–25). These tickets pre-date BP-87 and BP-88. Stake per ticket is the all-in cost of the 220 tickets that lost: median $1.06, 90th percentile $2.49, maximum $29.96, total $396.77.

### 3.1 Independence

"Booster-type" means an unprotected team line or NO prop at an ask of 0.88–0.99.

| Measure | Value |
|---|---|
| Booster-type ticket-leg rows | 3,578 |
| Alone in their game on the ticket | 438 (12.2%) |
| Sharing a game with another leg | 3,140 (87.8%) |
| Tickets holding booster-type legs | 158 of 224 |
| Tickets where every such leg was independent | 7 |
| Legs per game on a ticket | median 2, 90th percentile 8, maximum 46 |
| Unique independent legs, hit rate | 233 of 264 = 88.3% (mean ask 91.4c; Wilson lower bound 83.8%) |
| Unique same-game legs, hit rate | 1,667 of 1,803 = 92.5% (mean ask 91.8c) |

- Independence did not make a leg more accurate. The independent legs were mostly team lines (392 of the 438 rows), a class that ran under its price. Independence changes how failures line up and how the quote is priced, not the leg's own hit rate.

### 3.2 Repeated NO legs

| Tickets holding the NO leg (same slate) | Distinct NO legs | Missed | Ticket breaks |
|---|---|---|---|
| 1 | 1,939 | 233 | 233 |
| 2 | 472 | 45 | 90 |
| 3–5 | 449 | 56 | 198 |
| 6–10 | 114 | 15 | 107 |
| 11–15 | 12 | 2 | 25 |
| **All** | **2,986** | **351** | **653** |

- 1,047 NO legs (35%) sat on two or more tickets. With one ticket per NO leg the 351 misses would have caused 351 breaks instead of 653.
- NO families (player × stat, or game × series): 2,252 per slate. In 212 of them (9.4%) more than one rung was in play on the same slate; 927 (41%) were on more than one ticket. The rung-level rule in BP-87 leaves those 212 open.

### 3.3 Concentration in dollars

| Measure | Value |
|---|---|
| Tickets per slate | 1 to 30; eight slates with 16 or more |
| Tickets holding a given player, per slate | median 1, 90th percentile 4, maximum 24 |
| Tickets holding any leg of a given game, per slate | median 5, 90th percentile 15, maximum 27 |
| Distinct missed legs / ticket breaks | 664 / 1,203 (1.81 tickets per missed leg) |
| Missed legs that sat on 5 or more tickets | 35 |
| Missed legs with $10 or more riding on them | 32 |
| Largest single-leg exposure | `KXNBAREB-26DEC25DENGSW-DENDJONES5-8` NO: 8 tickets, $32.79 |
| Largest player-night exposure | Bennett Stirtz, Dec 25: 7 distinct missed legs across 13 tickets, $41.79 |
| Tickets lost by exactly one leg | 18 ($47.81); one `*PROT` YES rebounds leg accounted for 4 of them ($5.99) |

### 3.4 Dabble slips

Source: `CLA-088_scripts/legs_all.jsonl`, 1,266 graded slip-leg rows on 83 slips, 39 dates. 54 slips have 16 graded rows; the rest have fewer because voids and pushes are not in the graded file, so the row count does not show a slip was short.

- 980 distinct legs per date; 193 on two or more slips, up to 8.
- 338 missed legs caused 443 slip-leg misses.
- Slips holding a given player on a date: median 1, 90th percentile 2, maximum 8. In 18 of 1,241 slip-player combinations one slip held two legs on the same player.

---

## 4. Keys and definitions

All keys are strings built before any price is read.

| Key | Definition | Example |
|---|---|---|
| `sport` | One of `nba, nfl, nhl, ncaab, ncaaf, mlb` from the series prefix (`KXNBA`, `KXNFL`, `KXNHL`, `KXNCAAMB`/`KXNCAAWB`/`KXNCAAB`, `KXNCAAF`, `KXMLB`). Anything else is rejected | `nba` |
| `event_code` | Second ticker segment | `26DEC25DENGSW` |
| `game_key` | `sport | date | sorted team pair`. Parsed with the pattern in `tail_total_boosters._EVENT_RE` (two-digit year, month, day, optional four-digit time, team letters), then `split_teams`. The time is dropped, so an MLB doubleheader needs `game_key + "|G1"` / `"|G2"` from the schedule. First-half, quarter, period and F5 lines map to the same `game_key` as the full game | `nba|2026-12-25|DEN|GSW` |
| `slate_key` | Pacific-time date of the first pitch, tip or kickoff | `2026-12-25` |
| `player_key` | `sport | team | normalized player name` (letters only, lower case); `null` for team-level legs | `nba|DEN|djones` |
| `stat` | Base series with `PROT` stripped | `KXNBAREB` |
| `rung` | Numeric threshold: last ticker segment for props, the line for team markets | `8` |
| `rung_key` (the "rung" that is capped) | `PROT-stripped ticker | side` | `KXNBAREB-26DEC25DENGSW-DENDJONES5-8|no` |
| `family_key` | Props: `player_key | stat | side`. Team lines: `game_key | stat | side`. Rung-free | `nba|DEN|djones|KXNBAREB|no` |
| `rung_class` | `stat | side | band`, where band is the ask band `90-92`, `93-94`, `95-96` for NO ceilings, or the rung label for totals (`O9.5`, `O10.5`, `O11.5`; `M25`, `M30`, `M35` for margin over the close) | `KXNHLTOTAL|no|O10.5` |
| `cluster_key` | NCAAB: `conference | slate`. MLB: `region | slate`. NFL: `wind15 | slate` when the forecast wind is 15 mph or more and the roof is open. Otherwise `null` | `big-east-conference|2026-12-27` |
| `role` | `anchor`, `star_floor` (core, `*PROT` YES), `booster_team` (team-level tail), `booster_no` (NO ceiling on a standard series) | `booster_no` |
| `safer rung` | For a NO ceiling: the **highest** line in the family whose NO ask is inside the band 0.90–0.96. For NHL totals: Over 11.5, then 10.5, then 9.5 (CLA-078 §5.2 [X]). Fixed once per family per slate | — |
| `tighter rung` | Any lower line in the same family. Its NO loses whenever the safer rung's NO loses | — |

---

## 5. Algorithm

### 5.1 Flow

```
candidates ──► C0 scope ──► C1 protection ──► vet (CLA-078 §5.2, BP-87, BP-88) ──► tier + p_cons
          ──► one safer rung per family ──► order ──► for each ticket:
                 independence (I1–I6) ──► cluster caps (X1–X4) ──► exposure caps (R, F, P, G, C, $)
                 ──► accept, or record the reason and move to the next PLAYER (S1–S3)
          ──► exposure ledger update ──► shadow rows
```

The engine is a constraint layer. It adds no edge and never raises a probability.

### 5.2 Hard checks

| # | Check | Fails when |
|---|---|---|
| C0 | Scope | `sport` is not one of the six; live mode and `sport == ncaab` while CoS-037 stands |
| C1 | Protection | A YES player prop is not on a `*PROT` series; the ticket has no `*PROT` YES core leg; `protected_picks` is false |
| C2 | Slate | The leg's event date is not the slate date |
| C3 | Status | The game has started, or the player is out or questionable for a NO ceiling (a did-not-play is not a NO win, CLA-078 §2.2 [X]) |
| C4 | Ask band | Booster ask is 0.97 or more, or below the tier band (CLA-078 §5.1 [X]) |
| C5 | BP-87 rungs | `KXNBAREB` NO below 16+, `KXNBAPTS` NO below 35+, or ask or model below 0.92 [V] |
| C6 | Low-count NO [H] | A NO ceiling on the lowest listed rung of its ladder. Measured: 89.6% against a 92.0c ask (n = 849, both halves of the sample under price). Shadow flag until confirmed |

### 5.3 Probability and order

- `p_cons` is the conservative hit probability of CLA-078 §5.1: the minimum of the class table's Wilson lower bound, the side mid minus the band bias, and the calibrated model capped at mid plus 2 points [X].
- **Cap on `p_cons` for NO ceilings: 0.93.** §6.3 shows that above 0.94 the estimate over-states (94.5% predicted, 90.1% realized, n = 243) and that nothing ranks legs inside the band. A NO ceiling is therefore one tier at about 92%.
- Order: tier (B95, B90, B80), then `p_cons` rounded to whole points, then **exposure headroom** (fewest tickets already holding the leg's player, then its game), then ticker. Rounding plus headroom means ties are broken toward spreading, and the same inputs give the same output.
- No EV, edge or payout term enters the order. A leg is removed for payout reasons only by the re-quote test in CLA-078 §5.5.

### 5.4 Constraints and caps

`T` is the number of tickets in the wave and `s` the stake per ticket. The dollar column is for the standing ladder: three tickets at $5, $15 per wave.

**Independence (per ticket).**

| # | Rule |
|---|---|
| I1 | A booster's `game_key` holds no other leg on the ticket, core or booster |
| I2 | One booster per `game_key` per ticket |
| I3 | Game identity is the team pair and date, so a half, quarter, period or F5 line is the same game |
| I4 | No booster on a team that appears in two games on the ticket (doubleheaders, back-to-back dates on a two-day slate) |
| I5 | A NO ceiling's `player_key` appears nowhere else on the ticket, on any stat or side |
| I6 | No booster in a game whose `game_key` could not be parsed. Unknown is not independent |

**Clusters (per ticket).**

| # | Rule | Evidence |
|---|---|---|
| X1 | NCAAB: at most one total-direction booster per `conference | slate` | +0.039 (0.018), §2.3 |
| X2 | MLB: at most two same-direction total boosters per `region | slate` | +0.017 (0.011), §2.3 |
| X3 | NFL: at most one YES Over floor among outdoor games with forecast wind of 15 mph or more; none at 20 mph or more. NO Over ceilings are not restricted by wind | Mean −0.16 SD, no pairwise term, §2.3 |
| X4 | At most 6 boosters of one `rung_class` per ticket, and at most 8 boosters from one sport when another sport has 4 or more vetted candidates | Class-error insurance, §2.5; CLA-078 I5 [X] |

**Exposure across tickets (per slate).**

| Cap | Unit | Value | Dollars at 3 × $5 | Basis |
|---|---|---|---|---|
| **R** — rung (`rung_key`, NO side) | Tickets | 1 | $5 | BP-87, live |
| **F** — NO family (`family_key`) | Tickets | 1 | $5 | Nesting, §6.2; closes G2 |
| **P-NO** — player, all NO legs on any stat | Tickets | 1 | $5 | Same-player phi +0.091 |
| **P-ALL** — player, YES and NO together | Tickets and dollars | 2 tickets, at most `2s`, and at most 25% of the slate's stake once the slate exceeds $40 | $10 | §3.3: one player-night carried $41.79 |
| **R-YES** — YES rung (team-level YES booster or a core `*PROT` YES leg) | Tickets | 2 | $10 | `HARD_MAX_WAVE_EXPOSURE_PER_LEG` [V] |
| **G-B** — game used as a booster game | Tickets | `ceil(2T/3)`, through distinct families | $10 | CLA-078 E3 [X] |
| **G-$** — all legs of one game, core and booster | Dollars | At most `2s` per wave and 25% of the slate's stake once the slate exceeds $40 | $10 | §3.3: games sat on up to 27 tickets |
| **C** — one `rung_class` across the slate | Share of booster slots | 50% | — | Class-error insurance |
| **K** — contradiction | — | No NO Over on one ticket and YES Over on another in the same family | — | Existing cross-ticket guard [V] |

- By construction a missed NO leg costs one stake ($5), a player's bad night at most two ($10), and a single game at most two through boosters ($10).
- Caps count **placed and planned** tickets of the slate, read from the exposure ledger (§7.2), including earlier waves.
- Caps are never relaxed to fill a ticket. A ticket short of its target is returned as `under_target` or `NO_TICKET`, as in CLA-078 check V10 [X].

### 5.5 The switch rule

- **S1.** Each family has one eligible rung per slate: its safer rung (§4). No other rung of that family is a candidate on any ticket of the slate.
- **S2.** When the safer rung fails cap R or F, or its player fails P-NO or P-ALL, the engine closes the **player** for NO legs on the remaining tickets and takes the next candidate in order whose `player_key` differs. For team-level families it takes the next candidate whose `game_key` differs.
- **S3.** The engine never proposes a tighter rung to make up payout, and never a looser rung of a capped family on another ticket. If no other player qualifies, the slot stays empty and the reason `no_switch_candidate` is logged.

### 5.6 Residual-correlation monitor

Nightly, from the shadow `settle` rows of all vetted candidates (selected or not):

1. Recompute the §2.4 statistic for different-game same-slate pairs, pooled and per sport, over the trailing 30 slates.
2. **Hold** boosters of a sport at 4 per ticket (instead of 6 to 8) when its estimate exceeds +0.010 and is more than 2 standard errors above zero. With about 340,000 pairs per 19 slates the standard error is about 0.002, so a true +0.010 is detected almost surely and a true zero trips the hold about 2.5% of the time.
3. **Release** after 20 further slates with an estimate under +0.005.
4. Track NFL NO ceilings separately until 20 dates exist (§2.4 flag).

### 5.7 Dabble mode [H]

- Input: the day's priced Dabble legs with a calibrated probability. Output: slips of **exactly 16 legs** or `NO_SLIP`. The engine never emits 15 or 17.
- Keys as in §4; an under ("less") leg is treated as a NO-side leg for cap purposes.
- Per slip: one leg per player; at most 2 legs per game (CLA-055 measured the per-game effect [X]; this engine only enforces the count).
- Across slips on a date: a "less" leg on one slip; any leg on at most 2 slips; a player on at most 2 slips.
- When caps leave fewer than 16 eligible legs for a further slip, no further slip is built. Caps are not relaxed to reach 16.

### 5.8 Pseudocode

```
def select_boosters(cands, tickets, ledger, cfg):
    # cands: vetted legs with keys, tier, p_cons.  tickets: core legs per ticket, stake_usd.
    pool = [c for c in cands if scope_ok(c) and prot_ok(c) and slate_ok(c) and status_ok(c) and band_ok(c)]
    pool = one_safer_rung_per_family(pool)                       # S1
    closed_players, out = set(), []
    for t in tickets:                                             # fixed order: 250x, 500x, 1000x
        chosen, games = [], {game_key(l) for l in t.core}
        players = {player_key(l) for l in t.core if player_key(l)}
        for c in sorted(pool, key=lambda c: order_key(c, ledger)):   # tier, round(p_cons,2) desc, headroom, ticker
            if len(chosen) >= cfg.max_boosters: break
            r = first_failure([
                ("not_independent",  c.game_key is None or c.game_key in games),            # I1-I3, I6
                ("team_twice",       team_plays_twice(c, t, chosen)),                        # I4
                ("player_on_ticket", c.player_key in players),                               # I5
                ("cluster_cap",      cluster_count(chosen, c) >= cluster_cap(c, cfg)),       # X1-X3
                ("rung_class_cap",   class_count(chosen, c) >= cfg.max_per_class),           # X4
                ("rung_cap",         c.side == "no" and ledger.tickets(c.rung_key) >= 1),    # R
                ("family_cap",       c.side == "no" and ledger.tickets(c.family_key) >= 1),  # F
                ("player_no_cap",    c.side == "no" and c.player_key in closed_players),     # P-NO
                ("player_all_cap",   over_player_cap(c, t, ledger, cfg)),                    # P-ALL
                ("yes_rung_cap",     c.side == "yes" and ledger.tickets(c.rung_key) >= 2),   # R-YES
                ("game_cap",         over_game_cap(c, t, ledger, cfg)),                      # G-B, G-$
                ("class_slate_cap",  over_class_share(c, ledger, cfg)),                      # C
                ("contradiction",    ledger.has_opposite(c)),                                # K
            ])
            log_decision(c, t, r)
            if r in ("rung_cap", "family_cap", "player_no_cap", "player_all_cap"):
                closed_players.add(c.player_key)                 # S2: switch players; no other rung is in the pool
                continue
            if r: continue
            chosen.append(c); games.add(c.game_key); players.add(c.player_key)
            ledger.add(c, t)
            if c.side == "no" and c.player_key: closed_players.add(c.player_key)
        out.append(chosen)
    return out
```

The full prototype is `CLA-087_scripts/booster_exposure_engine.py` (not executed here). A `jq` version of the core loop was run on settled legs (§6.4).

---

## 6. Backtests on settled legs

All tests use the last quote before the game's start and results fetched after settlement. Fitted quantities use earlier slates only.

### 6.1 Data

| Panel | File | Rows | Dates |
|---|---|---|---|
| Tracked board | `CLA-087_scripts/tracked.jsonl` (from `research/forward_tracker/results.jsonl` and `CLA-054_scripts/ft_last_pretip.jsonl`) | 16,477 settled leg-sides | Dec 3–25 |
| NO ladders with a safer rung S and a tighter rung T | derived | 2,270 player-stat families | 18 |
| Walk-forward candidates (one safer rung per family) | derived | 2,441 on the test slates | 14 test slates from Dec 8, after a 5-slate warm-up |

### 6.2 Switch players or tighten the rung [C]

S is the highest-line NO rung with an ask of 0.90–0.96. T is the next lower line on the same player and stat. A is the S rung of the next family in the slate's order that is in a different game and on a different player.

| Leg | n | Hit rate | Mean ask | Brier (ask as forecast) | Wilson lower bound |
|---|---|---|---|---|---|
| S, safer rung | 2,270 | 92.69% | 93.05c | 0.0678 | 91.5% |
| T, tighter rung, same player | 2,270 | 76.30% | 77.67c | 0.1815 | — |
| A, another player's safer rung | 2,270 | 93.22% | 93.02c | 0.0631 | 92.1% |

Two tickets, one holding S and the other holding the replacement:

| Policy | Both legs hit | Both legs miss | At least one misses |
|---|---|---|---|
| Tighten (S and T) | 76.3% | 7.31% | 23.7% |
| Switch (S and A) | 86.2% | 0.31% | 13.8% |

- Difference in the both-miss rate: 7.00 points (date-clustered SE 0.50).
- **Nesting held without exception:** in 0 of 2,270 families did T hit while S missed. A tighter rung adds no diversification; it is the same bet with a lower hit rate.
- Subsets: NBA (2,082 families) 7.1% against 0.2% both-miss; NHL (188) 9.6% against 1.1%.
- When T was itself priced 88c or more (69 families), T hit 79.7% against a 90.3c ask. When T was priced 80–88c (733 families), T hit 77.6% against 82.4c, and S hit 91.3% against 94.2c. A tighter rung that looks safe by its price is the weakest leg in this table.
- A tighter rung does pay more (77.7c against 93.0c). That is payout bought with hit probability on a player the slate already depends on, which the standing rules rank last.

### 6.3 Calibration, walk-forward [C]

For each test slate, the cell rate is estimated from earlier slates only: `p_hat = (hits + 0.92·20) ÷ (n + 20)` for the cell series × ask band (90–92, 93–94, 95–96). `p_cons = min(p_hat, ask)`.

| `p_cons` bucket | n | Predicted | Hit rate |
|---|---|---|---|
| under 0.90 | 623 | 88.8% | 91.7% |
| 0.90–0.92 | 877 | 90.7% | 91.3% |
| 0.92–0.94 | 698 | 92.8% | 93.8% |
| 0.94 and over | 243 | 94.5% | 90.1% |
| **All** | **2,441** | **91.2%** | **92.0%** (2,246 hits) |

| Forecast | Brier score |
|---|---|
| `p_cons` (walk-forward) | 0.07383 |
| Last pre-tip ask | 0.07366 |
| Constant at the pool's own rate (a floor, fitted in sample) | 0.07352 |

- Overall the conservative estimate is 0.8 points under the realized rate, on the safe side.
- Neither forecast separates legs inside the band. The hit rate is flat at 90–94% across buckets and the top bucket is the worst. This repeats the CLA-078 finding that 95–99c NO ceilings were no safer than 90–94c ones [X].
- Consequence: within a tier the engine may choose by exposure headroom at no measurable cost in accuracy, and `p_cons` for a NO ceiling is capped at 0.93.

### 6.4 Engine replay, walk-forward [C]

Setup: per test slate, three tickets, four NO-ceiling boosters per ticket, candidates ordered by `p_cons`. Engine arm: one booster per game per ticket, a player on one ticket only (which implies caps R, F and P-NO), a game on at most two of three tickets. Baseline arm: the four highest-ask legs from four games, repeated on all three tickets.

| Measure | Engine | Repeat baseline |
|---|---|---|
| Booster blocks built | 39 | 42 |
| Ticket-leg rows / distinct legs | 141 / 141 | 156 / 52 |
| Distinct-leg hit rate | 128 of 141 = 90.8% | 49 of 52 = 94.2% |
| Mean `p_cons` / mean ask of selected legs | 93.9% / 94.8c | 92.9% / 95.6c |
| Blocks broken (predicted from `p_cons`) | 11 (7.9) | 6 (10.0) |
| Slates by blocks broken: 0 / 1 / 2 / 3 | 5 / 7 / 2 / 0 | 12 / 0 / 0 / 2 |
| Slates where every block broke | 1 (a slate with fewer than three blocks) | 2 |
| Slates where one leg broke two or more tickets | 0 | 2 |

Readings, stated plainly:

- **The engine did not raise the hit rate.** Its legs hit 90.8% against 94.2% for the baseline. The standard error of that 3.4-point gap is about 4.1 points, so the two are not distinguishable, and §6.3 says no ranking inside the band would be expected to produce a gap.
- **The engine's selected legs ran 3.1 points under their `p_cons`** (90.8% against 93.9%). They were drawn from the top of the order, where §6.3 shows the estimate over-states. The 0.93 cap in §5.3 comes from this.
- **What changed is how losses line up.** The baseline is all-or-nothing: 12 clean slates and 2 slates where all three tickets lost their booster block to one leg. The engine never lost two tickets to one leg and had at least one intact block on 13 of 14 slates, at the price of more slates with one broken block.
- **Expected broken blocks are not reduced by spreading.** They depend on the legs' hit rates. The case for the caps is the owner's rule after one NO leg broke nine tickets, bounded dollars per event (§5.4), and tickets that are separate chances instead of one chance bought three times.
- Three blocks of four legs is small. Fourteen slates cannot settle a difference of a few points. Shadow mode (§9) carries the real test.

### 6.5 Rung cushion [C, weak]

Cushion = ask of S minus ask of the next lower rung.

| Cushion | n | Hit rate | Mean ask | First half / second half of dates |
|---|---|---|---|---|
| No lower rung listed | 849 | 89.6% | 92.0c | 90.7% / 88.6% |
| Under 0.10 | 233 | 94.4% | 94.4c | 94.7% / 94.3% |
| 0.10–0.15 | 810 | 91.4% | 93.2c | 91.5% / 91.3% |
| 0.15–0.22 | 1,110 | 92.8% | 92.7c | 91.1% / 93.9% |
| 0.22 and over | 117 | 97.4% | 92.8c | 95.2% / 98.7% |

- The pattern is not monotone. Two cells agree across both halves: a ceiling on the lowest listed rung runs about 2.4 points under its ask, and a cushion of 0.22 or more runs above it on a small sample.
- Use: check C6 as a shadow flag; `cushion` is logged on every candidate. It is not a gate.

---

## 7. Data schemas

### 7.1 Input leg (one JSON object per candidate)

| Field | Type | Note |
|---|---|---|
| `ticker`, `side` | string | Kalshi market ticker; `yes` or `no` |
| `sport`, `series`, `stat` | string | `stat` is the PROT-stripped series |
| `event_code`, `game_key`, `slate_key`, `start_pt` | string | §4 |
| `player_key`, `team` | string or null | null for team-level legs |
| `rung`, `line` | number | §4 |
| `rung_key`, `family_key`, `rung_class`, `cluster_key` | string | §4 |
| `role` | string | `anchor`, `star_floor`, `booster_team`, `booster_no` |
| `protected` | bool | true on a `*PROT` series |
| `ask`, `bid`, `quote_ts_pt` | number, string | Side prices and their timestamp; must precede `start_pt` |
| `p_model`, `p_table`, `p_cons`, `tier` | number, string | `p_cons` capped at 0.93 for NO ceilings |
| `cushion`, `lowest_rung` | number, bool | §6.5 |
| `vet_ok`, `vet_reasons` | bool, list | From the class vetting gates |
| `wind_mph`, `roof`, `conference`, `region` | optional | Inputs to `cluster_key` |

### 7.2 Exposure ledger (state, one file per slate)

`research/live_snipe/shadow/booster_exposure/<slate_key>.ledger.json`

```
{"schema": "bie1.ledger.v1", "slate_key": "2026-12-27", "stake_usd_total": 15.00,
 "tickets": [{"ticket_id": "W1_250X", "wave_id": "W1", "stake_usd": 5.00, "status": "planned|placed|void"}],
 "by_rung":   {"<rung_key>":   {"tickets": ["W1_250X"], "usd": 5.00}},
 "by_family": {"<family_key>": {"tickets": [...], "usd": 5.00, "rung_fixed": 16}},
 "by_player": {"<player_key>": {"tickets_no": [...], "tickets_all": [...], "usd": 5.00}},
 "by_game":   {"<game_key>":   {"tickets_booster": [...], "tickets_all": [...], "usd": 10.00}},
 "by_class":  {"<rung_class>": {"slots": 4}},
 "closed_players_no": ["<player_key>"]}
```

The ledger is rebuilt from the day's placed tickets before each wave, so a restart cannot lose exposure.

### 7.3 Shadow output

`research/live_snipe/shadow/booster_exposure/<slate_key>.jsonl`, append-only. Every row carries `rec`, `schema: "bie1.v1"`, `slate_key`, `wave_id`, `ts_pt`, `cfg_hash`.

| `rec` | Fields |
|---|---|
| `candidate` | Every §7.1 field, plus `in_pool` (bool) and `pool_reject_reason` |
| `decision` | `ticket_id`, `rung_key`, `family_key`, `player_key`, `game_key`, `order_rank`, `accepted` (bool), `reason` (one of the §5.8 reason codes or `ok`), `switched_from` (the capped `family_key` when this leg filled a slot after a cap), `headroom_player`, `headroom_game` |
| `ticket` | `ticket_id`, `target_multiple`, `stake_usd`, `protected_picks` (always true), `n_core`, `n_booster`, `legs` [{`rung_key`, `role`, `ask`, `p_cons`, `game_key`, `player_key`}], `p_all_hit_product`, `p_all_hit_lo`, `p_all_hit_hi` (the §2.5 band at φ = −0.005 and +0.003), `checks` {C0…C6, I1…I6, X1…X4, caps}, `status` |
| `exposure` | End-of-wave snapshot: `max_tickets_per_no_rung`, `max_tickets_per_no_family`, `max_tickets_per_player`, `max_usd_per_player`, `max_tickets_per_game`, `max_usd_per_game`, `class_shares` {} |
| `settle` | `rung_key`, `side`, `sport`, `rung_class`, `tier`, `ask`, `p_cons`, `result` (`hit`, `miss`, `void`, `fair_price`), `final_stat`, `ticket_ids` [], `selected` (bool), `graded_from` |
| `slate_corr` | Nightly: `pair_type` (`diff_game`, `same_game`, `same_player`, `diff_sport`, per sport), `window_slates`, `pairs`, `phi`, `se`, `hold` (bool) |
| `baseline` | The repeat-everything arm for the same wave: `legs`, `blocks_broken`, `max_tickets_per_leg`, for the §6.4 comparison |

Example:

```
{"rec":"decision","schema":"bie1.v1","slate_key":"2026-12-27","wave_id":"W1","ts_pt":"2026-12-27T15:41:00-08:00",
 "ticket_id":"W1_500X","rung_key":"KXNBAREB-26DEC27AAABBB-AAAPLAYER1-16|no","family_key":"nba|AAA|player|KXNBAREB|no",
 "player_key":"nba|AAA|player","game_key":"nba|2026-12-27|AAA|BBB","order_rank":3,"accepted":false,
 "reason":"family_cap","switched_from":null,"headroom_player":0,"headroom_game":1}
```
(illustrative ticker)

---

## 8. Tests

Fixtures are settled legs already on disk. Golden values are the numbers measured in this session; a port must reproduce them from the same files.

| # | Test | Fixture | Expected |
|---|---|---|---|
| T1 | Key parsing | Every `ticker` in `research/loss_autopsy/legs_all.jsonl` and `CLA-057_scripts/dataset_a_dedup.jsonl` | A non-null `game_key` and `sport` for every row of the six sports; rows of any other sport rejected by C0; MLB codes with a time (`26SEP231840MILPHI`) map to the same game as the code without it |
| T2 | Half and full game are one game | A `KXNBA1HTOTAL` leg and a `KXNBATOTAL` leg with the same event code | Equal `game_key`; the second fails `not_independent` |
| T3 | NO reuse census | `legs_all.jsonl`, graded rows, NO side, grouped by slate and `rung_key` | 2,986 distinct NO legs; 1,047 on two or more tickets; maximum 15; 351 missed; 653 breaks |
| T4 | Cap R replay | Same rows, tickets in `placed` order | Every NO leg accepted once per slate; rejections carry `rung_cap`; breaks from missed NO legs fall to 351 |
| T5 | Family census | Same rows, grouped by slate and `family_key` | 2,252 families; 212 with more than one rung; 927 on more than one ticket |
| T6 | Worst single leg | Slate 2026-12-25, `KXNBAREB-26DEC25DENGSW-DENDJONES5-8`, NO | Present on 8 tickets in the file; the engine accepts 1 and rejects 7 |
| T7 | Switch, never tighten | `tracked.jsonl`: any family whose safer rung is capped by a prior ticket | The next accepted NO leg has a different `player_key`; no other rung of the capped family appears on any ticket; `switched_from` is set |
| T8 | Nesting | 2,270 S/T families from `tracked.jsonl` | Zero cases with T hit and S missed; S 92.69%, T 76.30%, A 93.22% |
| T9 | Independence census | `legs_all.jsonl`, booster-type rows | 3,578 rows; 438 alone in their game; 7 of 158 tickets fully independent |
| T10 | Walk-forward replay | `tracked.jsonl`, §6.4 setup | 14 test slates from 2026-12-08; 2,441 candidates; engine 141 rows and 141 distinct legs, 39 blocks, no leg on two tickets |
| T11 | Calibration | Same candidates | Brier 0.07383 (`p_cons`) and 0.07366 (ask); bucket table of §6.3 |
| T12 | Cross-game statistic | `tracked.jsonl`, NO side, ask 0.90–0.96 | 3,127 legs; different-game phi −0.0013 (SE 0.0020) on 339,779 pairs; same-player +0.0907 (SE 0.0233) on 1,747 pairs |
| T13 | Protection | A YES `KXNHLPTS` leg (no `*PROT` series exists for the NHL) | Fails C1; never converted to a standard series |
| T14 | Scope | A soccer, tennis or UFC ticker | Rejected by C0 with `out_of_scope_sport` |
| T15 | Cluster caps | Two NCAAB total NO legs, same conference and day, different games | Second fails `cluster_cap` |
| T16 | Dollar caps | Three $5 tickets; a player with a `*PROT` YES leg on two tickets | A third ticket's leg on that player fails `player_all_cap`; `max_usd_per_player` is 10.00 |
| T17 | Dabble size | Dabble mode with 15 eligible legs after caps | `NO_SLIP`; with 16 or more, a slip of exactly 16 |
| T18 | Determinism | Any fixture run twice, and once with the candidate list shuffled | Byte-identical output |
| T19 | Unknown game | A leg whose event code cannot be parsed | Fails I6; never treated as independent |

The `jq` programs for T3, T5, T8–T12 are in `CLA-087_scripts/README.md`.

---

## 9. Promotion criteria

Stages follow `research/closed_loop/PROMOTION_LEDGER.md`: `UNWIRED → SHADOW_PAPER → LIVE_DEPLOYED`. The engine is promoted as a constraint layer. Booster classes are promoted separately under CLA-078 §8 [X]; nothing here lowers those bars.

| # | Criterion | Pass condition |
|---|---|---|
| P1 | Structure | At least 20 slates and 60 shadow tickets with zero violations of I1–I6, R, F, P-NO, P-ALL, G and K in the `exposure` rows; T1–T19 pass; T18 byte-identical |
| P2 | Switch rule | At least 30 logged cap events, each followed by a leg on a different player or game; zero tickets holding a second rung of a capped family |
| P3 | Accuracy not harmed | At least 300 settled selected boosters over at least 12 slates with **273 or more hits (91.0%)**; and selected hit rate no more than 2.0 points under the unselected vetted pool of the same classes |
| P4 | Calibration | On selected legs, mean `p_cons` minus hit rate between −3.0 and +1.5 points; Brier(`p_cons`) no more than 0.002 above Brier(ask); every `p_cons` bucket with 100 or more legs within 3 points |
| P5 | Residual correlation | Different-game same-slate phi on all vetted candidates has an upper 95% bound of +0.010 or less over at least 20 slates and 100,000 pairs, pooled and for each sport with 10,000 or more pairs |
| P6 | Concentration | No NO leg on two tickets; no player above $10 and no booster game above $10 per wave at $5 stakes; the `baseline` arm shows a leg on two or more tickets on at least one slate (so the comparison is live) |

Operating characteristics of P3 [C]: a selection whose true hit rate is 88% passes 6.1% of the time; 90% passes 32.2%; 91% passes 55.1%; 92% passes 77.6%; 93% passes 92.5%; 94% passes 98.6%. The Wilson lower bound at 273 of 300 is 87.2%, so P3 guards against harm and does not certify a 90% class. That is the job of CLA-078 §8.

Kill and demotion:

- **Early kill in shadow:** 86 or fewer hits in the first 100 selected legs. A true 88% selection is stopped 31.1% of the time, 90% is stopped 12.4%, 92% is stopped 2.8%, 94% is stopped 0.3% [C].
- **Any cap violation in live mode** returns the engine to shadow until the cause is found.
- **Correlation hold** (§5.6) is automatic and does not demote the engine.

Where the engine stands today: T3, T5, T8–T12 have golden values from this session. P5 is met on the tracked panel as a one-off measurement (upper bound +0.003 on 19 slates). P1–P4 and P6 need the shadow rows.

---

## 10. Decisions for the owner

| # | Issue | Recommendation |
|---|---|---|
| D1 | NCAAB is in this brief's scope; the live gate still refuses NCAAB legs (CoS-037) | Keep the gate as it is. Run NCAAB in shadow so its settled legs accumulate |
| D2 | Family cap F and player cap P-NO are tighter than BP-87's rung-level rule | Adopt. Zero of 2,270 tighter rungs survived a failed safer rung |
| D3 | Spreading NO legs across players means more slates with one broken ticket and fewer wiped slates (§6.4) | This is the intended trade. If the owner would rather have three copies of the four best-priced legs, that is a different rule and should be stated as such |
| D4 | `p_cons` for NO ceilings capped at 0.93; ties broken by exposure headroom | Adopt. No forecast ranked legs inside the 90–96c band |
| D5 | Player cap of two tickets and $10 applies to core `*PROT` YES legs too | Adopt for boosters now; for the core it repeats CLA-078 E6 and CLA-040 §6.3 [X] and needs the owner's agreement, since a nested ladder often shares its anchors |
| D6 | Low-count NO flag (C6) | Shadow only. It overlaps the existing low-count NO fixture named in CLA-002 [X] |

---

## 11. Not verified, and risks

- **Python prototype not run.** The runner refused Python. The file is a specification in code form; the `jq` replay tested the core loop only (one booster per game, one ticket per player, game on two of three tickets).
- **The replay has no core legs.** Blocks were booster-only, so I1 against core games and the dollar caps were not exercised on real tickets.
- **Small leg samples outside the NBA.** NHL tracked NO ceilings: 587. Priced NFL NO legs at 90c or more: 192 on 6 dates. NCAAF: 53 legs. MLB: none. The cross-game zero is well measured for NBA props and for game totals in all six sports, and thinly measured for NFL, NCAAB and NCAAF legs.
- **Cross-game estimates sit slightly below zero** (−0.001 to −0.004 pooled, down to −0.015 for NHL NO ceilings). Centring accounts for under 0.001 of that. The rest was not investigated; it could be selection in the placed panel.
- **The 51-leg row in §2.5** assumes every leg hits at 92%; real tickets mix 82c anchors and 93c floors, so read it as an order of magnitude.
- **Weather clusters are proxies.** Home-team region and game-time wind stand in for a weather system. NFL wind and temperature are blank for all of 2026 in the source file [X, CLA-081 note], so the NFL weather rows are 1999–2025.
- **NBA closing totals** are ESPN's stored value with no capture time, not audited against a book [X, CLA-078].
- **December audits describe tickets built before BP-87 and BP-88.** They show what the caps would have changed, not what today's builder does.
- **Stakes in the audit** are all-in costs of losing tickets only; four tickets that won or were cashed out carry no stake in the dollar figures.
- **The cluster caps X1–X3 and the cushion flag rest on results at 1.5 to 2.4 standard errors** among about seven cells tested. They are cheap insurance, not findings.
- **Same-player correlation** was measured on NO ceilings only. The YES-with-NO case on one player was not measured here.

---

## Appendix A — thresholds in one place

| Item | Value | Section | Status |
|---|---|---|---|
| NO rung, NO family, player NO legs | 1 ticket per slate each | 5.4 | BP-87 / [H] |
| Player, all legs | 2 tickets, $10 at $5 stakes, 25% of slate stake above $40 | 5.4 | [H] |
| YES rung | 2 tickets | 5.4 | Live cap [V] |
| Booster game | `ceil(2T/3)` tickets; $10 | 5.4 | [X] / [H] |
| Rung class per ticket / per slate | 6 legs / 50% of booster slots | 5.4 | [H] |
| Boosters from one sport per ticket | 8 when another sport has 4+ candidates | 5.4 | [H] |
| NCAAB same conference / MLB same region / NFL windy YES floors | 1 / 2 / 1 (0 at 20 mph) | 5.4 | [C] weak |
| NO-ceiling band; `p_cons` cap | Ask 0.90–0.96; 0.93 | 5.2, 5.3 | [X] / [C] |
| Correlation hold / release | phi > +0.010 and z > 2 / under +0.005 for 20 slates | 5.6 | [H] |
| Joint band | φ from −0.005 to +0.003 | 2.5 | [C] |
| Promotion P3 | 273 of 300 over 12+ slates | 9 | [H], rates [C] |
| Early kill | 86 or fewer of the first 100 | 9 | [H], rates [C] |
| Dabble | Exactly 16 legs or no slip | 5.7 | Owner rule |

## Appendix B — files written

| File | Content |
|---|---|
| `CLA-087_scripts/tracked.jsonl` | 16,477 settled tracked leg-sides: `tk, side, ask, bid, cp, mp, d, series, g, pl, rung, res, y` |
| `CLA-087_scripts/README.md` | The `jq` programs: pair-correlation function, switch-versus-tighten, walk-forward replay, ledger audits |
| `CLA-087_scripts/booster_exposure_engine.py` | Prototype of §5 in Python. **Not executed in this session** |
