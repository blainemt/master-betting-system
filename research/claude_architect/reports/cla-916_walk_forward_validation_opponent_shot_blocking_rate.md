# CLA-916 — Walk-forward validation, pass 4: opponent shot-blocking rate (NHL-02)

Claude Architect worker 2, December 30, 2026 (PT). Research only. No bet, RFQ, production edit, daemon restart, commit or push. No SQLite database opened. No paid compute used (everything ran as inline `jq` on JSON extracts; `python3` and DuckDB are refused in this runner, so no parquet was read and the Python prototype in `CLA-916_scripts/` was **not executed**).

Roles: Devon built the passes, Maya's red-team notes are in section 9, Sora's follow-up ideas are in section 11.4.

---

## 1. Verdict

**REJECT for promotion.** Opponent shot-blocking rate does not improve hit rate or calibration of 90%+ legs, protected floors, NO ceilings or tail-total boosters in a chronological walk-forward. This is the seventh brief on the topic and the fourth walk-forward style test. Zero promotions. Two items stay as shadow tags only, and one registered forward test (F521-1) made measured progress.

| Question | Result | Status |
|---|---|---|
| NHL points NO legs, all prices: does an as-of block index beat the pre-tip mid? | 1,617 out-of-fold legs, 11 test dates: Brier **worse** by 12e-4, t −1.36 | Reject |
| NHL points NO at mid 90c+ | 360 legs: Brier better by 7e-4, t 1.42 (needs t ≥ 3.0) | Reject |
| NHL points NO at mid 85–90c | 374 legs: Brier **worse** by 15e-4, t −2.10. Sign opposite to the 90c+ band | Reject |
| CLA-150 "S1" flag (low-block and high-shots-allowed defence hurts NO 90c+) | Out of fold: 64 of 72, −3.3 ± 5.9 pp vs mid. Since Dec 16 low-block NO 90c+ went 51 of 53 | Retired |
| Post-hoc cell: NHL points NO 90c+ vs **high**-block defence | 123 of 125 (98.4% vs mid 92.3%), null-variance z 2.3 to 2.6 | Shadow tag `HB_NO90`, no rule |
| F521-1 (NBA assists NO 90c+ fail more vs low-block defences) on 3 dates unseen by CLA-521 | High minus low tercile gap **+10.7 pp** (seen dates +7.9 pp). Forward z about 1.9 on 104 legs | Keep as registered forward test; not promotable |
| F521-1 as a probability model (expanding walk-forward) | 522 legs at 90c+: +1.7e-4 over a recalibrated mid, t 1.18; −2.0e-4 vs raw mid | Null |
| F521-1 on legs we actually placed | Low-block 37 of 38, mid 18 of 24, high 14 of 14. Not confirmed | Caution |
| Placed Protected YES floors by opponent block tercile | 96c+ went 69 of 69 in every tercile. 90–96c misses are the same in every tercile (−5 to −8 pp) | No selector |
| Placed Protected points and threes floors vs low-block defences | 88 of 117 vs 46 of 49 vs high-block. Date-clustered t about 2.0 on 4 dates; absent on Dec 3–18 tracker legs | Post-mortem tag only |
| NHL tail totals: 10+ goals when both defences block a lot | As-of cuts: 13 of 102 vs 16 of 222 (+5.5 ± 2.9 pp, z 1.9), fading 18% → 11% → 9% by block | Reject as veto |

About 230 cells were examined in this pass (226 in the ledger, section 10). A Bonferroni bar for that many looks is about z 3.7. No forward-valid cell reaches it.

**What to do now:** keep using the pre-tip mid as the leg probability. Do not add a block-rate offset, veto or boost to Kalshi tickets, Dabble slips or boosters. Keep the tag-only shadow feed (section 11) so the forward tests can be read once Blaine opens results for December 27 onward.

---

## 2. What this pass adds

Earlier briefs: CLA-150 (walk-forward, 4 blocks, tercile shifts vs ask), CLA-240 (prototype, Dec 26 forward day), CLA-335 (leg rules), CLA-429 (post-mortem), CLA-521 (cross-sport, lead F521-1), CLA-614 (live and sharp). This pass does not repeat them. New here:

1. **Expanding per-date walk-forward with the mid as offset.** Earlier passes used four date blocks and compared against the ask. Here every test date is predicted by a logistic model fitted only on earlier dates, starting from the pre-tip mid (tip minus 30 minutes). This isolates what the block index adds beyond the price.
2. **Null-variance z scores.** At hit rates near 100% a sample standard error collapses. Cells are also scored against the variance the mid implies, `sum(y − m) / sqrt(sum(m(1 − m)))`.
3. **First out-of-sample read of F521-1.** CLA-521's NBA panel lacked December 22, 23 and 26. Those three dates are before the seal and are scored here with the frozen cuts.
4. **Placed Protected floors by opponent block tercile** (559 placed `*PROT` YES legs, Dec 21–26).
5. **Tail totals with as-of cuts.** CLA-335 used full-sample tercile cuts. Here each game is classed using only earlier games.
6. **Slate selection test** (top 8 and top 4 legs per slate by mid, by model and by block index) and a power calculation.

