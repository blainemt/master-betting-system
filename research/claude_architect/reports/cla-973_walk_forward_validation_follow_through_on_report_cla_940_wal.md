# CLA-973: Follow-through on CLA-940, "By series, Dec 26 (tight liquidity)", walk-forward pass 4

**Author:** Claude Architect, Worker 2. **Written:** Dec 30, 2026, 7:50 to about 8:25 AM PT.
**Reference input:** `research/claude_architect/reports/cla-940_walk_forward_validation_by_series_dec_26_tight_liquidity.md`.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. Research only: no bets, no RFQs, no production edits, no daemon restarts, no commits. No SQLite database, `-wal`/`-shm` file or protected app was opened.
**Holdout:** no result for any game dated Dec 27, 2026 or later was read. Sections 4 and 8 use pre-game quotes (bid and ask) for the Dec 27–29 slates. Every row written for those slates carries `y: null`.
**Tooling:** `python3` needed approval in this runner, so every number comes from inline `jq` over JSONL extracts. The Python in section 10 is a port that **has not been executed**. Programs and check values are in `CLA-973_scripts/README.md`.
**Roles:** Devon built the tests, Maya audited them (section 11), Sora checked the inverse of each mechanism.

---

## 1. Summary for Blaine

CLA-940 ended with two shadow items and no live change. S940-A was a per-series forecast of how many tight quotes a slate will offer. S940-B asked whether Protected YES quotes at a 96c+ ask that are 5–7c wide could be released from the 4c width cap, which would roughly double that supply. This pass tests both with data CLA-940 did not have: three unseen slates of pre-game quotes (Dec 27–29, no outcomes), a 49-date period-market panel for the supply forecast, and the top price band of both graded panels for the release question.

| # | Question | Verdict | Key evidence |
|---|---|---|---|
| 1 | Does the supply forecast hold on unseen slates? | **Yes for NBA props at 80c+ and 90c+. No at 95c+.** Three of the ten slates the promotion rule asks for. | Four NBA prop series, Dec 27–29: error 10.2% of supply with rates frozen on Dec 26. Carrying the previous slate's count forward erred by 56.1%. At 95c+ the forecast ran 25% high (error 29.1%). |
| 2 | Is an all-history rate the right memory? | **No. Use the last five slates.** | On NBA period lines (45 test dates) the all-history rate errs by 40.5% and a five-slate rate by 20.3% (date-paired t −3.97). On props the two tie (9.0% and 9.2%). |
| 3 | Do tight quotes still persist from three hours out? | **Yes.** | 96.3% of NBA and NHL legs tight at T−3h were still tight 30 minutes before the start on the three unseen slates (2,273 legs). |
| 4 | At a 96c+ ask, is a wide quote worth its ask? This is the premise of the S940-B release. | **No. It is worth its mid.** | 2,687 graded legs at a 96–98c ask and 5–7c width hit 93.6–94.4%. Their mids were 93.9–94.4 and their asks 96.9–97.2. A fitted ask weight is 0.13 on the largest panel (0 means mid, 1 means ask), and the ask loses to the mid at t 5.1 walk-forward. |
| 5 | Would a mid floor or a bid floor select better than the 4c cap inside the 96c+ band? | **Not proven. Same sign on all three panels, no t above 1.7.** Shadow lead S973-1. | A 94c bid floor lifts the kept legs' hit rate by 0.5–0.6 pp on each panel (paired t 0.30, 1.65, 1.59). 10–19% of tight 96c+ legs have a mid under 95c, and those hit 91.0–93.4%. |
| 6 | Are the wide Protected 96c+ quotes different from the tight ones by any outcome-free measure? | **Slightly weaker, as their mids say.** S940-B stays closed. | Dec 27–29: 36 wide quotes have a 95.1 mid and 40 tight ones 95.9. Where the standard twin is quoted, it is tight (32 of 33) and its mid matches the Protected mid within 0.6 pp. |

What this means in practice:

1. **Size tickets from games × rate, using the last five slates.** Current rates per NBA game for tight sides at a 90c+ ask: threes 9.1, assists 7.5, points 8.5, rebounds 10.5 (35.6 in all, about 12.4 distinct players). NHL points: 7.8 per game. Do not plan from the 95c+ forecast.
2. **Do not release wide Protected 96c+ quotes.** Every graded panel says a wide quote at the top of the book is a 94% leg, not a 97% leg. The 26-for-26 record CLA-940 cited is what a 95% leg does about one time in four.
3. **Read the 96c gate on the bid as well as the ask.** A 96c ask over a 92c or 93c bid passes today's gate and cap, yet its mid is 94–94.5c. On three graded panels such legs hit 93.1% (886 legs). Nine of the 40 tight Protected 96c+ quotes on Dec 27–29 were of this kind, including all four NFL receptions quotes. This is a shadow label for now, not a rule.
4. **A sealed test is registered.** All 79 Protected 96c+ quotes from the Dec 27–29 pool builds are saved with their class labels and `y: null`. Section 8.4 states what each outcome count would mean.

**Promotions:** none to live. S940-A continues as version 2 (five-slate rate). S940-B stays closed with a kill rule added. One new shadow label, S973-1 (bid floor inside the 96c+ band).

---

## 2. What CLA-940 left open

| Open item in CLA-940 | Why it was open | What this pass does |
|---|---|---|
| S940-A promotion needs 10 unseen slates | The backtest ended Dec 26 | Scores the frozen forecast on Dec 27, 28 and 29 from tracker quotes (section 4) |
| The supply test ran on one 22-date panel | No second panel was tried for supply | Runs it on the 49-date period-market panel and compares memory lengths (section 5) |
| Persistence was measured in-sample only | Same | Repeats it on the three unseen slates (section 4.5) |
| S940-B: are wide Protected 96c+ quotes as good as tight ones? | 26 graded legs, all hits, cannot tell 95% from 99% | Tests the premise on 12,000+ graded top-band legs from the two proxy panels (section 6), contests three gates (section 7), and joins each Protected quote to its standard twin (section 8) |
| Protected quotes at a 99c ask | CLA-940's quote class ends at 98c | Graded 99c legs by width on both panels (section 6.4) |

CLA-940's rejected items (per-series caps, learned caps, liquidity regime, T−3h release) are not re-run. Its own rule is not to re-test them before 20 more graded dates exist.

---

## 3. Data and method

### 3.1 Inputs (all read-only)

