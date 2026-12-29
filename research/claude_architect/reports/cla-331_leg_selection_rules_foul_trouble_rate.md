# CLA-331 — Leg-selection rules from foul-trouble rate (catalog item NBA-09)

Written 2026-12-27 (PT) by Claude Architect worker 2. **Research only.** Nothing here is live. No bets, RFQs, production edits, daemon restarts or commits were made, and no SQLite database was opened.

**Evidence tags.** [M] measured in this run. [C] carried from CLA-146 / CLA-236 or a sibling brief (read, not re-run). [P] proposed design choice, not an empirical optimum. [H] hypothesis, untested.

**What ran and what did not.** Every [M] number comes from inline `jq` programs over files already on disk; the programs and outputs are in `CLA-331_scripts/`. Python is refused in this runner, so nothing here was computed in Python and no Python port was written (CLA-236 already carries an unexecuted port of the feed). Results for games on or after 2026-12-27 were not used: the newest NBA outcome is from December 26, the newest NCAAB outcome from December 23. Today's tickets appear only through their pre-bet fields (§8 records one holdout-hygiene event).

---

## 1. What to do

**Foul-trouble rate sets no threshold of its own. The rule is explicit neutrality: never veto, haircut, promote, re-rung or cap a leg because the player is foul-prone. Keep the existing price gates, book the mid, log the exposure, and tag misses afterwards.**

The feed predicts the event well. It does not predict the thing a leg depends on. A foul-prone starter gets into foul trouble about twice as often as the rest, but the event costs under two minutes on average, and his own baseline already contains his foul-trouble games.

### 1.1 Rules

| # | Rule | Threshold | Evidence | Status |
|---|---|---|---|---|
| F1 | **No foul veto.** A leg is never removed because the player is `FT_HI` | none | 804 real YES floors at 90c+: flagged 93.7% (207), rest 91.1% (597), same ask. Flagged minus rest +2.4 ± 2.3 points. Same sign in both halves of the sample and on Dec 26 | [M] |
| F2 | **No foul haircut. Book the mid** | `p_book = mid`, `prob_adjustment = 0` | A walk-forward shift learned on earlier dates makes Brier worse (0.07507 against 0.07501 for the mid). A walk-forward veto trigger never fired on any of 15 dates | [M] |
| F3 | **No "thin rung" exception.** A flagged player on a thin cushion is not worse | none | Cushion under 2: flagged 73 legs, +3.6 ± 3.9 against unflagged thin legs. A realised event costs the same on thin (−2.5) and deep (−2.7) rungs | [M] |
| F4 | **Price gate unchanged for flagged players.** Protected YES is an anchor at 96c+, not at 90–95c | ask ≥ 0.96 | Gate carried from the sibling briefs [C]. On Dec 26, flagged Protected floors at 96c+ went 10 of 10 and the rest 28 of 28; at 90–96c, 8 of 9 and 35 of 41 | [C] gate, [M] check |
| F5 | **Capped rung: switch player, never a tighter rung.** The foul flag is not a reason to move up or down a rung either | standing order | Not changed by this feed | standing |
| F6 | **Foul events are independent across players.** No foul-based correlation haircut and no foul-based game cap | none | Same-game event correlation: teammates −0.008 ± 0.009, opponents +0.013 ± 0.011 (18,324 pairs, 272 games). Both-flagged floor pairs co-miss at r = +0.055 ± 0.060 | [M] |
| F7 | **One YES leg per player per ticket** | hard cap, all players | Same-player, different-market floors co-move: r = +0.32 ± 0.15 on unflagged players (282 pairs). Agrees with CLA-323 [C]. Not a foul rule | [M], [C] |
| F8 | **Protection does not cover foul trouble.** Never count Protected Picks as cover for foul risk | — | Rule text: the fair-price settlement applies only when the player enters in the first half and never enters after it. A benched starter returns after the half; a foul-out happens after it | [M] rule text read |
| F9 | **No pre-game foul breakout legs.** No right-tail YES and no NO ceiling is chosen from this feed | none | Opposing centre flagged: star P90 scoring tail −3.1 ± 2.8. Flagged NO ceilings at 90c+: −0.8 ± 1.3 (2,161 legs) | [M] |
| F10 | **Boosters do not read the whistle index** | none | No tail-total or spread family moves with it in a consistent direction (147 games) | [C] |
| F11 | **Dabble: no rank change; exactly 16 legs** | none | 43 flagged graded legs, no pattern | [C] |
| F12 | **Audit line and post-mortem tag** | every NBA player leg | Separates foul misses from plain minutes misses, which are far more common | [P], shadow |

### 1.2 Findings worth knowing

1. **A veto would have removed the better legs.** Dropping every `FT_HI` floor from the 804-leg sample removes 207 legs that hit 93.7% and keeps 597 that hit 91.1% [M]. The difference is inside the noise, so the honest reading is "no effect", not "flagged is better".
2. **Minutes shortfalls kill floors; fouls rarely cause them.** Floors on a player who finished 6+ minutes under his baseline hit 71.6% (58 of 81) against 93.8% (692 of 738) otherwise. Only 7 of those 81 shortfalls came with a foul-trouble event [M].
3. **The flag does not predict a shortfall.** Flagged regular starters finished 6+ minutes short in 10.1% of games, unflagged in 11.4% [M].
4. **Every large ticket already contains foul-trouble games.** Today's 24 YES-side tickets hold 23 to 82 distinct NBA players each; the feed expects 2.7 to 9.5 foul-trouble games per ticket, and the chance of none is under 6% on every ticket [M]. That is normal and is in the price.
5. **Flagged players hold a large share of today's best-priced legs.** 50 of 212 distinct YES legs on today's tickets are on `FT_HI` players, including 14 of the 37 legs at 96c+ [M]. A veto would cut the anchor inventory by 38%.
6. **One live-only effect exists.** When the opposing starting centre actually gets into foul trouble, a star scores 1.9 ± 0.75 points above his mean and reaches his P90 total in 22.7% of games against 13.4% [M]. The pre-game flag on that centre shows nothing (−3.1 ± 2.8), so this cannot be used on pre-game tickets [H for live use].
7. **NCAAB: the mechanism is about twice as large, and still not usable from the pre-game flag** (§3.10). NCAAB legs stay off live tickets under the standing order.

### 1.3 What the data does not support

