# CLA-913 — Walk-Forward Validation: Opponent Free-Throw Drawing and CTG Usage (pass 4)

**Catalog row:** NBA-10 in `research/discovery/niche_micro_stats_catalog.md` ("Interact player foul rate with opponent FT rate. Use CTG usage to stabilize scoring floors.")
**Author:** Claude Architect, Worker 8. **Written:** 2026-12-30, about 4:25 to 5:00 AM PT.
**Status:** research and shadow specification only. No production file, database, daemon, order or RFQ was touched. No outcome for a game on or after December 27, 2026 was opened.
**Earlier briefs on this row:** CLA-147 (walk-forward), CLA-237 (prototype), CLA-332 (leg rules), CLA-426 (post-mortem), CLA-518 (cross-sport), CLA-611 (live and sharp). This pass does not repeat them. It adds three inputs that did not exist before and one test design that had not been run.

---

## 1. Verdict

| Item | Verdict | One-line reason |
|---|---|---|
| Opponent free-throw allowance as a probability input for points floors, ceilings or any 90%+ leg, now with a leak-free vendor prior (last season's Cleaning the Glass number) | **REJECT** (fourth time) | Expanding walk-forward with the pre-tip mid as offset: 0 of 120 arm-by-class cells beats the raw mid with t ≥ 1; 15 lose with t ≤ −2. |
| Vendor usage as a floor stabiliser | **REJECT as a probability shift** | Prior-season usage carries over (r 0.89 on 4,089 player-seasons), so it is a clean feature, and it still loses to the mid at 90%+ (YES −1.4e-4 Brier, t −1.4; NO −1.1e-4, t −3.0). |
| Player foul rate × opponent free-throw drawing | **REJECT** | Loses in 17 of 20 classes; pooled NO 90%+ t −2.4. |
| Current-season vendor snapshot joined to earlier games (the leak arm) | **DO NOT USE, and it does not even help** | With look-ahead built in, it still loses to the mid in 19 of 20 classes. The mid already holds whatever the vendor number knows. |
| Protected star floors (`*PROT` YES), 656 placed legs | **REJECT any free-throw or usage split; keep the 96c rule** | 96c+ went 77 of 77 in every usage band. Below 96c the deficit (−4.6 ± 1.9 points against the ask) is the same in low, mid and high usage and against stingy, average and soft opponents. |
| NO ceilings at 90%+ | **REJECT** | 2,280 out-of-fold legs; every arm negative; the opponent pattern runs opposite to the hypothesis. |
| Free-throw environment as a mean shift on totals, and on spreads | **REJECT** | Total minus close: +0.6 points per SD (t 0.6) on 344 games with the leak-free prior. Spread: t −0.1. |
| **New: over-tail veto for NO Over tail-total boosters** (`V913_ft_over_tail`) | **SHADOW ONLY, not promoted** | Games with a prior-season free-throw environment of +2 or more went 20+ points over the close 20.6% of the time (20 of 97) against 8.1% (20 of 247); z 3.3, same in both half-seasons, 18.7% vs 7.6% in regulation-only games. But the cut is post hoc, the as-of in-season index shows nothing, and no forward data exists. |
| Dabble 16-leg selection, combo multiplier efficiency | **NO CHANGE** | Picking 16 distinct players by any arm instead of by the mid: 180 to 187 hits of 195 against 185. |
| Daily vendor snapshots as a forward as-of source | **USE for shadow logging** | Snapshots now land daily. December 26 is the first slate scored with a vendor file captured before tip. |

Nothing here changes a stake, a gate or a ticket. The family is closed for player-prop probability shifts. One item goes to shadow at $0 (section 9) with promotion criteria fixed before any forward data (section 11).

---

## 2. What is new in this pass

| New input or test | What it makes possible | Earlier state |
|---|---|---|
| Cleaning the Glass history, 17 seasons (2009-10 to 2025-26), landed Dec 30 at 12:35 AM PT under `data/_guardian_paid_feeds/cleaning_the_glass/history/` | Season-to-season persistence of team free-throw rates and player usage; a vendor prior that is strictly earlier than every 2026-27 game | CLA-147 had one snapshot and marked it "do not use" because it leaked |
| Daily vendor snapshots Dec 26 to Dec 29 | A true as-of vendor feature for the Dec 26 slate; one-slate drift of the vendor numbers | One snapshot |
| December 26 slate in the tracker panel (952 legs, 8 games) | One forward date not seen by CLA-147, CLA-237, CLA-332 or CLA-611 | Panels ended Dec 25 |
| Expanding per-date walk-forward with the mid as offset, four markets, seven arms | The test the standing rules ask for: does the feature add anything to the price, chronologically | CLA-611 used one split (Dec 3–14 → Dec 15–25) on flagged cells; CLA-147's walk-forward was on box scores without a price |
| Prior-season index on game totals | All 344 games (the as-of twin needs 8 prior games and covered 220) | 220 games |

**Holdout handling.** The Dec 28 and Dec 29 vendor snapshots aggregate games from the sealed period, so their contents were not read (only the manifest timestamps). The Dec 27 snapshot was captured at 6:57 AM PT on Dec 27, before any Dec 27 tip, and holds results through Dec 26 only. ESPN summaries were filtered on header date before 2026-12-27T08:00Z; the two Dec 27 slate files in that folder were excluded.

**Tooling.** Python and DuckDB were refused in this worker session. Every number comes from inline `jq` programs listed in `CLA-913_scripts/README.md`. The Python in section 10 was **not executed**.

---

## 3. Data

| Dataset | Rows | Dates | Use |
|---|---|---|---|
| Tracker leg panel, `CLA-781_scripts/g781.jsonl` (NBA rows) | 15,095 settled legs; 14,553 with quote width ≤ 5c | 18 slates, Dec 3–26 | Hit rate against the pre-tip mid. Points 3,954, rebounds 4,283, assists 2,933, threes 3,925. YES floors 5,364, NO ceilings 9,731 |
| As-of twin features (CLA-147 build), carried in `CLA-611_scripts/j611b.jsonl` | joined to 12,652 legs | Dec 3–25 | Opponent allowance, free-throw dependence, fouls per 36, usage twin. Extended here from points legs to the same player-game's rebounds, assists and threes legs |
| Vendor snapshot Dec 26 (9:25 AM PT) and Dec 27 (6:57 AM PT) | 30 teams, 389 players | — | As-of feature for Dec 26; leak arm for Dec 3–25; one-slate drift |
| Vendor history 2025-26 | 30 teams, 534 player rows | prior season | Leak-free prior for every 2026-27 leg. Manifest records `garbage_time_filtered: true` |
| Vendor history, all 17 seasons | 479 team-season pairs, 4,089 player-season pairs | 2009-10 to 2025-26 | Persistence |
| Placed protected floors, `CLA-794_scripts/u794.jsonl` | 656 `*PROT` YES legs (points 140, rebounds 247, assists 116, threes 119, PRA 34) | Dec 21, 22, 23, 25, 26; 36 games | Protected floors against the ask |
| Placed total, team-total and spread legs, same file | 221 legs | 10 dates | Boosters against the ask |
| ESPN summaries, `data/raw/nba_v2/summary/` | 344 games with DraftKings closing total and spread | Oct 20 – Dec 25 slate | Totals, tails, spreads. About 75% of the season's games; none from the Dec 22, 23 or 26 slates |

Join quality: vendor current usage matched on 98.9% of legs, prior-season usage on 90.7% (rookies have none), opponent on 100%, as-of twin on 89.5% of Dec 3–25 legs. Kalshi player tokens drop name suffixes (Jr., II, III) and sometimes end in a position code; the key is team + first initial + surname letters.

The panel's decision quote is the last quote at or before tip minus 30 minutes. `m` is the mid of the leg's own side.

---

## 4. Feature definitions

All vendor "FT Rate" values are free throws made per 100 field-goal attempts. "Rel" means minus the league "Average" row of the same file.

| Feature | Definition | Source | Leak-free for |
|---|---|---|---|
| `opp_ft_allow_prior` | `DEFENSE: FT Rate` of the opponent, prior season final, rel | `history/<prior>/league_four_factors_*.csv` | every date |
| `opp_ft_draw_prior` | `OFFENSE: FT Rate` of the opponent, prior season final, rel | same | every date |
| `opp_ft_allow_asof`, `opp_ft_draw_asof` | same columns from the daily snapshot whose `captured_at_pt` precedes the slate's first tip | `<date>/league_four_factors_*.csv` | that slate only |
| `usage_prior` | `Usage`, minutes-weighted over the player's prior-season team rows | `history/<prior>/players_offensive_overview_*.csv` | every date |
| `usage_asof` | `Usage` from the daily snapshot | `<date>/players_offensive_overview_*.csv` | that slate only |
| `opp_ft_allow_twin` (`dfl`) | ln of (opponent FTA allowed / FGA allowed over strictly earlier games ÷ league) | CLA-147 build | every date |
| `ft_dep` | (ΣFTM / ΣPTS over the last 20 games) / 0.17 | CLA-147 build | every date |
| `pf36`, `usage_twin` | fouls per 36 and box-score usage over the last 20 games | CLA-147 build | every date |
| `ft_env_prior` (game) | OFF(home) + DEF(away) + OFF(away) + DEF(home) − 4 × Average, prior season | history | every date |
| `ft_env_twin` (game) | same four terms from expanding in-season FTA/FGA, both teams with 8+ prior games, ×100 | ESPN box | every date |

Model inputs are scaled by fixed constants chosen in advance (no data-dependent standardising): opponent rel ÷ 2, usage (u − 20) ÷ 6, twin log ratio ÷ 0.08, `ft_dep` − 1, foul matchup (`pf36` − 3) × twin opponent draw ÷ 0.08. Each is multiplied by +1 for a YES leg and −1 for a NO leg, so a positive coefficient always means "more whistle or more usage, more of the stat".

---

## 5. Do the vendor numbers persist? (history, new)

| Quantity | Pairs | r, season to next season | Slope | Notes |
|---|---:|---:|---:|---|
| Team defensive FT rate, rel | 479 | 0.54 | 0.53 | by pair 0.33 to 0.76; last five pairs 0.52 |
| Team offensive FT rate, rel | 479 | 0.51 | 0.50 | by pair 0.12 to 0.70; last five pairs 0.45 |
| Offence vs defence, same team-season | 479 | −0.03 | — | the two are unrelated, so the four-term game index has four independent parts |
| Player usage (500+ minutes both seasons) | 4,089 | 0.89 | 0.90 | SD of the year-to-year change 2.9 points against a cross-section SD of 6.0 |

Into the current season: 2025-26 final against the Dec 26, 2026 snapshot gives r 0.54 for both team rates (30 teams) and 0.88 for usage (248 players).

One slate of drift (Dec 26 → Dec 27 snapshot): team rates moved with SD 0.23 against a cross-section SD of 2.4; usage moved with SD 0.14 points. A snapshot one day stale costs nothing.

**Reading.** Usage is close to a fixed player trait, so last season's vendor usage is a legitimate prior from opening night. Team free-throw rates are half trait, half noise: a prior-season value should be shrunk by about half. The current-season cross-section SD (2.3 to 2.4) is wider than a full-season SD (1.7 for 2025-26, 1.9 to 2.1 pooled over 16 seasons), which is early-season noise, not signal. This answers the catalog's open question about the export filter for the history files (`garbage_time_filtered: true`); the daily manifests still do not record it.

---

## 6. Walk-forward against the mid

### 6.1 Design

- Legs: tight quotes only (width ≤ 5c), 14,553 legs. Test dates: slate 6 onward (Dec 8 to Dec 26, 13 dates, 12,217 out-of-fold legs). Training: every earlier date, same side and market.
- Baseline M0: the raw pre-tip mid.
- Arms (each adds to the mid's log-odds): A2 opponent allowance prior + prior × `ft_dep`; A3 the same with the as-of twin; A4 prior-season usage; A5 twin usage; A6 **leak arm** (Dec 26 vendor snapshot applied to Dec 3–25 legs); A7 foul matchup.
- Two estimators. *Fast:* mid fixed as offset, each coefficient = Σx(y − m) ÷ (Σx²m(1 − m) + 1) over training legs (one Fisher step with ridge 1). *Full:* 8 Newton steps with a free intercept and mid slope, ridge 1 on feature columns (728 fits). They agree on every sign that matters.
- Score: Brier(mid) − Brier(arm) in units of 1e-4, positive means the arm is better; t over the 13 per-date sums.

### 6.2 Result at 90%+ (fast estimator; gain in 1e-4 Brier, t in brackets)

| Class (mid ≥ 0.90) | Legs | Hit | Mid | A2 opp prior | A3 opp twin | A4 usage prior | A5 usage twin | A6 leak | A7 foul matchup |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Points YES | 123 | 89.4 | 91.7 | −3.4 (−1.0) | −0.5 (−0.1) | +1.8 (0.4) | +1.5 (0.3) | −5.3 (−0.5) | +1.1 (0.3) |
| Points NO | 554 | 93.1 | 93.1 | −3.1 (−1.6) | −0.6 (−1.1) | +0.1 (0.1) | −1.3 (−0.7) | −2.5 (−0.7) | −0.8 (−1.1) |
| Rebounds YES | 310 | 93.2 | 92.4 | +1.7 (0.9) | −3.9 (−1.1) | −1.3 (−1.8) | −1.9 (−1.2) | −1.2 (−0.9) | +1.0 (0.5) |
| Rebounds NO | 565 | 94.0 | 93.6 | +0.6 (0.3) | −1.6 (−1.5) | −0.3 (−0.2) | +0.3 (0.4) | −0.9 (−0.9) | −0.1 (−0.3) |
| Assists YES | 232 | 92.7 | 93.3 | −0.0 (−0.0) | −3.8 (−0.8) | −3.0 (−1.3) | −4.2 (−1.3) | −2.4 (−1.2) | −1.2 (−0.3) |
| Assists NO | 504 | 93.7 | 93.8 | −3.0 (−2.3) | +0.3 (0.3) | −2.9 (−2.4) | −7.2 (−2.0) | −6.7 (−2.6) | −2.0 (−1.4) |
| Threes YES | 126 | 90.5 | 91.7 | −3.8 (−0.5) | −0.5 (−0.1) | −1.8 (−0.6) | −1.7 (−0.4) | −4.1 (−1.0) | −9.6 (−1.9) |
| Threes NO | 657 | 94.7 | 93.3 | +1.7 (0.8) | −2.7 (−1.5) | −1.5 (−0.7) | −0.5 (−0.5) | +1.0 (0.4) | −0.2 (−0.5) |
| **All YES floors** | **791** | **92.0** | **92.4** | **−0.5 (−0.3)** | **−2.8 (−1.2)** | **−1.4 (−1.4)** | **−2.0 (−1.9)** | **−2.6 (−1.4)** | **−1.3 (−0.8)** |
| **All NO ceilings** | **2,280** | **93.9** | **93.4** | **−0.8 (−0.7)** | **−1.2 (−2.4)** | **−1.1 (−3.0)** | **−1.9 (−1.8)** | **−2.0 (−1.6)** | **−0.7 (−2.4)** |

Below 90% (9,146 legs) every pooled arm is negative: YES −5.3 to −12.5, NO −1.2 to −11.2, with t down to −4.0.

Across all 120 cells (20 classes × 6 arms): 14 gains are positive, the largest t is 0.88, none reaches 1. Fifteen cells have t ≤ −2.

### 6.3 Full Newton estimator

| Class | Legs | Recalibrated mid vs raw mid | Best arm vs raw mid | Best arm vs recalibrated mid |
|---|---:|---:|---:|---:|
| All YES 90%+ | 791 | −4.8 (t −1.9) | A2 −5.9 (−1.7) | A2 −1.1 (−0.7) |
| All NO 90%+ | 2,280 | −0.4 (−0.7) | A7 −1.1 (−1.5) | A7 −0.7 (−2.3) |
| Points YES 90%+ | 123 | −7.8 (−1.2) | A4 −6.0 (−0.8) | A4 +1.9 (1.0) |
| Points NO 90%+ | 554 | −0.3 (−0.7) | A4 −0.5 (−0.3) | A4 −0.2 (−0.1) |
| All YES under 90% | 3,551 | −1.2 (−0.5) | A4 −6.5 (−1.8) | A4 −5.3 (−2.4) |
| All NO under 90% | 5,595 | −1.5 (−0.9) | A7 −2.7 (−1.3) | A7 −1.2 (−1.2) |

Recalibrating the mid loses to the raw mid in all eight classes scored, which matches CLA-904 and CLA-781. No arm recovers the loss.

### 6.4 A 90%+-only fit

Because the brief is about 90%+ legs, the usage and opponent arms were refitted on 90%+ legs alone, pooled over markets (fast estimator, 13 dates):

| Side | Arm | Coefficient across folds | Gain (1e-4) | t |
|---|---|---|---:|---:|
| YES | usage twin | negative in all 11 fitted folds (−0.07 to −0.42) | −0.8 | −0.2 |
| YES | usage prior | sign flips (−0.10 to +0.19) | −1.9 | −1.8 |
| YES | opponent prior | sign flips (−0.48 to +0.33) | −2.7 | −1.1 |
| YES | opponent twin | sign flips | −4.4 | −1.6 |
| NO | usage twin | positive in 11 of 12 | −1.6 | −0.7 |
| NO | usage prior | flips after Dec 18 | −1.3 | −1.3 |
| NO | opponent prior | negative in 11 of 12 | −0.5 | −0.7 |
| NO | opponent twin | negative in 11 of 12 | −0.5 | −0.5 |

A coefficient that keeps its sign in every training fold and still earns nothing forward is the pattern CLA-904 warned about. Fold weights are not evidence.

### 6.5 What the leak arm shows

A6 feeds the Dec 26 vendor numbers (which contain every game through Dec 25) into legs from Dec 3 to Dec 25. That is look-ahead, and it still loses to the mid in 19 of 20 classes (the exception is threes NO 90%+, +1.0, t 0.4). CLA-147 found the leak inflates box-score coefficients about 2×; against a price it buys nothing. The mid is the stronger statement of the same information.

---

## 7. Bucket tables (in-sample, tight legs, game-clustered SE)

### 7.1 Is the mid calibrated at 90%+?

| Side | Mid band | Legs | Hit % | Mid % | Hit − mid |
|---|---|---:|---:|---:|---:|
| YES | 0.90–0.93 | 614 | 91.2 | 91.4 | −0.2 ± 1.3 |
| YES | 0.93–0.96 | 238 | 93.3 | 94.2 | −0.9 ± 1.5 |
| YES | 0.96+ | 62 | 98.4 | 96.6 | +1.8 ± 1.6 |
| NO | 0.90–0.93 | 1,332 | 92.8 | 91.5 | +1.3 ± 0.7 |
| NO | 0.93–0.96 | 889 | 94.2 | 94.4 | −0.3 ± 0.9 |
| NO | 0.96+ | 490 | 96.1 | 96.7 | −0.5 ± 0.8 |

Yes. Brier of the raw mid on out-of-fold 90%+ legs: 0.0731 (YES), 0.0572 (NO).

### 7.2 Slope grid

224 slope tests of (hit − mid) on each signed feature: 14 features × 4 markets × 2 sides × 2 mid bands, date-clustered. Three reach |z| ≥ 2 (about ten expected by chance), none reaches 3. The three: fouls per 36 on points YES under 90% (−2.8 points per SD, z −2.2; the CLA-146 finding again, absent at 90%+), `ft_dep` on rebounds YES 90%+ (z −2.2), opponent free-throw drawing on threes YES 90%+ (z −2.5, 142 legs). Full grid: `CLA-913_scripts/t2_slopes.jsonl`.

### 7.3 Points legs by opponent allowance (prior-season vendor, leak-free)

Bands: stingy ≤ −1.5, soft ≥ +1.5 (FT-rate points rel).

| Leg set | Stingy | Average | Soft |
|---|---|---|---|
| Points YES, all prices | 77.0 vs 80.2: **−3.3 ± 2.3** (369) | −0.6 ± 1.6 (634) | +1.1 ± 2.3 (319) |
| Points YES, 90%+ | 91.9 vs 91.9: 0.0 ± 4.5 (37) | −2.4 ± 4.3 (64) | **−6.5 ± 5.7** (34) |
| Points NO, 90%+ | −1.5 ± 2.0 (193) | −1.3 ± 1.7 (308) | **+2.5 ± 1.8** (154) |

Below 90% the order matches the hypothesis (stingy opponents hurt floors) at about 1.3 SE. At 90%+ it reverses on both sides: soft opponents are where YES floors under-hit and NO ceilings over-hit. CLA-147 saw the same sign flip between halves. Free-throw dependence does not sharpen it: FT-dependent scorers against stingy opponents −4.9 ± 5.5 (73 legs), FT-light scorers −2.6 ± 6.9 (70).

### 7.4 YES 90%+ floors by usage, three measurements of usage

| Usage band | Prior-season vendor (leak-free) | As-of twin | Current vendor on Dec 3–25 (leaks) |
|---|---|---|---|
| Low (≤ 17) | 95.6 vs 92.2: **+3.4 ± 1.9** (114) | **+3.9 ± 1.7** (114) | +4.1 ± 1.5 (145) |
| Middle | +0.2 ± 1.6 (297) | +1.1 ± 1.5 (313) | −0.3 ± 1.8 (242) |
| High (≥ 24) | −0.1 ± 1.4 (414) | **−2.9 ± 1.8** (346) | −1.6 ± 1.5 (450) |

By period with the leak-free prior: low-usage floors +5.0 (Dec 3–13), +1.8 (Dec 16–25), 10 of 10 on Dec 26; high-usage +1.0, −0.8, +0.2.

This is the opposite of the catalog's idea. High usage does not stabilise a floor; if anything the low-usage players' 90%+ floors run a few points above their price. CLA-147 and CLA-611 reported the mirror image ("high-usage 90c+ floors under-hit") on the same Dec 3–25 legs, so those are not independent confirmations. Walk-forward says it is not usable (section 6.4). It is logged as `L913_low_usage_floor` in shadow and nothing more. NO 90%+ ceilings show no usage pattern (+0.1, +1.6, +0.1).

---

## 8. December 26: first slate with an as-of vendor file

935 tight legs, 8 games. All legs: hit 84.0% against a mid of 83.0%.

| Split (Dec 26 only, vendor snapshot of 9:25 AM PT) | Low / stingy | Middle | High / soft |
|---|---|---|---|
| Points YES by opponent defensive FT rate | 16 of 20, +1.0 ± 4.4 | 31 of 39, −1.4 ± 4.4 | 27 of 31, +5.2 ± 3.6 |
| Points NO 90%+ by opponent | 6 of 9 (mid 92.4) | 19 of 22 | 15 of 15 |
| YES 90%+ (all markets) by vendor usage | 15 of 15 | 22 of 23 | 25 of 29, −6.3 ± 5.1 |
| NO 90%+ (all markets) by vendor usage | 44 of 49, −3.6 ± 4.8 | 80 of 84 | 44 of 47 |

One date cannot carry a verdict. For the record against CLA-147's fixed criteria: F1 (stingy-opponent floors) shows no deficit; the ceiling split runs against the hypothesis; the usage split has the section 7.4 sign. CLA-147's promotion rule needs 1,200 flagged legs on 30+ forward dates, and those dates are sealed until Blaine releases them.

---

## 9. Protected floors, boosters, Dabble, multipliers

### 9.1 Placed protected floors (656 `*PROT` YES legs, Dec 21–26, against the ask)

| Split | Legs | Hit % | Ask % | Hit − ask |
|---|---:|---:|---:|---:|
| Ask 96c+ | 77 | 100.0 | 97.5 | +2.5 |
| Ask under 96c | 579 | 83.2 | 87.9 | −4.6 ± 1.9 |
| Under 96c, low prior usage | 116 | 85.3 | 86.9 | −1.6 ± 5.3 |
| Under 96c, middle | 196 | 82.1 | 87.9 | −5.8 ± 3.3 |
| Under 96c, high | 193 | 83.4 | 88.6 | −5.2 ± 3.0 |
| Points `*PROT` vs stingy opponent | 25 | 80.0 | 87.6 | −7.6 ± 6.4 |
| Points `*PROT` vs average | 90 | 75.6 | 86.6 | −11.1 ± 4.4 |
| Points `*PROT` vs soft | 25 | 84.0 | 87.9 | −3.9 ± 5.8 |
| Rebounds, assists, threes, PRA `*PROT` vs stingy / average / soft (placebo) | 103 / 302 / 111 | 86.4 / 87.7 / 86.5 | — | −3.2 / −1.4 / −3.9 |

The 96c+ legs were perfect in every usage band (6, 29 and 32 legs, plus 10 unmatched). Below 96c nothing separates. Protected points legs remain the weak series (77.9% against 87.0% asked on 140 legs), and free throws do not explain it. The existing rule stands: `*PROT` on every YES player prop, 96c or better.

### 9.2 Tail totals and spreads (344 games, DraftKings close)

Total minus close: mean −0.2, SD 17.4.

| Test | n | Effect per SD of index | t |
|---|---:|---:|---:|
| Realised game FTA on `ft_env_prior` (mechanism check) | 344 | +2.6 FTA | 4.2 |
| Realised game FTA on `ft_env_twin` | 220 | +3.3 FTA | 4.5 |
| Total − close on `ft_env_prior` | 344 | +0.6 points | 0.6 |
| Total − close on `ft_env_twin` | 220 | +0.6 points | 0.5 |
| Cover margin on prior FT differential | 344 | −0.1 points | −0.1 |
| Cover margin on twin FT differential | 220 | −0.5 points | −0.5 |
| \|Total − close\| on `ft_env_prior` | 344 | +1.5 points | 2.7 |
| \|Total − close\| on `ft_env_twin` | 220 | −0.8 points | −1.2 |

The environment is real (it predicts free-throw attempts) and it is in the close on average. No mean filter for totals, no spread filter.

**The one new pattern: the over tail.** With `ft_env_prior` ≥ +2 (97 games):

| Cut | Flagged games | Over by 20+ | Unflagged | Over by 20+ | z |
|---|---:|---:|---:|---:|---:|
| ≥ 0 | 164 | 14.0% | 180 | 9.4% | 1.3 |
| ≥ +1 | 130 | 16.2% | 214 | 8.9% | 2.0 |
| **≥ +2** | **97** | **20.6% (20)** | **247** | **8.1% (20)** | **3.3** |
| ≥ +3 | 79 | 22.8% | 265 | 8.3% | 3.5 |
| ≥ +4 | 54 | 18.5% | 290 | 10.3% | 1.7 |
| ≥ +5 | 32 | 15.6% | 312 | 11.2% | 0.7 |

Checks on the +2 cut:

- Chronological halves: 10 of 51 vs 8 of 121 (Oct 20 – Nov 12); 10 of 46 vs 12 of 126 (Nov 13 – Dec 25). Same direction and size in both.
- Overtime is not the cause: 15 overtime games in all; regulation-only 17 of 91 (18.7%) vs 18 of 238 (7.6%), z 2.9.
- The flagged big overs did come with whistles: 60.7 combined FTA against a league 49.1.
- No single date or team carries it: 17 of 40 flagged dates have a hit, never more than two; dropping any one team leaves z ≥ 2.55 (LAL 5 of 15, LAC 4 of 11, NOP 4 of 11, ORL 4 of 20).
- The under tail does not move (12.4% vs 9.7% at −20), and the mean does not move (+0.9).
- Placed NO total legs (54): flagged 16 of 18, unflagged 35 of 36. Two of the three misses were flagged. Too few to count.

Reasons it is **not** promoted:

- The cut was read off the table, and about 26 tests were run in this family; a z of 3.3 at a chosen cut is worth roughly a Bonferroni p of 0.03.
- It is not monotone: the 32 most extreme games sit at 15.6%.
- The as-of in-season index, which predicts FTA better, shows nothing (top third 9 of 74 at +20, others 20 of 146). The leaky current vendor index is weaker than last season's (16.5% vs 9.4%). A real free-throw mechanism should be stronger with better measurement, not weaker.
- There is no forward date. The standing rule is forward t ≥ 3.0.

If it is real, it matters: a NO Over leg twenty points above the close is priced near 0.90 and would be an 80% leg in flagged games. That is why it goes to shadow rather than the bin.

### 9.3 Dabble 16-leg proxy and combo multiplier

Sixteen distinct players per slate from YES legs with mid ≥ 0.90, 13 slates (195 legs; some slates had fewer than 16 eligible players):

| Ranked by | Hits of 195 | Rate % | Perfect slates | Mean log posted multiple |
|---|---:|---:|---:|---:|
| Mid (baseline) | 185 | 94.9 | 5 | 0.69 |
| A4 usage prior | 184 | 94.4 | 4 | 0.70 |
| A5 usage twin | 187 | 95.9 | 6 | 0.70 |
| A2 opponent prior | 185 | 94.9 | 5 | 0.71 |
| A3 opponent twin | 180 | 92.3 | 3 | 0.71 |
| A6 leak | 184 | 94.4 | 5 | 0.71 |
| Lowest prior usage first | 181 | 92.8 | 3 | 1.06 |
| Highest prior usage first | 179 | 91.8 | 3 | 1.02 |

A spread of 180 to 187 around 185 is inside one SE (about 3 legs). Selecting by any arm is selecting by the mid. No leg probability changes, so no multiplier changes: posted multiple stays 1 ÷ Π ask and the efficiency findings of CLA-798 and CLA-884 are untouched. Dabble slips stay at exactly 16 legs, built on the mid.

---

## 10. Shadow specification (zero dollars)

### 10.1 Flags

| Flag | Fires when | Applies to | Action |
|---|---|---|---|
| `V913_ft_over_tail` | `ft_env_prior` ≥ +2.0 | every NBA game; scored on NO Over total and team-total booster candidates | `log_only` |
| `L913_low_usage_floor` | YES leg, mid ≥ 0.90, `usage_prior` ≤ 17 | player floors (`*PROT` ticker when one exists) | `log_only` |
| CLA-147 `F1`–`F4` | unchanged | unchanged | `log_only`; now also log the as-of vendor values beside the twins |

Standing rules the logger respects: Protected Picks on every parlay; `*PROT` on every YES player prop; if a flag is ever promoted to a veto the builder switches to a different player or game, never to a tighter rung of the same one; Dabble slips stay at 16 legs; stakes are dollars.

### 10.2 Pseudocode

```
snapshot = latest cleaning_the_glass/<date>/ with captured_at_pt < first_tip(slate)   # else features_asof = null
prior    = cleaning_the_glass/history/<previous season>/

for game in slate:
    env_prior = OFF(prior, home) + DEF(prior, away) + OFF(prior, away) + DEF(prior, home) - 4 * AVG(prior)
    env_asof  = same from snapshot                      # logged, not used by the flag
    V913      = env_prior >= 2.0
    write game row

for leg in candidate_legs(slate):                       # width <= 5c is scoreable, wider rows are logged unscoreable
    key        = team + first_initial + surname_letters # suffixes dropped
    usage_prior, usage_asof, opp_allow_prior, opp_allow_asof, opp_draw_prior, opp_draw_asof = lookups
    L913       = leg.side == YES and leg.mid >= 0.90 and usage_prior is not None and usage_prior <= 17
    write leg row (action = "log_only")

after settlement: fill result; never join a snapshot to a game that tipped before it was captured
```

### 10.3 Prototype (Python, standard library only, **not executed**)

```python
import csv, json, glob, os, re
CTG = "data/_guardian_paid_feeds/cleaning_the_glass"
CITY = {"Atlanta":"ATL","Boston":"BOS","Brooklyn":"BKN","Charlotte":"CHA","Chicago":"CHI","Cleveland":"CLE",
        "Dallas":"DAL","Denver":"DEN","Detroit":"DET","Golden State":"GSW","Houston":"HOU","Indiana":"IND",
        "LA Clippers":"LAC","LA Lakers":"LAL","Memphis":"MEM","Miami":"MIA","Milwaukee":"MIL","Minnesota":"MIN",
        "New Orleans":"NOP","New York":"NYK","Oklahoma City":"OKC","Orlando":"ORL","Philadelphia":"PHI",
        "Phoenix":"PHX","Portland":"POR","Sacramento":"SAC","San Antonio":"SAS","Toronto":"TOR","Utah":"UTA",
        "Washington":"WAS"}

def num(s):
    try: return float(s.replace("%", "").replace("+", ""))
    except ValueError: return None

def teams(folder):
    path = glob.glob(os.path.join(folder, "league_four_factors_*.csv"))[0]
    out = {}
    for r in csv.DictReader(open(path, newline="")):
        k = "AVG" if r["Team"] == "Average" else CITY.get(r["Team"], r["Team"])
        out[k] = {"o": num(r["OFFENSE: FT Rate"]), "d": num(r["DEFENSE: FT Rate"])}
    return out

def player_key(team, name):
    n = re.sub(r" (JR\.?|SR\.?|II|III|IV)$", "", name.upper())
    parts = n.split(" ")
    return team + re.sub(r"[^A-Z]", "", parts[0][:1] + "".join(parts[1:]))

def prior_usage(folder):
    path = glob.glob(os.path.join(folder, "players_offensive_overview_*.csv"))[0]
    acc = {}
    for r in csv.DictReader(open(path, newline="")):
        m, u = num(r["MIN"]), num(r["Usage"])
        if m is None or u is None: continue
        k = re.sub(r"[^A-Z]", "", re.sub(r" (JR\.?|SR\.?|II|III|IV)$", "", r["Player"].upper()))
        a = acc.setdefault(k, [0.0, 0.0]); a[0] += m; a[1] += m * u
    return {k: v[1] / v[0] for k, v in acc.items() if v[0] >= 500}

def ft_env(t, home, away):
    return t[home]["o"] + t[away]["d"] + t[away]["o"] + t[home]["d"] - 4 * t["AVG"]["o"]

def game_row(slate, home, away, prior, snap, snap_captured_pt, first_tip_pt):
    asof_ok = snap is not None and snap_captured_pt < first_tip_pt      # ISO strings in PT compare correctly
    e = ft_env(prior, home, away)
    return {"schema": "cla913.shadow.v1", "row": "game", "date": slate, "home": home, "away": away,
            "ft_env_prior": round(e, 2), "ft_env_asof": round(ft_env(snap, home, away), 2) if asof_ok else None,
            "flags": {"V913_ft_over_tail": e >= 2.0}, "action": "log_only", "result": None}
```

### 10.4 Shadow row schema (`cla913.shadow.v1`, JSONL)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `row` | string | `cla913.shadow.v1`; `game` or `leg` |
| `logged_at` | ISO time, PT | must precede tip |
| `date`, `home`, `away` | strings | slate date and team codes (game rows) |
| `ft_env_prior`, `ft_env_asof` | number, number or null | section 4; as-of only when the snapshot precedes first tip |
| `snapshot_date`, `snapshot_captured_pt` | strings | which vendor file fed the as-of values |
| `close_total`, `kalshi_total_legs[]` | number, array | closing total when known; candidate NO Over legs with ticker, line, mid, ask, width |
| `ticker`, `is_prot`, `market`, `side`, `thr` | leg rows | Kalshi leg identity |
| `mid`, `ask`, `width`, `scoreable` | numbers, bool | `scoreable` only when width ≤ 0.05 |
| `features.usage_prior`, `.usage_asof`, `.opp_ft_allow_prior`, `.opp_ft_allow_asof`, `.opp_ft_draw_prior`, `.opp_ft_draw_asof` | numbers or null | section 4 |
| `flags.V913_ft_over_tail`, `flags.L913_low_usage_floor` | bool | section 10.1 |
| `action` | string | always `log_only` |
| `result` | null, then game `{total, over_by}` or leg `hit` / `miss` / `void` | filled after settlement |

Suggested path if adopted: `research/claude_architect/reports/CLA-913_scripts/shadow/cla913_shadow_YYYY-MM-DD.jsonl`.

---

## 11. Promotion criteria (fixed now, before any forward data)

Forward data means games from December 27, 2026 onward, and only after Blaine releases those results for research. Until then the logger writes rows and nobody scores them.

**`V913_ft_over_tail`** becomes a veto on NO Over tail-total and team-total boosters only if all of these hold:

1. **Sample.** At least 300 forward games with a closing total, at least 80 of them flagged (about six weeks).
2. **Effect.** Flagged minus unflagged rate of "total ≥ close + 20" is at least +6 points with z ≥ 3.0.
3. **Stability.** Same sign in both forward halves and in regulation-only games.
4. **Measurement.** The as-of vendor index (`ft_env_asof` ≥ its own 72nd percentile) shows the same sign. It did not in-sample with the twin; if it still does not, the flag is a team-list artefact and is retired.
5. **Price.** On scoreable Kalshi NO Over legs with mid ≥ 0.90: flagged minus unflagged (hit − mid) at or below −4 points, z ≤ −2, at least 150 flagged legs.
6. **Process.** Paper-test on single contracts first; every version counted in the multiple-testing ledger; Blaine sees it and says yes before any live ticket changes.

Retire rule: fewer than +3 points of gap after 300 forward games, or the wrong sign after 150.

**`L913_low_usage_floor`** is a positive-selection log with no promotion path in this brief. It retires after 60 forward dates unless low-usage YES 90%+ floors beat the mid by 3 points or more with date-clustered z ≥ 3.0 on 400+ legs, with the rebounds-only and assists-only subsets each positive.

**Family rule.** No pass 5 of the walk-forward on NBA-10 for player props. Reopen only when 40 or more slate dates have a vendor snapshot captured before tip and released outcomes; then rerun section 6 with the as-of vendor values in place of the prior.

What does not count as evidence: any vendor snapshot joined to a game that tipped before its capture time; quotes wider than 5c; box-score rates without a price; fold coefficients.

---

## 12. Power

- YES 90%+ floors: the low-minus-high usage gap has an SE of about 2.4 points on 18 dates. A true 3.5-point gap reaches t 3.0 at roughly four times the sample, about 73 slate dates.
- Opponent slope on points YES 90%+: SE about 2.3 points per SD on 135 legs. A one-point effect per SD would need about 50 times the sample. Free-throw arithmetic (0.7 points for a heavy free-throw scorer, CLA-147) cannot produce more.
- Over tail: 344 games gave z 3.3. At 300 forward games with about 85 flagged, the gap's SE is about 4.1 points, so criterion 2 (z ≥ 3.0) passes only if the forward gap is as large as the in-sample one (12.5 points). If the true gap is half that, the rest of this season (about 760 games) reaches z of about 2.4 and t 3.0 needs roughly 1,150 forward games. Score it at 300 games and again at season end.

---

## 13. What this means for each priority

| Priority | Finding |
|---|---|
| Protected star floors | No whistle or usage split helps. 96c+ 77 of 77. Keep the 96c rule and switch players rather than rungs. |
| Right-tail breakouts | NO ceilings at 90%+ are calibrated (93.9% vs 93.4% on 2,280 legs) and no arm improves them. No breakout flag. |
| Independent tail-total and spread boosters | Mean and spread: priced. Over tail in high free-throw-environment games: shadow lead, the only new item. |
| Dabble 16-leg accuracy | Selection by any arm equals selection by the mid (180–187 vs 185 of 195). |
| Combo multiplier efficiency | No probability change, no multiplier change. |
| Pre-bet audit | Add nothing. The shadow logger can run beside it at $0. |
| Post-mortem | When a NO Over booster misses by a wide margin, record `ft_env_prior` and combined FTA. That is the only tag worth adding. |

---

## 14. Multiple testing

About 600 cells were computed in this pass: 224 slopes, 120 + 104 walk-forward cells, 8 for the 90%+-only fit, about 45 bucket cells, 30 for Dec 26, 25 for protected floors, 26 for totals and spreads, 11 selection rules. Promoted: 0. One shadow lead (z 3.3 at a post hoc cut). Ledger: `CLA-913_scripts/multiple_testing_ledger.jsonl`.

---

## 15. Limits

- One season of legs, 18 slate dates, 13 test dates; five protected dates.
- The tracker panel holds standard-series tickers; protected legs come from the placed-leg file and are scored against the ask, not a width-filtered mid.
- The as-of twin features stop at Dec 25 (the box-score extract behind them is no longer on disk), so twin arms fall back to the recalibrated mid on Dec 26.
- Prior-season usage is missing for rookies (9% of legs); those legs enter usage arms with a zero feature.
- ESPN summaries cover 344 of the season's games; none from the Dec 22, 23 or 26 slates. Closing totals are DraftKings from the ESPN summary, not Kalshi lines.
- Last season's summary files carry no closing line, so the totals test could not be repeated on 2025-26.
- The fast estimator treats two-feature arms as two separate one-parameter fits. The full Newton run confirms the signs.
- Dabble is proxied with Kalshi legs; no new graded Dabble slips were available.
- The daily vendor manifests do not record the garbage-time filter setting; the history manifests do.
- The Python prototype was written and not executed.

---

## 16. Files

All under `research/claude_architect/reports/CLA-913_scripts/`:

| File | Content |
|---|---|
| `README.md` | Programs as run, helpers, traps |
| `ctg913.json` | Vendor lookup: Dec 26 and Dec 27 team and player tables, 2025-26 priors |
| `p913.jsonl` | 15,095 NBA legs with vendor prior, vendor current and as-of twin features |
| `wfq913.jsonl` | Fast walk-forward: fold coefficients and 12,217 out-of-fold legs with arm probabilities |
| `wf913.jsonl` | Full Newton walk-forward (same rows, arms `a1`–`a7`) |
| `t2_slopes.jsonl`, `t3_buckets.json`, `t4_wf_scores.jsonl`, `t5_totals.json` | Result tables behind sections 6, 7 and 9 |
| `tg913.jsonl` | 344 games: closing total and spread, final score, team FTA, FGA, fouls |
| `multiple_testing_ledger.jsonl` | Families, cells, promotions |
