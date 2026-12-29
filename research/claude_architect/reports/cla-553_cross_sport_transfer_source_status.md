# CLA-553: Cross-sport transfer of "Source status"

Worker 5, 2026-12-28, 02:00 to about 02:35 PT. Research and spec only. No bets, RFQs, production edits, daemon restarts or commits. No SQLite database was opened. Results for games on Dec 27 or later were not opened (the sealed holdout stays sealed). `python3` needs approval in this runner, so every number below comes from single-line jq programs. They are saved verbatim in `research/claude_architect/reports/CLA-553_scripts/README.md`.

## 0. Verdict

1. **"Source status" is a section heading, not a hypothesis.** In `research/discovery/2026-12-26_discovery.md:35-38` it reports which discovery sources were reachable: Reddit RSS returned HTML placeholders, web search was locked out, and arXiv was reachable. The brief generator turns every heading into a topic. The nearest reading that bears on legs, used by the source-status family (CLA-182, 209, 272, 300, 370, 373, 398, 461), is this: **was the input that could change a leg's true probability present and current when the leg was bought?** That input can be availability, quote or model freshness, or game phase. This brief tests whether that idea carries from NBA, where it was built, to the other five core sports.
2. **Freshness and width flags do not transfer in any sport. They are telemetry.** At tracker mid 0.85+, flagged legs in NBA, NCAAB and NHL hit at or above the mid in 8 of 9 cells (range -0.1 to +1.6 pp). A per-sport walk-forward shift beat the raw mid on Brier in 0 of 8 testable cells by more than 0.00011. NHL shifts made Brier worse (-0.00055 and -0.00266).
3. **The availability label transfers as a void predictor only, and only where a feed exists before the decision.** Today that is NBA alone. Earlier work found that in NBA an ESPN Out or Doubtful tier within 180 minutes of tip voids 15 of 16 player-games, against 10 of 1,432 for unlisted players (walk-forward void Brier z -3.3, CLA-300). The other sports:
   - **NHL.** The only on-disk injury source (the `injuries` block in ESPN summaries) is a post-game, fetch-time list. Of 2,125 entries, 1,452 are dated after the game (median 196 h after). Among 1,008 placed NHL player legs in covered games, **0** were on a list dated before tip - 60. The fetch-time list caught 3 of 11 voids and also tags 71 non-void legs. NHL voids are lineup scratches, and all 22 are on NO legs.
   - **NFL.** The ESPN snapshot has a median age of 9 h at the leg (p75 62 h). Only 5 of 685 legs had a snapshot under 3.5 h old. Voids are 9 of 1,468 unique legs, and 5 of the 11 void ticket-legs are protected exits that no feed can predict. Label cells have date-clustered SEs of 2.6 to 23 pp, so they cannot be tested.
   - **NCAAB and NCAAF.** ESPN summaries carry no injury entries (0 of 12 NCAAB files and 0 of about 260 NCAAF bowl snapshots checked). Placed legs are game lines with 0 voids.
   - **MLB.** Off-season. One ticket with 9 legs on disk, so there is nothing to test.
4. **Phase (bought after the start) transfers in sign but not in significance.** Live-bought unique legs went NBA -1.4 pp vs ask (SE 2.0), NHL -1.7 (SE 2.7) and NCAAB +2.1 (SE 3.2). NBA "tipping" legs went -7.2 (one slate). **NFL and NCAAF legs have no phase at all (100% `unknown`)**, because the tracker never logged football. That is the one concrete coverage gap this brief can fix: put scoreboard start times into the phase check for football.
5. **Promotions: 0.** No rule reaches forward t >= 3.0. The deliverable is a cross-sport source board (`cla553.source_status_xs.v1`, section 5) with per-sport availability sources, freshness windows and void priors. It drives only (a) a shadow swap-player hint and (b) the pre-bet audit's phase check. Accuracy is never shifted.

## 1. What "source status" means per sport

| Sport | Literal source status (discovery) | Leg-level analog | Decision-time source on disk | Readable here | Status |
|---|---|---|---|---|---|
| NBA | n/a (shared discovery feeds) | ESPN injury tier at tip - 60, time since the quote changed, width, model age, phase | `data/raw/nba_v2/injuries/*.json` (233 time-stamped snapshots), tracker | yes | void predictor proven (shadow); freshness null |
| NHL | same | projected-lineup / morning-skate scratch, goalie confirmation, tracker freshness, phase | tracker only; ESPN summary injuries are post-game; DailyFaceoff/RotoWire are `.html.gz` fetched about 6:18 PM PT | lineups unreadable and too late | **gap**: no decision-time lineup source |
| NFL | same | official inactives (kickoff - 90 min), Wed-Fri practice report status, phase | `data/raw/nfl_v4/injuries_current_*.json` (50 snapshots, 25-newest-per-team cap) | yes | too stale (median 9 h), voids 0.6% |
| NCAAB | same | key-player absence moving the line; line freshness and first listing | tracker (stopped Dec 23); no injury feed | partial | excluded from live tickets; line-freshness shadow lead (CLA-209) |
| NCAAF | same | bowl opt-outs / portal status, line freshness | `data/raw/cfb/summary_snapshots/` (48 bowls, time-stamped, no injury entries) | yes | no availability field; no phase |
| MLB | same | confirmed lineup card (about T - 3 to 4 h), probable-pitcher scratch | `research/freebuff_runs/fbq530_work/raw/sched_*.json` (probables, no fetch stamps) | yes | off-season; design only |