- Any veto, haircut or stake change keyed to `FT_HI`, `BIG_FT_HI`, `P5_HI` or the fitted event probability.
- A "prefer deeper rungs on foul-prone players" rule (F3).
- A cap on flagged players per game for correlation reasons (F6). The lint in §4.3 reports stacks for information only.
- A backup-centre breakout leg when the starter is foul-prone. The rebound tail showed +17.8 ± 8.7 points on 76 player-games; it is one of about 70 contrasts in this run, has no minutes mechanism behind it (+0.9 ± 1.2 minutes), and is registered for forward watch only (§7).
- Using the flag as a tie-breaker in favour of flagged players. The +2.4 is 1.0 standard errors.

---

## 2. Scope, data and method

**Sports.** NBA is the only core sport with real legs to test. NCAAB has the same mechanism with a five-foul limit and is measured in §3.10 on box scores only. NFL, NHL, NCAAF and MLB have no foul-trouble benching mechanism; nothing here applies to them. No soccer, tennis or UFC.

**Standing rules kept throughout.** Every Kalshi parlay keeps Protected Picks enabled and `*PROT` stays mandatory on every YES player prop. Dabble slips are exactly 16 legs. If a safer rung is at its exposure cap, switch to a different player rather than a tighter rung. Hit probability and calibration come before quote EV. Stakes are in dollars.

### 2.1 Inputs

| Input | Used for | Size |
|---|---|---|
| `CLA-236_scripts/stage_b_asof.jsonl` | realised foul states and strictly-earlier features, NBA 2026-27 | 7,578 player-games, 344 games, slates Oct 20 to Dec 25 |
| `CLA-236_scripts/legs236.jsonl` + `CLA-053_scripts/nba_panel_box.jsonl` | real Kalshi NBA player legs with ask, bid, result, forecast mean | 13,215 legs, 15 joinable dates Dec 3 to Dec 25; joined here into `legsx.jsonl` |
| `CLA-236_scripts/fwd26_legs.jsonl`, `fwd26_asof.jsonl` | Dec 26 forward day | 328 graded legs, 265 matched |
| `CLA-236_scripts/shadow_nba09_2026-12-27.jsonl` | tonight's feed (built 12:01 AM PT) | 424 players, 12 games |
| `data/real_bets/2026-12-27_*.json` | today's tickets, **pre-bet fields only** | 28 tickets, $80.88, 2,085 leg slots (1,845 NBA, 197 NFL, 43 NHL) |
| `data/cbb/summaries/*.json` | NCAAB box scores and play-by-play | 61,123 player-games, 2,755 games, Nov 1 to Dec 23 |

### 2.2 Feature definitions (unchanged from CLA-236) [C]

- **Event** (`ev.f`): 2+ personal fouls in the first quarter, or 3+ by halftime, from play-by-play.
- **`ftr`**: `(earlier foul-trouble games + 10 × p0) / (n + 10)`, where `p0` is the player's prior-season rate shrunk to the 2025-26 league rate (0.0910) with 20 pseudo-games, and `n` is earlier games this season.
- **`p_ft_tonight`**: `clip(a0 + b × ftr; 0.02; 0.40)`, fitted on earlier slates only. Before the Dec 27 slate: `0.0398 + 0.641 × ftr`.
- **`FT_HI`**: `n ≥ 8` and `ftr ≥ 0.15`. **`FT_LO`**: `n ≥ 8` and `ftr < 0.08`. **`BIG_FT_HI`**: `FT_HI` and position C. Everything else is `FT_MID`; no feed row is `FT_UNKNOWN`.
- **Minutes baseline** (`min10`): mean minutes of the last 10 games played; null under 5 games.
- **Cushion** (this brief): production forecast mean for the stat divided by the rung. "Thin" is under 2, "deep" is 2 or more.
- **Regular starter**: started tonight, `min10 ≥ 24`, started 70%+ of the last 10, 8+ earlier games.

Every feature on a row uses only games with an earlier tip, and league constants only from earlier slates.

### 2.3 Method

- Real-leg tests use legs with ask ≥ 0.90, quote width under 5c and 8+ earlier games for the player. "Diff" is flagged minus unflagged `hit − ask`, with a standard error clustered on slate date (15 clusters). Pair statistics are clustered on game.
- Walk-forward: for each date, a shift (log-odds, flagged legs only) and a veto trigger are learned from earlier dates only and scored on that date. Chronological halves are reported separately.
- Brier scores are against the mid, the ask and the production calibrated probability.
- **Multiple testing.** This run made about 40 NBA contrasts and about 30 NCAAB contrasts (§8, `ledger_entry_cla331.json`). At 5% that is 3 to 4 nominal "hits" by chance. No pre-game contrast on a leg outcome reaches 3.0 standard errors.

---

## 3. Evidence

### 3.1 The feed predicts the event [C]

Walk-forward on 4,460 player-games over 34 slates, the fitted probability scores Brier 0.0911 against 0.0931 for the league rate (difference −0.0020, slate-clustered SE 0.0004) and is calibrated in every bucket. `FT_HI` players have the event 18.6% of the time against 8.2% for the rest.

### 3.2 What the event does to minutes [M]

Regular starters, 1,596 player-games. Minutes minus the 10-game baseline:

| Realised state | n | Mean | P10 | 4+ short | 6+ short | 10+ short |
|---|---:|---:|---:|---:|---:|---:|
| No foul state at all | 1,284 | +0.3 | −6.3 | 17.8% | 10.4% | 3.1% |
| Foul-trouble event | 187 | −1.7 | −8.6 | 27.3% | 17.1% | 8.0% |
| 2 in Q1, not 3 by half | 63 | −1.0 | −8.1 | 22.2% | 14.3% | 6.3% |
| 3 by half | 124 | −2.0 | −8.6 | 29.8% | 18.5% | 8.9% |
| 4 through Q3 | 119 | −1.8 | −8.3 | 32.8% | 19.3% | 6.7% |
| 5+ fouls | 148 | +0.3 | −6.3 | 18.9% | 10.8% | 3.4% |
| Fouled out | 26 | −0.4 | −9.0 | 11.5% | 11.5% | 7.7% |

An event raises the chance of a 6-minute shortfall from about 10% to 17%. Five fouls or a foul-out shows no loss: players who stay on the floor collect fouls.

The same table by the **pre-game** flag:

