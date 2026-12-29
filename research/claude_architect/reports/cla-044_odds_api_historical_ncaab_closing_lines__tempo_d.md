# CLA-044: NCAAB closing lines — favourite calibration, tempo-driven totals and safe-leg filters

- **Author:** Claude Architect (Worker 4), 2026-12-26 PT. Research and spec only. No production code, database, daemon or order was touched.
- **Scope:** calibration of NCAAB moneylines, spreads and totals by price band, with attention to 85–98c favourites used as parlay legs; totals against tempo; KenPom join; segment mispricing; variance against the NBA; safe-leg filters and features.

## 0. Read this first

**The Odds API parquet prices were not read.** `python3`, `duckdb`, `node`, `gunzip` and `jq -f` were all refused by the headless runner, and the parquet data pages are zstd-compressed. I did not try other interpreters. Only the parquet **footers** were read with `strings`, which gives each event's teams, tip time and snapshot time but no price.

**The study was run instead on a different on-disk source that `jq` can read:** the 2,757 ESPN game summaries in `data/cbb/summaries/`. Each holds the DraftKings opening and closing moneyline, spread and total, the final score and the box score. Every measured number below comes from that table.

| Asked for | Delivered |
|---|---|
| Calibration of moneylines and spreads by price band, heavy favourites 85–98c | **Measured** on 2,233 lined D1 games (2,065 with a moneyline), 2026-11-01 to 2026-12-23, DraftKings close via ESPN (§3, §4) |
| Totals relative to tempo | **Measured** with a leak-free as-of tempo built from box scores, 1,422 games (§5) |
| KenPom join by team name and as-of date | Name join **done**: 365/365 teams with 29 aliases (§2.4). As-of use is **not possible**: one snapshot, dated after every game. The look-ahead it would create is measured in §5.5 |
| Mid-major favourites, conference games, season phase, rest and travel | **Measured** (§6). Conference play has only 166 games so far |
| Variance against the NBA | NCAAB **measured** here; NBA taken from CLA-021 §5.1 (§8) |
| Safe-leg filters and features | **Specified** from the measured tables (§9). In-sample; needs the forward test in §10 |
| Odds API consensus, Pinnacle close, alt ladders at 85–98c, book dispersion | **Not done.** Event list and name join audited from footers (§2.3). Tests are specified in §10 |

Labels: **[M]** measured in this run with `jq` on the extracted table; **[V]** read from a file or prior report; **[C]** hand arithmetic on [M] or [V] inputs; **[H]** hypothesis or design; **[U]** from memory, unverified.

**Verdict.** NCAAB favourites priced at 85c and above are honestly priced at the DraftKings close once the vig is removed with the power method: 94.7% hit against 94.6% fair (n = 753). There is no edge in them and no hidden trap. The trap sits just below: favourites at 80–90c hit 80.1% against 84.9% fair. Totals carry no tempo bias. The usable output is a de-vig correction, a veto list and a haircut table for parlay construction, not a trade.

**Limits that apply to every number:** one season to date, one book, 53 slate days, and a "close" that ESPN reports retrospectively. About 150 cells were examined, so roughly seven would show |z| > 2 by chance. §1 says which findings clear that bar.

---

## 1. Bottom line

1. **Proportional de-vig understates heavy favourites by 2–3 pp.** Favourites at 90%+ (proportional) won 97.9% against 94.9% implied: +3.0 pp, z = 3.1, n = 518 [M]. The power method gives 94.6% against 94.7% realised at 85%+ (n = 753) [M]. Any builder that de-vigs NCAAB moneylines proportionally is throwing away true probability on its safest legs. This is the favourite–longshot bias in how the book loads its margin, and it clears the multiplicity bar.
2. **At DraftKings the favourite side of a heavy moneyline is close to fair before de-vig.** Paying the raw price on every favourite at 85c or more returned 94.6% hits for a 94.8c average price: −0.2 pp, n = 791 [M][C]. Nearly all of the 2.6–3.8% overround sits on the underdog.
3. **The 80–90c band is the weak one.** Power-de-vigged favourites at 80–85% won 74.8% (n = 143, z = −2.3) and at 85–90% won 85.2% against 87.6% (n = 149). Combined: 80.1% against 84.9%, −4.8 pp, z = −2.3 [M][C]. Above 94% the sign flips: 97–98% favourites went 61–0.
4. **Favourites below 85% under-delivered all season, and the whole shortfall is November.** They won 61.3% against 65.2% fair (n = 1,312, z = −3.0). In November 59.4% against 64.9% and 43.5% against the spread (n = 743); in December 63.8% against 65.6% and 50.6% (n = 569) [M]. This is the strongest anomaly in the data. It is one November at one book, so it is a hypothesis for the three prior seasons (§10), not a rule.
5. **Spread 18 or more means the favourite wins.** 567 of 570 (99.5%, Wilson 98.5–99.8%) [M][C]. DraftKings posted no moneyline for 168 games, 167 of them at spreads of 27.5 or more; all 168 favourites won, the closest by 4 [M].
6. **The market total fully prices tempo.** Closing total against as-of expected possessions: r = 0.83. Total residual against the same: slope −0.04 ± 0.16 points per possession, r = −0.006 (n = 1,422) [M]. Over rates by tempo tercile: 50.2%, 49.6%, 52.5%.
7. **Total dispersion does not rise with tempo or with the total. Margin dispersion may.** Total residual SD by tempo tercile: 16.82, 16.67, 16.74. Margin residual SD: 11.47, 11.54, 12.25 [M]. The log-scale slope on the closing total is −0.01 ± 0.25 for totals and +0.45 ± 0.25 for margins [C]. CLA-025 gave 85% to the total rising and 60% to the margin; this sample points the other way round.
8. **A single KenPom snapshot produces a large fake edge.** Using the 2026-12-26 snapshot on earlier games, "KenPom total minus close" correlates 0.49 with the total residual and "KenPom margin minus close" 0.40 with the spread residual [M]. Both are look-ahead. The as-of tempo shows nothing.
9. **Mid-major favourites are not mispriced; a good opponent is the risk.** Heavy favourites from mid-major conferences: 92.9% against 94.3% fair (n = 212, z = −0.9). Heavy favourites facing a mid- or high-major opponent: 89.8% against 93.5% (n = 59, 6 losses) [M]. Power-conference home favourites over low-majors at 90%+: 319 of 322 (99.1%) against 97.5% fair.
10. **Rest and travel: nothing.** No rest or time-zone cell moves the spread residual beyond noise. Two small total effects after short rest are listed as leads only (§6.4).
11. **The close absorbs the open-to-close move completely.** A one-point move predicts 0.93 ± 0.08 points of margin against the open and 0.07 ± 0.08 against the close [M]. Moves are large: SD 3.0 points on the spread and 2.9 on the total, 35% of spreads move 2 or more. A price taken early is a different price.
12. **College is not more random than the NBA at a given price; it has more favourites.** Margin residual SD 11.74 against the NBA's 13.71, with near-normal tails (excess kurtosis 0.05 against 0.42). 41% of lined NCAAB games have an 85%+ favourite against roughly 8% in the NBA. Same-day outcomes look independent (§8).

---

## 2. Data

### 2.1 Analysis table [M]

Source: `data/cbb/summaries/*.json` (ESPN game summary, one file per game), extracted with `CLA-044_scripts/q01_extract_game.jq` and enriched with `q02_enrich.jq`.

| Item | Value |
|---|---|
| Final games | 2,757, 2026-11-01 to 2026-12-23 ET, 53 slate days |
| D1 against D1 | 2,234; the other 523 involve a non-D1 team and carry no line |
| With a DraftKings spread and total | 2,233 (matches `closing_coverage.json`: 2,233 for season 2027 [V]) |
| With a moneyline | 2,065. The 168 without are all spreads of 27.5+ (one at 16.5) |
| With opening lines | 2,233 spread and total, 2,065 moneyline |
| Neutral site / conference game | 364 / 166 |
| Box score present | 2,754 |
| Spread convention | `spread` is the home line; verified against moneylines on sampled rows |
| Pushes | None. Every DraftKings line in the file is on a half point |

