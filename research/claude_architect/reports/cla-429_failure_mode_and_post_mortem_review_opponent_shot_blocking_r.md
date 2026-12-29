# CLA-429 — Failure-mode and post-mortem review: opponent shot-blocking rate (catalog item NHL-02)

**Worker 3, Claude Architect. Written Dec 27, 2026 (PT). Research / spec / prototype only.**

**Personas:** Devon (Builder) wrote the extracts, rules and prototype. Maya (Red-Team Auditor) did the audit passes marked **[Maya]**.

**Scope:** NHL is the catalog home of this stat. The NBA analogue is cited, not re-run (§6.4). No soccer, tennis, UFC or other sports.

**Holdout:** every game in every table is dated Dec 26, 2026 or earlier. No result for Dec 27 or later was opened.

**Data access:** no SQLite database was opened. The only inputs were JSONL extracts already on disk (§2.1).

**Tags:** **[M]** = measured in this brief from files listed in §12. **[C]** = cited from an earlier brief, with its ID. **[P]** = proposal, not tested.

---

## 1. Executive summary

**Question.** Did the opponent's shot-blocking rate cause any of our settled NHL ticket failures? Would a block-rate fix have raised ticket hit rates?

**Short answer: no.** The block index does not explain why NHL tickets lost. No veto, offset or cap built on it would have saved more than 4 of the 255 lost tickets that carry NHL legs, and every one of them throws away far more winning legs than misses. What actually kills NHL ticket-legs is the player's own team scoring in bursts, plus wave concentration on one team-game. Ticket size is the overriding cost: 129 of 255 lost tickets missed 6 or more legs.

Main measured facts **[M]** (259 graded tickets carrying 3,754 NHL ticket-legs, Oct 13 to Dec 26; 1,904 unique legs):

1. **NHL legs sit on their ask.** Priced NHL ticket-legs missed 425 times against 429.9 expected at the ask, on 2,925 legs. This matches CLA-295 **[C]**. There is no aggregate mispricing for a block feature to fix.
2. **The block index does not forecast what it should.** On the 308 team-games behind placed player legs, the as-of index (K 600) correlates −0.015 with the opponent's realised blocks and −0.018 with the player's own team goals. Realised opponent blocks average 13.3 per game for both high-block and low-block labels.
3. **One lean, and it fails walk-forward.** Placed points NO legs against high-block defences hit 89.9% against an 84.0c ask: +5.9 pp, game-clustered z 2.29, 248 unique legs in 53 games. Low-block legs were −1.3 pp.
   - The lean holds inside all three shots-allowed strata and pregame-only (+6.0 pp, z 1.72).
   - An expanding-date walk-forward shift improves Brier by only 0.0014 ± 0.0028 (z 0.5).
   - It is the largest of about 120 looks on this panel. The family-wise bar is about |z| 3.3, so it is not significant.
   - The same lean failed out-of-sample in CLA-335 (0 of 6 folds improve) **[C]**.
4. **Nothing at the 90%+ priority band.** Placed NHL player NO legs at 90c+ hit 94.2% (high block, n 103), 92.3% (low, n 156) and 95.5% (mid, n 111) against asks of about 92.4%. No label separates them (largest |z| 1.42).
5. **The miss mechanism is own-team goal bursts.**
   - 131 of 180 unique player NO misses (72.8%) came when the player's team scored 4 or more goals.
   - Points NO legs hit 99.4% when the team scored 0–1 goals, 91.9% at 2–3, 82.2% at 4 and 65.4% at 5 or more.
   - Miss rates by block label are flat, about 16–17% of unique placed player NO legs at every label (75 low, 54 high and 51 mid misses, on 447, 329 and 311 legs).
6. **Two-sided ticket counterfactuals (T1).** The broadest block veto (player NO legs against low-block defences) removes 157 missed ticket-legs, but also 955 winners. It rescues 4 tickets and touches 1 of the 4 winners.
   - At the unique-leg level, the vetoed legs under-hit their ask by only 0.7 pp.
   - On priced ticket-legs the set has 132 misses against 123.6 expected (+8.4). That small excess comes from leg reuse: one team-game, NSH on Dec 3, supplies 20 ticket-legs.
7. **The real NHL failure is wave concentration.**
   - 63 team-game player-NO clusters sat on more than 40% of a wave's tickets. They killed 175 tickets in total.
   - The worst six killers were NSH at CHI (Dec 3, 18 tickets), EDM vs WSH (Dec 3, 15), DET vs NYR and NYR vs DET (Dec 11, 14 and 10), COL vs SJS (Nov 28, 9) and SEA vs SJS (Nov 21, 7).
   - They span every block label: 3 leaky-low-block (S1), 2 high, 1 mid. The block label does not tell them apart.
   - Only 5 lost tickets died to a single NHL team-game alone, so no NHL-only cap could have changed much.

**Fixes proposed** (all shadow-only under the Dec 27 research hold; §8):

- **R1 — no block-rate veto, offset or ranking change.** Retire NHL-02 as a leg-selection input after four briefs (CLA-150, 240, 335, 429).
- **R2 — wave share lint.** A team-game player-NO cluster may sit on at most 40% of a wave's tickets. This shares the shape of CLA-410 R3/R4.
- **R3 — two WATCH labels logged on every NHL player NO leg, no action.** `H1_PTS_NO_HIGH_BLOCK_LEAN` and `S1_LEAKY_LOW_BLOCK_WATCH`, scored forward only after Blaine releases the holdout.
- **R4 — post-mortem miss class by own-team goals.** Any future opponent-defence claim must hold inside own-goal and shots-allowed strata before anyone acts on it.
- **R5 — route two non-block leads elsewhere.** Placed assists NO legs under-hit their ask by 7.2 pp (z −1.7, 13 games). In-game NHL ticket-legs show +12.8 excess misses on 182 legs.

**What this means for each priority:**