The literal discovery status (Reddit placeholders, web lockout, arXiv reachable) is the same for all six sports, because those feeds are not sport-specific. It has no bearing on leg probability. It matters only in that a sport whose availability source is a web page (NHL lineups, MLB lineup cards) inherits the same fetch fragility. That is why the board in section 5 carries a `fetch_state` per source.

## 2. Data and method

- **Placed ticket-legs:** `CLA-461_scripts/tl3.jsonl`. These are 18,336 graded ticket-legs from the `leg_grades` rows of `data/real_kalshi_combos.jsonl`, with voids and none on Dec 27+. Unique leg = ticker + side, first row kept. Hit = `o == "hit"`. Voids are excluded from hit rates and counted separately.
- **Tracker legs at tip - 60:** `CLA-272_scripts/shadow_hist_t60.jsonl` (NBA, NCAAB, NHL; Dec 3-25). Reference probability is the tracker mid `p_ref`. The flags are width >= 5c, model snapshot 6 h+ old, and quote unchanged 90+ min (CLA-209: this is time since the quote last *changed*, not time since it was looked at).
- **NFL labels:** `CLA-370_scripts/nfl_legs_labeled.jsonl`. This holds the ESPN NFL status in force at the leg, with snapshot age.
- **NHL labels (new):** `data/raw/grading/espn_nhl_*.json`, 320 summaries. Injury entries were keyed by first initial + surname letters. They were joined to unique placed NHL player legs on the Kalshi date token and a suffix match of the ticker's player token, with the ESPN team required inside the ticker's game token. The label is "as-of" when the entry's own `date` is before tip - 60 min.
- **Uncertainty:** standard errors are clustered by slate date (sum of per-date residuals, root sum of squares over n). Walk-forward means fit on slates before Dec 15 and test on Dec 15-25. Shifted probabilities are clipped to [0.5, 0.995].
- **Multiple-testing count for the ledger:** 9 flag cells + 8 walk-forward cells + 14 sport-by-phase cells + 8 NFL label-by-side cells + 2 NHL label variants = **41 looks**, 0 promoted.

## 3. Results

### 3.1 Coverage of placed ticket-legs by sport (P1, P10)

| Sport | Ticket-legs | Tickets | Unique legs | No ask | With tracker status | Phase known (pre/live/tipping) | PROT legs | Void ticket-legs (kind) | Unique void legs | Tickets with a void | Σ ln(1/ask) over voids |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 10,284 | 428 | 5,811 | 1,247 | 7,074 | 6,530 (63%) | 2,360 | 78 (DNP 43, left in Q2 12, PROT exit 23) | 40 | 51 | 7.25 |
| NHL | 3,754 | 257 | 1,926 | 805 | 2,022 | 1,833 (49%) | 0 | 39 (DNP 39) | 22 | 25 | 3.39 |
| NFL | 2,428 | 204 | 1,468 | 918 | 795 | **0 (0%)** | 328 | 11 (DNP 6, PROT exit 5) | 9 | 7 | 0.48 |
| NCAAB | 1,323 | 130 | 709 | 84 | 1,253 | 1,159 (88%) | 0 | 0 | 0 | 0 | 0 |
| NCAAF | 534 | 49 | 351 | **472** | 7 | **0 (0%)** | 0 | 0 | 0 | 0 | 0 |
| MLB | 9 | 1 | 9 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

