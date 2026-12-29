# CLA-045: NCAAF closing lines, key numbers and bowl/playoff pricing

- **Author:** Claude Architect (Worker 8), 2026-12-26 PT. Research and specification only.
- **Guardrails kept:** no database opened, no production code edited, no daemon touched, nothing committed or pushed, no secrets read, no web tool used. Files written: this report and `CLA-045_scripts/`.

## 0. Read this first

**The Odds API NCAAF parquet was not read in this session.** The files are zstd-compressed (`harvest_historical_odds.py:480`), and the headless runner refused `python3`, `node` and `bun`; no `duckdb` binary is installed. Only read-only `jq`, `grep`, `sed -n` and `ls` ran. I did not try to get round the refusal.

Every measured number below therefore comes from `data/raw/cfb/games.jsonl`: ESPN's DraftKings open and closing lines with final scores for **309 completed 2026 games, Oct 27 to Dec 24**. That is one book and one partial season.

| Asked for | Delivered |
|---|---|
| Closing-line calibration by spread size and price band | Measured on 309 DraftKings closes (§2, §3) |
| Key numbers 3, 7, 10, 14 | Measured (§4); Kalshi atom pricing quoted from CLA-029 |
| Favourite-longshot bias for big favourites as parlay legs | Measured, n = 80 legs at no-vig 0.80+ (§3) |
| Late season, bowls, playoff | Measured, but only 20 postseason games (§7) |
| Open vs close | Measured on ESPN's DraftKings open, 282 games (§6). The harvest has no NCAAF `kind=open` |
| **Book dispersion** | **Not measured.** It needs the parquet. Quoted evidence and the estimator are in §8 |
| Alt-ladder price bands (85–98c) | **Not measured.** Same reason. Pre-declared tables in §10 |
| Recommended leg filters, bowl handling | §9 |

Labels: **[M]** measured here by `jq`; **[Q]** quoted from a named repo report, not re-run; **[C]** my arithmetic on [M] or [Q] numbers; **[H]** proposal; **[P]** prior I chose; **[U]** outside knowledge, unverified.

### Findings

1. **The closing spread is unbiased and the scale is 15.8 points.** Favourite margin minus spread: mean +0.2, SD 15.8, favourites 148–159–2 against the spread (48.2%) [M]. No spread-size bucket shows a bias that survives a six-bucket correction.
2. **Big favourites hit below their price.** Moneyline favourites at no-vig 0.80 or higher won 67 of 80 (83.8%, Wilson 74–90%) against a no-vig mean of 86.5% and a quoted price of 90.0% [M][C]. At −800 or shorter: 40 of 46 (87.0%) against a quoted 92.8%. Neither gap excludes zero against the no-vig number; both lose money at the quoted price (ROI −6.8% and −7.9% in the top two bands).
3. **The classic favourite-longshot bias is not visible here.** Underdogs facing favourites of −800 or shorter returned +10.7% and +36.1% in the two longest bands, on 4 and 2 upsets. That is noise, not a longshot strategy, but it rules out treating heavy NCAAF favourites as "safer than priced".
4. **Key numbers are thinner than in the NFL.** Margins of exactly 3, 7, 10 and 14 were 9.1%, 8.1%, 3.9% and 5.2% of games [M]. When the closing spread sat within a point of a key number the favourite landed exactly on it 8 times in 185 (4.3%); spreads sitting exactly on 3, 7, 10 or 14 pushed 2 times in 61.
5. **An 80% cushion leg needs about 14 points off the closing spread.** Buying 7, 10 and 14 points hit 69.9%, 74.9% and 81.9% (both sides pooled, pushes counted as losses) [M].
6. **The spread close was not measurably better than ESPN's open; the total close was.** Spread MAE 12.25 open against 12.15 close (difference 0.10, 95% CI −0.30 to +0.49). Total MAE 12.67 against 12.01 (difference 0.66, CI 0.25 to 1.07) [M][C].
7. **Following a spread move at the close bought nothing.** The side the line moved toward covered the closing number 49.0% of the time (119 of 243) [M].
8. **Twenty postseason games cannot calibrate anything.** Favourites went 16–4 straight up and 11–9 against the spread; overs went 14–6. Every interval includes the regular-season value. Residual SD was 15.5, the same as the regular season [M].
9. **Bowl uncertainty is a freshness problem, not a variance problem.** A symmetric late line move of SD 1.4 points [Q] lifts the effective scale from 15.8 to 15.87 [C]. An unpriced quarterback absence, worth 4.4 points at the close [Q], takes an 80% leg to 71% [C]. The filters in §9 gate on quarterback status and quote age.