| Priority | Verdict |
|---|---|
| Protected star floors | Not engaged. No NHL Protected series exists (CLA-334 **[C]**), and no tight-quoted NHL YES floor at 85c+ exists (CLA-335 **[C]**). The `*PROT` rule is unaffected. |
| Right-tail breakouts | Null. Points YES against high-block defences: 14 legs, +7.4 ± 10.4 pp. |
| Tail-total and spread boosters | Null. Totals by game block index: n 14–29 per cell (§6.3). CLA-335 found nothing on 442 games **[C]**. |
| Dabble 16-leg | Do not use. CLA-150 found the wrong sign on 438 legs **[C]**. CLA-240 found 60.0% vs 64.8% for agreeing vs opposing legs **[C]**. |
| Combo multiplier efficiency | Vetoes cost multiplier for no accuracy. Each dropped leg at about 0.89 multiplies the payout by 0.89, while removing about 0.007 expected misses beyond its ask. |
| Pre-bet and post-mortem auditing | R2, R3 and R4 add shadow fields and a miss class (§9). |

---

## 2. Data, panels and timing guards

### 2.1 Sources [M]

| Source | Use |
|---|---|
| `research/claude_architect/reports/CLA-295_scripts/full_audit_graded.jsonl` | 568 graded Kalshi tickets with every leg: ticker, side, ask, outcome, game key, sport. Built by CLA-295 from `data/real_bets` receipts and the grading ledger. 259 of them carry NHL legs. |
| `CLA-240_scripts/stage_b_asof.jsonl` (`k == "td"`) | As-of defence for every NHL team before each date: block index (K 600 and K 1200), even-strength, last ten games, shots-allowed and attempts-allowed indices. All sums come from strictly earlier dates. |
| `CLA-240_scripts/box_lite.jsonl` | 493 NHL box scores, Oct 16 to Dec 26: final score, start time, per-player blocks and points. |
| `research/loss_autopsy/legs_all.jsonl`, `data/real_kalshi_combos.jsonl` | Placement time per combo ticket. Only fields named `placed`, `placed_at`, `placed_pt` and `created_time` were read; no settlement fields for any sealed date. |
| `CLA-240_scripts/kl240.jsonl` | 2,435 tracked Kalshi points legs, Dec 3–26, with ask, bid and outcome. This is the universe for the "passed winners" side (U1). |
| `research/discovery/niche_micro_stats_catalog.md` (NHL-02) | Feature definition and intended pipelines ("Blow-Up Veto; Dabble 16-leg prop edge"). |

### 2.2 Measure quality [C] [Maya]

- **The block index is a weak signal.** A defence's block rate persists at only r 0.16 from game to game. Team spread is about ±1.3 points around a 24.2% league rate (CLA-150).
- **It is largely a shots-allowed proxy.** It correlates −0.57 with shots allowed, which production already uses (`models/v2/nhl/v3_features.py:53`, CLA-150).
- **K = 1200 is the better-calibrated version.** It is calibrated at slope 0.93 against 0.72 for K = 600. Labels in this brief stay on the frozen K-600 cuts so they match CLA-150, 240 and 335 (CLA-240).
- **Teammate blocks are excluded.** 8.3% of play-by-play `blocked-shot` events are teammate blocks; the CLA-240 index excludes them.
- **Stale window.** Play-by-play ends Dec 22, so as-of rows for Dec 23–26 carry the Dec 22 block state. Shots allowed is box-updated.
- **[Maya] Join check.** 3,492 of the 3,754 NHL ticket-legs joined to an opponent defence row. All 262 that did not are game totals (`KXNHLTOTAL`), which have no single opponent. 3,502 joined to a box game.

### 2.3 The placed panel [M]

| Quantity | Value |
|---|---|
| Graded tickets with at least one NHL leg | 259 (4 won) |
| Ticket legs: mean / median | 35.5 / 32 (NHL legs per ticket: 14.5) |
| Misses per ticket, all sports | mean 5.71. Distribution over the 255 lost tickets: 1 miss 10, 2 misses 23, 3 misses 21, 4 misses 43, 5 misses 29, 6+ misses 129 |
| NHL ticket-legs | 3,754 (3,715 hit or miss, 39 void); 1,904 unique tickers |
| Priced (ask on receipt) | 2,925 ticket-legs |
| Game dates | Oct 13 to Dec 26 (41 dates) |
| Most reused legs | McDavid points NO, Dec 3 (13 tickets, missed); Quinn and Dahlin points NO, Dec 3 (12 each, hit); O'Reilly points NO, Dec 3 (12, missed) |

**[Maya] The mid field is not usable here.** The audit's `m` field equals `a` on every NHL row (0 of 2,949 differ), so mid-anchored comparisons are not possible on this panel. The universe check (U1) uses (ask + bid) / 2 from `kl240.jsonl` instead.

### 2.4 Timing guards

- **As-of features only.** Each defence feature is read on the game date from sums over strictly earlier dates. No in-game or post-game value enters a pre-bet field.
- **Pregame flag.** A leg counts as pregame when the ticket's first placement epoch is before the box `start` epoch. 2,109 ticket-legs are pregame, 215 in-game and 1,391 unknown (no placement time on file). Cells are reported for all legs and for pregame-only.
- **Dating.** Placed legs are dated by the game date in the ticker, not by the ticket's slate date. This is the CLA-295 leak trap.
- **Post-mortem fields are graded only.** Own goals and realised opponent blocks are used only to classify misses (§4.3, §5.4), never as predictors.

---

## 3. Failure inventory: what actually killed NHL ticket-legs

### 3.1 Misses above the ask by series and side (A1, priced ticket-legs) [M]

