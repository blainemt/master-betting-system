# CLA-559 — Cross-sport transfer: "What we ALREADY do (so these are NOT gaps)"

Claude Architect, Worker 5. Written 2026-12-28 (PT), 02:12–02:40. Research and specification only. No bets were placed and no RFQs were sent. No database was opened, no production file was edited, and nothing was committed or pushed.

Reference input: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "What we ALREADY do (so these are NOT gaps)". The section has 12 rows; this report counts them as CLA-188 did, with the Kalshi-quote devig as row 1b and the risk engine as row 12.

Prior work on the same heading: CLA-188 ran the walk-forward on one sport per row. This brief asks a different question: **does each "already covered" claim hold in all six core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB)?** If it holds in only one sport, the claim is not true coverage.

---

## 1. Verdict

**The audit's claim, "these are not gaps", holds for 34 of the 72 sport × row cells. It does not hold for 11 cells:** in those, the covered idea is not what live code does, or the live gate is missing a rule that the evidence supports. Another 4 cells hold a shadow lead, 5 are not covered or not finished, and 18 cannot be tested from readable files.

| Outcome over 72 cells (12 rows × 6 sports) | Cells | Where |
|---|---|---|
| Covered, and the idea gives no leg gain beyond the Kalshi mid or close (claim holds) | 34 | Steam (NBA, NCAAB, NCAAF, MLB), copulas (NBA, NCAAB, NFL, NCAAF), simulators (NBA, NCAAB), Kalman (NBA, NCAAB, NHL), matchup/usage (NBA, NCAAB, NCAAF, MLB), goalie analog (NHL, NBA, NCAAF), maker-taker (NBA, NCAAB, NHL; execution only), FLB (NCAAB, NHL, NFL), MLB consensus, NBA tails, NHL/MLB devig (immaterial), gate rules (NHL, NCAAB, NCAAF, MLB) |
| **Live method misfit or gate gap (claim fails)** | **11** | Devig: NBA, NCAAB, NFL (proportional in live code). Tails: NHL, MLB, NCAAB alt-spread, NFL, NCAAF (one normal SD per sport). FLB: NBA 97c+ (reversed). Gate: **NBA and NFL `*PROT` YES under 96c** |
| Shadow lead, not yet promotable | 4 | NHL D-men SOG matchup, NFL RB inside-run, NHL and MLB tail × margin double misses |
| Not covered or not finished | 5 | Simulators: NHL and NFL (FBQ-421 still `launched`), NCAAF and MLB (none built); NHL steam (partial) |
| Untestable from readable files | 18 | Football and multi-book consensus, NFL/MLB starter identity, NFL/NCAAF/MLB maker data, MLB in off-season |

Six new tests in this brief (sections 4.1–4.6) filled 21 of the 72 cells:

1. **`*PROT` YES under 96c fails in NFL as well as NBA (finding T1).** NBA: 372 of 446 hit in December, 83.4% against an 88.4% ask (binomial z −3.30). NFL: 25 of 36, 69.4% against 86.3% (z −2.97, about 3 slates). At 96c and above, both sports went 49 of 49. The live gate (`preplacement_gate.py`, read 02:20 PT Dec 28) has no 96c `*PROT` floor. The research rule (CLA-276, CLA-296) carries over to the only other sport that lists `*PROT` YES props.
2. **The top price band is reversed, not a longshot bias (T2).** Standard placed legs asked 97c or more hit 95.4% in NBA (174 legs, ask 97.8) and 95.6% in NFL (45 legs, ask 97.1). This matches CLA-548 and CLA-549 on offered legs. Capping `p_use` at 0.96 lowers Brier in both sports.
3. **The devig ordering found by CLA-188 holds on NBA moneylines (T3).** On 43 NBA favourites at 0.80 or more, the gaps were proportional +8.2, additive +6.7, power +5.9 and raw +4.7 pp. NHL favourites never reach 0.70, so on 139 games the method spread is 0.7 pp or less and does not matter.
4. **The drift filter (Kalman row) loses to the ask in every sport that has data (T4).** Brier after the walk-forward shift was NBA 0.09971 against an ask of 0.09871, NHL 0.09503 against 0.09396, and NCAAB 0.13186 against 0.12466. NFL has only 13 rows that carry a model probability.
5. **Consensus quorum is null in MLB, the only sport on disk with several books (T5).** With 1 to 3 books the closing total's mean absolute error was 3.61 runs; with 6 or more it was 3.43 (z 0.71, 106 thin games, confounded with season).
6. **The NHL normal-tail misfit shows on placed legs (T6).** Placed `KXNHLTOTAL` NO legs asked 80c or more hit 82.4% against 86.5% (51 legs). That has the same sign and size as CLA-188's −4.3 pp on 139 games with a market total. It is not significant alone (binomial SE 4.8).