---

## 1. Data and method

| File | Use | Rows |
|---|---|---|
| `data/raw/cfb/games.jsonl` | Scores; DraftKings spread, moneyline, total at open and close (`odds[0]`) | 336 games, 309 completed with a spread, 305 with both moneylines, 282 with an opening spread [M] |
| `cla-029_…` §3.3–§3.6 | Multi-book line moves and data defects, computed there from the parquet | 57 events, 27 books [Q] |
| `CLA-012_…` §2.8 | Hook hit rates on the same 309 games | [Q], reproduced here [M] |
| `harvest_historical_odds.py`, `harvest.log`, `manifest.json` | What the parquet contains | [M] by `grep` |

**What the parquet holds (not read).** Phase 1 only: 64 snapshot files covering 57 listed bowl-season events [Q: CLA-029 §2.3], and close alt ladders for 22 events in the Dec 15–26 window (29,088 event-odds rows per `harvest.log`). No `kind=open`. The three-season NCAAF Phase 2 pull is planned in `SEASONS` and has not run. So even with Python, "historical" NCAAF closing data in this dataset is 22 bowl-season games.

**Conventions.** `odds[0].spread` is the home team's closing spread (negative means home favoured; checked against `details`). `sp` = absolute spread; `fm` = favourite's final margin; residual = `fm − sp`. No-vig probability is proportional: q_fav / (q_fav + q_dog). DraftKings moneyline overround averaged 4.2% (range 3.1–4.8%, n = 305); spread overround 4.7% [M].

**Limits.**

- One book, one partial season. Intervals are Wilson 95% for rates and normal-theory for means, treating games as independent.
- ESPN's "close" is not a certified closing line: it differed from a five-book T−60 consensus by 1.5 points or more in 3 of 20 bowls [Q: CLA-029 §3.6]. ESPN's "open" has no timestamp.
- A second entry, "DraftKings - Live Odds", exists on 26 games and differs from the close by 7.9 points on average [M]. It is in-play. Any script that takes `odds[-1]` or averages providers is contaminated.
- These 309 games have been examined by FBQ-743, CLA-012 and now this report. Nothing here is out of sample.
- CLA-029 kept 2026 bowl outcomes unexposed for its availability tests. I computed postseason aggregates only and did not join any outcome to an availability label.

---

## 2. Closing-line calibration by spread size [M]

| Closing spread | n | Fav won | Wilson 95% | No-vig ML | Fav ATS (W–L–P) | Cover % | Mean residual | Residual SD |
|---|---:|---:|---|---:|---|---:|---:|---:|
| 0–3 | 74 | 52.7% | 41.5–63.7 | 54.9% | 34–39–1 | 46.6 | −0.6 | 17.5 |
| 3.5–7 | 94 | 71.3% | 61.4–79.4 | 65.1% | 47–47–0 | 50.0 | +1.0 | 14.9 |
| 7.5–10 | 41 | 78.0% | 63.3–88.0 | 74.1% | 21–19–1 | 52.5 | +2.4 | 16.8 |
| 10.5–14 | 36 | 83.3% | 68.1–92.1 | 80.4% | 10–26–0 | 27.8 | −3.6 | 11.8 |
| 14.5–21 | 44 | 84.1% | 70.6–92.1 | 86.2% | 27–17–0 | 61.4 | +1.4 | 16.5 |
| 21.5+ | 20 | 95.0% | 76.4–99.1 | 92.7% (16 priced) | 9–11–0 | 45.0 | −0.5 | 15.8 |
| **All** | **309** | **72.5%** | 67.3–77.2 | 70.1% | 148–159–2 | 48.2 | +0.2 | 15.8 |