| Series / side | Priced legs | Hit | Mean ask | Misses above ask |
|---|---|---|---|---|
| Assists NO (`KXNHLAST`) | 226 | 82.3% | 91.5% | **+20.9** |
| In-game (any series; overlaps the rows below) | 182 | — | — | **+12.8** |
| Spread NO | 150 | 77.3% | 83.1% | **+8.6** |
| Moneyline YES | 22 | 54.5% | 71.9% | +3.8 |
| Totals NO (under) | 132 | 84.8% | 85.2% | +0.5 |
| Team totals | 23 | — | — | +0.6 |
| Totals YES (over) | 95 | 90.5% | 85.1% | −5.2 |
| Points YES | 61 | 67.2% | 61.3% | −3.6 |
| Goals NO | 626 | 91.4% | 89.6% | −10.9 |
| Points NO | 1,583 | 85.3% | 84.1% | −19.0 |
| **All NHL** | 2,925 | | | **−4.9** |

Points NO and goals NO, the series where the block story would act, beat their asks in aggregate. The cells that under-hit (assists NO, spread NO, in-game legs) have no block mechanism behind them. Section 4 confirms that: assists NO under-hits at every block label.

### 3.2 Team-games that killed the most tickets (K1) [M]

Player NO legs (points, goals, assists) grouped by game date and team. "Tickets killed" means tickets on which at least one leg of the group missed.

| Team-game | Opponent (K-600 index, shots-allowed index) | Label | Own goals | Ticket-legs | Missed ticket-legs | Tickets killed | Players missed |
|---|---|---|---|---|---|---|---|
| Dec 3 NSH | CHI (0.891, 1.075) | S1 low | 6 | 20 | 20 | **18** | 4 |
| Dec 3 EDM | WSH (1.100, 0.977) | high | 4 | 26 | 15 | **15** | 3 |
| Dec 11 DET | NYR (1.001, 1.022) | mid | 4 | 78 | 22 | **14** | 4 |
| Dec 11 NYR | DET (1.061, 0.944) | high | 5 | 58 | 16 | 10 | 3 |
| Nov 28 COL | SJS (0.901, 1.086) | S1 low | 6 | 23 | 10 | 9 | 4 |
| Nov 21 SEA | SJS (0.903, 1.083) | S1 low | 3 | 51 | 7 | 7 | 1 |
| Dec 21 VAN | UTA (1.028, 0.954) | high | 5 | 38 | 7 | 7 | 3 |
| Nov 21 SJS | SEA (1.000, 1.065) | mid | 4 | 24 | 9 | 6 | 2 |
| Dec 3 SEA | DAL (1.061, 0.923) | high | 4 | 15 | 6 | 6 | 1 |
| Dec 8 SJS | SEA (0.978, 1.061) | S1 low | 5 | 48 | 11 | 6 | 7 |
| Dec 21 STL | FLA (0.901, 0.962) | low | 7 | 29 | 11 | 6 | 5 |

In ten of these eleven team-games the player's own team scored 4 or more goals (SEA on Nov 21 scored 3). The block labels are spread across low, mid and high. This is the same picture as CLA-410's NFL QB-bust clusters **[C]**: a team-game outcome, carried on most of a wave, sinks every ticket it sits on.

---

## 4. The topic: did opponent shot-blocking cause failures?

### 4.1 Placed unique legs by opponent block label (L1; ask-based, game-clustered) [M]

| Cell | n | Games | Hit | Ask | Hit − ask (pp) | Clustered SE | z |
|---|---|---|---|---|---|---|---|
| Points NO, high block | 248 | 53 | 89.9% | 84.0% | **+5.9** | 2.6 | **2.29** |
| Points NO, mid | 246 | 59 | 86.2% | 85.2% | +1.0 | 2.3 | 0.45 |
| Points NO, low | 321 | 58 | 83.8% | 85.1% | −1.3 | 2.8 | −0.45 |
| Points NO, S1 (low and leaky) | 214 | 41 | 83.2% | 84.9% | −1.8 | 3.5 | −0.49 |
| Goals NO, high | 63 | 13 | 88.9% | 89.8% | −0.9 | 3.3 | −0.27 |
| Goals NO, mid | 50 | 13 | 90.0% | 88.2% | +1.8 | 3.9 | 0.46 |
| Goals NO, low | 90 | 15 | 94.4% | 89.9% | +4.6 | 2.5 | 1.84 |
| Assists NO, high | 18 | 8 | 88.9% | 90.1% | −1.2 | 6.3 | −0.20 |
| Assists NO, mid | 15 | 4 | 80.0% | 91.1% | −11.1 | 11.7 | −0.95 |
| Assists NO, low | 36 | 8 | 83.3% | 91.9% | −8.6 | 3.2 | −2.68 |
| Points YES, high | 14 | 8 | 64.3% | 56.9% | +7.4 | 10.4 | 0.71 |
| Points YES, low | 17 | 10 | 70.6% | 61.6% | +8.9 | 9.8 | 0.91 |
| Spread NO, high / mid / low | 23 / 22 / 31 | 21 / 19 / 28 | 69.6 / 81.8 / 77.4% | 82.4 / 82.9 / 80.8% | −12.8 / −1.0 / −3.4 | 10.2 / 8.7 / 7.0 | −1.26 / −0.12 / −0.48 |
| **All unique priced legs with a defence row** | 1,246 | 162 | 85.0% | 84.4% | +0.6 | 1.2 | 0.46 |

**[Maya] The cells don't line up with any block mechanism.**

- The physical story is that high-block defences suppress shots and so points, which should lift NO legs. Points NO agrees with that.
- Goals NO says the opposite: low-block defences are the ones that over-hit, at +4.6.
- Assists NO under-hits at every label, so its low-block −8.6 is a series effect, not a block effect. It also rests on only 8 games, where a clustered SE from 8 clusters is not reliable.
- On the unique panel the low-block veto set (points, goals and assists combined) is −0.7 pp against its ask. That is nothing.

### 4.2 Double sort: block label inside shots-allowed strata (points NO) [M]