**0 promotions.** This brief made 91 looks (Bonferroni two-sided |z| ≥ 3.3). The NBA `*PROT` cell, at z −3.37 over the pooled 454 legs, clears that bar. It is not new evidence, though: it re-scores the CLA-296 data. The NFL cell rests on about three slates. Both are listed for Blaine's decision under the research-only hold (section 8).

---

## 2. How the topic was read

The heading is a table of claims of the form "external idea X is already covered". CLA-188 read the same heading and judged each claim on the sport where the data was richest. This brief takes each row and asks the transfer question for every one of the six sports:

1. **Analog.** What the idea means in that sport (for example, the NHL goalie row becomes the starting-pitcher or quarterback question).
2. **Data availability.** Whether readable files carry what a test needs.
3. **Expected effect on leg hit probability.** The measured effect where tested, or a bound.
4. **Test plan.** The test for the cells still open.

"Covered" counts only if the idea was tested in that sport *and* either (a) live code does it, or (b) the test showed it adds nothing to the Kalshi mid or close price. A claim tested in one sport and assumed in the rest is marked as untested in the rest.

### Tools and data

`python3` needed approval in this runner and was not used. Every number comes from single-line `jq` programs; the bodies and check values are in `research/claude_architect/reports/CLA-559_scripts/README.md`. Every input row is dated before 2026-12-27, so the Dec 27+ holdout stays sealed.

| Source | Rows used | For |
|---|---|---|
| `CLA-057_scripts/dataset_a_dedup.jsonl` (unique settled placed Kalshi contracts) | 6,229 asked 0.80–0.99, Oct 21–Dec 25 (NBA 4,776; NHL 1,322; NFL 845; NCAAB 680; NCAAF 53 with any ask) | T1, T2, T4, T6 |
| `data/raw/nba_v2/summary/4019*.json` `pickcenter[0]` (DraftKings) | 344 NBA games 2026-27 | T3 |
| `data/raw/nhl_v2/espn/2026-1*.json` (DraftKings close moneyline) joined to `CLA-113_scripts/games_nhl.jsonl` | 139 NHL games | T3 |
| `CLA-113_scripts/games_mlb.jsonl` (six-book quorum fields) | 10,453 MLB games 2021–2025 | T5 |
| `research/live_snipe/preplacement_gate.py` (read only) | rule header, lines 1–80, 985–1075 | Row 12 |
| `research/freebuff_runs/queue/queue.json` | 8 cited study IDs | Coverage status |
| CLA-110, 113, 188, 189, 513, 514, 524, 531–553 reports and memory notes | — | Cells not re-run |

### Conventions

- **Gap** = realized hit rate minus mean claimed probability, in percentage points. A negative gap means the claim was overconfident.
- The **SE** is clustered by slate date unless it is marked binomial. With fewer than about 8 dates the clustered SE is unstable, and both are quoted.
- Sport labels: Dataset A uses `cbb` for NCAAB and `cfb` for NCAAF.
- Placed contracts are *selected* legs. Their gap to the ask measures the ask on legs our picker chose, not the ask on all offered legs. CLA-545 and CLA-548 cover offered legs.

---

## 3. Coverage matrix (12 rows × 6 sports)

The codes are below the table. The machine-readable version, with evidence and next test per cell, is `CLA-559_scripts/coverage_matrix.jsonl` (`cla559.coverage_cell.v1`, 72 rows).

| # | Row | NBA | NCAAB | NHL | NFL | NCAAF | MLB |
|---|---|---|---|---|---|---|---|
| 1 | Shin / power / additive devig | **MIS** | **MIS** | IMM | MIS-w | N | IMM |
| 2 | Sharp / fresh consensus weighting | D | D | D | D | D | NULL (T5) |
| 3 | Steam / stale quote | PR | PR | PART | N | PR | PR |
| 4 | NB2 / ZIP tails, market dispersion | OK | **MIS** (alt-spread) | **MIS** | MIS-w | MIS-w | **MIS** |
| 5 | Copulas / game script | OK | OK | LEAD | OK | OK-thin | LEAD |
| 6 | Possession Monte Carlo sims | NULL | NULL | NF | NF | NONE | NONE |
| 7 | Kalman / state space | NULL (T4) | NULL (T4) | NULL (T4) | N | N | S |
| 8 | Matchup, minutes, teammate-out usage | NULL | NULL | LEAD | LEAD | NULL | NULL |
| 9 | Goalie / starter identity analog | NULL | D | NULL | D | NULL | D |
| 10 | Maker vs taker, fee bands | EX | EX | EX | D | D | S |
| 11 | Kalshi FLB / longshot NO | **REV** (T2) | NULL | NULL | NULL-thin | N | S |
| 12 | Risk engine / gates | **GATE** (T1) | OK (ban) | OK | **GATE** (T1) | OK-gen | OK-gen |

Codes:

