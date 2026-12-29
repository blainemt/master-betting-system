# CLA-439 — Failure-Mode and Post-Mortem Review: Bench depth and continuity

Claude Architect Worker 8, December 27, 2026, about 22:16–22:35 PT. Catalog rows: NBA use of **NCAAB-02** (bench depth and continuity) and **NCAAB-03** (bench-minutes stability), `research/discovery/niche_micro_stats_catalog.md:87-88`. This is the fifth brief on this row, after CLA-160 (walk-forward), CLA-161 (minutes stability), CLA-250 (shadow prototype) and CLA-346 (leg rules).

Research only. I placed no bets, sent no RFQs, changed no production file, restarted nothing and committed nothing. I opened no SQLite database, `-wal` or `-shm` file. Every input is a JSON or JSONL extract already in `research/claude_architect/reports/`. No result from a game on or after December 27, 2026 was read: the placed-ticket table ends on December 26, and the CLA-250 Dec 27 target rows carry no outcomes. `python3` was refused in this session, so every number below comes from inline `jq` programs. The Python in section 12 is a port that **has never been executed**.

---

## 0. Bottom line

1. **No bench-depth or continuity rule would have won a ticket that a rule we already have would not also have won.** Across 277 placed Kalshi tickets (Dec 3–26; 4 settled clean; median 35 legs and 6 misses), the ten bench rules each touch 34 to 116 tickets and rescue 0 or 1. The only NBA rescue (ticket `S2026YFZBUZA`, $1.50, D25A_50) lost on one leg: an OKC `*PROT` points floor at 80c. The existing *PROT YES ≥ 96c rule already blocks that leg. The only NCAAB rescue (`S2026DBE5MR5`, $1.04, Dec 4) is in NCAAB, which is retired from live tickets.
2. **The one cell that keeps showing up is real money on paper, but it is neither independent nor stable.** Placed NBA YES prop floors at 90c+ on teams with an as-of competitive bench share ≥ 0.38 ("deep bench") hit 86.5% against a 92.8c ask (−6.4 pp, 251 unique legs, z −2.2 date-clustered, −2.25 team-clustered). The star subset (last-10 minutes ≥ 30, points or rebounds; CLA-250's `DEEP_BENCH_STAR_FLOOR`) hit 82.0% against 92.7c (−10.7 pp, 61 legs). It survives dropping any one team (−5.2 to −7.3 pp). Four things count against it:
   - It is **not monotone**. Mid-bench teams beat their ask (+1.3 pp) and thin-bench teams fall short of it (−3.9 pp).
   - It is **not independent**. CLA-160 found it on the same tracker panel that these placed legs were drawn from.
   - It **failed the one clean forward day**. On Dec 26, deep-bench legs ran −3.1 pp and mid-bench −4.6.
   - Its **walk-forward Brier gain is not significant**: −0.0009, z −0.81 for the deep offset and z −1.48 for the star subset.
3. **The deep-bench gap sits entirely below 96c.** In the walk-forward test window, deep-bench YES floors at 96c+ went 42 of 42. At 90–96c they went 151 of 178 (84.8% vs 92.0c), against 90.0% vs 92.3c for other teams. A 96c YES-floor rule makes this cell moot. If CLA-394's G1 gate is on (scheduled for December 28), most of the cell is already gated.
4. **The catalog's mechanism is wrong for the NBA.** The catalog says deep benches take minutes from stars. They do not:
   - On the box universe, stars on deep-bench teams lost 8+ minutes in 3.5% of competitive games, against 4.9% on mid-bench teams and 4.4% on thin-bench teams.
   - Among placed deep-bench misses, 13 of 20 came on normal minutes ("rate" misses).
   - If the cell is real, it reflects shot and usage dispersion on deep teams, not rotation.
5. **NO ceilings, tail-total and spread boosters, NCAAB lines and Dabble: all null.**
   - The volatile-starter NO flag (CLA-161) hit 90.5% against an 89.9c ask on 168 placed legs (+0.5 pp).
   - NBA game legs with two deep benches ran −9.4 pp on 64 legs (z −1.4).
   - NCAAB low-continuity legs ran −3.7 pp (z −1.4); thin-bench NCAAB legs −1.6 pp.
   - CLA-160's continuity lead B **reversed** on placed legs (+2.9 pp).
   - Dabble NBA cells by bench tercile are all |z| < 1.4.
6. **What would actually have raised ticket hit rates is not bench depth.** The one-miss tickets point at three known costs:
   - **Leg reuse.** The Dec 25 MIA Protected rebounds leg at 90c, on a mid-bench team, was the only miss on 4 of the 16 one-miss tickets, and one of two misses on a fifth.
   - **Protected YES under 96c.**
   - **Thin points cushions.** CLA-423 and CLA-424 report this one.
7. **Recommendation:**
   - Do not promote any bench rule.
   - Keep one pre-registered shadow cell, `BENCH_DEEP_SUB96_YES`, in log-only form (spec in sections 11–13).
   - Kill it after about 270 more unique forward legs unless it reaches a forward date-clustered t ≤ −3.0.
   - The action it would ever recommend is **switch player** (to a 96c+ leg or a non-deep team). It never recommends a tighter rung, and it never removes Protected Picks.

---

## 1. Inputs and joins

| Input (read-only) | Rows | Role |
|---|---:|---|
| `CLA-269_scripts/audit_legs_replay.jsonl` | 10,953 ticket-legs, 277 tickets, Dec 3–26 | every placed Kalshi ticket-leg with ask `a`, result `y`, ticket id, stake, tag |
| `CLA-250_scripts/stage_a_nba.jsonl` | 688 NBA team-games (box through Dec 21, a few Dec 25) | bench minutes, team minutes, 10+ minute count, margin, competitive flag, player minutes lists |
| `CLA-250_scripts/stage_b_asof.jsonl` | 6,302 team-games (NBA + NCAAB) | strictly-earlier bench state and as-of NCAAB roster continuity |
| `CLA-424_scripts/legs424c.jsonl` | 6,361 NBA prop ticket-legs | last-20 minutes and points means, SD cushion `cz`, ESPN player key |
| `CLA-250_scripts/legs250_joined.jsonl` | 18,358 NBA legs, 5 sources | tracker panel, Protected panel, Dabble, Dec 26 forward legs with CLA-250 bench state |

Outputs are in `research/claude_architect/reports/CLA-439_scripts/`. `README.md` has every program body.

- **`legs439.jsonl`** (all sports). NBA and NCAAB legs get both teams' pre-game state (`A`, `H`) and the named team's state (`own`, `opp`). For NCAAB, the Kalshi game code was matched to ESPN on the slate date, using the full `away+home` abbreviation, or else a unique prefix/suffix match. 1,126 of 1,162 NCAAB legs matched; 1,124 have continuity for both teams.
- **`legs439_nba.jsonl`** (NBA). The NBA state is recomputed directly from stage A boxes, strictly before the leg's slate, so the Dec 22–26 legs keep a (stale) state instead of dropping out. Team state was found for 6,706 of 6,903 NBA legs. Player ids came from a name-token match within the team for 6,211 legs. A last-10 minutes window (mean `mm`, SD `sd`, start share `sr`) exists for 6,184.

**Definitions (as-of, pre-game, identical to CLA-250 so the cells are comparable):**
- `bshc` = Σ bench minutes / Σ team minutes over the team's earlier box games flagged competitive (`comp`), requiring ≥ 3 such games.
- `deep` = `bshc ≥ 0.38`, `thin` = `bshc < 0.33`, otherwise `mid`. The 0.38 cut is CLA-160's. 0.33 is roughly the placed-leg lower tercile (quantiles 0.317 / 0.349 / 0.366 / 0.388 / 0.407 at 10/33/50/67/90%).
- `n10c` = mean count of 10+ minute players in competitive games.
- Player window = last 10 earlier box games with minutes (≥ 3 required); `star` = `mm ≥ 30`.
- NCAAB `cont` = the latest continuity version fetched before 15:00 UTC on the slate date, masked for non-D1 teams (CLA-250 rule).

**Staleness caveat.** NBA boxes on disk stop on Dec 21, apart from a few Dec 25 games. A Dec 26 leg therefore carries a team state that is up to five days old. Production would have fresher boxes. The realized minutes and margins used for the mechanism tables (section 5.4) exist only where a box exists.

---

## 2. The ticket landscape

| Quantity | Value |
|---|---:|
| Tickets (all sports, Dec 3–26) | 277 |
| Settled clean (no missed leg, no unknown leg) | 4 |
| Exactly one miss | 16 |
| Median legs per ticket | 35 |
| Median misses per ticket | 6 |

The median ticket has six misses, so a rule that removes a class of legs can only rescue a ticket when it hits **all** of that ticket's misses. Only the 16 one-miss tickets and a few two- or three-miss tickets are in reach.

**The 16 one-miss tickets and their single miss** (`p8_near_miss_tickets.json`):

| Miss | Tickets | Bench state | Bench-rule catch? | What would have caught it |
|---|---:|---|---|---|
| MIA G. Antetokounmpo REB *PROT 7+ at 90c (Dec 25) | 4 (D25_50, D25_100, D25_500, D25_1000; also one of two misses on D25_250) | MIA `bshc` 0.352 (mid) | no | leg-reuse cap; *PROT < 96c rule |
| OKC B. Stirtz PTS 14+ (Dec 25): *PROT at 80c, and standard unpriced on the $24.99 manual ticket | 2 | OKC 0.392 (deep), non-star (21 min) | R2 catches the *PROT copy only | *PROT < 96c rule (the 80c copy); the manual ticket's copy is unpriced |
| NHL NO ceilings (Roy, Raymond, Schaefer) | 3 | n/a | no | outside this topic |
| DET A. Thompson REB 93c (Dec 26) | 1 | 0.359 (mid) | no | — |
| DAL N. Marshall PTS NO (Dec 16) | 1 | 0.356 (mid) | no | — |
| SAS D. Vassell STL NO (Dec 8) | 1 | 0.309 (thin) | no | — |
| PHI A. Simons 3PT YES 83c (Dec 10) | 1 | 0.294 (thin) | no | — |
| NBA CHI moneyline (unpriced) | 1 | 0.394 (deep) | no | — |
| NCAAB MARQ alt spread NO, NCAAB total floor 148 | 2 | thin / mixed | no | NCAAB retired |

Bench depth explains none of the near misses. The $24.99 manual ticket (`blaine_manual_20261225…`, 5 legs) lost on a deep-bench OKC non-star points floor. That leg is unpriced in the ledger, played 18 minutes against a 21-minute window, and is not in any pre-registered cell. I log it as an anecdote, not evidence.

---

## 3. Pre-registered rule tests on unique placed legs

Each rule was fixed before this brief: R1, R2 and R4 come from CLA-160, CLA-161 and CLA-250; R3 from CLA-161 and CLA-346; R7 from CLA-160 lead B. R5, R6, R8, R9 and D1 are the opposite-direction or coarser versions, specified before any result was seen. The unit is unique legs (market ticker + side, ask averaged over copies). z is date-clustered. H1 is Dec 3–15 and H2 is Dec 16–26 (`p2_rules_unique.jsonl`).

| Rule | Definition | n | Hit | Ask | pp | z | H1 pp (n) | H2 pp (n) |
|---|---|---:|---:|---:|---:|---:|---|---|
| R1 deep-bench star floor | NBA YES PTS/REB, ask ≥ .90, `mm` ≥ 30, own `bshc` ≥ .38 | 61 | 82.0 | 92.7 | −10.7 | −2.20 | −4.9 (15) | −12.6 (46) |
| R2 deep-bench *PROT floor | NBA YES *PROT PTS/REB, own `bshc` ≥ .38, any minutes | 191 | 84.8 | 88.9 | −4.1 | −1.61 | — (0) | −4.1 (191) |
| R3 volatile starter NO | NBA NO ceiling, ask ≥ .80, `sr` ≥ .5, `sd` ≥ 6 | 168 | 90.5 | 89.9 | +0.5 | +0.18 | −0.6 (52) | +1.1 (116) |
| R4 deep rotation | NBA YES prop, ask ≥ .90, own `n10c` ≥ 9.6 | 147 | 87.1 | 92.6 | −5.5 | −1.88 | −15.6 (29) | −3.0 (118) |
| R5 thin bench | NBA YES prop, ask ≥ .90, own `bshc` < .33 | 145 | 89.0 | 93.0 | −4.0 | −1.85 | −8.3 (18) | −3.4 (127) |
| R6 two deep benches, game legs | NBA non-prop, both `bshc` ≥ .38 | 64 | 76.6 | 86.0 | −9.4 | −1.40 | — | −9.4 (64) |
| R7 continuity lead B | NCAAB total floor YES, both `cont` ≥ .22 | 59 | 86.4 | 83.6 | **+2.9** | +0.39 | +2.8 (52) | +3.3 (7) |
| R8 NCAAB thin bench | NCAAB, min `bshc` < .28 | 210 | 84.8 | 86.4 | −1.6 | −0.59 | −2.1 (161) | +0.2 (49) |
| R9 NCAAB low continuity | NCAAB, min `cont` < .16 | 308 | 81.5 | 85.2 | −3.7 | −1.42 | −3.5 (231) | −4.3 (77) |
| D1 deep-bench YES floor | NBA YES prop, ask ≥ .90, own `bshc` ≥ .38 | 251 | 86.5 | 92.8 | −6.4 | −2.21 | (section 4) | |

What the table says:

- Two cells reach |z| ≥ 2: R1 and D1. They overlap; R1 is a subset of D1.
- R5 (thin bench) is also below its ask. So "deep is bad" is really "deep and thin are both bad, mid is good". That is the signature of noise around a common negative baseline: every NBA YES floor at 90c+ ran −3.2 pp in December (604 legs, z −1.88), mostly through *PROT YES under 96c.
- R3, the volatile starter NO flag, is neutral again, as CLA-251 and CLA-346 found. It removes no misses net of winners.
- R7 reversed sign. R6, R8 and R9 are within noise.

---

## 4. The deep-bench YES floor cell, taken apart

### 4.1 Controls (`p3_controls.json`; unique NBA YES PTS/3PT/AST/REB/PRA legs at 90c+)

| Cell | deep | mid | thin |
|---|---|---|---|
| All YES 90c+ | 251: 86.5 vs 92.8 (−6.4, z −2.21) | 207: 94.2 vs 92.9 (+1.3) | 146: 89.0 vs 93.0 (−3.9) |
| *PROT and ask < 96c | 111: 83.8 vs 92.2 (−8.4) | 81: 87.7 vs 92.7 (−5.0) | 70: 87.1 vs 92.2 (−5.1) |
| Everything else | 140: 88.6 vs 93.3 (−4.8) | 126: 98.4 vs 93.1 (+5.3) | 76: 90.8 vs 93.7 (−2.9) |
| PTS/REB stars (`mm` ≥ 30) | 61: 82.0 vs 92.7 (−10.7) | 80: 93.8 vs 92.2 (+1.5) | 60: 88.3 vs 93.4 (−5.1) |
| PTS/REB non-stars | 93: 88.2 vs 92.9 (−4.7) | 55: 94.5 vs 93.3 (+1.3) | 26: 92.3 vs 93.3 (−1.0) |

- Deep-bench legs are the worst tercile in every row. The gap does not come from *PROT under 96c alone: the "everything else" row is −4.8 pp for deep.
- The mid tercile is unusually good (+5.3 pp outside *PROT < 96c, z +2.05). It is the mid cell's luck as much as the deep cell's bad luck that makes the contrast.
- Split by market, the R1 subset is points (25 legs, 72.0 vs 92.2) more than rebounds (36, 88.9 vs 93.1).
- On points, a cushion of at least 1 SD did **not** protect the deep-bench stars: 19 legs hit 63.2% against a 92.0c ask. Those cushions sit between 1.0 and 1.5 SD, the thin-cushion band CLA-423 flagged (z < 1.5: −6.3 pp).

### 4.2 Concentration (`p4_deep_team_concentration.json`)

Eleven teams supply the 251 deep-bench legs. LAC (6 misses of 26), BOS (5 of 27) and UTA (5 of 21) lead; OKC went 17 of 17. The team-clustered z is −2.25. Leaving out any one team leaves −5.2 to −7.3 pp. CLA-250 found BOS, GSW and UTA held most flagged misses on the tracker panel. Here GSW is near its ask (−3.6 pp) and LAC leads, so the team mix rotates. That fits an effect spread across deep teams, or noise; it does not fit a single-team story.

### 4.3 Calibration by ask band (walk-forward test dates only; `p9_walkforward.json`)

| Team | Ask band | n | Hit | Ask |
|---|---|---:|---:|---:|
| not deep | 90–93c | 145 | 91.0 | 91.2 |
| not deep | 93–96c | 114 | 88.6 | 93.8 |
| not deep | 96c+ | 49 | 100 | 97.4 |
| deep | 90–93c | 124 | 85.5 | 91.2 |
| deep | 93–96c | 54 | 83.3 | 93.8 |
| deep | 96c+ | 42 | 100 | 97.4 |

- **The effect lives below 96c.** At 90–96c deep-bench legs hit 151 of 178 (84.8% vs 92.0c, −7.2 pp), against 233 of 259 for other teams (90.0% vs 92.3c, −2.3 pp). At 96c+ both groups went 100%.
- Practical consequence: a rule that requires YES floors at 96c+ removes the whole cell. For *PROT that rule is already a standing finding (CLA-276, CLA-296, CLA-394). For standard YES floors, CLA-394 found the same sub-96c gap.

### 4.4 Mechanism (`p11_miss_mechanism.json`, `p5_universe_minutes.json`)

A "minutes" miss means realized minutes more than 6 below the window mean, split by game margin |m| ≥ 15 (blowout) or not. A "rate" miss means normal minutes.

| YES 90c+ with a box | n | Misses | Minutes misses (blowout / other) | Rate misses | Hit when minutes were normal |
|---|---:|---:|---|---:|---|
| deep | 135 | 20 | 5 / 2 | 13 | 88.7% vs 91.9c (115) |
| mid | 116 | 5 | 3 / 0 | 2 | 98.0% vs 92.1c (102) |
| thin | 86 | 10 | 2 / 3 | 5 | 92.2% vs 92.3c (64) |

Universe check (all box games; stars with a last-10 mean ≥ 30 minutes; no prices):

| Team | Competitive games: share 8+ min short | Blowouts: share 8+ min short | Blowout share of games |
|---|---:|---:|---:|
| deep | 3.5% of 202 | 12.5% of 112 | 35.7% |
| mid | 4.9% of 425 | 16.8% of 125 | 22.7% |
| thin | 4.4% of 297 | 14.7% of 129 | 30.3% |

Deep benches do **not** take stars' minutes. Their stars lose minutes less often, in both competitive games and blowouts. Deep-bench teams do play in more blowouts, but blowouts account for only 5 of the 20 misses. Most deep-bench floor misses are rate misses on normal minutes, so the catalog's rationale ("short benches amplify foul-trouble and fatigue risk") does not apply in either direction. This matches CLA-250's 10 of 16 flagged misses on normal minutes.

### 4.5 Other leg sources (`p7_universe_cells.json`; CLA-250 bench state)

| Source | deep | mid | thin | Independent of the discovery? |
|---|---|---|---|---|
| Tracker panel, YES PTS/REB 90c+, quote < 5c | 197: −6.9 (z −2.42) | 224: +2.9 | 155: +1.0 | **No**, CLA-160's discovery set |
| same, stars only | 93: −12.7 | 139: +2.8 | 115: −1.0 | No |
| same, stars, Dec 16–25 | 52: −13.7 (z −1.6) | 76: +1.3 | 78: −1.3 | partly (CLA-160's own holdout) |
| Tracker panel, all YES 90c+ | 355: −4.1 (z −2.35) | 396: +1.9 | 275: −1.1 | No |
| Tracker panel, NO 80c+ | 2,072: −0.8 | 2,182: −2.3 (z −2.76) | 1,304: +0.4 | — |
| Protected panel, YES PTS/REB | 118: −5.2 | 81: −4.9 | 80: −4.0 | yes, flat across terciles |
| Dec 26 forward, YES | 102: −3.1 | 53: −4.6 | 15: −0.6 | **yes: not confirmed** |
| Dabble NBA YES (Dabble p) | 32: +7.2 | 18: −13.7 | 25: +19.9 | yes, null |
| Dabble NBA NO | 95: −2.2 | 105: −3.6 | 71: −0.4 | yes, null |

- The only clean out-of-sample checks are the Protected panel and the Dec 26 forward day. Both show deep benches no worse than mid benches.
- Placed legs overlap heavily with the tracker panel (same markets, same days), so the placed-leg replication in section 3 adds little.

---

## 5. Two-sided ticket counterfactuals (`p6_ticket_counterfactuals.json`)

Counterfactual: drop every flagged leg from each ticket at the same stake. "Rescued" means every miss on the ticket was flagged. Rescue payout is stake / Π(asks of the kept legs) − stake, with unpriced legs counted at 1.0. That overstates the payout, because fills include fees and ticks (CLA-394). "Winners removed" are the passed winners: legs that hit and would have been dropped.

| Rule | Tickets touched | Flagged ticket-legs | Misses removed | Winners removed | Winners per miss | Rescued | Down to one miss | Clean touched | Stake on touched | Rescue payout |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R1 | 67 | 148 | 22 | 126 | 5.7 | 0 | 0 | 0 | $143.48 | $0 |
| R2 | 92 | 696 | 82 | 614 | 7.5 | 1 | 1 | 0 | $219.74 | $92.40 |
| R3 | 101 | 301 | 36 | 265 | 7.4 | 0 | 1 | 0 | $221.65 | $0 |
| R4 | 107 | 447 | 46 | 401 | 8.7 | 0 | 0 | 0 | $236.96 | $0 |
| R5 | 78 | 354 | 34 | 320 | 9.4 | 0 | 1 | 0 | $174.63 | $0 |
| R6 | 34 | 105 | 22 | 83 | 3.8 | 0 | 0 | 0 | $73.91 | $0 |
| R7 | 39 | 97 | 15 | 82 | 5.5 | 0 | 0 | 0 | $41.69 | $0 |
| R8 | 91 | 437 | 77 | 360 | 4.7 | 0 | 1 | 0 | $121.25 | $0 |
| R9 | 100 | 700 | 109 | 591 | 5.4 | 1 | 1 | 1 | $142.00 | $23.69 (−$1.79 on the clean ticket) |
| D1 | 116 | 708 | 87 | 621 | 7.1 | 0 | 0 | 0 | $249.82 | $0 |

- **R2's rescue** is `S2026YFZBUZADWUUDKAOX` (D25A_50, $1.50, 19 legs). Its only miss is OKC B. Stirtz PTS *PROT 14+ at 80c, which the *PROT YES ≥ 96c rule already blocks. This is the same ticket that carries 98% of CLA-423's gate gain. **The bench rule adds no new ticket.**
- **R9's rescue** is `S2026DBE5MR56DE7M2QY5` (Dec 4, $1.04, 32 legs; four NCAAB low-continuity misses out of 13 flagged legs). NCAAB is retired from live tickets, so it has no forward value.
- **Multiplier efficiency.** In this population an unflagged NBA YES floor at 90c+ misses about 1 time in 10, which is about 9 winners per miss. The flagged legs run 5.7 to 9.4 winners per miss, only slightly richer in misses. Dropping a flagged 92c leg cuts the payout by a factor of 1/0.92 (about 8.7%). If the deep-bench gap were real (p/a = 0.865/0.928 = 0.932), dropping the leg would raise ticket EV by about 7% per leg before fees. Swapping in an unflagged leg at p/a ≈ 0.99 would recover most of the multiplier. On the evidence here, the gap is not established, so the expected gain is closer to zero than to 7%.

---

## 6. Boosters and game legs (`p10_game_legs.json`)

Unique legs by class and the number of deep-bench teams (NBA), or the minimum continuity / bench tercile (NCAAB). No cell reaches |z| 2.5. The largest:

| Cell | n | Hit | Ask | pp | z |
|---|---:|---:|---:|---:|---:|
| NBA total floor YES, both teams deep | 20 | 65.0 | 86.5 | −21.5 | −1.11 |
| NBA alt spread NO, both teams deep | 22 | 72.7 | 85.3 | −12.6 | −1.01 |
| NBA tail-total NO, one team deep | 43 | 95.3 | 86.7 | +8.6 | +1.37 |
| NCAAB alt spread NO, continuity mid | 66 | 92.4 | 86.7 | +5.8 | +2.29 |
| NCAAB alt spread NO, continuity low | 109 | 81.7 | 86.7 | −5.1 | −1.26 |
| NCAAB total floor YES, bench deep | 32 | 93.8 | 79.5 | +14.3 | +1.27 |
| NCAAB total floor YES, bench mid | 63 | 69.8 | 83.4 | −13.6 | −0.76 |

- These cells come from a grid of about 50, and the signs flip between adjacent terciles. Read them as noise.
- None justifies a booster filter. CLA-160 already showed low-continuity NCAAB pairs are no more volatile against the close (total-residual SD 16.4 / 16.7 / 17.0).
- The two-deep-bench NBA total floor (20 legs) is worth logging only because CLA-346 saw the opposite: 50 of 50 total floors at close − 20 when both teams had been changing starters, which is a different feature. No action.

---

## 7. Right-tail breakouts (NO ceilings)

- **R3** (volatile starter NO) is +0.5 pp on 168 placed unique legs. Its 301 flagged ticket-legs held 36 misses and 265 winners; it rescues nothing and moves one ticket down to one miss.
- On the tracker panel, NO 80c+ by bench tercile is −0.8 (deep), −2.3 (mid, z −2.76) and +0.4 (thin). That is the opposite of a "thin bench means more starter minutes means more breakouts" story.
- Placed NO 80c+ misses with a box: deep 22 (8 with minutes up by 6+), mid 40 (11), thin 26 (4).
- Thin benches did **not** give more minutes-driven ceiling breaks: 4 of 26 misses, against 8 of 22 for deep. Bench depth is not a ceiling-veto input.

---

## 8. Dabble 16-leg accuracy

There are 476 graded Dabble NBA legs with bench state (`dabble` src in `legs250_joined.jsonl`), and 379 have a known state. By bench tercile and side, every cell is within |z| 1.4 of Dabble's implied probability. Bench depth should not change Dabble ranking. Keep ranking by leg probability (CLA-392), with exactly 16 legs per slip.

---

## 9. Walk-forward test (`p9_walkforward.json`)

Setup:
- Unique placed NBA YES prop legs at 90c+.
- Expanding window: for each slate date from the fifth onward, the offset for each cell is Σ(y − a) / (n + 20) over all earlier dates.
- Prediction = ask + offset for the cell, clipped to [0.50, 0.995]. The ask alone is the benchmark.
- 528 test legs on 8 dates: 220 deep, 50 R1.

| Model | Brier | Δ vs ask | z (date-clustered) |
|---|---:|---:|---:|
| ask | 0.09004 | — | — |
| ask + deep offset | 0.08914 | −0.00090 | −0.81 |
| ask + deep offset + offset for the rest | 0.08951 | −0.00053 | — |
| ask + R1 offset | 0.08930 | −0.00074 | −1.48 |

A deep-bench offset improves Brier by under 1%, and the gain is not distinguishable from zero. A shared global offset makes the result worse (0.08951 against 0.08914). The ask, read as the leg probability, holds, which agrees with CLA-184, CLA-273 and CLA-274.

---

## 10. Multiple testing and what would change my mind

- **This brief:** 10 pre-registered rule tests, plus about 110 descriptive cells (controls, team table, calibration, universe cells, game-leg grid, mechanism). With roughly 120 cells, chance alone predicts about 6 at |z| ≥ 2. I see 8: R1, D1, mid "everything else" +2.05, mid star +2.48, NCAAB alt spread mid continuity +2.29, panel deep −2.42 and mid +2.34 (not independent of R1/D1), panel NO mid −2.76. That is about the chance rate.
- **Ledger for this catalog row:** CLA-160 (301 tests), CLA-161 (about 530), CLA-250 (about 20), CLA-346 (about 30) and this brief (about 120) total roughly 1,000 tests. A Bonferroni bar at that count is z ≈ 3.9. Nothing reaches 3.
- **What would change my mind:** a forward-only (Dec 28+, unseen) run of the single pre-registered cell below that reaches date-clustered t ≤ −3.0, is worse than the non-deep sub-96c comparator at t ≤ −2.0, and holds in at least two of three disjoint team groups. Power: with a sub-96c base miss rate near 10% and an effect of −6 pp, t = 3 needs about 180 independent legs, or about 270 after date clustering. At roughly 20 such legs per NBA slate, that is about 14 slates. If the gap after 270 legs is milder than −2 pp, kill the cell.

---

## 11. Fixes ranked by what would have raised ticket hit rates

1. **Leg-reuse cap (not bench-related; the cost is known from CLA-410 and CLA-424).** One Dec 25 Protected rebounds leg was the only miss on 4 of the 16 one-miss tickets. CLA-424 found that multi-copy missed legs make up 41% of missed NBA ticket-legs. My proposal, untested here: no market ticker on more than 2 tickets per wave, and no player on more than 3 tickets per wave. When the cap binds, switch player. Calibrate the caps against CLA-293's wave-duplication audit before use.
2. **Protected YES and standard YES floors at 96c+ (known).** This rule already covers the only bench-flagged NBA rescue. It also removes the whole deep-bench cell (section 4.3). It needs no bench feature.
3. **Points cushion ≥ 1.5 SD on YES points floors (CLA-423).** This rule catches the deep-bench star points misses at 1.0–1.5 SD.
4. **Bench lint as shadow logging only.** It costs nothing and keeps the single pre-registered cell alive for a clean forward test. When the cell fires it recommends **switch player** (to a 96c+ rung on the same safe floor if one exists, otherwise a non-deep-team player). It never recommends a tighter rung, and it never drops Protected Picks.

Bench depth and continuity should not become a probability input, a veto or a booster filter in any of the six core sports. NHL, NFL, NCAAF and MLB have no bench-depth measure on disk for this row, and none is proposed.

---

## 12. Spec: feature definitions, pseudocode and a prototype (never executed)

### 12.1 Feature definitions (all strictly before the slate date)

| Feature | Definition | Source |
|---|---|---|
| `team_bshc` | Σ bench minutes / Σ team minutes over the team's earlier competitive games (`comp`); null if fewer than 3 | ESPN NBA summaries (box), same as CLA-250 stage A |
| `team_ngc` | count of those competitive games | same |
| `team_state_last_box` | latest slate date in the window | same |
| `team_state_age_days` | slate date − `team_state_last_box` | same |
| `bench_tercile` | `deep` if `team_bshc` ≥ 0.38, `thin` if < 0.33, else `mid` | fixed thresholds |
| `pw_mm`, `pw_sd`, `pw_sr`, `pw_n` | mean, sample SD and start share of minutes over the last 10 earlier box games with minutes (≥ 3 required) | same |
| `star` | `pw_mm` ≥ 30 | — |
| `sub96` | 0.90 ≤ ask < 0.96 | Kalshi ask at build time |

**The single pre-registered shadow cell:** `BENCH_DEEP_SUB96_YES` = NBA, YES, player prop (PTS/REB/AST/3PT/PRA, *PROT or standard), `sub96`, `bench_tercile == "deep"`, and `team_state_age_days` ≤ 3. Stale states are logged with `STALE_TEAM_STATE` and excluded from the test.

### 12.2 Pseudocode

```
for each candidate leg L on slate S:
    if L.sport != "nba" or not L.is_player_prop: emit row with flags [] and continue
    T = team_state(L.team, S)             # strictly earlier box games only
    P = player_window(L.player_id, S)     # last 10 earlier box games
    flags = []
    if T.bshc is null:                 flags += ["NO_TEAM_STATE"]
    elif T.age_days > 3:               flags += ["STALE_TEAM_STATE"]
    if T.bshc >= 0.38 and L.side == "yes" and 0.90 <= L.ask < 0.96 and T.age_days <= 3:
        flags += ["BENCH_DEEP_SUB96_YES"]
    action = "LOG_ONLY"                    # never block, never resize
    suggestion = "switch_player_96c_plus_or_non_deep" if "BENCH_DEEP_SUB96_YES" in flags else null
    emit shadow row (12.4)
after settlement: join y, realized minutes, margin; classify mode (minutes_blowout / minutes_other / rate / minutes_up)
```

### 12.3 Prototype Python (port of the jq logic; **never executed**; run `--selftest` first)

The reference copy is `CLA-439_scripts/cla439_bench_lint.py`. It is the code below plus a `generated_at` stamp, an early return on `NO_TEAM_STATE`, and four more self-test assertions (NO side, stale state, too few games, a game-level ticker).

```python
#!/usr/bin/env python3
"""CLA-439 bench lint: shadow-only flags for NBA YES floors on deep-bench teams.

Never executed in the CLA-439 session (python3 was refused). Reads a stage-A team-game
JSONL (CLA-250 schema) and a candidate-leg JSONL; writes cla439.bench_lint.v1 rows.
LOG ONLY: it never blocks, resizes or reorders a ticket, and never touches Protected Picks.
"""
import argparse, json, math, sys
from datetime import date

DEEP, THIN, MIN_COMP, MAX_AGE = 0.38, 0.33, 3, 3
PROP_SERIES = ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBAPRA")
KAL2ESPN = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}


def load_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def team_state(rows_by_team, ab, slate):
    hist = [r for r in rows_by_team.get(ab, []) if r["slate"] < slate and r.get("qok")]
    comp = [r for r in hist if r.get("comp")]
    if len(comp) < MIN_COMP:
        return {"bshc": None, "ngc": len(comp), "last": None, "age_days": None}
    bshc = sum(r["bm"] for r in comp) / sum(r["tm"] for r in comp)
    last = max(r["slate"] for r in hist)
    age = (date.fromisoformat(slate) - date.fromisoformat(last)).days
    return {"bshc": round(bshc, 4), "ngc": len(comp), "last": last, "age_days": age}


def player_window(player_hist, pid, slate):
    games = sorted((g for g in player_hist.get(pid, []) if g[0] < slate and g[1] is not None))[-10:]
    if len(games) < 3:
        return None
    mins = [g[1] for g in games]
    mm = sum(mins) / len(mins)
    sd = math.sqrt(sum((m - mm) ** 2 for m in mins) / (len(mins) - 1))
    return {"n": len(games), "mm": round(mm, 1), "sd": round(sd, 2),
            "sr": sum(g[2] for g in games) / len(games)}


def tercile(bshc):
    if bshc is None:
        return "na"
    return "deep" if bshc >= DEEP else ("thin" if bshc < THIN else "mid")


def lint_leg(leg, rows_by_team, player_hist, slate):
    series = leg["tk"].split("-")[0]
    is_prop = series.replace("PROT", "").startswith(PROP_SERIES)
    row = {"schema": "cla439.bench_lint.v1", "slate": slate, "tk": leg["tk"],
           "side": leg.get("side", "yes"), "ask": leg.get("ask"),
           "prot": "PROT" in series, "flags": [], "action": "LOG_ONLY", "suggestion": None}
    if not is_prop:
        return row
    raw = leg["tk"].split("-")[2][:3]
    ab = KAL2ESPN.get(raw, raw)
    ts = team_state(rows_by_team, ab, slate)
    pw = player_window(player_hist, leg.get("player_id"), slate) if leg.get("player_id") else None
    row.update({"team": ab, "team_bshc": ts["bshc"], "team_ngc": ts["ngc"],
                "team_state_last_box": ts["last"], "team_state_age_days": ts["age_days"],
                "bench_tercile": tercile(ts["bshc"]), "player_id": leg.get("player_id"),
                "pw": pw, "star": bool(pw and pw["mm"] >= 30)})
    if ts["bshc"] is None:
        row["flags"].append("NO_TEAM_STATE")
    elif ts["age_days"] > MAX_AGE:
        row["flags"].append("STALE_TEAM_STATE")
    ask = leg.get("ask")
    if (ts["bshc"] is not None and ts["bshc"] >= DEEP and row["side"] == "yes"
            and ask is not None and 0.90 <= ask < 0.96 and ts["age_days"] <= MAX_AGE):
        row["flags"].append("BENCH_DEEP_SUB96_YES")
        row["suggestion"] = "switch_player_96c_plus_or_non_deep"
    return row


def index_team_games(rows):
    by_team, phist = {}, {}
    for r in rows:
        by_team.setdefault(r["ab"], []).append(r)
        for pid, started, minutes, *_ in r.get("pl", []):
            phist.setdefault(pid, []).append((r["slate"], minutes, started))
    return by_team, phist


def selftest():
    rows = [{"ab": "AAA", "slate": f"2026-12-0{i}", "qok": True, "comp": True, "bm": 96, "tm": 240,
             "pl": [["p1", 1, 34, "X"]]} for i in range(1, 5)]
    by_team, ph = index_team_games(rows)
    leg = {"tk": "KXNBAPTSPROT-26DEC06AAABBB-AAAXPLAYER1-20", "side": "yes", "ask": 0.93, "player_id": "p1"}
    out = lint_leg(leg, by_team, ph, "2026-12-06")
    assert out["team_bshc"] == 0.4 and out["bench_tercile"] == "deep", out
    assert out["flags"] == ["BENCH_DEEP_SUB96_YES"] and out["action"] == "LOG_ONLY", out
    assert out["pw"]["mm"] == 34.0 and out["star"], out
    leg2 = dict(leg, ask=0.97)
    assert lint_leg(leg2, by_team, ph, "2026-12-06")["flags"] == []
    assert "STALE_TEAM_STATE" in lint_leg(leg, by_team, ph, "2026-12-20")["flags"]
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--team-games")
    ap.add_argument("--legs")
    ap.add_argument("--slate")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    by_team, ph = index_team_games(load_jsonl(a.team_games))
    for leg in load_jsonl(a.legs):
        sys.stdout.write(json.dumps(lint_leg(leg, by_team, ph, a.slate)) + "\n")


if __name__ == "__main__":
    main()
```

### 12.4 Shadow-output schema `cla439.bench_lint.v1` (one row per candidate leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla439.bench_lint.v1` |
| `generated_at` | ISO time | when the lint ran (must precede tip) |
| `slate`, `ticket_label` | string | slate date; wave label, if built into a ticket |
| `tk`, `side`, `ask`, `prot` | | Kalshi market, side, ask at build time, Protected series flag |
| `team`, `team_bshc`, `team_ngc`, `team_state_last_box`, `team_state_age_days`, `bench_tercile` | | section 12.1 |
| `player_id`, `pw` {`n`,`mm`,`sd`,`sr`}, `star` | | player window |
| `flags` | list | any of `BENCH_DEEP_SUB96_YES`, `STALE_TEAM_STATE`, `NO_TEAM_STATE` |
| `action` | string | always `LOG_ONLY` |
| `suggestion` | string or null | `switch_player_96c_plus_or_non_deep`, or null |
| post-settlement: `y`, `rmin`, `margin`, `mode` | | result, realized minutes, own margin, miss mode (`minutes_blowout`, `minutes_other`, `rate`, `minutes_up`) |

### 12.5 Promotion criteria (all required; Blaine's sign-off still needed)

1. Forward-only data: NBA slates from December 28, 2026 on, with no back-filled rows and the lint stamped before tip. Dec 27 stays sealed.
2. Paper test on single contracts: unique legs, the ask at build time as the benchmark, and every tested version logged in the multiple-testing ledger (this cell counts as one).
3. Date-clustered t ≤ −3.0 for (y − ask) on `BENCH_DEEP_SUB96_YES`.
4. Worse than the non-deep sub-96c comparator at t ≤ −2.0.
5. Same sign in at least two of three disjoint team groups, with no single team carrying more than 30% of the misses.
6. Walk-forward Brier gain of the cell offset over the ask at z ≤ −2.
7. Incremental to the 96c rule: if YES floors under 96c are already gated live, there is nothing left to promote. Retire the cell.
8. Kill rule: after about 270 forward unique legs with a gap milder than −2 pp, or after 20 NBA slates, whichever comes first.

---

## 13. Red-team notes (Maya)

- **Selection reuse.** The deep-bench cell was found by CLA-160 on the tracker panel, then refit on overlapping placed legs (CLA-250, this brief). Agreement between overlapping samples is not replication.
- **U-shape.** A monotone mechanism should rank thin above mid above deep, or the reverse. The data rank mid on top and deep at the bottom, which is what a lucky middle tercile looks like.
- **Price band confound.** The effect sits at 90–96c, where the known *PROT and standard YES under-96c gap lives. Deep-bench teams may simply have more of those legs. Within the band the deep/non-deep gap is −7.2 against −2.3 pp; that is the claim to test forward, and section 12.1 is built to test exactly that.
- **Staleness.** Team states for Dec 22–26 are up to five days old. A fresher state could move teams across 0.38: CLA-250 noted that bench shares near 0.38 can move when missing boxes arrive.
- **Cash-outs and unpriced legs.** Results use leg outcomes `y`, not `ticket_won`. Rescue dollars count unpriced legs at 1.0, which overstates them (loss-autopsy ledger traps).
- **Ticket overlap.** Ticket-legs are not independent (the same leg sits on up to 5 tickets in a wave). All hit-rate claims use unique legs; ticket counterfactuals are descriptive.

---

## 14. Reproducibility

Every program body is in `research/claude_architect/reports/CLA-439_scripts/README.md`. Run them from the repo root in this order:

1. `legs439.jsonl`
2. `legs439_nba.jsonl`
3. `p2_rules_unique.jsonl`
4. `p3_controls.json`
5. `p4_deep_team_concentration.json`
6. `p5_universe_minutes.json` (its `all` block has a `length/length` bug and is not quoted; the `by_blow` and `dec` blocks are correct)
7. `p6_ticket_counterfactuals.json`
8. `p7_universe_cells.json`
9. `p8_near_miss_tickets.json`
10. `p9_walkforward.json`
11. `p10_game_legs.json`
12. `p11_miss_mechanism.json`

All are single-line `jq` programs over read-only extracts, and each runs in seconds. `cla439_bench_lint.py` is the section 12.3 port; it has never been run.