---

## 3. Data, definitions and leakage controls

### 3.1 Files

| File | Rows | Use |
|---|---:|---|
| `CLA-614_scripts/nhl_blkout614.jsonl` | 1,200 | NHL defence team-games, Sep 29 – Dec 22: blocks made `bm`, attempts faced `att`, shots on goal faced `shs`, goals against `gs` |
| `CLA-781_scripts/g781.jsonl` | 32,100 | Graded Kalshi tracker legs, Dec 3–26, with the mid at tip minus 30 minutes (`m`), width in cents (`w`), quote age, outcome `y` (1 = leg won) |
| `CLA-614_scripts/nhl_mv614.jsonl` | 2,624 | Team and matchup for each NHL points leg (used for the join only; its Dec 27 rows are never joined to a result) |
| `CLA-521_scripts/nba_def521.jsonl` | 688 | NBA defence team-games through Dec 25: blocks, opponent two-point attempts |
| `CLA-910_scripts/pl910.jsonl` | 2,357 used | Unique placed NBA player legs, Dec 3–26, with ask and outcome |

Files built here (in `CLA-916_scripts/`): `nhl916.jsonl` (2,400 NHL points legs with the opponent's as-of features), `wf916.jsonl` (11 fold-weight rows and 1,617 out-of-fold predictions), `nba916.jsonl` (15,094 NBA prop legs with the opponent's as-of block rate).

The raw NHL play-by-play is archived to Drive, and the CLA-150 and CLA-240 JSONL extracts are no longer on disk. `nhl_blkout614.jsonl` is the surviving carrier of team block counts.

### 3.2 Feature definitions

- **NHL block index** of defence T before date d: `idx = ((bk + 600 · b_lg) / (af + 600)) / b_lg`, where `bk` and `af` are T's blocks and attempts faced in games dated strictly before d, and `b_lg` is the league block share over the same earlier games. Same definition as CLA-150. Above 1.0 means the defence blocks more than the league.
- **NHL shots-allowed index:** `sfa = ((sf + 10 · s_lg) / (n + 10)) / s_lg` with `sf` shots on goal faced, `n` games, `s_lg` league shots faced per team-game.
- **S1 flag (CLA-150):** `idx` in the low tercile and `sfa` in the high tercile, cuts taken from training rows only.
- **NBA opponent block rate:** `odbr = (blocks + 0.0993 · 300) / (opponent 2PA + 300)` over the opponent's games that tipped at least 30 minutes before this leg's tip. Frozen CLA-521 cuts: low < 0.09567, high ≥ 0.10540.
- **Mid:** `(ask + bid) / 2` from the last tracker quote at or before tip minus 30 minutes.
- **Gap:** hit rate minus mean mid (or minus mean ask for placed legs), in percentage points (pp).

Join checks: all 2,400 NHL legs joined (32 opponents; smallest opponent history 25 games). All 2,357 placed NBA legs joined. NHL points NO legs hit 83.0% against a mean mid of 82.0%, so `y` is the leg outcome and the join is sound.

### 3.3 Leakage controls

- Every feature uses games dated strictly before the leg's date (NHL) or tipped before the leg (NBA). The NHL had no games on Dec 23–25, so Dec 26 features come from games through Dec 22.
- Walk-forward: a test date is predicted with weights and tercile cuts fitted on earlier dates only. The first test date is the fifth slate date.
- No leg dated December 27 or later was graded or joined to a result.
- **Disclosure.** `data/raw/nhl_box/` now holds 25 games dated Dec 27–29. While checking the folder's newest file I printed the header of game `2026020636` (Dec 29), which includes its final score. That one sealed result was seen and was not used anywhere. No other Dec 27+ result was read. Anyone reading that folder must filter `gameDate < "2026-12-27"` before touching scores.
- One mild shortcut: the NBA shrink target 0.0993 is a full-sample league constant from CLA-521. Its effect on tercile membership is negligible.

---

## 4. NHL: expanding walk-forward against the mid

### 4.1 Design

Universe: 2,339 Kalshi `KXNHLPTS` NO legs on 15 slate dates (Dec 3–21 and Dec 26). The 61 YES legs are too few to test; the NHL has no Protected series, so there is no NHL protected-floor leg to validate.

Arms, all fitted by 8 Newton steps of a logistic regression on earlier dates:

| Arm | Model for P(leg wins) |
|---|---|
| M0 | the mid |
| M1 | intercept + slope × logit(mid) (a recalibrated mid) |
| M2 | M1 + b × (idx − 1) / 0.05 |
| M3 | M2 + c × (sfa − 1) / 0.06 |
| M4 | M1 + s × S1 flag |

Ridge penalty 1 on the feature columns only. Test dates: Dec 7, 8, 9, 10, 11, 12, 16, 17, 18, 21, 26 (11 dates, 1,617 legs).

### 4.2 Fold weights