| Pre-game class | n | Mean | P10 | 6+ short | 10+ short |
|---|---:|---:|---:|---:|---:|
| `FT_HI` (`ftr ≥ 0.15`) | 504 | +0.3 | −6.2 | 10.1% | 3.2% |
| Not `FT_HI` | 1,092 | +0.1 | −6.4 | 11.4% | 3.8% |
| Fitted `p_ft_tonight ≥ 0.17` | 262 | +0.4 | −5.5 | 8.4% | 3.1% |
| Fitted under 0.17 | 1,334 | +0.1 | −6.5 | 11.5% | 3.7% |
| `P5_HI` (5+ foul rate ≥ 0.12) | 343 | +0.4 | −5.9 | 9.9% | 3.5% |
| Not `P5_HI` | 1,253 | +0.1 | −6.4 | 11.3% | 3.7% |

Flagged starters do not fall short more often. The arithmetic says why: a flagged player has the event about 10 points more often, and the event adds about 7 points of shortfall risk, so the flag is worth about 0.7 points of shortfall risk. That is smaller than the sampling error of any cell above.

### 3.3 Real floors: hit rate, calibration, Brier [M]

804 YES legs at 90c+, width under 5c, 15 dates.

| Group | n | Hit | Ask | Mid | Brier (mid) | Brier (ask) | Brier (production p) |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 804 | 91.8% | 92.4% | 91.6% | 0.0750 | 0.0750 | 0.0749 |
| `FT_HI` | 207 | 93.7% | 92.6% | 91.8% | 0.0597 | 0.0592 | 0.0591 |
| Rest | 597 | 91.1% | 92.4% | 91.6% | 0.0803 | 0.0805 | 0.0804 |

By price band:

| Ask band | `FT_HI` n | Hit | Ask | Rest n | Hit | Ask |
|---|---:|---:|---:|---:|---:|---:|
| 90–93c | 118 | 94.9% | 90.9% | 357 | 89.4% | 90.9% |
| 93–96c | 68 | 91.2% | 94.1% | 184 | 92.4% | 93.9% |
| 96c+ | 21 | 95.2% | 97.1% | 56 | 98.2% | 97.0% |

By market:

| Market | `FT_HI` n | Hit | Ask | Rest n | Hit | Ask |
|---|---:|---:|---:|---:|---:|---:|
| Rebounds | 100 | 95.0% | 92.6% | 225 | 90.7% | 92.3% |
| Assists | 46 | 89.1% | 93.8% | 176 | 93.2% | 93.5% |
| Points | 29 | 89.7% | 91.9% | 101 | 88.1% | 91.6% |
| Threes | 32 | 100% | 91.6% | 95 | 91.6% | 91.3% |

The market does not price flagged players differently (same asks), and the outcomes do not differ in a consistent direction. Assists is the one market where flagged legs ran below the ask (41 of 46); rebounds, the market CLA-236 found most exposed to a realised event, ran the other way.

Other price classes: YES at 85–90c, flagged minus rest −2.6 ± 3.9 (166 against 517 legs); YES at 96c+, −3.1 ± 5.0 (21 against 56); NO ceilings at 90c+, −0.8 ± 1.3 (568 against 1,593).

### 3.4 Flag × cushion [M]

This is the new test this brief was most likely to find something in: a foul-prone player on a rung close to his expectation.

| Cushion (forecast mean ÷ rung) | `FT_HI` n | Hit | Ask | Rest n | Hit | Ask |
|---|---:|---:|---:|---:|---:|---:|
| Under 1.5 | 5 | 100% | 90.0% | 8 | 87.5% | 91.1% |
| 1.5 to 2 | 68 | 92.6% | 91.4% | 228 | 89.9% | 91.6% |
| 2 to 3 | 130 | 93.8% | 93.3% | 347 | 92.2% | 92.9% |
| 3+ | 4 | 100% | 92.0% | 14 | 85.7% | 92.6% |

| Contrast (flagged − unflagged, `hit − ask`) | Flagged n | Rest n | Diff | SE |
|---|---:|---:|---:|---:|
| Thin cushion (under 2), `FT_HI` | 73 | 236 | +3.6 | 3.9 |
| Deep cushion (2+), `FT_HI` | 134 | 361 | +1.7 | 2.1 |
| Thin cushion, fitted p ≥ 0.17 | 37 | 272 | +7.7 | 3.7 |
| Rebounds, `FT_HI` | 100 | 225 | +4.1 | 3.3 |

No interaction. The one cell above two standard errors points against a veto.

What a **realised** event cost the same legs (819 with a minutes baseline):

| | Event n | Hit | No event n | Hit |
|---|---:|---:|---:|---:|
| Thin cushion | 34 | 88.2% | 281 | 90.7% |
| Deep cushion | 49 | 89.8% | 455 | 92.5% |
| Finished 6+ minutes short | 7 | 57.1% | 74 | 73.0% |
| Did not finish short | 76 | 92.1% | 662 | 94.0% |

A deep rung does not shield a leg from the event (−2.7 against −2.5), and the shortfall rows show where the misses come from: 74 of the 81 short-minutes legs had no foul event.

### 3.5 Walk-forward and stability [M]

| Check | Result |
|---|---|
| First 8 dates (Dec 3–11) | flagged minus rest +3.3 ± 4.8 (67 against 216 legs) |
| Last 7 dates (Dec 12–25) | +1.9 ± 2.8 (140 against 381) |
| Expanding shift on flagged legs, scored from Dec 7 | Brier 0.07507 against 0.07501 for the mid (worse by 0.00007); on flagged legs alone 0.05996 against 0.05970 |
| Expanding veto trigger (flagged under rest by 2+ points on earlier dates, 20+ legs each) | never fired on any date |
| Learned shift by date | between −0.10 and +0.23 log-odds, no stable sign |

### 3.6 Forward day, December 26 [M]

Legs the production builder placed, graded, with features from games before Dec 26 only. No bid, so no width filter; one date.

| Ask band | `FT_HI` YES n | Hit | Ask | Rest YES n | Hit | Ask |
|---|---:|---:|---:|---:|---:|---:|
| Under 90c | 14 | 85.7% | 84.3% | 62 | 77.4% | 83.7% |
| 90–96c | 11 | 90.9% | 92.3% | 45 | 86.7% | 92.5% |
| 96c+ | 10 | 100% | 98.1% | 28 | 100% | 98.0% |

Protected series only: under 90c, 7 of 8 against 38 of 48; 90–96c, 8 of 9 against 35 of 41; 96c+, 10 of 10 against 28 of 28. Flagged floors hit at least as often in every band. The price band separates outcomes; the flag does not.

### 3.7 Independence [M]

**Events.** Rotation players (`min10 ≥ 20`, 5+ games): 3,251 player-games in 272 games, event rate 11.8%.

