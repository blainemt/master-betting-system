# LLMR overnight improvement pass, 2026-12-28 0130 PT: leg-level failure modes and ranked fixes

Claude Architect, Worker 4. Written December 28, 2026. This is research only. I placed no bets, sent no RFQs, touched no Dabble slip, edited no production code, restarted nothing, opened no SQLite database, and made no commit or push.

**Holdout.** Every number I computed uses games dated **December 26 or earlier**. Results for December 27 come only from reports that were already written (`research/calibration/2026-12-28.md` and CLA-704/705). I computed nothing new on them.

**Inputs read**
- `research/forward_tracker/report_2026-12-{26,28}.md`, plus `log.jsonl` and `results.jsonl`.
- `research/daily_grading_2026-12-2{6,7,8}/*`.
- `research/calibration/2026-12-28.md` and `research/bankroll_scaling/LEDGER.md`.
- `research/dreamer/DREAM_JOURNAL.md` (passes for Dec 27 and Dec 28).
- CLA-699 to CLA-705.
- From `research/freebuff_runs/MASTER_FINDINGS.md`: FBQ-840, FBQ-862, FBQ-AC1228-2R and FBQ-AC1228-5.
- The `leg_grades` rows of `data/real_kalshi_combos.jsonl`. This is a JSONL file, not a database.

**Tooling.** All new numbers come from inline `jq` run on those files. The exact programs are in Appendix A.

---

## 0. Bottom line

1. **The biggest leg-level leak is the price used for the leg, not the choice of player.** On the forward-tracker universe (Dec 2–26, last pre-tip snapshot, ask ≥ 80c):
   - The **mid is calibrated in all 12 cells of ask band × quote width** (|t| < 2 in every cell, game-clustered).
   - The **ask** falls short in a way that grows with quote width. The worst cell is **ask 95c+ with width ≥ 5c: 89.6% hit against a 97.8c ask, −8.2 pp (game-clustered t −5.44, 1,132 legs, 418 games)**. Against the mid it is +0.6 pp.
   - The forward tracker's only "REAL" negative segment (95c+, −2.5 pp) is this width effect.
2. **Placed `*PROT` YES legs priced below 96c are where tickets bleed.** These are distinct placed legs from Nov 1 to Dec 26:

   | `*PROT` YES ask | Hit vs ask | Game-clustered t | Games | Ticket-leg kills |
   |---|---:|---:|---:|---:|
   | 90–96c | **−4.9 pp** | −2.09 | 42 | 263 |
   | under 90c | **−8.1 pp** | −2.30 | 42 | 355 |
   | 96c+ | 91 of 91 hit | — | — | 0 |

   Standard (non-PROT) YES props in the same bands are within ±1 pp of the ask. Two caveats:
   - Zero misses in 91 legs is **not** evidence of an edge. Under calibration the chance of no misses is about 0.10, and the legs come from only 31 games.
   - CLA-705 found that **1,545 of 2,682 ticket-legs (58%) on the Dec 27–28 tickets were `*PROT` YES under 96c.** The known fix has not been adopted.
3. **The other failure modes on the Dec 21–27 slates, ranked by damage:**
   - **NFL YES volume legs in low-scoring scripts.** Receiving yards YES ran −16.5 pp over 30 days (n 66, from the grading report). `*PROT` receiving yards YES ran −24.6 pp (n 32, Dec ≤ 26). The median miss was 8 yards.
   - **One leg copied onto many tickets.** On Dec 14–26, 36 missed legs caused 23% of all ticket-leg kills. Brandon Ingram 2+ assists sat on 16 tickets.
   - **In-game legs stamped as pregame** (CLA-704). Their start times run about 3 hours late, and they run about −5 pp.
   - **Breaches of the existing rules:** placements over a Pre-Flight BLOCK, `model_p` below 0.80, and player NO ceilings.
4. **Nine proposals follow (§3), ranked by expected gain in ticket-leg hit rate minus price at a fixed ticket multiplier.** Raw hit rate is the wrong KPI here, because moving to pricier legs raises it for free.
   - **The top two (P1 and P2) are one rule:** price every leg at a tight mid, veto wide quotes, and take `*PROT` YES only at 96c+ with a tight quote. Expected gain is **+2 to +4 pp** per ticket-leg on recent ticket mixes.
   - Nothing here is promotable yet. Each item needs a sealed forward test with t ≥ 3.0 and Blaine's yes.