| Test date | Training legs | Block coefficient (M2) | S1 coefficient (M4) |
|---|---:|---:|---:|
| Dec 7 | 722 | +0.284 | −1.041 |
| Dec 8 | 795 | +0.256 | −0.939 |
| Dec 9 | 994 | +0.131 | −0.545 |
| Dec 10 | 1,051 | +0.135 | −0.634 |
| Dec 11 | 1,295 | +0.109 | −0.630 |
| Dec 12 | 1,377 | +0.087 | −0.556 |
| Dec 16 | 1,646 | +0.162 | −0.685 |
| Dec 17 | 1,733 | +0.137 | −0.606 |
| Dec 18 | 1,904 | +0.123 | −0.594 |
| Dec 21 | 1,957 | +0.128 | −0.554 |
| Dec 26 | 2,053 | +0.156 | −0.470 |

The block coefficient is positive in all 11 folds (a high-block opponent helps a points NO leg) and the S1 coefficient is negative in all 11. A stable in-sample sign is not evidence: the folds share most of their training rows. The out-of-fold scores below are the test.

### 4.3 Out-of-fold Brier score

Gain = Brier(mid) − Brier(arm), in units of 1e-4. Positive means the arm beat the mid. t is date-clustered (11 dates).

| Class | Legs | Hit | Mean mid | Brier(mid) | M1 gain (t) | M2 gain (t) | M3 gain (t) | M4 gain (t) | M2 vs M1 (t) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All NO | 1,617 | 83.6% | 81.9% | 0.1286 | −1 (−0.52) | **−12 (−1.36)** | −14 (−1.83) | −22 (−1.24) | −11 (−1.07) |
| Mid ≥ 0.90 | 360 | 94.4% | 92.3% | 0.0529 | +2 (1.08) | **+7 (1.42)** | +7 (1.24) | +6 (0.57) | +5 (1.16) |
| Mid 0.85–0.90 | 374 | 89.6% | 87.5% | 0.0938 | −3 (−1.51) | **−15 (−2.10)** | −34 (−4.15) | −20 (−2.43) | −11 (−1.43) |
| Mid < 0.85 | 883 | 76.7% | 75.3% | 0.1741 | −2 (−0.43) | −19 (−1.39) | −15 (−1.06) | −35 (−1.30) | −17 (−1.14) |
| Mid ≥ 0.90, width ≤ 5c | 359 | 94.4% | 92.3% | 0.0530 | +2 (1.08) | +7 (1.44) | +8 (1.25) | +6 (0.56) | +5 (1.17) |
| Mid ≥ 0.90, width ≤ 5c, quote ≤ 90 min old | 233 | 94.4% | 92.4% | 0.0534 | +1 (0.95) | +8 (1.92) | +12 (1.56) | +10 (0.91) | +7 (1.66) |
| Mid ≥ 0.95 | 26 | 100% | 95.6% | 0.0020 | — | — | — | — | — |

Reading: the block arm loses to the mid overall and in two of three price bands. The only positive band is 90c+, at t 1.4 to 1.9, and the adjacent 85–90c band has the opposite sign at t −2.1. A real defensive effect would not flip sign 5 cents apart. Even the recalibrated mid (M1) does not beat the raw mid.

### 4.4 Bucket table (out of fold, cuts from earlier dates)

Gap vs mid in pp, ± date-clustered standard error. "z0" is the null-variance z.

| Class | Tercile | Legs | Hits | Hit | Mid | Gap vs mid | z0 |
|---|---|---:|---:|---:|---:|---:|---:|
| Mid ≥ 0.90 | Low block | 123 | 112 | 91.1% | 92.4% | −1.3 ± 3.5 | −0.54 |
| | Middle | 112 | 105 | 93.8% | 92.3% | +1.4 ± 3.5 | +0.56 |
| | High block | 125 | 123 | 98.4% | 92.3% | +6.1 ± 1.5 | **+2.56** |
| | S1 flag | 72 | 64 | 88.9% | 92.1% | −3.3 ± 5.9 | |
| | Not S1 | 288 | 276 | 95.8% | 92.4% | +3.5 ± 1.8 | |
| Mid 0.85–0.90 | Low block | 137 | 125 | 91.2% | 87.6% | +3.6 ± 2.8 | +1.29 |
| | Middle | 110 | 100 | 90.9% | 87.5% | +3.4 ± 2.5 | +1.07 |
| | High block | 127 | 110 | 86.6% | 87.3% | −0.7 ± 2.6 | −0.23 |
| | S1 flag | 73 | 67 | 91.8% | 87.8% | +4.0 ± 2.3 | |
| Mid ≥ 0.85 (both) | Low / Middle / High | 260 / 222 / 252 | 237 / 205 / 233 | | | | +0.69 / +1.19 / +1.41 |
| Mid < 0.85 | Low / Middle / High | 289 / 250 / 344 | | 77.9% / 73.2% / 78.2% | 74.6% / 75.5% / 75.6% | +3.3 ± 2.9 / −2.3 ± 4.3 / +2.6 ± 3.1 | |
| All NO | Low / Middle / High | 549 / 472 / 596 | | 84.2% / 82.2% / 84.2% | 81.8% / 82.3% / 81.6% | +2.3 ± 2.4 / −0.1 ± 3.1 / +2.6 ± 2.1 | |