| Pair type | Pairs | Correlation of the event | SE (game-clustered) |
|---|---:|---:|---:|
| Teammates | 8,616 | −0.008 | 0.009 |
| Opponents | 9,708 | +0.013 | 0.011 |

Events per game: mean 1.41, variance 1.37. Around the feed's expected count the variance is 1.28 against 1.20 under independence. A "tight whistle" game that puts several players in trouble at once is not visible in this season's data.

**Leg misses.** Same-game pairs of 90c+ YES floors on different players, residual (`hit − ask`) correlation:

| Flagged players in the pair | Pairs | Games | r | SE |
|---|---:|---:|---:|---:|
| Neither | 1,804 | 85 | −0.013 | 0.020 |
| One | 1,261 | 71 | −0.039 | 0.027 |
| Both | 233 | 45 | +0.055 | 0.060 |

**Same player, different markets** (for example a rebounds floor and an assists floor): unflagged players r = +0.32 ± 0.15 (282 pairs, 76 games); flagged players +0.01 ± 0.03 (69 pairs, 40 games). The flagged figure rests on very few misses and its small error is not a test. The combined reading is the carried one: two floors on one player are one exposure.

For a single parlay, positive dependence between floors raises the chance that all hit, so it is not a hit-rate risk. It is a concentration risk across tickets: one bad game takes out every ticket that holds those legs.

### 3.8 Right tail [M]

**Opposing star.** Starters with `min10 ≥ 28` and 10+ earlier games (699 player-games), by the state of the opposing starting centre:

| Opposing centre | n | Star reaches own P90 points | Points − own mean |
|---|---:|---:|---:|
| `FT_HI` pre-game | 386 | 13.5% | −0.2 |
| Not `FT_HI` | 313 | 16.6% | +0.6 |
| Diff (SE) | | −3.1 (2.8) | −0.8 (0.5) |
| Realised event | 110 | 22.7% | +1.7 |
| No event | 589 | 13.4% | −0.2 |
| Diff (SE) | | +9.3 (4.6) | +1.9 (0.75) |

The effect is real in the game and invisible before it.

**Backup centre.** Bench centres with `min10 ≥ 10` behind a regular starting centre (94 player-games): minutes against baseline +0.9 ± 1.2 when the starter is flagged, −0.1 ± 1.3 when the starter has a realised event (13 games). Rebound P90 tail: 14 of 59 when the starter is flagged against 1 of 17 (+17.8 ± 8.7). Small sample, no minutes mechanism, one of many looks: watch only.

**Own right tail and NO ceilings.** Flagged NO ceilings at 90c+ −0.8 ± 1.3 [M], matching CLA-236 [C]. The standing order already bans player NO ceilings.

### 3.9 What Protection covers [M: rule text]

The Protected series' rule text, read from a pre-bet receipt field:

> If the individual player enters the game during the first half of the game but does not enter the game after the conclusion of the first half, including any overtime period, this Contract resolves to the fair price prior to the opening tip ... If the player enters the game after the conclusion of the first half, this Contract settles based on actual statistics ... Injury, an injury designation, or being ruled out is not required for protection.

Consequences for this topic:

- A starter benched with two or three first-half fouls re-enters after halftime. The leg settles on actual statistics. **No cover.**
- A foul-out happens after halftime. **No cover.**
- A first-half ejection with no return fits the wording, so it should settle at the pre-game fair price. This reading was not tested against a settled contract [H].

Protection stays mandatory on every YES player prop for the reasons it already is; it is not a foul-trouble mitigation.

### 3.10 NCAAB twin (box scores only, no prices) [M]

Built by a subagent of this run from `data/cbb/summaries`; programs and outputs in `CLA-331_scripts/ncaab/`. Event `e2` = 2+ fouls in the first half; `e3` = 3+. Regular starters: 6,075 player-games, 1,376 players, 30 scored slates (Nov 23 to Dec 23).

| Realised class | n | Minutes − baseline | 6+ short | Points − own mean | Synthetic floor hit |
|---|---:|---:|---:|---:|---:|
| None | 4,113 | +0.1 | 16.5% | −0.2 | 87.0% |
| `e2` (21.8% of games) | 1,251 | −2.2 | 24.3% | −0.9 | 83.3% |
| `e3` (1.8%) | 104 | −4.5 | 40.4% | −2.1 | 76.6% |
| Fouled out (4.0%) | 201 | −2.0 | 26.9% | −1.2 | 85.7% |

Against "none": `e2` −2.3 minutes (SE 0.24) and −3.7 points of floor hit rate (SE 1.3); `e3` −4.6 minutes (0.73) and −10.4 (3.8). The synthetic floor is "points at least half the player's season mean"; it is not a market rung.

The as-of flag (shrunk `e2` rate in the top fifth of earlier slates):

| Outcome tonight | Flagged (1,122) | Rest (4,909) | Diff (SE) |
|---|---:|---:|---:|
| `e2` | 30.3% | 19.8% | +10.5 (1.0) |
| Fouled out | 6.7% | 3.3% | +3.3 (0.5) |
| 6+ minutes short | 18.0% | 16.4% | +1.6 (1.0) |
| Synthetic floor hit | 85.3% | 87.0% | −1.7 (1.2) |

By scoring level the floor contrast is −4.1 ± 1.8 (under 10 points a game), −2.3 ± 1.5 (10 to 15) and +3.4 ± 1.9 (15+). Same-game event correlation: teammates +0.006 ± 0.011, opponents +0.019 ± 0.011.

Reading: the college mechanism is about twice the NBA size per event and the event is twice as common, yet the pre-game flag still moves a floor by under two points, and `10.5 × 3.7 ≈ 0.4` points of that is the foul channel. The low-scorer cell is the only lead; it has no price to test against. **No NCAAB rule is proposed.** NCAAB legs stay off live tickets.

### 3.11 Boosters and Dabble [C]

- Tail totals and spreads: the game whistle index moves none of the four booster families in a consistent direction (2,352 walk-forward legs, 147 games).
- Dabble: 476 graded NBA legs, 184 with enough history. Flagged More 7 of 12 against 35 of 56; flagged Less 16 of 31 against 51 of 85. Too few to read.

---

## 4. The rules

### 4.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

**Inclusion thresholds.** The foul feed adds none. A YES player prop qualifies exactly as it does today:

1. It is on a `*PROT` series (mandatory).
2. It passes the price gate carried from the sibling briefs: anchor at ask ≥ 0.96; 90–95c is not an anchor [C].
3. The player's foul class (`FT_HI`, `FT_MID`, `FT_LO`, `FT_UNKNOWN`) is written to the leg row and **not read by the builder**.