- **Straight-up results sit inside every interval.** The market's no-vig number is within the Wilson band in all six buckets.
- **The 10.5–14 bucket (10–26 against the spread) is the only outlier.** Its nominal two-sided p is about 0.012 (normal approximation with continuity correction) and about 0.07 after six buckets [C]. The next bucket up runs the other way (27–17). Pooled 10.5–21, favourites are 37–43. I read it as noise and build no rule on it.
- **Scale.** 15.8 points overall, with no trend by spread size. The repo's CFB game model uses 18.57 [Q: CLA-012 §2.8], which is 18% too wide around the market line.
- **A Normal(spread, 15.8) reproduces the moneyline for mid favourites** but not at the top: for a mean spread of 29.7 it gives 97.0% [C], where the proportional no-vig moneyline says 92.7% and 19 of 20 won. Proportional de-vig understates the heaviest favourites; §3 shows that the quoted price still overstates them.

---

## 3. Price bands and big favourites as parlay legs [M]

### 3.1 By no-vig favourite probability

| No-vig band | n | Mean no-vig | Mean quoted | Won | Wilson 95% | ROI, favourite | ROI, underdog |
|---|---:|---:|---:|---:|---|---:|---:|
| 0.50–0.60 | 78 | 55.1% | 57.5% | 55.1% | 44.1–65.7 | −3.8% | −4.0% |
| 0.60–0.70 | 77 | 64.5% | 67.3% | 68.8% | 57.8–78.1 | +2.1% | −16.6% |
| 0.70–0.80 | 70 | 74.4% | 77.5% | 81.4% | 70.8–88.8 | +4.8% | −33.4% |
| 0.80–0.90 | 62 | 84.7% | 88.3% | 82.3% | 71.0–89.8 | −6.8% | +11.9% |
| 0.90–0.95 | 17 | 92.3% | 95.8% | 88.2% | 65.7–96.7 | −7.9% | +44.1% |
| 0.95+ | 1 | 95.8% | 98.8% | 1 of 1 | — | — | — |
| All | 305 | 70.1% | 73.1% | 72.1% | 66.8–76.9 | −1.2% | −8.3% |

### 3.2 By American price

| Favourite price | n | Mean no-vig | Mean quoted | Won | Wilson 95% | ROI, favourite |
|---|---:|---:|---:|---:|---|---:|
| −110 to −198 | 116 | 57.4% | 59.9% | 56.0% | 47.0–64.7 | −6.0% |
| −200 to −399 | 91 | 70.4% | 73.4% | 78.0% | 68.5–85.3 | +6.7% |
| −400 to −799 | 52 | 81.2% | 84.6% | 84.6% | 72.5–92.0 | +0.2% |
| −800 to −1499 | 28 | 87.1% | 90.8% | 85.7% | 68.5–94.3 | −5.5% |
| −1500 and shorter | 18 | 92.5% | 95.9% | 88.9% | 67.2–96.9 | −7.4% |

### 3.3 Pooled heavy favourites [C]

| Pool | n | Won | Wilson 95% | No-vig | Quoted | Won − no-vig | Won − quoted |
|---|---:|---:|---|---:|---:|---:|---:|
| No-vig 0.80+ | 80 | 83.8% | 74.2–90.3 | 86.5% | 90.0% | −2.7 pp | −6.2 pp |
| −800 or shorter | 46 | 87.0% | 74.9–93.0 | 89.2% | 92.8% | −2.2 pp | −5.8 pp |
| Opening moneyline, no-vig 0.80+ | 68 | 83.8% | — | 86.1% | — | −2.3 pp | — |

**Reading.**

- **Against the no-vig number the shortfall is under one standard error** (−2.7 pp against a binomial SE of 3.8 pp). Calibration is not rejected.
- **Against the quoted price it is about 1.9 standard errors** (−6.2 pp against 3.4 pp). A heavy NCAAF favourite taken at the DraftKings price was a losing leg in this sample.
- **Direction matches the rest of the repo.** Kalshi asks at 0.95+ hit 94.6% against a 97.2% mean ask, n = 5,713 [Q: CLA-041 §5.2]. Near-lock legs are the most over-priced ones on every board measured so far.
- **The −200 to −399 band hit 78.0% against 70.4% no-vig.** Its interval (68.5–85.3) nearly contains 70.4, and it is the best of five bands picked after the fact. It is not an edge.
- **Brier, open against close moneyline, 278 games: 0.189 and 0.190.** No difference.

### 3.4 What this does to a parlay [C]

Four legs at a quoted 0.928 each are priced at 0.742 together.

| True per-leg probability | Four-leg hit rate | Return at the quoted price |
|---|---:|---:|
| 0.928 (price is right) | 74.2% | 0% |
| 0.892 (proportional no-vig) | 63.3% | −14.7% |
| 0.870 (realised, n = 46) | 57.3% | −22.8% |