(Four `cwbb` ticket-legs, women's college basketball, are out of scope and are excluded from everything else here.)

Reading:
- **Football is source-blind.** NFL has no phase on any leg and no ask on 38% of ticket-legs. NCAAF has no phase on any leg and no ask on 88%. A pre-bet audit cannot test "bought after the start" for football, and post-mortems cannot score it against the price.
- **Voids waste multiplier; they do not lose tickets.** A void looks like proportional removal (CLA-398: the one void-only combo paid 89.8%). Each voided NBA leg removed about ln(1/a) ≈ 0.10 from the ticket's log multiplier, so the payout fell by about 10% for each voided leg. Only 1 ticket per sport had a void and no miss among that sport's own legs. In money terms, the void problem is a few dollars of multiplier in December. It is not a hit-rate problem.

### 3.2 Phase: unique legs, hit minus ask (P2)

| Sport | Phase | n | Slates | Hit % | Ask % | Hit - ask (pp) | SE |
|---|---|---|---|---|---|---|---|
| NBA | pre | 2,700 | 12 | 87.8 | 88.5 | -0.7 | 0.6 |
| NBA | live | 284 | 8 | 86.6 | 88.0 | -1.4 | 2.0 |
| NBA | tipping | 101 | 1 | 82.2 | 89.4 | -7.2 | 7.2 |
| NBA | unknown | 1,992 | 25 | 84.6 | 83.5 | +1.1 | 0.8 |
| NHL | pre | 659 | 9 | 86.0 | 85.5 | +0.5 | 1.3 |
| NHL | live | 73 | 3 | 82.2 | 83.9 | -1.7 | 2.7 |
| NHL | unknown | 640 | 20 | 84.4 | 83.3 | +1.1 | 1.9 |
| NCAAB | pre | 497 | 9 | 81.9 | 85.1 | -3.2 | 2.7 |
| NCAAB | live | 50 | 3 | 90.0 | 87.9 | +2.1 | 3.2 |
| NCAAB | unknown | 132 | 8 | 82.6 | 85.6 | -3.0 | 3.6 |
| NFL | unknown | 887 | 20 | 78.6 | 81.0 | -2.4 | 1.5 |
| NCAAF | unknown | 55 | 5 | 83.6 | 87.9 | -4.3 | 6.0 |

The NBA sign (after-start legs run under the ask) shows up again in NHL. NCAAB goes the other way. No cell reaches |z| 2. Phase stays a **binding audit check**, kept for safety (a live leg priced off a stale pre-game quote is a known failure mode). It is not a probability adjustment.

### 3.3 Freshness and width flags at tracker mid 0.85+, tip - 60 (P3, P4)

| Sport | All legs (hit - mid) | Width 5c+ | Model 6 h+ old | Quote unchanged 90+ min |
|---|---|---|---|---|
| NBA | n 6,387, +0.6 | n 112, +1.2 (SE 1.6) | n 2,207, +0.8 (0.8) | n 2,431, +0.9 (0.6) |
| NCAAB | n 8,448, +0.2 | n 1,787, +0.8 (0.6) | n 2,860, 0.0 (0.6) | n 4,200, +1.0 (0.5) |
| NHL | n 1,073, +0.6 | n 12, +1.6 (3.5) | n 939, +0.5 (1.0) | n 630, -0.1 (1.5) |

Walk-forward (fit on slates before Dec 15, test Dec 15-25), Brier gain of mid + shift over the raw mid:

| Sport | Flag | Train n | Test n | Fitted shift (pp) | Test hit - mid (pp) | Brier gain |
|---|---|---|---|---|---|---|
| NBA | width | 18 | 94 | +4.8 | +0.5 | -0.00179 |
| NBA | model age | 1,055 | 1,152 | +0.7 | +0.9 | +0.00008 |
| NBA | change age | 1,201 | 1,230 | +0.1 | +1.7 | +0.00002 |
| NCAAB | width | 1,099 | 688 | +0.7 | +0.9 | +0.00008 |
| NCAAB | model age | 663 | 2,197 | +0.8 | -0.2 | -0.00009 |
| NCAAB | change age | 2,354 | 1,846 | +1.0 | +1.0 | +0.00011 |
| NHL | model age | 720 | 219 | -0.6 | +4.0 | -0.00055 |
| NHL | change age | 419 | 211 | -2.4 | +4.4 | -0.00266 |
| NHL | width | 12 | 0 | n/a | n/a | n/a |

**Transfer verdict: none.** A stale or wide quote is not a worse leg in any sport. If anything, unchanged quotes that are still being watched hit slightly above the mid, in line with CLA-209's +0.78 pp. The NHL fitted shifts reversed sign out of sample. This repeats the NBA finding (CLA-182/272: 0 of 13 and 0 of 8) in two more sports, so the family is closed for accuracy in every sport the tracker covers. NFL, NCAAF and MLB have no tracker quotes, so they cannot be tested. There is no reason to expect a different result: in every tested sport the mid absorbs whatever staleness carries.

### 3.4 Availability label: NHL (new test, P5-P8)

| Quantity | Value |
|---|---|
| ESPN NHL summaries | 320 games, 45 slate dates, all with an injury block |
| Injury entries | 2,125; 663 dated more than 1 h before tip (602 more than 24 h before, mostly long-term IR); 1,452 dated after tip; median 196 h after tip |
| Unique placed NHL player legs (GOAL/PTS/AST) | 1,559 (1,482 NO, 77 YES) |
| In a covered game | 1,008 |
| With an entry dated before tip - 60 | **0** |
| Voids, all | 22, **all on NO legs**: 11 before Nov 1 (no ask recorded), 11 of 1,131 NO legs since (0.97%); YES 0 of 77 |
| Covered voids | 11 |
| Fetch-time (leaky) label on covered legs | Day-To-Day 29 legs / 1 void; IR 39 / 2; Out 6 / 0; not listed 934 / 8 |

Reading:
- The ESPN NHL injury block is a **current** list stamped at fetch time, not the list as of the game. It cannot serve as a decision-time source. Even used with hindsight it catches 3 of 11 voids and wrongly tags 71 non-void legs.
- Placed NHL players were never on a pre-game list. Bettors (and Kalshi listings) already avoid long-term IR players. What voids are late lineup scratches, and those show up only in projected lineups (DailyFaceoff, morning skate, warm-ups).
- **Expected effect on hit probability: zero.** The effect is on voids, about 1% of NHL NO legs, each costing about ln(1/a) ≈ 0.15 of log multiplier at a typical 0.86 ask. NHL cannot carry *PROT YES props, so protected-star floors are not affected.

### 3.5 Availability label: NFL (P9)

| ESPN status at leg | Side | n | Slates | Hit % | Ask % | Hit - ask | SE (date-clustered) | Voids (unique, all sides) |
|---|---|---|---|---|---|---|---|---|
| Active (listed, then cleared) | NO | 175 | 7 | 72.6 | 81.5 | -8.9 | 7.5 | 0 of 358 |
| Active | YES | 82 | 9 | 50.0 | 79.6 | -29.6 | 23.3 | |
| Not listed | NO | 130 | 6 | 79.2 | 83.2 | -4.0 | 2.6 | 4 of 295 |
| Not listed | YES | 63 | 8 | 61.9 | 78.7 | -16.8 | 16.2 | |
| No snapshot | NO | 197 | 3 | 85.8 | 86.6 | -0.8 | 4.2 | 4 of 468 |
| No snapshot | YES | 103 | 6 | 66.0 | 72.6 | -6.6 | 5.5 | |
| Questionable | NO | 18 | 2 | 77.8 | 85.1 | -7.3 | 9.1 | 0 of 32 |

Snapshot age at the leg: median 9 h, p25 9 h, p75 62 h; 465 of 685 legs under 24.5 h and 5 under 3.5 h.

Reading: the raw "Active YES -29.6" is one or two bad Sundays (a single slate held up to 29 of the 82 legs). Clustered by date, nothing differs from zero. NFL voids are rare (0.6%), and half of them are protected exits, which pay the protected fair price and cannot be forecast. The **NFL analog that would matter is the official inactives list at kickoff - 90 min**, and no feed on disk captures it. The ESPN snapshot is fetched a few times a week and keeps only the 25 newest entries per team (CLA-370).

### 3.6 NBA reference values carried forward (not re-run)

From CLA-300 (Dec 3-25, ESPN tier at tip - 60): Out/Doubtful 15 of 16 player-games voided; Questionable with a note under 24 h old 9 of 20; older Questionable 0 of 14; Probable 0 of 6; not listed 10 of 1,432. Walk-forward void Brier z -3.3. Listed players who play hit at or above the mid. From CLA-398: when a player was scratched after the tip - 60 price, teammates' YES floors hit +7.2 pp vs mid (SE 2.9, 14 team-games). The decision-time version was +2.9 (SE 3.0). That is shadow lead SCR-1, not a selector.

## 4. Per-sport transfer cards

Each card gives the analog, data, expected effect on leg hit probability, and a test plan. "Effect" means the expected change in the true hit rate of a leg that a rule keeps or swaps, against the Kalshi mid.

### NBA (source sport)
- **Analog:** ESPN injury tier at tip - 60 (snapshot under 180 min old); teammate-scratch context.
- **Data:** `data/raw/nba_v2/injuries/*.json`; void truth from `data/raw/grading/espn_nba_<id>.json` `didNotPlay`.
- **Effect:** none on hit probability for legs that settle. The effect is on void probability: Out/Doubtful about 0.94, fresh Questionable about 0.45, unlisted about 0.007. Protected-star floors gain multiplier efficiency when a likely void is swapped for a clean player at the same or higher mid (CLA-300 swap engine: 335 of 336 flagged legs had a replacement, +0.6 pp mid).
- **Test plan:** this is already in shadow. Run the forward test on Dec 28+ slates only after the holdout is released. Promotion gate in section 6.

### NHL
- **Analog:** a player missing from the projected lineup or morning-skate lines at tip - 90 to tip - 60; a goalie not confirmed (this matters for saves legs and tail-total NO boosters).
- **Data:** none usable today. `data/raw/lineups/dailyfaceoff/*.html.gz` is unreadable in this runner and fetched about 6:18 PM PT, after early puck drops. The ESPN summary injury block is post-game (section 3.4). The tracker gives freshness only.
- **Effect:** void only. About 1% of NO player legs (11 of 1,131 since Nov 1). Hit probability effect is zero by construction. Boosters: goalie confirmation changes tail-total probability, but CLA-110 found the backup-goalie effect fading and priced, so expect at most ±0.5 pp on 85c+ NO tail totals.
- **Test plan:** (1) Add a lineup capture at tip - 120 and tip - 75 (morning skate is done by about 11:30 AM local) as a JSON parse of the lineup page, stored with a fetch stamp. Ops ticket, not a research change. (2) Label `NOT_IN_PROJECTED_LINEUP` for each placed player leg. (3) Score void rate and void Brier walk-forward by month. (4) Promote the swap hint only if the gate in section 6 passes. Until then, follow the standing NHL rule: wait for goalie and injury reports (about 2:30 PM PT) before finalising Dabble.

### NFL
- **Analog:** official inactives at kickoff - 90; Friday final practice status (Out/Doubtful/Questionable).
- **Data:** `data/raw/nfl_v4/injuries_current_*.json` (median 9 h stale, 25-entry cap per team); `data/raw/nfl_v4/scoreboard_2026-*` (60 files, kickoff times, which are usable for phase).
- **Effect:** void about 0.6% of unique legs; protected exits (5 of 11 void ticket-legs) are not forecastable. Hit effect is not measurable (SEs 2.6 to 23 pp). **The larger gain is phase coverage**: NFL legs have no phase today, so a leg bought after kickoff cannot be blocked.
- **Test plan:** (1) Phase: join each placed NFL leg's order time (UUIDv7 `order_id` decode, CLA-407) to the scoreboard kickoff, and report the share bought after kickoff, with hit - ask. (2) Availability: capture the ESPN team injuries endpoint at kickoff - 85 on game days (this is when inactives post), carry each player's newest status forward (the 25-entry cap means not listed is not cleared), and test void rate. (3) Protected exits stay outside the void model.

### NCAAB
- **Analog:** key-player absence moving the spread and total; the line's own freshness. CLA-209's shadow lead: rungs within 35 min of a price drop or a first listing hit 3.9 pp under mid (SE 1.7).
- **Data:** the tracker (no NCAAB rows after Dec 23); `data/cbb/summaries/*.json` (no injury entries).
- **Effect:** NCAAB legs stay off live tickets by standing order, so the live effect is nil. Research effect: at most about 1 pp on the specific "fresh drop" rungs.
- **Test plan:** keep CLA-209's lead in shadow. Restart tracker coverage first; there is nothing to test without fresh quotes.

### NCAAF
- **Analog:** bowl opt-outs and portal departures, plus line freshness on thin bowl markets.
- **Data:** `data/raw/cfb/summary_snapshots/` (48 bowls, about 50 time-stamped snapshots each, no injury entries); `research/ncaaf_specialist/stale_line_checks.md`. CLA-531 found opt-outs priced.
- **Effect:** nil on hit probability (priced). The real gap is recording: 472 of 534 ticket-legs have no ask and none has a phase, so NCAAF legs cannot be graded against price in post-mortems.
- **Test plan:** (1) Make the placer write the leg ask and order time on every NCAAF leg (the fill rows already carry it for other sports; check why NCAAF ones do not). (2) Phase from snapshot `header.competitions[0].date`. (3) No availability model until there is a data field to read.

### MLB
- **Analog:** confirmed lineup card (posted about 3-4 h before first pitch); probable-pitcher scratch; weather postponement.
- **Data:** `research/freebuff_runs/fbq530_work/raw/sched_2023..2025.json` (probables, no fetch stamps, no lineups). There are no live 2026-27 legs until spring.
- **Effect:** batter props on a player not in the lineup void. A pitcher scratch voids K and outs legs or moves them to an opener, which is a truncation risk for floors. Expected void rate is higher than NBA for batters (rest days are frequent and posted late), so this is the sport where the availability source matters most.
- **Test plan (April 2027):** capture the Stats API lineup per game at T - 240, T - 120 and T - 60 with stamps. Label each batter-leg `IN_LINEUP` / `NOT_YET_POSTED` / `NOT_IN_LINEUP`. Score the void rate and test the swap hint walk-forward by month. Treat a scratched probable as must-swap for every K and outs leg.

### Leg-class impact summary

| Leg class | NBA | NHL | NFL | NCAAB | NCAAF | MLB |
|---|---|---|---|---|---|---|
| *PROT star floors (YES) | swap hint on Out/D and fresh Q (void, not accuracy) | n/a (no *PROT) | protected exits not forecastable; inactives capture | excluded live | n/a | lineup card must-check (2027) |
| Right-tail breakouts | none from status | none | none | none | none | none |
| Extreme tail-total / spread boosters | none | goalie confirmation, at most ±0.5 pp | none | excluded live | thin-line freshness (shadow) | weather/probable scratch |
| Dabble 16-leg slip | check tier at finalise | wait for goalie/injury reports, about 2:30 PM PT | check inactives if Sunday | n/a | n/a | lineup card |
| Combo multiplier efficiency | void about 0.10 log per voided leg | about 0.15 per NO void, 1% of NO legs | 0.48 in total (3 priced voids) | 0 | 0 | expected largest |
| Pre-bet / post-mortem audit | phase bound, tier shown | phase bound | **phase missing** | phase bound | **phase and ask missing** | phase from schedule |

## 5. Specification: cross-sport source board (shadow)

### 5.1 Feature definitions

For leg `L` (sport `s`, player `p` or game `g`) at decision time `t` (placement or tip - 60 for history):

| Field | Definition | Thresholds |
|---|---|---|
| `phase` | `pre` if `t < start - 15 min`; `tipping` if within ±15 min of start; `live` if `t > start + 15 min`. Start comes from `phase_source` | binding BLOCK on `live`/`tipping` unless the leg is tagged live |
| `phase_source` | NBA/NHL/NCAAB: tracker `tip_utc`; NFL: `nfl_v4/scoreboard_*` kickoff; NCAAF: summary snapshot `header.competitions[0].date`; MLB: Stats API `gameDate` | `MISSING` if none, which is itself an audit WARN |
| `avail_source` | NBA `espn_nba_inj`; NFL `espn_nfl_inj` (carry forward newest status); NHL `nhl_lineup` (new capture); MLB `mlb_lineup` (new capture); NCAAB/NCAAF `none` | |
| `avail_age_min` | `t - fetched_at` of the newest snapshot of `avail_source` at or before `t` | fresh if NBA ≤ 180, NFL ≤ 360 (≤ 90 once inactives are captured), NHL ≤ 120, MLB ≤ 120 |
| `avail_tier` | NBA: `OUT_D`, `Q_FRESH` (note < 24 h), `Q_OLD`, `PROBABLE`, `NOT_LISTED`; NFL: `OUT_D`, `Q`, `ACTIVE`, `NOT_LISTED`, `INACTIVE` (once captured); NHL: `NOT_IN_LINEUP`, `IN_LINEUP`, `UNCONFIRMED`; MLB: `NOT_IN_LINEUP`, `IN_LINEUP`, `NOT_YET_POSTED` | |
| `void_p` | prior table below, keyed by sport and tier | |
| `fetch_state` | `OK` (fresh, parsed), `STALE` (older than window), `MISSING` (no snapshot), `UNREACHABLE` (fetch failed or returned a placeholder, as in the discovery file's Reddit case) | |
| `chg_age_min`, `look_age_min`, `width`, `model_age_h` | as in CLA-209/272 | telemetry only, never a shift |

Void prior table (from December data; replace with walk-forward estimates as data accrue):

| Sport | Tier | `void_p` | Basis |
|---|---|---|---|
| NBA | OUT_D (fresh) | 0.94 | 15/16 |
| NBA | Q_FRESH | 0.45 | 9/20 |
| NBA | Q_OLD / PROBABLE | 0.03 | 0/14, 0/6 (Laplace) |
| NBA | NOT_LISTED | 0.007 | 10/1,432 |
| NHL | any (no lineup source) | 0.010 | 11/1,131 NO legs since Nov 1 |
| NFL | any | 0.006 | 9/1,468 unique |
| NCAAB, NCAAF | game lines | 0.000 | 0/1,060 |
| MLB | unknown | 0.03 placeholder | no data; set from April capture |

### 5.2 Rules (shadow, no probability shifts)

```
SSX-1  phase in {live, tipping} and leg not tagged live      -> audit BLOCK (binding; already the rule for NBA/NHL/NCAAB)
SSX-2  phase_source == MISSING                               -> audit WARN "phase unknown"; record in post-mortem
SSX-3  void_p >= 0.40 and avail fetch_state == OK            -> builder hint SWAP_PLAYER (same stat, same side, mid no lower than 0.5c below, not at exposure cap)
SSX-4  sport in {NHL, MLB} and avail fetch_state != OK       -> Dabble/ticket finalise WAIT until source is OK or start - 30 min
SSX-5  width, change age, model age                          -> telemetry only (never shift p, never veto)
SSX-6  swap target's safer rung at its exposure cap          -> switch to a different player; never drop to a tighter rung on the same player
```

These rules never change a leg's probability. `p_leg` stays `min(model, mid)` and the mid is the leg probability (standing finding). *PROT stays mandatory on every YES player prop. A SWAP_PLAYER replacement must itself be a `*PROT` YES leg designated protected, at 96c+ (CLA-276/296).

### 5.3 Prototype (Python, not executed in this runner)

```python
"""cla553 cross-sport source board: shadow only. No orders, no RFQs, no DB access."""
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
import json

FRESH_MIN = {"nba": 180, "nfl": 360, "nhl": 120, "mlb": 120}
VOID_P = {
    ("nba", "OUT_D"): 0.94, ("nba", "Q_FRESH"): 0.45, ("nba", "Q_OLD"): 0.03,
    ("nba", "PROBABLE"): 0.03, ("nba", "NOT_LISTED"): 0.007,
    ("nhl", None): 0.010, ("nfl", None): 0.006, ("ncaab", None): 0.0,
    ("ncaaf", None): 0.0, ("mlb", None): 0.03,
}

@dataclass
class Leg:
    leg: str; sport: str; side: str; cls: str; player_key: str | None
    start_utc: datetime | None; decision_utc: datetime; live_tag: bool = False

@dataclass
class AvailSnap:
    fetched_utc: datetime; tier: str | None; ok: bool

def phase(leg: Leg) -> str:
    if leg.start_utc is None:
        return "unknown"
    d = (leg.decision_utc - leg.start_utc).total_seconds() / 60
    return "pre" if d < -15 else ("tipping" if d <= 15 else "live")

def fetch_state(sport: str, snap: AvailSnap | None, t: datetime) -> str:
    if sport in ("ncaab", "ncaaf"):
        return "NA"
    if snap is None:
        return "MISSING"
    if not snap.ok:
        return "UNREACHABLE"
    age = (t - snap.fetched_utc).total_seconds() / 60
    return "OK" if age <= FRESH_MIN.get(sport, 180) else "STALE"

def void_p(sport: str, tier: str | None) -> float:
    return VOID_P.get((sport, tier), VOID_P.get((sport, None), 0.007))

def board_row(leg: Leg, snap: AvailSnap | None) -> dict:
    ph = phase(leg)
    fs = fetch_state(leg.sport, snap, leg.decision_utc)
    tier = snap.tier if (snap and fs == "OK") else None
    vp = void_p(leg.sport, tier)
    actions = []
    if ph in ("live", "tipping") and not leg.live_tag:
        actions.append("BLOCK_PHASE")
    if ph == "unknown":
        actions.append("WARN_PHASE_UNKNOWN")
    if vp >= 0.40 and fs == "OK":
        actions.append("SWAP_PLAYER")
    if leg.sport in ("nhl", "mlb") and fs != "OK" and ph == "pre":
        actions.append("WAIT_SOURCE")
    return {
        "schema": "cla553.source_status_xs.v1",
        "asof_utc": leg.decision_utc.isoformat(), "leg": leg.leg, "sport": leg.sport,
        "side": leg.side, "cls": leg.cls, "player_key": leg.player_key,
        "phase": ph, "avail_tier": tier, "avail_fetch_state": fs,
        "avail_age_min": None if snap is None else round((leg.decision_utc - snap.fetched_utc).total_seconds() / 60, 1),
        "void_p": vp, "actions": actions or ["none"], "p_shift": 0.0,
    }

if __name__ == "__main__":
    now = datetime(2026, 12, 28, 18, 0, tzinfo=timezone.utc)
    demo = Leg("KXNFL...-X", "nfl", "yes", "prot_floor", "TLAWRENCE", None, now)
    print(json.dumps(board_row(demo, None)))  # -> WARN_PHASE_UNKNOWN, fetch MISSING
```

### 5.4 Shadow-output schema (`cla553.source_status_xs.v1`, one JSON line per leg per decision)

| Field | Type | Notes |
|---|---|---|
| `schema` | string | `cla553.source_status_xs.v1` |
| `asof_utc` | ISO time | decision time (placement, or tip - 60 for history) |
| `slate`, `sport`, `leg`, `ticker`, `side`, `cls`, `prot` | | `prot` true for *PROT legs |
| `player_key` | string or null | team + first initial + surname, suffixes dropped (CLA-300 key) |
| `start_utc`, `phase`, `phase_source` | | `phase_source` in {tracker, nfl_scoreboard, cfb_snapshot, mlb_schedule, missing} |
| `avail_source`, `avail_fetched_utc`, `avail_age_min`, `avail_fetch_state`, `avail_tier` | | |
| `void_p` | number | from the prior table or a walk-forward estimate |
| `chg_age_min`, `look_age_min`, `width`, `model_age_h` | numbers | telemetry |
| `p_ref` | number | mid at decision |
| `p_shift` | number | **always 0.0** in v1 |
| `actions` | array | subset of {BLOCK_PHASE, WARN_PHASE_UNKNOWN, SWAP_PLAYER, WAIT_SOURCE, none} |
| `swap_to` | string or null | replacement leg if SWAP_PLAYER found one under the exposure cap |
| `stake_usd`, `ticket` | | for placed legs; dollars |
| `outcome`, `void` | | filled at grading (post-mortem join) |

## 6. Promotion criteria

1. **Void swap hint (SSX-3) per sport:** walk-forward void Brier improvement with z <= -3.0 at the player-game level, at least 30 test voids, the same sign in each calendar third, and a forward period on unseen slates. Swapped-in legs must hit within 1 pp of their mid (no accuracy loss) and must not raise any player above the wave exposure cap. Only NBA is close (z -3.3 in-sample walk-forward, about 25 voids). NHL and MLB need a lineup source first.
2. **Any accuracy rule built on source status** (shifts, vetoes): forward t >= 3.0 against the mid on single contracts, counted in the multiple-testing ledger (this brief adds 41 looks), with an untouched holdout. Nothing here qualifies, and the family is closed for accuracy in NBA, NCAAB and NHL.
3. **Audit changes (SSX-1, SSX-2):** these are safety checks, not research promotions. They still need Blaine's sign-off before they touch `research/preflight/prebet_audit.py` or the placer. CLA-209 found the audit returns BLOCK and placement goes ahead anyway, so SSX-1 only matters once the audit can bind.
4. Nothing goes into live tickets, Dabble slips or model code until Blaine has seen it and said yes.

## 7. Actions (none executed)

| # | Action | Owner lane | Cost | Expected value |
|---|---|---|---|---|
| A1 | Add football phase: join NFL order times (UUIDv7 decode) to `nfl_v4/scoreboard_*` kickoffs; NCAAF to snapshot `header.competitions[0].date`; report the after-kickoff share and hit - ask | Claude research brief | jq only | closes the 0% phase coverage gap on 2,962 football ticket-legs |
| A2 | Find why 472 of 534 NCAAF and 918 of 2,428 NFL ticket-legs carry no ask in `leg_grades` | Claude research brief | jq only | makes football post-mortems price-gradable |
| A3 | NHL lineup capture at start - 120 and - 75 as stamped JSON (ops ticket for Blaine) | ops, needs approval | small | void hint for about 1% of NHL NO legs; goalie confirmation for boosters |
| A4 | MLB lineup-card capture spec for April 2027 | ops, needs approval | small | expected largest void saving of the six sports |
| A5 | NFL inactives capture at kickoff - 85 on game days | ops, needs approval | small | void hint for about 0.6% of NFL legs |
| A6 | Keep freshness and width as telemetry in every sport; do not queue more staleness-veto briefs | queue hygiene | none | avoids repeat nulls (family closed) |

## 8. Limitations

- The NHL join is name-based (first initial + surname suffix on the ticker token, same date, team in game token). Placed players with unusual tokens may be unmatched; 551 of 1,559 legs fell in games without a matched summary.
- Football tests rest on December placed legs only (20 NFL slates, 5 NCAAF). The tracker never logged football, so no unselected-leg baseline exists there.
- The void table pools December. Before Nov 1, NHL voids have no ask and come from games graded later (CLA-398).
- Walk-forward used one split (Dec 15). CLA-272 ran more folds on NBA with the same null.
- Kalshi's void and protected-exit rules were not checked against the rulebook (no web access in this runner). The proportional-removal reading rests on one combo (CLA-398).
- Dabble void handling was not tested here. CLA-461 found 11.5% of graded Dabble legs `ungraded_nobox`, which is a grading-source problem, not an availability one.

## 9. Files

- Report: `research/claude_architect/reports/cla-553_cross_sport_transfer_source_status.md`
- Programs and extracts: `research/claude_architect/reports/CLA-553_scripts/` (`README.md` with P1-P10, `nhl_inj.jsonl`, `nhl_legs.jsonl`, `nhl_legs_lab.jsonl`)
- Reused: `CLA-461_scripts/tl3.jsonl`, `CLA-272_scripts/shadow_hist_t60.jsonl`, `CLA-370_scripts/nfl_legs_labeled.jsonl`, CLA-300 NBA tier results