**Vetoes.** None from this feed. Explicitly not vetoes: `FT_HI`, `BIG_FT_HI`, `P5_HI`, `LEASH_SHORT`, `OPP_DRAW_HI`, `WHISTLE_HI`, a fitted event probability above any cut, or a stale feed row.

**Probability.** `p_book = mid` on every leg, flagged or not. `prob_adjustment = 0`.

**Rungs.** If the safer rung is at its exposure cap, switch to a different player. Do not move to a tighter rung, and do not move to a looser rung "because he fouls".

**Exposure caps.**

| Cap | Level | Source |
|---|---|---|
| One YES leg per player per ticket | hard | F7 [M], CLA-323 [C] |
| One player's leg on at most 25% of a wave's dollars | soft | CLA-323 R8 [P]; standing order to vary players |
| `FT_HI` players per ticket or per game | **none** | F6 [M] |

**Independence requirements.** Floors on different players multiply, including two flagged players in the same game. No correlation haircut is applied for foul reasons. The lint reports a stack (3+ `FT_HI` players with YES legs in one game on one ticket) as information, because the both-flagged estimate (+0.055 ± 0.060) cannot yet exclude a correlation of 0.15.

**Multiplier efficiency.** The feed removes no leg, so no ladder changes. For scale, the legs needed to reach a target at a given mean ask are `ln(multiple) / −ln(ask)`:

| Mean ask | 100x | 250x | 500x | 1000x |
|---|---:|---:|---:|---:|
| 0.93 | 64 | 76 | 86 | 95 |
| 0.96 | 113 | 135 | 152 | 169 |

A foul veto would cut today's 90c+ YES inventory from 141 distinct legs to 104 and the 96c+ inventory from 37 to 23 [M]. The 1000x tickets hold 43 to 93 NBA YES legs, so the builder would have to fill the gap from legs under 90c, which hit 79% on Dec 26 against an 84% ask (§3.6).

**Boosters.** Tail-total and spread boosters are selected as today. They do not read the whistle index.

### 4.2 Dabble 16-leg slips

- Exactly 16 legs. The foul class changes no rank, no More/Less choice and no player.
- One leg per player (F7).
- No "Less" leg is chosen because a player is foul-prone, and no "More" leg is dropped for it.
- Scale: with a league event rate of 10.5%, a slip of 16 different players has no foul-trouble game among them with probability `0.895^16 = 17%`. Five slips in six will contain one. That is the normal condition the leg prices already reflect, not a reason to rebuild a slip.

### 4.3 Pre-bet audit and post-mortem

**Pre-bet.** One row per NBA player leg (`cla331.nba09.legrules.v1`) and one per ticket (`cla331.nba09.ticketlint.v1`). Codes:

| Code | Meaning | Blocks? |
|---|---|---|
| `E_YES_NOT_PROT` | YES player prop not on a Protected series | Standing order; the audit already enforces it. Not a foul rule |
| `W_NO_PLAYER_CEILING` | NO-side player leg without an owner-requested leg type | No; standing-order reminder |
| `I_NO_PLAYER_LEG_OWNER_REQUESTED` | NO-side player leg recorded as owner-requested | No |
| `W_SAME_PLAYER_MULTI` | a player holds 2+ YES legs on one ticket | No in shadow; F7 says it should be a hard cap |
| `W_FT_UNMATCHED` | leg not joined to a feed row | No |
| `I_FT_HI`, `I_BIG_FT_HI` | foul class | No |
| `I_FT_GAME_STACK` | 3+ `FT_HI` players with YES legs in one game | No |
| `I_FEED_STALE`, `I_FEED_THIN` | feed row older than 4 days, or under 8 games | No |
| `I_PRICE_BELOW_96` | YES leg under the carried anchor price | No |

`blocks` is always empty for this feed.

**Post-mortem.** Keep CLA-236's four tags on every missed NBA player leg [C]:

| Tag | Rule | Share of 69 missed 90c+ YES legs [C] |
|---|---|---:|
| `foul_trouble` | event and minutes short | 3 |
| `foul_event_no_minutes_loss` | event, minutes normal | 9 |
| `minutes_short_no_foul` | minutes short, no event | 20 |
| `other_miss` | neither | 37 |

Add one check [P]: `prot_h1_exit` when a player entered in the first half and not after it. The leg should have settled at the pre-game fair price; a different settlement is a grading query, not a model finding.

---

## 5. Worked examples

All examples use today's receipts through pre-bet fields only. No Dec 27 result was read.

### 5.1 Today's tickets through the lint [M]

28 tickets, $80.88. Four are NO-side tickets (`D27_NBA_NO90_*`, $13.37, 180 NO leg slots, every one recorded as `owner_requested_high_ceiling_no`; 52 of the 180 are on `FT_HI` players). The other 24 hold $67.51.

Across the wave: 1,427 NBA player leg slots, 296 distinct legs, 123 players, 31 of them `FT_HI`. Every slot joined to a feed row after mapping accented names. 343 of 1,247 YES slots (27.5%) are on flagged players. Mean ask of the 50 distinct flagged YES legs is 0.924; of the 162 others, 0.913. Feed status of the 123 players: 8 `OK`, 113 `OK_STALE`, 2 `THIN_SAMPLE` (no game files exist for Dec 22, 23, 24 or 26).