---

## 1. Failure modes on recent settled slates

### 1.1 Dec 27 slate (described from the written grading report only)

The slate went 2 won and 27 lost, for +$432.48 on $90.84 staked. **Both wins were cash-outs** of `D27_NBA_YES90_100X` and `_250X`. P&L is a two-ticket outcome and says nothing about leg quality. There were 45 distinct missed legs. Below, a **near miss** missed by the smallest possible unit. A **structural miss** missed by a wide margin, so the opposite side cleared easily.

| Missed leg | Side, ask | Final | Margin | Tickets killed | Kind |
|---|---|---|---|---:|---|
| Parker Washington 25+ rec yds | YES 0.91, `model_p` 0.908 | 4 yds | −21 | **14** | Structural. The NO side won by 21. |
| Houston ML | YES 0.91, no model | lost 102–119 | −17 | 9 | Structural |
| Fernando Mendoza 1+ pass TD | YES 0.90, no model | 0 TD | −1 TD | 9 | Script (game ended 10–16) |
| Charlotte −4.5 | NO 0.86 | CHA by 6 | −1.5 pts | 7 | Near miss |
| Trey Murphy III 1+ 3PM | YES 0.92 | 0 of 4 | −1 | 7 | Zero outcome |
| Boston −2.5 goals | NO 0.89 | BOS 4–1 | −0.5 | 6 | Near miss |
| KC −9.5 | NO 0.85 | KC by 11 | −1.5 | 6 | Near miss |
| San Antonio −20.5 | NO 0.91 | SA by 36 | −15.5 | 4 | Structural. The YES side won easily. |
| Mikal Bridges / Darius Acuff Jr. 2+ reb | YES 0.85–0.88 | 0 reb in 36 min | −2 | 4 / 5 | Zero outcome, role |
| Christian McCaffrey 30+ rush yds | YES 0.88 | 20 | −10 | 4 | Structural, script (game ended 9–20) |
| Nikola Jokic 8+ reb | YES 0.86, `model_p` **0.619** | 7 | −1 | 1 | Near miss on a leg that breached the 0.80 floor |
| Tyrese Maxey NO 5+ 3PM | NO 0.91 | 7 | −2 | 2 | Moderate |
| Trae Young NO 5+ 3PM | NO 0.92 | 5 | 0, exactly at the line | 2 | Near miss |

**Pattern.** Near misses were spread across game lines and NO legs, which is variance. Structural misses clustered in two places:
- **NFL YES volume legs in two low-scoring games** (TEN@LV 10–16 and SF@KC 9–20). The opposite NO sides cleared by 10 to 21 yards.
- **Unmodeled moneyline and spread legs.**

**A correction to the brief's framing.** A line that *barely hit* means its opposite side *barely missed*, not that it "easily hit". The useful inverse signal is the reverse case. A leg that **missed by a lot** means the opposite side cleared easily. That points to a modelling or script failure, not variance. I report both directions below.

### 1.2 Dec 20–26: the legs that killed the most tickets (computed)

| Date | Leg | Side, ask (`model_p`) | Final | Tickets killed |
|---|---|---|---|---:|
| Dec 26 | Ingram 2+ ast (`*PROT`), MEM@LAC | YES 0.84 (0.848) | 0 | **16** |
| Dec 26 | Cooper Boozer 2+ ast (`*PROT`) | YES 0.83 (0.901) | 1 | 13 |
| Dec 26 | Ingram 2+ reb (`*PROT`) | YES 0.95 (0.918) | 1 | 13 |
| Dec 26 | Stefon Diggs 2+ rec (`*PROT`), WAS@MIN | YES 0.90 (0.896) | 1 | 12 |
| Dec 26 | Claxton NO 10+ reb (CHI) | NO 0.85 (0.892) | 13 | 11 |
| Dec 26 | Bailey NO 8+, Miller NO 8+, Carter NO 12+ reb | NO 0.85–0.87 | 9, 10, 12 | 10 each |
| Dec 25 | G. Antetokounmpo 8+ reb (`*PROT`) | YES 0.90 (0.94) | 7 | 10 |
| Dec 26 | A. Thompson 4+ reb (`*PROT`) | YES 0.95 (0.934) | 3 | 9 |
| Dec 21 | Ingram 2+ ast (`*PROT`) | YES 0.91 | 0 | 8 |
| Dec 26 | Daniels NO 12+ reb | NO 0.86 | 14 | 8 |