The middle row is pure margin: about 3.6 pp per leg, compounded. The last row adds the sample's shortfall. Heavy-favourite moneylines do not make a parlay safe; they make the margin compound.

---

## 4. Key numbers [M]

### 4.1 Final-margin shares, 309 games

| \|margin\| | 1 | 2 | **3** | 4 | 6 | **7** | 8 | **10** | **14** | 17 | 21 | 24 | 28 | ≤ 7 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Games | 16 | 15 | 28 | 11 | 10 | 25 | 12 | 12 | 16 | 10 | 19 | 13 | 11 | 114 |
| Share | 5.2% | 4.9% | **9.1%** | 3.6% | 3.2% | **8.1%** | 3.9% | **3.9%** | **5.2%** | 3.2% | 6.1% | 4.2% | 3.6% | 36.9% |

- The four named numbers hold 26.2% of games. 21 (6.1%) is as heavy as 14, and 24 and 28 are as heavy as 10.
- **Who lands there.** Favourite by exactly 3: 14 games; underdog by exactly 3: 14. Favourite by exactly 7: 22; underdog by 7: 3. The 3 is symmetric and the 7 belongs to the favourite. A "+7.5" on the underdog gains little from the 7 atom; a "−6.5" on the favourite gains most of it.
- Postseason (20 games): no 3s, no 7s, two 10s, one 14. FBQ-743 saw the same absence of 7s on 21 bowls [Q]. Twenty games say nothing about bowl-specific atoms.

### 4.2 When the closing spread is near a key number

| Key k | Games with spread in k ± 1 | Favourite won by exactly k | Spread = k: games / pushes | Spread k − 0.5: favourite covered | Spread k + 0.5: favourite covered |
|---:|---:|---:|---|---|---|
| 3 | 78 | 4 (5.1%) | 23 / 1 | 12 of 23 | 12 of 22 |
| 7 | 53 | 2 (3.8%) | 18 / 0 | 6 of 13 | 7 of 14 |
| 10 | 27 | 1 (3.7%) | 9 / 1 | 7 of 11 | 2 of 7 |
| 14 | 27 | 1 (3.7%) | 11 / 0 | 3 of 9 | 5 of 7 |
| Pooled | 185 | 8 (4.3%), Wilson about 2.2–8.3% | 61 / 2 (3.3%) | | |

**Reading.**

- **A half point through a college key number is worth about 4 to 6 points of probability near the money,** not the 9 to 10 an NFL 3 is worth [U for the NFL figure]. Kalshi's ladder implies 6.3% for the 3 and 5.9% for the 7 at 25–75c rungs, against 6.7% and 6.5% realised on 1,388 games [Q: CLA-029 §3.1]. My 4–5% on 309 games is consistent with that.
- **10 and 14 are weak atoms and Kalshi over-prices them by about 1 pp** [Q: CLA-029 §3.1: 2.84% implied against 1.73%; 3.11% against 2.07%]. Paying for a hook through 10 or 14 is paying for mass that was not there.
- **Lines migrate onto key numbers by the close.** Spreads sitting on 3: 16 at the open, 22 at the close. On 7: 7 at the open, 16 at the close (282 games). 25 lines crossed 3 and 23 crossed 7 between open and close.

---

## 5. Cushion legs [M]

Hit rates by closing spread. "Fav" is the favourite taking that handicap. All rungs are half points.

| Closing spread | n | Fav ML | Fav +3.5 | Fav +7.5 | Fav −2.5 | Fav −6.5 | Dog +3.5 | Dog +7.5 | Dog +10.5 | Dog +14.5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0–3 | 74 | 52.7 | 63.5 | 74.3 | 47.3 | 39.2 | 56.8 | 66.2 | 70.3 | **78.4** |
| 3.5–7 | 94 | 71.3 | **81.9** | 86.2 | 60.6 | 45.7 | 46.8 | 60.6 | 68.1 | 74.5 |
| 7.5–10 | 41 | 78.0 | **82.9** | 87.8 | 73.2 | 70.7 | 29.3 | 43.9 | 51.2 | 58.5 |
| 10.5–14 | 36 | 83.3 | 86.1 | 91.7 | 75.0 | 66.7 | 30.6 | 41.7 | 63.9 | **77.8** |
| 14.5–21 | 44 | 84.1 | 90.9 | 95.5 | **81.8** | **77.3** | 18.2 | 29.5 | 31.8 | 36.4 |
| 21.5+ | 20 | 95.0 | 100 | 100 | 95.0 | **80.0** | 10.0 | 20.0 | 25.0 | 25.0 |
| All | 309 | 72.5 | 80.6 | 86.4 | 66.0 | 56.6 | 38.5 | 50.5 | 57.9 | 65.0 |

