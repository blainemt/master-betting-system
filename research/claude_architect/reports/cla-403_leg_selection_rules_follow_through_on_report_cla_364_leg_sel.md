# CLA-403 — Leg-Selection Rules: follow-through on CLA-364 (all-sport booster engine blueprint)

Worker 6, December 27, 2026, from 9:19 PM PT. This is research, spec and prototype work only. I placed no bets, sent no RFQs, edited no production code, restarted no daemons and made no commits. No SQLite database was opened. No outcome for a game dated December 27, 2026 or later was read. The Dec 27 rows used in section 2.4 are fill receipts (prices and legs only, no outcomes).

Runner note: `python3` was refused, so every number below comes from inline `jq` over files already in the repo. The programs and their outputs are in `research/claude_architect/reports/CLA-403_scripts/` (README, `q2`–`q9`, `pool_slim.jsonl`). `cla403_rules.py` is a Python port that was **never executed**.

---

## 0. Answer first

CLA-364's replay reproduces exactly: every count and rate in its P8 table matched when I re-ran it. Its admission rules also hold up out of period: in November, before the window they were fitted on, admitted legs ran +0.9 pp against their ask and blocked legs −0.6 pp. But four of its rules do not survive the wider data. A fifth (the ticket budget) cannot be met by any real ticket.

| # | CLA-364 rule | What the follow-through found | Change (v2) |
|---|---|---|---|
| C1 | **K7: admit all team-level tails at 82–97¢** (totals, spreads, team totals; "+4.1 pp lead") | On the wider placed panel (7,272 legs, Nov 8–Dec 26), only **total and team-total NO** beat the ask: **+5.9 pp (144 legs, 13 slates, SE 2.2)**. Total YES ran −0.3 (158). Spread NO ran **−3.5 (165, SE 3.0)**, and −5.6 in Dec 15–26. CLA-364's 162-ticket panel pooled them and overstated the class. | Split the class. `TOTAL_NO` is the booster, admitted at **85–96¢**. `TOTAL_YES` is calibrated bulk at 85–94¢. **Spreads are shadow-only.** |
| C2 | K7 lower edge at 82¢ | Total NO at 80–84¢ was calibrated: −0.5 (70). At 85–96¢ it ran **+6.7 (107 legs, 66 games, SE 1.6)**, positive in all three periods including November (+5.5, SE 4.1). | Raise the floor to 85¢. This cut was chosen after looking at the data, so it is counted in the ledger and must be proven forward. |
| C3 | K14: posted need of 118x / 404x / 2,105x, and **1000x "infeasible"** | Dec 27 receipts refute the additive-floor model for NO-heavy tickets. The NO-only NBA tickets filled at **1.01×, 0.99× and 1.02× of posted** at 100x, 250x and 500x, and **at 1,869x on a 1000x target**. YES- and *PROT-heavy tickets filled at 0.67–0.75× at 100x and 0.01–0.33× at 500x and above. | Rung targets depend on ticket composition. NO-only targets are the rung × 1.05 up to 500x, and about 1.5× at 1000x. YES-heavy tickets get no plannable 500x+ target. |
| C4 | K10: a team-level booster must be the *only* leg from its game | No evidence supports it. On CLA-364's own panel, shared-game tail legs did *better* (+3.0) than solo ones (+1.9). Where the total NO missed (7 games), same-game NO ceilings hit 94.1% against 91.4% asked. The rule also costs a lot of capacity. | Replace it with **one game-level leg per game**. Player legs may share the game. |
| C5 | K9: three legs per game | Same-game misses among 85–95¢ NO ceilings are **not overdispersed in NBA** (ratio 1.006 over 114 games) or NFL (0.92). NHL is overdispersed (1.23; CLA-385 found same-team double misses at 2.3×). | Per-game player caps: **NBA 6, NFL 3, NCAAF 2, NHL 1 per team**. Still one per player and one rung per ladder. |
| C6 | K15: survival `R = Π(p_leg/a) ≥ 0.69` | Not one of the 23 Dec 27 tickets reached it (maximum 0.558). Even the best ones, NO-only at 2.2¢ mean width, sat at 0.54 (100x) and 0.38 (500x). At a 1¢ half-spread, 45+ legs make R ≥ 0.69 arithmetically impossible. | Drop the fixed R. Keep `ē ≥ −0.14`, which already scales with ln M. Add a bulk half-width rule: bulk legs need width ≤ 3¢. |
| C7 | K8: NHL prior gate blocks NO Over 9.5 when the ask is above prior + 1¢ | Placed NHL NO Over 9.5 went 17 of 17 (at 90.9¢), and NHL total NO at 94–96¢ went 5 of 5. Nothing supports blocking. CLA-364 itself expected F4 to fail. | Log-only. Keep the goalie-confirmation hold as a data-quality gate. |
| C8 | Port defect: `dabble16` reuses Kalshi admission | That blocks every NO ceiling at 95¢+, every team tail at 97¢+ and every leg at 99¢+: the very legs Dabble needs. Its extra `BLOCK_PROT_LT96` path can never reach p ≥ 0.95 after the 6¢ haircut. | Separate Dabble eligibility: Kalshi mid ≥ 0.95 and width ≤ 5¢, with p = min(mid, 0.965). |

What still stands from CLA-364:

- NCAAB stays blocked (−2.7 pp, 503 legs).
- *PROT YES enters only at 96¢+ (97¢ for NFL). Under 96¢ it ran **−6.1 pp on 649 legs**; at 96¢+ it went **90 of 90**.
- Standard YES props stay banned (a compliance rule: they are calibrated at −0.7).
- NO ceilings are admitted at 85–94¢ as calibrated bulk (+0.8 pp, 2,331 legs).
- Block legs at 99¢+.
- Block same-player stacking.
- Switch player rather than tighten a rung.
- The per-unit dollar cap of max($10, 25% of the slate stake).