What these show:
- **Same player, same low line, same zero outcome twice in six days.** Ingram 2+ ast went 0 on both Dec 21 and Dec 26.
- **One game carried four of the top killers.** MEM@LAC had Ingram ast, Ingram reb, Boozer ast and Miller reb NO.
- **The rebound NO ceilings on bigs were mostly near misses.** Carter finished exactly at 12 and Bailey went 9 at an 8+ line. Over all placed legs the class runs +0.8 pp *above* its ask (§1.3). These ceilings are banned by the standing order. The data does not show them losing on hit rate; the ban is Blaine's rule and stays.
- **A discrepancy to flag.** FBQ-AC1228-2R §6 says there is "no qualifying Claxton 10+ REB NO leg in settled data". The placed record `KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10` (NO, final 13) contradicts that. That study's named-case check searched the wrong panel, so its named-case section should not be trusted.

### 1.3 Distinct placed legs by family (Nov 1–Dec 26; hit minus mean placed ask)

Only legs with an ask are counted. Kills count ticket-leg occurrences of missed legs.

| Family | Side | Legs | Hit − ask | Kills / occurrences |
|---|---|---:|---:|---:|
| NBA PTS `*PROT` | YES | 152 | **−10.5 pp** | of 820 |
| NBA PTS standard | YES | 239 | −0.1 | of 470 |
| NBA AST `*PROT` | YES | 128 | **−5.8** | of 899 |
| NBA AST standard | YES | 262 | +1.6 | of 489 |
| NBA REB `*PROT` | YES | 256 | −2.2 | of 1,762 |
| NBA REB standard | YES | 571 | +0.4 | of 1,176 |
| NFL REC YDS `*PROT` | YES | 32 | **−24.6** | of 315 |
| NFL REC `*PROT` | YES | 26 | −7.6 | of 256 |
| NBA PRA standard | YES | 31 | −17.5 | of 86 |
| NHL SPREAD | NO | 72 | −6.9 | of 194 |
| NHL AST | NO | 69 | −7.2 | of 434 |
| NFL TD | NO | 155 | −5.7 | of 188 |
| NFL RSH YDS | NO | 72 | −8.0 | of 117 |
| NBA PTS, REB, 3PT (NO ceilings) | NO | 500–550 | +0.6 to +0.8 | — |
| NCAAB total | YES / NO | 243 / 94 | −7.2 / −5.0 | Already excluded |

**The PROT contrast is the finding.** For the same stat and the same line, standard YES legs are calibrated to their ask and `*PROT` YES legs are not. The same contrast shows up on low lines:
- 2+ ast: `*PROT` −10.8 pp (n 82) against standard −0.7 (n 186).
- Low points lines: `*PROT` −9.2 (n 107) against standard −2.0 (n 166).

CLA-303 found that the `*PROT` mid equals the standard mid. So the most likely cause is a `*PROT` ask that sits well above a mid nobody looks at. Placed rows carry no bid (CLA-699), so I cannot prove that on placed rows. P1 tests it.

### 1.4 Near misses and structural misses on lines ≥ 5 (Nov 1–Dec 26)

The margin is scaled by a rough standard deviation: 1.15·√line for NBA, and max(0.45·line, 8) for NFL yards.

| Family, side | Misses | Near (within 0.5 SD) | Structural (1.5 SD or more) | Hits that barely cleared (within 0.5 SD) |
|---|---:|---:|---:|---:|
| NBA PTS NO | 68 | 35 (51%) | 1 | 52 of 539 (10%) |
| NBA PTS YES | 88 | 26 | 12 (14%) | 26 of 250 (10%) |
| NBA REB NO | 52 | 35 (67%) | 0 | 67 of 443 (15%) |
| NBA PRA YES | 35 | 13 | 8 (23%) | 7 of 28 |
| NFL REC YDS YES | 18 | 5 | 3 (17%) | 7 of 40 (18%) |