The favourite columns match CLA-012 §2.8 in every bucket the two tables share (CLA-012 merges 7.5–14), which checks my extraction.

**Points bought off the closing spread** (line = spread ∓ c; pushes counted as losses):

| Points bought | Favourite side | Underdog side | Pooled | Normal, σ = 15.8 [C] |
|---:|---:|---:|---:|---:|
| 7 | 71.5% (221) | 68.3% (211) | 69.9% | 67.1% |
| 10 | 77.0% (238) | 72.8% (225) | 74.9% | 73.7% |
| 14 | 82.2% (254) | 81.6% (252) | 81.9% | 81.2% |

- **The 80% rung is 13 to 14 points from the closing spread** on either side. Under Normal(σ = 15.8) it is 13.3 points [C].
- At 7 points the realised rate beats the normal by 2.8 pp, the same "cushions over-deliver against a normal" direction CLA-012 found in the NFL. At 14 points the normal is adequate.
- Both sides come from the same games, so the pooled column has about 309 independent observations, not 618. Half-width at 80% is about ±4.5 pp.
- Within a bucket the counts are 20 to 94 games. Bold cells are the ones near 80%; none is certified.

---

## 6. Open against close [M]

ESPN's DraftKings open, 282 games. Move = open minus close in home-spread points.

| Quantity | Spread | Total |
|---|---:|---:|
| Mean absolute move | 2.37 points (SD of move 3.44) | 2.55 points |
| Unchanged | 37 (13.1%) | 42 (14.9%) |
| Moved 3 or more | 98 (34.8%) | — |
| Moved 7 or more | 13 (4.6%) | — |
| Favourite flipped | 28 (9.9%) | — |
| MAE against the open | 12.25 | 12.67 |
| MAE against the close | 12.15 | 12.01 |
| Paired difference, 95% CI [C] | +0.10 [−0.30, +0.49] | **+0.66 [+0.25, +1.07]** |
| RMSE open / close | 15.75 / 15.82 | — |
| Move side beat the **opening** number | 132 of 244 (54.1%, Wilson 47.8–60.3) | 141 of 240 (58.8%, 52.5–64.9) |
| Move side beat the **closing** number | 119 of 243 (49.0%) | — |

By size of spread move:

| \|move\| | n | MAE open | MAE close | Move side beat open | Move side beat close |
|---|---:|---:|---:|---|---|
| 0.5–1 | 77 | 12.22 | 12.13 | 43 of 76 | 43 of 77 |
| 1.5–2.5 | 70 | 12.00 | 12.29 | 31 of 70 | 26 of 69 |
| 3–6.5 | 85 | 12.22 | 11.61 | 49 of 85 | 44 of 85 |
| 7+ | 13 | 14.39 | 15.27 | 9 of 13 | 6 of 12 |

**Reading.**

- **Spread: no measurable gain from open to close.** The regression of (home margin + opening spread) on the move has slope 0.42 with SE about 0.27 [C]; a fully informative move gives 1 and an empty one gives 0. This sample cannot tell them apart. Part of the reason is the input: ESPN's open is untimed and its close is uncertified (§1).
- **Total: the close is better by two thirds of a point,** and the direction of the move beat the opening number 58.8% of the time. Totals carry weather and quarterback news that the opener did not have. That is a statement about stale totals, not a strategy: the opening number is gone by the time the move is visible.
- **At the close nothing is left.** 49.0% on the spread.
- **Moves of 7 points or more are 13 games in which the open did better than the close.** I could not check whether they are bad ESPN opens or real quarterback news. Any study using this field should cap or inspect them.
- **For comparison, the bowl harvest** (five-book median, Dec 11 to last snapshot, 57 events): median move 1.0, SD 2.03, 17.5% moved 3 or more [Q: CLA-029 §3.3]. That window starts later than ESPN's open, so it sees less of the move.

---

## 7. Late season, championship week, bowls and playoff [M]