What this means for winning legs and tickets, in priority order:

1. **Build NO-heavy tickets.** At 100–500x, the NO-only Dec 27 tickets returned **$0.39–0.55 of value at mid per $1**. The *PROT-heavy 500x and 1000x tickets returned **$0.003–0.04**, because the maker priced them at 10–73× fair (CLA-394). Value at mid is a price measure, not a result.
2. **Use total and team-total NO at 85–96¢ as the boosters.** One per game, and it may share the game with player NO ceilings.
3. **Hold *PROT YES anchors to 96¢+, at most 2 per ticket.** Whether two YES anchors change a NO-only ticket's fill ratio is untested (F3).
4. **Take no spread legs** until a forward test reverses −4.4 pp.

None of this is promoted. The research-only hold applies. Section 8 gives the forward tests.

---

## 1. Data and method

| Input | What it is | Rows |
|---|---|---|
| `CLA-361_scripts/tickets.jsonl` | CLA-364's panel: 162 graded, fully priced placed tickets, Nov 30–Dec 26 | 2,927 unique legs at 80¢+ |
| `CLA-295_scripts/wf_plc.jsonl` | Wider placed-leg panel: every graded placed leg, deduplicated, Nov 8–Dec 26, with class, game, ask and outcome | 7,272 unique legs; 6,092 at 80¢+ |
| `CLA-295_scripts/tickets_dec27.jsonl`, `CLA-394_scripts/dec27_tick_trim.jsonl` | The 23 Dec 27 tickets: every leg's ask and bid, posted and filled multiple, and tick counts. **No outcomes.** | 23 tickets, 1,689 legs |
| `data/prewarm_pool/latest_pool.json` (copied to `pool_snapshot_2112.json`) | GET-only candidate pool generated at 9:20 PM PT for the Dec 28 slate | 50 legs |
| Sibling notes | CLA-087, 103, 125, 298, 356, 357, 361, 363, 372, 380, 385, 390, 393, 394, 397 | Cited, not re-derived |

**Definitions** (the same as CLA-364):

- **Hit** is the realised outcome of the leg's own side.
- **Ask** is the price at placement.
- **diff** is hit − ask, in percentage points.
- **SE** is clustered by date: √(Σ_d(Σ residual − mean)²)/n.
- **Brier** is scored at the ask.
- **Periods:**
  - A: Nov 8–Dec 2, which is before CLA-364's window, so out of period for its rules.
  - B: Dec 3–14.
  - C: Dec 15–26.

**Caveats:**

- Placed legs carry the ask only, with no bid. Against the mid (about 1 pp below the ask at 90%+, CLA-103), the edge in every "beats the ask" cell is about 1 pp larger.
- These legs were picked by the production builders, so each cell means "this class as it was selected."
- The two panels overlap on Dec 3–26, so they are not independent confirmations. The wider panel adds November and the tickets the CLA-361 panel dropped.

---

## 2. Evidence

### 2.1 Verification of CLA-364 (Q1)

I re-ran P8 verbatim on `tickets.jsonl`. All 12 rule codes and both totals match CLA-364 section 4:

- Admitted: 1,386 legs at 90.6% against 89.7% asked.
- Blocked: 1,541 legs at 86.5% against 88.2% asked.
- BLOCK_PROT_LT96: 260 legs at −4.9 pp.
- ADMIT_TEAM_TAIL: 173 legs at +4.1 pp.

There is no arithmetic defect. The problems are in how the classes were defined and in what the panel did not cover.

### 2.2 Team-level tails, split (Q2, Q3, Q5, Q8)

**CLA-364 panel** (`q2`, ex-NCAAB, 82–97¢):

| Sub-class | n | Slates | Hit | Ask | diff | SE |
|---|---|---|---|---|---|---|
| Total / team-total NO | 73 | 7 | 94.5% | 88.6% | +5.9 | 2.2 |
| Total / team-total YES | 31 | 6 | 93.5% | 88.4% | +5.2 | 2.7 |
| Spread NO | 66 | 7 | 90.9% | 88.4% | +2.5 | 5.4 |
| — Spread NO, Dec 15–26 | 52 | 5 | 88.5% | 87.8% | +0.6 | 5.8 |

**Wider panel** (`q3`, ex-NCAAB, 82–97¢, Nov 8–Dec 26):

| Sub-class | n | Slates | Hit | Ask | diff | SE | Brier @ ask |
|---|---|---|---|---|---|---|---|
| **Total / team-total NO** | **144** | 13 | 93.8% | 87.8% | **+5.9** | 2.2 | 0.061 |
| — A: Nov 8–Dec 2 | 35 | 5 | 88.6% | 86.3% | +2.3 | 6.6 | 0.098 |
| — B: Dec 3–14 | 29 | 2 | 96.6% | 90.7% | +5.9 | 2.3 | 0.039 |
| — C: Dec 15–26 | 80 | 6 | 95.0% | 87.5% | +7.5 | 2.1 | 0.052 |
| — NBA / NHL / NFL | 94 / 43 / 6 | | | | +5.0 / +7.0 / +12.3 | 2.7 / 3.1 / 0.5 | |
| Total / team-total YES | 158 | 17 | 87.3% | 87.7% | −0.3 | 2.7 | 0.110 |
| — NBA | 115 | 14 | 85.2% | 87.4% | −2.2 | 2.5 | |
| **Spread NO** | **165** | 15 | 83.6% | 87.1% | **−3.5** | 3.0 | 0.137 |
| — A / B / C | 58 / 15 / 92 | | | | −3.4 / +9.6 / **−5.6** | 4.2 / 0 / 3.7 | |
| — NBA / NHL / NCAAF / NFL | 109 / 36 / 15 / 5 | | | | −1.3 / −4.2 / −8.8 / −29 | | |

Reading:

- **Spreads.** Spread NO looked positive in CLA-364 only because of the Dec 3–14 cell (15 of 15 on 2 slates). Outside it, spreads lose in every period and every sport. They are also the leg type the Dec 28 prewarm pool is fullest of (20 of 50 legs).
- **Total YES** is calibrated, so it is fair-priced bulk, not a booster.
- **Total NO** is positive in every period and in every sport with data. It is the one booster lead that survives.

**Total NO by price band** (`q5`):

| Band | n | Games | Slates | Hit | Ask | diff | SE | Brier @ ask |
|---|---|---|---|---|---|---|---|---|
| 80–84¢ | 70 | 59 | 12 | 81.4% | 81.9% | −0.5 | 6.4 | 0.150 |
| **85–96¢** | **107** | **66** | 13 | **96.3%** | 89.5% | **+6.7** | **1.6** | 0.040 |
| — A: Nov 8–Dec 2 | 19 | 14 | 5 | 94.7% | 89.3% | +5.5 | 4.1 | |
| — B: Dec 3–14 | 29 | 17 | 2 | 96.6% | 90.7% | +5.9 | 2.3 | |
| — C: Dec 15–26 | 59 | 35 | 6 | 96.6% | 89.1% | +7.6 | 2.1 | |
| — NBA / NHL | 70 / 31 | 34 / 28 | | 95.7% / 96.8% | | +6.6 / +6.3 | 2.2 / 2.7 | |

- The 107 legs at 85–96¢ produced 4 misses, in 4 different games. No game had two.
- The z of about 4.2 is **in-sample**, because the 85¢ cut was chosen here after looking. The original 82–97¢ band gives +5.9 (z ≈ 2.7).
- By series (Q8):
  - NBA game totals at 80–84¢ ran 84.4% against 81.9% asked (32 legs); at 85–89¢, 92.3% against 87.0% (26); at 90¢+, 17 of 17.
  - NBA team totals at 80–84¢ went 8 of 11 against 81.9% asked.
  - NHL NO Over 9.5 went 17 of 17. NHL NO Over 8.5 went 22 of 26 against 82.8% asked, which is calibrated and below the band.

### 2.3 Independence and per-game caps (Q6, Q7)

**Same-game miss dispersion, 85–95¢ NO ceilings** (`q6`). The ratio is Σ(misses − expected)² / Σ a(1 − a) over games with 4 or more legs. Under independence it is 1.

| Sport | Games | Legs | Misses | Expected at ask | Ratio | Rough SE* |
|---|---|---|---|---|---|---|
| NBA | 114 | 1,395 | 125 | 137.7 | **1.006** | ~0.13 |
| NFL | 18 | 180 | 21 | 18.7 | 0.917 | ~0.33 |
| NHL | 63 | 610 | 56 | 63.8 | **1.228** | ~0.18 |
| All | 195 | 2,185 | 202 | 220.2 | 1.063 | ~0.10 |

\*SE ≈ √(2/games), a Gaussian approximation and not a permutation test. Treat it as indicative only.

- NBA NO ceilings in one game miss independently, at a mean of 12 legs per game. This matches CLA-087 (same game, different players, about 1×) and CLA-348.
- NHL shows excess co-miss, consistent with CLA-385's same-team finding.

**Total NO against same-game legs** (Q7). These are the 66 games in the wider panel that had a total NO leg at 82–97¢.

| Same-game class | Total NO missed (7 games) | Total NO hit |
|---|---|---|
| NO ceilings | 64/68 = 94.1% vs 91.4% ask | 787/870 = 90.5% vs 90.2% |
| *PROT YES | 38/43 = 88.4% vs 89.8% | 83.6% vs 88.8% |
| Total YES (same game) | 12/12 | 84.7% vs 86.6% |

When the game went over the NO line, same-game NO ceilings did not fail more often. With 7 games that is weak evidence, but it is the only measurement available. It does not support CLA-364's solo-game rule (K10). One conflict is structural: total NO and total YES on the same game are a range bet. Both cannot miss together, but they consume one game's worth of exposure. That is why v2 allows one game-level leg per game.

### 2.4 Ticket composition and fill price (Q9, Dec 27 receipts, no outcomes)

| Ticket family | YES legs / legs | Mean width | Fill ÷ posted at 50x / 100x / 250x / 500x / 1000x | Value at mid per $1 (100x / 250x / 500x / 1000x) |
|---|---|---|---|---|
| `D27_NBA_NO90` (11 NBA games) | 0 / 49–88 | 2.2–2.4¢ | — / **1.009 / 0.989 / 1.023 / 0.655** | **0.548 / 0.489 / 0.389 / 0.206** |
| `D27_NBA_YES90` | 77–129 of 77–129 (63–86 *PROT) | 2.7–3.0¢ | — / 0.754 / 0.352 / 0.327 / 0.168 | 0.234 / 0.088 / 0.065 / 0.021 |
| `D27_PROT_A/B/C90` (15–20 games) | 28–109 *PROT of 38–124 | 2.6–3.5¢ | 0.76–0.86 / 0.67–0.74 / 0.41–0.46 / 0.06–0.20 / 0.01–0.02 | 0.29–0.37 / 0.12–0.19 / 0.009–0.043 / 0.003–0.004 |

- **R at mid** (Π mid/ask): the NO-only tickets ranged 0.31–0.54, YES-heavy 0.13–0.56. **None reached CLA-364's 0.69.**
- **ē:** the NO-only tickets sat at −0.124 to −0.154 and the YES-heavy ones at −0.10 to −0.24. CLA-364's ē ≥ −0.14 separates them reasonably well.

Reading:

- The maker priced NO-only tickets at the product of the asks through 500x. At 1000x it priced them at 5 ticks against 3.5 fair, and that still paid 1,869x.
- The maker priced YES- and *PROT-heavy tickets well above fair, and at 16–20 ticks on the multi-sport *PROT 500x and 1000x tickets. CLA-394 shows those prices sit on a $0.0001 grid with a 7%·P(1 − P) fee.
- So CLA-361's fixed targets (118x / 404x / 2,105x) and its 656x "cap" mix the two populations.
- For a NO-only ticket, the posted multiple should equal the target, with a 5% margin.
- One test is missing: no Dec 27 ticket had a small number of YES legs (1 to about 10%). Whether two *PROT anchors on a NO-only ticket push it onto the YES-heavy curve is the most important unknown in this brief (F3).

### 2.5 The 95¢+ band, for Dabble (Q4)

| Class | 95–96¢ | 97–98¢ | 99¢+ |
|---|---|---|---|
| NO ceilings | 96.3% vs 95.4% (190) | **94.9% vs 97.3% (137, SE 1.3)** | 34/34 |
| *PROT YES | 94.4% vs 95.5% (54) | 44/44 | 19/19 |
| Standard YES | 97.5% vs 95.4% (80) | 20/20 | 6/7 |
| All ex-NCAAB, early / late | +1.3 (184) / +0.7 (157) | −1.4 (94) / −0.2 (113) | 7/8 / 52/52 |

- For Dabble, a 97–98¢ NO ceiling is not safer than a 95–96¢ one. It hit 94.9% against 96.3%.
- Ranking Dabble legs by raw mid therefore chases asks that do not deliver. v2 caps the Dabble probability at 0.965. That matches CLA-390's 96¢ top-cap shadow and CLA-393's finding that mids of 0.965 or more hit about 95%.

### 2.6 v1 and v2 replayed by period (Q3, wider panel, 80¢+, all sports)

| Rules | Period | Admitted n | Admitted diff (SE) | Blocked n | Blocked diff (SE) | Gap |
|---|---|---|---|---|---|---|
| v1 (CLA-364) | A: Nov 8–Dec 2 (out of period) | 858 | +0.9 (0.7) | 986 | −0.6 (1.0) | 1.5 |
| v1 | B: Dec 3–14 | 647 | +1.4 (0.6) | 679 | −2.6 (1.2) | 4.0 |
| v1 | C: Dec 15–26 | 1,397 | +0.6 (0.6) | 1,525 | −3.2 (0.8) | 3.8 |
| v1 | All | 2,902 | +0.9 (0.4), Brier 0.085 | 3,190 | −2.2 (0.6), Brier 0.115 | 3.1 |
| **v2 (CLA-403)** | A | 768 | +1.1 (1.1) | 1,076 | −0.6 (0.9) | 1.7 |
| v2 | B | 631 | +1.1 (0.7) | 695 | −2.3 (1.1) | 3.4 |
| v2 | C | 1,280 | **+1.1 (0.6)** | 1,642 | −3.3 (0.9) | 4.4 |
| v2 | All | 2,679 | **+1.1 (0.5), Brier 0.081** | 3,413 | −2.2 (0.7), Brier 0.116 | 3.3 |

The v2 replay uses the 82–97¢ total NO band, so it does not benefit from the post-hoc 85¢ cut.

- v2 admits about 220 fewer legs than v1 (mostly spreads).
- It is better calibrated in the latest period (+1.1 against +0.6) and has a lower Brier score.
- Out of period (A), both rule sets have the right sign but are not significant (gap z ≈ 1.2). Most of November's blocks are standard YES legs, which were calibrated then; that is a compliance block, not an edge.

v2 by code:

| Code | n | Slates | Hit | Ask | diff | SE |
|---|---|---|---|---|---|---|
| A_NOCEIL (85–94¢) | 2,331 | 24 | 90.7% | 89.8% | +0.8 | 0.5 |
| A_PROT96 | 90 | 5 | 100% | 97.4% | +2.6 | 0.2 |
| A_TAIL (total NO 82–97¢) | 144 | 13 | 93.8% | 87.8% | +5.9 | 2.2 |
| A_TOTYES_BULK (85–94¢) | 109 | 12 | 88.1% | 89.2% | −1.1 | 3.1 |
| B_PROT (*PROT YES < 96¢) | 649 | 8 | 82.1% | 88.3% | **−6.1** | 0.5 |
| B_SPREAD | 219 | 16 | 81.3% | 85.7% | **−4.4** | 2.6 |
| B_STDYES | 1,072 | 28 | 88.3% | 89.0% | −0.7 | 0.7 |
| B_NCAAB | 503 | 13 | 86.7% | 89.4% | −2.7 | 1.0 |
| B_NOCEIL (< 85¢ or 95¢+) | 844 | 26 | 87.7% | 88.3% | −0.7 | 1.3 |

---

## 3. The v2 rule set

Rules are evaluated in order, and the first BLOCK wins. Every candidate leg writes a shadow row (section 6). Anything not mentioned keeps its CLA-364 definition.

### 3.1 Feature definitions (exact)

| Feature | Definition |
|---|---|
| `a`, `b` | Best ask and bid on the leg's own side, from the last quote at or before build time `T_b`. `T_b` must be at or before tip − 30 min, and the quote at most 120 min old. |
| `w` | `a − b`. Every leg needs `w ≤ 0.05` (CLA-125). Bulk legs (`NO_CEIL`, `TOTAL_YES`) need `w ≤ 0.03`. |
| `mid` | `(a + b)/2`. |
| `p_leg` | `mid`. For *PROT YES with `a < 0.96`: `mid − 0.06` (used only in shadow rows; such a leg is blocked). No research uplift may raise it above the mid. |
| `kappa` | `ln a / ln p_leg` (CLA-356). Higher is better. |
| `comp` | `PROT_YES`, `STD_YES` (banned), `NO_CEIL`, `TOTAL_NO` (game total or team total, NO side), `TOTAL_YES`, `SPREAD_NO`, `SPREAD_YES`, `ML_YES`, `OTHER`. A leg is classed by its series name (`TOTAL` / `TEAMTOTAL` / `SPREAD` / `WINMARGIN` / `GAME`), its side, and whether it is a player prop. |
| `g`, `u`, `lad`, `team` | Game key; unit (player, or `g|game` for game-level legs); ladder `g|player|stat|side`; player's team (needed for the NHL cap). |
| `game_level` | True for `TOTAL_*`, `SPREAD_*` and `ML_*`. |
| `yes_share` | YES legs ÷ all legs on the ticket. |
| `fill_ratio(rung, yes_share)` | Planning ratio of filled to posted, from section 2.4: 1.00 at 500x or below and 0.65 at 1000x when `yes_share ≤ 0.10`; 0.78 / 0.70 / 0.42 at 50x / 100x / 250x otherwise; undefined (unplannable) for YES-heavy tickets at 500x and above. |
| `posted_target` | `rung / fill_ratio × 1.05`. |
| `ē` | `Σ ln(p_leg/a) / ln(posted)`. |