What the "close" is: ESPN's `pickcenter` block, provider DraftKings, `close` fields. `data/cbb/README.md` warns these are "retrospective provider evidence, not contemporaneous quotes" [V]. Two checks support treating it as a close: the residual SD is lower against it than against the open (11.74 against 12.06 for margins), and the open-to-close move has no predictive power left against it (§7). Both levels agree with FBQ-531's fits on the same provider (margin SD 11.63, total SD 16.95) [V]. Whether it matches the Odds API five-minute close is ticket C44-02.

### 2.2 Method

- **Raw implied price** q from American odds a: |a|/(|a|+100) if a < 0, else 100/(a+100). Overround v = q_fav + q_dog − 1.
- **De-vig maps**, computed side by side: proportional q_f/(q_f+q_d); additive q_f − v/2; power q_f^k with k solving q_f^k + q_d^k = 1.
- **Favourite** is the side with the higher raw moneyline price; by spread sign where no moneyline exists.
- **Residuals:** margin residual = favourite margin − closing spread; total residual = points − closing total.
- **Intervals:** Wilson 95% for rates. z for a calibration gap is (hit − mean p)/√(mean p(1−p)/n). Games are treated as independent; §8 checks that.
- **Conference tier** (no look-ahead): P = ACC, Big Ten, SEC, Big 12, Big East. M = Atlantic 10, American, Mountain West, WCC, Missouri Valley, Pac-12. L = every other D1 conference.
- **As-of tempo:** game pace = mean of both teams' `FGA − OREB + TO + 0.475·FTA`, scaled to 40 minutes. A team's tempo before a game is the mean pace of its earlier D1 games shrunk to the running league mean with weight 6 games (CLA-025 §4.2). Only games on an earlier ET date are used. Expected pace `n_hat = t_home · t_away / league`. Tempo tests use games where both teams have 4+ earlier D1 games (n = 1,422).
- **Rest** is ET days since the team's previous final game of any kind. **Travel** is a coarse time-zone index by venue state against the team's usual home state.

### 2.3 Odds API Phase 1, read from parquet footers [M]

| Item | Value |
|---|---|
| Close event files | 373, tips 2026-12-15 to 2026-12-24 UTC |
| Close snapshot lead | 368 files at 4.4 minutes before scheduled tip; one each at 2, 3 and 9 minutes |
| **Snapshots at or after scheduled tip** | **2**: Oregon home game 2026-12-17 03:30Z (snapshot +5.6 min) and South Dakota home game 2026-12-19 17:00Z (+0.6 min). Drop both under CLA-008 rule S7–S9 |
| Markets present (footer min/max, one file inspected) | `alternate_spreads` and `alternate_totals` only; books span `betmgm` to `williamhill_us` alphabetically |
| Featured snapshot files | 165 |

Event match to ESPN games, by rule:

| Rule | Events |
|---|---:|
| Both names equal after lower-casing, stripping punctuation and `St` → `State` | 298 |
| One name equal and tip time equal to the minute | 59 |
| Both names equal with home and away swapped (neutral sites) | 13 |
| Swapped, one name equal, tip time equal | 2 |
| Unmatched by rule (Grambling St at Appalachian St: both aliased and swapped) | 1 |
| **Total matched** | **372 of 373 (99.7%)** |

Name matching alone gets 80%, even after normalisation. The 36 Odds API aliases seen in this window are in Appendix A. With them the join is 373 of 373, so CLA-008's 95% gate is met for this window. Neutral-site games need a side-agnostic key.

### 2.4 KenPom join [M]

Source: `data/_guardian_paid_feeds/kenpom/2026-12-26/summary27.csv`, captured 2026-12-26T17:25:38Z [V].

- ESPN `team.location` against KenPom `TeamName` after the same normalisation: 336 of 365. The remaining 29 pair off one-to-one (Appendix A). With the alias table: **365 of 365**.
- **As-of join: impossible today.** There is one snapshot and it post-dates every game in the table. It is usable from the first tip after 17:25Z on Dec 26. Until a daily archive exists (C44-06), KenPom fields can serve only as a cross-check and as a demonstration of the leak (§5.5).
- Cross-check, flagged as look-ahead: the closing spread against a KenPom margin `(AdjEM_h − AdjEM_a)·N/100 + 3.2·home` has r = 0.952, slope 1.07, mean absolute gap 3.1 points. The closing total against a KenPom total has r = 0.849; the close is 1.5 points higher on average with SD 5.9. As-of `n_hat` against KenPom expected possessions: r = 0.88 (n = 1,418).

---

## 3. Moneyline calibration [M]

### 3.1 By fair-probability band (power de-vig)

D1 games with a moneyline, n = 2,065.

| Fair p (power) | n | Losses | Hit | Wilson 95% | Mean fair p | Gap (pp) | z | Mean prop. p | Mean raw price | Hit − raw (pp) |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 50–60 | 484 | 247 | 49.0% | 44.5–53.4 | 54.7% | −5.7 | −2.5 | 54.4% | 56.8% | −7.8 |
| 60–70 | 384 | 149 | 61.2% | 56.2–65.9 | 64.8% | −3.6 | −1.5 | 63.9% | 66.6% | −5.4 |
| 70–80 | 301 | 76 | 74.8% | 69.6–79.3 | 74.7% | +0.1 | 0.0 | 73.2% | 76.3% | −1.5 |
| 80–85 | 143 | 36 | 74.8% | 67.1–81.2 | 82.2% | −7.4 | −2.3 | 80.3% | 83.6% | −8.7 |
| **85–90** | 149 | 22 | 85.2% | 78.7–90.0 | 87.6% | −2.4 | −0.9 | 85.3% | 88.8% | −3.5 |
| **90–94** | 154 | 13 | 91.6% | 86.1–95.0 | 92.2% | −0.7 | −0.3 | 89.7% | 93.1% | −1.6 |
| **94–97** | 136 | 4 | 97.1% | 92.7–98.9 | 95.9% | +1.2 | +0.7 | 93.3% | 96.5% | +0.5 |
| **97–98** | 61 | 0 | 100% | 94.1–100 | 97.5% | +2.5 | +1.3 | 95.1% | 97.9% | +2.1 |
| 98+ | 253 | 1 | 99.6% | 97.8–99.9 | 98.9% | +0.7 | +1.1 | 96.8% | 99.1% | +0.5 |
| **85–98** | **500** | **39** | **92.2%** | **89.5–94.2** | **92.5%** | **−0.3** | **−0.2** | | | |
| 85+ | 753 | 40 | 94.7% | 92.8–96.1 | 94.6% | +0.1 | +0.1 | | | |

Reading:

- **Across 85–98c the close is calibrated to within its own noise.** The interval is ±2.3 pp, so a 1 pp error cannot be seen in this sample.
- **Inside the band there is a slope.** 85–90 runs short and 94–98 runs long. The gap rises band by band from −7.4 at 80–85 to +2.5 at 97–98. A leg's safety improves faster than its price as the favourite gets heavier.
- **The single 98+ loss** was Oklahoma, −28.5 and −100000, losing at home to East Texas A&M on Nov 2.

### 3.2 Which de-vig to use

Same games, banded by proportional probability:

| Proportional p | n | Hit | Proportional | Power | Additive | Raw price | Hit − prop. (pp), z | Hit − power (pp), z |
|---|---:|---:|---:|---:|---:|---:|---|---|
| 85–90 | 173 | 87.3% | 87.5% | 89.9% | 89.0% | 91.0% | −0.2, −0.1 | −2.7, −1.2 |
| 90–94 | 173 | 94.8% | 92.2% | 94.8% | 93.7% | 95.5% | +2.6, +1.3 | 0.0, 0.0 |
| 94–97 | 219 | 99.5% | 95.5% | 97.9% | 96.8% | 98.3% | +4.0, +2.9 | +1.7, +1.7 |
| 97+ | 126 | 99.2% | 97.6% | 99.4% | 98.6% | 99.6% | +1.6, +1.2 | −0.2, −0.3 |
| 85+ | 691 | 95.2% | 93.1% | 95.4% | 94.4% | 96.0% | **+2.2, +2.3** | −0.2, −0.2 |
| 90+ | 518 | 97.9% | 94.9% | 97.2% | 96.2% | 97.7% | **+3.0, +3.1** | +0.7, +0.9 |
| All games | 2,065 | 73.5% | 74.5% | 75.9% | 75.4% | 77.3% | −1.0, −1.2 | −2.5, −2.9 |