Continuous slope of (outcome − mid) on the block index, per standard deviation, date-clustered: mid ≥ 0.90 **+3.5 pp, z 1.71**; mid 0.85–0.90 −1.5 pp, z −0.86; mid ≥ 0.85 +1.0 pp, z 0.73; all NO +0.5 pp, z 0.29.

### 4.5 The CLA-150 low-block penalty is gone

NO legs at mid ≥ 0.90 by period (hits / legs; z0):

| Period | Low block | Middle | High block |
|---|---|---|---|
| Dec 7–12 (6 dates) | 61 / 70, z −1.53 | 56 / 63, z −0.88 | 63 / 65, z +1.48 |
| Dec 16–21 (4 dates) | 27 / 28, z +0.78 | 22 / 22, z +1.34 | 35 / 35, z +1.68 |
| Dec 26 (forward day) | 24 / 25, z +0.60 | 27 / 27, z +1.41 | 25 / 25, z +1.40 |

Since Dec 16 the low tercile is 51 of 53 and the whole class is 160 of 162. The earlier low-block shortfall sits in two dates (Dec 12: 17 of 22; Dec 9: 2 of 4) and two opponents (St. Louis 14 of 18, San Jose 8 of 10, together 6 of the 11 misses). Dec 26 shows no ordering at all: every tercile beat its mid.

High-block cell by opponent: 15 opponents, misses only vs Anaheim (8 of 9) and Nashville (5 of 6). By rung: 2+ points NO 88 of 90, 3+ points NO 35 of 35. It is not one team, which is why it is logged as a tag. It is still one cell out of 20 in this table, with a z0 of 2.56 before any allowance for legs sharing a game (about 2.3 after a design effect of 1.23, using the 0.13 teammate correlation from CLA-335).

### 4.6 Slate selection and calibration

Per slate, pick up to 8 (or 4) NO legs at mid ≥ 0.90, one per player, by different rankings (11 slates):

| Ranking | Legs | Hits | Slates with all legs hit | Mean mid | Mean log posted multiple per slate |
|---|---:|---:|---:|---:|---:|
| Highest mid, top 8 | 87 | 83 | 8 of 11 | 93.9% | 0.41 (1.51×) |
| Highest M2 probability, top 8 | 87 | 83 | 8 of 11 | 93.8% | 0.43 |
| Highest block index, top 8 | 87 | 85 | 10 of 11 | 92.6% | 0.54 (1.72×) |
| Lowest block index, top 8 | 87 | 79 | 6 of 11 | 92.2% | 0.57 |
| Highest mid, top 4 | 44 | 41 | 9 of 11 | 94.4% | 0.18 |
| Highest block index, top 4 | 44 | 44 | 11 of 11 | 92.7% | 0.27 |

The model ranking (M2) selects the same number of winners as the mid. Ranking by raw block index did better (85 vs 83, and 85 vs 79 against the opposite ranking), which is the same post-hoc cell as 4.5 seen from another angle; 6 legs of 87 is about z 1.5.

Vetoes (mid ≥ 0.90): dropping the low-block tercile keeps 228 of 237 (96.2%) and drops 112 of 123 (91.1%). At mid ≥ 0.85 the same veto keeps 438 of 474 (92.4%) and drops 237 of 260 (91.2%): no gain. Dropping S1 legs keeps 276 of 288 and drops 64 of 72.

Calibration, out of fold (bin by forecast; legs, mean forecast, hit rate):

| Bin | Mid (M0) | Block model (M2) |
|---|---|---|
| 0.50–0.80 | 579, 71.6%, 71.5% | 574, 71.3%, 73.3% |
| 0.80–0.85 | 301, 82.5%, 86.7% | 291, 82.7%, 84.9% |
| 0.85–0.90 | 374, 87.5%, 89.6% | 357, 87.5%, 87.4% |
| 0.90–0.93 | 253, 91.5%, 93.7% | 241, 91.4%, 93.8% |
| 0.93–0.99 | 107, 94.3%, 96.3% | 143, 94.6%, 96.5% |

Both are about 2 pp under-confident from 0.80 up in this sample (NHL points NO legs ran slightly hot, +1.7 ± 1.3 pp overall). The block model does not fix that; it only moves 36 legs into the top bin.

---

## 5. NBA mirror: lead F521-1 (assists NO 90c+ vs low-block defences)

F521-1 was registered in CLA-521: NBA assists NO legs, mid ≥ 0.90, width ≤ 5c, opponent with 8+ games, frozen cuts. Claim: these legs lose more often against low-block defences. Its registered forward window is Dec 28 onward, which is sealed. Three earlier dates were never in CLA-521's panel (Dec 22, 23, 26), so they are a clean out-of-sample read.

### 5.1 Seen versus unseen dates

Gap vs mid in pp; standard errors clustered by opponent-game.