### 3.2 Kalshi protected combos (100x, 250x, 500x, 1000x)

**Scope and standing orders. These are unchanged from CLA-364 and are hard blocks.**

- **K1.** Sports: NBA, NFL, NHL, NCAAF and MLB. NCAAB is BLOCK_NCAAB. Soccer, tennis, UFC and every other sport are BLOCK_SCOPE.
- **K2.** Protected Picks on, on every ticket.
- **K3.** Every YES player prop must be `*PROT`; a standard YES prop is BLOCK_YES_NOT_PROT.
- **K4.** Block any leg at `a ≥ 0.99` (BLOCK_NEAR_CERTAIN). Pregame only (BLOCK_LIVE).

**Admission bands:**

| Rule | Class | Admit | Block codes | Role |
|---|---|---|---|---|
| K5 | `PROT_YES` | `a ≥ 0.96`; NFL `a ≥ 0.97`; **at most 2 per ticket** | BLOCK_PROT_LT96 | Anchor |
| K6 | `NO_CEIL` | `0.85 ≤ a < 0.95`, `w ≤ 0.03` | BLOCK_NO_CEIL_TRAP (< 85¢), BLOCK_FILLER_95, BLOCK_BULK_WIDTH | Calibrated bulk |
| **K7a** | **`TOTAL_NO`** | **`0.85 ≤ a < 0.97`** | BLOCK_BAND | **Booster** |
| **K7b** | **`TOTAL_YES`** | `0.85 ≤ a < 0.95`, `w ≤ 0.03` | BLOCK_BAND, BLOCK_WIND, BLOCK_BULK_WIDTH | Bulk (no edge) |
| **K7c** | `SPREAD_NO`, `SPREAD_YES` | Never on live tickets | **SHADOW_SPREAD** | Shadow only |
| K7d | `ML_YES` (winning side) | `a ≥ 0.85` | BLOCK_ML_LT85 | Anchor |

**Sport gates (K8):**

- **NHL `TOTAL_NO`:** HOLD_GOALIES until both starters are confirmed (about 2:30 PM PT). The prior `0.925` (0.90 at a 6.5 close, 0.95 at 5.5) is **logged, not a block**. xG and referees are logged too.
- **NHL `TOTAL_YES`** at Over 1.5 / 2.5 team goals (typically 85–90¢ in the Dec 28 pool) follows K7b; there is no extra gate.
- **NFL and NCAAF `TOTAL_YES`, outdoors:** BLOCK_WIND if wind is 15 mph or more, or unknown (CLA-364 P5). `TOTAL_NO` is not affected.
- **NCAAF:** the line must be no more than 60 minutes old (BLOCK_STALE_LINE). At most 2 NCAAF legs per ticket.
- **MLB:** SHADOW_MLB until 2027 forward data exists.
- **NBA `TOTAL_NO`:** CLA-364's "line at least close + 18" rule is **dropped** in favour of the price band. Placed NBA total NO legs at 85¢+ went 41 of 43 at 87–95¢ asks, so the band already does the work. The close line is logged for F2.

**Independence and exposure:**

- **K9.**
  - One leg per unit `u` and one rung per ladder `lad`, as before.
  - **One game-level leg per game.**
  - Player legs per game: **NBA ≤ 6, NFL ≤ 3, NCAAF ≤ 2, MLB ≤ 3. NHL ≤ 1 per team**, so ≤ 2 per game.