- **MIS**: live code uses a method the test beats on 90%+ legs. **MIS-w**: the same, but weak or not significant.
- **GATE**: the evidence supports a gate rule that the live gate lacks.
- **REV**: the claimed bias runs the other way.
- **OK**: covered, and live code is right. **OK-gen**: only the generic gate bins apply.
- **PR**: the move is priced. Refreshed quotes are calibrated, so the edge disappears once you re-price.
- **NULL**: tested; no gain over the mid or close.
- **IMM**: immaterial at the prices this sport trades.
- **EX**: matters for execution only, not hit rate.
- **LEAD**: shadow lead. **NF**: cited study not finished. **NONE**: no study exists. **PART**: partly tested.
- **D**: no readable data. **N**: sample too small. **S**: MLB off-season.

### 3.1 Status of the cited studies (re-checked 02:15 PT Dec 28)

The eight studies CLA-188 found unfinished are unchanged: XRES-001, GH-015, GH-016, FBQ-408, FBQ-421, FBQ-305 and ESS-001 are `launched`, and FBQ-368 is `held`. So row 6 (NHL and NFL simulators, via FBQ-421) and row 7 (via FBQ-305 and FBQ-368) are still cited as coverage on studies with no result. Rows 6 and 7 are tested in NBA, NCAAB and NHL only because CLA briefs filled them (CLA-282, CLA-163, CLA-188, and T4 here), not because the cited studies did.

---

## 4. New tests

### 4.1 T1 — `*PROT` YES under 96c by sport (row 12; also rows 11 and 1b)

`*PROT` YES props exist only in NBA and NFL (CLA-542). Placed contracts, by month:

| Sport | Ask band | Month | n | Hits | Hit | Mean ask | Gap | Binomial z |
|---|---|---|---|---|---|---|---|---|
| NBA | 80–96c | Nov | 8 | 6 | 75.0% | 84.9 | −9.9 | −0.79 |
| NBA | 80–96c | Dec | 446 | 372 | 83.4% | 88.4 | **−5.0** | **−3.30** |
| NBA | 96c+ | Nov + Dec | 46 | 46 | 100% | 97.4 | +2.6 | +1.1 |
| NFL | 80–96c | Dec | 36 | 25 | 69.4% | 86.3 | **−16.8** | **−2.97** |
| NFL | 96c+ | Dec | 3 | 3 | 100% | 96.0 | +4.0 | +0.35 |

From the finer P1 bands (date-clustered SE in brackets):

- NBA `*PROT` at 80–90c: 81.6% against 85.0 (−3.4 [2.4], 6 dates).
- NBA `*PROT` at 90–95c: 84.6% against 92.1 (−7.5 [4.9], 5 dates).
- NFL `*PROT` at 80–90c: 68% against 83.7 (−15.7 [9.6], 3 dates).
- NFL `*PROT` at 90–95c: 70% against 92 (−22 [17.5], 2 dates).

Reading:

- The NBA result reproduces the research rule "*PROT YES needs 96c+" (CLA-276, CLA-296: about −6 pp under 96c). It uses largely the same contracts, so it is a re-score, not independent confirmation.
- **NFL is the transfer test, and the sign and size carry over.** Every NFL `*PROT` series appears in the miss cells: pass TDs, pass yards, receptions, receiving yards and rush yards. With 3 slates, the date-clustered SE is so large that this is a watch item, not proof.
- 49 of 49 at 96c+ is weak evidence of anything beyond the ask. If every leg truly sat at the ask, all 49 would hit with probability 0.27.
- `preplacement_gate.py` refuses unmodeled `*PROT` YES filler and `MODEL_CAP` legs, but it has **no price floor on `*PROT` YES**. That is a gap in the "5-gate risk engine" row. Changing it is a live-code change, which the research-only hold reserves for Blaine.

What it means for a ticket, before any Protected Picks rebate: three NBA `*PROT` floors asked about 88c claim a joint 0.691 and realize 0.580 at the measured hit rate. For NFL the same ticket claims 0.643 and realizes 0.334. At a fair multiplier of 1/0.691, a $2.50 NBA ticket loses about $0.40 of expected value and an NFL ticket about $1.20.

### 4.2 T2 — top price band by sport (row 11)

Standard (non-`*PROT`) placed contracts, gap to the ask [date-clustered SE]:

| Sport | 80–90c | 90–95c | 95–97c | 97–99c | 99c+ |
|---|---|---|---|---|---|
| NBA | +0.5 [0.8] (1,764) | 0.0 [0.6] (1,441) | +1.6 [1.1] (200) | −1.9 [1.8] (134) | −4.0 [3.5] (40) |
| NHL | +1.2 [1.6] (632) | +1.0 [1.1] (329) | −1.8 [2.7] (63) | +3.0 (7) | — |
| NFL | −2.6 [2.0] (298) | +0.5 [3.0] (122) | +2.5 [2.3] (47) | −1.7 [1.5] (43) | +1.0 (2) |
| NCAAB | −3.3 [2.5] (247) | −1.9 [1.5] (247) | +0.2 [4.8] (23) | +3.0 (5) | +1.0 (1) |
| NCAAF | +4.3 (15, 1 date) | −8.3 [5.8] (30, 3 dates) | — | — | — |
| MLB | no contract with an ask | | | | |