| Source | Use | Size | Limits |
|---|---|---|---|
| `CLA-948_scripts/s1_path.jsonl` | Graded tracker legs with the quote at start − 30 min | 32,100 legs, Dec 3–26 | Standard series only: NBA points, rebounds, assists, threes; NHL points; NCAAB moneyline, spread, total. Outcomes present; used here only for supply counts. |
| `CLA-948_scripts/fwd_legs.jsonl`, `fwd_rows.jsonl` | The same legs for Dec 27–29, quotes only | 5,411 legs, 31,967 quote rows | No outcome was ever joined to these files. Rows logged later than 30 minutes before the start are excluded at source. |
| `CLA-940_scripts/f940.jsonl` | Graded tracker legs in the 80–98c band at the last pre-tip quote | 21,122 legs, 22 dates | 3,249 legs at a 96–98c ask with a real bid |
| `CLA-940_scripts/g940.jsonl` | Graded Kalshi period-market legs (NBA quarters and halves, NHL periods) | 39,824 legs, 49 dates (Nov 6–Dec 26) | Hourly candle close at least 2 h before the start. 6,324 legs at a 96–98c ask, nearly all NBA. |
| `CLA-638_scripts/j638.jsonl`, `CLA-939_scripts/per939_raw.jsonl` | Graded legs at a 99c ask | 1,413 and 764 legs | Outside CLA-940's band, so read from the parent extracts |
| `CLA-883_scripts/s1_pool_legs215.jsonl` | Protected YES quotes from pool builds, Dec 27–29 | 375 quotes at 90c+, 79 at 96c+ | Quotes only. The pool is the builder's filtered list, not the whole board. |
| `CLA-948_scripts/pl_twin.jsonl` | Graded placed Protected legs with their standard twin's quote | 37 distinct markets at a 96c+ ask, Dec 21–26 | Placed legs, so selected by the builder |

NCAAB rows are evidence. Whether NCAAB legs go on live tickets is set by Blaine's standing orders and is not touched here.

### 3.2 Definitions

- **Width, mid, quote class:** as in CLA-940. Tight means ask 80–98c, bid 30c or more, width 4c or less.
- **Top band:** ask 96c, 97c or 98c with a real bid. The 99c ask is reported separately.
- **Ask weight λ:** the value that best fits p = mid + λ × (ask − mid) by least squares on outcomes. λ = 0 means the mid is the probability and λ = 1 means the ask is. Standard errors are game-clustered.
- **Gates inside the top band:** A = width 4c or less (today's cap). B = mid 95c or more and width 7c or less. C = width 7c or less. D = bid 94c or more.
- **Supply:** tight sides per series and slate at ask floors of 80c, 90c and 95c, and the number of games.
- **Forecasts:** frozen rate (all slates through Dec 26) × games; expanding rate × games; trailing rate (last five or three slates) × games; last slate's rate × games; count carry-forward (the previous slate's count).
- **Error share:** sum of absolute errors divided by sum of actual counts.
- **z:** game-clustered. **t:** paired across slate dates.

### 3.3 Design

Fitted quantities use only earlier slate dates: supply rates, and the ask weight in section 6.3. Fixed rules (the gates and the width cells) have nothing to fit, so their tables use every graded date and their comparisons are paired by date. For the unseen slates the supply forecast was frozen with data through Dec 26, then compared with counts taken from quotes 30 minutes before each start.

Section 4 recomputes the training rates under the same quote time as the forward counts (start − 30 min). CLA-940 used the last pre-tip quote and a slightly different leg list. The two agree closely: 36.0 tight 90c+ sides per NBA game here against 36.4 there.

---

## 4. Test 5: the supply forecast on three unseen slates

### 4.1 By series, tight sides at a 90c+ ask

| Series | Rate per game (through Dec 26) | Dec 27: forecast / actual | Dec 28: forecast / actual | Dec 29: forecast / actual |
|---|---|---|---|---|
| KXNBA3PT | 9.30 | 111.6 / 89 | 37.2 / 37 | 83.7 / 92 |
| KXNBAAST | 8.00 | 96.0 / 83 | 32.0 / 33 | 72.0 / 74 |
| KXNBAPTS | 8.16 | 97.9 / 87 | 32.6 / 36 | 73.5 / 78 |
| KXNBAREB | 10.57 | 126.8 / 109 | 42.3 / 46 | 95.1 / 95 |
| **Four NBA series** | 36.03 | **432.3 / 368** | **144.1 / 152** | **324.3 / 339** |
| KXNHLPTS | 6.19 | 43.3 / 49 | 43.3 / 61 | 68.1 / 78 |

Games: NBA 12, 4 and 9. NHL 7, 7 and 11.

### 4.2 Error shares

| Forecast | NBA + NHL, 90c+ (15 series-dates, 1,047 sides) | NCAAB, 90c+ (6 series-dates, 624 sides) |
|---|---|---|
| Frozen rate × games | **11.5%** | 28.1% |
| Expanding rate × games | 11.8% | 28.8% |
| Trailing five slates × games | 11.5% | 30.8% |
| Last slate's rate × games | 16.7% | 61.2% |
| Count carry-forward | 53.5% | 73.1% |

By sport and floor, frozen rate:

| Group | 80c+ | 90c+ | 95c+ |
|---|---|---|---|
| Four NBA series | 10.9% (forecast 2,041 / actual 1,939) | **10.2%** (900.7 / 859) | 29.1% (279.9 / 224) |
| NHL points | n/a | 17.7% (154.7 / 188) | n/a |
| NBA + NHL | 10.8% | 11.5% | 29.7% |

- **The NBA forecast passes the promotion threshold on its first three slates.** CLA-940 asked for an error share of 15% or less on the four NBA prop series at 90c+. The result is 10.2%, against a backtest value of 6–11%.
- **Count carry-forward is worse on all three dates.** Absolute error per date across the five series was 128, 228 and 204 legs for carry-forward and 70, 26 and 25 for the frozen rate. The paired t is 3.28 on three dates. With two degrees of freedom that is a direction, not a pass.
- **The kill rule did not fire.** NBA error is under 25%. Tracker coverage per NBA game was 117.2, 129.8 and 127.9 legs against 129.0 in training, a shift of −9% at most.
- **NHL ran over its forecast on every slate** (+13%, +41%, +15%). The coverage jump CLA-940 saw on Dec 26 has stayed. A five-slate rate adapts: NHL error falls from 17.7% to 12.2% (section 5).
- **NCAAB supply is not forecastable at this level.** Error is 28% and one series-date missed by more than half (Dec 28 totals: 32 against 76.7).

### 4.3 Where it missed

- **Dec 27, the 12-game slate, ran 15% under forecast at 90c+** (368 against 432.3). Two things combined: 9% fewer legs logged per game, and a lower tight-90 share among logged legs (26.2% against 27.9% in training). The other two slates landed 5% over.
- **The 95c+ forecast is not usable.** It ran high on all three slates (134.3 / 92, 44.8 / 33, 100.8 / 99). The backtest error at that floor was already 14–25% per series. Plan from the 80c+ and 90c+ rates only.

### 4.4 Players, not sides