Shots-allowed tercile cuts: `sfa < 0.98`, `0.98 ≤ sfa < 1.02`, `sfa ≥ 1.02`.

| Shots-allowed stratum | High block | Mid block | Low block |
|---|---|---|---|
| Low (`sfa < 0.98`) | +5.2 (n 158, 35 g) | +5.3 (83, 20 g) | −3.0 (52, 12 g) |
| Mid | +6.3 (79, 19 g) | −8.7 (74, 21 g) | +2.3 (55, 11 g) |
| High (`sfa ≥ 1.02`) | +12.5 (11, 3 g) | +5.1 (89, 22 g) | −1.8 (214, 41 g) |

High beats low inside every stratum, so the points NO lean is not simply shots allowed in disguise. This is the one way the lean differs from CLA-150's star points 1+ gap. However, the middle row is not monotone (mid-block −8.7), and two cells rest on 3 and 12 games.

### 4.3 Mechanism: what the block index forecasts on this panel (M1, M2) [M]

These checks use 308 unique team-games behind placed player legs.

| Check | Result |
|---|---|
| corr(as-of K-600 index, opponent's realised blocks that game) | −0.015 |
| corr(as-of index, player team's own goals) | −0.018 |
| corr(shots-allowed index, own goals) | +0.075 |
| Realised opponent blocks per game, high / mid / low label | 13.3 / 13.6 / 13.3 |
| Own goals per game, high / mid / low | 3.12 / 3.41 / 3.29 |
| Share of points NO legs whose team scored 4+, high / mid / low | 43.5% / 42.7% / 40.2% |

Points NO hit rate by own goals and label. These are ex-post strata, a decomposition only, not a rule:

| Own goals | High | Mid | Low |
|---|---|---|---|
| 0–1 | 100% (43) | 100% (41) | 100% (61) |
| 2–3 | 96.9% (97) | 91.0% (100) | 91.6% (131) |
| 4+ | 79.6% (108) | 76.2% (105) | 68.2% (129) |

On this panel the index does not forecast blocks, goals or shot suppression. The +5.9 lean therefore lives inside the "who got the points when the team scored" stratum: given 4+ own goals, high-block NO legs survived 11 pp more often. No pre-game mechanism in the block data accounts for that. Two candidate explanations exist:

- **Player selection.** Which players we placed against which defences may differ by label.
- **Noise.** 53 games, about 120 looks.

Neither is a block effect, and §4.4 shows the lean does not survive walk-forward.

### 4.4 Stability by date block (points NO, hit − ask in pp) [M]

| Date block | High | Mid | Low |
|---|---|---|---|
| Oct 13 – Nov 24 | −1.1 (31 legs, 7 games) | −3.1 (31, 8) | −0.0 (44, 8) |
| Nov 25 – Dec 9 | +7.1 (174, 33) | +0.5 (165, 36) | −0.6 (225, 38) |
| Dec 10 – Dec 26 | +5.8 (43, 13) | +5.2 (50, 15) | −5.1 (52, 12) |

The high-minus-low gap goes −1.1, +7.7 and +10.9 across the three blocks. It is concentrated in the busy Nov 25 – Dec 9 window, which is also when leg reuse peaked.

**[Maya]** CLA-240 found the opposite on the forward day: S1 low-block points NO legs went 19 of 19 on Dec 26 **[C]**. This sign drift across briefs is why the label stays at WATCH.

---

## 5. Two-sided counterfactuals

### 5.1 Ticket rescue: veto the flagged legs (T1) [M]

A ticket is "rescued" if every one of its misses, across all sports, is a vetoed leg. The cost side counts winning legs removed and winning tickets touched. Expected misses use the ask on priced legs.

| Rule | Ticket-legs vetoed (unique) | Misses removed | Winners removed | Expected misses at ask (priced; actual) | Tickets touched | Rescued | Down to one miss | Winners touched |
|---|---|---|---|---|---|---|---|---|
| A: player NO vs low block | 1,112 (553) | 157 | 955 | 123.6 (941; 132) | 155 | **4** | 19 | 1 |
| B: player NO vs S1 leaky low block | 828 (384) | 111 | 717 | 92.5 (731; 101) | 144 | 3 | 20 | 1 |
| C: assists NO vs low block | 125 (45) | 18 | 107 | 9.4 (113; 18) | 36 | 0 | 10 | 0 |
| D: points YES vs high block | 36 (24) | 16 | 20 | 6.4 (15; 6) | 15 | 0 | 10 | 0 |
| E: totals YES (over) when game block index ≥ 1.015 | 31 (16) | 3 | 28 | 4.0 (29; 3) | 22 | 0 | 10 | 0 |
| F: totals NO (under) when game block index < 0.985 | 48 (26) | 9 | 39 | 6.3 (39; 9) | 32 | 0 | 11 | 0 |
| G: points NO vs any non-high block (the mirror of the H1 lean) | 1,135 (595) | 186 | 949 | 165.0 (1,062; 171) | 124 | **7** | 22 | 2 |

The four tickets rule A rescues, each with exactly the missed legs shown:

| Slate | Legs | Missed legs (opponent K-600 index) |
|---|---|---|
| Nov 28 | 21 | COL B. Nelson points NO (SJS 0.901) |
| Nov 28 | 25 | COL A. Lehkonen points NO (SJS 0.901) |
| Dec 3 | 24 | NYR A. Fox (0.891) and WSH C. Hutson (0.978) points NO |
| Dec 16 | 19 | COL N. Roy points NO (0.948) |

Rule G's extra three rescues are a 47-leg ticket and two Nov 21 tickets (the CBJ and SEA/SJS points NO misses). All of them depend on removing every NHL leg against a non-high defence on the ticket.

**Verdict.** A rule that drops 950 winners to save 4–7 tickets out of 255 is a multiplier loss, not an accuracy gain. The rescued tickets would also have paid less: every dropped leg at about 0.89 multiplies the payout by about 0.89. The ticket-leg excess in rule A (+8.4 misses on 941 priced legs) comes from reuse of a few team-games. On unique legs the same set is −0.7 pp against its ask (§4.1).

### 5.2 Passed winners: the universe we did not place (U1, tracked Kalshi points NO, Dec 3–26) [M]

The mid here is (ask + bid) / 2 from `kl240.jsonl`.

| Band / label | Passed (not placed) | Placed |
|---|---|---|
| 90c+, high | 172 legs, 94.8% vs mid 91.6 (**+3.1**), 9 misses | 11 legs, 100% vs 90.1 |
| 90c+, mid | 258, 92.2% vs 90.7 (+1.5), 20 misses | 28, 96.4% vs 90.5 |
| 90c+, low | 214, 86.9% vs 90.6 (**−3.7**), 28 misses | 39, 89.7% vs 90.5 (−0.7) |
| 85–90c, high | 128, 89.1% vs 85.8 (+3.2) | 38, 84.2% vs 86.3 (−2.1) |
| 85–90c, mid | 140, 81.4% vs 86.1 (−4.7) | 30, 90.0% vs 86.2 (+3.8) |
| 85–90c, low | 125, 88.8% vs 86.3 (+2.5) | 54, 83.3% vs 86.8 (−3.5) |

At 90c+ the passed universe repeats CLA-150's lean: high-block +3.1 and low-block −3.7. A selector that swapped toward high-block 90c+ points NO legs would have found 163 hits in 172 passed legs. That is the "passed winners" side of the ledger.

At 85–90c the label does not order outcomes at all (mid −4.7, low +2.5).

CLA-335 already ran this as a three-fold walk-forward at 85c+ and 90c+ on the same universe: 0 of 6 folds improved Brier **[C]**. The Dec 26 forward day went the other way (S1 19 of 19, CLA-240 **[C]**). There is no promotable selector.

### 5.3 Concentration caps (C1 within ticket, W2 across a wave) [M]

**Within-ticket same-team stacks.** This counts groups of player NO legs on the same team-game inside one ticket.

| Legs in group | High: all hit vs product of asks | Mid | Low |
|---|---|---|---|
| 1 | 86.9% vs 82.2% (214) | 86.1% vs 82.8% (201) | 85.8% vs 83.6% (197) |
| 2 | 82.0% vs 73.0% (122) | 80.8% vs 70.1% (78) | 66.3% vs 71.5% (80) |
| 3 | 59.5% vs 66.7% (37) | 54.2% vs 67.4% (24) | 67.3% vs 64.1% (49) |
| 4+ | 52.5% vs 51.9% (40) | 45.7% vs 52.9% (46) | 48.6% vs 52.3% (72) |

Pairs survive well above the product of their asks, which is CLA-335's positive teammate correlation of 0.13 **[C]**. Within-ticket caps therefore lower a ticket's hit chance for a given multiplier.

| Within-ticket cap | Legs dropped | Misses / winners dropped | Expected misses dropped | Rescued |
|---|---|---|---|---|
| At most 1 same-team player NO leg (keep the highest ask) | 1,598 | 224 / 1,374 | 165.8 | 4 |
| At most 1, only when the opponent is S1 | 505 | 51 / 454 | 53.4 | 1 |
| At most 2 | 895 | 114 / 781 | 89.2 | 0 |

**Not recommended.**

**Across-wave share.** This is the share of a slate's tickets carrying a team-game player-NO cluster, over 301 clusters.

- 63 clusters sat on more than 40% of a wave of 5 or more tickets. 37 of them (58.7%) killed at least one ticket, 175 ticket kills in total.
- Clusters at or under 40% killed at a 37.8% rate.
- Among the over-40% clusters, S1 opponents killed 15 of 21 (71%) and the rest killed 22 of 42 (52%). Both rates are high, so this is a share effect first.

Rescue bound: of the 255 lost tickets, only 33 lost on NHL legs alone, and only 5 died to a single NHL team-game alone. Those were COL Nov 28 (2), DET Dec 11, NYI Dec 15 and COL Dec 16. A wave cap therefore cannot raise the expected number of winning tickets much. What it can do is lower how many tickets one team-game kills at once. That raises the chance at least one ticket in a wave survives without changing per-leg accuracy, which is the CLA-410 R3 argument **[C]**.

### 5.4 Post-mortem miss attribution (PM1) [M]

There are 180 unique player NO misses (379 ticket-leg misses).

| Class (own-team goals) | Points NO | Goals NO | Assists NO | Total |
|---|---|---|---|---|
| A: burst, 4+ goals | 98 (202 ticket-legs) | 26 (59) | 7 (26) | **131 (72.8%)** |
| B: normal, 2–3 goals | 29 (54) | 12 (20) | 7 (17) | 48 |
| C: low, 0–1 goals | 1 (1) | 0 | 0 | 1 |

Split another way, 75 of the misses came against low-block opponents, 54 against high and 51 against mid. By realised opponent blocks, 70 came in games where the opponent blocked 11 or fewer shots and 108 in games with 12 or more.

---

## 6. Walk-forward, calibration and Brier

### 6.1 Expanding-date walk-forward on placed unique legs (WF1) [M]

Each test date uses a logit shift fitted only on flagged legs from earlier dates, with at least 20 needed. Brier is compared with the ask; standard errors are clustered by game.

| Flag / series | Test legs (shifted) | Hit | Ask | Brier, ask | Brier, walk-forward | ΔBrier ×10⁴ (SE) | Last shift (logit) |
|---|---|---|---|---|---|---|---|
| High block (K 600), points NO | 248 (217) | 89.9% | 84.0% | 0.0894 | 0.0880 | −14 (28) | +0.45 |
| High block (K 1200 ≥ 1.015), points NO | 317 (270) | 90.5% | 84.6% | 0.0841 | 0.0819 | −22 (27) | +0.48 |
| High block, all player NO | 329 (292) | 89.7% | 85.5% | 0.0920 | 0.0917 | −3 (18) | +0.33 |
| Low block, all player NO | 447 (396) | 85.9% | 86.6% | 0.1137 | 0.1142 | +5 (7) | −0.10 |
| Low block, assists NO | 36 (13) | 83.3% | 91.9% | 0.1480 | 0.1545 | +65 (125) | −1.07 |

No flag clears z 1. The best, K-1200 high block on points NO, reaches z 0.8. The low-block assists shift makes Brier worse out of sample.

### 6.2 Calibration of unique placed player NO legs by ask band and label (CAL1) [M]

| Ask band | High: hit vs ask (n, Brier) | Mid | Low |
|---|---|---|---|
| < 80c | 82.3 vs 74.5 (62, 0.145) | 71.2 vs 72.9 (52, 0.213) | 64.4 vs 73.6 (59, 0.232) |
| 80–85c | 86.0 vs 81.7 (57, 0.122) | 78.3 vs 82.3 (46, 0.169) | 86.7 vs 82.5 (75, 0.117) |
| 85–90c | 91.4 vs 87.1 (105, 0.081) | 88.9 vs 87.0 (99, 0.099) | 87.0 vs 87.4 (154, 0.113) |
| 90–95c | 95.6 vs 91.9 (90, 0.045) | 93.8 vs 91.8 (97, 0.058) | 92.6 vs 92.0 (135, 0.069) |
| 95c+ | 86.7 vs 95.4 (15, 0.124) | 100 vs 95.6 (17, 0.002) | 91.7 vs 95.7 (24, 0.079) |
| **All** | 1,087 legs, 114 games: hit 87.2% vs ask 86.1%, Brier 0.1063 | | |

**[Maya]** The z of 26.6 that the program printed for the 95c+ mid cell is an artefact: it has 100% hits and so almost no residual variance across 9 games. It is not reported as evidence.

In the 90%+ priority band no label is separated from the others; the largest |z| is 1.5 (high, 90–95c).

### 6.3 Totals by game block index (mean of both teams' K-1200 index) [M]

| Side / game-block tercile | n (games) | Hit | Ask |
|---|---|---|---|
| Under (NO), high (≥ 1.015) | 20 (16) | 90.0% | 84.6% |
| Under, mid | 29 (25) | 82.8% | 84.4% |
| Under, low (< 0.985) | 23 (16) | 73.9% | 83.8% |
| Over (YES), high | 16 (14) | 87.5% | 84.4% |
| Over, mid | 25 (18) | 88.0% | 83.2% |
| Over, low | 14 (11) | 92.9% | 85.7% |

The direction is physical: low-block games score more, so unders lose and overs win. But the cells are tiny, and CLA-335 found game block index null on mean, 8+ goals and margin over 442 games **[C]**. Log only. No booster rule.

### 6.4 NBA analogue and Dabble [C]

- **NBA.** Opponent blocks per two-point attempt (r 0.10 game to game) is null on real 90c+ points and rebounds legs (CLA-150). Not re-run here, because the placed NBA failure modes are already attributed to `*PROT` under 96c and same-game stacking (CLA-295, CLA-394).
- **Dabble.** Real Dabble NHL legs (438) show the wrong sign (CLA-150). Dabble shots legs agreeing with the block lean hit 60.0% against 64.8% for those opposing it (n 45 and 54, CLA-240). The block index must not enter the 16-leg Dabble ranking.

---

## 7. Exact feature definitions (as coded in the jq passes and `cla429_block_postmortem.py`)

| Feature | Definition |
|---|---|
| `opp_block_idx_k600` | `((bk + 600·b_lg) / (af + 600)) / b_lg` for the leg's opponent. `bk` is opponent blocks of shots against it, `af` is opposing shot attempts faced, and `b_lg = lg.bk / lg.af`. All sums come from play-by-play games strictly before the game date, with teammate blocks excluded (CLA-240 `stage_b_asof`, `f.idx`). |
| `opp_block_idx_k1200` | Same with K = 1200 (`f.idx_cal`). |
| `opp_shots_allowed_idx` | `((sf + sfb + 10·s_lg) / (n + nb + 10)) / s_lg`, including box-only games (`f.sfa`). |
| `block_label` | `LOW_BLOCK` if K600 < 0.981; `HIGH_BLOCK` if K600 ≥ 1.027; `MID_BLOCK` otherwise; `THIN_OR_NONE` if fewer than 10 prior play-by-play games or no row. These are the frozen CLA-150 cuts; never refit on placed data. |
| `s1_leaky` | `LOW_BLOCK and opp_shots_allowed_idx ≥ 1.020`. |
| `game_block_idx` | Mean of both teams' K-1200 index (totals only). |
| `cluster_id` | `game_date + "|" + team + "|player_no"`, for `KXNHLPTS`, `KXNHLGOAL` and `KXNHLAST` NO legs. |
| `wave_share` | Distinct tickets on the slate carrying the cluster ÷ distinct tickets on the slate. Flag when the slate has ≥ 5 tickets and the share is > 0.40. **As measured (§5.3), the denominator was NHL-carrying tickets only** (Dec 3: 29, against 30 tickets in all sports; Dec 11: 18 and 18). The production spec should use all tickets in the wave, across all sports. That lowers shares slightly (NSH Dec 3: 18/30 = 60% instead of 62%) and does not change which top killers breach 40% (§13). |
| Ticker parse | Game key = ticker segment 2; date = `"20"+gk[0:2]+"-"+month(gk[2:5])+"-"+gk[5:7]`; teams = the unique split of `gk[7:]` into two Kalshi codes. Leg team = the longer team code that prefixes segment 3. Map `LA→LAK`, `NJ→NJD`, `SJ→SJS`, `TB→TBL`. |
| `miss_class` (post-mortem only) | `A_OWN_GOAL_BURST_4PLUS` if the leg team scored ≥ 4; `B_NORMAL_SCORING_2_3` if 2–3; `C_LOW_SCORING_0_1` otherwise. Also logged: `opp_realized_blocks` (the opponent's box `blockedShots` sum). |

---

## 8. Fixes that would have raised ticket hit rates (proposed rules) [P]

| ID | Rule | Evidence | Expected effect | Status |
|---|---|---|---|---|
| **R1** | No block-rate veto, offset or ranking input for NHL Kalshi legs, NHL totals or Dabble. Retire NHL-02 from leg selection. | §4.1, §5.1, §6.1; CLA-150, 240, 335 | Avoids dropping about 950 winners per 157 misses. Zero accuracy cost. | Recommend now (no code change needed) |
| **R2** | Wave lint: a team-game player-NO cluster sits on at most 40% of a slate's tickets (when the slate has ≥ 5 tickets). On breach, rotate the cluster out of the excess tickets in favour of a different team-game, never a tighter rung on the same player. | §3.2, §5.3: 63 over-share clusters killed 175 tickets; the top six killers each sat on 59% or more of their wave | Per-leg accuracy unchanged. Fewer simultaneous kills; raises P(at least one ticket in a wave survives). | Shadow lint; needs Blaine's yes |
| **R3** | Log `H1_PTS_NO_HIGH_BLOCK_LEAN` and `S1_LEAKY_LOW_BLOCK_WATCH` on every NHL player NO leg; `action = LOG_ONLY`. | §4.1 (+5.9, z 2.29), §6.1 (walk-forward z 0.5), CLA-240 Dec 26 S1 19/19 | None until promoted | Shadow |
| **R4** | Post-mortem: classify every NHL player NO miss by own-goal class. Any opponent-defence claim must hold inside own-goal and shots-allowed strata before it is acted on. | §4.3, §5.4: 72.8% of misses are class A | Stops repeat briefs crediting goal bursts to defence proxies | Post-mortem tooling (research) |
| **R5** | Route two non-block leads to their own briefs: assists NO under-hit (69 unique legs, 84.1% vs 91.3% ask, −7.2 pp, z −1.7, 13 games, Dec 8–22), and NHL in-game ticket-legs (+12.8 excess misses on 182 priced legs). | §3.1 | Unknown | Log |

### 8.1 What each priority gets

- **Protected star floors.** Nothing to change. NHL has no Protected series, and `*PROT` YES stays mandatory where it applies. No NHL YES player floor at 85c+ is tight-quoted (CLA-335 **[C]**).
- **Right-tail breakouts.** No block signal (points YES high/low +7.4 / +8.9, z < 1).
- **Tail-total and spread boosters.** No block-based booster filter. The existing goalie / xG / referee screens for NHL NO Over 9.5 are untouched.
- **Dabble 16-leg.** Exclude the block index from ranking (wrong sign twice).
- **Combo multiplier efficiency.** R1 avoids multiplier waste. R2 changes which tickets carry a cluster, not how many legs they hold.
- **Pre-bet and post-mortem audit.** R2 lint, R3 labels and R4 class (§9).

---

## 9. Implementation spec

### 9.1 Pseudocode (Python-style; `CLA-429_scripts/cla429_block_postmortem.py` is the unexecuted port, with `--selftest`)

```python
# Pre-bet shadow pass (GET-free; reads only on-disk as-of state)
td = load_asof("CLA-240_scripts/stage_b_asof.jsonl")        # {(date, team): features}, strictly prior dates
for leg in candidate_or_placed_legs:                        # {ticket, slate_date, market_ticker, side, ask}
    p = parse_ticker(leg.market_ticker)                     # series, game date, away, home, team, opp
    f = td.get((p.gd, p.opp))
    lab = label(f)                                          # frozen 0.981 / 1.027 cuts; THIN if n < 10
    s1 = lab == "LOW_BLOCK" and f.sfa >= 1.020
    flags = []
    if p.ser == "KXNHLPTS" and leg.side == "no" and lab == "HIGH_BLOCK": flags.append("H1_PTS_NO_HIGH_BLOCK_LEAN")
    if p.ser in PLAYER_SERIES and leg.side == "no" and s1:              flags.append("S1_LEAKY_LOW_BLOCK_WATCH")
    if p.ser == "KXNHLAST" and leg.side == "no":                        flags.append("AST_NO_UNDERHIT_WATCH")
    emit(row(schema="cla429.nhl02.block_postmortem.v1", ..., flags=flags, action="LOG_ONLY"))

# R2 wave lint (per slate)
for (slate, cluster_id), tickets_with_cluster in clusters:
    share = len(tickets_with_cluster) / len(tickets_on_slate[slate])
    if len(tickets_on_slate[slate]) >= 5 and share > 0.40:
        emit(lint(flag="R2_WAVE_CLUSTER_OVER_40PCT", share=share))
        # proposal only: rotate the cluster out of the most recent excess tickets;
        # replace with a different team-game's leg at a similar ask, never a tighter rung of the same player

# R4 post-mortem (after settlement; never for sealed dates)
for leg in settled_nhl_player_no_misses:
    g = box[(leg.game_date, teams)]
    own = goals_for(leg.team, g)
    miss_class = "A_OWN_GOAL_BURST_4PLUS" if own >= 4 else "B_NORMAL_SCORING_2_3" if own >= 2 else "C_LOW_SCORING_0_1"
```

### 9.2 Shadow-output schema `cla429.nhl02.block_postmortem.v1`

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla429.nhl02.block_postmortem.v1` |
| `ticket`, `slate_date` | str | Null for unplaced pool legs |
| `market_ticker`, `side`, `ask` | str, str, float | Pre-bet receipt fields only |
| `series`, `game_date`, `team`, `opp` | str | League codes |
| `cluster_id` | str or null | Player NO legs only |
| `opp_block_idx_k600`, `opp_block_idx_k1200`, `opp_shots_allowed_idx` | float or null | As-of, strictly prior dates |
| `game_block_idx` | float or null | Totals |
| `block_label` | enum | `LOW_BLOCK`, `MID_BLOCK`, `HIGH_BLOCK`, `THIN_OR_NONE` |
| `s1_leaky` | bool | |
| `flags` | list | `H1_PTS_NO_HIGH_BLOCK_LEAN`, `S1_LEAKY_LOW_BLOCK_WATCH`, `AST_NO_UNDERHIT_WATCH` |
| `action` | enum | Always `LOG_ONLY` in shadow |
| `own_goals`, `opp_realized_blocks`, `miss_class` | int, int, enum | Post-mortem fill, settled dates only |

Companion row `cla429.nhl02.wave_lint.v1` holds `slate_date`, `cluster_id`, `wave_tickets`, `cluster_tickets`, `share` and `flag`.

---

## 10. Multiple-testing ledger and promotion criteria

**Looks in this brief:** about 120. That covers 16 L1 cells, 11 S1 cells, 23 double-sort cells, 6 band cells, 5 walk-forward flags, 7 veto rules, 3 caps, 2 wave splits, 6 totals cells, 15 calibration cells, 9 pregame cells, 12 universe cells and 3 mechanism correlations.

**Prior looks on this topic:** CLA-150, CLA-240 and CLA-335 (each with dozens). A family-wise 5% bar at 120 looks is about |z| 3.3. The best result here is z 2.29 (§4.1), so nothing passes.

**Untouched holdout:** all games from Dec 27, 2026 onward.

| Item | Promotion requires (all of) |
|---|---|
| H1 (high-block points NO lean) | (1) Forward-only data after Blaine releases the holdout: ≥ 300 new unique points NO legs at 85c+ against high-block defences, ≥ 60 games. (2) Game-clustered t ≥ 3.0 on hit − mid (not ask). (3) The sign holds inside each shots-allowed stratum and each own-goal class. (4) Walk-forward ΔBrier vs mid < 0 with clustered z ≥ 2. (5) Blaine's yes. |
| S1 WATCH | Same bars, with the opposite sign. CLA-240's Dec 26 19/19 already counts against it. |
| R2 wave lint | It is a risk rule, not an accuracy rule. It needs Blaine's yes. Forward metric: max tickets killed by one team-game per wave, and the share of waves with at least one surviving ticket, compared with the unchanged baseline over ≥ 10 waves. |
| R5 assists NO | Separate brief. Same t ≥ 3.0 bar. |

---

## 11. Limitations

- **Small sample.** One season, 41 game dates, 162 games with priced unique legs. Many cells rest on fewer than 15 games, and clustered SEs from that few clusters understate the uncertainty.
- **No mid on placed legs.** The audit's mid equals its ask, so placed-leg comparisons are against the ask. That is a ticket cost, not a fair probability. The universe check uses (ask + bid) / 2.
- **Timing gaps.** 1,391 ticket-legs have no placement time on file, so in-game vs pregame is unknown for them.
- **Stale block state.** Play-by-play ends Dec 22, so Dec 23–26 games carry stale block sums.
- **Rescue counts are an upper bound.** They assume vetoed legs are simply removed. Replacement legs would carry their own miss risk, and the ticket would pay less.
- **Python not run.** `python3` is refused in this runner, so the prototype has not been executed. Every number came from the jq passes in `CLA-429_scripts/README.md`.

## 12. Files

Everything is in `research/claude_architect/reports/CLA-429_scripts/`; the README there has the file table, the exact build program and the definitions.

- **Extracts:** `legs429.jsonl`, `td429.jsonl`, `gm429.jsonl`, `pl429.jsonl`.
- **Results:** `res_inventory.json`, `res_panels.json`, `res_wf.json`, `res_counterfactual.json`, `res_mechanism.json`, `res_ptsno_decomp.json`, `res_waves.json`, `res_caps.json`, `res_wave_totals.json`, `res_calib.json`, `res_miss_attr.json`, `res_universe.json`, `res_sole_cause.json`.
- **Prototype:** `cla429_block_postmortem.py` (unexecuted).

No production file, daemon, database, RFQ or order was touched.

## 13. Re-verification addendum (Dec 27, 2026, second pass) [Maya]

- **Checked against the result files.** The §1 and §5–6 figures match `res_counterfactual.json`, `res_sole_cause.json`, `res_miss_attr.json`, `res_wf.json` and `res_wave_totals.json`. That covers rules A–G, the 4 and 7 rescues, 5 sole-cause team-games, 180 unique and 379 ticket-leg misses, 131 class-A misses, the walk-forward ΔBrier values, and 63 over-40% clusters that killed 175 tickets.
- **Wave denominator defect (fixed in §7).** The measured wave share divides by NHL-carrying tickets, not all tickets in the wave. jq counts: Dec 3 had 29 NHL-carrying and 30 total tickets; Dec 11 had 18 and 18.
  - The six named killers still breach 40% on the all-ticket denominator: 18/30 (60%), 17/30 (57%), 18/18, 18/18, 14/23 (61%; 19 NHL-carrying) and 7/10 (70%).
  - Smaller over-40% clusters on mixed-sport slates may fall under 40%. So the count of 63 is an upper bound.
- **Prototype defect (not fixed; report-only file rule).** `CLA-429_scripts/cla429_block_postmortem.py:119-135` (`wave_lint`) builds its ticket denominator from NHL shadow rows only, so it repeats the same defect. A production port must pass the full wave ticket list, all sports, as the denominator.
- **Still unverified.** The prototype has not been run. The analysis passes other than the `legs429.jsonl` build are specified but not saved verbatim (README).