| Ticket | Stake | NBA YES legs | Players | `FT_HI` players | Expected foul-trouble games | P(none) | Most `FT_HI` players in one game | Most YES legs on one player |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `D27_NBA_YES90_1000X` | $3.37 | 86 | 68 | 22 | 8.4 | 0.0% | 5 | 2 |
| `D27_NBA_YES90_500X` | $3.33 | 81 | 67 | 22 | 8.3 | 0.0% | 5 | 2 |
| `D27_NBA_YES90_250X` | $3.40 | 66 | 66 | 22 | 8.2 | 0.0% | 5 | 1 |
| `D27_NBA_YES90_100X` | $3.49 | 63 | 63 | 20 | 7.9 | 0.0% | 5 | 1 |
| `D27_PM_PROT_1000X` | $2.38 | 84 | 67 | 21 | 8.1 | 0.0% | 5 | 2 |
| `D27_PM_PROT_500X` | $2.36 | 79 | 65 | 20 | 7.9 | 0.0% | 5 | 2 |
| `D27_PM_PROT_250X` | $2.42 | 47 | 41 | 12 | 5.0 | 0.4% | 3 | 2 |
| `D27_PM_PROT_100X` | $2.50 | 34 | 31 | 10 | 3.9 | 1.4% | 3 | 2 |
| `D27_PM_PROT_50X` | $2.49 | 29 | 27 | 9 | 3.3 | 2.7% | 3 | 2 |
| `D27_PROT_A_1000X` | $2.42 | 43 | 43 | 9 | 4.9 | 0.5% | 2 | 1 |
| `D27_PROT_A_500X` | $2.42 | 35 | 35 | 8 | 4.0 | 1.3% | 3 | 1 |
| `D27_PROT_A_250X` | $2.48 | 41 | 41 | 9 | 4.9 | 0.5% | 2 | 1 |
| `D27_PROT_A_100X` | $2.49 | 29 | 29 | 7 | 3.4 | 2.5% | 2 | 1 |
| `D27_PROT_A_50X` | $2.50 | 27 | 27 | 6 | 3.3 | 2.9% | 2 | 1 |
| `D27_PROT_B_1000X` | $2.42 | 60 | 60 | 16 | 7.1 | 0.0% | 4 | 1 |
| `D27_PROT_B_500X` | $2.38 | 67 | 67 | 16 | 7.9 | 0.0% | 3 | 1 |
| `D27_PROT_B_250X` | $2.48 | 34 | 34 | 9 | 4.1 | 1.3% | 2 | 1 |
| `D27_PROT_B_100X` | $2.49 | 27 | 27 | 5 | 3.0 | 4.2% | 2 | 1 |
| `D27_PROT_B_50X` | $2.49 | 23 | 23 | 5 | 2.7 | 5.7% | 2 | 1 |
| `D27_PROT_C90_1000X` | $3.39 | 93 | 82 | 21 | 9.5 | 0.0% | 4 | 2 |
| `D27_PROT_C90_500X` | $3.40 | 89 | 80 | 21 | 9.4 | 0.0% | 4 | 2 |
| `D27_PROT_C90_250X` | $3.45 | 52 | 52 | 15 | 6.3 | 0.1% | 4 | 1 |
| `D27_PROT_C90_100X` | $3.48 | 34 | 34 | 9 | 4.1 | 1.2% | 3 | 1 |
| `D27_PROT_C90_50X` | $3.49 | 24 | 24 | 7 | 2.9 | 4.2% | 2 | 1 |

Lint codes: `I_FT_GAME_STACK` on 16 tickets, `W_SAME_PLAYER_MULTI` on 9, `I_NO_PLAYER_LEGS` on 4, `E_YES_NOT_PROT` on none. Decision on every leg: `NO_ACTION`.

What the table says: foul-trouble games are certain on every ticket, flagged players are 19% to 33% of each ticket's players, and neither fact is a reason to change a ticket. The one actionable line is not about fouls: nine tickets hold two YES legs on the same player.

### 5.2 One flagged leg [M]

Jaren Jackson Jr., 2+ rebounds, Protected, ask 0.90, bid 0.89.

| Field | Value |
|---|---|
| Foul class | `FT_HI` (`ftr` 0.214, fitted `p_ft_tonight` 0.177, 4.7 fouls per 36) |
| Feed status | `OK_STALE` |
| Chance of finishing 6+ minutes short | `0.102 + 0.177 × 0.069 = 11.4%`; for a league-average player `0.102 + 0.105 × 0.069 = 10.9%` |
| Price gate | `PROT_90_95`: not an anchor by price [C] |
| Booked probability | 0.895 (the mid) |
| Decision from this feed | `NO_ACTION`, adjustment 0 |
| Wave exposure | on 19 tickets carrying $55.26 of the $67.51 YES-side stake (82%) |

Being foul-prone adds half a point of shortfall risk. The two things worth acting on are the price band and the 82% concentration, both findings of other briefs.

### 5.3 A stack [M]

On `D27_NBA_YES90_1000X`, UTA at SAC has five `FT_HI` players with YES legs: Ace Bailey (fitted 0.210), De'Andre Hunter (0.180), Domantas Sabonis (0.227), Jaren Jackson Jr. (0.177) and Jaxson Hayes (0.172). BKN at NYK has four (Day'Ron Sharpe, Josh Hart, Karl-Anthony Towns, OG Anunoby) and POR at DET four (Ausar Thompson, Donovan Clingan, Duncan Robinson, Toumani Camara; a fifth, Paul Reed, appears on other tickets).

Expected foul-trouble games among the five UTA–SAC players: 0.97. Under independence the chance that three or more of them have one is 5.3%; for the two four-player games it is 3.0% and 2.1%. The measured pair correlation (−0.008 teammates, +0.013 opponents) gives no reason to raise those figures. The lint writes `I_FT_GAME_STACK` and the tickets stand.

### 5.4 Rung at its cap [M pre-bet fields, P decision]

Domantas Sabonis 8+ rebounds, Protected, ask 0.91, bid 0.87, `FT_HI` (`ftr` 0.292), on 17 tickets carrying $50.34. Suppose the 8+ rung has reached its exposure cap.

- Wrong: move to 10+ rebounds on Sabonis. A tighter rung on the same player cost 16.5 points on the rebound panel [C].
- Wrong: skip him "because he fouls" and count that as risk control. Flagged rebound floors hit 95.0% against 90.7% (§3.3).
- Right: take a different player's leg that passes the price gate. The foul class of the replacement is not consulted.

### 5.5 Post-mortem [C]

December 13, Domantas Sabonis 2+ assists, YES at 0.95, missed. He had 3 fouls by halftime, sat within 120 seconds of the third, fouled out and played 19 minutes against a 31.5 baseline. Pre-game he was `FT_HI` (fitted 0.199). Tag: `foul_trouble`.

This is the case a veto is meant to prevent, and it is one of three such misses in 15 dates. Over the same dates the flag marked 207 floors, of which 194 hit. Tag the miss; do not build a rule from it.

### 5.6 Dabble [P]

A 16-leg slip of 16 different NBA players, four of them `FT_HI`. Expected foul-trouble games: `12 × 0.082 + 4 × 0.186 = 1.7`. Replacing the four flagged players with unflagged ones lowers that to 1.3 and, at a 2.7-point cost per event [C], would raise the expected number of hits by about 0.011 legs out of 16. The measured leg-level difference runs the other way (§3.3). Keep the slip.

### 5.7 A ladder in dollars [P]

Four tickets at $2.50 each ($10.00): 100x, 250x, 500x, 1000x.