- From 80c to 97c the ask is about right on our placed legs in NBA and NHL, and within noise in NFL.
- **At 97c and above, the leg is worth about 95–96%, not the ask.** NBA hit 166 of 174 (95.4%, ask 97.8) and NFL 43 of 45 (95.6%, ask 97.1). NHL and NCAAB have too few legs to say (13 in all, all hits). This is the opposite of a longshot bias: the extreme favourite is slightly over-priced. CLA-548 (95–97c offered legs 2 pp under the ask) and CLA-549 (NBA 98c+ pad 94.8% against a 97.0 mid) found the same on independent offered-leg panels.
- NCAAB placed legs at 80–95c run 2–3 pp under the ask. NCAAB is banned on live tickets, so this matters only for research.

### 4.3 T3 — devig methods on moneyline favourites (row 1)

Gaps are y − method in pp, favourite side, and bands are on the proportional probability.

| Sport | Band | n | Hit | Raw | Proportional | Additive (= Shin) | Power | Binomial SE |
|---|---|---|---|---|---|---|---|---|
| NBA | 0.60+ | 230 | 73.0% | −2.1 | +0.9 | 0.0 | −0.5 | 2.9 |
| NBA | 0.70+ | 134 | 79.1% | −1.9 | +1.3 | +0.1 | −0.5 | 3.6 |
| NBA | 0.80+ | 43 | 93.0% | +4.7 | +8.2 | +6.7 | +5.9 | 5.5 |
| NHL | 0.50+ | 139 | 66.2% | +4.0 | +6.6 | +6.1 | +5.9 | 4.1 |
| NHL | 0.60+ | 57 | 75.4% | +6.5 | +9.3 | +8.6 | +8.2 | 6.2 |
| NCAAB (CLA-188) | 0.90+ | 646 | — | −0.04 | +2.86 | +1.52 | +0.53 | 0.56 |

Brier on NBA 0.80+: proportional 0.07116 against power 0.06793.

Analytic spread between methods (P5), for a favourite at implied price q1 with booksum S:

| q1 | S | Proportional | Additive | Power | Proportional − power |
|---|---|---|---|---|---|
| 0.70 | 1.045 | 0.670 | 0.678 | 0.681 | −1.2 pp |
| 0.80 | 1.045 | 0.766 | 0.778 | 0.784 | −1.9 |
| 0.90 | 1.045 | 0.861 | 0.878 | 0.888 | −2.6 |
| 0.95 | 1.045 | 0.909 | 0.928 | 0.940 | −3.1 |
| 0.95 | 1.020 | 0.931 | 0.940 | 0.945 | −1.4 |

- In every sport with data the ordering is the same: proportional sits furthest under the outcome and power closest. The live sportsbook anchor is proportional (`prewarm_pool.py:622`, per CLA-188). So in NBA, NCAAB and NFL the "devig is covered" claim describes a study, not what live code does.
- The effect grows with price and hold, so it is largest exactly on 90%+ sportsbook-anchored legs: about 2.6 pp at a 90c favourite with 4.5% hold.
- NHL and MLB moneyline favourites rarely reach 0.70, where the spread is about 1 pp. NHL's +6 pp level gap is the same under every method and is small-sample noise (z of about 1.5).
- On Kalshi quotes the additive method is the mid and equals Shin. CLA-188 showed the mid is calibrated in NBA, NCAAB and NHL, so the misfit affects only the sportsbook anchor, not Kalshi legs.

### 4.4 T4 — walk-forward drift filter by sport (row 7)

Placed contracts carrying a production `pcal`, asked 0.80–0.99. The shift is the mean of (y − pcal) on strictly earlier dates, shrunk by n/(n + 200).

| Sport | n | Dates | Hit | Gap vs pcal | Gap vs ask | Brier pcal | Brier shifted | Brier ask |
|---|---|---|---|---|---|---|---|---|
| NBA | 1,669 | 12 | 88.8% | +0.8 | −0.6 | 0.10040 | 0.09971 | **0.09871** |
| NHL | 231 | 6 | 89.6% | +4.5 | +3.3 | 0.09533 | 0.09503 | **0.09396** |
| NCAAB | 321 | 7 | 85.0% | −2.6 | −4.3 | 0.13202 | 0.13186 | **0.12466** |
| NFL | 13 | 1 | 100% | — | — | — | — | — |

- The filter recovers a small part of the model's gap in each sport and still loses to the ask in all three. This agrees with CLA-188, which used a different panel (offered tracker legs, against the mid).
- "Kalman is covered" holds only in the sense that it was tested and adds nothing. FBQ-305 and FBQ-368, the cited coverage, have still produced no result.
- Football legs almost never log `pcal`, so this row cannot transfer to NFL or NCAAF until they do.

