# CLA-921: Walk-Forward Validation, Penalty and power-play value (pass 4)

- **Worker:** Claude Architect, worker 8 (Devon built the passes, Maya's red-team notes are in section 11)
- **Written:** Wednesday, December 30, 2026, 4:55 to about 5:45 AM PT
- **Catalog row:** NHL-07 in `research/discovery/niche_micro_stats_catalog.md` (Evolving-Hockey `PPO_GAR`, `SHD_GAR`, `Pens_GAR`, `Take_GAR`, `Draw_GAR`)
- **Status:** research, spec and prototype only. No bet, RFQ, production edit, daemon action, commit or push. No SQLite database or `-wal`/`-shm` file was opened. Every outcome used is from a game played on or before December 26, 2026; the Dec 27+ holdout stays sealed.
- **Tooling:** Python and DuckDB are refused in this runner. Every number marked [M] was computed in this session with inline `jq`; [R] marks a number carried from an earlier report. No heavy compute was needed (each pass ran in seconds), so nothing was sent to Runpod or Agent37.
- **Earlier NHL-07 briefs:** CLA-155 (walk-forward), CLA-245 (prototype), CLA-340 (leg rules), CLA-434 (post-mortem), CLA-526 (cross-sport), CLA-619 (live and sharp). All six rejected the family. This is the seventh look.

---

## 1. Verdict

**REJECT. Nothing is promoted.** About 200 cells were scored in this pass and none comes near the forward t of 3.0 that promotion requires. Penalty and power-play value does not improve the realized hit rate or calibration of 90%+ legs, NO ceilings, tail-total boosters or Dabble legs, and there is no NHL protected floor to apply it to.

What this pass adds that the first six did not have:

1. **The vendor file itself was scored for the first time.** Earlier briefs built an as-of twin because the vendor snapshot could not be backtested. The Dec 26 snapshot was captured at 9:25 AM PT, five and a half hours before that day's first puck drop (3:00 PM PT, 11 games), so it is leak-free for the Dec 26 slate. On 281 Kalshi NO points legs that day, no vendor field sorts hit rate against the mid (largest |z| 1.77 in 36 tercile cells), and the one visible lean runs the wrong way for a veto: the top third by `PPO_GAR` per game hit **89.4% against an 83.0c mid**. [M]
2. **Even with the answer leaked in, the vendor fields lose to the mid.** Applying the Dec 26 snapshot to Dec 3–21 legs gives the feature knowledge of those games. It still made Brier worse than the raw mid in all 32 field-by-band cells (8 vendor fields, 4 price bands, 1,604 out-of-fold legs). [M]
3. **The vendor power-play value is a results counter.** Between the Dec 26 and Dec 27 snapshots the fields correlate 0.995. A skater's `PPO_GAR` rose 0.19 per power-play point scored on Dec 26 and fell 0.017 with none (r 0.54, 365 skaters). It records what happened; it does not forecast. [M]
4. **Mid-offset walk-forward on the as-of twin: null.** 11 power-play and penalty features, 4 price bands, 1,589 out-of-fold NO legs on 11 test dates. Best cell: team power-play chances at 85–90c, Brier better by 0.00126 with t −1.31. At 90c+ the best is 0.00002 (t −0.09). The quote-width control does better (t −2.06), and 38 of the 44 power-play cells are worse than the mid, as the random placebo is. [M]
5. **Boosters: null and slightly harmful.** Against a DraftKings-implied Poisson baseline, expected power-play goals made the team 6+ goal forecast worse (t +2.34 on 302 out-of-fold team-games) and did nothing for 9+ and 10+ goal games. [M]
6. **Dabble flag S1 stays in shadow.** Measured against the criteria CLA-155 set in advance, it now has enough legs (157 flagged, 258 unflagged) but the gap is +7.1 pp with z 1.15, short of the +8 pp and z 2.0 it needs, and above the +4 pp at which it would be retired. Its only forward day (Dec 26) ran the wrong way. [M]
7. **Same-team dependence is real, and it is not specific to the power-play unit.** NO 2+ points legs on teammates are positively dependent in every class and both halves (residual correlation 0.23 for two power-play regulars, 0.13 mixed, 0.11 neither). The existing exposure rule should be read as a team cap. [M]

**Recommendation:** close NHL-07 as a pre-bet input and do not queue a pass 5 until two things exist: released Dec 27+ outcomes, and at least 40 vendor snapshot dates that were each captured before the first puck drop. No stake changes; every shadow row carries `stake_usd: 0`.

---

## 2. Scope, standing rules and method

- **Sports.** NHL-07 is an NHL feed. The other five core sports (NBA, NFL, NCAAB, NCAAF, MLB) have no power-play construct; their whistle and foul analogues were tested in CLA-526 and closed [R]. Nothing outside the six core sports appears here.
- **Standing rules kept.** Every Kalshi parlay keeps Protected Picks enabled and `*PROT` stays mandatory on every YES player prop. Dabble slips are exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player; nothing here is a reason to take a tighter rung. Hit probability and calibration rank above quote value. Stakes are in dollars.
- **Timing.** Every feature for a game uses only games on strictly earlier dates. Every coefficient, cut and base rate for a test date comes only from earlier dates. The price is the Kalshi mid 30 minutes before the scheduled start.
- **Holdout.** No Dec 27+ outcome was read. Vendor snapshots dated Dec 28 and Dec 29 aggregate sealed games and were not opened. The Dec 27 snapshot was captured at 6:57 AM PT on Dec 27 and so holds games through Dec 26 only; it was read for the day-over-day comparison in section 5.3.

### 2.1 Data

| Source | Rows | Use |
|---|---:|---|
| `CLA-916_scripts/nhl916.jsonl` | 2,400 graded `KXNHLPTS` legs, 15 dates Dec 3–26 | Mid 30 min before start, bid, ask, width, outcome |
| `CLA-619_scripts/n619.jsonl` | 14,215 skater-games, Oct 20–Dec 26 | As-of power-play and penalty features from CLA-340 (`pp1`, `open`, `tppc`, `xppg`, `ptr`, `pdr` and others) |
| `data/_guardian_paid_feeds/evolving_hockey/2026-12-26/` | 759 skaters | Vendor values, captured 9:25 AM PT Dec 26 |
| `…/evolving_hockey/2026-12-27/` | 761 skaters | Vendor values, captured 6:57 AM PT Dec 27 |
| `CLA-619_scripts/esp619.jsonl` | 317 games before Dec 27 | DraftKings closing total and moneyline, penalties, goals by strength |
| `data/iteration/dabble_2026-12-29/dabble_ledger.csv` | 562 distinct graded NHL legs dated before Dec 27 | Dabble check |

Joins: 2,356 of 2,400 Kalshi legs (98.2%) matched a feature row by team, first initial, surname and date; 2,295 of them are NO legs. The misses are players with no eligible feature row on that date (under 10 earlier games, in most cases) or a name that does not reduce to the same key. 546 of 562 Dabble legs matched. [M]

Extracts that earlier NHL-07 briefs used (`legs150`, `kl150`, `elig340`, the NHL API play-by-play folder) are no longer on disk, so this pass rebuilt its panel from the surviving files above.

### 2.2 Walk-forward estimator

For a test date, with `m` the mid and `z` the feature standardized on earlier dates only:

- coefficient `b = Σ z(y − m) / (Σ z² m(1 − m) + 1)` over all earlier legs in the band (one Newton step from zero with a unit ridge);
- prediction `q = logistic(logit(m) + b·z)`;
- score `Brier(q) − Brier(m)`, summed by date, with a standard error clustered by date.

The first four dates seed the fit. Test dates: Dec 7, 8, 9, 10, 11, 12, 16, 17, 18, 21 and 26. Negative numbers mean the feature beat the mid. Brier differences are shown in units of 0.0001.

---

## 3. Test 1: as-of twin against the mid

Panel: 2,295 NO legs, hit 83.1% against an 82.0c mid. [M]

### 3.1 Calibration of the mid (all NO legs)

| Mid band | Legs | Hit % | Mid | Hit − mid (pp) | z (mid-implied variance) | Brier |
|---|---:|---:|---:|---:|---:|---:|
| under 70c | 277 | 64.6 | 64.5 | +0.1 | 0.03 | 0.2275 |
| 70–80c | 533 | 74.7 | 74.9 | −0.2 | −0.12 | 0.1880 |
| 80–85c | 414 | 87.9 | 82.5 | +5.4 | 2.89 | 0.1096 |
| 85–90c | 543 | 87.3 | 87.5 | −0.2 | −0.13 | 0.1107 |
| 90–95c | 495 | 92.9 | 92.0 | +0.9 | 0.74 | 0.0662 |
| 95c+ | 33 | 100.0 | 95.7 | +4.3 | 1.22 | 0.0019 |

The mid is calibrated in five of six bands. The 80–85c excess does not survive date clustering as a rule: legs on a slate move together (section 3.4), so the z shown overstates it.

### 3.2 Walk-forward by feature and band

Brier(feature) − Brier(mid), units of 0.0001, with date-clustered t. Out-of-fold legs: all 1,589, 90c+ 353, 85–90c 370, under 85c 866. [M]

| Feature (as of the game) | All | 90c+ | 85–90c | Under 85c |
|---|---:|---:|---:|---:|
| `pp1`, chance of a power-play point | +2.1 (1.23) | −0.2 (−0.09) | +0.4 (0.07) | +2.5 (1.35) |
| `ppr`, power-play points per game | +1.8 (1.24) | −0.1 (−0.07) | +0.1 (0.02) | +2.2 (1.45) |
| `sh`, share of points on the power play | +2.9 (1.74) | +0.4 (0.28) | +1.2 (0.30) | +4.4 (1.98) |
| `r`, points per game | +1.4 (0.68) | +0.8 (0.56) | +0.4 (0.08) | +1.9 (0.80) |
| `orel`, opponent penalties vs league | +11.3 (1.17) | +8.0 (0.53) | +12.4 (1.70) | +13.0 (1.00) |
| `open`, opponent penalties per game | +9.0 (0.97) | +2.5 (0.19) | +11.1 (1.69) | +9.8 (0.77) |
| `opkc`, opponent penalty-kill rate | +6.3 (0.89) | +3.9 (1.24) | +7.0 (0.85) | +10.8 (0.95) |
| `tppc`, own team power-play chances | −2.2 (−1.13) | +0.6 (0.99) | −12.6 (−1.31) | +0.7 (0.51) |
| `xppg`, expected power-play goals | +4.7 (0.76) | +4.5 (1.23) | +5.3 (1.53) | +11.9 (0.94) |
| `ptr`, player penalties taken | −2.2 (−0.91) | +3.5 (1.47) | +4.0 (2.26) | −5.2 (−1.24) |
| `pdr`, player penalties drawn | +1.1 (1.16) | +0.9 (1.09) | +9.3 (2.17) | +2.7 (0.89) |
| *Control:* quote width | +0.5 (1.73) | +0.5 (0.37) | −13.1 (−2.06) | +0.8 (2.43) |
| *Control:* production model minus mid | +2.5 (1.51) | +1.9 (0.91) | +1.9 (0.94) | +8.2 (1.37) |
| *Control:* random placebo | +2.3 (0.62) | +1.2 (0.15) | +3.5 (0.52) | +4.7 (0.66) |
| *Control:* intercept only | +1.1 (0.42) | +3.5 (0.69) | +15.4 (2.47) | +1.4 (0.42) |

Reading:

- Of 44 power-play cells, 6 are negative and the strongest is t −1.31. With 44 tries, a best t near −2 is what chance alone produces. Two cells are worse than the mid at t above +2.
- At 90c+, the band that matters for ticket legs, the best gain is 0.00002 of Brier.
- The width control produces a larger gain (85–90c, t −2.06) than any power-play feature, which matches the known width effect [R, CLA-781].
- The opponent-penalty coefficient was negative in **11 of 11 folds** (more opponent penalties, lower NO hit rate than the mid implies). That is the mechanical sign CLA-155 reported. Applying it still cost 0.0009 to 0.0011 of Brier out of fold. A stable sign in an expanding fit is not evidence: the placebo's coefficient was positive in 11 of 11 folds too.

### 3.3 Frozen cut from CLA-434 (`pp1` above 0.20) by band and period

Hit minus mid in pp; period A is Dec 3–10, period B is Dec 11–26. [M]

| Band | Period | Exposed: legs, hit, mid, gap | Other: legs, hit, mid, gap |
|---|---|---|---|
| 90c+ | A | 75, 88.0, 92.2, **−4.2** | 221, 91.9, 92.1, −0.2 |
| 90c+ | B | 57, 96.5, 92.7, **+3.8** | 175, 96.6, 92.4, +4.2 |
| 85–90c | A | 72, 87.5, 87.3, +0.2 | 230, 84.8, 87.5, −2.7 |
| 85–90c | B | 55, 96.4, 87.2, +9.1 | 186, 87.6, 87.5, +0.1 |
| under 85c | A | 277, 75.8, 75.7, +0.1 | 394, 75.1, 74.7, +0.4 |
| under 85c | B | 227, 79.7, 75.4, +4.4 | 326, 77.9, 74.9, +3.0 |

At 90c+ the exposed group looked like a veto in period A (−4.2) and matched the rest in period B (+3.8 against +4.2). Date-clustered contrast, exposed minus other, at 90c+: −2.5 ± 2.1 pp overall, −3.9 ± 3.0 in A, −0.4 ± 2.2 in B. Across all NO legs: +1.1 ± 2.0. No veto.

### 3.4 The 90c+ NO legs by date

| Date | Legs | Hit % | Mid | Gap (pp) |
|---|---:|---:|---:|---:|
| Dec 3 | 62 | 90.3 | 92.3 | −2.0 |
| Dec 4 | 22 | 90.9 | 91.5 | −0.6 |
| Dec 5 | 56 | 96.4 | 92.3 | +4.2 |
| Dec 6 | 35 | 85.7 | 92.0 | −6.3 |
| Dec 7 | 11 | 90.9 | 92.6 | −1.7 |
| Dec 8 | 40 | 85.0 | 91.9 | −6.9 |
| Dec 9 | 7 | 71.4 | 91.5 | −20.1 |
| Dec 10 | 63 | 95.2 | 92.1 | +3.2 |
| Dec 11 | 22 | 95.5 | 91.5 | +3.9 |
| Dec 12 | 52 | 90.4 | 92.0 | −1.6 |
| Dec 16 | 17 | 100.0 | 92.1 | +7.9 |
| Dec 17 | 34 | 100.0 | 92.5 | +7.5 |
| Dec 18 | 12 | 100.0 | 92.6 | +7.4 |
| Dec 21 | 21 | 95.2 | 93.0 | +2.2 |
| Dec 26 | 74 | 98.6 | 92.9 | +5.7 |

The slate effect is larger than any feature effect in this report: five straight dates above the mid at the end (Dec 16–26), four straight below it from Dec 6 to Dec 9. Any split that happens to load on late dates will look like an edge. This is why every contrast here is clustered by date.

---

## 4. YES floors and protected floors

- **No NHL protected series exists.** In the newest candidate pool on disk (`data/prewarm_pool/latest_pool.json`) every NHL ticker is a game-line series: 48 `KXNHLTEAMTOTAL`, 25 `KXNHLSPREAD`, 6 `KXNHLTOTAL` and 1 `KXNHLGAME` mentions. There is no NHL player series and no `*PROT` series. Under the standing orders no NHL YES player prop can be placed, so there is no protected floor for this feature to improve. [M]
- **History only:** 61 graded YES 1+ point legs. Power-play regulars (`pp1` above 0.20): 50 legs, hit 82.0% against a 73.4c mid, +8.6 pp, z 1.38. Others: 11 legs, 36.4% against 50.8c. Only one of the 61 was priced at 85c or more. The sign matches CLA-155's second shadow log, the sample cannot confirm it, and it is not placeable. [M]
- **Protected floors in the other five sports** are outside this feed. CLA-526 tested the nearest analogues (NBA free-throw environment, NCAAB bonus, NCAAF penalties, MLB walks) and found them priced [R].

---

## 5. Test 2: the vendor file

### 5.1 Leak arm: Dec 26 snapshot applied to every date

The snapshot includes every game from Dec 3 to Dec 21, so on those dates the feature has seen the outcome. That bias favours the feature. Only the Dec 26 fold is honest. 2,322 NO legs matched a vendor row; 1,604 are out of fold. Fields are divided by games played. [M]

| Vendor field (per game) | All | 90c+ | 85–90c | Under 85c | Dec 26 fold only (281 legs) |
|---|---:|---:|---:|---:|---:|
| `PPO_GAR` | +2.8 (0.54) | +1.6 (0.21) | +0.6 (0.81) | +5.5 (0.64) | +4.2 |
| `SHD_GAR` | +1.5 (1.52) | +15.7 (1.07) | +2.4 (1.24) | +2.5 (0.68) | −0.5 |
| `Pens_GAR` | +1.6 (1.22) | +1.0 (1.07) | +16.0 (1.61) | +9.7 (1.33) | +0.7 |
| `Take_GAR` | +0.2 (0.16) | +3.3 (1.27) | +5.3 (0.75) | +1.8 (1.15) | −0.3 |
| `Draw_GAR` | +2.0 (0.69) | +1.1 (0.90) | +14.7 (1.87) | +11.0 (0.92) | +0.9 |
| `PPO + SHD + Pens` | +2.9 (0.77) | +2.4 (0.69) | +1.4 (0.59) | +9.7 (0.86) | +3.8 |
| `PPO_GAR` season total | +3.5 (0.63) | +2.0 (0.30) | +0.7 (0.46) | +7.5 (0.69) | +6.2 |
| `Pens_GAR` season total | +1.3 (1.27) | +0.7 (0.78) | +13.3 (1.32) | +7.8 (1.28) | +0.1 |
| *Control:* `EVO_GAR` (even strength) | −4.4 (−0.52) | +17.8 (2.48) | +2.5 (0.49) | −10.4 (−0.72) | −2.7 |

All 32 NHL-07 cells are positive: the vendor value loses to the mid in every band even when it has seen the answer. The `PPO_GAR` coefficient had the leak's sign in all 11 folds (higher value, lower NO hit rate) and still earned nothing. On the honest Dec 26 fold (last column) the best NHL-07 cell is −0.00005 (`SHD_GAR`), which is nothing.

### 5.2 Honest forward day: Dec 26, pre-game snapshot

281 NO legs in 11 games; the slate hit 84.0% against an 82.2c mid. Thirds are ranked within the slate. [M]

| Vendor field (per game) | Low third: hit, mid, gap | Middle third | High third |
|---|---|---|---|
| `PPO_GAR` (cuts 0 and 0.034) | 80.6, 82.3, −1.7 | 81.9, 81.2, +0.7 | **89.4, 83.0, +6.4** (z 1.69) |
| `Pens_GAR` | 84.9, 83.1, +1.8 | 88.3, 81.4, +6.9 (z 1.77) | 78.7, 82.0, −3.3 |
| `SHD_GAR` | 84.9, 82.2, +2.7 | 79.8, 82.1, −2.3 | 87.2, 82.2, +5.0 |
| `PPO + SHD + Pens` | 86.0, 82.4, +3.6 | 79.8, 81.5, −1.7 | 86.2, 82.6, +3.6 |
| `Take_GAR` | 84.9, 82.5, +2.4 | 86.2, 81.6, +4.5 | 80.9, 82.4, −1.5 |
| `Draw_GAR` | 86.0, 83.2, +2.9 | 80.9, 80.7, +0.1 | 85.1, 82.6, +2.5 |

Each cell holds 93 or 94 legs. At 85c and above (132 legs, 94.7% against 90.7c): `PPO_GAR` thirds ran +2.7, +4.0, +5.5. At 90c and above 74 of 75 legs won, 25 of 25 in the top `PPO_GAR` third.

The "blow-up veto" the catalog had in mind would cut NO legs on high power-play-value skaters. On the only leak-free day those legs were the best group on the slate. CLA-434 saw the same on placed legs (`pp1` at 0.20 or more: +3.2 ± 3.1 over the ask) [R]. One slate cannot prove the reverse, so the reading is: no veto, no boost.

### 5.3 What one slate does to the vendor numbers

Dec 26 snapshot against Dec 27 snapshot, 759 skaters in both. [M]

| Quantity | Value |
|---|---:|
| Correlation, `PPO_GAR` Dec 26 vs Dec 27 | 0.995 |
| Correlation, `Pens_GAR` / `SHD_GAR` | 0.993 / 0.993 |
| Skaters who played Dec 26 | 390 |
| Mean absolute change in `PPO_GAR`, played | 0.066 goals (38% changed) |
| Mean absolute change, did not play | 0.009 goals (7.6% changed) |
| Change in `PPO_GAR` vs power-play points on Dec 26 | r 0.54 (365 skaters) |
| Mean change with 0 / 1 power-play points | −0.017 (328) / +0.194 (36) |
| Spread of `PPO_GAR` across skaters (SD) | 0.90 goals |

`PPO_GAR` is a running total of power-play scoring above replacement. One power-play point moves it by about a fifth of a standard deviation, and 7.6% of idle skaters were revised anyway. As a pre-game input it is a noisier copy of the points-rate the ask already carries (CLA-155: the ask moves 13c across thirds of that rate [R]).

**Vintage rule that follows:** a vendor snapshot is usable for a slate only if its manifest `captured_at_utc` is earlier than that slate's first scheduled start. Four snapshot dates exist (Dec 26 to Dec 29). Only Dec 26 has released outcomes.

---

## 6. Boosters: team totals and tail totals

The live NHL pool is now mostly team totals and spreads, so the booster test was run on team 6+ goal games (the NO Over 5.5 team-total leg) as well as game totals.

- **Baseline.** Game mean from the DraftKings closing total and de-vigged over price (Poisson, solved by bisection). Team split from the de-vigged closing moneyline: difference = √mean × logit(p) / 1.65. Team 6+ = Poisson tail of the team mean.
- **Baseline calibration, 317 games:** team 6+ predicted 11.0%, realized 10.3%; 9+ goal games predicted 19.8%, realized 20.2%; 10+ predicted 11.6%, realized 9.1%. ESPN final scores include the shootout goal. [M]
- **Features, as of the game** (built from the same table, both teams with at least 5 earlier games in it): expected chances `xch` = mean of own power-play chances and opponent times short-handed (each shrunk with 10 games at the league rate); `conv` and `kill` = power-play goals per chance for and against (shrunk with 20 chances); `xppg = xch × conv × kill / league conversion`; `stv` = power-play goals for minus against per game.
- **Walk-forward:** expanding by date from the 13th eligible date, with a fitted intercept; the score is the feature-plus-intercept model against intercept only.

| Target | Out-of-fold rows, dates | Feature | Brier diff ×0.0001 (t) |
|---|---|---|---:|
| Team 6+ goals (50 events in 460) | 302, 20 | `xppg` | **+11.2 (2.34)** |
| | | `xch` | +3.0 (0.63) |
| | | `conv` | +9.5 (1.42) |
| | | `kill` | +2.0 (0.61) |
| | | `stv` | +7.4 (1.51) |
| | | placebo | +2.6 (0.83) |
| Game 9+ goals (44 in 230) | 151, 20 | both teams' `xppg` | −0.7 (−0.03) |
| | | both teams' `xch` | +14.2 (0.82) |
| | | placebo | +20.1 (0.87) |
| Game 10+ goals (23 in 230) | 151, 20 | both teams' `xppg` | +8.6 (0.68) |
| | | both teams' `xch` | +6.0 (0.89) |
| | | placebo | +2.0 (0.33) |

Thirds of `xppg`, realized against baseline [M]:

| Target | Low third | Middle third | High third |
|---|---|---|---|
| Team 6+ (153 / 153 / 154 team-games) | 11.1% vs 8.9% | 6.5% vs 10.8% | 14.9% vs 13.1% |
| Game 9+ (76 / 77 / 77 games) | 22.4% vs 17.9% | 13.0% vs 19.4% | 22.1% vs 21.7% |
| Game 10+ | 11.8% vs 10.3% | 9.1% vs 11.3% | 9.1% vs 13.0% |

No gradient in any row. Expected power-play goals made the team 6+ forecast worse than intercept only. This agrees with CLA-340 (tail totals flat across expected power-play goals) and CLA-339 (null against the DraftKings close) [R]. **No booster rule.** The baseline itself is a usable fair-value check for NO Over 5.5 team-total legs: an average 11% chance of 6+, so a fair NO price near 0.89 that moves with the team mean.

Limit: the ESPN table holds 317 of the season's games, so the as-of team rates are built from a sample of each team's schedule. That adds noise but no look-ahead.

---

## 7. Dabble 16-leg accuracy

415 distinct graded Less legs on points, assists, shots on goal and goals, 32 dates from Oct 28 to Dec 26. S1 is CLA-155's flag: a Less leg against an opponent averaging under 2.92 power-play-creating penalties per game. [M]

| Cut | Flagged: legs, hit | Unflagged: legs, hit | Gap (pp) | SE | z |
|---|---|---|---:|---:|---:|
| All dates, raw | 157, 72.6% | 258, 65.5% | +7.1 | 6.2 | 1.15 |
| All dates, market-and-line adjusted | 157 | 258 | +8.7 | 5.3 | 1.65 |
| Through Dec 17 (the window CLA-155 saw), raw | 143, 75.5% | 253, 65.6% | +9.9 | 5.8 | 1.70 |
| Dec 26 (the only forward day) | 14, 42.9% | 5, 60.0% | −17.1 | one date | n/a |
| Oct 28–Dec 3, adjusted | 96 | 199 | +6.5 | 6.1 | 1.07 |
| Dec 4–Dec 26, adjusted | 61 | 59 | +14.6 | 9.0 | 1.63 |
| Points only | 34, 73.5% | 49, 44.9% | +28.6 | 11.9 | 2.41 |
| Assists only | 59, 81.4% | 88, 78.4% | +2.9 | 7.3 | 0.41 |
| Shots on goal only | 57, 59.6% | 93, 54.8% | +4.8 | 8.1 | 0.59 |
| As-of version (cut = lowest third of earlier legs, residual vs earlier market means) | 138 | 180 | +12.1 | 5.4 | 2.25 |

Against the criteria CLA-155 wrote before seeing this data:

| Criterion | Needed | Now | Met |
|---|---|---|---|
| Sample | 150+ flagged and 150+ unflagged | 157 and 258 | yes |
| Gap and significance | +8 pp or more, z 2.0 or more | +7.1 pp, z 1.15 | no |
| Same sign in both periods (Oct 28–Dec 3, Dec 4–26) | yes | +6.5 and +14.6 | yes |
| Kalshi NO points legs, low third minus high third of hit − ask | +3 pp or more on 4,000+ legs | +0.7 pp on 2,295 legs | no |
| Retire if | under +4 pp after 150 flagged | +7.1 pp | not retired |

On Kalshi NO legs the same flag gives +2.7 ± 2.9 pp (z 0.96, date-clustered), +4.4 ± 4.0 in period A and −0.5 ± 3.6 in period B; 9 of 15 dates positive. Most of the Dabble gap sits in 83 points legs. The as-of version reaches z 2.25, which is the best number in this report and still short of 3.0, and nearly all of its legs come from the window that suggested the flag in the first place (Dec 26 is the only later date).

**Decision:** S1 stays a logged shadow tag. It does not choose or reorder any of the 16 legs.

---

## 8. Combo multiplier efficiency: same-team pairs

All pairs of NO 2+ points legs on different skaters of the same team in the same game. "Exposed" means `pp1` above 0.20. Co-miss expectation is the product of (1 − mid). [M]

| Pair class | Pairs (games) | Co-misses: seen / expected | Ratio | Both hit: seen / product | Residual correlation |
|---|---|---|---:|---|---:|
| Both exposed | 603 (100) | 48 / 34.8 | 1.38 | 68.8% / 58.1% | 0.227 |
| One exposed | 2,410 (107) | 106 / 73.9 | 1.43 | 70.3% / 66.4% | 0.132 |
| Neither | 3,017 (109) | 87 / 57.2 | 1.52 | 77.4% / 74.5% | 0.105 |

By period (A = Dec 3–10, B = Dec 11–26), residual correlation: both exposed 0.309 then 0.141; one exposed 0.164 then 0.096; neither 0.117 then 0.088.

- CLA-340's same-unit figure (0.21) is reproduced on mids (0.227) and keeps its sign in both periods.
- Teammates with no power-play role are also dependent (0.105), and their co-miss ratio (1.52) is as high as the exposed pairs' (1.38). The dependence is a team-scoring-night effect; the power-play unit adds roughly 0.05 to 0.19 of correlation on top.
- For a parlay this cuts both ways: correlated legs hit together more often than the product of their prices (both-hit 68.8% against 58.1%), and they also miss together. Stacking them does not lower the chance that the ticket survives those legs; it concentrates the ticket on one team's scoring night.

**Rule text (unchanged in effect, wider in wording):** treat any two NO points legs on the same team as one exposure unit for the per-team cap, whether or not they share a power-play unit. If the cap is reached, switch to a skater on another team; never tighten the rung.

---

## 9. What each leg class gets

| Leg class | Finding | Action |
|---|---|---|
| 90%+ legs (Kalshi NO points, 528 legs) | Best feature gain 0.00002 of Brier; exposed-minus-other gap −2.5 ± 2.1 pp and it flips between periods | None |
| Protected star floors | No NHL `*PROT` series exists; 61 historical YES legs cannot test anything | None |
| NO ceilings | Vendor and twin both null; top `PPO_GAR` third ran above the mid on the forward day. Player NO ceiling traps remain off the menu under the standing orders | None |
| Right-tail breakouts | Not forecastable from this feed: vendor value is a results counter (section 5.3); pre-game forecast of power-play goals r 0.05 [R] | Post-mortem tag only |
| Tail-total and team-total boosters | Expected power-play goals worsens team 6+ (t +2.34), flat on 9+ and 10+ | None; baseline fair value noted |
| Dabble 16-leg | S1 +7.1 pp, z 1.15; forward day wrong sign | Shadow tag |
| Combo multiplier efficiency | Same-team NO pairs dependent in every class | Team-level exposure unit |
| Pre-bet audit | Vintage rule for vendor snapshots | Add to audit checklist |
| Post-mortem | CLA-434's mechanism tag stays the right tool [R] | No change |

---

## 10. Implementable output

### 10.1 Feature definitions (exact)

- `mid_tm30`: Kalshi (bid + ask) / 2 from the last quote at or before start − 30 minutes.
- `pp1_asof`, `opp_pen_pg_asof` (`open`), `team_ppc_asof` (`tppc`): as defined in CLA-340, strictly earlier dates, eligibility 10 earlier games for player, team and opponent.
- `vendor_ok`: `captured_at_utc` of the snapshot manifest < first scheduled start of the slate.
- `ppo_gar_pg`, `pens_gar_pg`, `shd_gar_pg`: vendor field ÷ vendor `GP`, only when `vendor_ok`.
- `xppg_team`: section 6 definition.
- `team6_base`: Poisson tail at 6 of the team mean from the closing total and moneyline (section 6).
- `s1_dabble_less_low_pen`: Dabble Less leg on points, assists, shots on goal or goals with `opp_pen_pg_asof` < 2.92.
- `same_team_unit`: count of other NO points legs on the same team in the ticket.

### 10.2 Shadow stage (pseudocode; no stage changes a probability)

```python
SCHEMA = "cla921.nhl07.wf4.v1"

def shadow_row(leg, feats, vendor, slate_first_start_utc, ticket_legs):
    vendor_ok = vendor is not None and vendor.captured_at_utc < slate_first_start_utc
    gp = vendor.gp if vendor_ok and vendor.gp > 0 else None
    same_team = sum(1 for o in ticket_legs
                    if o.id != leg.id and o.sport == "nhl" and o.team == leg.team
                    and o.market == "points" and o.side == "no")
    return {
        "schema": SCHEMA,
        "leg_id": leg.id, "book": leg.book, "slate_date": leg.slate_date,
        "series": leg.series, "side": leg.side, "thr": leg.thr,
        "mid_tm30": leg.mid_tm30, "width_c": leg.width_c,
        "p_shadow": leg.mid_tm30,              # no shift: the mid stays the leg probability
        "pp1_asof": feats.pp1, "opp_pen_pg_asof": feats.open, "team_ppc_asof": feats.tppc,
        "vendor_snapshot_date": vendor.snapshot_date if vendor else None,
        "vendor_ok": vendor_ok,
        "ppo_gar_pg": vendor.ppo / gp if gp else None,
        "pens_gar_pg": vendor.pens / gp if gp else None,
        "shd_gar_pg": vendor.shd / gp if gp else None,
        "tags": [t for t, on in [
            ("S1_DABBLE_LESS_LOW_PEN", leg.book == "dabble" and leg.side == "less"
                 and leg.market in ("points", "assists", "shots_on_goal", "goals")
                 and feats.open is not None and feats.open < 2.92),
            ("SAME_TEAM_UNIT", same_team >= 1),
            ("PP_UNIT_PAIR", same_team >= 1 and feats.pp1 is not None and feats.pp1 > 0.20),
        ] if on],
        "same_team_unit": same_team,
        "action": "LOG_ONLY",
        "stake_usd": 0,
    }
```

This was not executed (Python is refused here). The `jq` programs that produced every table are in `CLA-921_scripts/README.md`.

### 10.3 Shadow-output schema `cla921.nhl07.wf4.v1`

| Field | Type | Note |
|---|---|---|
| `schema`, `leg_id`, `book`, `slate_date`, `series`, `side`, `thr` | string / number | identity |
| `mid_tm30`, `width_c`, `p_shadow` | number | `p_shadow` always equals `mid_tm30` |
| `pp1_asof`, `opp_pen_pg_asof`, `team_ppc_asof` | number or null | as-of twin |
| `vendor_snapshot_date`, `vendor_ok` | string, bool | vintage check |
| `ppo_gar_pg`, `pens_gar_pg`, `shd_gar_pg` | number or null | null unless `vendor_ok` |
| `tags`, `same_team_unit` | list, int | log only |
| `action` | string | always `LOG_ONLY` |
| `stake_usd` | number | always 0 |
| `outcome`, `graded_at_utc` | filled after settlement | only for released dates |

### 10.4 Promotion and retirement criteria

| Item | Promote when | Retire when |
|---|---|---|
| Any vendor field as a probability input | 40+ pre-game snapshot dates with released outcomes; out-of-fold Brier gain of 0.0005 or more at mid 85c+; date-clustered t of −3.0 or beyond; same sign in both halves; beats the placebo arm; Blaine signs off | Already rejected; reopen only when the 40 dates exist |
| As-of twin features | Same test on released Dec 27+ legs, 4,000+ NO legs | Rejected in seven briefs; no further passes |
| S1 Dabble tag | CLA-155 criteria unchanged: +8 pp with z 2.0 or more on 150+/150+, same sign in both halves, Kalshi check on 4,000+ legs; then forward t of 3.0 | Gap under +4 pp once 100 flagged legs exist on dates after Dec 26 |
| Team-level exposure unit | Not a probability change; adopt in the ticket lint when Blaine approves the wording | Residual correlation of same-team pairs under 0.05 on 3,000+ forward pairs |
| Booster use of `xppg` | None proposed | Rejected |

### 10.5 Multiple-testing ledger

`CLA-921_scripts/multiple_testing_ledger.jsonl` counts this pass: 60 twin walk-forward cells (44 feature, 16 control), 36 vendor walk-forward cells, 36 vendor forward-day cells, 12 booster arms, 28 bucket and contrast cells, 15 Dabble cells, 9 pair cells. About 200 in all, 0 promoted. The six earlier NHL-07 briefs logged their own counts; none of them promoted a cell either.

---

## 11. Red-team notes (Maya) and limits

1. **No new forward outcomes.** Every date here was visible to at least one earlier brief. The genuinely new evidence is the vendor file on Dec 26, the leak arm, the snapshot delta and the team 6+ target. The rest is a stricter re-test.
2. **One honest vendor day.** Section 5.2 is 281 legs in 11 games on a slate where NO legs won broadly (74 of 75 at 90c+). It rules out nothing by itself. The leak arm (section 5.1) is what makes the rejection firm: a feature that cannot beat the mid with the answer in hand will not do so without it.
3. **Join by name.** 1.8% of Kalshi legs and 2.9% of Dabble legs did not match and were dropped; all are low-game players.
4. **One-step estimator.** It is a single Newton step, not a full fit. CLA-913 found it gives the same signs as the full fit [R]. A full fit cannot rescue cells that sit at t between −1.3 and +2.5.
5. **Standard errors.** Tables that show a z from mid-implied variance (sections 3.1, 5.2) ignore slate clustering and overstate significance; the contrasts in sections 3.3 and 7 are date-clustered.
6. **Booster sample.** 50 team 6+ events and 23 ten-goal games are few. The test can show that the feature does not help; it cannot measure a small harm precisely.
7. **Dabble as-of z of 2.25** is the largest in the report. It rests on 138 flagged legs, market-mean residuals, and a window that overlaps the one that proposed the flag. It is logged in the ledger and not acted on.
8. **Placed legs were not re-joined.** CLA-434's placed-leg table is gone from disk. Its result (a power-play veto equals a placebo veto) stands on its own report [R].

---

## 12. Files

All under `research/claude_architect/reports/CLA-921_scripts/`:

| File | Content |
|---|---|
| `README.md` | Programs and golden values |
| `j921.jsonl` | 2,400 Kalshi NHL points legs with mid and as-of features |
| `jv921.jsonl` | Same, plus Dec 26 vendor values |
| `v26.jsonl`, `v27.jsonl` | Vendor skater snapshots as JSONL |
| `g921_raw.jsonl`, `g921.jsonl` | 317 games; 634 team-games with DraftKings-implied means and as-of power-play features |
| `dab921_raw.jsonl`, `dab921.jsonl` | 562 distinct graded Dabble NHL legs before Dec 27, joined to features |
| `res_T1_wf_mid_offset.jsonl`, `res_T1b_buckets.json`, `res_T1c_clustered_contrasts.json` | Sections 3 and 4 |
| `res_T2a_vendor_leak_arm.jsonl`, `res_T2b_vendor_dec26_cells.json`, `res_T3_vendor_delta.json` | Section 5 |
| `res_T4_boosters.json` | Section 6 |
| `res_T5_dabble_s1.json` | Section 7 |
| `res_T6_pairs.json` | Section 8 |
| `multiple_testing_ledger.jsonl` | Section 10.5 |