How to read this:
- **NO-ceiling misses are mostly near misses (variance).** The opposite YES side only barely won.
- **YES-floor misses carry the structural tail:** minutes, role and script. Here the opposite NO side won comfortably.
- **Low lines (0.5 to 2.5) make this measure useless.** A 2+ assist leg can only miss by 1 or 2, so near misses there are by construction. For those legs the real failure is the mass at zero (P4).

### 1.5 Concentration (Dec 14–26)

- Data: 3,992 distinct legs, of which 582 missed, causing 1,176 ticket-leg kills.
- **36 missed legs that each sat on 5 or more tickets caused 273 kills (23%).**
- Heavily reused legs hit 85.9%, against 85.4% for the rest. Reuse does not pick better legs; it only links tickets together.

---

## 2. False positives and claims I would not trust

1. **The `*PROT` 96c+ "100% hit" result (91 of 91).** The expected number of misses is 2.3, and P(no misses) is about 0.10 across 31 games. Treat the band as calibrated, not as an edge. The 96c rule is only safe together with a width gate. On the forward universe, wide 95c+ quotes run −8.2 pp.
2. **The dream journal's "kalshi/PROT n=733 hit 0.823 vs 0.881".** It comes from `legs_all.jsonl`, which counts cash-outs as wins (memory: loss-autopsy ledger traps) and counts ticket-legs rather than distinct legs. On distinct legs, game-clustered, the shortfall is real but **t is only −2.1 to −2.3, not significant at the promotion bar.**
3. **The Dec 27 claim "legs with `model_p` < 0.80 hit 78.8% vs 87.7%".** It is one day with n = 33, and the grading report's own 7-day and 30-day figures are at the ask. Treat it as a compliance issue, not a calibration edge.
4. **The positive cells in §1.3** (NFL spread YES +14, NFL game YES +23.9, NBA game YES +12.7). Each has 7 to 33 legs with asks, low prices and mixed ticket types. With about 50 cells tested, these are best-of-N noise.
5. **NHL spread NO −6.9 and NHL assists NO −7.2.** Each has about 70 legs and survives no correction. They are a watchlist only (P9).
6. **A flawed query of my own.** My first 95c+ width query took the *last snapshot at which the ask was ≥ 95c*. That conditions on the ask and inflates the wide cell (n 6,364, −10.3 pp). I replaced it with the true last pre-tip snapshot, which gives n 1,132 and −8.2 pp. Only the corrected figure is used.
7. **Dec 27 P&L (+$432)** comes from two cash-outs. Holding them would have paid $1,527, while 27 tickets lost. It is not evidence for any rule.
8. **FBQ-840's result is consistent with §1, not in conflict.** It found that across all quoted legs the loss is uniform vig plus fee. §1.3 concerns *placed* legs, where `*PROT` and wide quotes are over-represented.

**Looks in this pass, for the multiple-testing ledger:** about 130. That covers 50 family × side cells, 10 `*PROT` × band cells, 16 low-line cells, 12 clustered cells by half, 24 near-miss cells, 1 concentration look, 19 forward width cells, and the 3 biased cells that were discarded. Nothing here is a confirmatory test.

---

## 3. Proposals, ranked by expected gain in ticket-leg hit rate minus price

Shared protocol for every proposal:
- Pre-register the rule hash in `hypothesis_families.jsonl` and log every variant in the multiple-testing ledger.
- Paper-test on **single contracts** first, at the logged ask with the exact taker fee.
- Use game-clustered inference with Holm correction across this list of 9.
- Reuse the forward-test window starting Dec 29 only after Blaine opens the Dec 27+ seal. Keep one untouched holdout week.
- Promotion requires **forward t ≥ 3.0** and Blaine's yes.