### 4.5 T5 — consensus quorum in MLB (row 2)

This is the only sport on disk with several books per game (CLA-113's six-book quorum fields).

| Books quoting the total | Games | Mean absolute error (runs) | Bias | NO Over close+4.5 | NO Over close+6.5 | YES Over close−4.5 |
|---|---|---|---|---|---|---|
| 1–3 | 106 | 3.61 | +0.76 | 82.1% | 89.6% | 89.6% |
| 4–5 | 1,909 | 3.45 | +0.46 | 82.6% | 90.3% | 88.3% |
| 6+ | 8,438 | 3.43 | +0.40 | 83.0% | 90.7% | 88.5% |

- A thin quorum makes the close a little noisier: +0.18 runs of mean absolute error (z about 0.7). The tail hit rates move by 1 pp or less.
- The 6+ group starts in 2022, so the contrast is partly a season effect.
- Consensus weighting cannot move an MLB tail leg by more than about 1 pp. In the other five sports only one book (DraftKings) is readable, so the row stays untested there. The multi-book closes are in zstd parquet, which the CLA-255 od+jq decoder can read; see section 6.

### 4.6 T6 — shadow stage on all placed contracts

The four S559 flags in section 7 were applied to the 6,229 placed contracts asked 0.80–0.99. Rows: `CLA-559_scripts/shadow_dataset_a.jsonl`.

| Flag | Sport | n | Hit | Ask | p_use | Brier ask | Brier p_use |
|---|---|---|---|---|---|---|---|
| S559_PROT_LT96 | NBA | 454 | 83.3% | 88.3 | 88.3 | 0.14068 | (flag only) |
| S559_PROT_LT96 | NFL | 36 | 69.4% | 86.3 | 86.3 | 0.23793 | (flag only) |
| S559_TOP_BAND (p_use = min(ask, 0.96)) | NBA | 174 | 95.4% | 97.8 | 96.0 | 0.04423 | **0.04390** |
| S559_TOP_BAND | NFL | 45 | 95.6% | 97.1 | 96.0 | 0.04263 | **0.04249** |
| S559_TOP_BAND | NHL | 7 | 100% | 97.0 | 96.0 | 0.00090 | 0.00160 |
| S559_NORMAL_TAIL_MISFIT (`KXNHLTOTAL` / `KXMLBTOTAL` NO) | NHL | 51 | 82.4% | 86.5 | 86.5 | 0.14054 | (flag only) |
| S559_NCAAB_BANNED | NCAAB | 523 | 87.0% | 89.4 | — | — | — |
| no flag | NBA | 3,451 | 89.3% | 89.0 | 89.0 | 0.09295 | — |
| no flag | NHL | 973 | 89.4% | 88.2 | 88.2 | 0.09352 | — |
| no flag | NFL | 470 | 86.4% | 87.6 | 87.6 | 0.11318 | — |
| no flag | NCAAF | 45 | 86.7% | 90.8 | 90.8 | 0.11860 | — |

The NCAAB row pools 517 legs with only that flag and 6 that also carry TOP_BAND.

**Unflagged legs hit at the ask in NBA, NHL and NFL** (+0.3, +1.2 and −1.2 pp). The flags isolate the misses. The TOP_BAND cap was chosen by looking at NBA, so its NBA Brier gain is in-sample. The NFL gain is a semi-independent check, and both are tiny (−0.0003 and −0.0001).

---

## 5. Per-sport transfer: analog, data, expected effect, test plan

### 5.1 NBA

- **Analogs.** Every row applies as written. Row 9 becomes star or starter availability.
- **Data.** Kalshi bid and ask for Dec 3–26 (offered and placed), DraftKings two-way lines (344 games), play-by-play, production forecasts, and an ESPN injury feed (the only decision-time availability feed for any sport).
- **Expected effect on leg hit probability:**
  - `*PROT` YES under 96c: about −5 pp (T1).
  - 97c+ standard legs: about −2.4 pp against the ask (T2).
  - Proportional devig on sportsbook-anchored 90c legs: understated by about 2.6 pp (P5). This mis-ranks legs; it does not make them miss.
  - Steam passes through one for one.
  - Every other row is null against the mid.
- **Test plan.** Forward-count S559_PROT_LT96 and S559_TOP_BAND on graded legs after the holdout is unsealed (section 8). Score S1 (power devig, CLA-188) on sportsbook-anchored NBA legs.

### 5.2 NCAAB (research only; banned on live tickets)

- **Analogs.** As NBA. Row 9 has no injury source.
- **Data.** DraftKings closes and play-by-play for 2,233 games; Kalshi bid and ask to Dec 23.
- **Expected effect.**
  - The proportional devig understates 0.90+ favourites by 2.86 pp, the strongest devig cell of any sport.
  - The alt-spread margin formula is −3.14 pp on NO "favourite by more than L".
  - Placed 80–95c legs run 2–3 pp under the ask.
- **Test plan.** No live use. Keep NCAAB as the placebo arm for transfer tests (CLA-544).

### 5.3 NHL

- **Analogs.** Row 9 is native (goalie). Row 4 needs an empirical table, because NHL totals are under-dispersed and NB2 does not apply.
- **Data.**
  - 4,535 finals.
  - 139 games with a DraftKings close moneyline and total.
  - Kalshi bid and ask.
  - 600 games of play-by-play, archived Dec 28.
  - No decision-time lineup feed: ESPN summary injuries are post-game lists (CLA-553).
- **Expected effect.**
  - Normal-SD total ceilings: −4.3 pp (CLA-188) and −4.1 on placed legs (T6, n 51).
  - Devig: immaterial.
  - Backup goalie: a fading effect, veto flag at most.
  - Points NO 80–85c: +6.3 against the mid (S544-2 shadow).
  - D-men SOG matchup: lead (CLA-513).
- **Test plan.** Run S2b (empirical tail table) as a shadow on every `KXNHLTOTAL` NO leg (section 8). Close or drop FBQ-421 as simulator coverage.

### 5.4 NFL

- **Analogs.** Row 9 becomes QB and skill-player inactives; row 6 is drive-level simulation.
- **Data.**
  - `nfl_games.csv` (1999–2026 closes).
  - Weekly player CSVs.
  - 845 placed contracts with an ask (39 `*PROT`, about 15 dates).
  - Placed legs have no bid and no phase. 918 of 2,428 ticket-legs lack an ask (CLA-553).
- **Expected effect.**
  - `*PROT` YES under 96c: about −17 pp (T1, 36 legs, wide error).
  - 97c+ standard: −1.7 pp.
  - Total floors are 1.8 pp safer than the live normal curve says, and far ceilings 0.9 pp less safe.
  - Devig ordering as NCAAB, not significant.
- **Test plan.**
  - Log bid, ask and `pcal` on every NFL leg. This is the blocker for rows 7, 10 and 11.
  - Capture stamped inactives 90 minutes before kickoff (row 9).
  - Forward-count S559_PROT_LT96 over the remaining 2026 regular season and playoffs.

### 5.5 NCAAF

- **Analogs.** As NFL. Row 9 becomes bowl opt-outs.
- **Data.** 309 ESPN summaries, a bowl line path, and 53 placed contracts.
- **Expected effect.** Opt-outs are priced. Floors run 2.5 pp safer than the normal curve on 36 legs. Everything else cannot be measured.
- **Test plan.** None useful before the 2027 season. Record the same fields as NFL.

### 5.6 MLB (off-season until late March 2027)

- **Analogs.** Row 9 becomes the probable-pitcher scratch. Row 2 can be tested (six books). Row 4 is native: NB2 fits.
- **Data.** 10,453 game closes with quorum (2021–2025), 86,649 walk-forward tail legs, Statcast samples, and schedules that list probables, not confirmed starters. No MLB Kalshi contract with an ask is on disk.
- **Expected effect.**
  - Normal-SD ceilings: −2.55 pp. Floors: +3.16. Walk-forward NB2 is within 0.3 (CLA-188).
  - Consensus quorum: under 1 pp (T5).
  - Tail × margin double misses at 2–2.5 times independence (CLA-548).
- **Test plan.** Before Opening Day 2027:
  - Wire S2a (NB2) as a shadow.
  - Capture stamped lineups and starters.
  - Score the first 30 slates of MLB Kalshi legs for rows 10–12.

---

## 6. Impact on the six priorities

| Priority | What this transfer changes |
|---|---|
| **Protected star floors** | The live gate lacks a 96c floor on `*PROT` YES, which both NBA and NFL support (T1). Under Blaine's standing order, every YES prop stays `*PROT`. The research recommendation is to choose `*PROT` YES legs asked 96c or more; if a player's 96c+ rung is at its exposure cap, switch to another player rather than take a tighter rung. NHL, NCAAF and MLB have no `*PROT` YES props, so this rule cannot transfer there. |
| **Right-tail breakouts** | No row in this table improves right-tail legs in any sport. NBA and NCAAB normal tails are fine. NFL and NCAAF floors are safer than claimed, so their right-tail ceilings are slightly *less* safe (−0.9 pp, NFL). |
| **Independent extreme tail-total / spread boosters** | In NHL and MLB, the "NB2/ZIP is covered" claim is false for the live path. A normal-curve "94%" NHL or MLB ceiling is a 90–92% leg (CLA-188; T6 agrees on placed NHL legs). Use S2a/S2b in shadow. NCAAB alt-spread NO is overstated 3.1 pp, but NCAAB is banned. Cross-game independence holds in all six sports (CLA-548). |
| **Dabble 16-leg accuracy** | Every Dabble slip has exactly 16 legs. A 2.5 pp per-leg overstatement on MLB or NHL tail ceilings turns a claimed 0.94^16 = 37.2% slip into about 0.915^16 = 24.2%. The proportional devig, by contrast, *understates* favourites, so it costs ranking accuracy, not slip hit rate. |
| **Combo multiplier efficiency** | 97c+ legs add almost no multiplier and carry about 2–4 pp of hidden miss risk (T2). A leg at 99c that hits 95% pays a 1.01× multiplier for a 5% chance of losing the ticket. Prefer 90–96c legs that hit at the ask over 97c+ padding. Fills charge +2.0% per same-game leg, the same in every sport (CLA-548). |
| **Pre-bet and post-mortem auditing** | Add the four S559 flags to pre-bet snapshots as tags, not vetoes (section 7). In post-mortems, attribute each miss to a flag cell, so the forward counts in section 8 accumulate. NFL and NCAAF audits are blind until bid, ask and phase are logged. |

---

## 7. Shadow output and prototype

### 7.1 Schema `cla559.not_a_gap_shadow.v1` (one row per candidate leg at build time)

| Field | Type | Definition |
|---|---|---|
| `schema` | string | `"cla559.not_a_gap_shadow.v1"` |
| `ticker`, `side` | string | Kalshi market ticker and `yes`/`no` |
| `sport` | enum | `nba`, `ncaab`, `nhl`, `nfl`, `ncaaf`, `mlb` (normalise `cbb` and `cfb`) |
| `series` | string | Ticker prefix before the first `-` |
| `asof_utc` | string | Quote time; must be before the game start |
| `ask`, `bid`, `mid` | number | Own-side quote; `mid = (ask + bid)/2` when both exist |
| `p_use` | number | Production leg probability, unchanged except for S559_TOP_BAND in shadow: `min(p_use, 0.96)` |
| `flags` | array | Subset of the four flags below |
| `cells` | array | `coverage_matrix.jsonl` keys `(row, sport)` that the leg depends on, with their status |
| `y` | 0/1/null | Filled at grading |

Flags (all shadow: no live effect until Blaine says yes):

| Flag | Condition | Measured (placed, pre-Dec 27) | Intended use |
|---|---|---|---|
| `S559_PROT_LT96` | `series` ends in `PROT`, `side == "yes"`, `ask < 0.96` | NBA 83.3% vs 88.3 (454); NFL 69.4% vs 86.3 (36) | Choose another player's 96c+ `*PROT` rung; never drop Protected Picks |
| `S559_TOP_BAND` | not `*PROT`, `ask >= 0.97` | NBA 95.4% vs 97.8 (174); NFL 95.6% vs 97.1 (45) | Shadow `p_use = min(p_use, 0.96)` in joint-probability and EV maths |
| `S559_NORMAL_TAIL_MISFIT` | `series` matches `^KX(NHL|MLB)TOTAL`, `side == "no"`, and the anchor is the live normal curve | NHL 82.4% vs 86.5 (51) | Score S2b (NHL) or S2a (MLB) beside the live anchor |
| `S559_NCAAB_BANNED` | sport is NCAAB | 87.0% vs 89.4 (523) | Audit only; the gate already refuses these |

### 7.2 Prototype (Python, **not executed**; the jq stage in the README did run)

```python
# cla559_not_a_gap_shadow.py  (research prototype; never imported by live code)
import re

PROT_FLOOR = 0.96
TOP_BAND = 0.97
TOP_CAP = 0.96
TAIL_RE = re.compile(r"^KX(NHL|MLB)TOTAL")
SPORT_MAP = {"cbb": "ncaab", "cfb": "ncaaf"}

def flags_for(leg: dict) -> list[str]:
    series = leg["series"].upper()
    side = leg.get("side", "yes").lower()
    ask = leg.get("ask")
    sport = SPORT_MAP.get(leg["sport"], leg["sport"])
    out = []
    if ask is None:
        return out
    prot = "PROT" in series
    if prot and side == "yes" and ask < PROT_FLOOR:
        out.append("S559_PROT_LT96")
    if not prot and ask >= TOP_BAND:
        out.append("S559_TOP_BAND")
    if TAIL_RE.match(series) and side == "no" and leg.get("anchor") in (None, "normal_sd"):
        out.append("S559_NORMAL_TAIL_MISFIT")
    if sport == "ncaab":
        out.append("S559_NCAAB_BANNED")
    return out

def shadow_row(leg: dict, cells: dict) -> dict:
    f = flags_for(leg)
    p = leg.get("p_use", leg.get("ask"))
    if "S559_TOP_BAND" in f and p is not None:
        p = min(p, TOP_CAP)
    sport = SPORT_MAP.get(leg["sport"], leg["sport"])
    return {
        "schema": "cla559.not_a_gap_shadow.v1",
        "ticker": leg["ticker"], "side": leg.get("side", "yes"), "sport": sport,
        "series": leg["series"], "asof_utc": leg.get("asof_utc"),
        "ask": leg.get("ask"), "bid": leg.get("bid"), "mid": leg.get("mid"),
        "p_use": p, "flags": f,
        "cells": [c for c in cells.get(sport, []) if c["status"] not in ("OK", "NULL")],
        "y": None,
    }
```

### 7.3 Coverage-claim lint, for future gap audits (pseudocode)

```
for each claim "idea X is covered" in an audit table:
    for sport in [nba, ncaab, nhl, nfl, ncaaf, mlb]:
        cell = coverage_matrix[(row(X), sport)]
        if cell.status in {NF, NONE, D, N, S}:   report "covered in name only for <sport>"
        if cell.status in {MIS, MIS-w, GATE, REV}: report "studied, but live path differs for <sport>"
    if every cited study for X is launched or held: report "no finished evidence"
```

Running this lint by hand on the 12 rows gives this list of false "not a gap" claims to correct in the audit file:

- Row 1 (NBA, NCAAB, NFL).
- Row 4 (NHL, MLB, NCAAB alt-spread, NFL, NCAAF).
- Row 6 (NHL, NFL, NCAAF, MLB).
- Row 7 (NFL, NCAAF, MLB).
- Row 11 (NBA top band).
- Row 12 (NBA and NFL `*PROT`).

---

## 8. Promotion criteria and multiple-testing ledger

Looks in this brief:

| Test | Looks |
|---|---|
| P1 | 29 cells |
| P2 (NBA) | 12 |
| P2b (NHL) | 12 |
| P3 | 8 |
| P4 | 12 |
| P6 | 6 |
| Shadow scoring | 12 |
| **Total** | **91** |

A Bonferroni bar of 0.05/91 two-sided gives |z| ≥ 3.3. The only cell past it, NBA `*PROT` under 96c, re-scores evidence that is already logged (CLA-296). **0 promotions.**

Forward rules. They count only legs graded after the Dec 27+ holdout is unsealed, and they run on single contracts or paper tickets first, per the standing orders:

| Candidate | Promote when | Kill when |
|---|---|---|
| S559_PROT_LT96 as a gate rule (NBA, NFL) | 300+ forward flagged NBA legs **and** 60+ NFL legs, each sport's gap to the ask ≤ −3 pp with forward t ≥ 3.0 (date-clustered), and 96c+ `*PROT` legs not below their ask | Either sport's forward gap > −1 pp on 150+ legs |
| S559_TOP_BAND cap (all sports) | 400+ forward 97c+ legs across sports, hit rate ≤ ask − 1.5 pp with t ≥ 3.0, and capped Brier < ask Brier in at least 2 sports | Hit rate ≥ ask on 400+ legs |
| S2a / S2b count tails (CLA-188 owns these) | As CLA-188 §10; T6 adds NHL placed legs as a second forward stream | As CLA-188 |
| Row-2 consensus (any sport) | Not a candidate: MLB bound under 1 pp | — |

Keep one untouched holdout: the last 20% of forward dates per sport is never used to tune a threshold. Count every version tested here (91 looks) in the multiple-testing ledger.

Nothing here changes live code. A 96c `*PROT` floor in `preplacement_gate.py` would be a live-code change. Under the research-only hold of Dec 27, 12:36 PM PT, only Blaine can approve it.

---

## 9. Limits

- **Placed contracts are selected.** T1, T2, T4 and T6 measure the ask on legs our picker chose. Offered-leg panels (CLA-545, CLA-548, CLA-549) agree on T2. Only placed legs carry `*PROT` NFL data.
- **NFL `*PROT` rests on about 3 slates.** The date-clustered SE (9.6 and 17.5 pp in the two bands) is far wider than the binomial one.
- **Dataset A has no bid**, so this brief cannot score devig on placed Kalshi legs. It ends Dec 25, and MLB rows carry no ask.
- **The NHL moneyline sample is 139 games** and the NBA 0.80+ band is 43 games. Both are enough to check the method ordering, not to fit anything.
- **The MLB quorum contrast is confounded with season** (6+ books only from 2022).
- **Live-code line references** (`prewarm_pool.py:622, 863–904`) come from CLA-188 (read Dec 27). `preplacement_gate.py` was read at 02:20 PT Dec 28 (4,219 lines). Other agents edit these files.

---

## 10. Files

- `research/claude_architect/reports/CLA-559_scripts/coverage_matrix.jsonl`: the 72-cell coverage ledger.
- `…/p1_ask_by_sport_band.jsonl`, `p3_drift_by_sport.jsonl`, `p5_devig_spread.json`, `p6_prot_by_sport_month.json`: test outputs.
- `…/nba_ml.jsonl`, `nhl_ml.jsonl`: moneyline extracts.
- `…/shadow_dataset_a.jsonl`: `cla559.not_a_gap_shadow.v1` rows for 6,229 placed contracts.
- `…/README.md`: every program body, check values and traps.
