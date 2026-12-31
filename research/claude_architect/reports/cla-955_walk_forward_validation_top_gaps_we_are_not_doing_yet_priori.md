# CLA-955 — Walk-forward validation, pass 4: "Top gaps we are NOT doing yet (prioritized)"

**Worker:** Claude Architect, Worker 4 · **Written:** 2026-12-30, 06:54–07:25 AM PT · **Status:** research only. No bets, RFQs, production edits, daemon restarts, commits or SQLite opens. Shadow stake $0.00 throughout.

**Topic source:** the thirteen numbered ideas under that heading in `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 21–43).

**Personas:** Devon built the extracts and pricers. Maya attacked each result (frozen parameters, a forward day, overtime and spread splits, a check against live quotes). Sora's cross-domain note is in section 8.

---

## 1. Verdict

**Promote nothing to live tickets. Close two families. Send one model-audit item to Blaine for review as a shadow.**

| Gap | Pass-4 test (new data in bold) | Result | Verdict |
|---|---|---|---|
| 1. Per-stat decay half-lives | Half-lives **frozen on the full 2025-26 season** (23,810 player-games), scored on 2026-27 (5,242 player-games, 40 dates). Then a daily walk-forward offset on 1,674 real 90c+ legs | Box-score gain replicates season-forward: minutes MSE −3.46 ± 0.48 against the season mean (z −7.3) and −1.80 ± 0.29 against one shared half-life (z −6.2); points, rebounds, assists z −2.1 to −3.0. On legs, every offset arm is worse than the mid (Brier +0.00011 ± 0.00014 and +0.00016 ± 0.00021) | **Reject as a leg input and close the family.** Keep as a model-input shadow |
| 11. Last-10 "traffic light" | Daily walk-forward offset, plus **Dec 26 as an unseen slate** | Dec 3–25 red legs −2.0 points against the mid (same data as pass 1). Daily offset is worse than the mid (+0.00010 ± 0.00015). On Dec 26, 23 of 24 red legs hit (95.8% against a 92.6c mid) | **Reject on Kalshi and retire the shadow flag** |
| 5. Main line is a median, not a mean | **New target: game totals.** 7,506 NFL games (1999–Dec 26, 2026), 24-season walk-forward of three tail pricers, 344 NBA games, **Kalshi NFL total ladders for 11 games**, and the live sharp price on 7 pooled legs | NFL closing total is the median (over 3,668, under 3,732) and the mean sits +0.72 ± 0.15 above it. The upper tail is 1.7 to 2.8 times the lower tail. A symmetric pricer loses to a mean-shifted one by z −6.0 on far tails. **Kalshi mids already price the asymmetry; our sharp price does not.** NBA totals are symmetric | **Reject as an edge against the mid. Shadow T955**, a translator audit for NFL game totals (sections 6.5 and 9) |
| 2, 3, 4, 7, 8 | No new data since passes 1–3 | Verdicts carried from CLA-189, CLA-468, CLA-653, CLA-689 | Unchanged (section 7) |
| 6. Recency-of-move book weights | Still no per-book change timestamps on disk | Not testable | Not tested |
| 9, 10, 12, 13 | Display features | Not probability inputs | Out of scope |

Three plain conclusions:

1. **The DARKO half-life pattern is real and stable across seasons, and it is worth nothing on a priced leg.** This is the third brief to find that (CLA-189, CLA-653, this one). The mid already has it.
2. **The red light does not survive a forward day.** It should stop being logged as a Kalshi lead.
3. **The median-versus-mean idea matters for NFL game totals, as a defect in our own pricing and not as a market edge.** Production prices an NFL total tail with a symmetric normal (SD 13.5) centred on the price-implied median. History and the Kalshi ladder both say the two tails differ by about 3 points at 19.5 points of distance. The booster builder buys only the NO Over side, which is the side our model over-rates.

---

## 2. What pass 4 adds to the earlier briefs

| Earlier brief | What it did | What this pass adds |
|---|---|---|
| CLA-189 (pass 1) | Walk-forward of all testable gaps on Dec 3–25 NBA legs, one season of box scores | A second NBA season as the fit season; frozen parameters; a daily offset walk-forward; Dec 26 forward |
| CLA-279, CLA-377 | Prototype and leg rules | Not repeated |
| CLA-468 | Placed-ticket post-mortem of each gap. Gap 5 was tested on NBA player rungs only | Gap 5 on game totals in NFL and NBA, and against Kalshi's own ladders |
| CLA-560 | Cross-sport transfer | NFL and NBA totals measured directly with long history |
| CLA-653, CLA-689, CLA-718 | Live and news versions | Not repeated |
| CLA-878 | Found the NFL team-total residual is "a mean shift" and asked for a line-as-median test next | That test, run on game totals with 28 seasons |

---

## 3. Data, method and caveats

Python and DuckDB are refused in this runner. Every number comes from inline `jq` over files on disk. Programs and outputs are in `research/claude_architect/reports/CLA-955_scripts/` (see its `README.md`). The Python prototype there was written by hand and has not been executed.

| Dataset | Rows | Dates | Used for |
|---|---|---|---|
| `CLA-927_scripts/pg927.jsonl`, NBA player-games | 26,673 (2025-26) and 7,608 (2026-27) | Oct 21, 2025 – Apr 12, 2026; Oct 20 – Dec 25, 2026 | half-lives, last-10 lights, NBA totals (2026-27 only has closing totals) |
| `CLA-927_scripts/b927.jsonl`, real tracked Kalshi NBA legs | 9,488, of which 7,621 join to a player with 5+ earlier games | Dec 3–25, 15 slates | leg tests |
| `CLA-916_scripts/nba916.jsonl`, Dec 26 legs | 708 points, rebounds and assists legs, 610 joined | Dec 26 (8 games) | forward day |
| `CLA-947_scripts/n947.jsonl`, NFL games with closing total and spread | 7,506 | 1999 – Dec 26, 2026 | gap 5 |
| `data/raw/nfl_games.csv` (overtime flag) | same games | same | overtime check |
| `CLA-781_scripts/g781.jsonl`, settled tracker legs | 32,100 | Dec 3–26 | Kalshi NCAAB totals and spreads by side |
| `data/raw/weekend_football/20261226T1820/`, Kalshi NFL total ladders | 247 rungs, 13 games; 11 pre-game games used | quotes of Dec 26, about 10:20 AM PT | is the asymmetry priced |
| `CLA-878_scripts/pool_sharp878.jsonl`, pool legs with the live sharp price | 7 unique NFL NO Over total legs | builds of Dec 26–29 | what our model says |
| `data/cbb/summaries/` | 343 files, 150 lined finals | Nov 1 – Dec 1 | NCAAB totals (too thin) |

**Walk-forward rules.** Player features use only games finished before the leg's game. Half-lives are fitted on 2025-26 only and never refitted. Offset coefficients are refitted each test date on earlier dates only. NFL pricer parameters for season S come from seasons before S. Prices are the last pre-game quote.

**Holdout.** No outcome from a game dated December 27, 2026 or later was read. The NFL ladder and pool files hold quotes only for those games. The NFL game file was filtered to game dates before December 27 before scores were parsed.

**Terms.** *YES floor*: a YES leg on "k or more", mid 90c or higher. *NO ceiling*: a NO leg on "k or more", mid 90c or higher. *Mid*: average of the last pre-game bid and ask on the leg's side. *Tight*: width 5c or less. *Brier score*: mean squared gap between probability and result; lower is better. Differences are "A minus B", so negative favours A. ± figures are standard errors clustered by slate date (legs) or season-week (NFL).

**Caveats.**

- The NBA leg panel holds standard tickers, so YES floor results are for the unprotected twin of a `*PROT` floor. It has points, rebounds and assists only; the two-season table has no threes.
- Dec 26 is one slate of 8 games. It can contradict a lead; it cannot confirm one.
- The Kalshi NFL evidence is quotes from one snapshot of 11 games and 7 pooled legs. It shows how the market prices today, not how those legs settled.
- NCAAB game totals could not be tested: most ESPN summaries have been offloaded and 150 lined games remain. NHL totals were covered by CLA-878 (Poisson, not normal). NCAAF and MLB have no long line history readable here.
- 2025-26 is the fit season and 2026-27 the test season, so the half-life test is forward in time. The 2026-27 sample covers the first 40 dates only, when a season mean and a long half-life are nearly the same thing.

---

## 4. Gap 1 — per-stat half-lives, frozen on a prior season

### 4.1 Definition

For a player before game `t`, with earlier games of age `a = 0, 1, 2…` (0 is the latest game played):

```
w_a(h)   = 0.5 ^ (a / h)
minutes(h) = Σ w_a(h)·minutes_a / Σ w_a(h)
rate_s(h)  = Σ w_a(h)·stat_s,a / Σ w_a(h)·minutes_a
projection_s(h_rate, h_min) = rate_s(h_rate) × minutes(h_min)
```

Grid `h ∈ {2, 3, 5, 10, 20, 40, season mean}`; at least 5 earlier games in the same season.

### 4.2 Fit on 2025-26 (23,810 player-games)

| Target | RMSE, season mean | RMSE, best single half-life (10 games for both parts) | RMSE, best per-stat pair | Pair chosen (rate / minutes) |
|---|---|---|---|---|
| Minutes | 6.957 | 6.593 | **6.378** | – / 3 games |
| Points | 6.184 | 6.077 | **6.043** | 20 / 3 |
| Rebounds | 2.546 | 2.518 | **2.503** | 40 / 3 |
| Assists | 1.875 | 1.854 | **1.841** | 20 / 2 |

### 4.3 Season-forward test on 2026-27 (5,242 player-games, Oct 29 – Dec 25, 40 dates)

Parameters are the 2025-26 choices above, unchanged.

| Target | RMSE, season mean | RMSE, single half-life 10 | RMSE, frozen per-stat | Best possible on 2026-27 | Frozen minus season mean, MSE (z) | Frozen minus single, MSE (z) |
|---|---|---|---|---|---|---|
| Minutes | 6.384 | 6.252 | **6.106** | 6.100 | −3.46 ± 0.48 (−7.3) | −1.80 ± 0.29 (−6.2) |
| Points | 6.063 | 6.044 | **6.029** | 6.028 | −0.414 ± 0.144 (−2.9) | −0.188 ± 0.088 (−2.1) |
| Rebounds | 2.501 | 2.497 | **2.486** | 2.485 | −0.078 ± 0.029 (−2.7) | −0.056 ± 0.019 (−3.0) |
| Assists | 1.848 | 1.845 | **1.838** | 1.837 | −0.038 ± 0.015 (−2.6) | −0.026 ± 0.011 (−2.3) |

The frozen choices land within 0.01% of the best the new season could have picked for itself. Minutes want a 2–3 game half-life and per-minute rates want 20 games or longer, in both seasons. This confirms pass 1 on independent data: role moves fast, skill moves slowly, and one shared half-life is wrong for both.

### 4.4 Does it help a 90c+ leg?

Legs: tight, mid 0.90–0.985, Dec 3–25. Two side-signed features, positive when the feature favours the leg's side:

- `role = ±(minutes(3) − minutes(season)) / 5`. For a YES floor more recent minutes is favourable; for a NO ceiling it is adverse.
- `proj = ±(projection_frozen − projection_season) / sqrt(max(projection_season, 1))`.

| Cell | YES floors: n, hit, mid, hit − mid | NO ceilings: n, hit, mid, hit − mid |
|---|---|---|
| All | 513, 93.0%, 92.7c, +0.3 ± 0.9 | 1,322, 93.8%, 93.5c, +0.3 ± 0.6 |
| Role adverse (2+ minutes against the leg) | 16, 81.3%, 92.3c, −11.1 ± 10.0 | 306, 95.1%, 93.9c, **+1.2 ± 1.5** |
| Role flat | 416, 93.0%, 92.7c, +0.3 ± 1.2 | 961, 93.2%, 93.4c, −0.2 ± 0.7 |
| Role favourable (2+ minutes for the leg) | 81, 95.1%, 92.3c, +2.8 ± 1.8 | 55, 96.4%, 93.3c, +3.1 ± 2.1 |
| Projection adverse (0.15+ against) | 35, 88.6%, 92.2c, −3.6 ± 5.0 | 375, 93.9%, 93.6c, +0.3 ± 1.4 |
| Projection favourable | 140, 92.9%, 92.4c, +0.5 ± 1.5 | 112, 96.4%, 93.0c, +3.4 ± 2.0 |

The largest adverse cell with real size is the 306 NO ceilings on players whose minutes have risen. They hit above their mid. No cell reaches z 2.

**Daily walk-forward offset.** `log-odds(p) = log-odds(mid) + b × feature`, `b` refitted before each of 12 test dates (ridge 1).

| Arm | Legs | Brier change against the mid | Coefficient, first → last fold |
|---|---|---|---|
| 90c+ tight, role | 1,674 | +0.00011 ± 0.00014 | 0.02 → 0.14 |
| 90c+ tight, projection | 1,674 | +0.00016 ± 0.00021 | −0.44 → 0.28 |
| All tight legs 50–98.5c, role | 6,620 | +0.00014 ± 0.00008 | −0.07 → 0.04 |
| All tight legs, projection | 6,620 | +0.00020 ± 0.00012 | −0.13 → 0.07 |

Mid Brier on the 90c+ set is 0.05986. Every arm is worse than the mid and the coefficient changes sign across folds.

**Verdict.** Rejected as a leg-probability input. With CLA-189 (Brier worse than the mid), CLA-653 (slope zero with or without news) and CLA-468 (the upswing flag marks our own selection error), this family is closed for leg tilts. The frozen half-lives stay as a shadow input for any future rebuild of the NBA minutes model, which is live model code and needs Blaine's sign-off.

---

## 5. Gap 11 — the last-10 traffic light

**Rule (frozen from CLA-189):** red if the leg's side lost 2 or more of the player's last 10 games at this rung.

| Sample | YES floors red: n, hit, mid, hit − mid | NO ceilings red: n, hit, mid, hit − mid |
|---|---|---|
| Dec 3–25, all | 111, 89.2%, 91.9c, −2.7 ± 1.9 | 175, 90.9%, 92.5c, −1.6 ± 2.3 |
| Dec 3–14 | 58, 89.7%, 92.1c, −2.4 ± 3.1 | 93, 88.2%, 92.4c, −4.2 ± 1.9 |
| Dec 15–25 | 53, 88.7%, 91.8c, −3.1 ± 2.3 | 82, 93.9%, 92.6c, +1.3 ± 3.9 |
| Not red, Dec 3–25 | 394, 93.9%, 92.9c, +1.0 ± 1.1 | 1,127, 94.5%, 93.7c, +0.8 ± 0.5 |
| **Dec 26 (unseen)** | **13, 92.3%, 92.2c, +0.1** | **11, 100%, 93.1c, +6.9** |
| Not red, Dec 26 | 37, 94.6%, 92.6c, +2.0 | 95, 91.6%, 93.4c, −1.9 |

Dec 3–25 is the same data pass 1 used; the pooled −2.0 points on 286 legs matches its −2.1 on 285. The two new tests both fail:

- **Daily walk-forward offset** on 1,674 legs: Brier +0.00010 ± 0.00015 against the mid (all tight legs: +0.00015 ± 0.00013). The coefficient goes from 0.01 to −0.26 as data accumulates and still loses.
- **Dec 26:** 23 of 24 red legs hit, against 22.2 expected from their mids. On all tight legs 80c and up, red legs hit 87.7% against an 86.2c mid (122 legs) while non-red legs hit 87.0% against 89.1c (269 legs).

Pooled over 16 slates the red gap is −1.6 points with an error near 1.5. **Verdict: rejected on Kalshi; stop logging it as a lead.** The Dabble lead from CLA-468 (a red Dabble leg, 15 of 36) was not re-tested here because no new graded Dabble legs are on disk.

---

## 6. Gap 5 — the main line is a median: game totals

Pass 1 and CLA-468 tested this on NBA player rungs and found nothing. Game totals are where our own boosters live, so this pass tests it there.

### 6.1 NFL: the closing total is the median, and the distribution leans right

`e = final total − closing total`, 7,506 games, 1999 to Dec 26, 2026.

| Statistic | Value |
|---|---|
| Overs / unders / pushes | 3,668 / 3,732 / 106 (sign test z −0.7) |
| Median of `e` | 0.0 |
| Mean of `e` | **+0.72 ± 0.15** (z 4.6) |
| SD about the line | 13.4 |
| Skewness | +0.35 |

| Distance `k` | Games with `e > k` | Games with `e < −k` | Ratio | z of the difference |
|---|---|---|---|---|
| 10.5 | 1,652 | 1,467 | 1.13 | 3.3 |
| 13.5 | 1,213 | 1,005 | 1.21 | 4.4 |
| 16.5 | 887 | 633 | 1.40 | 6.5 |
| 19.5 | 642 | 385 | 1.67 | 8.0 |
| 22.5 | 449 | 216 | 2.08 | 9.0 |
| 25.5 | 301 | 108 | 2.79 | 9.5 |

The book sets the total where half the games go over. Scoring has a longer upper tail, so the average game lands above the line and blow-ups are far more common than collapses.

### 6.2 Maya's checks on the NFL asymmetry

| Check | Result |
|---|---|
| Era | Upper/lower at 25.5: 137/46 (1999–2010), 75/32 (2011–18), 89/30 (2019–26). Present in each |
| Season by season | Upper tail at 19.5 larger in 25 of 28 seasons (26 of 28 at 16.5 and at 22.5). Last four seasons: 27/9, 22/11, 23/13, 19/8 |
| Overtime | Without the 458 overtime games (7,048 left): mean +0.36, tails 564/374 at 19.5 and 256/107 at 25.5. Overtime explains half the mean shift and little of the tail gap |
| Size of spread | NO Over 19.5 against YES Over 19.5: 91.6 / 93.9 (spread 3 or less), 90.6 / 94.6 (3.5–6.5), 90.8 / 94.4 (7+). No overtime-trap pattern by spread |
| Level of total | Gap at 19.5: 4.5 points for totals of 40.5 or less (90.9 / 95.4), 3.4 for 41–46.5, 1.8 for 47+ (91.4 / 93.2). Largest on low totals |

### 6.3 Walk-forward of three tail pricers, 2003–2026

For each test season, parameters come from all earlier seasons. Two leg types per game and distance `k`:

- **NO Over** (`line = close + k`): wins if `e < k`.
- **YES Over** (`line = close − k`): wins if `e > −k`.

Pricers:

```
symmetric (production's form):   p = Φ(k / σ)                       σ = RMS of e about the line
mean shift (line is the median): p_NO = Φ((k − δ)/σ_m),  p_YES = Φ((k + δ)/σ_m)     δ = mean of e
two-sided (skew):                p_NO = Φ(k / σ_hi),     p_YES = Φ(k / σ_lo)
                                 σ_hi = RMS of e over games with e > 0; σ_lo likewise for e < 0
```

Parameters entering 2026: σ 13.44, δ +0.70, σ_m 13.42, σ_hi 14.77, σ_lo 12.21. Entering 2003: 13.98, +1.00, 13.95, 15.75, 12.23.

Calibration, 6,462 test games per cell (hit rate, then mean predicted):

| `k` | NO Over hit | symmetric | mean shift | two-sided | YES Over hit | symmetric | mean shift | two-sided |
|---|---|---|---|---|---|---|---|---|
| 10.5 | 77.2 | 78.0 | 76.1 | 75.6 | 79.4 | 78.0 | 79.8 | 80.5 |
| 13.5 | 83.2 | 83.9 | 82.4 | 81.4 | 85.5 | 83.9 | 85.4 | 86.5 |
| 16.5 | 87.9 | 88.7 | 87.5 | 86.2 | 90.7 | 88.7 | 89.9 | 91.2 |
| 19.5 | 91.2 | 92.4 | 91.5 | 90.1 | 94.3 | 92.4 | 93.3 | 94.5 |
| 22.5 | 93.9 | 95.1 | 94.4 | 93.1 | 96.8 | 95.1 | 95.7 | 96.7 |
| 25.5 | 95.7 | 96.9 | 96.5 | 95.4 | 98.3 | 96.9 | 97.4 | 98.2 |

Far tails pooled (`k` of 19.5, 22.5, 25.5). Brier differences are ×10⁻⁶, clustered by season-week:

| Set | Leg-rows | Hit | symmetric | mean shift | two-sided | Shift − symmetric | Two-sided − symmetric | Two-sided − shift |
|---|---|---|---|---|---|---|---|---|
| NO Over | 19,386 | 93.61 | 94.79 | 94.13 | 92.87 | −104 ± 37 (z −2.8) | −69 ± 104 | +35 ± 67 |
| YES Over | 19,386 | 96.48 | 94.79 | 95.45 | 96.45 | −183 ± 27 (z −6.8) | −288 ± 66 (z −4.4) | −105 ± 39 (z −2.7) |
| Both | 38,772 | 95.04 | 94.79 | 94.79 | 94.66 | **−143 ± 24 (z −6.0)** | −178 ± 65 (z −2.7) | −35 ± 41 |
| Both, 2019–26 | 13,140 | 95.30 | 94.95 | 94.95 | 94.83 | −135 ± 28 (z −4.8) | −234 ± 83 (z −2.8) | −99 ± 55 |

Reading it:

- **The symmetric pricer is rejected.** It over-rates a far NO Over by 1.2 points and under-rates a far YES Over by 1.7.
- A mean shift alone recovers most of the gain. The two-sided form is better on the YES Over side (z −2.7) and slightly too cautious on the NO Over side (92.9 predicted against 93.6 realised).
- A side-specific table against a pooled symmetric table gives the same answer from the CLA-947 extract: the side-specific rate wins on YES Over at every rung from 16.5 up (z −2.9 to −4.4).

### 6.4 Is it priced? Kalshi NFL total ladders

Quote-only. For each of 11 pre-game NFL games (Dec 27–31) I interpolated the Kalshi ladder's own median (where the YES mid crosses 50c) and read the mids at equal distances either side. Average ladder width 1.4–2.8c (5.4c on the Dec 31 game).

| `k` | Kalshi NO Over | Kalshi YES Over | Kalshi side gap | History side gap (2003–26) | Symmetric pricer | Mean shift, NO / YES | Two-sided, NO / YES |
|---|---|---|---|---|---|---|---|
| 10.5 | 77.8 | 79.8 | 2.0 | 2.2 | 78.3 | 76.7 / 79.8 | 76.2 / 80.5 |
| 13.5 | 83.4 | 86.3 | 2.8 | 2.4 | 84.3 | 83.0 / 85.5 | 82.0 / 86.6 |
| 16.5 | 88.5 | 91.3 | 2.9 | 2.9 | 89.0 | 88.1 / 90.0 | 86.8 / 91.2 |
| 19.5 (10 games) | 91.9 | 94.8 | 2.9 | 3.1 | 92.7 | 91.9 / 93.4 | 90.7 / 94.5 |

**The market prices the asymmetry at almost exactly its historical size.** On the NO Over side the Kalshi mid sits on the mean-shift pricer; on the YES Over side it sits on the two-sided pricer. Against realised 2003–26 rates the mids are 0.2 to 0.8 points high on both sides, inside the noise of 11 games. There is no edge against the mid here.

### 6.5 What our own model says: the live sharp price

`pool_sharp878.jsonl` carries the sharp price production attaches to each pooled leg (`M: NORMAL_SHIFT`). Seven unique NFL game-total legs were pooled before start for Dec 27–28 games, all NO Over.

| Leg | Distance `k` | Sharp price | Ask | Mid | Mean shift | Two-sided | History, all seasons |
|---|---|---|---|---|---|---|---|
| JAC–DAL NO Over 74.5 | 17.5 | 0.9026 | 0.90 | 0.895 | 0.8947 | 0.8820 | 0.888 |
| CLE–BAL NO Over 61.5 | 20.0 | 0.9308 | 0.93 | 0.925 | 0.9248 | 0.9122 | 0.914 |
| TEN–LV NO Over 72.5 | 20.0 | 0.9308 | 0.92 | 0.915 | 0.9248 | 0.9122 | 0.914 |
| NYG–DET NO Over 70.5 | 20.0 | 0.9308 | 0.93 | 0.925 | 0.9248 | 0.9122 | 0.914 |
| ARI–NO NO Over 65.5 | 21.0 | 0.9438 | 0.94 | 0.935 | 0.9349 | 0.9225 | 0.925 |
| SF–KC NO Over 69.5 | 22.0 | 0.9508 | 0.95 | 0.945 | 0.9438 | 0.9319 | 0.932 |
| TB–ATL NO Over 63.5 | 22.5 | 0.9543 | 0.95 | 0.945 | 0.9479 | 0.9362 | 0.937 |
| **Mean** | | **0.9348** | 0.9314 | 0.9264 | 0.9280 | 0.9156 | 0.9177 |

- The sharp price equals `Φ(k / 13.5 + z_u)` to four decimals on all seven rows, where `z_u` is the stored `imp` field: the z-score of the de-vigged under price at the main line (0.000 on four legs, 0.021–0.032 on three). Production prices NFL game totals with a symmetric normal, SD 13.5, centred on the price-implied median. The juice term moves the centre by 0.0 to 0.4 points *down*; the historical mean sits 0.7 points *up*.
- Mean absolute gap to the mid: sharp price 0.84c, mean shift **0.21c**, two-sided 1.08c. Keeping production's juice term inside the new forms gives 0.29c and 0.95c, so the ranking does not depend on it.
- The sharp price is above the ask on all seven legs (by 0.1c to 1.1c) and 0.84c above the mid on average. That gap is the missing +0.7 mean shift, not information. It is under the 1.5c admission margin CLA-800 found in `build_rungs.py`, so it does not create boosters on its own, but it pushes every NFL NO Over toward admission and passes the `NFL_MIN_MODEL_P = 0.90` check at 17.5 points, where history says 88.8%.

A sibling brief finished during this run reports the same kind of gap on other markets: CLA-954 found the pool sharp price 2.0–3.6 points off the mid on NHL and NBA spread legs, also without outcomes. The NFL total gap here is smaller and has a named cause.

### 6.6 The booster builder (read only)

`research/live_snipe/tail_total_boosters.py:984-1032` admits an NFL total leg when the line is 58.5 or higher, the line is at least 12.0 above the consensus total, the side ask is 0.90 or higher and the model probability is 0.90 or higher. It evaluates the NO Over direction only.

| Fact | Number |
|---|---|
| NO Over at +12 with consensus 46.5 or lower, all seasons | 79.8% of 5,568 games (80.8% of 2,114 since 2015) |
| Mirror YES Over at −12 | 82.8% (83.0% since 2015) |
| Distance needed for 90% on NO Over | about 19 points (90.8–92.2% at 19.5, by era and level of total) |
| Distance needed for 95% on NO Over | about 25 points (95.4–95.8% at 25.5) |
| Same targets on YES Over | about 16 points (90.7%) and about 20.5 points |

The 12-point margin is not what protects the ticket; the 0.90 ask and model checks are. The ask check is sound because the market prices the tail correctly. The model check is the weak one, for the reason in 6.5.

### 6.7 NBA and NCAAB

| Sport | Sample | Median test | Mean of `e` | Skew | Tails (upper / lower) | Reading |
|---|---|---|---|---|---|---|
| NBA 2026-27 | 344 games | 169 over, 175 under | −0.19 ± 0.94 | +0.07 | 30/30 at 22.5, 16/16 at 27.5 | Symmetric. At the booster margin of 25: NO Over 321 of 344 (93.3%), mirror 319 of 344 (92.7%). No change indicated |
| NBA overtime | 15 games | – | – | – | 4 of 15 finish 25+ over the total, against 19 of 329 without overtime | The existing close-spread overtime veto targets the right risk |
| NCAAB game totals | 150 lined games (Nov 1 – Dec 1) | 66 over, 84 under | −2.16 ± 1.39 | +0.26 | 14/21 at 19.5, 9/8 at 25.5 | Too thin to read |
| NCAAB Kalshi totals, tight, 95c+ | 297 NO, 237 YES | – | – | – | NO Over 94.3% against 96.6c (−2.3 ± 1.8); YES Over 97.0% against 96.0c (+1.0 ± 1.3) | Same direction as NFL, z about 1.5 between sides. Shadow observation only |
| NCAAB Kalshi totals, tight, 90c+ | 1,093 NO, 1,200 YES | – | – | – | +0.1 ± 1.0 and −0.3 ± 1.1 | Level |

### 6.8 Spreads (mirror check)

NFL favourite margin against the closing spread: mean +0.09 ± 0.15, skew +0.06. Favourites win by 13.5 more than the spread in 1,164 games and fall 13.5 short in 957 (z 4.5); by 25.5 the counts are 214 and 209. So alt-spread tails are close to symmetric at the far rungs that matter for 95c+ legs and mildly favourite-heavy in the middle. No rule proposed.

### 6.9 Verdict on gap 5

- **As an edge against the mid: rejected.** Kalshi prices NFL total tails asymmetrically and correctly.
- **As a correction to our own NFL total pricing: shadow T955** (section 9). Evidence against the current symmetric form is z −6.0 over 24 test seasons, plus a 0.21c mean gap between the mean-shift form and seven live mids (0.84c for the sharp price). Seven legs on one side is an illustration, not a test; the forward quote test in section 11 is the test. This touches the live translator, so it needs Blaine's yes.
- **NBA: no change.** Totals are symmetric this season.

---

## 7. Gaps with no new data

| Gap | Standing result | Source |
|---|---|---|
| 2. NHL starting-goalie probability | Starter is predictable; tail totals do not move; a low-prior veto rescues fewer tickets than chance | CLA-189 §5, CLA-468 §0.3 |
| 3. Talent-adjusted xG | Nearest versions fail on real legs | CLA-120 |
| 4. Team-total anchor | True at team level, nothing on legs | CLA-189, CLA-468 |
| 6. Recency-of-move book weights | No per-book change timestamps on disk | CLA-653 |
| 7. NO against YES-biased flow | Not stable against the mid; in the CLA-781 universe NBA NO ceilings sit +0.2 ± 0.4 and YES floors +0.5 ± 0.7 against the mid | CLA-189, CLA-781 |
| 8. No-news line moves | Thin lead (−4.3 ± 3.0), shadow | CLA-653, CLA-689 |

---

## 8. EE² expansion

| Axis | Finding |
|---|---|
| Horizontal | NFL totals lean right; NBA totals do not; NHL is Poisson by CLA-878; NCAAB untestable this pass; NCAAF and MLB have no readable line history. The half-life pattern is NBA-only so far |
| Vertical | Data: fine. Simulation and calibration: the NFL total translator has the wrong shape. RFQ and book pricing: Kalshi has it right. Portfolio: boosters take only the over-rated side. Audit: a lint is specified in section 9 |
| Mirror | YES Over low rungs are the safer NFL tail at any distance (94.3% against 91.2% at 19.5) and our model under-rates them by 1.7 points, so they never look attractive. The market prices them fairly, so this is an accuracy fact and not an edge |
| Book reaction | Books centre the total on the median because two-way action needs a 50/50 line. Kalshi makers copy the book's alt ladder, which carries the skew. The shortcut is ours |
| Automation | The T955 shadow row runs from pool fields already present (`L`, `main`, `s0`, `mid`); no new feed |

**Sora's note.** The split between a fast-moving role and a slow-moving rate in section 4 has the same form as the NFL result: one symmetric scale forced onto something with two different scales. A check worth one slot: do NBA *team* totals in close-spread games lean right the way NFL totals do, since overtime only adds points? The 15 overtime games here suggest yes. Logged as a hypothesis, not tested.

---

## 9. Implementable output

### 9.1 T955 — NFL game-total tail audit (shadow)

```
inputs per pooled leg: sport, kind, side, line L, consensus total C, sharp_p, bid, ask
applies when: sport == NFL and kind == game_total and pre-game

k        = L − C                      for a NO Over leg      (needs k > 0)
k        = C − L                      for a YES Over leg     (needs k > 0)
optional: k' = k + 13.5 · z_u (NO Over) or k − 13.5 · z_u (YES Over) keeps production's juice
          term; the registered v1 uses plain k, and the shadow logs both
p_sym    = Φ(k / 13.435)                                    # what production computes today
p_shift  = Φ((k − 0.701) / 13.417)    NO Over
         = Φ((k + 0.701) / 13.417)    YES Over
p_skew   = Φ(k / 14.766)              NO Over
         = Φ(k / 12.211)              YES Over
p_named  = p_shift for NO Over, p_skew for YES Over   # the pricer each side's Kalshi mid sits on
p_use    = min(p_named, mid)          # never above the mid; standing rule from CLA-181..212
flag SYM_TAIL_OVERSTATED  if side is NO Over and sharp_p − p_shift ≥ 0.005
flag SYM_TAIL_UNDERSTATED if side is YES Over and p_skew − sharp_p ≥ 0.010
```

Constants are the expanding fit on 1999–2025 (7,276 games) and are frozen for the rest of the 2026 season. Lookup table at common distances is in `CLA-955_scripts/t955_nfl_total_tail_table.json`:

| `k` | symmetric | NO Over, shift | NO Over, two-sided | YES Over, shift | YES Over, two-sided |
|---|---|---|---|---|---|
| 12 | 0.814 | 0.800 | 0.792 | 0.828 | 0.837 |
| 16.5 | 0.890 | 0.881 | 0.868 | 0.900 | 0.912 |
| 19.5 | 0.927 | 0.919 | 0.907 | 0.934 | 0.945 |
| 22.5 | 0.953 | 0.948 | 0.936 | 0.958 | 0.967 |
| 25.5 | 0.971 | 0.968 | 0.958 | 0.975 | 0.982 |
| 28.5 | 0.983 | 0.981 | 0.973 | 0.985 | 0.990 |

### 9.2 Half-life projection (model-input shadow only)

```
minutes_proj   = EW mean of minutes, half-life 3 games
points_proj    = (EW points / EW minutes, half-life 20) × EW minutes(half-life 3)
rebounds_proj  = (half-life 40 rate) × minutes(half-life 3)
assists_proj   = (half-life 20 rate) × minutes(half-life 2)
requires 5+ earlier games this season; no leg tilt is derived from it
```

### 9.3 Shadow-output schema

One JSON line per pooled NFL game-total leg per build, appended to a research-side file (suggested `research/claude_architect/reports/CLA-955_scripts/shadow_t955.jsonl`):

```json
{"ts": "2026-12-30T07:14:00-08:00", "rule": "T955_v1", "ticker": "KXNFLTOTAL-26DEC27CLEBAL-62",
 "side": "no", "line": 61.5, "consensus_total": 41.5, "k": 20.0, "books": 22,
 "sharp_p": 0.9308, "bid": 0.92, "ask": 0.93, "mid": 0.925,
 "p_sym": 0.9317, "p_shift": 0.9248, "p_skew": 0.9122, "p_use": 0.9248,
 "flags": ["SYM_TAIL_OVERSTATED"], "protected_picks": true,
 "outcome": null, "shadow_stake_usd": 0.0}
```

Seven such rows for the sealed Dec 27–28 games are registered, without outcomes, in `CLA-955_scripts/reg955_nfl_no_over_sealed.jsonl`.

### 9.4 Prototype

`CLA-955_scripts/cla955_t955_shadow.py` implements 9.1 and 9.2 as pure functions with no I/O beyond reading a pool JSON passed by path. It was not executed in this runner. Desk-check values to assert when it is first run: `nfl_total_tail("no", 61.5, 41.5)` returns `p_sym 0.9317, p_shift 0.9248, p_skew 0.9122`.

### 9.5 Standing rules, as they apply

- Nothing here changes ticket construction. Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. T955 touches game totals only.
- A Dabble slip is always exactly 16 legs; nothing here adds or drops a Dabble leg.
- If any future lint removes a ceiling leg, the replacement is a different player, never a tighter rung on the same player.
- Stakes are in dollars; every shadow row carries `shadow_stake_usd: 0.0`.
- Six core sports only.

---

## 10. What this means for each priority

| Priority | Finding from this pass |
|---|---|
| Protected star floors | No new input. Minutes role change, frozen-projection gap and the red light all fail against the mid on 513 YES floors. Keep the 96c+ own-mid rule from earlier briefs |
| Right-tail breakouts / NO ceilings | Players whose minutes have risen 2+ are not worse NO ceilings (306 legs, +1.2 ± 1.5). No veto |
| Tail-total and spread boosters | NFL NO Over is the fat tail; our model over-rates it by about 1.2 points at 20 points of distance and Kalshi does not. Use `min(p_shift, mid)`. NBA symmetric. NFL alt spreads near-symmetric at far rungs |
| Dabble 16-leg accuracy | Not tested; no new graded Dabble legs on disk |
| Combo multiplier efficiency | A ticket priced with the sharp price over-states its win chance by 0.6% to 2.0% (relative) for each NFL NO Over total leg it holds (0.9308 against 0.9248 or 0.9122 at 20 points) |
| Pre-bet and post-mortem audit | Add the T955 flag to the shadow audit. In post-mortems, grade NFL total legs against `p_shift`, not the sharp price |

---

## 11. Promotion criteria

**T955 (translator audit).** It is a change to how we price, so it cannot be promoted by this brief.

| Gate | Requirement | Status |
|---|---|---|
| Historical walk-forward | Paired Brier against the symmetric form, t ≤ −3.0 on far tails | Met: −143 ± 24, z −6.0, 24 seasons; z −4.8 on 2019–26 |
| Forward quote test (pre-registered) | On at least 100 unique pre-game NFL total legs across at least 30 games, both sides, mean absolute gap to the tight mid is smaller for the chosen pricer than for the sharp price, paired t ≥ 3.0 by game | Open. Today: 7 legs, one side, 0.21c against 0.84c |
| Forward outcome test | Not required. Separating 93.5% from 91.6% at z 3 needs about 1,800 independent legs; the season supplies roughly 10 a week | Stated so nobody waits for it |
| Single-contract paper test | Log `p_use` beside every NFL total leg considered, $0.00 stake, for the rest of the season | Open |
| Multiple testing | Three pricer forms were tried; the forward test must name one before it starts. This report names **mean shift** for NO Over and **two-sided** for YES Over | Registered |
| Holdout | Dec 27+ outcomes stay sealed | Kept |
| Sign-off | Blaine sees it and says yes | Open |

**Kill rule.** If the forward quote test shows the sharp price closer to the mid than the named pricer at paired t ≥ 2, retire T955.

**Half-life leg tilt and the Kalshi red light.** Closed. Re-open only with a new season of priced legs.

---

## 12. Multiple-testing ledger

Recorded in `CLA-955_scripts/multiple_testing_ledger.jsonl`. Counts of looks in this brief:

| Family | Looks | Best result | Counted as |
|---|---|---|---|
| Half-life grid (2025-26 fit) | 7 minutes + 3 × 49 pairs | selection only | fit, not a test |
| Season-forward comparisons | 8 | z −7.3 (minutes) | confirmatory, pre-specified |
| Leg bucket cells | 24 | z 1.7 favourable; one half-sample red cell at z −2.2 that reverses in the other half | exploratory, null |
| Leg offset walk-forwards | 6 | all positive | null |
| Dec 26 forward cells | 12 | wrong sign | null |
| NFL distribution and splits | 1 + 5 splits | z 9.5 (tail counts) | descriptive |
| NFL pricer walk-forward | 3 forms × 12 cells + 4 pooled | z −6.0 | one pre-stated contrast (shift against symmetric, far tails) |
| Kalshi ladder and pool audit | 4 distances + 7 legs | quote-only | descriptive |
| NBA, NCAAB totals; NCAAB Kalshi side cells | 2 + 8 | z about 1.5 | null |

About 240 looks in all. The one result offered for review has a pre-stated contrast at z −6.0, which clears a Bonferroni bar for that count (z about 3.7).

---

## 13. Files

All under `research/claude_architect/reports/CLA-955_scripts/`:

| File | Content |
|---|---|
| `README.md` | Programs for every stage, in run order |
| `hl955.jsonl` | As-of half-life features per player-game, both seasons, plus a `NEXT` state row per player |
| `out_h2_rmse_grid.json`, `out_h2b_frozen_forward.json` | Section 4.2 and 4.3 |
| `lg955.jsonl`, `lg955_d26.jsonl`, `map955.json` | Real legs joined to features; Dec 26 join; ticker-code to player-id map (231 of 274 codes) |
| `out_l1_leg_buckets.json`, `out_l2_leg_walkforward.json`, `out_l3_dec26_forward.json` | Sections 4.4 and 5 |
| `out_m2_nfl_sym_vs_side.json`, `out_m3_nfl_pricers.json`, `out_m4_nfl_by_total_level.json` | Section 6.2 and 6.3 |
| `nfl_total_ladder_raw.jsonl`, `out_m6_nfl_pool_audit.json` | Sections 6.4 and 6.5 (quotes only) |
| `cbb955.jsonl` | 227 NCAAB finals before the seal, 150 with a total |
| `t955_nfl_total_tail_table.json`, `reg955_nfl_no_over_sealed.jsonl` | Section 9 |
| `cla955_t955_shadow.py` | Unexecuted prototype |
| `multiple_testing_ledger.jsonl` | Section 12 |
