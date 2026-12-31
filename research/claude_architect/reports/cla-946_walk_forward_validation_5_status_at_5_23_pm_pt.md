# CLA-946 — Walk-forward validation, pass 4: "5. Status at 5:23 PM PT" (GB-145 section 5)

**Author:** Claude Architect, Worker 4 · **Written:** Wed Dec 30 2026, 6:28–6:58 AM PT · **Status:** research, spec and shadow only.

**Guardrails.** No SQLite database was opened (not `master.db`, `pm.db`, `snapshots.db` or `odds_hist.db`) and no `-wal`/`-shm` file. No order or RFQ was sent. No production code, daemon, commit or push was touched. The research-only hold of Dec 27, 12:36 PM PT applies: nothing here enters a live ticket or a Dabble slip until Blaine has seen it and said yes.

**Holdout.** Every outcome used is from a game dated Dec 26, 2026 or earlier. Dec 27–29 fill rows were read for quotes, clocks and leg classes only; the forward file written here carries no result field (section 7).

**Runner.** `python3` needs approval in this runner, so every number comes from inline one-line `jq` programs (bodies in `CLA-946_scripts/README.md`). The Python file in section 9 is an **unexecuted** prototype.

**Evidence tags.** **[M]** measured in this run · **[R]** taken from a named repo report or its extract · **[S]** spec or proposal.

---

## 0. Bottom line

**Verdict: reject.** No clock-status feature improves hit rate or calibration of 90%+ legs out of sample. Nothing is proposed for promotion. One flag is retired, one is demoted to logging, and one new idea was tested and closed.

1. **The topic is a queue-status note, not a forecast.** Pass 1 (CLA-180) checked its facts and tested the clock readings on placed legs. Eleven later briefs reused it (section 1). This pass runs three tests none of them ran, on data none of them used for this question.
2. **Pass 1's frozen status shifts fail on an unselected in-play universe [M].** On 7,756 first-seen NBA spread and total rungs at ask 90¢+ (111 games, 15 slates, Dec 11–26), legs in the first hour of play hit **94.0% against a 94.7¢ ask: −0.65 pp, date-clustered SE 1.25**. Pass 1 measured −7.2 and −3.3 pp on placed legs. Its frozen shifts over-correct by 0.9 to 1.4 pp and make the Brier score worse in all three status buckets. An expanding-window refit also loses to the plain ask (+0.00023, SE 0.00014; better on 4 of 10 test slates).
3. **The first-hour shortfall is one slate [M].** On Dec 23 the unselected market itself ran **−7.8 pp** in the first hour (623 units, 15 games). Without Dec 23 the first-hour gap is **+0.48 pp** (SE 0.76, 14 slates). Our placed first-hour legs on Dec 23 ran −5.2 pp, so they did no worse than the market that night. Dec 23 supplied 94 of pass 1's 181 first-hour legs.
4. **New test, closed: "how the slate is going so far" does not predict later games [M].** The running residual of games already finished has slope **−0.10 (SE 0.11)** on later 90%+ legs (3,243 legs, 272 games, 14 slates). When the slate was running 5 pp under its prices, later legs hit 1.6 pp over their mid. A walk-forward adjustment loses to the mid (+0.00010, SE 0.00010).
5. **The only in-play signal that replicates is quote width, which is already a rule.** In-play rungs with a quote 5¢ or wider hit 10.2 pp under their ask (126 units, date-clustered z −3.5) and are calibrated at the mid. That is the existing "floor on min(ask, tight mid)" rule (CLA-692, CLA-700, CLA-781) [R], reproduced here on an unselected sample.
6. **Flags.** `INPLAY_96_PLUS` meets pass 1's own retire condition on the unselected sample (3,607 units, +0.63 pp against the mid, 95% interval −0.8 to +2.0). `INPLAY_FIRST_HOUR` becomes a logged clock field with no action.
7. **Sealed forward census [M].** Dec 27–29 fills hold 71 first-hour units at 90¢+ on 2 slates. That is 12% of the 600 pass 1 required. The frozen forecast (65.5 hits) and the ask (66.7 hits) differ by 1.1 hits, about half a standard deviation, so opening the holdout cannot settle this flag.
8. **Research status [M, R].** 161 multiple-testing ledgers hold 2,111 rows and **zero promotions**. Of 27 shadow leads with a recorded re-test, 22 were retired or null, 3 shrank or were absorbed by an existing rule, and 2 are still alive. The one production constant pass 1 tracked (`NFL_MIN_MARGIN`) is unchanged.

Dollar reading: pass 1 priced the first-hour flag at $0.61 per $5 ticket if it were real. On unselected data it is worth $0.00, because the gap is not there.

---

## 1. What earlier passes established (not repeated here)

| Brief | Lens | Finding that still stands [R] |
|---|---|---|
| CLA-180 (pass 1) | Walk-forward | Status facts true. Pre-game lead time rejected. First-hour in-play placement −3 to −5 pp at 90¢+, shadow only, 60% of legs from two slates. Stamp and register proposed. |
| CLA-270, CLA-296 | Prototype | Evidence-status ledger built from the run logs. A class's earlier track record is not a usable status: flagged cells hit 0.7 pp above their mid on 16,267 legs. The queue file is not a reliable record of evidence. |
| CLA-365, CLA-402 | Leg rules | All eight queued jobs delivered; none produced a promotable rule. A class × band offset was worse than the plain ask on 2,554 placed legs. Same-game legs cost price, not accuracy. |
| CLA-459, CLA-490 | Post-mortem | The 9 graded tickets placed after the status note ($44.83) all lost. Only the standing rules (drop `*PROT` YES under 96¢, unprotected YES, NCAAB) beat a random-drop placebo. |
| CLA-551, CLA-579 | Cross-sport | Evidence status at placement: untested classes ran −3.4 pp raw and −0.8 pp (z −0.64) after date, sport and class controls. Status does not borrow across sports. |
| CLA-644, CLA-677, CLA-700 | Live and sharp | In-game shortfall on placed legs is a quote-shape effect: tight in-game mids are calibrated, non-tight books run −8.8 pp against the ask. |
| CLA-795, CLA-837 (sibling in-play briefs) | In-play grid | Market 0–20 min −0.79 pp at 85–99¢; lead-reversal and same-game caps rejected. |