- With the foul feed in shadow: the tickets are exactly what the builder produces today. Cost of the feed: $0.
- With a foul veto: about a quarter of the 90c+ YES inventory and 38% of the 96c+ inventory is unavailable (§4.1). To reach the same multiples the builder must add legs from under 90c. If each of the roughly 20 flagged legs on a large ticket were replaced by a leg hitting 2.6 points less (the measured, non-significant gap), the ticket's chance that all NBA legs hit would be multiplied by `(0.911 / 0.937)^20 ≈ 0.57`. That is an illustration of direction, not a forecast: the gap is 1.0 standard errors.
- Upper bound on what the feed could ever be worth if the mechanism were entirely unpriced: `0.10 × 2.7 ≈ 0.3` points per flagged leg [C], about $0.29 per $100 staked on a 92c leg.

---

## 6. Prototype

### 6.1 Stages

| Stage | File | Input | Output | Ran? |
|---|---|---|---|---|
| S0 | `stage_s0_join.jq` | `cla236.nba09.v1` feed + ticket rows (pre-bet fields) | one row per NBA player leg slot with feed fields | Yes, inline |
| S1 | `stage_s1_legrules.jq` | S0 rows | `shadow_cla331_legrules_2026-12-27.jsonl` (1,427 rows) | Yes, inline |
| S2 | `stage_s2_ticketlint.jq` | S1 rows | `shadow_cla331_ticketlint_2026-12-27.jsonl` (28 rows) | Yes, inline |

The saved `.jq` files are the executed one-line programs re-typed with line breaks and comments; `jq -f` is refused here, so the files themselves were not run. The upstream feed (stages A to C) is CLA-236's.

### 6.2 Pseudocode

```
FEED = {name_key: row}            # cla236.nba09.v1, built before the first tip, leak_ok true

def leg_rule(leg):                # leg: ticker, side, ask, bid, protected, player, game_key, leg_type
    row  = FEED.get(name_key(leg.player))        # accents mapped, letters only, lower case
    mid  = (leg.ask + leg.bid) / 2 if leg.bid is not None else leg.ask
    cls  = "FT_UNKNOWN" if row is None else \
           "FT_HI" if "FT_HI" in row.flags else \
           "FT_LO" if "FT_LO" in row.flags else "FT_MID"
    gate = "NO_SIDE" if leg.side != "yes" else \
           "NOT_PROT" if not leg.protected else \
           "PROT_96_PLUS" if leg.ask >= 0.96 else \
           "PROT_90_95" if leg.ask >= 0.90 else "PROT_UNDER_90"
    codes = []
    if leg.side == "yes" and not leg.protected:        codes += ["E_YES_NOT_PROT"]
    if leg.side == "no":
        codes += ["I_NO_PLAYER_LEG_OWNER_REQUESTED"] if leg.leg_type.startswith("owner_requested") \
                 else ["W_NO_PLAYER_CEILING"]
    if cls == "FT_HI":                                 codes += ["I_FT_HI"]
    if row and "BIG_FT_HI" in row.flags:               codes += ["I_BIG_FT_HI"]
    if row and row.status == "OK_STALE":               codes += ["I_FEED_STALE"]
    if row and row.status in ("THIN_SAMPLE", "NO_HISTORY"): codes += ["I_FEED_THIN"]
    if row is None:                                    codes += ["W_FT_UNMATCHED"]
    if leg.side == "yes" and leg.ask < 0.96:           codes += ["I_PRICE_BELOW_96"]
    return {foul_class: cls, price_gate: gate, p_book: mid,
            p_short6: None if row is None else 0.102 + row.p_ft_tonight * 0.069,
            codes: codes, decision: "NO_ACTION", prob_adjustment: 0}

def ticket_lint(leg_rows):        # all rows of one ticket
    yes     = [r for r in leg_rows if r.side == "yes"]
    players = unique_by_name(r for r in yes if r.join == "MATCHED")
    hi      = [p for p in players if p.foul_class == "FT_HI"]
    codes = []
    if any(not r.protected for r in yes):                       codes += ["E_YES_NOT_PROT"]
    if max_count(hi, key=game_key) >= 3:                        codes += ["I_FT_GAME_STACK"]
    if max_count(yes, key=name_key) >= 2:                       codes += ["W_SAME_PLAYER_MULTI"]
    if any(r.side == "no" for r in leg_rows):                   codes += ["I_NO_PLAYER_LEGS"]
    return {expected_ft_games: sum(p.p_ft_tonight for p in players),
            p_no_ft_game: prod(1 - p.p_ft_tonight for p in players),
            ft_hi_players: len(hi), codes: codes, blocks: []}
```

The builder reads none of these fields. The pre-bet audit writes them; the loss autopsy joins them on `ticker`.

### 6.3 Shadow-output schema

`cla331.nba09.legrules.v1`, one row per NBA player leg slot:

| Field | Type | Notes |
|---|---|---|
| `schema`, `shadow_only`, `slate` | string, true, date | |
| `ticket_tag`, `stake_usd`, `target_multiple` | string, dollars, number | from the receipt |
| `ticker`, `side`, `series`, `protected`, `leg_type` | | pre-bet fields |
| `player`, `name_key`, `game_key`, `rung` | | `name_key` is the join key |
| `ask`, `bid`, `mid`, `p_book` | 0–1 | `p_book = mid` |
| `join` | `MATCHED` / `UNMATCHED` / `AMBIGUOUS` | |
| `feed_status` | `OK` / `OK_STALE` / `THIN_SAMPLE` / `NO_HISTORY` / null | from the feed |
| `pos`, `p_ft_tonight`, `ftr`, `pf36` | | from the feed |
| `foul_class` | `FT_HI` / `FT_MID` / `FT_LO` / `FT_UNKNOWN` | |
| `price_gate` | `PROT_96_PLUS` / `PROT_90_95` / `PROT_UNDER_90` / `NOT_PROT` / `NO_SIDE` | carried gate, recorded for the autopsy |
| `p_short6` | 0–1 or null | descriptive: chance of finishing 6+ minutes short |
| `codes` | list | §4.3 |
| `decision` | always `NO_ACTION` | |
| `prob_adjustment` | always 0 | |

`cla331.nba09.ticketlint.v1`, one row per ticket: `ticket_tag`, `stake_usd`, `target_multiple`, `nba_player_legs`, `yes_legs`, `no_legs`, `yes_players`, `ft_hi_players`, `ft_hi_share`, `expected_ft_games`, `p_no_ft_game`, `max_ft_hi_players_one_game`, `max_yes_legs_one_player`, `yes_not_prot`, `unmatched`, `ask_product_yes`, `no_legs_on_ft_hi`, `codes`, `blocks` (always empty).