| Segment | n | Mean spread | Fav won | No-vig | Fav ATS | Mean residual | Residual SD | Over | Total residual |
|---|---:|---:|---:|---:|---|---:|---:|---|---:|
| Oct 27–Nov 14 | 138 | 8.3 | 68.1% | 69.2% | 66–71–1 | −0.3 | 17.4 | 58 of 138 (42.0%) | −0.3 |
| Nov 15–Nov 29 | 140 | 10.3 | 75.7% | 71.5% | 69–70–1 | +0.4 | 14.5 | 78 of 140 (55.7%) | +1.2 |
| Dec 4–5, title games | 10 | 8.0 | 8 of 10 | 70.2% | 2–8 | −1.8 | 10.1 | 7 of 10 | +3.7 |
| Dec 12, Army–Navy | 1 | 3.0 | 0 of 1 | 61.6% | 0–1 | −6.0 | — | 1 of 1 | +10.5 |
| **Postseason, Dec 15–24** | **20** | 7.3 | **16 of 20** | 67.2% | **11–9** | **+4.7** | **15.5** | **14 of 20** | **+5.2** |
| — neutral-site bowls | 15 | 7.4 | 12 of 15 | 68.1% | 8–7 | +4.4 | 16.8 | 10 of 15 | +5.1 |
| — home-site (4 playoff first-round, 1 bowl) | 5 | 6.9 | 4 of 5 | 64.6% | 3–2 | +5.5 | 12.0 | 4 of 5 | +5.3 |

**Reading.**

- **No late-season break.** Late November was tighter around the line (SD 14.5) than early November (17.4). The gap is nominally significant (variance ratio 1.44 [C]) and runs against the idea that late-season motivation widens outcomes. CLA-029 found no late-season calibration break on Kalshi ladders either [Q: §3.2].
- **Postseason intervals** [C]:

| Quantity | Estimate | 95% interval | Regular-season value |
|---|---:|---|---:|
| Favourite straight up | 80.0% | 58.4–91.9 | 72.0% |
| Favourite against the spread | 55.0% | 36–73 | 47.7% |
| Mean residual, favourite | +4.7 | −2.6 to +12.0 | −0.1 |
| Residual SD | 15.5 | 11.8 to 22.6 | 15.8 |
| Over rate | 70.0% | 49.5–84.1 | 49.8% |
| Mean total residual | +5.2 | −1.2 to +11.6 | +0.6 |

"Regular-season value" is the other 289 games, derived by subtraction from the rounded table values [C].

- **Every interval contains the regular-season value.** Favourites and overs both ran hot, in the opposite direction to the usual "opt-outs hurt the favourite, bowls go under" story [U]. I would not bet either direction on 20 games.
- **Bowl-only data leave an "80% leg" anywhere from 72% to 87%** [C: cushion 13.3 points at σ = 22.6 and σ = 11.8]. Pooled with the regular season (σ interval about 14.6 to 17.1) the same leg is 78.2% to 81.9%. That spread is the bowl-season uncertainty, stated as a number.
- **Playoff games:** four first-round home-site games, favourites 3–1 straight up and 2–2 against the spread. No inference.

### 7.1 What moves bowl outcomes, from CLA-029 [Q]

| Fact | Value |
|---|---|
| Line move against a team whose top quarterback sat | 4.4 points (CI 2.9–6.3), n = 20 |
| Share of that priced in the last 24 hours | 1.3 points (CI 0.04–2.6) |
| Games moving 3+ points in the final 6 hours | 3 of 17 |
| SD of the move still to come at T−24h and at T−6h | 1.44 points |
| Top-QB absence rate, bowl against ordinary week | 16.7% against 13.0% |
| Skill starters missing per team, bowl against ordinary week | 0.95 against 0.56 |

What those do to an 80% leg (cushion 13.3 points, σ = 15.8) [C]:

| Scenario | Leg probability |
|---|---:|
| Nothing changes | 80.0% |
| Symmetric extra noise, SD 1.44 (σ becomes 15.87) | 79.9% |
| Line moves 3 points against the leg after placement | 74.3% |
| Unpriced top-QB absence against the leg (4.4 points) | 71.3% |

Extra variance costs a tenth of a point. Being on the wrong side of news costs six to nine. The handling in §9 follows from that.

---

## 8. Book dispersion: not measured

Dispersion needs several books per game, which exist only in the parquet. What is known:

| Source | Fact |
|---|---|
| CLA-029 §2.3 [Q] | 27 books in NCAAF snapshots, Pinnacle included; 9 US books in close alt ladders, no Pinnacle |
| CLA-029 §3.6 [Q] | BetOnline and LowVig held BYU −7.5 for a full day while six books sat between +1.5 and −1.5 |
| CLA-029 §3.6 [Q] | Home/away labels swap between snapshots in 2 of 57 events; `commence_time` is rewritten in 18 of 57; in-play rows sit inside later snapshots |
| This report §1 [M] | ESPN carries one pregame book. Its second entry is live odds |

**Estimator [H]**, per event at the last snapshot at least 60 minutes before the row's own kickoff, teams keyed by name:

- `disp_spread_sd`, `disp_spread_range`: SD and range of the named team's spread over books whose `book_last_update` is within 10 minutes of the snapshot.
- `disp_ml_sd`: SD of the proportional no-vig moneyline probability over the same books.
- `stale_share`: share of books more than 1 point from the fresh median **and** unchanged since the prior snapshot.
- `sharp_gap`: median of Pinnacle and Circa minus median of DraftKings, FanDuel, BetMGM.

The BetOnline/LowVig case shows why `stale_share` has to be separated from disagreement. A leg priced off a frozen book looks like an edge and is a void or a loss.

---

## 9. Recommended NCAAF leg filters [H]

None of these is a promotion claim. Each is the most defensible default given §2–§7, with the evidence beside it.

### 9.1 All NCAAF game-line legs

| # | Filter | Evidence |
|---|---|---|
| F1 | Price every leg from a market-anchored margin distribution: Normal(closing spread, **15.8**) plus atoms, never the ridge game model and never σ = 18.57 | §2; CLA-012 §2.8 |
| F2 | Leg probability is the **no-vig** number. Never the quoted price. Hold is 4.2% on moneylines and 4.7% on spreads | §1, §3 |
| F3 | **Heavy-favourite moneylines: cap the claimed probability at 0.90 and subtract 2.5 pp from no-vig for any favourite at no-vig 0.80+** [P]. Reject the leg unless the price paid is below the reduced number after fees | §3.3: 83.8% realised against 86.5% no-vig and 90.0% quoted |
| F4 | No moneyline leg at −1500 or shorter. Price gives 4c of headroom; 2 of 18 lost | §3.2 |
| F5 | At most two heavy-favourite moneyline legs per ticket. Margin compounds at about 3.6 pp per leg | §3.4 |
| F6 | For an ~80% spread leg, require at least **13.5 points** between the leg's line and the current consensus spread, either side | §5 |
| F7 | Key numbers are a tie-break between two otherwise equal rungs. Pay at most 5c for a hook through 3 or 7 and at most 2c through 10 or 14 | §4.2; CLA-029 §3.1 |
| F8 | Prefer favourite −6.5 over underdog +7.5 when choosing which side of a 7 to use; the 7 landed on the favourite 22 times and on the underdog 3 | §4.1. One season; tie-break only |
| F9 | No leg from a quote older than 60 minutes inside T−6h. Totals legs need the current total: the close beat the open by 0.66 points of MAE | §6 |
| F10 | Do not chase a spread move at the close | §6: 49.0% |
| F11 | Take `odds[0]` only from ESPN records; drop any provider named "Live Odds" | §1 |
| F12 | Once dispersion is measured: skip a game when the fresh-quote spread range is 2 points or more, and never price from a book with `stale_share` flagged | §8. Thresholds are placeholders |

### 9.2 Bowl and playoff games

State of evidence: 20 games this season, 21 in FBQ-743, no multi-season sample on the box. The rules below assume the regular-season calibration holds and protect against the one mechanism with measured size, late availability news.