| Dates | Tercile | Legs | Hits | Gap vs mid | z0 |
|---|---|---:|---:|---:|---:|
| Seen (15 dates, Dec 3–21 and 25) | Low block (T1) | 169 | 152 | −4.0 ± 2.0 | −2.20 |
| | Middle | 140 | 131 | +0.1 | +0.05 |
| | High block (T3) | 184 | 180 | +3.9 ± 1.1 | +2.24 |
| **Unseen (Dec 22, 23, 26)** | Low block (T1) | 38 | 34 | **−4.8 ± 4.1** | −1.27 |
| | Middle | 33 | 31 | +0.5 | +0.12 |
| | High block (T3) | 33 | 33 | **+5.9** | +1.44 |
| All 18 dates | T1 / T3 | 207 / 217 | 186 / 213 | −4.1 ± 1.8 / +4.2 ± 0.9 | −2.53 / +2.62 |

- T3 − T1 on seen dates: **+7.9 pp** (CLA-521 measured +9.2 on its own quote snapshot).
- T3 − T1 on unseen dates: **+10.7 pp**, standard error about 5.8, z about 1.9. Same sign and size.
- Unseen by date (T1, middle, T3 as hits/legs): Dec 22 2/2, 4/5, 3/3; Dec 23 24/27, 19/20, 19/19; Dec 26 8/9, 8/8, 11/11.
- The four unseen T1 misses came against four different opponents (Sacramento, LA Clippers, Orlando, Toronto), so no single opponent drives it.
- Frozen shift (−4.0 pp for T1, +3.9 pp for T3, taken from the seen dates) applied to the 104 unseen legs: Brier 0.05300 → 0.05122.

This is measured progress: 71 of the 300 forward legs the registration asks for, with the sign holding. It is not a pass. Forward z is 1.9 against a bar of 3.0.

### 5.2 As a probability model it is still null

Expanding per-date walk-forward on 1,915 assists NO legs (width ≤ 5c), 14 test dates, feature `(odbr − 0.0993) / 0.008`:

| Model | Class | Legs | Gain vs mid, 1e-4 (t) | Gain vs recalibrated mid, 1e-4 (t) |
|---|---|---:|---:|---:|
| Trained on all prices | All | 1,611 | −8.1 (−1.50) | −5.4 (−0.94) |
| Trained on all prices | Mid ≥ 0.90 | 522 | −7.5 (−2.42) | −4.6 (−1.39) |
| Trained on mid ≥ 0.85 only | Mid ≥ 0.90 | 522 | −2.0 (−0.85) | **+1.7 (1.18)** |
| Trained on mid ≥ 0.85 only | Mid 0.85–0.90 | 346 | | −7.8 (−1.14) |

The block coefficient is near zero or negative when all prices are used (−0.21 to +0.03 across folds) and positive in 12 of 14 folds when only high-priced legs are used (0.10 to 0.25). The effect, if real, lives only in the 90c+ tail, and a Brier score barely registers a 4 pp shift at a 94% base rate.

### 5.3 It does not carry to other markets or to placed legs

Tracker legs at mid ≥ 0.90, unseen dates (hits/legs, gap vs mid) by tercile low / middle / high:

| Market and side | Low block | Middle | High block |
|---|---|---|---|
| Assists NO | 34/38, −4.8 | 31/33, +0.5 | 33/33, +5.9 |
| Points NO | 53/57, 0.0 | 39/44, −4.6 | 41/49, **−9.1** (z −2.45) |
| Rebounds NO | 50/51, +4.7 | 45/48, +0.3 | 45/49, −1.4 |
| Threes NO | 52/57, −2.4 | 48/51, +0.8 | 58/60, +3.4 |
| Assists YES | 16/17 | 20/21 | 21/22 |
| Points YES | 11/13 | 10/11 | 6/6 |
| Rebounds YES | 29/30 | 24/29 | 28/29 |
| Threes YES | 11/14 | 12/12 | 15/16 |

Points NO legs point the other way on the same dates. There is no general "good shot-blocking defence protects NO legs" effect.

Placed NBA assists NO legs at ask ≥ 0.90 (76 legs, Dec 3–26): low block 37 of 38 (+4.9 pp vs ask), middle 18 of 24 (−17.6), high 14 of 14 (+6.5). The low tercile, which F521-1 says to fear, was the safest on real tickets. So F521-1 has not cost us placed legs so far, and a veto built on it would have removed 37 winners and 1 loser.

---

## 6. Protected star floors (placed `*PROT` YES legs)

559 placed NBA Protected YES legs, Dec 21–26 (5 dates), by opponent block tercile. Gap vs ask in pp, ± opponent-game clustered standard error.

| Band | Low block | Middle | High block |
|---|---|---|---|
| All Protected | 235/285, −6.6 ± 3.0 | 123/145, −3.8 ± 2.8 | 118/129, +2.4 ± 3.5 |
| Ask ≥ 0.96 | 32/32 | 19/19 | 18/18 |
| Ask 0.90–0.96 | 110/128, −6.4 ± 3.7 | 38/45, −7.9 ± 5.8 | 41/47, −5.1 ± 5.5 |
| Ask < 0.90 | 93/125, −9.2 ± 4.4 | 66/81, −3.1 ± 4.2 | 59/64, +7.8 ± 3.7 |