**What is new in pass 4.** (a) Pass 1's exact buckets and frozen parameters scored on a data source it never touched, with the 90¢+ and 96¢+ bands, booster classes, actual game quarter and a by-slate view. (b) A slate-level status feature tested for the first time. (c) A quote-only forward census against pass 1's promotion criteria. (d) A count of what happened to status labels across the research record.

---

## 2. Data, units and leakage control

| Panel | Source | Rows | Dates | Used for |
|---|---|---:|---|---|
| In-play grid | `CLA-837_scripts/gj.jsonl` (the CLA-795 grid joined to score; NBA spread and total rungs, 5-minute steps, paired YES and NO asks) | 92,701 quote rows → 15,994 units at ask 80¢+ | Dec 11–26, 15 slates, 111 games | Sections 3 and 4 |
| Tracker universe | `CLA-781_scripts/g781.jsonl` (one decision row per settled leg at tip − 30 min; NBA props, NHL points, NCAAB lines) | 32,100 legs → 940 games with a tight mid at 85¢+ | Dec 3–26, 22 slates | Section 5 |
| Placed fill slots | `CLA-884_scripts/fx.jsonl` (lead to start, class, ask; outcome attached only for ticker tokens through `26DEC26`) | 9,565 slots → 3,257 units | Dec 23–29 | Sections 4.3 and 7 |
| Ledgers | `reports/*/multiple_testing_ledger.jsonl` | 161 files, 2,111 rows at 6:40 AM | Dec 26–30 | Section 8 |