| Rank | Proposal | Ticket-legs affected | Per-leg effect | Expected gain (pp of ticket-leg hit − price) | Confidence |
|---:|---|---:|---:|---:|---|
| 1 | P1 `*PROT` YES quote gate | about 58% (Dec 27–28) | −4.9 to −8.1 | **+2.0 to +4.0** | Moderate-high |
| 2 | P2 Universal width gate, mid as leg probability | about 10% of eligible legs | −5 to −8 | +0.5 to +1.0 | High (mid), moderate (placed share) |
| 3 | P3 NFL YES volume-leg script gate | about 10% (7-day NFL share) | −6 to −16 | +0.6 to +1.2 | Moderate |
| 4 | P4 Zero-mass veto for low-line role legs | about 15% | 0 to −3 | +0 to +0.4 | Low (prior box twins null) |
| 5 | P5 `START_VERIFIED` in-play gate | about 2–4% | −5.2 | +0.1 to +0.2 | Moderate-high |
| 6 | P6 Compliance replay (BLOCK, floor, NO ceilings) | 5–10% | 0 to −2 | +0 to +0.3 | Moderate |
| 7 | P7 min(model, mid) disagreement veto | about 5% | unknown | +0 to +0.3 | Low |
| 8 | P8 Per-leg exposure cap | 23% of kills | 0 on hit rate | 0 (lowers variance) | High for variance |
| 9 | P9 NHL spread NO / assists NO watchlist | about 3% | −7 | probably 0 | Low (likely false positive) |

### P1. `*PROT` YES quote gate (Devon builds, Maya audits)

**Rule.**
- Take a `*PROT` YES leg only if its ask is at least 96c **and** its ask minus bid is at most 4c.
- Otherwise score it at p = min(`*PROT` mid, standard mid of the same market) and require p ≥ the floor Blaine set.
- Never score at the ask.

**Data.**
- Placed legs: the `leg_grades` rows in `data/real_kalshi_combos.jsonl`.
- `*PROT` bid and ask at placement time: `research/model_continuous/quote_time_log/` (565 snapshot files), joined on `market_ticker` and the placement timestamp from `data/real_bets/*.json`.
- Standard twin mid: the same log, with the `PROT` removed from the series name.

**Tests.**
- **(a) Backtest on Dec ≤ 26.** Repeat §1.3 with bid and mid recovered. The gap between `*PROT` and standard should disappear against the mid: |hit − mid| < 1.5 pp with |t| < 2.
- **(b) Forward paper test.** Buy single `*PROT` YES contracts at 85–96c in two arms, wide (5c or more) and tight (4c or less). Run until at least 300 legs across at least 60 games.

**Pass.**
- The blocked arm (under 96c, or wider than 4c) shows hit − ask ≤ −3 pp with game-clustered **t ≤ −3.0**.
- The kept arm shows |hit − mid| < 2 pp.

**Fail.** The blocked arm has |t| < 2, or the kept arm also falls 3 pp or more below its ask.

**Cost.** Applying the rule shrinks the eligible `*PROT` supply. Report the multiplier each rung can reach after the gate (CLA-705: the ladder reached about 10× with a game cap).

### P2. Universal width gate; the mid is the leg probability (all non-PROT legs, including unmodeled game lines and NO legs)

**Rule.**
- Veto any leg whose quote is 5c or wider at build time.
- At 95c+, require 2c or less.
- Leg probability = mid.

**Evidence (Dec 2–26, forward-tracker universe, last pre-tip snapshot).** The mid is calibrated in all 12 ask × width cells. Against the ask, wide quotes fall short in every band:

| Ask band, wide quotes | Hit − ask |
|---|---:|
| 80–85c | −5.1 pp |
| 85–90c | −5.1 pp |
| 90–95c | −2.8 pp |
| 95c+ | −8.2 pp (t −5.44) |

Tight quotes (2c or less) are −0.3 to −0.8 pp against the ask.

The effect holds in both halves of the period:

| Period | Wide (5c+) vs ask | t | Wide vs mid |
|---|---:|---:|---:|
| H1 (to Dec 13) | −7.2 pp | −3.5 | +1.6 |
| H2 (Dec 14–26) | −5.0 pp | −2.6 | +0.8 |

This matches CLA-125 (filter quotes under 5c) and CLA-701 (96c+ asks wider than 4c run −12 pp).

**Data.** `research/forward_tracker/log.jsonl` with `results.jsonl` (NBA, NHL and NCAAB; NCAAB for scope only). For NFL and NCAAF game lines, use `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet`.

**Test.** Run the same table on the sealed Dec 27+ forward window once it opens, using only six-sport, non-NCAAB, ask ≥ 80c legs.

**Pass.** The wide-quote cell at 95c+ (or wide quotes pooled over all bands) reaches **t ≤ −3.0** against the ask, and the mid stays calibrated (|t| < 2).

**Fail.** The wide-quote shortfall against the ask falls below 2 pp.