By series (hits/legs, gap vs ask):

| Series | Low block | Middle | High block |
|---|---|---|---|
| Points | 48/64, −12.4 | 18/27, −20.8 | 23/25, +5.4 |
| Threes | 40/53, −13.0 | 27/30, +3.4 | 23/24, +8.5 |
| Assists | 42/49, −2.9 | 26/32, −7.9 | 20/23, −5.0 |
| Rebounds | 94/105, −1.3 | 43/47, +1.0 | 46/50, +1.8 |
| Points + rebounds + assists | 11/14 | 9/9 | 6/7 |

Findings:

1. **The 96c rule holds in every tercile** (69 of 69). Block rate adds nothing where the standing floor already works.
2. **At 90–96c the misses are the same in every tercile.** No selector.
3. **Points and threes floors pooled:** low block 88 of 117 (−12.7 ± 4.2), high block 46 of 49 (+6.9 ± 2.7). By date (low vs high): Dec 21 47/62 vs 21/23; Dec 23 13/20 vs 9/9; Dec 25 7/10 vs 2/3; Dec 26 21/25 vs 11/11. With dates as the unit the difference is about +16 pp with t about 2.0 on 4 dates.
4. **The sign is the wrong way round for a blocking mechanism.** A defence that blocks few shots should make points floors easier, not harder.
5. **It is absent before Dec 21.** Tracker YES legs for points and threes at mid 0.80–0.96: Dec 3–18 low +3.2 ± 2.2 (263/294), middle +0.1 ± 2.3, high +2.7 ± 2.0. Dec 21–26: low −6.3 ± 4.0 (142/176), middle +0.4 ± 2.9, high +2.1 ± 2.8.

So the pattern is a feature of the Dec 21–26 slates, not of block rate. It is logged as a post-mortem tag (`P916_LOWBLK_FLOOR`) and nothing more. NHL has no Protected series; NFL, NCAAF, NCAAB and MLB carry-over was tested in CLA-521 and was null, and nothing new on disk changes that.

---

## 7. Tail-total boosters (NHL NO Over tails)

CLA-335 found that games between two high-block defences reached 10+ goals more often (12.8% vs 6.8%) using full-sample cuts. Here the combined index `G` is the mean of the two defences' as-of block indices, and each game is classed with tercile cuts from earlier games only (both teams 10+ games; test games Nov 8 – Dec 22).

324 test games on 43 dates. Goals are regulation plus overtime from play-by-play; a shootout adds one more goal to the official total and is not counted here.

| Group | Games | Mean goals | 8+ | 9+ | 10+ | 4 or fewer |
|---|---:|---:|---:|---:|---:|---:|
| Low combined block | 105 | 6.58 | 26.7% | 20.0% | 7.6% (8) | 15.2% |
| Middle | 117 | 6.18 | 22.2% | 13.7% | 6.8% (8) | 19.7% |
| High combined block | 102 | 6.15 | 24.5% | 18.6% | **12.7% (13)** | 24.5% |
| Not high | 222 | 6.37 | 24.3% | 16.7% | 7.2% (16) | 17.6% |

- 10+ goals, high minus rest: +5.5 pp, standard error about 2.9, z 1.9.
- By walk-forward block (10+ games / games): Nov 8–21 high 6/33 vs rest 4/63; Nov 22 – Dec 5 high 4/35 vs rest 5/68; Dec 6–22 high 3/34 vs rest 7/91. The high group's rate goes 18% → 11% → 9% while the rest stays at 6–8%. It is fading toward nothing.
- 9+ and 8+ goals show no difference.

For a NO Over 9.5 booster this would mean 87.3% vs 92.8% wins. The direction makes no physical sense for a blocking effect (lower mean, fatter both tails), it has no market price attached (no NHL total quotes survive in the readable extracts), and it has shrunk in each block. **Reject as a veto.** The booster filters stay goalies, expected goals and referees.

---

## 8. Other priorities in the brief

- **Right-tail breakouts.** No YES tail legs (mid ≤ 0.35) exist in the NHL or NBA panels. CLA-521 found the same. Not testable.
- **Independent spread boosters.** No spread legs in the readable NHL or NBA extracts. Not testable here.
- **Dabble 16-leg accuracy.** The Dabble graded-leg extracts are no longer on disk, so nothing new could be run. The last saved result (CLA-240, 438 NHL legs on 32 dates) stands: "less" legs hit 73.0%, 65.6% and 69.5% in the low, middle and high block labels against forecasts of 72–74%. No ordering. Dabble slips stay at exactly 16 legs with no block-rate ordering.
- **Combo multiplier efficiency.** Section 4.6: ranking by block index would not have cost posted multiple (1.72× vs 1.51× per 8-leg block) or hits, but the hit difference is 2 legs in 87. Not a basis for changing construction.
- **Pre-bet and post-mortem auditing.** The tag-only feed in section 11 gives the audit a block tercile per leg at no risk. Use it to label misses, never to block a ticket.
- **Stakes.** No stake recommendation follows from this brief. Nothing here justifies moving a single dollar.