- **Use the power map at 85% and above.** It removes the 2–3 pp understatement that the proportional map leaves.
- **Neither map is right everywhere.** Over all games the power map overstates favourites by 2.5 pp, because of the sub-85% shortfall in §3.4. Log loss by blend weight on the power map: 0.47741 (all proportional), 0.47585 (half), 0.47537 (three quarters), 0.47540 (all power). The difference is 0.002 nats per game.
- **Overround shrinks as the favourite grows:** 4.4% below 70%, 4.2% at 70–85%, 3.8% at 85–94%, 2.6% at 94%+.

### 3.3 What a buyer pays

Banded by the raw favourite price, which is the number a parlay leg is bought at:

| Raw price | n | Losses | Hit | Mean price | Hit − price (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| 50–60 | 406 | 215 | 47.0% | 55.9% | −8.9 | −3.6 |
| 60–70 | 405 | 163 | 59.8% | 65.0% | −5.2 | −2.2 |
| 70–80 | 327 | 88 | 73.1% | 75.0% | −1.9 | −0.8 |
| 80–85 | 136 | 39 | 71.3% | 82.3% | −11.0 | −3.3 |
| 85–90 | 145 | 20 | 86.2% | 87.5% | −1.3 | −0.5 |
| 90–94 | 141 | 13 | 90.8% | 91.8% | −1.0 | −0.4 |
| 94–97 | 148 | 8 | 94.6% | 95.5% | −0.9 | −0.5 |
| 97–98 | 69 | 1 | 98.6% | 97.5% | +1.0 | +0.5 |
| 98+ | 288 | 1 | 99.7% | 99.0% | +0.6 | +1.1 |
| **85–98** | **503** | **42** | **91.7%** | **92.4%** | **−0.8** | **−0.7** |

A sportsbook favourite at 85–98c costs about 0.8 pp per leg, against 5–11 pp per leg below 85c in this sample. On Kalshi the taker fee is `0.07·P·(1−P)`: 0.9c at 85c, 0.6c at 90c, 0.3c at 95c [V, CLA-025 §3.5]. A Kalshi ask equal to the power-de-vigged book close is therefore a small negative-EV leg, never a positive one. The forward tracker agrees: NCAAB moneyline YES legs hit 80.2% against a mean ask of 80.5% (n = 440, hit − ask −0.3 pp [−3.7, +3.0]), while our model claimed 85.2% for the same legs (hit − model −5.0 pp [−8.6, −1.7]) [V, `research/forward_tracker/report_2026-12-26.md:59`]. The market was right and the model was 5 pp too confident.

### 3.4 The sub-85% shortfall

| Cut | n | Won | Mean fair p (power) | Gap (pp) | Covered spread |
|---|---:|---:|---:|---:|---:|
| All favourites below 85% | 1,312 | 61.3% | 65.2% | −3.9 (z = −3.0) | 46.6% |
| November | 743 | 59.4% | 64.9% | −5.5 (z = −3.1) | 43.5% |
| December | 569 | 63.8% | 65.6% | −1.8 (z = −0.9) | 50.6% |
| Home / away / neutral favourite | 670 / 317 / 325 | 63.0 / 59.0 / 60.0% | 67.5 / 61.6 / 64.1% | −4.5 / −2.6 / −4.1 | 46.3 / 48.6 / 45.2% |
| Favourite tier L / M / P | 746 / 319 / 247 | 61.1 / 63.6 / 58.7% | 64.2 / 66.6 / 66.3% | −3.1 / −3.0 / −7.6 | 45.6 / 48.9 / 46.6% |
| Price steamed 2 pp+ / flat / drifted 2 pp+ | 403 / 596 / 313 | 63.8 / 60.2 / 60.1% | 66.1 / 65.7 / 63.0% | −2.3 / −5.5 / −2.9 | 46.7 / 46.6 / 46.3% |
| Favourite flipped between open and close | 76 | 46.1% | 53.8% | −7.7 | 43.4% |

- It appears at every site, in every tier and for every direction of line move. It is confined to November.
- It is not a home-court effect: home teams covered 48.3% overall and 48.5% at non-neutral sites.
- Backing every November underdog at −110 would have returned +3.4% with a standard error near 2.6% [C]. That is not distinguishable from zero.
- Three explanations fit and this sample cannot separate them: the market leans on preseason priors in the first month; one noisy November; or ESPN's "close" is stale in a way that favours late underdog money. The first is testable on three earlier Novembers in `closing_lines.parquet`. The third is testable on the Odds API close (C44-02, C44-03).

### 3.5 Losses by favourites of 12 points or more

30 of 840 (3.6%) [M]. 27 were home favourites, 2 away, 1 neutral. 15 fell between Nov 2 and Nov 20. 3 went to overtime. Among favourites at 85%+ that reached overtime the record was 8–3; reaching overtime is itself the failure.

---

## 4. Spreads [M]

### 4.1 Favourite results by closing spread

2,233 lined D1 games.

| Spread | n | Mean | Won | Wilson 95% | Normal, σ = 11.5 | Covered | Residual mean | Residual SD | OT games |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| 0.5–2.5 | 443 | 1.8 | 48.1% | 43.5–52.7 | 56.2% | 44.7% | −1.23 | 11.23 | 42 |
| 3–5.5 | 429 | 4.4 | 60.6% | 55.9–65.1 | 64.8% | 46.6% | −1.13 | 11.21 | 28 |
| 6–8.5 | 302 | 7.4 | 75.5% | 70.3–80.0 | 73.8% | 49.3% | −0.11 | 11.51 | 29 |
| 9–11.5 | 219 | 10.4 | 79.5% | 73.6–84.3 | 81.7% | 45.2% | −1.27 | 11.86 | 7 |
| 12–14.5 | 155 | 13.4 | 88.4% | 82.4–92.5 | 87.8% | 49.0% | +0.83 | 12.04 | 4 |
| 15–17.5 | 115 | 16.5 | 92.2% | 85.8–95.8 | 92.4% | 40.9% | −0.36 | 12.68 | 4 |
| 18–21.5 | 130 | 19.8 | 98.5% | 94.6–99.6 | 95.6% | 50.8% | +2.14 | 11.91 | 2 |
| 22–26.5 | 160 | 24.3 | 100% | 97.7–100 | 98.2% | 49.4% | +0.86 | 12.30 | 1 |
| 27+ | 280 | 33.2 | 99.6% | 98.0–99.9 | 99.7% | 51.8% | +0.06 | 12.34 | 1 |
| **All** | **2,233** | **12.1** | **75.5%** | 73.6–77.2 | | **47.4%** | **−0.37** | **11.74** | **118** |

- **Favourites covered 47.4% (z = −2.4).** The shortfall is in spreads under 12: 46.4%, residual mean −0.96, t = −3.2. At 12 and above: 49.2%, +0.62.
- **By phase:** Nov 1–15 45.8%, Nov 16–30 45.9%, Dec 1–12 49.3%, Dec 13–23 50.0%. November alone: 597 of 1,302, z = −3.0 [C]. December: 462 of 931.
- **Spread to win probability.** Log loss of Φ(spread/σ) on the outright result is lowest at σ = 11.0–11.5. Power-de-vigged moneylines sit closest to σ = 11.0 and proportional ones to σ = 12.0. A fixed-σ normal overstates small favourites and understates favourites of 18+.
- **Dispersion rises slightly with the spread:** about 11.2 below 6 points and 12.0–12.7 above 12 (correlation of |residual| with spread +0.053, t = 2.5). A working rule is σ(spread) ≈ 11.2 + 0.045·spread [C]. The NBA runs the other way (§8).
- **Tails are normal.** Excess kurtosis of the margin residual is 0.05.

### 4.2 Alt-spread cushions

Share of games in which a side survives with c extra points. The normal benchmark uses σ = 11.74.

| | n | Fav +10 | Fav +15 | Fav +20 | Dog +10 | Dog +15 | Dog +20 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Normal benchmark | | 80.3% | 89.9% | 95.6% | 80.3% | 89.9% | 95.6% |
| All | 2,233 | 79.4% | 90.2% | 95.9% | 81.8% | 89.4% | 95.0% |
| Spread under 6 | 872 | 77.4% | 89.9% | 96.0% | 85.1% | 91.6% | 95.9% |
| 6–11.5 | 521 | 79.3% | 89.3% | 95.0% | 82.0% | 89.8% | 95.0% |
| 12–19.5 | 347 | 85.3% | 91.6% | 96.8% | 79.0% | 87.3% | 94.5% |
| 20+ | 493 | 78.9% | 90.7% | 95.9% | 77.9% | 86.6% | 93.7% |

- **A 15-point cushion is a 90% leg and a 20-point cushion a 96% leg**, on either side, as the normal model says. There is no fat-tail penalty on NCAAB alt spreads.
- **In games with a spread of 20+, underdog cushions run about 3 pp short** (86.6% against 89.9% at +15, z = −2.4 [C]). When a blowout favourite beats the number it tends to keep going. Favourite-side cushions in the same games are on the benchmark.

---

## 5. Totals and tempo [M]

### 5.1 Level

| Cut | n | Mean close | Mean actual | Over | Residual mean | t | Residual SD | SD without OT games | SD as % of close |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 2,233 | 148.9 | 149.0 | 49.6% | +0.03 | 0.1 | 16.75 | 15.85 | 11.2% |
| Close under 135 | 156 | 131.7 | 132.3 | 51.3% | +0.65 | 0.5 | 15.87 | 14.97 | 12.1% |
| 135–141.5 | 379 | 138.9 | 139.9 | 50.4% | +1.00 | 1.1 | 17.09 | 15.77 | 12.3% |
| 142–147.5 | 536 | 145.1 | 144.8 | 49.4% | −0.31 | −0.4 | 17.42 | 16.28 | 12.0% |
| 148–153.5 | 511 | 150.8 | 151.1 | 50.9% | +0.27 | 0.4 | 15.87 | 15.07 | 10.5% |
| 154–160.5 | 408 | 157.1 | 156.4 | 46.6% | −0.65 | −0.8 | 16.13 | 15.67 | 10.3% |
| 161+ | 243 | 166.5 | 166.0 | 50.2% | −0.46 | −0.4 | 18.15 | 17.48 | 10.9% |
| Nov 1–15 | 637 | 150.9 | 149.6 | 45.4% | −1.36 | −2.1 | 16.43 | | |
| Nov 16–30 | 665 | 148.4 | 150.1 | 54.7% | +1.79 | +2.7 | 17.24 | | |
| Dec 1–12 | 519 | 148.1 | 147.1 | 47.4% | −0.95 | −1.3 | 16.51 | | |
| Dec 13–23 | 412 | 147.8 | 148.4 | 50.7% | +0.59 | +0.7 | 16.53 | | |
| Spread 20+ | 493 | 150.6 | 149.1 | 44.8% | −1.44 | −2.0 | 16.02 | | |
| Conference game | 166 | 147.9 | 149.8 | 59.6% | +1.95 | +1.7 | 14.82 | | |

- **Totals are unbiased overall and in every total band.** The first two weeks went under and the next two went over; the two cancel and neither is a rule.
- **Blowout spreads lean under** (44.8% over at 20+, z = −2.3). This matters for same-game pairing in §9.4.
- **Overtime:** 5.3% of games, 9.5% when the spread is under 3. It is the right tail: excess kurtosis 0.58 and skew +0.32, and removing overtime games cuts the SD from 16.75 to 15.85.
- **Total and margin residuals are uncorrelated** (r = 0.03 by home side, 0.01 by favourite side).

### 5.2 Does the total price tempo?

Games where both teams have 4+ earlier D1 games, n = 1,422.

| Relation | r | Slope ± SE |
|---|---:|---|
| Closing total on `n_hat` | 0.827 | 2.97 ± 0.05 points per possession |
| Actual pace on `n_hat` | 0.567 | 1.12 ± 0.04 |
| Actual total on `n_hat` | 0.410 | 2.93 ± 0.17 |
| **Total residual on `n_hat`** | **−0.006** | **−0.04 ± 0.16** |
| Total residual on (close − tempo-implied close) | 0.026 | 0.08 ± 0.08 |

| Tercile | n | `n_hat` | Actual pace | Close | Actual | Over | Residual mean (t) | Total residual SD | Margin residual SD |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| Slow | 474 | 66.6 | 65.2 | 139.7 | 140.1 | 50.2% | +0.46 (0.6) | 16.82 | 11.47 |
| Middle | 474 | 69.4 | 68.2 | 147.1 | 147.8 | 49.6% | +0.66 (0.9) | 16.67 | 11.54 |
| Fast | 474 | 72.5 | 72.0 | 157.2 | 157.2 | 52.5% | −0.03 (0.0) | 16.74 | 12.25 |
| Tempo mismatch, smallest | 474 | 69.4 | 68.2 | 147.3 | 147.0 | 49.2% | −0.30 (−0.4) | 17.57 | 11.62 |
| Tempo mismatch, middle | 474 | 69.3 | 68.2 | 147.3 | 146.7 | 49.8% | −0.58 (−0.8) | 16.53 | 11.32 |
| Tempo mismatch, largest | 474 | 69.8 | 69.0 | 149.4 | 151.4 | 53.4% | **+1.96 (2.7)** | 15.98 | 12.27 |

- **The market moves the total three points per expected possession and leaves nothing behind.** A raw as-of tempo adds no information about the total's mean.
- **Raw as-of tempo overstates pace by about 1.1 possessions** (actual minus `n_hat`: −1.4, −1.2, −0.6 by tercile). Anyone building a total from raw tempo inherits that bias.
- **One lead: the largest tempo mismatches went over by 2.0 points (t = 2.7).** It is one of twelve tercile cells, so its family-wise p is near 0.09. The Dec 2 nightly study called the same idea inconclusive on 64 games [V, CLA-025 §2.1]. It goes to §10 as H3.

### 5.3 Does dispersion scale with tempo or the total?

| Test | Slope ± SE | In log-scale terms [C] | Square-root scaling predicts |
|---|---|---|---|
| \|total residual\| on ln(close), n = 2,233 | −0.09 ± 3.4 | β = −0.01 ± 0.25 | +6.6 (β = 0.5) |
| \|total residual\| on ln(`n_hat`), n = 1,422 | +0.3 ± 7.0 | β = +0.02 ± 0.53 | +6.6 |
| \|margin residual\| on ln(close), n = 2,233 | +4.2 ± 2.3 | β = +0.45 ± 0.25 | +4.7 (β = 0.5) |
| \|margin residual\| on ln(`n_hat`), n = 1,422 | +5.5 ± 4.8 | β = +0.59 ± 0.52 | +4.7 |

The first and third standard errors are scaled from the 1,422-game fits by √(1,422/2,233) [C].

- **Totals: no scaling.** Square-root scaling is two standard errors away. The NBA shows the same flat SD across total terciles [V, CLA-021 §5.1].
- **Margins: consistent with square-root scaling**, 1.8 standard errors from zero. The fast tercile's SD is 6.8% above the slow one, against CLA-025's computed +5.7% for fast pairings.
- **For CLA-025 this is a first read of test T1.** A tempo multiplier belongs on margin legs. On total legs it has no support here. The three complete seasons are still needed for a decision: 2,233 games give about 50% power against β = 0.5 [C].

### 5.4 Alt-total cushions

| | n | Over, 15 below | 20 | 25 | 30 | Under, 15 above | 20 | 25 | 30 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Normal, σ = 16.75 | | 81.5% | 88.4% | 93.2% | 96.3% | 81.5% | 88.4% | 93.2% | 96.3% |
| All | 2,233 | 81.3% | 88.8% | 93.8% | 96.8% | 82.6% | 89.0% | 93.5% | 96.0% |
| Close under 142 | 535 | 83.2% | 89.7% | 94.6% | 97.2% | 81.9% | 87.7% | 92.9% | 94.6% |
| 142–153.5 | 1,047 | 80.7% | 89.0% | 93.8% | 97.4% | 82.1% | 89.4% | 93.8% | 96.6% |
| 154+ | 651 | 80.6% | 87.9% | 93.1% | 95.5% | 83.9% | 89.4% | 93.4% | 96.2% |
| Spread 20+ | 493 | 79.9% | 89.0% | 93.5% | 96.1% | 86.2% | 91.5% | 95.5% | 97.2% |

- A 20-point cushion is an 89% leg and a 30-point cushion a 96–97% leg, on either side.
- **Far unders on low totals are the weak cell:** 94.6% at +30 when the close is under 142, against 97.2% for the mirror over. Low-total games are closer, and overtime adds about 17 points [V, FBQ-677].
- In 20+ spread games the under side is stronger at every cushion.

### 5.5 What the KenPom snapshot does if misused

All four rows use the 2026-12-26 snapshot on games played before it. n = 2,223.

| Relation | r | Slope |
|---|---:|---:|
| Total residual on KenPom expected possessions | 0.123 | 0.53 points per possession |
| Total residual on (KenPom total − close) | **0.487** | 1.39 |
| Spread residual on (KenPom margin − close) | **0.404** | 1.22 |
| Same total test with leak-free as-of tempo (§5.2) | −0.006 | −0.04 |

Season-to-date ratings contain the games being "predicted". The same cut by rating rank invents a segment effect: heavy favourites ranked 201+ show 79.4% (n = 34) against 91.4% fair, because losing is what pushed them down the ranking. The leak-free cut by conference shows low-major favourites at 92.6% against 91.8% (§6.1). **No KenPom field may enter a test on a game that tipped before its `captured_at_utc`.** This is CLA-025's rule L5, now with a measured cost.

---

## 6. Segments among heavy favourites [M]

Favourites at 85%+ by proportional de-vig, n = 691, 33 losses. Gaps are against the power-de-vigged probability.

### 6.1 Conference tier

| Favourite v underdog | n | Losses | Hit | Fair p | Gap (pp) | z | Hit − raw price (pp) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Power v low-major | 337 | 7 | 97.9% | 97.3% | +0.7 | +0.7 | +0.2 |
| Power v mid-major | 25 | 3 | 88.0% | 95.2% | −7.2 | −1.7 | −7.8 |
| Power v power | 22 | 1 | 95.5% | 92.8% | +2.7 | +0.5 | +1.8 |
| Mid-major v low-major | 204 | 13 | 93.6% | 94.4% | −0.8 | −0.5 | −1.5 |
| Mid-major v mid-major | 7 | 2 | 71.4% | 92.4% | −21.0 | −2.1 | −21.8 |
| Low-major v low-major | 91 | 7 | 92.3% | 91.9% | +0.4 | +0.1 | −0.5 |
| **Favourite tier: power / mid / low** | 384 / 212 / 95 | 11 / 15 / 7 | 97.1 / 92.9 / 92.6% | 96.9 / 94.3 / 91.8% | +0.3 / −1.4 / +0.9 | +0.3 / −0.9 / +0.3 | −0.2 / −2.1 / −0.1 |
| **Underdog tier: low / mid / power** | 632 / 36 / 23 | 27 / 5 / 1 | 95.7 / 86.1 / 95.7% | 95.6 / 93.9 / 92.8% | +0.2 / −7.8 / +2.9 | +0.2 / −2.0 / +0.5 | −0.4 / −8.5 / +2.0 |

- **"Mid-major favourites are overpriced" is not supported.** The gap is −1.4 pp with z = −0.9.
- **A mid-major underdog is the cell to avoid:** 5 losses in 36. With power-conference underdogs added: 6 in 59, 89.8% against 93.5%. The counts are small and the direction is plausible: a mid-major team priced as a 7c underdog is a better team than a low-major at the same price is usually thought to be. Treat as a veto candidate, not a finding.

### 6.2 Site, phase, conference play

| Cut | n | Losses | Hit | Fair p | Gap (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| Home favourite | 651 | 29 | 95.5% | 95.5% | 0.0 | 0.0 |
| Neutral | 29 | 2 | 93.1% | 93.9% | −0.8 | −0.2 |
| Away favourite | 11 | 2 | 81.8% | 90.6% | −8.8 | −1.0 |
| Nov 1–15 | 278 | 9 | 96.8% | 96.2% | +0.6 | +0.5 |
| Nov 16–30 | 159 | 11 | 93.1% | 95.0% | −1.9 | −1.1 |
| Dec 1–12 | 124 | 8 | 93.5% | 94.5% | −0.9 | −0.5 |
| Dec 13–23 | 130 | 5 | 96.2% | 95.1% | +1.0 | +0.6 |
| Non-conference | 674 | 31 | 95.4% | 95.5% | −0.1 | −0.1 |
| Conference game | 17 | 2 | 88.2% | 90.6% | −2.4 | −0.3 |
| Favourite ranked in AP top 25 | 93 | 2 | 97.8% | 97.2% | +0.7 | +0.4 |
| Close total under 140 | 97 | 7 | 92.8% | 95.4% | −2.6 | −1.2 |
| 140–150 | 264 | 16 | 93.9% | 94.8% | −0.9 | −0.7 |
| 150–160 | 237 | 8 | 96.6% | 95.7% | +0.9 | +0.7 |
| 160+ | 93 | 2 | 97.8% | 96.2% | +1.6 | +0.8 |

- **Heavy favourites are almost all at home (94%).** Road and neutral heavy favourites are too rare to judge: 40 games, 4 losses.
- **No early-season penalty for heavy favourites.** The November shortfall in §3.4 does not reach 85%+.
- **Conference play cannot be judged yet:** 17 heavy favourites. Across all lined games the conference sample is 166: margin SD 11.08 against 11.79 in non-conference play, a log-variance ratio of +0.12 [C]. That agrees with FBQ-471's +0.106 and +0.140 from earlier seasons [V]. Favourites covered 50.0% in conference games.
- **Higher totals help the favourite,** as more possessions should. The trend is monotone across the four bands but weak (slope +0.08 pp per point of total, z = 1.0). A tie-breaker at most.

### 6.3 Games played

Minimum earlier D1 games of the two teams, all lined games: 0–1 games (n = 423) margin SD 11.42; 2–4 (576) 12.16; 5–7 (566) 11.62; 8+ (668) 11.63. Dispersion is no wider in season openers.

### 6.4 Rest and travel

All 2,233 lined games. Residuals are by the home side.

| Cut | n | Home covered | Spread residual mean (t) | Total residual mean (t) |
|---|---:|---:|---|---|
| Home rest 1 day | 104 | 46.2% | −1.20 (−1.1) | +3.38 (2.1) |
| Home rest 2 | 155 | 51.6% | +0.84 (0.9) | +0.09 (0.1) |
| Home rest 3–4 | 1,273 | 48.3% | −0.24 (−0.7) | −0.17 (−0.4) |
| Home rest 5–7 | 490 | 46.9% | −0.48 (−0.9) | +0.19 (0.2) |
| Away rest 1 day | 123 | 50.4% | −0.74 (−0.8) | +2.13 (1.4) |
| Away rest 2 | 298 | 50.0% | +0.81 (1.1) | +2.26 (2.5) |
| Away rest 3–4 | 1,090 | 47.4% | −0.43 (−1.3) | −0.30 (−0.6) |
| Home has 3+ more rest days | 203 | 48.8% | −0.41 (−0.5) | +0.68 (0.6) |
| Home has 3+ fewer | 205 | 48.3% | −0.34 (−0.4) | −0.41 (−0.4) |
| Away team crosses 0 / 1 / 2 / 3 time zones (true road games) | 1,223 / 463 / 113 / 41 | 49.4 / 46.7 / 53.1 / 39.0% | −0.11 / −0.23 / +1.41 / +1.50 | −0.21 / −0.87 / +2.81 / +2.77 |
| Away team out of state / in state | 1,514 / 355 | 48.5 / 48.7% | −0.01 / −0.32 | −0.17 / −0.40 |
| Away on 2 days' rest or less and 2+ zones | 44 | 59.1% | +3.70 (1.8) | +6.16 (2.6) |

- **Spreads price rest and travel.** No cell reaches |t| = 2 on the spread residual.
- **Two total leads, both tied to tournament scheduling:** overs after one or two days' rest, and overs when a short-rested road team has crossed two or more zones. Roughly 60 cells were cut here; three at |t| > 2 is what chance gives. Logged, not used.
- Among heavy favourites, neither side's rest moves the hit rate (favourite on 3–4 days: 95.1% against 95.5% fair; on 5–7: 93.6% against 94.6%).

---

## 7. Open to close [M]

| Quantity | Spread | Total |
|---|---|---|
| Move (close − open): SD | 2.98 points | 2.88 points |
| Share moving 1+ / 2+ / 3+ points | 72.5% / 34.9% / 17.9% | 84.8% / 57.7% / 36.5% |
| Residual SD against open → close | 12.06 → 11.74 | 16.97 → 16.75 |
| Result against the **open**, regressed on the move | −0.93 ± 0.08 per point | +0.94 ± 0.12 per point |
| Result against the **close**, regressed on the move | +0.07 ± 0.08 | −0.06 ± 0.12 |
| Moneyline log loss, open → close (proportional) | 0.4803 → 0.4774 | |

- **The move is information and the close contains all of it.** There is nothing to gain from fading or following a move at the close, and a full point of expected value to lose per point of move by holding an opening price.
- **Heavy favourites by price move:** steamed 1 pp+ (n = 176) 94.3% against 94.0% fair; flat (398) 95.7% against 96.3%; drifted 1 pp+ (117) 94.9% against 94.4%. Nothing.
- **Consequence for parlays:** a leg certified on a price hours before tip is certified on a line that moves 2+ points a third of the time. This agrees with MR-79, where early entry was worse in every cell and NCAAB was −9.5% [V, CLA-025 §2.1].

---

## 8. NCAAB against the NBA

| Quantity | NCAAB, this study [M] | NBA, CLA-021 §5.1 [V] |
|---|---|---|
| Sample | 2,233 games, Nov 1–Dec 23 2026, DraftKings close | 2,450 games, 2024-25 and 2025-26, consensus close |
| Margin residual SD | **11.74** | **13.71** |
| Excess kurtosis of margin residual | 0.05 | 0.42 |
| Margin SD against the spread | Rises: 11.2 (under 6) to 12.3 (22+) | Falls: 14.80 (0–2.5) to 12.84 (15+) |
| Margin SD against the total | Rises about 7% from slow to fast tercile (not significant) | Flat: 13.77 / 13.45 / 13.86 |
| Mean closing spread, absolute | 12.1 | about 7.0 [C, from bucket counts] |
| Share of games with spread 12+ / 15+ | 37.6% / 30.7% | 15.9% / 6.3% [C] |
| Spread needed for 85 / 90 / 95% win probability [C] | 12.2 / 15.0 / 19.3 | 14.2 / 17.6 / 22.6 |
| Open-to-close: residual SD open → close | 12.06 → 11.74 | 14.11 → 13.87 |
| Share of spreads moving 2+ points | 34.9% | 25.5% |
| Overtime rate | 5.3% | 4.7% |
| Total residual SD | 16.75 (11.2% of the mean total) | Not on disk in text form |
| Margin SD per √possession [C] | 11.74/√69.4 = 1.41 | about 1.37 at roughly 100 possessions [U] |

What this means for cross-sport parlays:

- **Per possession the two sports are equally noisy.** A college game is shorter, so its margin is tighter in points, and the gaps in team strength are about twice as large relative to that noise (mean spread/σ of 1.03 against 0.51 [C]).
- **College supplies the heavy favourites.** 921 of 2,233 lined games (41%) had a favourite at 85%+ or no moneyline at all; the median slate day had 38 lined games and 16 such favourites [M]. In the NBA a favourite needs 14 points to reach 85%, which roughly 8% of games offer [C].
- **College tails are not fatter.** Margin kurtosis is near zero and alt-spread cushions land on the normal benchmark (§4.2). The fat tail is on totals, from overtime.
- **College prices are softer in time, not in level.** The line moves more and later, the source here is one book, and the first month shows a favourite shortfall the NBA table does not. The risk in a college leg is that its price was taken early or de-vigged badly. The game itself adds no extra risk.
- **Same-day independence holds.** Daily favourite-cover rates on the 42 days with 20+ games have SD 0.070 against a binomial expectation of 0.077 [M][C]. Heavy-favourite losses per day on the 47 days with 5+ heavy favourites were 0, 1, 2, 3 on 20, 19, 5, 3 days, against a Poisson expectation of 20.9, 16.9, 6.9, 2.3 at the observed mean of 0.81 [C]. FBQ-466 measured the same-night residual correlation at 0.002–0.004 [V].

---

## 9. Safe-leg filters and features

Everything here is derived from one in-sample season. It ships as **shadow, veto and haircut only**, in line with CLA-025 track A. Nothing here raises a probability above the de-vigged market.

### 9.1 Rules

| # | Rule | Evidence | Status |
|---|---|---|---|
| R1 | De-vig NCAAB moneylines with the **power** map when the raw favourite price is 85c or more. Never proportional | §3.2: +2.2 pp at 85%+, +3.0 pp at 90%+ (z = 3.1) | Adopt in shadow now |
| R2 | A "safe" NCAAB moneyline leg needs fair p ≥ **0.90**. The 80–90% band is not safe | §3.1: 80.1% against 84.9% (n = 292, z = −2.3) | Veto in shadow |
| R3 | Price must be taken at **T-30 or later**, from at least two books or one sharp book. Older quotes are re-priced or dropped | §7: 35% of spreads move 2+ points; the move is worth 0.93 points per point | Veto in shadow |
| R4 | **Veto when the underdog is from a mid- or high-major conference** (tier M or P) | §6.1: 89.8% against 93.5% (n = 59). Thin | Veto in shadow; confirm forward |
| R5 | **Home favourites only** until road and neutral cells have 100+ games | §6.2: 4 losses in 40 away or neutral | Veto in shadow |
| R6 | Below 85%, apply the November haircut in §9.2 through Nov 30 | §3.4 | Haircut in shadow; confirm on prior seasons |
| R7 | Alt-spread favourite legs: price with σ(spread) = 11.2 + 0.045·spread and a normal tail. Avoid **underdog-side** cushions when the spread is 20+ | §4.1, §4.2 | Shadow |
| R8 | Alt-total legs: σ = 16.75 with no tempo or total scaling. Avoid **far unders when the close is under 142**. In 20+ spread games prefer the under side | §5.3, §5.4 | Shadow |
| R9 | No KenPom-derived feature on any game that tipped before the snapshot's capture time | §5.5 | Hard assertion |
| R10 | Drop any Odds API row whose snapshot is at or after scheduled tip | §2.3: 2 of 373 | Hard assertion |

Candidate sets, measured in-sample:

| Set | Definition | n | Losses | Hit | Wilson 95% | Mean fair p | Mean raw price |
|---|---|---:|---:|---:|---|---:|---:|
| **S-A** | Power-conference home favourite, low-major underdog, fair p ≥ 0.90 | 322 | 3 | 99.1% | 97.3–99.7 [C] | 97.5% | 97.9% |
| S-B | Any home favourite, low-major underdog, close total ≥ 150, fair p ≥ 0.90 | 267 | 5 | 98.1% | | 96.8% | 97.3% |
| S-C | Fair p ≥ 0.90 and not in S-B | 337 | 13 | 96.1% | | 96.0% | 96.6% |
| S-E | Closing spread ≥ 18, moneyline or not | 570 | 3 | 99.5% | 98.5–99.8 [C] | | |
| Passes R2 + R4 + R5 | Home favourite, low-major underdog, fair p ≥ 0.90 or no moneyline posted | 707 | 12 | 98.3% | | 96.5% (545 with a moneyline, 97.8% hit) | 97.0% |
| Vetoed by R4 | Underdog tier M or P, fair p ≥ 0.85 | 59 | 6 | 89.8% | | 93.5% | 94.2% |
| Vetoed by R2 | Fair p 80–90% | 292 | 58 | 80.1% | | 84.9% | 86.3% |

S-A meets the Blueprint certification rule on this sample: 322 legs, Wilson lower bound 97.3% against a claim of 97.5% less 2 pp [C]. It was chosen after looking, so that is a reason to register it for a forward test, not a certification. S-A beats its raw price by 1.2 pp (z = 1.5): not an edge.

### 9.2 Haircut table for the builder

Applied to the power-de-vigged close. A haircut is half the observed gap where |z| ≥ 2, and zero otherwise [H].

| Fair p (power) | Observed gap | Shadow haircut | Applies |
|---|---:|---:|---|
| 50–60% | −5.7 pp (z = −2.5) | −2.8 pp | November only (R6) |
| 60–80% | −2.0 pp | 0 | |
| 80–85% | −7.4 pp (z = −2.3) | −3.7 pp | All season until re-tested |
| 85–90% | −2.4 pp (z = −0.9) | −1.2 pp, by continuity with the band below | All season until re-tested |
| 90–94% | −0.7 pp | 0 | |
| 94%+ | +1.0 pp | 0. No boost | |

### 9.3 Feature definitions

One row per game and decision time. Every field is known before tip.

| Feature | Definition | Use |
|---|---|---|
| `p_fav_pow` | Power-de-vigged favourite probability from the anchor moneyline | Leg probability (R1) |
| `q_fav_raw`, `overround` | Raw favourite price; q_fav + q_dog − 1 | Cost; sanity bound |
| `sp_fav`, `sigma_sp` | Closing spread from the favourite's side; 11.2 + 0.045·`sp_fav` | Alt-spread rungs (R7) |
| `ml_missing` | Book posts no moneyline (in practice spreads of 27.5+) | Route to S-E logic |
| `fav_tier`, `dog_tier` | Conference tier P / M / L from §2.2 | R4, set S-A |
| `fav_site` | H / A / N | R5 |
| `phase`, `is_november` | Nov 1–15, Nov 16–30, Dec 1–12, later | R6 |
| `conf_game` | ESPN `conferenceCompetition` | Logged; tested once conference play has 500+ games |
| `n_games_min` | Fewer of the two teams' earlier D1 games | Logged; no effect found |
| `ou_close` | Closing total | Tie-breaker for favourites; alt-total centre |
| `n_hat_asof`, `tempo_mismatch` | §2.2 as-of expected pace; \|t_home − t_away\| | Margin σ multiplier `√(n_hat/league)` in shadow (§5.3); H3 |
| `open_close_dsp`, `open_close_dtot`, `quote_age_min` | Close minus open; minutes from anchor quote to tip | R3 |
| `p_ot` | Logistic in `sp_fav`; 9.5% under 3 points, 5.3% overall | Under-leg tail (R8) |
| `rest_fav`, `rest_dog`, `tz_shift_away` | §2.2 | Logged only; no effect found |
| `kp_*` | KenPom fields, null unless `captured_at_utc` < decision time | R9 |

### 9.4 Parlay arithmetic [C]

- **What R1 is worth.** Four NCAAB legs at a true 95.2% carry 82.1% together. A builder using proportional de-vig books them at 93.1% each, 75.1% together. It understates the ticket by 7 pp and will reject or under-size tickets that are fine.
- **What R2 is worth.** One 80–90% leg booked at 84.9% and landing at 80.1% cuts a ticket's true probability by 5.7% relative. Two such legs cut it by 11%.
- **How many college legs.** Outcomes are independent across games (§8), so the cap comes from calibration uncertainty. The 85–98c band is known to ±2.3 pp. A k-leg ticket carries about k × 2.5% relative uncertainty at 92c per leg. Hold NCAAB to **at most four legs per ticket** until the forward sample reaches 300 S-A legs.
- **Same-game pairs.** Favourite and total residuals are uncorrelated (r = 0.01), so a favourite moneyline and a total from the same game can be treated as near-independent, with one exception: at spreads of 20+ the total leans under (44.8% over). Pairing a 20+ favourite with an over is negatively selected.
- **Supply.** The median slate offers 16 heavy favourites. R2, R4 and R5 together keep 707 of the 921 (77%), a median of 12 per slate day, with 12 losses (98.3%) [M].
- **Cost.** At a sportsbook these legs cost about 0.8 pp each. At Kalshi they cost the fee plus half the spread, 1.2–1.8 pp at 85–95c [V, CLA-025 §3.5]. They are safe filler. They do not carry positive expected value.

---

## 10. What remains, and how to settle it

### 10.1 Hypotheses registered here [H]

| ID | Statement | Prior |
|---|---|---:|
| H1 | Proportional de-vig understates 90%+ NCAAB favourites by at least 1.5 pp at the Odds API consensus close | 80% |
| H2 | November favourites below 85% under-deliver by at least 2 pp in the pooled 2023-24 to 2025-26 Novembers | 30% |
| H2b | The same shortfall is visible against the Pinnacle close in Dec 15–23, 2026 | 20% |
| H3 | The top tercile of tempo mismatch goes over by at least 1 point in the three complete seasons | 20% |
| H4 | The 80–90% band under-delivers by at least 2 pp in the three complete seasons | 30% |
| H5 | Set S-A hits at or above its power-de-vigged probability on 300 forward legs | 60% |
| H6 | Margin residual scale rises with expected pace (β > 0) across three seasons; total scale does not | 55% |
| H7 | Heavy favourites facing tier M or P underdogs under-deliver by at least 2 pp across three seasons | 35% |

### 10.2 Tests the Odds API parquet must run

Pre-declared tables, to be filled by C44-02 and C44-04 once a Python worker can read parquet:

| Table | Content | Data | Resolution today [C] |
|---|---|---|---|
| A | §3.1 and §3.2 repeated on the median-book close and on Pinnacle alone, three de-vig maps | `game_snapshots`, close role, 373 events | About 130 heavy favourites: ±4 pp. Enough for H1's sign, not its size |
| B | ESPN DraftKings close against Odds API DraftKings at the close snapshot: share within 0.5 points and within 10 cents | Same, joined by §2.3 | Up to 372 pairs. Decides whether §3–§7 stand as a close study |
| C | Alt-spread and alt-total rungs at 85–98c: hit against de-vigged rung price by band and by book | `event_odds` close, 371 events after R10 | Not known until rung counts per band are read |
| D | Book dispersion at close (SD of de-vigged p across books) against \|spread\|, phase and tier | `game_snapshots` | Descriptive |
| E | H2b: sub-85% favourites against Pinnacle close | `game_snapshots` | About 240 games: ±6 pp. Sign only |

The Phase 2 NCAAB harvest (two full seasons) is what gives ±0.7 pp on the 85–98c band (CLA-008 §5 [V]). It had not started when this was written. H2, H3, H4, H6 and H7 do not need it: `closing_lines.parquet` and `games.parquet` already hold 16,907 lined games for 2023-24 to 2025-26 [V].

### 10.3 Tickets

| P | ID | Owner | Size | Deliverable | Acceptance | Stop rule |
|---|---|---|---|---|---|---|
| P0 | C44-01 | Ops | S | Bash allow-list for the parallel runner (`python3`, `duckdb`, `jq -f`, `zcat`), as CLA-016 T01 and C25-01 already ask | A parallel worker reads one NCAAB parquet file | — |
| P0 | C44-02 | Freebuff | M | Tables A, B, E on Phase 1. Apply R10 | Event match 373/373 with the Appendix A aliases and a side-agnostic key; Table B agreement reported | Table B agreement under 90% → §3–§7 are re-run on the Odds API close before any rule ships |
| P0 | C44-03 | Freebuff | M | H2, H3, H4, H6, H7 on `closing_lines` + `games`, 2023-24 to 2025-26, with as-of tempo from `team_box_*`. PREREG hash before the run; Holm across the five | Each hypothesis: estimate, date-clustered interval, per-season sign | A hypothesis with the wrong sign in two of three seasons is closed and logged to `NEGATIVE_RESULTS.md` |
| P0 | C44-04 | Freebuff | M | Table C | Rung counts by band and book; hit against price with event-clustered intervals | — |
| P1 | C44-05 | OpenCode | S | `ref/ncaab_team_alias.csv`: ESPN id, ESPN location, KenPom name, Odds API name | 365/365 KenPom; 373/373 Phase 1 events; unit test on Appendix A | — |
| P1 | C44-06 | Guardian | S | Daily KenPom capture in dated directories (repeats C25-05) | Seven consecutive snapshots; loader asserts R9 | — |
| P1 | C44-07 | OpenCode | S | Power de-vig in shadow beside the current map for every NCAAB moneyline leg; log both | 500 logged legs; reliability by band for both maps | Power map worse on 90%+ legs after 500 → revert and report |
| P1 | C44-08 | OpenCode | S | Shadow sidecar `ncaab_safe_leg.json` per slate: §9.3 features, set membership, veto reasons R2–R5 | Schema test; builders log what each veto would have removed. No live wiring | — |
| P1 | C44-09 | Freebuff | S | Forward PREREG for H5: set S-A from the first slate after commit, T-30 anchor, graded once | Hash committed before the first scored game; no read before 300 legs | Wilson lower bound below claim − 2 pp at 300 → S-A is not certified |
| P2 | C44-10 | Freebuff | M | Kalshi NCAAB moneyline asks at T-30 against the power-de-vigged consensus, by band | Mean gap with game-clustered interval; share of asks below fair by more than fee + 1c | No band with a positive gap after fee → Kalshi NCAAB favourites stay filler only |
| P2 | C44-11 | Owner decision | S | Whether the Phase 2 NCAAB harvest runs in full (repeats C25-10) | Decided before the harvester reaches NCAAB | — |

Run order: C44-01 → C44-02 and C44-03 in parallel → C44-04, C44-05, C44-07 → C44-08, C44-09 → C44-10.

### 10.4 Gates

- **R1 (power de-vig)** may move from shadow to the builder's probability after C44-02 Table A confirms H1's sign on a second price source and C44-07 shows no harm.
- **R2–R5 vetoes** may move to live after C44-03 supports the matching hypothesis, or after 300 forward shadow legs in the vetoed cell show the same sign.
- **Set S-A** is certified only by C44-09.
- **Nothing in this report supports a boost, a taker entry or a stake.**

---

## 11. Limits

- **The brief's dataset was not analysed.** Every measured number is from ESPN's DraftKings lines, not from Odds API parquet. Pinnacle, consensus, per-book dispersion and real alt-ladder prices are untouched.
- **One book.** DraftKings carries its own margin shape. The favourite–longshot pattern in §3 is a statement about that book until Table A says otherwise.
- **"Close" is retrospective.** If ESPN's close is early for some games, late information shows up as apparent mispricing. The November shortfall is the finding most exposed to this.
- **One season to date, 53 days, mostly non-conference.** Conference play (166 games), road heavy favourites (11) and March are out of sample.
- **Multiplicity.** About 150 cells. Findings 1, 6 and 11 in §1 are robust (|z| ≥ 3 with a structural reason, or z above 10). Finding 4 is at z = −3.0 and is a registered hypothesis. Everything else at |z| between 2 and 3 is a lead.
- **Independence is assumed in every interval.** §8 supports it, on the same sample.
- **Tiers are by conference.** A few schools changed conference for 2026-27; the tier follows ESPN's current grouping.
- **As-of tempo is raw,** with no opponent adjustment. It is biased about one possession high. It is enough to show the total already contains it; a model would need better.
- **Rest and time zones are coarse:** ET dates and a state-level zone index.
- **NBA comparison figures come from CLA-021** and a different pair of seasons. The NBA total residual SD is not available in text form on disk.
- **Tooling.** All computation was done in `jq`, with standard errors from closed forms and no bootstrap. Intervals clustered by date were not computed.
- **Ten Hawai'i games** dropped out of the KenPom cross-check in §2.4 because of an apostrophe mismatch in my alias key. They are included in every other table.

---

## Appendix A: alias tables [M]

**ESPN `team.location` → KenPom `TeamName`** (29; the other 336 match after lower-casing, stripping punctuation and `St` → `State`):

| ESPN | KenPom | ESPN | KenPom |
|---|---|---|---|
| American University | American | Omaha | Nebraska Omaha |
| App State | Appalachian St. | Pennsylvania | Penn |
| Cal State Northridge | CSUN | Queens University | Queens |
| California Baptist | Cal Baptist | Sam Houston | Sam Houston St. |
| Florida International | FIU | San José State | San Jose St. |
| Grambling | Grambling St. | SE Louisiana | Southeastern Louisiana |
| Hawai'i | Hawaii | Seattle U | Seattle |
| IU Indianapolis | IU Indy | SIU Edwardsville | SIUE |
| Long Island University | LIU | South Carolina Upstate | USC Upstate |
| Loyola Maryland | Loyola MD | Southeast Missouri State | Southeast Missouri |
| Miami | Miami FL | Texas A&M-Corpus Christi | Texas A&M Corpus Chris |
| NC State | N.C. State | UAlbany | Albany |
| Ole Miss | Mississippi | UConn | Connecticut |
| UIC | Illinois Chicago | UL Monroe | Louisiana Monroe |
| UT Martin | Tennessee Martin | | |

**Odds API team name → ESPN `team.displayName`** (36 seen in Dec 15–24; the full D1 list will be longer):

| Odds API | ESPN | Odds API | ESPN |
|---|---|---|---|
| Albany Great Danes | UAlbany Great Danes | Loyola (Chi) Ramblers | Loyola Chicago Ramblers |
| American Eagles | American University Eagles | Loyola (MD) Greyhounds | Loyola Maryland Greyhounds |
| Appalachian St Mountaineers | App State Mountaineers | Miss Valley St Delta Devils | Mississippi Valley State Delta Devils |
| Arkansas-Little Rock Trojans | Little Rock Trojans | Mt. St. Mary's Mountaineers | Mount St. Mary's Mountaineers |
| Army Knights | Army Black Knights | N Colorado Bears | Northern Colorado Bears |
| Boston Univ. Terriers | Boston University Terriers | New Orleans Privateers | LSU New Orleans Privateers |
| Cal Baptist Lancers | California Baptist Lancers | Nicholls St Colonels | Nicholls Colonels |
| Central Connecticut St Blue Devils | Central Connecticut Blue Devils | Prairie View Panthers | Prairie View A&M Panthers |
| CSU Bakersfield Roadrunners | Cal State Bakersfield Roadrunners | Sam Houston St Bearkats | Sam Houston Bearkats |
| CSU Fullerton Titans | Cal State Fullerton Titans | San José St Spartans (truncated in the footer read) | San José State Spartans |
| CSU Northridge Matadors | Cal State Northridge Matadors | SE Missouri St Redhawks | Southeast Missouri State Redhawks |
| Florida Int'l Golden Panthers | Florida International Panthers | Seattle Redhawks | Seattle U Redhawks |
| Fort Wayne Mastodons | Purdue Fort Wayne Mastodons | St. Thomas (MN) Tommies | St. Thomas Tommies |
| Gardner-Webb Bulldogs | Gardner-Webb Runnin' Bulldogs | Tenn-Martin Skyhawks | UT Martin Skyhawks |
| Grambling St Tigers | Grambling Tigers | Texas A&M-CC Islanders | Texas A&M-Corpus Christi Islanders |
| Grand Canyon Antelopes | Grand Canyon Lopes | UMKC Kangaroos | Kansas City Roos |
| GW Revolutionaries | George Washington Revolutionaries | IUPUI Jaguars | IU Indianapolis Jaguars |
| LIU Sharks | Long Island University Sharks | Long Beach St 49ers | Long Beach State Beach |

## Appendix B: reproduction

Files are in `research/claude_architect/reports/CLA-044_scripts/` (see its `README.md`).

```
cat data/cbb/summaries/*.json | jq -c -f q01_extract_game.jq > games_2027.jsonl      # 2,757 rows
jq -s -c -f q02_enrich.jq games_2027.jsonl > analysis_2027.jsonl                      # 2,757 rows
```

Every table is a `group_by` over `analysis_2027.jsonl` with these filters:

| Table | Row filter | Key fields |
|---|---|---|
| §3 | `.d1 and .p_fav != null` | `p_fav` (proportional), `p_fav_pow`, `p_fav_add`, `q_fav`, `fav_won` |
| §4, §5.1, §5.4, §6.4, §7 | `.lined and .d1` | `sp_fav`, `fav_margin`, `ats_h`, `ou`, `tot_resid`, `sp_h_open`, `tot_open`, `rest_h`, `rest_a`, `tz_a` |
| §5.2, §5.3 | above, plus `.n_h >= 4 and .n_a >= 4 and .pace40 != null` | `n_hat`, `tempo_h`, `tempo_a`, `pace40` |
| §6 | `.d1 and .p_fav >= 0.85` | `fav_tier`, `dog_tier`, `fav_site`, `day`, `conf_game` |

Golden numbers for a re-run: 2,233 lined D1 games; 2,065 with a moneyline; favourites covered 1,059; overs 1,108; margin residual SD 11.74; total residual SD 16.75; 753 favourites at power p ≥ 0.85 with 40 losses; 118 overtime games.