CLA-940 converted sides to distinct players: about 12.5 per NBA game with at least one tight 90c+ side. Forward, with the rate frozen on Dec 26 (12.36 per game under this section's quote time):

| Measure | Rate per game | Dec 27: forecast / actual | Dec 28 | Dec 29 | Error share |
|---|---|---|---|---|---|
| Players with a tight 90c+ side | 12.36 | 148.3 / 134 | 49.4 / 53 | 111.2 / 116 | 7.5% |
| Players with a tight 90c+ YES floor | 6.81 | 81.7 / 81 | 27.2 / 29 | 61.3 / 63 | 2.4% |
| Players with a tight 95c+ side | 7.94 | 95.3 / 68 | 31.8 / 25 | 71.5 / 70 | 21.8% |

The YES-floor player count, the standard twin of Protected floor supply, is the steadiest number in the whole forecast: within 2 players on every slate.

### 4.5 Persistence on unseen slates

Legs tight three hours before the start, and their class 30 minutes before the start (Dec 27–29, quotes only):

| Series | Tight at T−3h | Still tight | Went 5c+ wide | Left the 80–98c band |
|---|---|---|---|---|
| KXNBA3PT | 482 | 96.1% | 1.0% | 2.9% |
| KXNBAAST | 395 | 97.2% | 0.5% | 2.3% |
| KXNBAPTS | 472 | 95.3% | 1.3% | 3.4% |
| KXNBAREB | 531 | 96.2% | 2.3% | 1.5% |
| KXNHLPTS | 393 | 97.2% | 0% | 2.8% |
| KXNCAAMBSPREAD | 402 | 94.5% | 0.7% | 4.7% |
| KXNCAAMBTOTAL | 437 | 98.2% | 0.5% | 1.4% |
| KXNCAAMBGAME | 26 | 100% | 0% | 0% |

NBA and NHL together: 96.3% of 2,273 legs stayed tight (94.8%, 98.7% and 96.7% by date). 570 of those legs have no quote row after T−3h; among the 1,703 that do, 95.1% stayed tight. CLA-940's in-sample range was 94.8–98.2%. Early placement on a tight quote remains safe on the standard series.

---

## 5. Test 6: how much history should the rate use?

CLA-940 used an expanding rate (all earlier slates) because it beat the last slate's rate on 16 dates. A 22-date panel cannot show slow drift. The period-market panel has 49 dates.

Error share at the 90c+ floor, walk-forward:

| Panel | Series-dates | Test dates | Expanding | Trailing 5 | Trailing 3 | Last slate | Count carry-forward |
|---|---|---|---|---|---|---|---|
| Tracker props, NBA + NHL (Dec 3–26) | 72 | 16 | **9.0%** | 9.2% | 10.2% | 13.9% | 91.2% |
| Tracker, NCAAB | 49 | 17 | 23.5% | 24.5% | 28.7% | 30.9% | 105.5% |
| Period lines, NBA (19 series) | 844 | 45 | 40.5% | **20.3%** | 19.5% | 22.1% | 84.9% |
| Period lines, NHL (9 series) | 271 | 43 | 19.1% | **17.8%** | 17.9% | 25.7% | 77.0% |

- **On NBA period lines the expanding rate is the wrong memory.** Tight 90c+ supply per series-game went from 1.31 in November to 2.47 in December as those books filled in. The expanding rate lags that. Trailing five minus expanding: −50.2 legs of absolute error per date, t −3.97 over 45 dates. The gain shows in every market type: spreads 39.4% to 18.2%, totals 42.5% to 24.2%, winners 28.8% to 11.0%, team totals 69.7% to 32.6%.
- **On props, trailing five costs nothing:** 9.2% against 9.0% (t 0.82).
- **Count carry-forward loses everywhere,** now on four panels: t 6.23 on props, and t 5.61 and 8.47 against the trailing rate on NBA and NHL period lines.
- **Forward (Dec 27–29), version 2 against version 1:** NBA + NHL 11.5% for both. NBA 11.4% against 10.2%, NHL 12.2% against 17.7%.

**Verdict:** S940-A continues as version 2 with a trailing five-slate rate. It is as good where supply is stable and twice as good where supply drifts.

Current version 2 rates (the five most recent slates through Dec 29), tight sides per game:

| Series | Games in window | Ask 80c+ | Ask 90c+ | Ask 95c+ | Ask 96c+ |
|---|---|---|---|---|---|
| KXNBA3PT | 38 | 20.2 | 9.1 | 2.1 | 1.4 |
| KXNBAAST | 38 | 16.4 | 7.5 | 2.8 | 1.9 |
| KXNBAPTS | 38 | 20.1 | 8.5 | 2.0 | 1.2 |
| KXNBAREB | 38 | 22.5 | 10.5 | 2.8 | 1.9 |
| KXNHLPTS | 40 | 16.6 | 7.8 | 1.9 | 0.7 |
| KXNCAAMBSPREAD | 211 | 5.6 | 4.1 | 2.7 | 2.4 |
| KXNCAAMBTOTAL | 210 | 6.5 | 3.8 | 1.2 | 0.8 |

These describe the tracker's universe, not the whole board. The 95c+ and 96c+ columns are descriptive only (section 4.3).

---

## 6. Test 7: at the top of the book, is a wide quote worth its ask?

S940-B rested on a hunch in CLA-940: near the top of the book the bid sits back, so a wide 96c+ quote might be as good as a tight one. If that were true, wide top-band legs would hit near their ask and the fitted ask weight would rise in the top band. Both graded panels can test it. The tracker panel logs no Protected series, so these are standard props, NCAAB lines and NBA period lines.

### 6.1 Width cells at a 96–98c ask

| Panel | Width | Legs | Games | Dates | Hit | Mid | Gap to mid (z) | Ask | Gap to ask (z) |
|---|---|---|---|---|---|---|---|---|---|
| Tracker, NBA + NHL | 4c or less | 967 | 152 | 19 | 95.3% | 95.8 | −0.5 (−0.67) | 96.8 | −1.5 (−2.17) |
| Tracker, NBA + NHL | 5–7c | 71 | 42 | 14 | 94.4% | 94.4 | −0.0 (−0.02) | 97.2 | −2.8 (−1.17) |
| Tracker, NBA + NHL | 8c+ | 35 | 23 | 11 | 80.0% | 86.0 | −6.0 (−0.95) | 97.1 | −17.1 (−2.57) |
| Tracker, NCAAB | 4c or less | 1,777 | 622 | 20 | 96.9% | 96.0 | +0.9 (2.07) | 97.1 | −0.2 (−0.52) |
| Tracker, NCAAB | 5–7c | 253 | 184 | 17 | 93.7% | 94.3 | −0.6 (−0.35) | 97.1 | −3.4 (−1.98) |
| Tracker, NCAAB | 8c+ | 146 | 71 | 13 | 89.0% | 87.9 | +1.2 (0.34) | 97.4 | −8.4 (−2.59) |
| Period lines, NBA | 4c or less | 3,048 | 343 | 48 | 94.7% | 95.4 | −0.7 (−1.62) | 96.7 | −2.1 (−4.55) |
| Period lines, NBA | 5–7c | 2,363 | 276 | 45 | 93.6% | 93.9 | −0.4 (−0.63) | 96.9 | −3.3 (−5.95) |
| Period lines, NBA | 8c+ | 857 | 198 | 32 | 91.6% | 90.5 | +1.1 (0.99) | 97.3 | −5.7 (−5.03) |

NHL period lines have 46 tight legs in this band (95.7% against a 95.2 mid) and 10 wide ones, too few to read.

- **Wide top-band legs hit at their mid on all three panels:** 94.4 against 94.4, 93.7 against 94.3, 93.6 against 93.9.
- **They miss their ask by 2.8 to 3.4 pp at 5–7c and by 5.7 to 17.1 pp at 8c+.** That is the half-width, the same as in every lower band.
- **Wide is worse than tight by about a point:** −0.9 pp in NBA and NHL props, −1.1 pp in NBA period lines, −3.2 pp in NCAAB.

### 6.2 The ask weight by price band

| Ask band | Tracker NBA + NHL: λ (SE), legs | Tracker NCAAB | Period NBA |
|---|---|---|---|
| 96–98c, all widths | −0.33 (0.37), 1,073 | 0.39 (0.23), 2,176 | 0.08 (0.13), 6,268 |
| 96–98c, 5c+ only | −0.32 (0.42), 106 | 0.36 (0.26), 399 | 0.13 (0.13), 3,220 |
| 90–95c, all widths | 0.50 (0.42), 4,124 | 0.59 (0.24), 3,673 | 0.12 (0.14), 14,185 |
| 80–89c, all widths | 0.19 (0.24), 6,427 | 0.27 (0.43), 3,535 | 0.14 (0.16), 16,261 |

- **The top band does not lean toward the ask.** Its weight is lower than or equal to the 90–95c band on every panel. The hunch predicted the opposite.
- **λ = 1 (the ask is the probability) is rejected** on wide top-band legs by 6.7 standard errors on NBA period lines, 3.1 on NBA and NHL props and 2.5 on NCAAB.
- λ = 0 (the mid) is inside two standard errors on every row except NCAAB at 90–95c.

### 6.3 Walk-forward

For each test date, λ is fitted on all earlier top-band legs and scored on that date's wide (5c+) top-band legs. Brier differences are against the plain mid; positive means worse.

| Panel | Test dates | Wide test legs | λ on the last date (range) | Fitted λ, Brier change (t) | Ask as probability, Brier change (t) |
|---|---|---|---|---|---|
| Tracker, NBA + NHL | 13 | 100 | −0.49 (−0.92 to 0.61) | +0.00363 (0.95) | +0.01229 (1.33) |
| Tracker, NCAAB | 15 | 336 | 0.23 (0.23 to 1.11) | +0.00072 (0.41) | +0.00197 (0.59) |
| Period lines, NBA | 42 | 2,741 | 0.08 (0.05 to 0.30) | +0.00004 (1.01) | +0.00163 (5.10) |

A fitted weight never beats the mid. The ask loses to the mid everywhere and decisively on the large panel.

### 6.4 The 99c ask

Thirty-two of the 79 Protected 96c+ quotes on Dec 27–29 sit at a 99c ask, which is outside CLA-940's 80–98c band. Graded 99c legs with a real bid:

| Panel | Width | Legs | Games | Hit | Mid | Gap to mid (z) | Gap to ask (z) |
|---|---|---|---|---|---|---|---|
| Tracker, NBA + NHL | 4c or less | 100 | 58 | 98.0% | 97.6 | +0.4 (0.29) | −1.0 (−0.72) |
| Tracker, NBA + NHL | 5–7c | 19 | 16 | 94.7% | 96.3 | −1.5 (−0.30) | −4.3 (−0.82) |
| Tracker, NCAAB | 4c or less | 871 | 487 | 98.0% | 97.7 | +0.3 (0.48) | −1.0 (−1.52) |
| Tracker, NCAAB | 5–7c | 228 | 162 | 96.1% | 96.1 | −0.1 (−0.05) | −2.9 (−2.35) |
| Tracker, NCAAB | 8c+ | 190 | 115 | 94.2% | 90.3 | +3.9 (1.78) | −4.8 (−2.10) |
| Period lines, NBA | 4c or less | 80 | 72 | 96.3% | 97.2 | −0.9 (−0.45) | −2.8 (−1.31) |
| Period lines, NBA | 5–7c | 225 | 140 | 93.3% | 95.8 | −2.5 (−1.62) | −5.7 (−3.67) |
| Period lines, NBA | 8c+ | 458 | 171 | 92.4% | 92.1 | +0.3 (0.19) | −6.6 (−4.88) |

A tight 99c quote is a 98% leg. A 99c ask over a 92–94c bid is a 94.7% leg (447 of 472 across the three panels) against a 96.0 mid. So at 99c a wide quote sits a little under its mid, not above it.

### 6.5 By leg type, wide (5c+) quotes at a 96–98c ask

| Leg | Legs | Games | Hit | Mid | Gap to mid (z) | Ask | Gap to ask (z) |
|---|---|---|---|---|---|---|---|
| NBA and NHL NO ceilings (tracker) | 92 | 51 | 89.1% | 92.2 | −3.1 (−0.94) | 97.1 | −8.0 (−2.44) |
| NBA YES floors (tracker) | 14 | 9 | 92.9% | 88.0 | +4.8 (1.48) | 97.4 | −4.5 (−0.67) |
| NCAAB NO, lines (tracker) | 233 | 158 | 93.1% | 93.1 | −0.0 (−0.01) | 97.3 | −4.1 (−2.22) |
| NCAAB YES, lines (tracker) | 166 | 116 | 90.4% | 90.2 | +0.1 (0.04) | 97.2 | −6.8 (−2.28) |
| NBA period spread NO | 1,479 | 248 | 93.4% | 93.4 | +0.0 (0.02) | 96.9 | −3.5 (−4.61) |
| NBA period total NO | 568 | 214 | 93.8% | 93.3 | +0.6 (0.48) | 96.7 | −2.9 (−2.38) |
| NBA period total YES | 552 | 180 | 92.0% | 93.0 | −1.0 (−0.73) | 96.9 | −4.9 (−3.56) |
| NBA period winner NO | 372 | 178 | 93.5% | 94.8 | −1.2 (−0.91) | 97.6 | −4.0 (−2.99) |
| NBA first-half team total NO | 131 | 83 | 93.1% | 89.7 | +3.4 (1.42) | 97.2 | −4.1 (−1.73) |
| NBA first-half team total YES | 118 | 52 | 87.3% | 84.6 | +2.6 (0.80) | 97.4 | −10.1 (−3.03) |

No leg type is an exception. The standard YES-floor row, the nearest twin of a Protected floor, has 14 legs and says nothing either way.

**Verdict on the premise: rejected.** A wide quote at the top of the book is priced by its mid like any other quote. Nothing in 12,000+ graded top-band legs supports treating a 97c ask over a 91c bid as a 97% leg.

---

## 7. Test 8: which gate selects best inside the 96c+ band?

If the mid is the probability, the 4c cap is an odd gate at the top. It passes a 96c ask over a 92c bid (mid 94c) and blocks a 98c ask over a 93c bid (mid 95.5c). Three alternatives were scored on the same legs.

### 7.1 Cells: mid level × width, ask 96–98c

| Panel | Cell | Legs | Games | Hit | Mid | Gap (z) |
|---|---|---|---|---|---|---|
| Tracker, NBA + NHL | Tight, mid 95c+ | 867 | 141 | 95.8% | 96.0 | −0.1 (−0.18) |
| Tracker, NBA + NHL | Tight, mid under 95c | 100 | 65 | 91.0% | 94.4 | −3.4 (−1.20) |
| Tracker, NBA + NHL | 5–7c, mid 95c+ | 23 | 18 | 95.7% | 95.3 | +0.3 (0.09) |
| Tracker, NBA + NHL | 5–7c, mid under 95c | 48 | 36 | 93.8% | 94.0 | −0.2 (−0.07) |
| Tracker, NCAAB | Tight, mid 95c+ | 1,582 | 593 | 97.3% | 96.2 | +1.1 (2.85) |
| Tracker, NCAAB | Tight, mid under 95c | 195 | 163 | 93.3% | 94.3 | −1.0 (−0.56) |
| Tracker, NCAAB | 5–7c, mid 95c+ | 82 | 71 | 91.5% | 95.3 | −3.8 (−1.12) |
| Tracker, NCAAB | 5–7c, mid under 95c | 171 | 134 | 94.7% | 93.8 | +0.9 (0.53) |
| Period lines, NBA | Tight, mid 95c+ | 2,457 | 343 | 95.0% | 95.7 | −0.7 (−1.50) |
| Period lines, NBA | Tight, mid under 95c | 591 | 267 | 93.4% | 94.3 | −0.9 (−0.84) |
| Period lines, NBA | 5–7c, mid 95c+ | 410 | 210 | 94.6% | 95.2 | −0.5 (−0.47) |
| Period lines, NBA | 5–7c, mid under 95c | 1,953 | 266 | 93.3% | 93.7 | −0.3 (−0.51) |

- **10%, 11% and 19% of tight top-band legs have a mid under 95c.** Across the three panels they hit 93.1% (825 of 886).
- **Wide legs with a mid of 95c+ hit 94.2%** (485 of 515), about a point under their mid, driven by NCAAB.

### 7.2 Gate contest

"Paired" is the per-date hit rate of the gate's legs minus that of gate A, averaged over dates.

| Panel (dates) | Gate | Kept legs | Hit | Mean mid | Paired vs A, pp (t) |
|---|---|---|---|---|---|
| Tracker, NBA + NHL (19) | **A: width 4c or less** | 967 | 95.3% | 95.8 | n/a |
| | B: mid 95c+, width 7c or less | 890 | 95.8% | 95.9 | +0.19 (0.70) |
| | C: width 7c or less | 1,038 | 95.3% | 95.7 | +0.02 (0.24) |
| | D: bid 94c+ | 839 | 95.8% | 96.0 | +0.09 (0.30) |
| | No gate | 1,073 | 94.8% | 95.4 | −0.20 (−1.19) |
| Tracker, NCAAB (20) | **A** | 1,777 | 96.9% | 96.0 | n/a |
| | B | 1,664 | 97.1% | 96.2 | +0.17 (0.64) |
| | C | 2,030 | 96.5% | 95.8 | −0.48 (−1.77) |
| | D | 1,507 | 97.4% | 96.3 | +0.46 (1.65) |
| | No gate | 2,176 | 96.0% | 95.3 | −0.79 (−2.00) |
| Period lines, NBA (48) | **A** | 3,048 | 94.7% | 95.4 | n/a |
| | B | 2,867 | 94.9% | 95.6 | +0.21 (0.79) |
| | C | 5,411 | 94.2% | 94.7 | −0.37 (−0.99) |
| | D | 2,161 | 95.3% | 95.8 | +0.61 (1.59) |
| | No gate | 6,268 | 93.8% | 94.2 | −0.63 (−1.61) |

- **Loosening the cap to 7c (gate C) buys supply and costs hit rate** on the two large panels: 14% and 78% more legs at −0.5 and −0.4 pp. This is the proxy for the S940-B release, and it points the wrong way.
- **The bid floor (gate D) has the same sign on all three panels.** Pooled hit rates are +0.5, +0.5 and +0.6 pp over gate A while keeping 87%, 85% and 71% of its legs. No panel reaches t 2, so it is a lead, not a result.
- **The mid-floor gate (B) is neutral:** +0.2 pp on each panel with 6–8% fewer legs. It swaps tight legs with a 94c mid (93.1%) for wide legs with a 95c mid (94.2%).
- Every gate's kept legs are calibrated to the mid within 1.2 pp. The gates differ only in which mids they admit.

**Verdict: no gate replaces the 4c cap.** The bid floor is logged as shadow label S973-1.

**Inverse check (Sora).** If "the bid sits back at the top" were information, the tight low-bid quotes (96c over 92–93c) should be as good as other tight quotes. They are the weakest tight cell on all three panels (91.0%, 93.3%, 93.4%). The bid carries the information, in both directions.

---

## 8. Test 9: the Protected 96c+ quotes on Dec 27–29

No Protected outcome after Dec 26 may be read, so this section measures only what quotes can show.

### 8.1 Composition

79 Protected YES quotes at a 96c+ ask, taken from the last pool build at least 30 minutes before each start. 28 games (24 NBA, 4 NFL), 76 distinct player-games.

| Class | Rule | Quotes | Mean ask | Mean bid | Mean mid | Expected misses at the mid |
|---|---|---|---|---|---|---|
| BOTH | Tight, mid 95c+ | 31 | 97.8 | 94.9 | 96.4 | 1.13 |
| A_ONLY | Tight, mid under 95c | 9 | 96.0 | 92.7 | 94.3 | 0.51 |
| B_ONLY | 5–7c wide, mid 95c+ | 21 | 98.8 | 93.4 | 96.1 | 0.83 |
| NEITHER | Other wide quotes (15 at 5–7c, 3 at 8c) | 18 | 96.8 | 90.9 | 93.9 | 1.10 |
| **All** | | **79** | | | | **3.57** (1.87 at the ask) |

- Tight (gate A): 40 quotes, mean mid 95.9. Wide at 5–7c: 36 quotes, mean mid 95.1. By their own mids the wide half is 0.8 pp weaker.
- Gate B would pass 52 quotes against 40 for gate A (2.1 against 1.4 per NBA game). Sixteen of its 21 new admits are 99c asks over a 93–94c bid, the cell that hit 94.7% in section 6.4.
- All four NFL receptions quotes and five NBA quotes are A_ONLY: tight, 96c ask, 92–93c bid.
- Bid 94c+: 35 quotes (mean mid 96.6, 1.19 expected misses). Bid under 94c: 44 quotes (mean mid 94.6, 2.38 expected misses).
- By series: rebounds 44 (17 tight), assists 23 (16 tight), NFL receptions 4 (4), threes 3 (2), points 2 (1), others 3 (0).

### 8.2 The standard twin

Each Protected market has a standard twin on the same player and strike. The tracker logs the twin for 33 of the 76 quotes at 96c+ that are 7c wide or less, and for 221 of 295 at 90–95c.

| Protected quote | Quotes | Twin in tracker | Twin tight | Protected mid (same legs) | Twin mid | Protected ask | Twin ask |
|---|---|---|---|---|---|---|---|
| 96c+, tight | 40 | 20 | 20 | 95.7 | 95.1 | 97.2 | 95.7 |
| 96c+, 5–7c | 36 | 13 | 12 | 94.9 | 94.7 | 97.5 | 95.8 |
| 90–95c, tight | 244 | 182 | 182 | 90.9 | 90.5 | 92.2 | 91.2 |
| 90–95c, 5–7c | 51 | 39 | 39 | 89.3 | 89.7 | 92.0 | 90.3 |

- **The twin is tight even when the Protected quote is wide:** 51 of 52. On the same three slates the four standard NBA prop series showed 145 tight sides at 96c+ and 4 at 5–7c (97% tight). The Protected series showed 40 and 36 (51% tight). The Protected width is how those books are quoted. It is not a sign of uncertainty about the player.
- **The Protected mid equals the twin mid within 0.6 pp in every row.** This extends CLA-303 and CLA-808 to the wide quotes and to unseen slates.
- **The Protected ask is 1.0 to 1.7c above the twin ask.** Judged by the twin, a wide Protected 96c+ quote is a 94.7% leg and a tight one a 95.1% leg.

### 8.3 What the graded record can and cannot say

Graded placed Protected YES legs at a 96c+ ask through Dec 26, one row per market (CLA-948's join): **37 of 37 hit**, in 23 games on four dates (Dec 21: 9, Dec 23: 15, Dec 25: 3, Dec 26: 10). Rebounds 16, assists 15, threes 3, points 3. Every twin was tight. Twin mids ran from 91c to 97c (quartiles 93, 94.5 and 95.5; mean 94.2). The 18 legs with a twin mid under 94.5c all hit.

Probability of 37 for 37 under each price:

| If each leg's probability is | Chance of 37 for 37 |
|---|---|
| Its twin mid (mean 94.2) | 10.8% |
| Its own recorded mid (mean 96.3; 9 legs have no bid on record) | 25.0% |
| Its own ask (mean 97.0) | 32.7% |

None is rejected at the 5% level. The record leans above the twin mid, and it is four dates of legs the builder chose. It cannot carry a release.

A direct contrast is out of reach. Separating a 95.9% tight class from a 95.1% wide class at t 3 needs about 12,000 graded legs per arm. That is why the proxy panels in section 6 matter.

### 8.4 Sealed tests (registered Dec 30, graded only after Blaine lifts the holdout)

File: `CLA-973_scripts/shadow_cla973_prot96_gate_dec27_29.jsonl`, 79 rows, `y: null`. The quotes come from 28 games, so the binomial figures are approximate.

| Test | Legs | Expected misses at the mid | Reading |
|---|---|---|---|
| RT-973-1: wide 5–7c quotes | 36 | 1.78 (0.81 at the ask) | 4 or more misses: the chance is 9.8% at the mid and 0.9% at the ask. That closes S940-B. Three misses already has a 5.0% chance at the ask. Zero or one miss fits both prices; keep logging. |
| RT-973-2: all quotes | 79 | 3.57 (1.87 at the ask) | 8 or more misses (2.6% at the mid): Protected 96c+ runs under its mid. Review the 96c gate. |
| RT-973-3: bid under 94c against bid 94c+ | 44 and 35 | 2.38 and 1.19 | Direction only: the low-bid group should miss more. Feeds S973-1. |
| RT-973-4: gate B admits (B_ONLY) | 21 | 0.83 | 3 or more misses (4.4%): the 99c-over-93c cell is weaker than its mid, as in section 6.4. |

**Verdict on S940-B: keep the 4c cap on Protected 96c+ quotes.** The proxy panels say wide top-band legs are about a point worse than tight ones, the quotes' own mids say 0.8 pp, and the twin says 0.4 pp. A release would add legs at roughly 94–95% to a class the standing rule holds to 96c+.

---

## 9. What this means for each leg type

### 9.1 90%+ legs

Nothing changes in how a leg is priced: the mid for quotes with a real bid, at every price up to 99c. In the top band the realized rates are 95.3% (NBA and NHL props), 96.9% (NCAAB) and 94.7% (NBA period lines) for tight quotes at a 96–98c ask, against mids of 95.8, 96.0 and 95.4. No rule in this pass raises a kept-leg hit rate at t 3.

### 9.2 Protected star floors

- The 96c gate and the 4c cap both stay.
- Supply under the standing rules is about 1.4 tight 96c+ Protected quotes per NBA game (36 in 25 games), unchanged from CLA-940. Almost a quarter of them (9 of 40 including NFL) are 96c asks over a 92–93c bid.
- Switch-player rule: with supply this thin, a capped rung is replaced by another player, usually in another game. A wide quote on the same player is not a substitute. It is the same leg at a worse price.
- Re-quote Protected legs at submission. CLA-938 measured 88% retention over 45–90 minutes, against 96% for the standard series here.

### 9.3 NO ceilings

Wide NBA and NHL NO ceilings at a 96–98c ask hit 89.1% (92 legs) against a 97.1c ask, the worst wide cell among the leg types, though still within noise of its 92.2 mid. Tight ones are covered in CLA-940 (calibrated to the mid). The standing order against player NO ceiling traps is untouched. If one is ever considered, a wide top-band quote is the wrong one.

### 9.4 Tail-total and spread boosters

- NBA period total NO at a 96–98c ask and 5c+ width: 93.8% against a 93.3 mid and a 96.7c ask (568 legs). Period spread NO: 93.4% against 93.4 and 96.9c (1,479 legs). Honest at the mid, 3 pp short of the ask.
- Period-line supply should be planned with the trailing rate. The all-history rate was off by 40% because these books doubled their tight supply between November and December.
- Full-game NBA and NHL tail totals still have no graded bid history on disk. Nothing here changes CLA-545's shadow lead on them.

### 9.5 Dabble 16-leg slips

Dabble shows no bid or ask, so the Kalshi mid of the matching leg is the reference. Sixteen legs that each look like 96c+ on the ask:

| Legs | Realized per-leg rate | Clean 16-leg slip | Ask-implied clean slip |
|---|---|---|---|
| Tight at 96–98c | 95.3% | 46.3% | 59.4% |
| 5–7c wide at 96–98c | 94.4% | 39.8% | 63.5% |

Pricing a slip from asks overstates the clean chance by 13 points on tight legs and 24 points on wide ones. Use mids.

### 9.6 Combo multiplier efficiency

Hit rate divided by ask, per leg, raised to ten legs:

| Top-band leg | Tracker NBA + NHL | NBA period lines |
|---|---|---|
| Tight | 0.855 | 0.811 |
| 5–7c | 0.747 | 0.707 |
| 8c+ | n/a (35 legs) | 0.547 |

Ten wide top-band legs keep about 0.71–0.75 of the posted product, ten tight ones 0.81–0.86. A 99c ask adds almost nothing to the multiple. Its job is safety, and only a tight one (98%) does that job.

### 9.7 Pre-bet and post-mortem auditing

- Pre-bet: compare the pool's tight counts with `fc90` from the version 2 forecast. A shortfall of 30% or more means check the feed or the clock. The largest honest miss so far is 15% (Dec 27).
- Pre-bet: label every Protected 96c+ quote considered with its class (BOTH, A_ONLY, B_ONLY, NEITHER) and its twin mid when the twin is quoted.
- Post-mortem: grade the sealed file when the holdout lifts, and keep appending rows for later slates.

---

## 10. Implementable output

### 10.1 Feature definitions and thresholds

| Feature | Definition | Status |
|---|---|---|
| `width_c`, `quote_class`, `p_use` | As in CLA-940 section 9.1 | Unchanged |
| Selection cap | `width_c` ≤ 4 for every series, including Protected at 96c+ | **Kept** |
| `supply_rate_k(series)` | Σ tight sides with ask ≥ k over the **last five slates** of the series ÷ Σ games on those slates, k ∈ {0.80, 0.90} | **Shadow: S940-A version 2** |
| `supply_fc_k(series, slate)` | `supply_rate_k` × games on the slate | Shadow |
| `supply_fc_95` | Same at k = 0.95 | **Not for planning** (29% forward error) |
| `players_fc90` | 12.4 × NBA games (tight 90c+ sides, any of the four prop series); 6.8 × NBA games for YES floors | Shadow planning number |
| `top_cls` | For a YES quote with ask ≥ 0.96 and bid ≥ 0.30: `BOTH` if width ≤ 4 and mid ≥ 0.95; `A_ONLY` if width ≤ 4 and mid < 0.95; `B_ONLY` if width 5–7 and mid ≥ 0.95; else `NEITHER` | **Shadow label** |
| `bid94` | bid ≥ 0.94 on a quote with ask ≥ 0.96 | **Shadow: S973-1** |
| `twin_mid` | Mid of the standard twin (`…PROT-` replaced by `-` in the ticker) when its width ≤ 4 | Shadow audit field |
| Ask weight λ in the top band | p = mid + λ × (ask − mid) | **Rejected** (λ ≈ 0.1) |
| Release of 5–7c Protected quotes at 96c+ (S940-B) | | **Closed** unless the criteria in 10.4 are met |

### 10.2 Prototype (Python, not executed)

Saved as `CLA-973_scripts/cla973_top_band_and_supply_v2.py`. Written against the `jq` logic that produced sections 4, 5, 7 and 8.

```python
"""cla973: top-band labels and series-supply forecast v2 (shadow only, not executed).
No database access. No orders. No network."""
from collections import defaultdict

FLOORS = (0.80, 0.90)          # 0.95 is logged but not used for planning
WINDOW_SLATES = 5
WIDTH_CAP_C = 4
EPS = 1e-9


def width_c(ask, bid):
    return round(100 * (ask - bid))


def is_tight(ask, bid):
    return (bid is not None and bid >= 0.30 - EPS
            and 0.80 - EPS <= ask <= 0.98 + EPS
            and width_c(ask, bid) <= WIDTH_CAP_C)


def top_band_label(ask, bid):
    """Label a YES quote with ask >= 0.96. None if below the band or no real bid."""
    if bid is None or bid < 0.30 - EPS or ask < 0.96 - EPS:
        return None
    w = width_c(ask, bid)
    mid = (ask + bid) / 2
    a = w <= WIDTH_CAP_C
    b = mid >= 0.95 - EPS and w <= 7
    cls = "BOTH" if (a and b) else "A_ONLY" if a else "B_ONLY" if b else "NEITHER"
    return {"width_c": w, "mid": round(mid, 3), "gate_a_cap4": a,
            "gate_b_mid95_cap7": b, "bid94": bid >= 0.94 - EPS,
            "cls": cls, "p_shadow": round(mid, 3),
            "eligible_today": a}          # the live rule is unchanged: gate A only


def twin_ticker(prot_ticker):
    return prot_ticker.replace("PROT-", "-", 1)


def day_table(rows):
    """rows: dicts with d (slate), se (series), g (game), a (ask), b (bid).
    Returns (slate, series) -> games and tight counts per floor."""
    games = defaultdict(set)
    tight = defaultdict(lambda: {k: 0 for k in FLOORS + (0.95,)})
    for r in rows:
        key = (r["d"], r["se"])
        games[key].add(r["g"])
        if r.get("a") is not None and is_tight(r["a"], r.get("b")):
            for k in FLOORS + (0.95,):
                if r["a"] >= k - EPS:
                    tight[key][k] += 1
    return {key: {"games": len(games[key]), **tight[key]} for key in games}


def supply_forecast_v2(table, series, slate, games_today):
    """Trailing-window per-game rate from strictly earlier slates, times today's games."""
    hist = sorted((d, v) for (d, s), v in table.items() if s == series and d < slate)
    if len(hist) < 3:
        return None
    window = [v for _, v in hist[-WINDOW_SLATES:]]
    g = sum(v["games"] for v in window)
    out = {"schema": "cla973.series_supply.v2", "slate_date": slate, "series": series,
           "games": games_today, "window_slates": len(window), "window_games": g,
           "width_cap_c": WIDTH_CAP_C, "p_rule": "mid"}
    for k in FLOORS + (0.95,):
        rate = sum(v[k] for v in window) / g
        tag = str(int(round(k * 100)))
        out["rate" + tag] = round(rate, 3)
        out["fc" + tag] = round(rate * games_today, 1)
    return out


def feed_check(fc90, act90, tol=0.30):
    """True when the observed tight supply is suspiciously short of the forecast."""
    return fc90 is not None and fc90 > 0 and act90 < (1 - tol) * fc90
```

### 10.3 Shadow outputs

`shadow_cla973_series_supply_v2.jsonl`: 142 rows, one per series per slate from the fourth slate on (Dec 6–29), produced by `jq`. 21 rows are forward (Dec 27–29).

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla973.series_supply.v2` |
| `slate_date`, `series`, `sport` | string | Key |
| `games` | int | Games on the slate with a leg in the series |
| `window_slates`, `window_games` | int | Earlier slates (up to 5) and games behind the rate |
| `rate80`, `rate90`, `rate95` | float | Tight sides per game in the window |
| `fc80`, `fc90`, `fc95` | float | Rate × games |
| `act80`, `act90`, `act95` | int | Count from quotes at start − 30 min |
| `forward` | bool | True for Dec 27 and later |
| `quote_time`, `width_cap_c`, `p_rule` | | `start minus 30 min`, 4, `mid` |

`shadow_cla973_prot96_gate_dec27_29.jsonl`: 79 rows, one per Protected YES quote at a 96c+ ask.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla973.prot96_gate.v1` |
| `ticker`, `series`, `sport`, `game`, `slate` | string | Key |
| `build_ts`, `start_ts` | int | Pool build time and scheduled start (epoch seconds) |
| `ask`, `bid`, `width_c`, `mid` | number | The Protected quote |
| `gate_a_cap4`, `gate_b_mid95_cap7` | bool | Gate flags |
| `cls` | string | `BOTH`, `A_ONLY`, `B_ONLY`, `NEITHER` |
| `twin_ticker`, `twin_ask`, `twin_bid`, `twin_mid`, `twin_width_c` | | Standard twin at start − 30 min, null when not logged |
| `p_shadow` | float | The Protected mid |
| `registered` | string | `2026-12-30` |
| `y` | null | Filled after the holdout lifts |

### 10.4 Promotion criteria

| Item | What it is | Promote when | Kill when | Status after this pass |
|---|---|---|---|---|
| **S940-A v2** series-supply forecast, five-slate rate | A planning number and a feed check. Changes no leg probability and selects no leg. | Blaine approves, and on 10 or more unseen slates the four NBA prop series' error share at 90c+ is 15% or less with count carry-forward worse at date-paired t ≥ 3.0 | Forward NBA error share over 25%, or tracker coverage per game shifts by more than 20% | 3 of 10 slates. NBA error 10.2% (version 1) and 11.4% (version 2). Carry-forward worse on 3 of 3 dates. Kill not triggered. |
| **S940-B** Protected 96c+ at 5–7c width | Release from the 4c cap | Forward t ≥ 3.0 that the hit rate exceeds 95% (about 175 graded legs with no miss, or 300 with 3 misses, from 10+ dates and 25+ games), then Blaine's yes | 4 or more misses among the 36 sealed quotes (RT-973-1), or 3 misses in the first 60 graded legs | **Closed pending the sealed test.** Proxy panels put these legs at 93.6–94.7%, where the promotion test would not be expected to pass. |
| **S973-1** bid floor of 94c inside the 96c+ band | A shadow label. If promoted, a tighter gate that removes 13–29% of tight 96c+ legs. | Forward date-paired t ≥ 3.0 that bid-94c+ legs out-hit the other tight 96c+ legs, on unseen dates, on at least two panels including Protected, then Blaine's yes | The sign reverses on 10 unseen dates on either large panel | Backtest: +0.5 to +0.6 pp on three panels, t 0.30 to 1.65. Counted in the ledger as post hoc. |
| Ask weight in the top band, gate C (cap at 7c) | Rejected | Do not re-test before 20 more graded dates | n/a | Rejected |

Nothing in this report goes into live parlays, Dabble slips or live model code.

---

## 11. Red-team notes and limits (Maya)

- **Multiple testing.** About 105 outcome cells: 60 for the top band (width cells, ask weights, walk-forward arms, leg types), 27 for the gates, 13 at the 99c ask and 5 on graded Protected legs. About 160 descriptive cells for supply, persistence and the twin join. No outcome cell is promoted. Against the mid, the largest |z| is 2.85 (NCAAB tight legs with a mid of 95c+ at +1.1 pp) and the next is 2.11, both in a class that is evidence only. Large z values against the ask are the known half-width. S973-1 was noticed after seeing the gate table and is recorded as post hoc. The ledger is `CLA-973_scripts/multiple_testing_ledger.jsonl`.
- **Three slates is three slates.** The forward supply result meets the error threshold and misses the count threshold (10 slates). One slate of the three was 15% off. The carry-forward comparison has 2 degrees of freedom.
- **Two quote times.** Sections 4 and 5 use the quote 30 minutes before the start from CLA-948's extracts. Sections 6 and 7 use CLA-940's last pre-tip quote. Training rates were recomputed under the first definition so that forecast and actual match (36.0 against 36.4 sides per NBA game). The supply "actual" is still later than a morning build would see; persistence of 96% says the difference is small.
- **Proxies are not Protected legs.** Sections 6 and 7 run on standard props, NCAAB lines and NBA period lines. The Protected class has 37 graded 96c+ markets on four dates, all hits. The argument for transfer is section 8.2: the Protected mid tracks the tight twin's mid within 0.6 pp, and the twin class is calibrated. If Protected floors truly run above their mid at the top, the sealed test will show few misses and S940-B stays open by its own criteria.
- **Twin coverage is partial.** The tracker logs the twin for 33 of 76 Protected 96c+ quotes (43%). Missing twins are mostly low strikes whose standard ask is 99c or higher.
- **The period panel is one sport at the top.** NHL period lines have 56 legs at 96–98c. The period-line results are NBA results.
- **Fixed-rule tables use all dates.** They fit nothing, so there is no look-ahead, but they are not out-of-sample in the sense of a fitted model. The fitted pieces (rates, ask weight) are walk-forward.
- **Pool caveat.** The pool is the builder's filtered list. The 79 quotes are a floor on board supply, and 3 player-games appear twice.
- **Dependence.** The 79 sealed quotes sit in 28 games. Binomial tails in section 8.4 ignore same-game dependence. CLA-958 found cross-player independence in NBA, so the error should be small.
- **Period supply definition.** A series-date's game count on the period panel is the number of games with an in-band leg, so games with none are not counted. This flatters every rate forecast equally.
- **No displayed-size data.** The "5 contracts shown" part of the GB-145 definition remains untested, as in CLA-940.
- **Not covered.** Right-tail breakout legs, MLB, NCAAF and full-game NBA and NHL lines have no graded bid history in these panels and are not addressed.
- **Tooling.** `jq` only. The Python is unexecuted.

---

## 12. Files

All under `research/claude_architect/reports/CLA-973_scripts/`:

| File | What |
|---|---|
| `README.md` | Every `jq` program with check values |
| `day_supply.jsonl` | 166 rows: per series and slate (Dec 3–29), games, logged legs, tight counts at 80c+, 90c+, 95c+ and 96c+, at start − 30 min |
| `prot_fwd.jsonl` | 375 Protected YES quotes at 90c+ from the last qualifying pool build per game, Dec 27–29 (quotes only) |
| `shadow_cla973_series_supply_v2.jsonl` | 142 shadow rows, schema `cla973.series_supply.v2` |
| `shadow_cla973_prot96_gate_dec27_29.jsonl` | 79 sealed rows, schema `cla973.prot96_gate.v1`, `y: null` |
| `cla973_top_band_and_supply_v2.py` | Prototype, **not executed** |
| `multiple_testing_ledger.jsonl` | Families and cell counts for this pass |