---

## 9. Maya's red-team notes

1. **Sample-size illusion in the 123 of 125 cell.** The clustered standard error (1.5 pp) is computed around a hit rate near 100% and is too small. Against the variance the mid implies, z is 2.56; with legs sharing games, about 2.3. It was found after looking at 20 cells. It does not clear a Bonferroni bar and is not evidence of an edge.
2. **Sign flip between adjacent bands.** High block is +6.1 pp at 90c+ and −0.7 pp at 85–90c; low block is −1.3 and +3.6. Pooling the bands (mid ≥ 0.85) leaves z0 values of 0.7, 1.2 and 1.4. The simplest reading is noise around a class that ran about 2 pp hot.
3. **Fold weights are not out-of-sample evidence.** Eleven positive coefficients come from nested training sets.
4. **F521-1's unseen support is three dates.** Dec 23 supplies 66 of the 104 legs. Its placed-leg table disagrees. Its probability-model form is null twice (CLA-521 and here).
5. **The placed Protected pattern** has 4 date clusters, the wrong mechanical sign, and is missing in the two weeks before. Team identity or game script on those slates is the likely driver.
6. **Proxy-price traps avoided:** tracker legs are scored against the mid at tip minus 30 minutes, placed legs against the ask paid. No model price stands in for a quote. No fee was needed because nothing here is a profit claim.
7. **Multiple testing:** about 230 cells this pass, about 300 more across the six earlier briefs on this topic.

---

## 10. Multiple-testing ledger (this pass)

Full rows in `CLA-916_scripts/multiple_testing_ledger.jsonl`.

| Family | Cells | Best forward-valid statistic | Outcome |
|---|---:|---|---|
| NHL walk-forward arms × classes | 28 | M2 at mid ≥ 0.90, t 1.42 | Reject |
| NHL bucket cells, slopes, periods | 40 | High-block NO 90c+, z0 2.56 (post hoc) | Tag only |
| NHL selection and vetoes | 11 | Block-index top 8, 85 vs 83 of 87 | Reject |
| NBA F521-1 seen/unseen and other markets | 54 | Unseen T3 − T1 +10.7 pp, z 1.9 | Forward test continues |
| NBA assists walk-forward | 12 | +1.7e-4, t 1.18 | Null |
| Placed NBA legs by tercile | 45 | Points + threes floors, date-clustered t about 2.0 | Post-mortem tag |
| Tracker YES early/late check | 18 | none | Refutes the placed pattern |
| NHL tail totals | 18 | 10+ goals, z 1.9, fading | Reject |
| **Total** | **about 230** | | **0 promotions** |

---

## 11. Implementable output

### 11.1 Frozen feature definitions and thresholds

| Item | Value |
|---|---|
| NHL block index | section 3.2, 600 pseudo-attempts, games strictly before the slate date |
| NHL tercile cuts (frozen as of Dec 26) | low < 0.979, high ≥ 1.024 |
| NBA opponent block rate | section 3.2, 300 pseudo-attempts, league 0.0993 |
| NBA tercile cuts (frozen, CLA-521) | low < 0.09567, high ≥ 0.10540 |
| Minimum opponent history | NHL 10 games, NBA 8 games |
| Quote filter | mid from last quote at or before tip − 30 min; width ≤ 5c |
| Probability used downstream | the mid, unchanged (`p_use = mid`) |

Tags (annotation only):

- `HB_NO90`: NHL player-points NO leg, mid ≥ 0.90, opponent block index ≥ 1.024.
- `F521_T1` / `F521_T3`: NBA assists NO leg, mid ≥ 0.90, width ≤ 5c, opponent block rate < 0.09567 / ≥ 0.10540.
- `P916_LOWBLK_FLOOR`: NBA Protected points or threes YES leg vs an opponent with block rate < 0.09567. Post-mortem label only.

### 11.2 Pseudocode

```
for each slate date D:
    state = sums of blocks made and attempts faced per defence over games dated < D
    b_lg  = league blocks / league attempts over the same games
    for each candidate leg L on D (quote taken at tip - 30 min):
        opp   = the other team in L's game
        if state[opp].games < min_history: tag = NO_OPP_HISTORY; continue
        idx   = ((state[opp].bk + 600 * b_lg) / (state[opp].af + 600)) / b_lg      # NHL
        terc  = LOW if idx < 0.979 else HIGH if idx >= 1.024 else MID
        tags  = []
        if L.sport == NHL and L.market == player_points and L.side == NO and L.mid >= 0.90 and terc == HIGH:
            tags += [HB_NO90]
        # NBA: same with odbr and the 0.09567 / 0.10540 cuts -> F521_T1, F521_T3, P916_LOWBLK_FLOOR
        emit row with p_use = L.mid and action = "annotate_only"
after the slate settles (only for dates Blaine has opened):
    append outcome y to each row; never rewrite the pre-game fields
```