| # | Rule | Reason |
|---|---|---|
| B1 | **Quarterback gate.** No side or total leg on a bowl until both teams' top quarterback is confirmed, from a timestamped source, as playing or out | An unpriced absence takes 80% to 71% (§7.1) |
| B2 | **Timing gate.** Place bowl legs inside T−6h, re-priced at placement. Earlier only if B1 is satisfied and the leg clears B3 by 3 more points | 1.3 of the 4.4 QB points arrive in the last day; 3 of 17 games moved 3+ points on game day |
| B3 | **Wider scale for sizing.** Price with σ = 15.8 but require the 80% cushion at **σ = 17.5**, which is 14.7 points instead of 13.3 [P] | Bowl SD interval is 11.8 to 22.6; 17.5 is the pooled upper bound plus a margin |
| B4 | **Claimed probability cap 0.88** on any bowl leg | Bowl-only data put an "80% leg" between 72% and 87% |
| B5 | **One leg per bowl game, two bowl legs per ticket** | Shared model risk across bowls; not an outcome-correlation claim |
| B6 | **No directional bowl prior.** Do not fade favourites for opt-outs and do not lean under | 16–4 straight up, 14–6 over this year, both inside noise (§7) |
| B7 | **Playoff games are priced as regular-season games** (F1–F12, B1 still applies). No motivation discount and no bowl cap | Four games; no evidence of a difference and no opt-out mechanism [U] |
| B8 | **Log closing-line value on every bowl leg.** Promotion of any bowl rule is judged on line movement after placement, not on results | Outcome SD 15.6 needs about 400 team-games to see 1.9 points; line-move SD 1.4 needs about 100 [Q: CLA-029 §4] |

---

## 10. Pre-declared tables for the parquet

Script: `CLA-045_scripts/q01_cla045_parquet_tables.py`. In-memory DuckDB over parquet, opens no database file, writes CSVs beside itself. **Untested: it has never run.** It implements tables I, X and L. Tables C and R need an Odds API to ESPN team-name map and are specified only.

| Table | Content | Sample | In script |
|---|---|---|---|
| I | Inventory: events, books, markets, rows; share of rows captured after kickoff | 57 events | yes |
| X | Dispersion at T−60: spread SD and range, no-vig moneyline SD, books quoting, per event | 57 | yes (no freshness or stale split yet) |
| L | Alt-spread and alt-total rungs by no-vig band below 0.70, 0.70–0.80, 0.80–0.90, 0.90–0.98, 0.98+: count, share one-sided, overround | 22 | yes |
| C | Consensus close against ESPN close: distribution of the gap | 22 | no |
| R | Rung calibration against final scores from `games.jsonl`, one rung per game, side and band | 22; ±20 pp, descriptive only | no |

**Primary endpoint when three seasons exist:** hit rate minus proportional no-vig consensus on favourite-side moneylines at 0.80+, by season. This sample had 80 such games in 305, so a full season should hold roughly 225 to 300 [C]. That gives a half-width of about ±4.5 pp per season and ±2.6 pp pooled over three, enough to confirm or kill filter F3 only if the true gap is near the 2.7 pp seen here or larger.

---

## 11. Actions for the owner

| # | Action | Why | Cost |
|---|---|---|---|
| 1 | Give the parallel runner a Bash allow-list (`run_claude_parallel.py`; CLA-016 T01) and re-queue §10 | Third brief on this dataset to ship without a parquet query | none |
| 2 | Extend the NCAAF harvest window past Dec 26 before the remaining bowls and the playoff | 35 of 57 bowl events were unplayed at the last snapshot [Q: CLA-029 §3.6] | small |
| 3 | Run NCAAF Phase 2 (2024–2026) with Pinnacle and Circa named on event odds | Without it there is no multi-season NCAAF sample for §10 or for F3 | about 216K credits [Q: CLA-008] |
| 4 | Restore the 2023–25 ESPN CFB archive to the box | Same test from a second source at no API cost | Freebuff task |
| 5 | Start a timestamped quarterback-status log for bowl teams | B1 cannot be enforced without it | CLA-029 ticket |

---

## 12. Known weaknesses

- **The brief's named dataset was not opened.** Every [M] number is DraftKings via ESPN, one season from Oct 27, already examined by earlier studies.
- **No multiplicity control.** Roughly sixty cells are tabulated. Individual cells near 80% in §5 will not all hold.
- **ESPN open and close are uncertified** in time. §6 may understate what a true close adds.
- **The 2.5 pp haircut in F3 and σ = 17.5 in B3 are priors,** sized from one season's point estimate and an interval bound. They are not fitted.
- **Intervals treat games as independent.** Same-date games share weather and news.
- **Standard errors in §6 and §7 are hand arithmetic** from `jq` means and SDs. `CLA-045_scripts/README.md` holds the pipelines to recompute them.
- **The script in §10 is untested.** Likely first-run faults: team-name matching between the Odds API and ESPN abbreviations, and the home/away swaps noted in §8.