- **K10 (replaced).** The solo-game requirement is removed. A `TOTAL_NO` booster may share its game with player legs, within K9.
- **K11.** If the safer rung on a player is at its exposure cap, switch to a different player. Never move to a tighter rung on the same player.
- **K12.**
  - Per-unit slate exposure ≤ max($10, 25% of the slate's total stake), across all tickets and waves.
  - A given *PROT anchor on at most 40% of tickets.
- **K13.** A leg already used on 2 or more tickets of the slate ranks after unused legs of equal κ.

**Assembly:**

- **K14 (replaced).** Rank admitted legs in this order:
  1. `TOTAL_NO` boosters;
  2. then anchors (≤ 2 *PROT, any ML);
  3. then bulk by κ, then `p_leg`, then ticker as the tie-break.

  Fill until `ln posted ≥ ln posted_target(rung, final yes_share)`.

  | Ticket type | Rungs | Posted target |
  |---|---|---|
  | NO-heavy (`yes_share ≤ 0.10`) | 100x / 250x / 500x | 105x / 263x / 525x |
  | NO-heavy | 1000x | about 1,615x |
  | YES-heavy | 100x / 250x | 150x / 625x |
  | YES-heavy | 500x and above | RUNG_UNPLANNABLE_YES_HEAVY |

  If the caps run out first, the result is RUNG_INFEASIBLE_UNDER_CAPS; never relax a cap.
- **K15 (replaced).**
  - `ē ≥ −0.14` (CLA-357), and the bulk width rule from K6/K7b.
  - **Drop `R ≥ 0.69`.** Report `R_mid` for information.
  - T1 from CLA-394 still applies: posted ≤ 1.25 × posted_target, so no surplus legs.
- **K16.** The pre-bet audit is unchanged from CLA-364:
  - an immutable quote snapshot;
  - an exact ticker:side duplicate check across the slate;
  - every rule green;
  - never `--skip-audit`;
  - fill verification afterwards against `data/real_kalshi_combos.jsonl` and `data/real_bets/`.

  It adds one post-fill field: fill ÷ posted, logged against `yes_share` (this feeds F3).

### 3.3 Dabble 16-leg slips (Blaine places them himself; the engine only proposes)

- **D1.** Exactly 16 legs. If fewer than 16 pass, propose no slip.
- **D2.** Core sports minus NCAAB. No soccer, tennis or UFC.
- **D3 (fixed).** Eligibility is independent of the Kalshi bands:
  - matching Kalshi `mid ≥ 0.95` and `w ≤ 0.05`;
  - no spreads;
  - YES player floors need `mid ≥ 0.96`.
- **D4.** Dabble probability `p_d = min(mid, 0.965)`. Rank by `p_d`, then ticker.
- **D5.** At most one leg per unit and two per game.
- **D6.** On NHL slates, finalise after the goalie and injury reports (about 2:30 PM PT).
- **D7.** Print `Π p_d` and `Σ(1 − p_d)`. At 16 legs and p_d = 0.965, that is **56.6% for 16/16** and 0.56 expected misses.

### 3.4 Pseudocode

```
for leg in pool:
    leg.comp = comp(leg); leg.dec = admit(leg)          # K1-K8, first block wins
    write_shadow_row(leg)
cand = [l for l in pool if l.dec starts with "ADMIT"]
sort cand by (booster first, anchors next, reuse>=2 last, -kappa, -p_leg, ticker)
target = posted_target(rung, yes_share=0)               # plan as NO-heavy
for l in cand:
    if ln_posted >= ln(target): break
    skip if unit used, ladder used, K9 per-game cap hit, unit $ cap hit (K11: next player),
         PROT anchors >= 2, NCAAF legs >= 2
    add l
recompute target with final yes_share; if None -> RUNG_UNPLANNABLE_YES_HEAVY
if ln_posted < ln(target) -> RUNG_INFEASIBLE_UNDER_CAPS
if ebar < -0.14 -> drop worst-kappa bulk leg, refill; else BUDGET_EBAR
audit (K16) -> ticket shadow row
```

The full port is in `CLA-403_scripts/cla403_rules.py` (`admit`, `build_rung`, `dabble16`). It is unexecuted. Its golden values are in the scripts README.

---

## 4. What the changes buy, in legs and dollars

**Worked NO-heavy ladder.** The leg mix is:

- 6 `TOTAL_NO` boosters from the Dec 28 pool;
- 2 *PROT anchors at 97¢ ask / 96.5¢ mid;
- NO ceilings at 91¢ ask / 90¢ mid, which is the typical 2¢ width.

Computed inline in jq; P(all) is at the mid, with no edge assumed.

| Rung | Posted target | Built posted | NO ceilings | Total legs | P(all legs) at mid | R_mid | Expected misses |
|---|---|---|---|---|---|---|---|
| 100x | 105x | 114x | 46 | 54 | 0.47% | 0.54 | 5.1 |
| 250x | 263x | 267x | 55 | 63 | 0.18% | 0.49 | 6.0 |
| 500x | 525x | 568x | 63 | 71 | 0.079% | 0.45 | 6.8 |
| 1000x | 1,575x* | 1,603x | 74 | 82 | 0.025% | 0.40 | 7.9 |

\*This planning run used 1.5 × 1.05. The rule's 0.65 ratio gives 1,615x.

- Under CLA-364's targets, the 500x rung would have needed 2,105x posted: about 14 more NO ceilings (ln(2,105/568)/ln(1/0.91) = 13.9), which costs a factor of about 4.4 in P(all) (0.90¹⁴ = 0.23).
- CLA-364 would also have marked the 1000x rung infeasible.
- Under the v2 per-game caps, 46–74 NO ceilings need at least 8–13 NBA games at 6 per game, or the NHL and NFL equivalents. The Dec 27 NO90 tickets drew 49–88 legs from 11 NBA games, which is 4.5–8 per game, so the NBA cap of 6 would have bound on the 500x and 1000x tickets.

**Dollar framing.** Value at mid per $1 staked (section 2.4) is a price measure, not a forecast:

- On a $5 ticket, the NO-only 250x structure is worth about **$2.45 at mid**.
- A *PROT-heavy 250x ticket is worth $0.60–0.95.
- A *PROT-heavy 1000x ticket is worth about $0.02.

The difference comes from the maker's price, not from the legs' accuracy. These are proposals pending Blaine's yes; the research-only hold stands.

---

## 5. Worked examples: Dec 28 prewarm pool (9:20 PM PT snapshot, GET-only, no results)

Applying K1–K8 to the 50 pool legs (Q10):

| Decision | Legs | Games |
|---|---|---|
| ADMIT_TOTAL_NO_BOOSTER | 6 | 6 |
| ADMIT_TOTAL_YES_BULK | 7 | 7 |
| SHADOW_SPREAD | 17 | 13 |
| BLOCK_WIDE (w > 5¢) | 11 | 6 |
| BLOCK_BAND | 7 | 5 |
| BLOCK_NEAR_CERTAIN | 1 | 1 |
| BLOCK_PROT_LT96 | 1 | 1 |

| Leg | a / b | Sharp p | Decision | Why |
|---|---|---|---|---|
| NHL EDM@WSH: NO Edmonton over 5.5 | 0.95 / 0.91 | 0.960 | **ADMIT booster**, after goalies | Team-total NO, in band. Width 4¢ is allowed for a booster but would fail the bulk rule. `p_leg` = 0.93, κ = 0.71. |
| NHL NSH@FLA: NO Nashville over 5.5 | 0.95 / 0.90 | 0.957 | **ADMIT booster** | Same; κ ≈ 0.65. |
| NHL SJ@WPG: NO San Jose over 5.5 | 0.95 / 0.90 | 0.944 | **ADMIT booster** | Same. |
| NHL VGK@MIN: NO Vegas over 5.5 | 0.93 / 0.91 | 0.953 | **ADMIT booster**, ranked first | Tightest quote: `p_leg` 0.92, κ = 0.87. |
| NFL NYG@DET: NO Over 70.5 | 0.93 / 0.92 | 0.931 | **ADMIT booster** | Game total NO; check wind is n/a (dome). κ = 0.93. |
| NCAAF ARMY@VT: NO Virginia Tech over 37.5 | 0.96 / 0.95 | 0.948 | **ADMIT booster**, after a line check under 60 min old | NCAAF counts toward the 2-leg cap. κ = 0.89. |
| NHL LA@VAN: YES Los Angeles over 1.5 | 0.90 / 0.86 | 0.908 | **BLOCK_BULK_WIDTH** (4¢) | Bulk legs need w ≤ 3¢. Five of the other six NHL team-total YES legs are 4–5¢ wide. Only VGK@MIN "Minnesota over 1.5" (0.85 / 0.82, 3¢) passes, and that game already has the Vegas booster. The NBA "NOP over 91.5" YES (0.95 / 0.92) fails the < 95¢ bulk band. |
| NHL SJ@WPG: YES Winnipeg over 1.5 | 0.87 / 0.82 | 0.895 | BLOCK (K9 game-level, and width) | SJ@WPG already holds the San Jose NO booster. One game-level leg per game. |
| NBA MIN@DEN: NO Minnesota wins by 20.5+ | 0.99 / 0.93 | 0.981 | BLOCK_NEAR_CERTAIN (also wide) | |
| 17 other spread legs (NBA, NHL, NCAAF) | various | | SHADOW_SPREAD | −4.4 pp on 219 placed spread legs. |
| The one *PROT YES floor under 96¢ | | | BLOCK_PROT_LT96 | |

Note on the jq summary (Q10): it applied the width check before the class check. So the "7 ADMIT_TOTAL_YES_BULK" count there used only the 5¢ width rule. Under the 3¢ bulk rule, only 1 of the 7 survives, and K9 then removes it.

**Result for the Dec 28 pool as it stands.**

- The booster layer is 6 legs from 6 games: Σ ln(1/a) = 0.354, worth about ×1.42 of posted multiplier.
- The pool has **no NO ceilings and no *PROT YES at 96¢+**. The prewarm pool does not build them.
- So no 100x+ ticket can be built from this file alone. The engine returns RUNG_INFEASIBLE_UNDER_CAPS and asks for a NO-ceiling pool (the production ceiling builder) at 85–94¢ with w ≤ 3¢.
- Nothing about this is a placement instruction.

**Exposure example (K11/K12).**

- The slate stake is $40: eight $5 tickets across two waves, so the unit cap is max($10, $10) = $10.
- The VGK@MIN Vegas booster may sit on 2 tickets.
- For tickets 3–8 the engine takes the next booster from another game (EDM, NSH, SJ, NYG@DET, VT). It never takes a tighter team-total rung on the same team (for example, NO Vegas over 4.5).

**Dabble example (D1–D7).**

- From the Dec 28 file alone, **8 legs from 6 games** are D3-eligible (mid ≥ 0.95, w ≤ 5¢, no spreads). They are all team totals: ARIZ over 9.5 YES (mid 0.985), NYG over 3.5 YES (0.975), CLE over 88.5 YES (0.96), PHX over 95.5 YES (0.955), VT over 37.5 NO (0.955), BOS over 134.5 NO and TOR over 132.5 NO (0.95), and ARMY over 9.5 YES (0.95).
- The two ARMY@VT legs and the two CLE@BOS legs use the 2-per-game cap.
- This shows why D3 must not reuse the Kalshi bands. CLA-364's port would have dropped ARIZ (99¢ ask) and the 97–98¢ legs.
- Eight is short of 16, so D1 gives "no slip".
- A 16-leg slip needs the ceiling pool: NO ceilings at 95–96¢ hit 96.3% (190 legs, Q4). At 16 legs and p_d = 0.965, the printout reads "16/16 = 56.6%, expected misses 0.56".

---

## 6. Shadow-output schema (`cla403.booster_engine.leg.v2` and `.ticket.v2`)

These are append-only JSONL files, one row per candidate per build. Proposed path: `research/claude_architect/reports/CLA-403_scripts/shadow/<slate>.jsonl`.

```json
{"schema":"cla403.booster_engine.leg.v2","slate":"2026-12-28","t_build":"2026-12-28T15:30:00-08:00",
 "tk":"KXNHLTEAMTOTAL-26DEC28VGKMIN-VGK6","sd":"no","sport":"nhl","series":"KXNHLTEAMTOTAL",
 "comp":"TOTAL_NO","game_level":true,"g":"26DEC28VGKMIN","u":"26DEC28VGKMIN|game","lad":"26DEC28VGKMIN|VGK|TEAMTOTAL|no","team":"VGK",
 "a":0.93,"b":0.91,"w":0.02,"size":null,"quote_age_min":null,"mid":0.92,"p_leg":0.92,"kappa":0.87,
 "sharp_p":0.953,"nhl_prior":0.925,"close_total":null,"goalies_confirmed":false,"wind_mph":null,"dome":null,"line_age_min":null,
 "decision":"HOLD_GOALIES","block_code":null,"rule_version":"v2","dabble_eligible":false,"p_dabble":null,"y":null}
```

```json
{"schema":"cla403.booster_engine.ticket.v2","slate":"2026-12-28","label":"SHADOW_250X_W1","rung":250,
 "yes_share":0.03,"fill_ratio_plan":1.0,"posted_target":262.5,"posted":267.0,"n_legs":63,"games":12,
 "max_player_legs_per_game":6,"game_level_legs":6,"prot_anchors":2,"R_mid":0.49,"ebar":-0.13,"exp_miss":6.0,"p_all_mid":0.0018,
 "unit_exposure_max_usd":10.0,"dup_of":null,"feasible":true,"why":null,
 "audit":{"protected_on":true,"ncaab_legs":0,"std_yes_legs":0,"prot_lt96":0,"near_certain":0,"spread_legs":0,"bulk_w_gt3":0},
 "post_fill":{"filled_mult":null,"fill_over_posted":null},"clean":null}
```

`y`, `clean` and `post_fill` stay null for slates dated December 27 or later until Blaine opens the holdout. `post_fill` may be filled from placer receipts; it carries no outcome.

---

## 7. Post-mortem audit (every graded slate, once results are allowed)

1. **Booster attribution.** For each of `TOTAL_NO`, `TOTAL_YES`, `SPREAD_*` (shadow) and `NO_CEIL`, report realised misses minus Σ(1 − mid), with the excess per 100 legs. Alert if `TOTAL_NO` runs worse than mid over 3 slates.
2. **Counterfactual blocks.** Grade every BLOCK and SHADOW row: hit − mid by code, date-clustered. Spread shadow rows are the F2 sample.
3. **Same-game dispersion.** Recompute Q6 per sport over a rolling 10 slates. If the NBA ratio rises above 1.3 with SE below 0.15, tighten the NBA cap to 4.
4. **Fill composition.** Log fill ÷ posted against `yes_share` and rung on every live ticket (F3).
5. **Exposure.** For each unit, report its dollars and the share of tickets it sank (CLA-298 measure).
6. **Dabble.** Report legs hit against Σ p_d, 16/16 against Π p_d, and the calibration of p_d in its 0.95–0.965 range.

---

## 8. Promotion criteria and forward tests

Nothing changes live tickets or Dabble slips until Blaine has seen this and says yes. Each test is paper-tested on single contracts first. The December 27+ holdout stays sealed until opened, one untouched holdout of at least 5 slates is kept aside, and Backtest 05 stays first.

| ID | Hypothesis | Test | Promote if |
|---|---|---|---|
| F1 | `TOTAL_NO` at 85–96¢ beats the mid | hit − mid, unique legs, clustered by date; ex-NCAAB; one per game | Forward t ≥ 3.0 on ≥ 300 legs over ≥ 10 slates, same sign in both halves. The 85¢ floor was set post hoc here, so F1 alone decides it. |
| F2 | Spreads stay below the mid (keeps SHADOW_SPREAD) | hit − mid on shadow spread rows | Re-admit only on forward t ≥ 3.0 *positive* over ≥ 150 legs |
| F3 | Two *PROT anchors do not move a NO-heavy ticket off the NO fill curve | Fill ÷ posted on live tickets Blaine asks for, grouped by `yes_share` (0, ≤ 0.05, ≤ 0.10, > 0.10) at the same rung | Median ratio ≥ 0.95 at `yes_share ≤ 0.05` over ≥ 6 tickets. Otherwise anchors move to separate tickets. No RFQs from research workers. |
| F4 | Relaxed per-game caps (NBA 6, NFL 3) cost no accuracy | Q6 ratio on forward slates | Ratio ≤ 1.15 with ≥ 100 games; otherwise revert to 3 per game |
| F5 | Dabble `p_d = min(mid, 0.965)` is calibrated | Slips 16/16 against Π p_d; legs against Σ p_d | Within 1 SE over ≥ 20 slips |
| F6 | v2 admitted beats v2 blocked | Section 2.6 gap, forward | t ≥ 3.0 over ≥ 10 slates |

**Multiple-testing ledger entries from this brief.** Q1 was a re-run, and Q10 classified a pool with no outcomes.

| Pass | Look | Counted |
|---|---|---|
| Q2 | Tail sub-classes, CLA-364 panel | 1 |
| Q3 | v1/v2 replay by period and code, wider panel | 1 |
| Q4 | 95¢+ band by class | 1 |
| Q5 | Total NO 80–84 against 85–96 (post-hoc cut) | 1 |
| Q6 | Same-game dispersion by sport | 1 |
| Q7 | Same-game legs conditional on total NO | 1 |
| Q8 | Total NO by series, band and NHL line | 1 |
| Q9 | Dec 27 fill ratio against composition | 1 |

That is 8 new looks, plus the F1–F6 forward tests when they run.

---

## 9. Limits and open items

1. **Overlap.** The two placed-leg panels share Dec 3–26. The total NO lead is not independent of CLA-298, CLA-381, CLA-388 or CLA-397, which found the same class from the same legs (+5.6 to +7.8 pp). This is one lead seen several times, not several leads.
2. **Selection.** These are builder-picked legs. Total NO "as picked" may differ from total NO at large.
3. **Ask only.** No bid on graded legs, so every edge here is against the ask.
4. **Fill curves come from one day (Dec 27)**, one NO-only family (4 tickets, all NBA) and no mixed tickets. F3 is the gate on K14.
5. **The dispersion SEs are rough approximations.** No permutation test was run.
6. **The Dec 28 pool has no NO ceilings**, so the worked rungs use a typical NO-ceiling quote (91¢ / 89–90¢), not real Dec 28 ceilings.
7. **The Python port is unexecuted.** It needs a parity run against `q3` and the Q10 counts (golden values in the scripts README) before anything relies on it.
8. **The NBA `TOTAL_NO` close + 18 rule was dropped** because the band already selects the legs. It was not tested against closing lines here (no close line on placed legs).