Checks on today's output [M]: 1,427 leg rows, all `NO_ACTION`, all adjustments 0; classes 395 `FT_HI`, 552 `FT_MID`, 480 `FT_LO`; price gates 212 at 96c+, 847 at 90–95c, 188 under 90c, 180 NO-side; 28 ticket rows.

### 6.4 Known gaps in the stages

- The slate date is a literal in S1.
- The name join maps 17 accented characters by hand; an unmapped accent produces `W_FT_UNMATCHED` (28 slots before the map was added, 0 after). A shared Kalshi token (two players with one initial and surname on a team) would be `AMBIGUOUS`; none occurred today.
- `p_short6` uses two constants from one partial season.
- `ask_product_yes` covers NBA YES player legs only, not the ticket's NFL, NHL or game legs.
- The feed was built at 12:01 AM PT; injury status changes after that are not in it.

---

## 7. Promotion criteria

Nothing is promoted. The neutrality rules F1–F3, F6 and F9 need no promotion: they describe what the builder already does.

A foul-based selection rule could be proposed to Blaine only if all of these hold on legs dated 2026-12-27 or later:

1. Paper-tested on single contracts first, every variant counted in the multiple-testing ledger, one holdout untouched (standing order).
2. Forward t-statistic at least 3.0 in the direction of the rule, date-clustered (standing order). The current standard error is 2.3 points on 15 dates, so a 3-point effect needs about 80 leg dates and a 2-point effect about 180.
3. Same sign in each chronological half and in at least two of the four markets.
4. The rule lowers Brier against the mid, not only against the ask.
5. A continuous control for projected minutes and the spread leaves the effect above 1.5 standard errors.
6. Blaine has seen it and said yes.

Pre-registered forward candidates, so that only these are tested:

| ID | Candidate | Direction | Starts from |
|---|---|---|---|
| G1 | `FT_HI` YES floors at 90c+ | fewer hits | +2.4 ± 2.3 (wrong sign) |
| G2 | `BIG_FT_HI` NO legs (CLA-236's registration) | fewer hits | −0.8 ± 1.3 on all flagged NO |
| G3 | Both-flagged same-game floor pairs | co-miss r above 0.15 | +0.055 ± 0.060 |
| G4 | Backup-centre rebound right tail behind an `FT_HI` starter | more hits against a real ask | +17.8 ± 8.7 on box scores, no price |
| G5 | NCAAB flagged starters scoring under 10 a game, points floors | fewer hits against a real ask | −4.1 ± 1.8, synthetic rung |

Kill rule: if after 60 leg dates none of G1–G4 reaches 1.5 standard errors, close NBA-09 as a pre-game input and keep only the audit line and the post-mortem tag. G5 stays closed unless NCAAB legs are re-enabled.

Today's shadow files are the first forward registration: 1,427 leg rows and 28 ticket rows, ungraded and sealed.

---

## 8. Limits and what was not verified

- **One partial season.** NBA events are tested on 34 slates; real legs join on 15 dates; the forward day is one date. NCAAB is 30 scored slates with no prices.
- **Mostly the same legs as CLA-146 and CLA-236.** The new evidence here is the cushion interaction, the pair tests, the walk-forward veto, the right-tail tests, the shortfall decomposition, the NCAAB twin and today's pre-bet lint. The base flag contrast is a re-run, not an independent replication.
- **Multiple testing.** About 40 NBA and 30 NCAAB contrasts, uncorrected. Pre-game contrasts on a leg outcome with a nominal z above 2: thin cushion with fitted p ≥ 0.17 (+7.7 ± 3.7, against a veto), backup-centre rebound tail (+17.8 ± 8.7), NCAAB low-scorer floor (−4.1 ± 1.8). None reaches 3.0.
- **Holdout hygiene.** The NCAAB extraction pass read every file in `data/cbb/summaries`, which already contains Dec 27 games. It wrote 107 box rows from that slate to an intermediate file; they were deleted before any feature or statistic was computed, and no number here uses them. No NBA result for Dec 27 was read: `data/raw/nba_v2/summary` has no game after Dec 25, and the receipts were read through 14 named pre-bet leg fields (player, keys, team, ticker, side, ask, bid, rung, series, sport, protected flag, game key, kind, leg type), five ticket fields (tag, stake, leg count, target multiple, protection flag) and the static title and rule text of two legs. Field names of the receipt were listed once; no fill, payout, balance or settlement value was printed or used.
- **Protection reading.** The rule text is quoted from a receipt; how a first-half ejection actually settles was not checked against a settled contract.
- **Quotes.** Panel quotes are the last pre-tip snapshot. The Dec 26 legs have no bid and no placement time; some may have been placed in play.
- **Feed staleness.** 113 of today's 123 players have a feed row more than four days old.
- **Not read.** The parlay builder, the Dabble builder and the pre-bet audit code were not opened; §4 and §6 are a contract for them, not a diff.
- **No Python.** The stages ran as inline `jq`. There is no executed Python and no new port.
- **Other sports.** NFL, NHL, NCAAF and MLB were not tested because the mechanism does not exist there.

---

## 9. Files

All under `research/claude_architect/reports/CLA-331_scripts/`.

| File | Rows | Content |
|---|---:|---|
| `legsx.jsonl` | 13,215 | CLA-236 leg panel joined to the forecast mean, SD and L20 fields of the CLA-053 panel (key ticker + side) |
| `d27_tickets_prebet.jsonl` | 28 | today's tickets, pre-bet fields only |
| `d27_legs_ft.jsonl` | 1,427 | S0 output: NBA player leg slots with feed fields |
| `d27_ft_lint.jsonl` | 28 | first per-ticket summary (superseded by the S2 file, kept for parity) |
| `shadow_cla331_legrules_2026-12-27.jsonl` | 1,427 | S1 output, schema `cla331.nba09.legrules.v1` |
| `shadow_cla331_ticketlint_2026-12-27.jsonl` | 28 | S2 output, schema `cla331.nba09.ticketlint.v1` |
| `stage_s0_join.jq`, `stage_s1_legrules.jq`, `stage_s2_ticketlint.jq` | | stage programs (ran inline) |
| `analysis_programs.md` | | every analysis program body, with the section it feeds |
| `ledger_entry_cla331.json` | | tests run, variants counted, forward registrations |
| `ncaab/` | | NCAAB twin: `pg_ncaab.jsonl`, `asof_ncaab.jsonl` (61,123 rows each), four output files, `README.md` with programs |