### P3. NFL YES volume-leg script gate (receiving yards, receptions, pass TD, rushing yards; `*PROT` or standard)

**Rule.** Veto a YES floor unless all three hold:
1. The player's team implied total from the book consensus close is at least 22.5.
2. The game total is at least 41.5.
3. The team is not seed-locked. For Weeks 17–18 this uses FBQ-AC1228-5's lock states: locked starters lose 35.9 pp of snap share, and their played rate is 0.59 against 0.90.

**Evidence.**
- 30-day receiving yards YES: −16.5 pp, n 66 (grading report).
- `*PROT` receiving yards YES: −24.6 pp, n 32.
- The median receiving-yards miss is −8 yards, and 17% of misses are structural.
- Dec 27: both low-total games (10–16 and 9–20) killed 14, 9, 6 and 5 tickets.

**Data.**
- `research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet` and `sharp_event_odds.parquet` for implied totals.
- NFL legs from `real_ticket_legs_export.csv` and `data/real_kalshi_combos.jsonl`.
- Historical consensus prop closes from 2023 to 2025, from FBQ-AC1228-5's inputs, for a larger offline sample.
- Note that `quote_time_log` has **0 NFL prop rows**, so a Kalshi-ask paper test can only use placed legs and forward logging. Specify a forward logger for KXNFL prop ladders as part of this item.

**Test.**
- (a) Historical 2023–2025 at consensus closes: hit − devigged close for YES floors with team total ≤ 21.5 against ≥ 22.5.
- (b) Forward paper test on single Kalshi contracts, Weeks 17–18 plus the playoffs.

**Pass.** The low-total arm reaches t ≤ −3.0 against price on (a), and the forward test points the same way at |t| ≥ 2.

**Caveat.** About 30 NFL games remain this season, so **forward t ≥ 3 is probably out of reach.** Blaine would have to decide whether a mechanism-backed veto may run as a risk control without meeting the promotion bar.

### P4. Zero-mass veto for low-line role legs (2+ ast, 2+ reb, 1+ 3PM)

**Rule.**
- Estimate the empirical P(X ≥ k) from the player's last 15 games, shrunk toward the mid with weight n/(n+15).
- Veto the leg when the shrunk value is at least 5 pp below the mid, or when the player had X = 0 in 2 or more of their last 10 games.
- Example: Ingram had 0 assists on both Dec 21 and Dec 26.

**Data.** `research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet` (box scores from Oct 20 to Dec 26) and the placed legs. For mids, use the forward-tracker log.

**Test.** Walk forward by date, expanding window, Dec 3–26 for the backtest.

**Pass.** The vetoed legs show hit − mid ≤ −4 pp with t ≤ −3.0, and the kept legs are calibrated.

**Prior.** Low. Memory records repeated nulls for box-score twins against the mid (CLA-102: the ask beats the box model). In §1.3, standard low-line legs are calibrated, so most of the low-line damage is the `*PROT` effect that P1 covers. Run P4 only on top of P1.

### P5. `START_VERIFIED` in-play gate (spec in CLA-704)

**Rule.** Fail closed when a leg has no Odds API commence time for its game in the current build or an earlier one. CLA-704 found 122 pregame-stamped rows (70 legs) that were already 19–172 minutes into play.

**Test.** Shadow the gate on every pool build in `data/prewarm_pool/` and record the legs it blocks. Grade them after the seal opens.

**Pass.** Blocked legs show hit − ask ≤ −3 pp at t ≤ −3.0 over at least 150 legs. This is also a correctness fix, so it can be justified without an edge.

### P6. Compliance replay (honor Pre-Flight BLOCK, `model_p` ≥ 0.80, no player NO ceilings, no NCAAB)

**Test.**
- Run the CLA-705 v3 gate (`CLA-705_scripts/stage_v3_gate.jq`) on every placed ticket from Dec 14 to 26.
- Compute hit − mid separately for legs the gate would block and legs it keeps.

**Pass.** This is for reporting, not promotion. Expect the NO-ceiling class to be hit-neutral (§1.3: +0.6 to +0.8). The rule stays because Blaine ordered it.

**Fail signal.** Kept legs fall 2 pp or more below the mid. That would mean the gate is not where the leak is.