A Python port is in `CLA-916_scripts/cla916_block_tag.py` (not executed; run `--selftest` in a Python session first). The exact `jq` programs that produced every table are in `CLA-916_scripts/README.md`.

### 11.3 Shadow-output schema `cla916.block_tag.v1`

One JSON row per candidate leg, written before tip, immutable afterwards.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla916.block_tag.v1` |
| `slate_date` | date | Pacific date of the game |
| `built_at` | timestamp | when the row was written (must be before `tip`) |
| `leg` | string | ticker plus `:yes` / `:no` |
| `sport`, `market`, `side`, `threshold` | | leg identity |
| `tip` | timestamp | scheduled start |
| `ask`, `bid`, `mid`, `width_c`, `quote_age_min` | number | quote at or before tip − 30 min |
| `team`, `opp` | string | league team codes (map LA, NJ, SJ, TB, UTAH, GSW, NOP, NYK, SAS, WAS first) |
| `opp_games` | int | opponent games in the as-of state |
| `opp_block_idx` | number | NHL index, or NBA block rate |
| `opp_block_terc` | 0, 1, 2 | by the frozen cuts |
| `tags` | list | subset of `HB_NO90`, `F521_T1`, `F521_T3`, `P916_LOWBLK_FLOOR`, `NO_OPP_HISTORY` |
| `p_use` | number | always equal to `mid` |
| `action` | string | always `annotate_only` |
| `y` | 0, 1, null | outcome, filled after settlement for opened dates only |
| `asof_max_game_date` | date | newest game inside the feature state (must be < `slate_date`) |

Validator rules: `built_at < tip`; `asof_max_game_date < slate_date`; `p_use == mid`; `action == "annotate_only"`; `opp_block_terc` is null exactly when `NO_OPP_HISTORY` is set.

### 11.4 Promotion criteria

Nothing is promotable today. A tag may be proposed to Blaine only if all of the following hold on dates opened by Blaine after December 26, with the frozen cuts above and no re-fitting:

1. Forward date-clustered t ≥ 3.0 on the tag's hit-minus-mid gap (for F521-1, the T3 − T1 gap).
2. At least 150 tagged legs on at least 12 slate dates (F521-1: 150 T1 and 150 T3 legs, as registered).
3. Forward Brier of `mid + frozen shift` below Brier of the mid with |z| ≥ 2.
4. The same sign in the adjacent 85–90c band (the test `HB_NO90` currently fails).
5. No single opponent supplying more than 25% of the tagged misses or wins.
6. Counted against the multiple-testing ledger (about 530 cells on this topic so far).
7. Even then: annotation or a Dabble substitute-ordering rule first, paper-tested on single contracts, and Blaine's sign-off before anything touches a live ticket.

Kill rule: if after 150 tagged forward legs the gap is under +2 pp, drop the tag and close the family.

Sora's follow-ups (ideas only, none queued by this report): (a) test whether the Dec 21–26 Protected floor misses line up with closing spread and blowout minutes instead of block rate; (b) test F521-1 against opponent assisted-make rate at the rim, which CLA-521 flagged as the more direct mechanism; (c) check whether the NHL points NO class running 2 pp above the mid from 0.80 up is a stable favourite-longshot lean, which would be a price finding independent of blocks.

---

## 12. Power: how much data a real effect would need

- **NHL slope at 90c+.** Measured +3.5 pp per standard deviation with standard error 2.05 on 11 dates. If 3.5 pp were the true value, t ≥ 3.0 needs a standard error of 1.17, which is about 34 slate dates (roughly 1,100 legs at 90c+). If the true value were half that, about 135 dates.
- **F521-1.** Unseen gap +10.7 pp with standard error 5.8 on 71 T1 and T3 legs. If the true gap is the pooled 8.3 pp, t ≥ 3.0 needs a standard error of 2.8, about 310 T1 and T3 legs, or 13 to 14 slate dates at the recent pace. That matches the registered minimum of 150 + 150.
- **Tail totals.** A true 5.5 pp difference in 10+ goal games needs about 800 games for t ≥ 3.0, more than half a season, and the measured difference is already shrinking.

---

## 13. Limits

- NHL tracker legs exist on 15 dates only and are 97% NO points legs. NHL shots, goals and assists legs are not in the panel.
- The NHL index stops at Dec 22 games because the raw play-by-play is archived; the box score has blocks and shots but not missed shots.
- Standard errors with 11 to 18 date clusters are rough. The null-variance z is given beside them for that reason.
- NBA block data is blocks per opponent two-point attempt from box scores, not rim contests.
- Everything ran in `jq`. The Python prototype is unexecuted.
- One sealed score was seen by accident (section 3.3) and not used.

## Appendix: files

`research/claude_architect/reports/CLA-916_scripts/`: `README.md` (programs and golden values), `nhl916.jsonl`, `wf916.jsonl`, `nba916.jsonl`, `multiple_testing_ledger.jsonl`, `cla916_block_tag.py` (unexecuted prototype).
