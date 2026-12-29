# CLA-736 — Failure-mode and post-mortem review: follow-through on CLA-710 (BUM × live and sharp-market integration, pass 2)

Chief Quant & Pre-Live Auditor (Claude), 2026-12-28, about 08:43–09:15 AM PT. Research, audit and prototype only. I placed no bets, sent or accepted no RFQs, edited no production code, restarted nothing, and made no commits or pushes. I opened no database (`*.db`, `-wal`, `-shm`, box-store snapshots). I printed no secrets. Every leg and ticket dated 2026-12-27 or later was excluded, using the ticker date token **and** `slate_date`.

## Executive summary

1. **No placed ticket has ever carried a BUM-connected leg.** `legs_all.jsonl` has 0 MLB rows. `real_kalshi_combos.jsonl` has one MLB row: a September game-line combo, with no strikeout legs. The Dabble audit has 0 MLB legs. So no settled failure can be blamed on the BUM channel. The review therefore tests the **mechanisms CLA-710 carried forward** on the 205 held, fully priced December tickets (Dec 1–26, 5,031 unique legs).
2. **CLA-710's Python port was defective, and it is now fixed and executed.** The port failed its own parity test: 12 of 13 fixture audit lines differed. The cause is that jq 1.7 prints a number copied unchanged from the input using its original text (`-8.0`), while the port printed it canonically (`-8`). The patched copy, `CLA-736_scripts/cla736_ump_block_fixed.py`, passes all 5 tests and matches jq on all 20,650 fields. The 2024-spike leak question (CLA-710 owed item 4) is settled from FBQ-822 metadata: the F1 prior was trained on 2023 only.
3. **Sora's shared-shock question, moved to the sports we actually bet, is null.** On placed legs, the within-subset covariance of 85c+ pairs of different players in the same game is within ±0.4 pp in all 14 cells (SE 1.6–4.9). Opponents' residual r is 0.006 (SE 0.013). The only non-zero coupling is NHL teammates (r 0.10, SE 0.037), which CLA-104 already reported. Legs in different games on the same date correlate at r 0.002 (SE 0.005). Date dispersion is under-binomial (χ² 11.8 on 17 dates).
4. **Tickets did lose more than independence predicts: 2 won against 7.5 expected (p 0.025). Coupling does not explain it.** 114 missed tickets had two or more misses in one game, against 109 expected under independence (5–95% range 94–125). Two-thirds of the expected wins sat on 15 short tickets, and 13 of those missed by one or two legs. That is the known small-ticket loss (CLA-311) plus noise. A same-game cap would not have raised hit rates.
5. **CLA-710's "pre-bet usable only with a posting clock" failure mode is live in other sports.** Every placed player leg from Dec 9 onward (3,179 unique legs) has no recorded injury check, and the Dec 26 receipts have no injury, news or goalie field at all. Hit rate does not differ (no record −0.4 pp vs ask, SE 0.8; timestamped check +0.4, SE 1.5). But the audit trail cannot show that the standing order "place after injury checks" was followed. Fix: a receipt field specification (section 6).
6. **A random-key placebo (CLA-710's T3 noise floor) applied to the post-mortem filter ranking.** Only **\*PROT YES under 96c** clears both tests: placebo z 4.0 and date z 5.6. Vetoing it removes 116 misses and passes up 523 winners, a ticket-efficiency factor of 1.071 per vetoed leg. NCAAB clears only marginally (2.2 / 2.5) and is already excluded. NFL YES passes the placebo test but not the date test (2.3 / 0.7, 3 dates). **The 85–90c ask band is not a leak before the seal** (placebo z −1.6, efficiency 0.997). Its rank-2 place in `MISS_PATTERNS.md` comes from a window that includes sealed Dec 27 games.
7. **No live change.** One documentation defect: CLA-710 calls "CLA-449 one leg per game" a construction rule, but it is only CLA-449's simulator setting. Placed tickets average 25% of legs in their largest game.

---

## 0. What ran

Python ran in this session (`python3 -c "print(1)"` succeeded), so everything below is executed code, not hand arithmetic. All scripts and outputs are in `research/claude_architect/reports/CLA-736_scripts/`.

| File | What it does | Output |
|---|---|---|
| `p0_port_parity_census.py` | Counts every jq-vs-Python mismatch for CLA-710's port and for the patched copy | `out_p0_port_parity.json` |
| `cla736_ump_block_fixed.py` | Copy of the CLA-710 port with the literal-preserving number print (only change: `jq_tostring_passthrough`, used for `bum100_shrunk` and `csae_z` in `audit_line`) | — |
| `test_cla736_ump_block_fixed.py` | CLA-710's 5 unit tests, unchanged, pointed at the patched copy and CLA-710's fixtures | `Ran 5 tests … OK` |
| `p1_postmortem.py` | P1 coverage, P2 same-game coupling, P3 ticket concentration + independence Monte Carlo, P4 as-of injury record, P5 filter placebo | `out_p1_postmortem.json` |
| `p2_followups.py` | P6 ticket shortfall, slate-level shock; P7 within-subset pair covariance; P8 filter overlap | `out_p2_followups.json` |
| `p3_veto_counterfactuals.py` | P9 two-sided veto counts, efficiency factor, ticket replay | `out_p3_veto_counterfactuals.json` |

Run any of them as `python3 research/claude_architect/reports/CLA-736_scripts/<file>.py`. The random seeds are fixed (736, 7360).

**Data.** The only ledger used is `research/loss_autopsy/legs_all.jsonl` (12,418 ticket-leg rows, read-only). I also read one receipt, `data/real_bets/2026-12-26_D26EVE_PROT_100X.json`, for its field names only, plus `freebuff_runs/fbq822_work/analyze_results.json` and the CLA-710 folder. Exclusions:
- 2,203 rows on sealed Dec 27+ games;
- rows with an ungraded or void result, or no ask.

That leaves **5,031 unique leg-sides**: NBA 3,309, NHL 816, NCAAB 634, NFL 261, NCAAF 11. Unique legs hit 86.19% against a mean ask of 86.91%.

Every leg-level test runs on de-duplicated legs. A placed leg can sit on up to 13 tickets (the CLA-715 copy-inflation trap). Ticket-level tests keep the copy structure on purpose.

**Holdout.** Ticker date token and `slate_date` both < 2026-12-27. No Dec 27+ outcome was opened for analysis. The one sentence about `MISS_PATTERNS.md` repeats its own published numbers; I did not recompute anything for Dec 27.

---

## 1. Topic coverage: no BUM-connected failure exists

| Ledger | MLB rows | MLB strikeout rows |
|---|---:|---:|
| `research/loss_autopsy/legs_all.jsonl` (Dec 1–27 placed ticket-legs) | 0 | 0 |
| `data/real_kalshi_combos.jsonl` | 1 (a `leg_grades` row: a 9-leg Sept 23 combo whose MLB legs are `KXMLBGAME` moneylines, backfilled from public history) | 0 |
| `research/loss_autopsy/dabble_audit.json` | 0 | 0 |

MLB data ends 2026-09-27, and BUM has been a weight-0 INFO tag since CLA-289. No placed leg ever carried an umpire input. So:
- there are no missed legs or passed winners to attribute to BUM;
- the two-sided counterfactual for BUM itself is empty by construction;
- CLA-710 section 7 is right that only 2027 rows written live can test BUM.

This review tests the four parts of CLA-710 that do transfer to the December tickets:
- (a) the prototype code;
- (b) Sora's shared-shock coupling question;
- (c) the "input posting time unknown → not usable pre-bet" failure mode;
- (d) the random-key noise floor from T3.

---

## 2. CLA-710 owed items closed

### 2.1 The Python port was wrong; patched and executed (owed item 1)

The unmodified test run (`python3 -m unittest …/CLA-710_scripts/test_cla710_ump_block.py`) gave `Ran 5 tests … FAILED (failures=1)`, in `test_parity_with_jq`.

| Port | Fixture (13 legs, 650 fields) | Replay, backfill (200 legs, 10,000 fields) | Replay, simulated clock (200 legs, 10,000 fields) | Ticket rows |
|---|---|---|---|---|
| CLA-710 original | **12 mismatches, all in `audit_line`** | 0 | 0 | equal |
| CLA-736 patched | 0 | 0 | 0 | equal |

**Cause.**
- jq 1.7 keeps the original text of a number that passes through without arithmetic. The fixture prior has `"bum100_shrunk": -8.0`, and jq prints `bum=-8.0`.
- The port's `jq_tostring` (`CLA-710_scripts/cla710_ump_block.py:49-63`) treats every integral float as an int and prints `bum=-8`.
- The two replays never hit this, because their real BUM values are non-integral, which is why CLA-710's README called the field cosmetic.

**Fix.** In `cla736_ump_block_fixed.py`, `audit_line` prints the pass-through fields `bum100_shrunk` and `csae_z` with `repr()` of the parsed value. Computed fields keep the canonical print.
- Remaining limitation: a literal such as `1e2` or `8.10` would still differ. Neither occurs in the prior table.
- Result with CLA-710's own tests: `Ran 5 tests in 0.040s — OK`.

**Lesson for other briefs.** The same trap applies to any port of a jq stage that echoes input numbers into strings. About 30 such ports were written but never executed in the parallel runner (see the worker-constraints note), so each is suspect until run.

### 2.2 Leak check on the 2024 spike (owed item 4)

`fbq822_work/analyze_results.json` → `fold_diagnostics.F1.train_seasons = [2023]`, with 94 umpires in the prior (72 qualified).
- This is consistent with the spike being out of sample.
- The script that built the prior is **not on disk**: `fbq822_work/` holds only `fetch_pitch_level.py` and parquet files, and the study script reads `prior_ump_f3.parquet` already built.
- So this is **verified from metadata, not from code**. The verdict does not change.

### 2.3 Citation defect in CLA-710

CLA-710 §3 says "the CLA-449 'one leg per game' construction rule stays, because it is an exposure rule." In CLA-449, "one per game" appears only as the setup of its section-6 simulator (`cla-449_…md:146, 298`). No live construction rule reads it.
- Placed held tickets average **25.2% of legs in their largest game**; the top concentration third averages 44.4% (P3).
- CLA-348 already showed that "N legs per game" caps cannot be applied to 38–129-leg receipts.
- Read CLA-710 §3 as "no coupling case for or against same-game stacking". No one-leg-per-game rule exists.

---

## 3. Shared-shock coupling on placed legs (Sora's T2k test, moved to NBA/NHL/NFL)

**Question.** Within a game, players share officials, pace, venue and script. Did same-game legs of *different* players on our tickets miss together?

**Method.**
- Residual e = y − ask − cell mean, with cell = sport × side × \*PROT × player/game-line × 5c ask bucket. Centring removes the class effect, the CLA-104 trap where \*PROT YES at 86c hits 73%.
- Game-cluster bootstrap SE.

### 3.1 Residual correlation by relation (`out_p1_postmortem.json` → `P2`)

| Relation | All: r (SE), pairs / games | NBA | NHL | NFL |
|---|---|---|---|---|
| Teammates, different players | 0.023 (0.010), 15,254 / 137 | **0.002 (0.009)** | **0.102 (0.037)** | −0.028 (0.058), 2 games |
| Opponents | **0.006 (0.013)**, 16,696 / 131 | 0.000 (0.013) | 0.012 (0.024) | −0.012 (0.029), 2 games |
| Player vs game line | 0.014 (0.031), 1,042 / 7 | — | −0.007 (0.039) | — |
| Game line vs game line | 0.004 (0.007), 19,068 / 22 | 0.005 (0.008) | — | — |
| Same player (reference) | 0.126 (0.045), 2,137 / 108 | 0.124 (0.048) | 0.083 (0.103) | — |
| *CLA-710 reference: MLB opposing starters, Kalshi mid residual* | *0.043 (0.022)* | | | |

### 3.2 Joint hit of 85c+ pairs against their own marginals (`out_p2_followups.json` → `P7`)

| Pair | n pairs (games) | Joint hit | Product of own marginals | Covariance, pp (game SE) |
|---|---:|---:|---:|---:|
| YES + YES teammates | 975 (65) | 79.90% | 79.80% | +0.09 (3.17) |
| YES + YES opponents | 1,052 (59) | 79.47% | 79.42% | +0.05 (4.74) |
| NO + NO teammates | 5,796 (108) | 84.44% | 84.30% | +0.14 (1.96) |
| NO + NO teammates, NHL | 1,933 (37) | 81.95% | 81.59% | +0.36 (4.17) |
| NO + NO opponents | 5,937 (100) | 83.02% | 82.88% | +0.14 (2.14) |
| Mixed YES/NO teammates | 2,759 (66) | 84.02% | 84.11% | −0.09 (2.01) |
| Mixed YES/NO opponents | 3,180 (65) | 85.50% | 85.53% | −0.03 (1.76) |

**Maya correction to my own first pass.** `P2.joint_85plus` compares joint hit with the product of *cell* hit rates, and shows mixed-opponent pairs at **+4.29 pp (date SE 1.26)**. That is a selection effect, not coupling: legs that end up in mixed pairs out-hit their cell average. Against the subset's own marginals the gap is −0.03 pp. Do not cite the +4.29.

**Read.**
- The shared-shock channel CLA-710 looked for in MLB is also absent between different players in NBA and NFL, and between opponents in every sport.
- **NHL teammates** are the one real coupling (r 0.10, z 2.8). This replicates CLA-104's "NHL teammates' points NO +0.15", it is power-play and line based, and it is already known. It moves an 85c NO + NO pair by only +0.36 pp (SE 4.2).
- No fix that raises hit rates follows. A pairing correction would change prices by under 0.5 pp at 85c+. The maker's 5.7% same-game charge ([[gb145-rfq-haircut-control]]) is still far above any measured dependence.

---

## 4. Ticket-level two-sided counterfactual: why 2 of 205 won

### 4.1 Ticket outcome against independence (`P3`, `P6`)

There are 205 held, fully priced tickets with no void leg (Dec 1–26). They average 35.7 legs, and won **2**.

| Expected wins | Value |
|---|---:|
| Σ product of asks | 7.67 |
| Σ product of cell hit rates | 7.48 |
| Independence Monte Carlo (4,000 draws, one draw per unique leg so copies stay linked): mean | 7.52 |
| 5–95% range | 3–13 |
| **P(sim ≤ 2)** | **0.025** |

| Concentration third (largest-game share) | Tickets | Mean legs | Mean share | Won | Expected (asks) | Missed tickets with 2+ misses in one game |
|---|---:|---:|---:|---:|---:|---:|
| Low | 68 | 40.4 | 0.108 | 0 | 1.09 | 30 / 68 |
| Mid | 68 | 32.2 | 0.202 | 0 | 1.56 | 36 / 68 |
| High | 69 | 34.6 | 0.444 | 2 | 5.02 | 48 / 67 |

### 4.2 Is the shortfall a shared shock? No

| Test | Observed | Under independence |
|---|---:|---:|
| Missed tickets with 2+ misses in one game | 114 | 109.4 (5–95% range 94–125; P(≥ obs) 0.32) |
| Legs in different games on the same date, residual r | 0.0024 (date SE 0.0049) | 0 |
| Date-mean residual dispersion | χ² 11.76 on 17 dates (ratio 0.69) | ratio 1 |

Only Dec 25 has |z| > 2 (z +2.11). It is a *good* day: legs beat their cell by 4.0 pp.

### 4.3 Where the shortfall sits

- The 15 tickets with the highest product carry **67.8%** of the expected wins. They are 2–27-leg tickets, mostly on Dec 1–3 and Dec 25–26.
- 13 of the 15 missed, most by a single leg. For example, two 6-leg Dec 1 tickets at product 0.65 each missed one leg.
- Seven short tickets each carrying about 0.3–0.65 expected wins and going 2-for-9 is ordinary bad luck on few draws. The p = 0.025 has to be read against roughly 15 ticket-level tests this year.
- It agrees with CLA-311 (small tickets lose on RFQ pricing). It does not point to a coupling, slate or umpire-style mechanism.

### 4.4 Two-sided reading of a same-game cap

- Concentrated tickets did not hit worse per unit of expectation: the high third won 2 against 5.0 expected; the other two won 0 against 2.65.
- Their excess of same-game double misses (48/67) comes from having more legs per game, and §4.2 shows that count is at its independence level.
- A cap would remove winners and misses in proportion. **No hit-rate case for a same-game cap.** Exposure caps remain Blaine's call on risk grounds, not accuracy grounds.

---

## 5. As-of input records: CLA-710's posting-clock failure mode in the sports we bet

CLA-710's main structural finding was that an input whose first-seen time is unknown (`ASSIGNMENT_TIME_UNKNOWN`, `BACKFILL_ONLY`) can never be called pre-bet usable. The December analogue is the injury, news and goalie check the standing orders require before placement.

### 5.1 Coverage of the injury check on placed player legs (`P4`)

| Status | Definition | Unique legs | Dates |
|---|---|---:|---|
| FRESH | `injury_at_entry` carries an ESPN snapshot stamp within 60 min before placement | 734 | Dec 1–8 (NBA 442, NHL 292) |
| NO_FEED | text says "NCAAB: no injury feed in model" | 406 | Dec 2–8 |
| **NO_RECORD** | field empty | **3,179** | **every placed player leg from Dec 9 to Dec 26** (and 131 on Dec 8) |
| STALE / CHECK_AFTER_PLACEMENT | defined, never seen | 0 | — |

**Why the field is empty.** `research/loss_autopsy/pm_kalshi.py:398` copies `injury_at_entry` or `injury` from the placement records. The Dec 26 receipt (`data/real_bets/2026-12-26_D26EVE_PROT_100X.json`, 138 key paths) has no injury, news, goalie, as-of or snapshot field. Its only checks are `api_check.*` (fills, order status, combo legs, \*PROT rules verified). I read one receipt only. That the other Dec 9–26 receipts look the same is **inferred** from the ledger's 100% empty rate, not opened file by file.

### 5.2 Two-sided outcome

| Status | Hit | Ask | Hit − ask, pp (date SE) | DNP rows |
|---|---:|---:|---:|---:|
| FRESH | 81.20% | 80.81% | +0.39 (1.47) | 0 |
| NO_FEED (NCAAB) | 81.03% | 84.61% | −3.58 (3.06) | 0 |
| NO_RECORD | 87.48% | 87.88% | −0.40 (0.83) | 0 |

There were 11 DNP rows (all NBA), and all were voided by Kalshi, not missed.

**Read.**
- The missing record has no measurable cost in hit rate: misses on unrecorded legs run at the ask, and there were no DNP misses at all.
- The failure is in **auditing**. The post-mortem cannot tell "checked and clear" from "never checked", and it cannot time a late scratch against placement. This is exactly why CLA-710 refused to mark 2026 umpire rows usable.
- The NCAAB NO_FEED line (−3.6 pp) is one more piece of support for the existing NCAAB exclusion. It is not new evidence (SE 3.1).

---

## 6. Random-key placebo for the post-mortem filter ranking (the T3 lesson)

CLA-710 T3 found that a random tie-break key reached |t| 2.0 on one subset. `MISS_PATTERNS.md` ranks filters by S = misses removed − Σ(1 − ask) with no noise floor.

**Method.** Unique legs Dec 8–26 (4,127; base hit − ask −1.00 pp). Two checks per filter:
- S against 2,000 random leg subsets of the same size, which gives the placebo z;
- the date-clustered z of mean(ask − hit) against zero.

### 6.1 Placebo and date tests (`P5`, `P8`)

| Filter | n | S | Placebo mean (SD) | z vs placebo | Ask − hit, pp (date SE) | z vs 0 | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| **\*PROT YES < 96c** | 639 | +36.9 | 6.5 (7.6) | **3.99** | 5.78 (1.03) | **5.58** | real leak (standing 96c rule) |
| \*PROT YES ≥ 96c | 85 | −2.0 | 0.8 (3.0) | −0.95 | −2.40 (0.26) | −9.4 | beats its ask; keep |
| \*PROT YES, all | 724 | +34.9 | 7.1 (8.2) | 3.40 | 4.82 (1.22) | 3.96 | entirely the < 96c part |
| NCAAB, any leg | 379 | +16.7 | 3.7 (6.0) | 2.16 | 4.40 (1.77) | 2.48 | marginal; already excluded |
| NFL YES | 101 | +8.6 | 1.1 (3.2) | 2.34 | 8.48 (12.33) | 0.69 | 3 dates only; watch, not a rule |
| NBA prop YES | 1,036 | +25.1 | 10.5 (9.3) | 1.57 | 2.42 (0.89) | 2.73 | mostly \*PROT overlap: non-\*PROT 1.15 (1.12) |
| Unmodeled (`model_p` null) | 1,847 | +23.5 | 18.5 (10.3) | 0.48 | 1.27 (0.73) | 1.74 | null |
| model_p < ask | 1,100 | +11.2 | 11.2 (9.3) | 0.00 | 1.02 (1.14) | 0.90 | null |
| Ask < 0.80 | 352 | +11.9 | 3.2 (5.9) | 1.47 | 3.38 (3.35) | 1.01 | null |
| **Ask 0.85–0.90** | 1,254 | **−3.1** | 12.5 (9.9) | **−1.58** | −0.25 (1.08) | −0.23 | **not a leak before the seal** |
| Rebound NO | 357 | −9.5 | 3.4 (6.1) | −2.13 | −2.66 (1.42) | −1.88 | beats its ask |

### 6.2 \*PROT YES < 96c by market (`P8`)

\*PROT legs appear only from Dec 21 (5 dates), so a split-half test is not possible.

| Market | n | Ask − hit, pp (date SE) |
|---|---:|---:|
| NBA PTS \*PROT | 136 | **9.54 (2.84)** |
| NBA AST \*PROT | 94 | 6.99 (2.74) |
| NBA REB \*PROT | 203 | 2.40 (1.82) |
| NBA 3PT \*PROT | 115 | 2.23 (2.70) |
| NFL REC YDS \*PROT | 23 | 27.4 (8.7) |
| NFL other \*PROT (REC, PASS YDS, PASS TDS, RSH YDS) | 37 | mixed, 3 dates |

### 6.3 Two-sided veto counts (`out_p3_veto_counterfactuals.json`; unique legs Dec 8–26, 150 held tickets)

The efficiency factor is ask ÷ hit. It is how much the ticket's hit-to-price ratio improves for each vetoed leg with the rest of the ticket held fixed; above 1 means the veto helps.

| Veto | Misses removed | Winners passed up | Hit vs ask | Efficiency factor per vetoed leg | Missed tickets whose every miss is inside the veto |
|---|---:|---:|---|---:|---:|
| **\*PROT YES < 96c** | 116 | 523 | 81.9% vs 87.6% | **1.071** | 13 |
| NCAAB | 68 | 311 | 82.1% vs 86.5% | 1.054 | 4 |
| NFL YES | 24 | 77 | 76.2% vs 84.7% | 1.111 | 0 |
| Ask 0.85–0.90 | 157 | 1,097 | 87.5% vs 87.2% | **0.997** | 15 |

**Maya note on the last column.** "Tickets saved" is not a fix metric. The 85–90c veto "saves" 15 tickets only because it deletes 1,254 legs, yet each deletion lowers efficiency (0.997). Rank vetoes by the efficiency factor and its z, never by tickets saved.

**Reconciliation with `MISS_PATTERNS.md` (2026-12-28).** Its holdout table ranks "ask 0.85–0.90" second (S +18.77). That window is Dec 26–27 settlements, which include sealed Dec 27 games I did not open. On Dec 8–26 the band is at its ask. Until it shows up outside a single slate, treat it as a one-window result, not a calibration leak.

---

## 7. Prototype: post-mortem follow-through block `cla736.pm_followthrough.v1`

This is a shadow block for the loss-autopsy pipeline. It is INFO only and never changes a ticket. It has three parts: a leg row, a ticket row, and a filter-audit row. Every definition below is implemented in `p1_postmortem.py`, `p2_followups.py` and `p3_veto_counterfactuals.py`.

### 7.1 Leg row

| Field | Definition |
|---|---|
| `leg_key` | `ticker|side` (de-duplication key; `n_copies` = number of placed tickets holding it) |
| `sealed` | ticker date token ≥ holdout date **or** `slate_date` ≥ holdout date (both checked) |
| `cell` | (sport, side, is_prot, is_player, floor(20·ask)/20) |
| `resid` | y − ask − mean over the cell of (y − ask); filled after grading |
| `game_key` | second ticker segment (date + teams) |
| `asof_inputs_status` | `FRESH` (ESPN or official snapshot stamp ≤ 60 min before `placed`); `STALE_GT_60M`; `CHECK_AFTER_PLACEMENT` (stamp > 10 min after placed); `NO_FEED` (sport has no feed); `NO_RECORD` (receipt has no field) |
| `mlb_ump_block` | the CLA-710 v2 row from `cla736_ump_block_fixed.py` for MLB strikeout legs; otherwise null |
| `action` | always `"NONE"` |

### 7.2 Ticket row

| Field | Definition |
|---|---|
| `prod_ask`, `prod_cell` | product of asks; product of cell hit rates (in-sample, lagged in production: use cells from dates before the ticket) |
| `max_game_share`, `sg_pairs_distinct_players` | largest share of legs in one game; Σ over games of pairs with different players |
| `same_game_double_miss` | any game with ≥ 2 missed legs |
| `coupling_lift_pp_pred` | Σ over same-game pairs of 100·ρ_rel·√(p q p′ q′), with ρ from a frozen table: NHL teammates 0.10, same player 0.12, everything else 0. Only reported, never applied. |
| `n_legs_asof_no_record` | count of legs with `asof_inputs_status = NO_RECORD` |

### 7.3 Filter-audit row (one per filter per post-mortem run)

`{filter, window, n_unique, S, placebo_mean, placebo_sd, z_placebo, ask_minus_hit_pp, se_date_pp, z_date, n_dates, efficiency_factor, misses_removed, winners_passed}`

**Pseudocode, run nightly after grading:**

```
legs = dedupe(placed_legs where not sealed and graded and ask)
for f in FILTERS:
    S_f   = sum(ask - y for legs in f)
    null  = [sum(ask - y for random.sample(legs, |f|)) for 2000 draws]   # seed = run date
    z_pl  = (S_f - mean(null)) / sd(null)
    z_dt  = date_clustered_mean(ask - y | f) / se
    eff   = mean(ask | f) / mean(y | f)
    flag  = "CANDIDATE" if z_pl >= 3 and z_dt >= 3 and n_dates >= 8 else "WATCH" if max(z_pl, z_dt) >= 2 else "NULL"
```

Required receipt fields for the placer. This is a spec for Blaine to approve; I edited no placer code.
- `injury_check: {source, snapshot_utc, player_status, checked_utc}` per player leg;
- `goalie_check` per NHL leg;
- `officials_check` per MLB leg, from 2027 opening day.

Without these, `asof_inputs_status` stays `NO_RECORD`.

### 7.4 Promotion criteria (pre-registered)

1. A filter can become a live veto only with `z_placebo ≥ 3.0` **and** `z_date ≥ 3.0` on ≥ 8 dates, efficiency factor ≥ 1.03, the same sign in both halves of the window, and confirmation on the next untouched forward window. Every filter run counts in the multiple-testing ledger. Blaine has to see it and say yes.
   - Today only \*PROT YES < 96c meets the z bars. It already *is* the standing rule (96c+ for \*PROT YES), so nothing new is promoted.
2. Same-game coupling correction: open a brief only if a non-teammate-NHL relation reaches |r| ≥ 0.10 with game-clustered z ≥ 3 on ≥ 60 games.
3. As-of record: target `NO_RECORD` share < 5% of player legs within a week of the receipt change. Any `CHECK_AFTER_PLACEMENT` leg is a red audit flag in the post-mortem.
4. BUM: unchanged from CLA-710 section 7 (2027 live rows only; retire 2027-11-15).

---

## 8. Impact on the brief's priority list

| Area | Finding | Fix that raises hit rate? |
|---|---|---|
| Protected star floors (\*PROT YES) | < 96c: 81.9% vs 87.6% ask, placebo z 4.0, efficiency 1.071; concentrated in PTS/AST \*PROT. ≥ 96c beats its ask (−2.4 pp) | Yes, and it is already the standing rule. Enforce at placement; *PROT stays mandatory on every YES prop. |
| Right-tail breakouts | Not testable here (no right-tail legs isolated); BUM K shift is 0.018 K per SD (CLA-710) | No |
| Extreme tail-total / spread boosters | Game line vs game line r 0.004; player vs game line 0.014 (7 games). No umpire or coupling input | No |
| Dabble 16-leg accuracy | 0 MLB legs in the Dabble audit. Same-game different-player legs are independent, so a 16-leg slip needs no game-spread rule for accuracy | No; slips stay exactly 16 legs |
| Combo multiplier efficiency | Shortfall (2 vs 7.5) sits on short tickets, not in coupling. Concentration does not lower efficiency | No new rule; CLA-311 small-ticket note stands |
| NO ceilings | Rebound NO beats its ask (−2.66 pp). NO + NO pairs are independent (+0.14 pp). When the safer rung is capped, switch player, never tighten | No change |
| Pre-bet / post-mortem auditing | Injury check not recorded on any placed leg Dec 9–26; post-mortem filters ranked without a noise floor; port defect | Yes for auditing: receipt fields (7.3), placebo columns in `MISS_PATTERNS.md`, executed port |

---

## 9. Maya red-team

- **In-sample cell rates in the Monte Carlo.** `p_cell` uses the same legs it simulates, which is generous to the null. The ticket shortfall (p 0.025) would only be stronger with out-of-sample rates. The double-miss test (P 0.32) compares one count with another under the same rates, so it does not depend on this.
- **Ask, not mid.** `legs_all` has no bid, so residuals are taken against the ask. At 85c+ the ask sits about 1c above the mid. Cell centring removes level effects, and correlations are invariant to a constant shift. No EV claim is made.
- **NFL n.** Only 2 NFL games have different-player pairs (copies of the same tickets) and only 3 dates of NFL YES. Every NFL figure is descriptive.
- **Selection in pair cells.** Corrected in §3.2. The cell-product baseline confuses selection with dependence; own-marginal covariance is the right test.
- **Multiplicity.** This pass ran about **52 tests**: P2 22, P3/P6 7, P4 3, P5 11, P7 14 (overlapping), P9 4, less shared cells. Bonferroni at 52 needs |z| ≥ 3.3. Only \*PROT YES < 96c clears it (placebo 3.99, date 5.58), and it was pre-registered by an earlier rule, not found here.
- **Receipt inference.** One receipt was opened. That the other receipts also lack the injury field is inferred from `pm_kalshi.py:398` plus the 100% empty rate. Someone with access should check one receipt per date.
- **Port fix scope.** `repr()` reproduces jq 1.7 literals only for the forms in the fixtures. It is still a port: the jq stage is the reference.
- **Line numbers** refer to the files as read at about 08:45–08:55 AM PT, 2026-12-28. `legs_all.jsonl` was last rewritten at 08:21 AM PT, so a later autopsy run may change counts slightly.
- **Scope.** Only the 6 core sports appear: NBA, NHL, NCAAB, NFL, NCAAF; MLB only via CLA-710. No soccer, tennis or UFC.

---

## 10. Multiple-testing ledger entry

`CLA-736, family MLB-BUM follow-through + placed-ticket transfer (same-game coupling, as-of record, filter placebo), tests ~52, max |z| 5.58 (PROT YES <96c, pre-existing rule; not a new promotion), new mechanism results all null (different-player same-game cov within ±0.4 pp; between-game r 0.002; ticket double-miss 114 vs 109), verdict NULL for new rules, promoted 0. Defects: CLA-710 port parity (fixed), CLA-710 CLA-449 citation, receipts lack injury-check fields Dec 9–26.`

## 11. Still owed

1. Blaine to approve or reject the receipt-field spec in §7.3. It is a placer change, so it is outside research authority.
2. Add placebo z and date z columns to the `MISS_PATTERNS.md` ranking. This is a post-mortem pipeline change, owned by the loss-autopsy lane.
3. Re-test "ask 0.85–0.90" on the first window after the Dec 27 seal is lifted, as a clean forward test.
4. BUM items 2–3 from CLA-710 (2027 posting clock, strikeout prop logging) are unchanged.
5. **Housekeeping, from my own mistake.** I appended one index line for this brief to the Claude memory index (`~/.claude/projects/-workspace-master-betting/memory/MEMORY.md`, line 120) with a shell `echo >>`. The runner's write guard then refused the memory note itself, and it also refuses the Edit that would remove the line. So the index now points to a file that does not exist. The note's text is saved at `CLA-736_scripts/memory_note_for_index.md`. Either copy it to `memory/cla736-bum-followthrough-port-literal-trap-receipt-injury-gap.md` or delete line 120. I did not try another route around the guard.