### P7. Disagreement veto: score legs at min(`model_p`, mid)

**Rule.** Veto when `model_p` is more than 8 pp below the mid. Example: Jokic 8+ reb had `model_p` 0.619 against an 0.86 ask.

**Data.** The forward-tracker log already has a `gap8` flag. Gap-8 legs hit 65.2%, against a 66.1% ask and an 82.0% model, which is −0.9 pp against the ask. So the market wins those disagreements and the model is the miscalibrated side. The veto only helps if the model's *downside* disagreements predict misses.

**Test.** Split `gap8` by sign: model below mid against model above mid.

**Pass.** Model-below legs show hit − mid ≤ −3 pp at t ≤ −3.0.

**Prior.** Low. CLA-184 found that min(model, mid) holds, but CLA-691 found the mid-vs-model veto wrong for NCAAB.

### P8. Per-leg exposure cap (variance, not hit rate)

**Rule.** A leg may appear on at most 4 tickets per wave and at most 6 per slate. A ticket may carry at most 3 legs from one game, using CLA-293's exact-ID duplicate check.

**Test.** Replay Dec 14–26 with a greedy re-allocation that swaps in the next-best leg by mid at the same price band.

**Pass.**
- The SD of daily ticket P&L drops by 20% or more.
- The expected hit − mid of replacement legs is within one SE of the legs they replace.
- The probability of a day where every ticket loses drops.

No t ≥ 3 is required, because this is risk policy. It still needs Blaine's yes.

### P9. Watchlist: NHL spread NO and NHL assists NO

Log these forward only. **Expected to fail Holm.** Act only if the forward cluster t reaches 3.0 or more on at least 60 games.

---

## 4. Heavy jobs (specified, not run)

| Job | Lane | Inputs | Output |
|---|---|---|---|
| J1: P1(a) `*PROT` bid recovery join | Agent37, 4 GB, one job | `quote_time_log/*.parquet`, `data/real_bets/*.json` (decision-time fields only), `leg_grades` export | `prot_mid_recovery_le1226.parquet`, with §1.3 redone against the mid |
| J2: P3(a) NFL script gate on historical closes | Agent37, 8 jobs by season and market | FBQ-AC1228-5 consensus prop panel, `nfl_games.parquet` | Cluster-t table by team-total bucket |
| J3: P4 zero-mass walk-forward | Freebuff | `nba_box_player_games.parquet`, forward-tracker log | Veto-arm calibration by date |
| J4: P8 exposure replay | Claude worker (light) | `leg_grades` Dec 14–26 | Daily P&L SD with and without the cap |

None of these opens a protected database or reads results for Dec 27 or later.

---

## Appendix A. Exact programs (`jq`, run from `/workspace/master-betting`)

**A1. Distinct placed legs by family (§1.3).** The filter keeps rows where `row_type == "leg_grades"` and `outcome` is hit or miss. It takes the date token from the second segment of the ticker (`26NOV…` or `26DEC01` to `26DEC26`), dedupes on (market, side), averages the non-null `side_ask` values, and groups by (series without `PROT`, side, protected flag).

**A2. `*PROT` against standard YES by ask band (§0 and §1.3).** Same filter, YES sides only, NBA/NFL/NHL series. Game-clustered t = mean of game-level mean residuals ÷ (SD ÷ √G), split by date at or before Dec 13 versus Dec 14–26.

**A3. Near-miss and structural-miss shares (§1.4).** The line comes from the last ticker segment and the final from `expiration_value`. For YES legs, z = (final − (line − 0.5)) ÷ SD. For NO legs, z = ((line − 0.5) − final) ÷ SD.

**A4. Top kills (§1.2).** For Dec 20–26 missed legs, count unique `ticker` per (market, side).

**A5. Forward width table (§0 and P2).** Reduce over `results.jsonl` and `log.jsonl` together:
- `res[ticker]` = result.
- For each leg, keep the **last** row whose logged time is before tip and whose tip date is Dec 26 or earlier.
- y = (result == side); mid = (ask + bid) ÷ 2; width = ask − bid.
- Group by ask band × width bucket, and report game-clustered t for both y − ask and y − mid.

The verbatim programs for A2 and A5 are in `research/claude_architect/reports/LLMR-overnight-20261228-0130_scripts/README.md`. No temporary files were written.