**Units.**
- *Grid unit:* the first observation of a rung and side inside a status bucket, with ask 80¢+. One rung can appear once per bucket.
- *Status buckets on the grid:* `L0_15` (0–14 min from grid start), `L15_60`, `L60p`. Bands: 80–90¢, 90¢+, 96¢+ by ask.
- *Placed unit:* one row per leg, slate and status bucket, ask averaged (pass 1's definition).
- *Gap:* hit rate minus price, in percentage points (pp). *Mid:* (YES ask + 1 − NO ask) / 2. *Width:* YES ask + NO ask − 1.
- *SE:* clustered by game unless a table says "date".

**Clock alignment, checked [M].** At grid minute 0 the game clock reads zero on 79% of rows; by minute 5 the median is 172 seconds of game time. So the grid starts at about the actual tip. Pass 1 measured from the *scheduled* start, which is roughly 10 minutes earlier in the NBA. The grid's `L0_15` therefore overlaps pass 1's `LIVE_0_15MIN` and the start of its `LIVE_15_60MIN`. I report the frozen shift for the same-named bucket and note where the other mapping changes the reading.

**Leakage control.**
- Pass 1's shifts (−0.381, −0.249, −0.142 on the log-odds scale) were frozen on Dec 27 at 1:41 AM from placed legs. The grid was built on Dec 28 by a different brief from Kalshi candles, so nothing here was used to fit them.
- The expanding-window fit uses only slates strictly before the test slate and starts testing at the sixth slate.
- Section 5 uses, for each target game, only games that tipped at least 3.5 hours earlier. They have finished before the target's decision time of tip − 30 minutes.

**Limits.**
- The grid holds NBA game lines only. No unselected in-play prop quotes are readable in this runner (the tracker stops at the tip; the listener files are zstd).
- The grid and pass 1's placed panel share calendar dates. The instruments differ, but a slate-wide shock shows in both. That is finding 3, not a defect.
- Units from one game are strongly dependent. The date-clustered SE on first-hour units is 1.25 pp against a binomial 0.35 pp, a design effect of about 13.

---

## 3. Test A: pass 1's status shifts on the unselected in-play grid

### 3.1 Headline table, ask 90¢+ [M]

| Status | Units | Games | Hit | Ask | Mid | Hit − ask, pp (SE) | Hit − mid, pp (SE) | Hit − frozen-shift p, pp (SE) | Brier, ask | Frozen minus ask (SE) |
|---|---:|---:|---:|---:|---:|---|---|---|---:|---|
| `L0_15` | 2,184 | 111 | 93.45% | 94.37¢ | 93.70¢ | −0.92 (1.04) | −0.25 (1.04) | +1.44 (1.05) | 0.06069 | +0.00027 (0.00053) |
| `L15_60` | 2,376 | 111 | 94.57% | 94.97¢ | 94.30¢ | −0.40 (0.92) | +0.27 (0.92) | +0.91 (0.92) | 0.05078 | +0.00018 (0.00027) |
| `L60p` | 3,196 | 111 | 95.87% | 95.31¢ | 94.26¢ | +0.56 (0.55) | +1.61 (0.52) | +1.22 (0.55) | 0.03853 | +0.00011 (0.00010) |

- No bucket differs from its ask by one standard error in the first hour.
- The frozen shift is too large in every bucket and worsens the Brier score in all three. If the smaller −0.249 shift is applied to `L0_15` instead (the other clock mapping), the residual is still about +0.4 pp.
- At 80–90¢ the picture is the same: first-hour gaps −0.56 (SE 1.47) and −0.04 (SE 1.19) on 1,899 and 2,824 units, and the frozen shift costs +0.0027 and +0.0013 Brier.

First hour pooled, with date clustering: 4,560 units, **−0.65 pp against the ask (SE 1.25)**, +0.02 pp against the mid (SE 1.25), negative on 6 of 15 slates.

### 3.2 By class, ask 90¢+ [M]

| Class | Status | Units (games) | Hit | Ask | Hit − ask, pp (SE) | Hit − mid, pp (SE) |
|---|---|---:|---:|---:|---|---|
| Total NO Over (tail-total booster) | `L0_15` | 447 (110) | 92.84% | 93.37¢ | −0.53 (2.33) | +0.25 (2.33) |
| | `L15_60` | 555 (100) | 95.50% | 94.50¢ | +1.00 (1.60) | +1.81 (1.60) |
| | `L60p` | 795 (110) | 96.23% | 95.25¢ | +0.98 (1.09) | +2.13 (1.07) |
| Spread NO (alt-spread booster) | `L0_15` | 1,246 (111) | 93.82% | 94.94¢ | −1.12 (1.33) | −0.51 (1.33) |
| | `L15_60` | 1,257 (111) | 94.75% | 95.28¢ | −0.53 (1.30) | +0.02 (1.30) |
| | `L60p` | 1,432 (111) | 96.65% | 95.65¢ | +0.99 (0.75) | +1.64 (0.74) |
| Total YES floor | `L0_15` | 491 (105) | 93.08% | 93.85¢ | −0.77 (2.47) | −0.05 (2.47) |
| | `L15_60` | 553 (98) | 93.13% | 94.81¢ | −1.68 (2.28) | −0.87 (2.28) |
| | `L60p` | 728 (107) | 94.92% | 95.28¢ | −0.36 (1.36) | +1.28 (1.30) |
| Spread YES | `L60p` | 241 (79) | 92.95% | 93.61¢ | −0.67 (1.96) | +0.64 (1.96) |

Tail-total boosters show no first-hour penalty: 1,002 first-hour units, +0.32 pp against the ask (date SE 1.32), negative on 4 of 15 slates. This agrees with pass 1's placed line-NO legs (+2.0 in play, +2.1 pre-game).

### 3.3 The 96¢+ flag [M]

| Status | Units | Hit | Ask | Hit − ask, pp (SE) | Hit − mid, pp (SE) |
|---|---:|---:|---:|---|---|
| `L0_15` | 828 | 95.89% | 97.15¢ | −1.25 (1.04) | −0.61 (1.04) |
| `L15_60` | 1,105 | 96.74% | 97.62¢ | −0.88 (0.95) | −0.17 (0.95) |
| `L60p` | 1,674 | 98.51% | 97.87¢ | +0.63 (0.47) | +1.77 (0.41) |
| All in play (date-clustered) | 3,607 | | | −0.26 (0.80) | +0.63 (0.71) |

- Pass 1's `INPLAY_96_PLUS` evidence was 34 of 38 placed legs. On 3,607 unselected units the gap is −0.26 pp. The 95% interval against the mid is −0.8 to +2.0: it includes zero and excludes −2 pp, which is pass 1's retire condition (written for 300 placed shadow rows).
- The largest negative cell is first-hour total YES floors at 96¢+: 367 of 387 (94.8%) against about 97.3¢, two cells at z near −1.0 each. It is one of about 30 cells and is not logged as a lead.
- Late in the game the mid under-states 96¢+ legs by 1.8 pp while the ask is right. The cause is in section 3.6: wide late quotes drag the mid down.

### 3.4 Expanding-window walk-forward, ask 90¢+ [M]

Design as in pass 1: per-status shift of the price on the log-odds scale, fitted on all earlier slates, shrunk towards the pooled shift with 200 pseudo-legs. Test slates Dec 16–26: 5,797 units, 83 games, 10 slates.

| Probability used | Brier | Paired difference (SE) |
|---|---:|---|
| Ask | 0.04937 | |
| Mid | 0.04858 | −0.00079 against the ask (0.00038) |
| Ask + pooled shift | 0.04955 | |
| Ask + status shift | 0.04960 | **+0.00023 against the ask (0.00014)**; +0.00005 against the pooled shift (0.00005) |
| Mid + status shift | 0.04882 | +0.00025 against the mid (0.00025) |

- By bucket the status shift loses in all three: +0.00043 (`L0_15`, SE 0.00021), +0.00015, +0.00016.
- It beats the ask on 4 of 10 test slates.
- The last fitted shifts (7,196 training units) are −0.18, −0.11 and +0.12, against pass 1's −0.38, −0.25 and −0.14.
- The mid beats the ask by about two standard errors. No status term adds to either.

**Selection.** Top 16 units per test slate (160 picks; ties broken by ticker):

| Ranked by | Hits of 160 | Picks in the first hour |
|---|---:|---:|
| Ask | 158 | 74 |
| Ask + status shift | 158 | 1 |
| Mid | 159 | 65 |
| Mid + status shift | 160 | 2 |

The status shift moves 73 picks out of the first hour and changes no hit count against the ask ranking. At 98–99¢ the test has almost no power; it shows only that avoiding the first hour bought nothing.

### 3.5 By actual game quarter [M]

Pass 1 listed "actual game state" as not established. The grid carries the game clock for 108 games. Units are the first observation per rung, side and quarter at ask 90¢+.

| Quarter | Units | Hit | Ask | Hit − ask, pp (SE) | Hit − mid, pp (SE) |
|---|---:|---:|---:|---|---|
| Q1 | 3,042 | 93.16% | 93.50¢ | −0.34 (0.99) | +0.35 (0.99) |
| Q2 | 3,510 | 94.19% | 94.22¢ | −0.03 (0.84) | +0.64 (0.84) |
| Q3 | 3,948 | 95.42% | 94.49¢ | +0.93 (0.61) | +1.69 (0.60) |
| Q4 | 4,255 | 95.39% | 95.10¢ | +0.29 (0.68) | +1.18 (0.67) |

Q1 by half of the sample: +0.84 pp (SE 1.17) on Dec 11–18 and −1.57 pp (SE 1.61) on Dec 19–26. NO lines in Q1: −0.25 (SE 1.12). YES lines in Q1: −0.59 (SE 2.33).

CLA-868 reported an in-play loss of −8.4 pp in the first 25% of the game [R]. The unselected market shows −0.3 pp in the first quarter. That loss is not a property of the game clock.

### 3.6 Quote width [M]

| Window | Width | Units (games) | Hit | Ask | Mid | Hit − ask, pp (SE) | Hit − mid, pp (SE) |
|---|---|---:|---:|---:|---:|---|---|
| First hour | 1¢ | 3,446 (111) | 93.99% | 94.73¢ | 94.23¢ | −0.74 (0.98) | −0.24 (0.98) |
| First hour | 2–4¢ | 1,097 (110) | 94.26% | 94.56¢ | 93.48¢ | −0.30 (1.39) | +0.78 (1.39) |
| First hour | 5¢+ | 17 (9) | 88.2% | 93.1¢ | 84.5¢ | −4.9 (6.5) | +3.7 (5.7) |
| Later | 1¢ | 2,551 (111) | 96.24% | 95.38¢ | 94.88¢ | +0.85 (0.59) | +1.35 (0.59) |
| Later | 2–4¢ | 536 (103) | 96.64% | 95.15¢ | 94.01¢ | +1.49 (0.89) | +2.63 (0.89) |
| Later | 5¢+ | 109 (48) | 83.49% | 94.50¢ | 81.00¢ | **−11.0 (3.5)** | +2.5 (3.2) |

All 5¢+ units at ask 90¢+: 126 units, **−10.2 pp against the ask (date-clustered SE 2.9, z −3.5)**, +2.7 pp against the mid (SE 2.4).

- Wide in-play quotes are rare (0.4% of first-hour units, 3.4% later) and are where the ask fails.
- This is CLA-700's placed-leg finding on an unselected sample. It is a replication of an existing rule, not a new one, and the standing "floor on min(ask, tight mid)" already removes these legs.
- It is a property of the quote, not of the clock: only 17 of the 126 wide units are in the first hour.

---

## 4. The first-hour shortfall is one slate

### 4.1 By slate, ask 90¢+ [M]

| Slate | Games | First-hour units | Hit − ask, pp | Later units | Hit − ask, pp |
|---|---:|---:|---:|---:|---:|
| Dec 11 | 1 | 43 | −18.0 | 25 | +4.4 |
| Dec 12 | 8 | 320 | −3.1 | 226 | −1.6 |
| Dec 13 | 6 | 250 | +3.1 | 176 | +3.1 |
| Dec 14 | 11 | 447 | −0.8 | 333 | +2.2 |
| Dec 15 | 2 | 83 | +5.7 | 56 | +2.7 |
| Dec 16 | 13 | 546 | +0.8 | 378 | −0.7 |
| Dec 17 | 3 | 119 | +5.4 | 85 | +2.2 |
| Dec 18 | 12 | 484 | +2.1 | 340 | +1.9 |
| Dec 19 | 4 | 169 | +1.8 | 121 | −1.1 |
| Dec 20 | 10 | 412 | +3.9 | 295 | +3.4 |
| Dec 21 | 10 | 400 | −2.2 | 271 | +1.4 |
| Dec 22 | 3 | 123 | +0.4 | 85 | +3.7 |
| **Dec 23** | **15** | **623** | **−7.8** | 422 | −3.6 |
| Dec 25 | 5 | 210 | −4.3 | 154 | −0.4 |
| Dec 26 | 8 | 331 | +1.7 | 229 | +0.2 |

### 4.2 Robustness [M]

| Cell (date-clustered) | Units | Slates | Hit − ask, pp (SE) | Slates negative | Leave-one-slate-out range, pp |
|---|---:|---:|---|---:|---|
| First hour, 90¢+ | 4,560 | 15 | −0.65 (1.25) | 6 | −1.10 to +0.48 |
| `L0_15` | 2,184 | 15 | −0.92 (1.55) | 8 | −1.44 to +0.42 |
| `L15_60` | 2,376 | 15 | −0.40 (1.04) | 6 | −0.80 to +0.53 |
| Later | 3,196 | 15 | +0.56 (0.73) | 5 | +0.27 to +1.18 |
| First hour, 96¢+ | 1,933 | 15 | −1.04 (0.96) | 6 | −1.34 to −0.23 |
| First hour without Dec 23 | 3,937 | 14 | **+0.48 (0.76)** | 5 | +0.08 to +0.80 |

Removing Dec 23 flips the sign. No other single slate does.

### 4.3 Placed legs against the market on the same slate [M, R]

| Dec 23, first hour, 90¢+ | Units | Hit | Price | Gap, pp |
|---|---:|---:|---:|---:|
| Unselected game-line market (grid) [M] | 623 | | | −7.8 |
| Our placed legs (`fx.jsonl`, 7 games) [M] | 94 | 82 (87.2%) | 92.4¢ | −5.2 |

Placed first-hour legs on Dec 23 by class: player NO ceilings 36 of 39, `*PROT` YES under 96¢ 28 of 35, unprotected YES props 11 of 11, game YES 5 of 6, game NO 2 of 3. Seven of the twelve misses were `*PROT` YES under 96¢, the class the standing evidence already bars.

- Dec 23 supplied 94 of pass 1's 181 first-hour legs. Pass 1 reported that dropping Dec 18 and Dec 23 left 66 of 72 at about 94¢.
- The other heavy slate in pass 1, Dec 18, ran +2.1 pp in the market's first hour.
- CLA-795 showed the same thing at game level: the market in the nine games holding placed 0–20 minute legs ran −8.41 pp, and placed legs net of it were +0.75 (SE 5.17) [R]. CLA-887 found no pre-tip flag that identifies such games [R].
- Clock note: the `fx` lead is measured to the pool start, which is the tip plus 10 minutes on NBA legs (CLA-884) [R], so its buckets sit about 10 minutes later than pass 1's.

**Reading.** The first-hour flag recorded a bad night for NBA favourites and extremes, bought while it was happening. A clock cannot see that coming. The next section tests whether the slate's own running results can.

---

## 5. Test S (new): does the slate's running result predict legs in later games?

**Hypothesis.** This is the literal meaning of a status time: at 5:23 PM on Dec 26, 17 of 21 games had started. If a slate that is running under its prices keeps doing so, a mid-slate stamp ("legs settled so far: −X pp") would be a usable veto for late waves. Earlier briefs measured unconditional cross-game correlation (about zero: CLA-087, CLA-683) [R]. None ran the directional, as-of version.

**Design.**
- Legs: `g781` decision rows with a two-sided mid, width 5¢ or less and mid 85¢+. Residual = hit − mid.
- For each target game G, the earlier set is every game on the same slate that tipped at least 3.5 hours before G. `x` = pooled residual of the earlier set, required to hold at least 50 legs (30 for the same-sport version).
- Test: leg-weighted regression of G's residuals on `x`, SE clustered by slate. Then an expanding-window adjustment `p = mid + k·x`, with `k` refitted on earlier slates.

### 5.1 Regression [M]

| Earlier set | Target legs | Games | Slates | SD of x, pp | Slope (SE) | t |
|---|---:|---:|---:|---:|---|---:|
| Any sport, mid 85¢+ | 5,279 | 272 | 14 | 2.9 | +0.045 (0.189) | 0.24 |
| Any sport, mid 90¢+ | 3,243 | 272 | 14 | 2.9 | −0.096 (0.106) | −0.91 |
| Same sport, mid 85¢+ | 3,990 | 257 | 17 | 3.7 | +0.115 (0.167) | 0.69 |
| Same sport, mid 90¢+ | 2,672 | 257 | 17 | 3.6 | −0.047 (0.193) | −0.24 |

By target sport (any-sport earlier set, 85¢+): NBA −0.05 (SE 0.28, 2,720 legs), NCAAB +0.19 (SE 0.28, 2,136 legs), NHL −0.08 (SE 0.43, 423 legs).

### 5.2 Buckets, target legs at mid 90¢+ [M]

| Slate so far | Games | Slates | Target legs | Mean x, pp | Later legs: hit − mid, pp |
|---|---:|---:|---:|---:|---:|
| Running 3 pp or more under | 68 | 4 | 696 | −5.0 | **+1.6** |
| Within 3 pp | 180 | 14 | 2,269 | +0.4 | −0.6 |
| Running 3 pp or more over | 24 | 4 | 278 | +3.5 | +2.5 |

### 5.3 Walk-forward [M]

| Arm | Test slates | Test legs | Brier minus mid (date SE) | Slates better | Fitted k, first → last |
|---|---:|---:|---|---:|---|
| Any sport, 90¢+ | 9 | 2,431 | +0.00010 (0.00010) | 4 | 0.30 → −0.04 |
| Same sport, 90¢+ | 12 | 1,997 | +0.00012 (0.00010) | 5 | 0.10 → −0.02 |
| Any sport, 85¢+ | 9 | 3,902 | +0.00036 (0.00032) | 4 | 0.82 → 0.12 |

The fitted `k` started high on the first few slates and decayed to zero. An in-sample look on Dec 3–18 alone would have shown "persistence".

### 5.4 The literal 5:23 PM split [M]

Games that tipped by 2:23 PM PT (finished by 5:23 PM) against games tipping after 5:53 PM PT, slates with at least 50 legs on each side: 7 slates, correlation −0.27 (t −0.62).

| Slate | Early games: legs, residual pp | Late games: legs, residual pp | Late at 90¢+: legs, residual pp |
|---|---|---|---|
| Dec 23 | 62, +1.5 | 222, −2.7 | 134, −5.0 |
| Dec 26 | 150, −3.1 | 93, +3.1 | 54, +5.3 |

On Dec 23 the afternoon looked fine before the evening went badly. On Dec 26 the afternoon ran under and the evening ran over.

**Verdict: reject and close.** How the slate has gone so far carries no information about legs in games still to start. This agrees with the zero cross-game correlation found earlier and adds the as-of direction.

---

## 6. Scorecard for the leg classes the brief names

| Class | Does clock status help? | Evidence |
|---|---|---|
| 90%+ legs, all | No | Grid: first hour −0.65 pp (SE 1.25), walk-forward loses [M]. Pre-game lead flat at every horizon (CLA-180 §5, CLA-648, CLA-868, CLA-884) [R]. |
| Protected star floors (`*PROT` YES) | No. Price band decides. | 96¢+: 61 of 61 pre-game and 31 of 31 in play (CLA-890) [R]. Under 96¢: −5 to −7 pp pre-game and in play alike (CLA-695, CLA-797, CLA-875, CLA-882) [R]; near and far lead −5.2 and −3.7 pp (CLA-884) [R]. Dec 23 first hour: 28 of 35 [M]. |
| Player NO ceilings | No | Placed NO ceilings calibrated, +0.1 pp, n 4,387 (CLA-705) [R]; Dec 23 first hour 36 of 39 [M]. Reported for calibration only. The standing rule against player NO ceiling traps is unchanged. |
| Tail-total and alt-spread boosters | No | Total NO Over: first hour +0.32 pp (date SE 1.32), later +0.98 (SE 1.09) [M]. Spread NO: −1.1, −0.5, +1.0 by bucket [M]. |
| Right-tail breakouts | Not testable | No right-tail YES class sits on the grid at 90¢+. The pass-4 right-tail panels remain the reference [R]. |
| Dabble 16-leg slips | Not testable as a clock feature | No placement clock per slip. The nearest result: an early draft gave 5 of 18 perfect slips against 11 of 18 for the final rebuild, sign test p 0.057 (CLA-890) [R]. That supports re-reading quotes at finalize time, not a clock rule. Slips stay at exactly 16 legs. |
| Combo multiplier efficiency | Yes for payout, not for accuracy | Dec 28: 15 mixed tickets with in-play legs filled at a median 0.196 of the ask product against 0.534 for 15 pre-game tickets of the same length (CLA-884 `p10`) [R]. Section 7 counts 395 forward ticket-slots on flagged units. |
| Pre-bet and post-mortem audit | Stamp is worth logging; it must not gate | Sections 7 and 9. |

---

## 7. Sealed forward census and registered test (Dec 27–29, quotes only)

Source: `fx.jsonl` fill slots whose ticker token is after `26DEC26`. No outcome was read. All 6,362 forward slots carry a null result in the extract.

### 7.1 Forward units at ask 90¢+ by status [M]

| Status at placement | Units | At 96¢+ | Sports |
|---|---:|---:|---|
| `PRE_6H_PLUS` | 272 | 52 | NBA 208, NHL 60, NFL 4 |
| `PRE` | 671 | 64 | NBA 502, NCAAB 96, NFL 37, NHL 36 |
| `PRE_LAST_15MIN` | 5 | 0 | NBA 5 |
| `LIVE_0_15MIN` | 0 | 0 | |
| `LIVE_15_60MIN` | 71 | 18 | NBA 40, NFL 15, NCAAB 11, NHL 5 |
| `LIVE_60MIN_PLUS` | 42 | 13 | NHL 15, NBA 13, NCAAB 11, NCAAF 3 |
| `UNKNOWN` (no start on the fill row) | 239 | 30 | NCAAB 106, unlabelled 74, NHL 22, NFL 21, NBA 16 |
| Total | 1,300 | 177 | |

18% of forward units have no start time, almost all on Dec 29 (997 of 2,316 slots). A stamp that fails open on those is not an audit. Dec 29 fills carry NCAAB legs; CLA-884 already raised that with Blaine and it is not judged here.

### 7.2 Flagged units by slate [M]

| Slate | `INPLAY_FIRST_HOUR` at 80¢+ | Same at 90¢+ | Games | Sports at 90¢+ | `INPLAY_96_PLUS` |
|---|---:|---:|---:|---|---:|
| Dec 27 | 0 | 0 | 0 | | 0 |
| Dec 28 | 46 | 29 | 3 | NFL 15, NBA 11, NHL 3 | 11 |
| Dec 29 | 45 | 42 | 10 | NBA 29, NCAAB 11, NHL 2 | 20 |
| Total | 91 | 71 | 13 | | 31 |

By class at 90¢+: game NO 29, game YES 14, `*PROT` YES under 96¢ 14, NCAAB 11, `*PROT` YES 96¢+ 3.

### 7.3 Progress against pass 1's promotion criterion 1 [M]

| Requirement | Needed | Have | Share |
|---|---:|---:|---:|
| Unique flagged units at 90¢+ | 600 | 71 | 12% |
| Slates | 15 | 2 | 13% |
| Sports with 50+ units | 2 | 0 (NBA 40) | 0% |

### 7.4 Registered forecast and power [M]

The flagged list is saved as `CLA-946_scripts/fwd_flagged_units.jsonl` (104 units, sha256 `3ec02f1a…a4ab1c1`), with each unit's ask and the frozen-shift probability. When Blaine opens the holdout the test is a single join.

| Set | Units | Expected hits at the ask | Expected hits, frozen shift | Difference | Binomial SD |
|---|---:|---:|---:|---:|---:|
| First hour, 90¢+ | 71 | 66.66 | 65.54 | 1.11 | 2.0 |
| In play, 96¢+ | 31 | 30.21 | 30.04 | 0.17 | 0.9 |

- The two hypotheses differ by about half a standard deviation. Any outcome from 63 to 69 hits is within two standard deviations of both.
- If the true gap were pass 1's −3.8 pp, criterion 2 (z ≤ −2 at a design effect of 2) would pass on 71 units with probability about 15%.
- So the sealed data cannot rescue or kill this flag. That is why the verdict rests on the unselected sample.

---

## 8. Research status as of Dec 30 (pass 1's reading R3)

### 8.1 Did a status label predict what happened next? [M, R]

| Measure | Value | Source |
|---|---:|---|
| Multiple-testing ledgers on disk | 161 | [M] |
| Ledger rows | 2,111 | [M] |
| Rows carrying a t or z statistic | 846 | [M] |
| of which absolute value 2 or more | 266 | [M] |
| of which absolute value 3 or more | 111 | [M] |
| Rows with a promotion flag set true | **0** | [M] |
| Rows with `promoted: false` written out | 276 | [M] |
| Distinct shadow-lead ids (`S###-#`) in ledgers | 47 | [M] |
| of which mentioned in a second ledger | 12 | [M] |

- The 266 and 111 are not counts of discoveries. Ledger rows include summary rows and repeated looks at the same two effects (the `*PROT` under-96¢ shortfall and the width block).
- Only 12 of 47 shadow leads can be followed through the ledgers. There is still no shared register, which is what pass 1 section 8.6 proposed.
- CLA-270 and CLA-551 kept a status ledger for the eight queued jobs up to Dec 27–28 [R]. The tables below are the Dec 30 state and add the lead-survival count.

Hand collation from the memory sub-index lines read this session [R] (not exhaustive; leads that were never re-tested are not in it):

| State after a recorded re-test | Count | Examples (lead → re-test) |
|---|---:|---|
| Retired, null or not replicated | 22 | S650-1 → CLA-674; S653-2 → CLA-689; S654-1 → CLA-688; S658-1 → CLA-686; S666-1 → CLA-712; S769-1 → CLA-805, CLA-877; S804-1 → CLA-881; S869-1 → CLA-872; V1 book-gap veto (z −3.68) → CLA-885 era-unstable; CLA-349 S1 → CLA-930 contradicted |
| Shrunk, or absorbed by an existing rule | 3 | S689-1 (−5.6 → −3.3 pp) → CLA-718; S653-1 → CLA-689 (mid floor absorbs it); `INPLAY_FIRST_HOUR` → CLA-700 and this pass |
| Still alive as a shadow lead | 2 | F521-1 → CLA-916 (z about 1.9); S767-1 → CLA-797 (14 legs) |
| Promoted | 0 | |

About 2 of 27 leads survived one re-test. The rules that have held across passes are all price-structure rules, not status rules: `*PROT` YES at 96¢+, the floor on a tight two-sided mid, and the mid as the leg probability.

**What this means for a status line.** "Picked up at 5:23 PM", "shadow lead, z 2.4" and "in progress" are the same kind of statement: they say work exists, not that a leg is safer. On this record a shadow label is worth roughly a 7% chance of surviving, so the audit should treat anything short of `PROMOTED` as no evidence.

### 8.2 Pass 1's forward claims, 3.5 days on [R unless marked]

| Claim queued at 5:23 PM on Dec 26 | State on Dec 27, 1:41 AM | State on Dec 30 |
|---|---|---|
| Independent legs get about full credit | Not tested forward | Accuracy side supported: product of mids calibrated on 3,268 synthetic tickets (CLA-938); cross-game dependence about zero (CLA-683). Payout side: maker markup of about 0.014 log per leg (CLA-577). |
| Same-game legs get 92–96% credit | Rejected (CLA-175) | Still rejected. Same-game costs price, not accuracy (CLA-268). |
| Long same-game tickets fill far below the ask product | Direction confirmed | Confirmed repeatedly (CLA-884: 0.196 against 0.534; CLA-812: 100x+ infeasible at a 90¢ floor). |
| NHL NO Over 9.5 is the least safe tail leg | Consistent, 11 games | Still shadow. A flat 0.945 cap is unsupported; the tail sorts on the moneyline (CLA-888). |
| NO ceilings out-hit `*PROT` floors at the same asks | One slate | Explained by price band: `*PROT` YES under 96¢ is the weak class; 96¢+ is clean. |
| BP-88 NFL margin floor of 12 is too loose | Open | **Still open.** `research/live_snipe/tail_total_boosters.py:55` reads `NFL_MIN_MARGIN = 12.0` at 6:40 AM on Dec 30 [M]. The research-only hold has barred live code edits since Dec 27, so this is Blaine's call. |
| In-play first-hour legs under-hit | Shadow flag | Demoted (this pass). |
| In-play 96¢+ legs under-hit | Shadow flag | Retire condition met on the unselected sample (this pass). |

---

## 9. Implementable output

### 9.1 Feature definitions, version 2 [S]

| Feature | Definition | Change from pass 1 |
|---|---|---|
| `start_trusted_utc` | Earliest of the ESPN or Odds API commence time and the Kalshi start. Null if neither is present. | New. Pool starts run 10 minutes late on NBA legs and about 170 minutes late on some (CLA-884, CLA-705) [R]. |
| `lead_min` | (`start_trusted_utc` − placement time) in minutes | Was hours from the fill-row start |
| `status_at_placement` | `PRE_6H_PLUS` (≥ 360), `PRE` (15 to 360), `PRE_LAST_15MIN` (0 to 15), `LIVE_0_15MIN` (−15 to 0), `LIVE_15_60MIN` (−60 to −15), `LIVE_60MIN_PLUS` (< −60), `UNKNOWN` | Unchanged buckets. `UNKNOWN` now fails closed in the audit. |
| `quote_shape` | `TIGHT` (two-sided, width ≤ 4¢), `WIDE` (width ≥ 5¢), `ONE_SIDED` (bid missing or under 30¢) | New to the stamp; the rule is existing (CLA-692, CLA-700) |
| `p_leg` | `TIGHT`: min(ask, mid). `WIDE`: mid. `ONE_SIDED`: none; the leg cannot clear a 90% floor. | Replaces pass 1's `p_shadow` |
| `slate_running_resid` | Σ(hit − mid) / n over legs in same-slate games that finished at least 30 minutes before placement; null under 50 legs | New. Logged only; section 5 found it null. |
| `rule_status_at_placement` | State of the admitting rule as of placement | Unchanged from pass 1 section 8.6 |

### 9.2 Flags and thresholds [S]

| Flag | Fires when | Evidence in this pass | Action |
|---|---|---|---|
| `CLOCK_FIRST_HOUR` (was `INPLAY_FIRST_HOUR`) | `LIVE_0_15MIN` or `LIVE_15_60MIN` | −0.65 pp (SE 1.25) on 4,560 unselected units; +0.48 without Dec 23 | **Log only. No shadow probability.** |
| `INPLAY_96_PLUS` | | −0.26 pp (SE 0.80) on 3,607 units | **Retired** |
| `WIDE_INPLAY` | In play and `quote_shape` is `WIDE` | −10.2 pp against the ask, z −3.5, 126 units | Already covered by the mid floor. Log it so the audit can count it. |
| `START_UNKNOWN` | `start_trusted_utc` is null | 18% of forward units at 90¢+ | Audit shows it as not evaluated, never as pre-game |
| `SLATE_RUNNING_UNDER` | `slate_running_resid` ≤ −3 pp | Later legs +1.6 pp over the mid | Log only. Do not build a veto on it. |
| `LEDGER_LIVE_FLAG_MISMATCH` | Computed status disagrees with the fill row's live marker | The marker is the order mode on Dec 27–29 fills (CLA-882) [R] | Keep |

A flagged leg is never replaced by a tighter rung on the same player. If a leg is dropped for `quote_shape`, the replacement is a different player or game. `*PROT` stays mandatory on every YES player prop and Protected Picks stays on.

### 9.3 Prototype [S, unexecuted]

`CLA-946_scripts/cla946_status_stamp_v2.py` holds the stamp, the flags and the scorer for the sealed test. Core logic:

```python
def status_from_lead(lead_min):
    if lead_min is None:  return "UNKNOWN"
    if lead_min >= 360:   return "PRE_6H_PLUS"
    if lead_min >= 15:    return "PRE"
    if lead_min >= 0:     return "PRE_LAST_15MIN"
    if lead_min >= -15:   return "LIVE_0_15MIN"
    if lead_min >= -60:   return "LIVE_15_60MIN"
    return "LIVE_60MIN_PLUS"

def quote_shape(ask, bid):
    if ask is None or bid is None or bid < 0.30:  return "ONE_SIDED"
    return "TIGHT" if round((ask - bid) * 100) <= 4 else "WIDE"

def p_leg(ask, bid):
    shape = quote_shape(ask, bid)
    if shape == "ONE_SIDED":  return None
    mid = (ask + bid) / 2.0
    return min(ask, mid) if shape == "TIGHT" else mid

def slate_running_resid(done_legs, min_legs=50):
    # done_legs: (hit, mid) pairs from games finished 30+ min before placement
    if len(done_legs) < min_legs:  return None
    return sum(h - m for h, m in done_legs) / len(done_legs)
```

Width is rounded to whole cents before the comparison. A float test on an exact 5¢ quote has changed counts in earlier briefs (CLA-718, CLA-730) [R].

### 9.4 Shadow-output schema [S]

One JSON line per placed leg, written at placement and completed at grading. Proposed path `research/shadow/status_stamp/<slate_date>.jsonl` (not created). The leg, ask and status below are a real Dec 28 forward unit; the bid, clock and running-residual values are illustrative, and the result is deliberately empty.

```json
{
  "schema": "cla946.status_stamp.v2",
  "slate_date": "2026-12-28",
  "leg_ticker": "KXNBA3PTPROT-26DEC28CLEBOS-CLEDMITCHELL45-1",
  "side": "yes",
  "sport": "nba",
  "leg_class": "PROT_YES_SUB96",
  "protected_picks": true,
  "ask": 0.86,
  "bid": 0.82,
  "width_c": 4,
  "quote_shape": "TIGHT",
  "p_leg": 0.84,
  "placed_at_utc": "2026-12-29T00:45:00Z",
  "start_trusted_utc": "2026-12-29T00:10:00Z",
  "start_source": "odds_api_commence",
  "lead_min": -35,
  "status_at_placement": "LIVE_15_60MIN",
  "slate_running_resid": null,
  "slate_done_legs": 12,
  "flags": ["CLOCK_FIRST_HOUR"],
  "rule_ids": ["prot_yes_floor"],
  "rule_status_at_placement": {"prot_yes_floor": "SHADOW"},
  "enforced": false,
  "result": null,
  "graded_at_utc": null
}
```

### 9.5 Promotion and retire criteria [S]

These replace pass 1 section 8.5 for any clock or slate-status feature. All must hold on shadow rows logged after the holdout opens.

| # | Criterion | Why it changed |
|---|---|---|
| P1 | At least 600 unique flagged units at 90¢+ on at least 15 slates, with 50+ in each of two sports | Unchanged |
| P2 | Hit − `p_leg` at or below −2 pp with a **date-clustered t at or below −3.0** | Was z ≤ −2 against the ask. The standing bar is t ≥ 3.0, and the design effect by date is about 13 on in-play units. |
| P3 | **Market-relative:** flagged placed gap minus the same-slate, same-bucket unselected market gap at or below −2 pp | New. Dec 23 fails this (−5.2 against −7.8). |
| P4 | Leave-one-slate-out: the gap stays at or below −1 pp with any single slate removed | Was "drop the two largest". Dec 23 alone flips the sign here. |
| P5 | Negative on at least 70% of slates that hold 20+ flagged units | New. The grid shows 6 of 15. |
| P6 | Walk-forward Brier against `p_leg` improves with date-clustered t at or below −3.0 and on at least 70% of test slates | Was "improves" |
| P7 | Two independent forward confirmations before any enforcement | New. About 2 of 27 re-tested leads survived one re-test. |

Power, stated plainly: with 600 flagged units, a date design effect between 2 and 13 gives an SE between 1.4 and 3.5 pp. A true −3.8 pp gap then reaches t ≤ −3 with probability between about 40% and 3%. A clock effect of this size cannot be proven at our volume. The correct response is to stop spending briefs on it, not to loosen the bar.

Retire rules:
- `INPLAY_96_PLUS`: retired now.
- `CLOCK_FIRST_HOUR`: keep as a logged field. Do not re-test before 300 new placed units on 10 or more slates.
- `slate_running_resid`: closed. Do not re-test before 30 new slates.

---

## 10. Verdicts

| Item | Tested on | Verdict |
|---|---|---|
| Section 5 of GB-145 as a predictor | It has no forecast | **Reject** (unchanged) |
| Pass 1 frozen status shifts | 7,756 unselected in-play units, 111 games, 15 slates | **Reject.** Worse Brier in 3 of 3 buckets |
| Expanding-window status shift | 5,797 test units, 10 slates | **Reject.** +0.00023 (SE 0.00014) against the ask; 4 of 10 slates |
| `INPLAY_FIRST_HOUR` | 4,560 units; one-slate dependence; placed against market on Dec 23 | **Demote to a logged clock field** |
| `INPLAY_96_PLUS` | 3,607 units | **Retire** |
| Actual game quarter as a calibrator | 14,755 quarter units, 108 games | **Reject.** Q1 −0.3 pp (SE 1.0) |
| Slate running residual (new) | 3,243 target legs at 90¢+, 272 games, 14 slates; walk-forward on 2,431 | **Reject and close** |
| Wide in-play quotes | 126 units, z −3.5 against the ask | **Replicates an existing rule.** Nothing new to promote |
| Protected floors, NO ceilings, tail boosters by clock status | Section 6 | No clock effect in any class |
| Dabble 16-leg slips | No placement clock | No finding |
| Status stamp v2 and register | Spec and unexecuted prototype | **Adopt as logging** (Blaine's call); no hit-rate claim |
| Promotion | | **None** |

Multiple-testing count for this pass: 12 primary looks, listed in `CLA-946_scripts/multiple_testing_ledger.jsonl`. Eleven have an absolute t below 2 (the largest is 1.6, in the wrong direction for the status shift). The twelfth (wide quotes, z −3.5) is a replication of a rule already in force. With pass 1's looks the topic has no promotion.

---

## 11. Not established

- **Props in play.** The grid is game lines. Whether unselected in-play *prop* quotes behave the same way is untested; no such quotes are readable here.
- **Other sports in play.** No unselected in-play grid exists for NHL, NFL, NCAAF, NCAAB or MLB. The Dec 23 reading is an NBA reading.
- **Sealed outcomes.** Dec 27–29 results were not opened. Section 7.4 shows they would not change the verdict.
- **Clock mapping.** Grid buckets start at about the tip and pass 1's at the scheduled start. I checked both mappings for `L0_15` only.
- **Candle prices.** Grid prices come from the last completed one-minute candle, not from a live book read. A real fill can be worse.
- **Slate-status test coverage.** `g781` holds NBA props, NHL points and NCAAB lines at pre-game mids. It has no `*PROT` quotes and no boosters, so section 5 says nothing direct about those classes.
- **The lead register in 8.1** is collated by hand from index lines and is biased towards leads that somebody re-tested.
- **The Python prototype** has not been executed. The jq programs have.
- **Whether Dec 27–29 fills were requested.** They exist on disk and are counted in section 7; that question is outside this brief.

---

## 12. Files

All under `research/claude_architect/reports/CLA-946_scripts/`.

| File | Rows | What it is |
|---|---:|---|
| `README.md` | | Every jq program body, in run order, with check values |
| `u946.jsonl` | 15,994 | Grid units: first observation per rung, side and status bucket at ask 80¢+ (`d`, `e` game, `tk`, `side`, `cls`, `st`, `m`, `a` ask, `mid`, `w` width, `y`) |
| `t1_cells.jsonl` | 43 | Band × class × status cells with gaps, Brier and paired differences |
| `wf946.jsonl` | 5,797 | Walk-forward test units with pooled, status and mid-status probabilities |
| `t3_quarter.jsonl` | 20 | Quarter × side and quarter × half cells |
| `gm946.jsonl` | 940 | One row per tracker game: residual sums, and the residual sums of same-slate games that tipped 3.5+ hours earlier |
| `fxu946.jsonl` | 3,257 | Placed units stamped with status; outcome only through Dec 26 |
| `fwd_flagged_units.jsonl` | 104 | Forward flagged units, quotes only, with the frozen-shift probability (registered test) |
| `multiple_testing_ledger.jsonl` | 13 | The 12 primary looks and a summary row |
| `cla946_status_stamp_v2.py` | | Unexecuted prototype of section 9 |

Line reference `tail_total_boosters.py:55` is to the file as read at 6:40 AM PT on Dec 30.
