# CLA-085 — NBA and NCAAB Extreme Tail-Total and Alt-Spread Boosters: Pace, Injury and Blowout Filters

Claude Architect, Worker 2. Written Dec 26 2026, 6:40–7:05 PM PT. Research and specification only.
Nothing in this report is a recommendation to place, quote or request anything. No order, RFQ, database, daemon or production file was touched.

Evidence tags: **[M]** measured in this session from files on disk; **[R]** read from a repo file; **[C]** computed from numbers stated here; **[U]** unverified.

---

## 0. Read this first

1. **Tooling.** Python and DuckDB were refused in this runner, so every number here comes from single-line `jq` programs over JSON/CSV extracts. The Odds API parquet closes (multi-season NBA and NCAAB) stayed unread. All line history is therefore **one season**: NBA 344 games (Oct 20–Dec 25 2026), NCAAB 2,233 lined Division I games (Nov 1–Dec 23 2026). Lines are DraftKings values saved in ESPN summaries; their capture time is not certified.
2. **The two paid feeds cannot be backtested.** `data/_guardian_paid_feeds/kenpom/` and `.../cleaning_the_glass/` each hold a single snapshot dated Dec 26 2026. A snapshot contains every game it would be asked to predict. §6 measures that leak: the KenPom-implied total "predicts" the total residual with r = 0.49, and all of that is the game's own result inside the rating. Filters were therefore built from **as-of twins** (season-to-date box sums that use only earlier games), and each twin is mapped to its vendor column for forward logging.
3. **NCAAB is research-only.** The production gate refuses every NCAAB leg (`research/live_snipe/preplacement_gate.py:16-17,82,2108`, CoS-037, `allow_ncaab=False`) and the booster-universe note records the same owner rule [R]. NCAAB output below is a shadow specification. Lifting the ban is the owner's decision and is not proposed here.
4. **Extracts** are in `research/claude_architect/reports/CLA-085_scripts/` (README lists each file).

---

## 1. Bottom line

1. **There is no fixed NBA or NCAAB rung that behaves like NHL NO Over 9.5.** A fixed line hits 90%+ only in some games: NBA NO Over 250.5 hit 96.0% when the close was under 225 and 84.4% when it was 232.5 or higher; "NO favourite wins by 24.5+" hit 93.7% for favourites under 4.5 and 82.6–83.9% for favourites of 9 or more [M] (§4.2). The equivalent is a **fixed distance from the closing line**.
2. **Line-relative ladders, pooled over all games, are the model that survives walk-forward testing** [M]:

   | Leg (distance from close) | NBA hit % (n = 344) | NBA lower bound | NCAAB hit % (n = 2,233) | NCAAB lower bound |
   |---|---|---|---|---|
   | NO Over, total + 25 / + 30 / + 35 | 93.31 / 95.93 / 97.38 | 90.17 / 93.29 / 95.10 | 93.46 / 95.97 / 97.58 | 92.36 / 95.07 / 96.86 |
   | YES Over, total − 25 / − 30 / − 35 | 92.73 / 96.22 / 97.97 | 89.49 / 93.64 / 95.86 | 93.78 / 96.82 / 98.79 | 92.70 / 96.01 / 98.25 |
   | NO favourite by more than spread + 20 / + 25 / + 30 | 91.57 / 95.35 / 97.67 | 88.15 / 92.58 / 95.48 | 94.98 / 97.81 / 99.42 | 94.00 / 97.11 / 99.01 |
   | NO underdog wins by over 20.5 / 25.5 (NBA) | 96.51 / 99.13 | 94.00 / 97.47 | band-specific, §5.2 | |

   Lower bound = Wilson 95%. A 95% claim on the lower bound needs **35 points on an NBA total, 30 on an NBA spread, 30 on an NCAAB total and 25 on an NCAAB spread**.
3. **Out-of-sample calibration is good.** Expanding-window tables fitted only on earlier games, scored on later ones: NCAAB 90–95% bin 92.58 → 91.91 (−0.67 ± 0.35 points), 95–98% bin 96.65 → 96.49 (−0.16 ± 0.23), 98%+ 99.08 → 99.03 (1,630 test games, 26,080 legs). NBA 90–95% bin 92.55 → 94.73 (+2.18 ± 0.84), 95–98% 96.73 → 97.33 (+0.60 ± 0.65) on 147 test games [M] (§4.6, §5.6).
4. **A spread-band-conditional table did not beat the pooled table out of sample.** Brier scores were equal to the fourth decimal in NCAAB (NO Over 0.0576 vs 0.0577; YES Over 0.0487 vs 0.0487; NO favourite 0.0444 vs 0.0445) [M]. Filters are small next to tail noise. Being line-relative does matter: for "NO underdog by X" legs it cut NCAAB Brier from 0.0597 to 0.0554.
5. **Pace, offensive and defensive efficiency, rest and garbage-time tendency add nothing measurable once the closing line is known.** NBA, 266 games with as-of features: no feature moves the total residual by more than 1.6 points per SD (SE 1.06). NCAAB, 1,424 games: expected pace moves it −0.10 ± 0.44 [M] (§4.3, §5.3). The market prices pace and efficiency. These stay shadow features.
6. **Three filters have support and are specified as shadow rules, not gates** [M]:
   - **NCAAB NO Over is safer at spreads of 25+** (overtime 0.3% against 8.5% at spreads under 7): +25 hit 96.4% (325/337); November 95.3%, December 98.4%.
   - **NCAAB YES Over is unsafe at spreads of 25+ and safest at 12–24.5:** −30 hit 94.96% (320/337) against 98.61% (496/503). The 25+ shortfall was −2.67 SE out of sample and holds in both finer bands (25–29.5: 7 busts in 149; 30+: 10 in 188; 12–24.5: 7 in 503).
   - **NBA YES Over is weaker in near-pick'em games:** −25 hit 96.99% (129/133) with a favourite of 7+ against 90.05% (190/211) below 7, z ≈ 2.7, same sign in both halves of the season. The shortfall sits at spreads of 4 or less (18 busts in 126 games); spreads of 4.5–6.5 had 3 in 85. The cut is not pinned and no mechanism is known.

   **Two NBA cell results looked strong and failed a finer-band check; they are not rules** (§4.4). "Underdog missing 60+ minutes → NO favourite + 20 hits 98.1%" is driven by one band (60–80 minutes: 0 busts in 31) while the band next to it is the worst in the table (45–60 minutes: 9 busts in 47). "Favourites of 10.5+ bust NO favourite + 25 more often" is driven by spreads of 10–12.5 (6 busts in 35); spreads of 13+ had none in 23.
7. **Garbage time helps NBA ceilings a little and NCAAB ceilings not at all.** NBA leaders give back 1.4–4.3 points in the fourth quarter after leading by 20+, and those fourth quarters run 2.5–3.9 points slower than the first three. NCAAB leaders **extend** leads by 2.0–4.4 points over the last ten minutes when ahead by 15+ [M] (§4.5, §5.5). Neither effect is large enough to move a rung.
8. **The existing BP-88 NBA rule is sound; its two NBA vetoes are not supported here.** The worst admissible leg (NO Over 255.5+ and 25+ over consensus) hit 95.64% (329/344). Vetoing close spreads or fast team pace changed that by 2.5 points with z ≈ 0.9 (§4.7). BP-88's own pace input is a referee-crew number, which was not tested.
9. **Real Kalshi legs.** 382 settled game-level NBA and NCAAB contracts bought at 90¢ or more hit 92.15% against a mean ask of 92.52¢ (−0.37 ± 1.11 points, 21 dates). NBA legs: 101/106 = 95.3%. NCAAB legs: 251/276 = 90.9%, and NCAAB totals at 90–95¢ hit 83.6% (102/122) [M] (§7). These are selected legs on few dates; the NCAAB total number is a warning, not an estimate.
10. **YES-only series** (the NO side cannot be a combo leg): `KXNBAGAME`, `KXNBA1H`, `KXNBA1Q`, `KXNBARACE`, `KXNCAAMB1H`, `KXNCAAWBGAME` [R]. Every tail-total and alt-spread series listed for NBA and men's NCAAB allows both sides (§2.2).

---

## 2. Scope, standing rules and Kalshi series map

### 2.1 Rules carried into every output

- Six core sports only. This brief covers NBA and NCAAB. No soccer, tennis, UFC or other sport appears below.
- Every Kalshi parlay keeps Protected Picks enabled. `*PROT` stays mandatory on every YES player prop. The legs here are game-level (totals, spreads); no `*PROT` series exists for them, so they ride inside a protected ticket and never replace a `*PROT` prop.
- Dabble slips are exactly 16 legs. A booster used on Dabble replaces a weaker leg; it is never a 17th.
- If a safer ceiling rung is at its exposure cap, switch to a different game (or a different player, for a prop ceiling). Never drop to a tighter rung on the same game.
- True hit probability and calibration rank ahead of quote EV. Stakes are in dollars.
- Research, specification and prototype only.

### 2.2 Series map, Dec 26 2026 5:00 PM PT snapshot [R: `research/discovery/gb145_rfq_experiments/series_table.json`]

| Series | Markets listed | Sides usable in a combo | Tight 80–98¢ sides (YES / NO) | Use here |
|---|---:|---|---|---|
| `KXNBATOTAL` | 203 | both | 31 / 43 | NO Over ceilings, YES Over floors |
| `KXNBATOTALPRECISE` | 4,716 | both | 58 / 67 across open dates | One-point ladder; finer rung choice, wider spreads |
| `KXNBASPREAD` | 231 | both | 5 / 74 | NO "team wins by over X.5" (favourite or underdog) |
| `KXNBATEAMTOTAL` | 228 | both | 45 / 59 | Covered in CLA-073 §4.3; not re-tested here |
| `KXNBA1HSPREAD`, `KXNBA1HTOTAL` | 76, 76 | both | 0 / 37, 16 / 19 | No period lines on disk; out of scope here |
| `KXNBA1QSPREAD`, `KXNBA1QTOTAL` | 39, 39 | both | 0 / 20, 9 / 10 | Same |
| **`KXNBAGAME`** | 66 | **YES only** | 2 / 0 | A "NO underdog" must be bought as YES favourite |
| **`KXNBA1H`, `KXNBA1Q`, `KXNBARACE`** | 18, 15, 10 | **YES only** | 1 / 0, 0, 0 | Not booster series |
| `KXNCAAMBTOTAL` | 128 | both | 0 (games two days out) | Shadow only (ban) |
| `KXNCAAMBSPREAD` | 123 | both | 0 | Shadow only (ban) |
| `KXNCAAMBGAME` | 242 | both | 20 / 24 across open dates | Shadow only (ban) |
| **`KXNCAAMB1H`** | 6 | **YES only** | 0 | Not a booster series |
| **`KXNCAAWBGAME`** | 166 | **YES only** | 14 / 0 | Out of scope: no women's line history on disk |
| `KXNCAAWBSPREAD`, `KXNCAAWBTOTAL` | 18, 22 | both | 0 | Out of scope: no history |

Notes:
- On Dec 26 all 69 tight `KXNBASPREAD` sides were NO. The practical alt-spread booster is NO on "team wins by over X.5".
- The snapshot includes games already in play (CLA-073 §7.2). Counts are supply, not pre-game supply.
- Rungs seen in the examples file: totals 192.5, 235.5, 241.5, 254.5; spreads 11.5, 22.5, 24.5, 34.5 [R]. The full rung grid was not captured [U].

### 2.3 Placement status of each leg family (as read at 6:57 PM PT; `preplacement_gate.py` 4,060 lines, `tail_total_boosters.py` 1,281 lines, both unmodified in the working tree) [R]

| Family | Gate today | Status of this report's rule |
|---|---|---|
| NBA NO Over (`KXNBATOTAL`) | Admitted only through BP-88: line ≥ 255.5, line − consensus total ≥ 25, side ask ≥ 0.90, model_p ≥ 0.90, side spread ≤ 4¢, plus fast-pace and close-spread vetoes (`tail_total_boosters.py:48-53,984-1032`). Still obeys BP-87: one ticket per NO leg per slate (`preplacement_gate.py:2416-2420,3551`) | Audit in §4.7. No change proposed without owner review |
| NBA YES Over floors | No BP-88 path | Shadow |
| NBA NO spread (`KXNBASPREAD`) | No BP-88 path (`TAIL_TOTAL_SERIES` holds totals only) | Shadow |
| Any NCAAB leg | Refused (CoS-037) | Shadow only |

---

## 3. Data and method

### 3.1 Sources

| Sport | File | Rows | Content |
|---|---|---:|---|
| NBA | `CLA-077_scripts/nba_games.jsonl` (from `data/raw/nba_v2/summary`) | 344 | DraftKings opening and closing total and home spread, quarter scores |
| NBA | `data/raw/nba_v2/summary/4019*.json` → `CLA-085_scripts/nba_teambox_raw.jsonl` | 344 | Team box (FGA, FTA, OREB, turnovers) for possessions |
| NBA | `CLA-058_scripts/pg2.jsonl` | 6,667 | Schedule-based absences with strictly prior minutes and points baselines |
| NBA | `CLA-048_scripts/garbage_scoreclock_2026_27.jsonl` | 344 | Score-eligible garbage seconds per game |
| NCAAB | `CLA-061_scripts/feat.jsonl` | 2,233 | DraftKings close, residuals, as-of tempo and four-factor features |
| NCAAB | `CLA-044_scripts/analysis_2027.jsonl` | 2,757 | Team names, rest days, opening total |
| NCAAB | `CLA-061_scripts/pbp_marks.jsonl` | 2,747 | Score at half, 10:00, 5:00, 2:00, regulation end |
| Feeds | `kenpom/2026-12-26/summary27.csv`, `cleaning_the_glass/2026-12-26/league_summary_12_26_2026.csv` | 365, 30 | One snapshot each |
| Kalshi | `CLA-057_scripts/dataset_a_dedup.jsonl` | 1,341 game-level rows | Settled real contracts with ask and outcome |

Coverage gaps: the NBA folder holds 344 of roughly 457 games played; only 13 games fall between Nov 16 and Nov 30. As-of NBA features need five earlier games per team, which leaves 266 games.

### 3.2 Rungs

`tres` = final total − closing total. `fs` = favourite's closing spread (positive). `fm` = favourite's final margin. `mres` = `fm − fs`.

| Family | Kalshi leg at rung R | Hits when | Offset used for the table |
|---|---|---|---|
| NO Over | NO on "Over R" | final ≤ R − 0.5 | k = floor(R − total); hit ⇔ `tres ≤ k` |
| YES Over | YES on "Over R" | final ≥ R + 0.5 | k = ceil(total − R); hit ⇔ `tres > −k` |
| NO favourite | NO on "favourite wins by over R" | `fm` ≤ R − 0.5 | k = floor(R − fs); hit ⇔ `mres ≤ k` |
| NO underdog | NO on "underdog wins by over R" | underdog margin ≤ R − 0.5 | absolute rung; line-relative form: hit ⇔ `mres ≥ −(floor(R) + fs)` |

A leg is scored at the largest tabulated offset not above its own, never by extrapolation.

### 3.3 As-of features (exact definitions)

NBA twin (`CLA-085_scripts/nba_feat.jsonl`), each computed from the team's earlier games only:

| Field | Definition |
|---|---|
| `pace` | Mean of game possessions per 48 minutes; possessions = mean over both teams of FGA − OREB + TOV + 0.44·FTA; scaled by 240 / (240 + 25·overtime periods); shrunk toward the league as-of mean with weight 5 games |
| `ortg`, `drtg` | 100 × Σ points for (against) ÷ Σ possessions; same shrinkage |
| `xt` | (pace_h + pace_a − league pace) × (ortg_h + drtg_a + ortg_a + drtg_h − 2·league rating) / 100 |
| `xm` | (same pace term) × ((ortg_h − drtg_h) − (ortg_a − drtg_a)) / 100 + 2.5 |
| `rest`, back-to-back | Days since the previous game; back-to-back = `rest` < 1.5 |
| `amar`, `bsh` | Mean absolute margin; share of earlier games decided by 20+ |
| `gt` | Mean garbage seconds per earlier game. CLA-048 score rule: fourth quarter and margin ≥ 25 with more than 9:00 left, ≥ 20 with 6:00–9:00 left, ≥ 10 inside 6:00 |
| `vout`, `pout` | Sum of baseline minutes (mean of previous 10 played) and of prior-20 mean points over roster players with baseline ≥ 15 minutes who did not play |
| `vnew`, `pnew` | The same, restricted to players who played the team's previous game |
| `star` | Count of absent players with prior-20 mean points ≥ 18 and baseline ≥ 28 minutes |

The league as-of means use games that tipped at least 12 hours earlier. The absence fields use the **realised** lineup, which equals the final injury report at tip. A T−60 build must read OUT and DOUBTFUL statuses instead (job J4).

NCAAB twin: CLA-061's fields, unchanged. `nhat` expected possessions; `tf`, `td` as-of tempo of favourite and underdog; `r3`, `d3` three-point attempt rate for and against; `ftr`, `dftr` free-throw rate; `pfr` fouls per possession; `tor`, `dtor` turnover rate; `em` raw margin per 100 possessions times g/(g + 6). Requires four earlier Division I games per team (1,424 games).

### 3.4 Statistics

- Mean shift: slope of the residual on the standardised feature, SE = SD/√n.
- Dispersion: `b = mean(x_std·(z² − 1))/2`, SE = √(2/n)/2. Positive `b` means wider tails at high feature values.
- Walk-forward: expanding window. Every prediction uses only games on earlier dates. NBA test blocks Nov 16–Dec 5, Dec 6–15, Dec 16–25 (training sizes 197, 236, 290). NCAAB weekly blocks from Nov 15 (training sizes 603, 906, 1,247, 1,572, 1,821, 2,068).
- Models scored: **pooled** line-relative table; **banded** table (spread bands, shrunk to the pooled rate with 50 pseudo-games); for underdog legs, an **absolute** constant table as the naive baseline.
- Calibration errors are clustered by game (a game contributes up to 16 nested legs). Real-leg errors are clustered by date.
- Thirteen NBA and eighteen NCAAB features were screened. One or two results near 2 SE are expected by chance in each screen.

---

## 4. NBA results [M]

Sample: 344 games; 15 overtime games (4.4%). Total residual mean −0.19, SD 17.44 (17.08 without overtime). Margin residual mean −0.32, SD 14.17. Closing totals 204.5–246.5 (mean 226.3); mean favourite spread 6.2.

### 4.1 Line-relative ladder

| Offset k | NO Over (total + k) | YES Over (total − k) | NO favourite by more than (spread + k) |
|---:|---:|---:|---:|
| 15 | 78.78 | 80.52 | 85.47 |
| 18 | 85.47 | 86.63 | 88.66 |
| 20 | 88.37 | 89.53 | 91.57 |
| 22 | 90.70 | 90.41 | 93.02 |
| 25 | 93.31 | 92.73 | 95.35 |
| 28 | 95.35 | 95.35 | 97.09 |
| 30 | 95.93 | 96.22 | 97.67 |
| 33 | 97.09 | 97.38 | 98.26 |
| 35 | 97.38 | 97.97 | 98.84 |
| 40 | 98.55 | 98.84 | 99.13 |

| NO underdog wins by over | 9.5 | 14.5 | 15.5 | 19.5 | 20.5 | 24.5 | 25.5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| All games | 85.17 | 91.57 | 92.15 | 95.64 | 96.51 | 98.26 | 99.13 |
| Favourite spread ≥ 4.5 (n = 218) | | | 95.41 | | 98.17 | | |
| Favourite spread < 4.5 (n = 126) | 76.98 | 85.71 | | 92.86 | 93.65 | 96.03 | 97.62 |
| Favourite spread ≥ 9 (n = 79) | 94.94 | 98.73 | | 100 | | 100 | |

Wilson 95% lower bounds for the rungs a booster would use:

| Leg | Hits / n | Hit % | Lower bound |
|---|---|---:|---:|
| NO Over + 25 / + 30 / + 35 / + 40 | 321, 330, 335, 339 / 344 | 93.31 / 95.93 / 97.38 / 98.55 | 90.17 / 93.29 / 95.10 / 96.64 |
| YES Over − 25 / − 30 / − 35 / − 40 | 319, 331, 337, 340 / 344 | 92.73 / 96.22 / 97.97 / 98.84 | 89.49 / 93.64 / 95.86 / 97.05 |
| NO favourite + 20 / + 25 / + 30 / + 35 | 315, 328, 336, 340 / 344 | 91.57 / 95.35 / 97.67 / 98.84 | 88.15 / 92.58 / 95.48 / 97.05 |
| NO underdog by over 20.5 / 25.5 | 332, 341 / 344 | 96.51 / 99.13 | 94.00 / 97.47 |
| NO underdog by over 20.5, spread ≥ 4.5 | 214 / 218 | 98.17 | 95.38 |

### 4.2 The absolute rungs named in the brief

| NO Over rung | All | Close < 225 (n = 151) | Close 225–232 (n = 103) | Close ≥ 232.5 (n = 90) |
|---|---:|---:|---:|---:|
| 245.5 | 85.47 | 94.04 | 79.61 | 77.78 |
| 250.5 | 90.41 | 96.03 | 87.38 | 84.44 |
| 255.5 | 94.19 | 97.35 | 92.23 | 91.11 |
| 260.5 | 97.09 | 98.01 | 96.12 | 96.67 |
| 265.5 | 97.97 | 98.68 | 97.09 | 97.78 |

| YES Over rung | All | Close < 225 | Close 225–232 | Close ≥ 232.5 |
|---|---:|---:|---:|---:|
| 190.5 | 96.80 | 94.04 | 99.03 | 98.89 |
| 195.5 | 95.06 | 91.39 | 98.06 | 97.78 |
| 200.5 | 91.86 | 85.43 | 96.12 | 97.78 |
| 205.5 | 87.50 | 78.81 | 93.20 | 95.56 |

| NO favourite wins by over | All | Spread 0–4 (n = 126) | 4.5–8.5 (n = 139) | 9–12.5 (n = 56) | 13+ (n = 23) |
|---|---:|---:|---:|---:|---:|
| 19.5 | 84.59 | 88.10 | 84.17 | 82.14 | 73.91 |
| 24.5 | 89.53 | 93.65 | 89.21 | 83.93 | 82.61 |
| 29.5 | 92.44 | 95.24 | 93.53 | 85.71 | 86.96 |
| 34.5 | 95.93 | 96.83 | 98.56 | 89.29 | 91.30 |

Reading: "NO Over 250.5" is a 96% leg in a 220-total game and an 84% leg in a 235-total game. "NO team wins by 24.5+" is a 90%+ leg only when that team is a small favourite or the underdog. A booster must be chosen by offset.

### 4.3 Pace, efficiency, rest, injuries and blowout tendency, conditional on the close

266 games with five earlier games per team. Slope = change in the residual per one SD of the feature.

Total residual (slope SE 1.06, dispersion SE 0.043):

| Feature | Slope | Dispersion b | Residual SD by tercile (low / mid / high) | NO Over + 25 bust % by tercile | YES Over − 25 bust % by tercile |
|---|---:|---:|---|---|---|
| Pace sum (both teams) | −1.55 | +0.042 | 15.63 / 18.17 / 17.74 | 4.5 / 7.9 / 7.9 | 2.3 / 6.7 / 7.9 |
| Model total − close (`xt − ou`) | −0.79 | −0.043 | 17.41 / 17.36 / 16.78 | 9.1 / 5.6 / 5.6 | 4.5 / 7.9 / 4.5 |
| Teams' mean game total − close | +0.02 | −0.025 | 17.00 / 17.95 / 16.79 | 8.0 / 7.9 / 4.5 | 3.4 / 7.9 / 5.6 |
| Closing total | −1.13 | −0.008 | 16.54 / 19.07 / 16.09 | 2.3 / 12.4 / 5.6 | 6.8 / 5.6 / 4.5 |
| Favourite spread | −0.20 | −0.046 | 18.91 / 15.76 / 17.02 | 6.8 / 6.7 / 6.7 | 12.5 / 2.2 / 2.2 |
| Open-to-close total move | +1.60 | −0.020 | 17.86 / 15.40 / 18.20 | 9.1 / 2.2 / 9.0 | 8.0 / 5.6 / 3.4 |
| Offensive rating sum | −0.08 | −0.008 | 18.31 / 15.97 / 17.47 | 8.0 / 6.7 / 5.6 | 6.8 / 2.2 / 7.9 |
| Defensive rating sum | −1.17 | −0.087 | 19.26 / 16.66 / 15.52 | 11.4 / 5.6 / 3.4 | 8.0 / 5.6 / 3.4 |
| Blowout share (20+ games) | −0.18 | −0.092 | 18.82 / 16.28 / 16.56 | 8.0 / 6.7 / 5.6 | 8.0 / 4.5 / 4.5 |
| Garbage seconds per game | +0.91 | −0.077 | 18.61 / 16.40 / 16.76 | 9.1 / 4.5 / 6.7 | 9.1 / 5.6 / 2.2 |
| Minutes out, both teams | +0.25 | −0.070 | 19.22 / 15.72 / 16.66 | 8.0 / 5.6 / 6.7 | 10.2 / 2.2 / 4.5 |
| Points out, both teams | +0.01 | −0.055 | 18.73 / 16.73 / 16.33 | 9.1 / 5.6 / 5.6 | 8.0 / 4.5 / 4.5 |
| Newly-out points | +0.63 | −0.053 | 18.31 / 17.37 / 16.08 | 6.8 / 6.7 / 6.7 | 8.0 / 5.6 / 3.4 |

Margin residual (slope SE 0.86, dispersion SE 0.043):

| Feature | Slope | Dispersion b | Mean residual by tercile | NO favourite + 20 bust % by tercile |
|---|---:|---:|---|---|
| Favourite spread | −0.02 | −0.065 | −0.49 / −0.21 / −1.44 | 8.0 / 7.9 / 9.0 |
| Model margin − spread | −0.35 | −0.037 | −0.01 / −0.11 / −2.02 | 9.1 / 9.0 / 6.7 |
| Spread move toward favourite | −0.58 | −0.002 | −0.74 / −1.51 / +0.11 | 4.5 / 9.0 / 11.2 |
| Closing total | +0.05 | +0.047 | −1.59 / −0.03 / −0.53 | 8.0 / 7.9 / 9.0 |
| Rest difference (favourite − underdog) | −0.05 | +0.032 | +0.59 / −3.10 / +0.38 | 6.8 / 5.6 / 12.4 |
| **Underdog minutes out** | **−1.96** | +0.045 | +1.57 / −2.14 / −1.54 | 5.7 / 9.0 / 10.1 |
| Underdog newly-out points | −0.71 | +0.107 | −0.09 / −0.07 / −1.97 | 8.0 / 5.6 / 11.2 |
| Favourite blowout share | +1.24 | −0.025 | −1.82 / −1.65 / +1.31 | 8.0 / 6.7 / 10.1 |
| Both teams' mean absolute margin | +0.62 | −0.101 | −2.68 / +1.50 / −0.98 | 8.0 / 10.1 / 6.7 |
| Garbage seconds, both teams | +0.05 | −0.061 | −1.70 / +1.96 / −2.41 | 8.0 / 12.4 / 4.5 |

Reading:
- **Pace and efficiency are priced.** The model-versus-market total gap has r = −0.05 with the residual. No total feature reaches 2 SE on the mean. Two dispersion slopes sit at 2 SE (defensive rating, blowout share), which is the chance expectation for 13 features.
- **Garbage-time tendency does not predict either residual** (+0.91 ± 1.06 and +0.05 ± 0.86).
- **Underdog minutes out** is the one mean effect past 2 SE (z = 2.3). Its tail does not follow: the NO favourite + 20 bust rate *rises* across the terciles (5.7 / 9.0 / 10.1). §4.4 shows why the cell version of this result is not usable.
- Slow matchups (pace sum at least 0.5 SD below average, n = 85) had both tails thinner: NO Over + 25 95.3% against 92.3%, YES Over − 25 97.6% against 92.8% (two-sided z ≈ 2.0). The pace range is only ±2.5%, which cannot produce a 13% SD gap by possessions alone, so this is treated as probable noise and logged.

### 4.4 Cells, with split-half checks

| Cell | n | Total SD | Margin residual mean | Overtime % | NO Over + 25 | NO Over + 30 | YES Over − 25 | NO fav + 20 | NO fav + 25 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 344 | 17.44 | −0.32 | 4.4 | 93.3 | 95.9 | 92.7 | 91.6 | 95.3 |
| Spread ≤ 3 | 86 | 17.50 | −1.29 | 1.2 | 94.2 | 95.3 | 90.7 | 93.0 | 95.3 |
| Spread 3.5–6.5 | 125 | 17.42 | +0.67 | 6.4 | 95.2 | 97.6 | 89.6 | 92.8 | 96.0 |
| Spread 7–10 | 75 | 17.82 | −2.09 | 2.7 | 89.3 | 94.7 | 97.3 | 93.3 | 98.7 |
| Spread ≥ 10.5 | 58 | 16.67 | +1.29 | 6.9 | 93.1 | 94.8 | 96.6 | 84.5 | 89.7 |
| Close ≥ 236 | 39 | 18.71 | −0.81 | 5.1 | 94.9 | 94.9 | 92.3 | 94.9 | 94.9 |
| No back-to-back | 236 | 16.83 | −1.13 | 3.8 | 93.6 | 95.8 | 94.9 | 91.9 | 95.8 |
| One team on a back-to-back | 74 | 18.83 | +0.05 | 8.1 | 89.2 | 94.6 | 89.2 | 90.5 | 95.9 |
| Both on a back-to-back | 18 | 17.61 | +2.44 | 0 | 100 | 100 | 88.9 | 94.4 | 94.4 |
| No star out | 148 | 18.20 | −0.40 | 4.7 | 90.5 | 93.9 | 94.6 | 93.9 | 94.6 |
| A star out (either team) | 118 | 15.99 | −1.11 | 3.4 | 96.6 | 98.3 | 94.1 | 89.0 | 95.8 |
| Underdog minutes out ≥ 60 | 52 | 15.01 | **−5.60** | 1.9 | 98.1 | 98.1 | 94.2 | 98.1 | 98.1 |
| Both teams' minutes out < 40 | 86 | 19.17 | +0.10 | 7.0 | 91.9 | 94.2 | 90.7 | 95.3 | 96.5 |
| Oct 20–Nov 15 | 197 | 18.11 | +1.39 | 5.6 | 91.9 | 94.9 | 91.4 | 90.4 | 93.9 |
| December | 134 | 16.54 | −2.04 | 2.2 | 95.5 | 97.8 | 94.0 | 92.5 | 97.0 |

Split-half checks (earlier period / later period):

| Rule | Earlier | Later | Verdict |
|---|---|---|---|
| YES Over − 25: spread ≥ 7 vs < 7 (halves split at Nov 12) | 93.8% (n = 64) vs 88.0% (108) | 100% (69) vs 92.2% (103) | Same sign twice; pooled z ≈ 2.7. Band check below: real but the cut is not pinned. **Shadow demotion** |
| NO favourite + 25: spread ≥ 10.5 vs < 10.5 | 87.5% (32) vs 96.4% (140) | 92.3% (26) vs 96.6% (146) | Same sign twice, z ≈ 1.65, but one band carries it (below). **Not supported; log only** |
| Underdog minutes out ≥ 60: margin residual (split at Dec 1) | −3.23 ± 4.61 (15) vs +1.13 ± 1.32 (117) | −6.55 ± 1.70 (37) vs −0.32 ± 1.43 (97) | Same sign twice, yet the tail is not monotone (below). **Not supported; log only** |
| Star out: NO Over + 25 (split at Dec 1) | 95.0% (40) vs 89.1% (92) | 97.4% (78) vs 92.9% (56) | Same sign twice; pooled z ≈ 2.1; confounded with season phase. **Shadow** |
| One back-to-back: two-sided ± 25 bust | 15.2% (33) vs 14.1% (92) | 11.5% (26) vs 9.7% (103) | 1–2 points in each half. The full-sample gap (21.6% vs 11.5%) comes from the first two weeks. **Not supported** |
| Close spread (≤ 3) raises overtime | 1 overtime in 86 games | | **Not supported** (agrees with CLA-073) |

Cells with Wilson bounds:

| Cell | Hits / n | Hit % | Lower bound |
|---|---|---:|---:|
| YES Over − 25, spread ≥ 7 | 129 / 133 | 96.99 | 92.52 |
| YES Over − 30, spread ≥ 7 | 131 / 133 | 98.50 | 94.68 |
| YES Over − 25, spread < 7 | 190 / 211 | 90.05 | 85.26 |
| YES Over − 30, spread < 7 | 200 / 211 | 94.79 | 90.91 |
| NO favourite + 25, spread ≥ 10.5 | 52 / 58 | 89.66 | 79.21 |
| NO favourite + 30, spread ≥ 10.5 | 56 / 58 | 96.55 | 88.27 |
| NO favourite + 35, spread ≥ 10.5 | 57 / 58 | 98.28 | 90.86 |
| NO favourite + 25, spread < 10.5 | 276 / 286 | 96.50 | 93.68 |
| NO favourite + 20, underdog minutes out ≥ 60 | 51 / 52 | 98.08 | 89.88 |
| NO favourite + 20, underdog minutes out < 60 | 195 / 216 | 90.28 | 85.59 |
| NO Over + 25, a star out | 114 / 118 | 96.61 | 91.61 |
| NO Over + 30, a star out | 116 / 118 | 98.31 | 94.03 |
| NO Over + 30, no star out | 139 / 148 | 93.92 | 88.85 |

No cell's lower bound clears the pooled rung's lower bound by enough to justify a tighter rung. The cells support **vetoes and demotions**, not promotions.

**Finer-band check.** A real effect should not reverse in the band next to the cut. Busts by band, all 344 games (268 for the absence bands):

| Favourite spread | Games | YES Over − 25 busts | YES Over − 30 busts | NO favourite + 25 busts | NO favourite + 30 busts | Total SD |
|---|---:|---:|---:|---:|---:|---:|
| 0–2 | 56 | 5 | 3 | 2 | 2 | 17.72 |
| 2.5–4 | 70 | 13 | 6 | 4 | 3 | 19.03 |
| 4.5–6.5 | 85 | 3 | 2 | 3 | 1 | 15.82 |
| 7–9.5 | 75 | 2 | 1 | 1 | 0 | 17.82 |
| 10–12.5 | 35 | 1 | 1 | 6 | 2 | 19.07 |
| 13+ | 23 | 1 | 0 | 0 | 0 | 12.46 |

| Underdog baseline minutes out | Games | Margin residual | NO favourite + 20 bust % | NO favourite + 25 bust % |
|---|---:|---:|---:|---:|
| 0–20 | 90 | +1.70 ± 1.32 | 5.6 | 2.2 |
| 20–45 | 79 | −0.89 ± 1.53 | 8.9 | 5.1 |
| 45–60 | 47 | +0.71 ± 2.57 | 19.1 | 12.8 |
| 60–80 | 31 | −7.98 ± 1.93 | 0 | 0 |
| 80+ | 21 | −2.07 ± 3.28 | 4.8 | 4.8 |

- **YES Over:** 18 of the 25 busts at − 25 came from spreads of 4 or less (14.3% of 126 games against 3.2% of 218, z ≈ 3.3 at that post-hoc cut). The effect is real enough to demote on, but 4.5–6.5 looks like the safe group, so a cut at 7 is conservative and a cut at 4 is unproven.
- **NO favourite at 10.5+:** six of the eight busts above 10 sit in the 10–12.5 band; 13+ had none. One band is not a rule.
- **Depleted underdog:** the 60–80 band is the best in the table and the 45–60 band is the worst. Moving the cut from 60 to 45 flips the conclusion (10.1% busts at 45+ against 7.1% below). The 98.1% cell is a threshold artefact.

### 4.5 Garbage time: what the fourth quarter does (329 regulation games)

| Lead after three quarters | Games | Leader's Q4 margin | Q4 total − mean of Q1–Q3 | Garbage minutes | Lead grew in Q4 |
|---|---:|---:|---:|---:|---:|
| 0–9 | 159 | −0.28 ± 0.63 | −1.24 ± 0.74 | 1.78 | 51.6% |
| 10–14 | 64 | −1.86 ± 0.78 | −0.14 ± 1.27 | 3.53 | 26.6% |
| 15–19 | 40 | −0.53 ± 1.05 | −4.12 ± 1.42 | 6.41 | 45.0% |
| 20–24 | 22 | −4.32 ± 1.70 | −3.91 ± 1.90 | 7.14 | 22.7% |
| 25+ | 44 | −1.41 ± 1.25 | −2.48 ± 1.40 | 11.39 | 43.2% |

- Leaders give back 0.5–4.3 points and the quarter runs 2.5–4.1 points slow once the lead is 15+. The sign helps NO-favourite and NO-Over ceilings and hurts YES-Over floors. The size is one tenth of a 25–35 point offset.
- The give-back does not rescue a spread ceiling. When the favourite led by 20+ after three quarters (n = 52), its Q4 margin was −1.62, yet NO favourite + 20 still busted 46.2% of the time and + 25 busted 28.8%.
- Total ceilings are decided by the same point: with the three-quarter total 15+ ahead of the line's pace (n = 51), NO Over + 25 busted 29.4%. With it 15+ behind (n = 38), YES Over − 25 busted 47.4%. These states belong to the live scanner (CLA-075), not to a pre-game filter.

### 4.6 Walk-forward calibration and Brier score

147 test games, 2,352 legs (16 per game). Offsets: totals 20/25/30/35; NO favourite 15/20/25/30; NO underdog by over 10.5/15.5/20.5/25.5.

| Family | Legs | Realized hit % | Pooled predicted % | Brier, pooled | Brier, banded | Log loss, pooled | Log loss, banded |
|---|---:|---:|---:|---:|---:|---:|---:|
| NO Over | 588 | 94.73 | 93.23 | 0.0489 | 0.0488 | 0.1972 | 0.1977 |
| YES Over | 588 | 95.07 | 93.34 | 0.0465 | 0.0453 | 0.1904 | 0.1806 |
| NO favourite | 588 | 94.56 | 92.03 | 0.0520 | 0.0522 | 0.2095 | 0.2097 |
| NO underdog (line-relative) | 588 | 92.86 | 93.86 | 0.0620 | 0.0620 | 0.2228 | 0.2238 |
| NO underdog (absolute table) | 588 | 92.86 | | 0.0642 | | 0.2409 | |

| Predicted bin (pooled) | Legs | Predicted % | Realized % | Difference ± SE (points) |
|---|---:|---:|---:|---:|
| < 85% | 91 | 82.29 | 86.81 | +4.52 ± 3.49 |
| 85–90% | 490 | 87.46 | 87.96 | +0.50 ± 1.37 |
| 90–95% | 740 | 92.55 | 94.73 | +2.18 ± 0.84 |
| 95–98% | 862 | 96.73 | 97.33 | +0.60 ± 0.65 |
| 98%+ | 169 | 99.34 | 99.41 | +0.06 ± 0.59 |

Per rung, realized against predicted: NO Over + 25 95.24 vs 92.38, + 30 97.28 vs 95.29, + 35 97.96 vs 97.24; YES Over − 25 94.56 vs 91.53, − 30 96.60 vs 95.85, − 35 98.64 vs 97.79; NO favourite + 20 93.20 vs 91.32, + 25 97.28 vs 94.74, + 30 97.96 vs 97.66.

Reading: tables fitted on October–November were conservative for late November and December, because variance fell (total SD 18.1 before Nov 16, 16.5 in December). A table fitted late in a season would be too generous for the next October. The spread-banded table helped only YES Over (Brier 0.0465 → 0.0453), which is the §4.4 spread effect.

### 4.7 Audit of the BP-88 NBA vetoes on as-of features (266 games)

| Set | Hits / n | Hit % | Lower bound |
|---|---|---:|---:|
| BP-88 worst admissible leg, all 344 games | 329 / 344 | 95.64 | 92.93 |
| Same, 266-game feature sample | 254 / 266 | 95.49 | 92.28 |
| Team pace z ≥ 1.0 | 40 / 43 | 93.02 | 81.39 |
| Team pace z < 1.0 | 214 / 223 | 95.96 | 92.51 |
| Consensus spread ≤ 3 ("overtime trap") | 59 / 62 | 95.16 | 86.71 |
| Consensus spread > 3 | 195 / 204 | 95.59 | 91.83 |
| Passes both vetoes | 161 / 167 | 96.41 | 92.38 |
| Fails either veto | 93 / 99 | 93.94 | 87.40 |

- The two vetoes together remove 37% of games for a 2.5-point difference with z ≈ 0.9. The close-spread veto alone shows no difference.
- BP-88's `pace_z` is a referee-crew pace number (`tail_total_boosters.py:52`). This test used team pace, so the crew veto itself is **untested** (job J5).
- Overtime is the real ceiling risk: in the 11 overtime games of this sample NO Over + 25 hit 81.8% and NO Over + 35 also 81.8%. It is 4.4% of games and is not predicted by the spread, so it is priced into the offset, not vetoed.

---

## 5. NCAAB results [M] (shadow only)

Sample: 2,233 lined Division I games; overtime 5.3%. Total residual mean +0.03, SD 16.75. Margin residual mean −0.37, SD 11.74.

### 5.1 Line-relative ladder

| Leg | Hits / n | Hit % | Lower bound |
|---|---|---:|---:|
| NO Over + 20 | | 89.0 | |
| NO Over + 25 / + 30 / + 35 / + 40 | 2,087, 2,143, 2,179, 2,199 / 2,233 | 93.46 / 95.97 / 97.58 / 98.48 | 92.36 / 95.07 / 96.86 / 97.88 |
| YES Over − 20 | | 88.8 | |
| YES Over − 25 / − 30 / − 35 | 2,094, 2,162, 2,206 / 2,233 | 93.78 / 96.82 / 98.79 | 92.70 / 96.01 / 98.25 |
| NO favourite + 10 / + 15 | | 81.8 / 89.4 | |
| NO favourite + 20 / + 25 / + 30 | 2,121, 2,184, 2,220 / 2,233 | 94.98 / 97.81 / 99.42 | 94.00 / 97.11 / 99.01 |

The NCAAB margin is tighter than the NBA margin (SD 11.7 against 14.2), so the same spread offset is worth about five more points of safety. Totals are about as wide (16.75 against 17.44).

### 5.2 By spread band, total band, site and tier

Each cell: hit % at the listed offsets.

| Band | n | Overtime % | NO Over + 25 / + 30 / + 35 | YES Over − 25 / − 30 / − 35 | NO fav + 20 / + 25 / + 30 | NO underdog by over 5.5 / 10.5 / 15.5 / 20.5 |
|---|---:|---:|---|---|---|---|
| Spread < 3.5 | 443 | 9.5 | 92.1 / 95.3 / 96.8 | 93.7 / 96.4 / 98.9 | 95.0 / 98.4 / 100 | 70.4 / 85.1 / 93.9 / 98.0 |
| 3.5–6.5 | 552 | 7.8 | 93.1 / 96.0 / 97.8 | 94.6 / 96.9 / 98.6 | 96.4 / 98.2 / 99.6 | 77.7 / 90.2 / 96.2 / 99.3 |
| 7–11.5 | 398 | 5.3 | 92.7 / 95.0 / 96.7 | 91.0 / 96.5 / 98.7 | 95.0 / 98.5 / 99.7 | 87.4 / 94.5 / 98.0 / 99.2 |
| 12–17.5 | 270 | 3.0 | 93.7 / 96.3 / 98.1 | 95.9 / 98.5 / 99.3 | 94.1 / 95.9 / 98.5 | 95.9 / 98.5 / 99.3 / 99.3 |
| 18–24.5 | 233 | 1.3 | 93.6 / 95.7 / 97.4 | 95.7 / 98.7 / 100 | 93.6 / 97.0 / 98.7 | 100 / 100 / 100 / 100 |
| 25+ | 337 | 0.3 | 96.4 / 97.9 / 98.8 | 92.9 / 95.0 / 97.9 | 94.4 / 97.6 / 99.1 | 100 / 100 / 100 / 100 |
| Close < 138 | 286 | 7.7 | 91.6 / 94.1 / 96.9 | 95.1 / 97.9 / 99.3 | 96.9 / 98.3 / 100 | |
| Close 138–148 | 785 | 6.6 | 93.9 / 95.7 / 97.2 | 92.7 / 96.7 / 99.2 | 96.2 / 98.5 / 99.5 | |
| Close 148–158 | 776 | 4.3 | 94.2 / 97.3 / 98.3 | 94.8 / 97.3 / 98.8 | 93.3 / 97.4 / 99.6 | |
| Close ≥ 158 | 386 | 2.8 | 92.5 / 95.3 / 97.4 | 92.7 / 95.3 / 97.4 | 94.6 / 96.9 / 98.4 | |
| Neutral site | 364 | 6.9 | 91.8 / 95.6 / 97.3 | 92.9 / 96.7 / 98.9 | 95.3 / 97.8 / 99.5 | |
| Favourite at home | 1,537 | 4.6 | 94.1 / 96.3 / 97.9 | 93.8 / 96.8 / 98.8 | 95.0 / 97.9 / 99.3 | |
| Favourite away | 332 | 6.6 | 92.5 / 94.9 / 96.4 | 94.9 / 97.0 / 98.5 | 94.6 / 97.6 / 99.7 | |
| Power vs power | 226 | 4.4 | 96.0 / 98.7 / 98.7 | 93.4 / 95.6 / 97.3 | 94.7 / 96.9 / 99.6 | |
| Power vs other | 578 | 1.4 | 95.5 / 97.1 / 98.4 | 93.9 / 96.7 / 98.4 | 94.8 / 97.1 / 98.8 | |
| No power team | 1,429 | 7.0 | 92.2 / 95.1 / 97.1 | 93.8 / 97.1 / 99.2 | 95.1 / 98.3 / 99.7 | |

Cells with bounds:

| Cell | Hits / n | Hit % | Lower bound |
|---|---|---:|---:|
| NO Over + 25, spread ≥ 25 | 325 / 337 | 96.44 | 93.88 |
| NO Over + 30, spread ≥ 25 | 330 / 337 | 97.92 | 95.78 |
| NO Over + 30, spread ≥ 18 | 553 / 570 | 97.02 | 95.28 |
| NO Over + 25, spread < 7 | 922 / 995 | 92.66 | 90.87 |
| NO Over + 35, spread < 7 | 969 / 995 | 97.39 | 96.20 |
| YES Over − 25, spread 12–24.5 | 482 / 503 | 95.83 | 93.70 |
| YES Over − 30, spread 12–24.5 | 496 / 503 | 98.61 | 97.16 |
| YES Over − 30, spread ≥ 25 | 320 / 337 | 94.96 | 92.07 |
| YES Over − 40, spread ≥ 25 | 333 / 337 | 98.81 | 96.99 |
| NO favourite + 25, spread < 12 | 1,370 / 1,393 | 98.35 | 97.53 |
| NO favourite + 25, spread 12–24.5 | 485 / 503 | 96.42 | 94.41 |
| NO favourite + 20, close < 153 | 1,446 / 1,511 | 95.70 | 94.55 |
| NO favourite + 20, close ≥ 153 | 675 / 722 | 93.49 | 91.45 |
| NO favourite + 25, close ≥ 153 | 702 / 722 | 97.23 | 95.76 |
| NO underdog by over 10.5, spread 12–17.5 | 266 / 270 | 98.52 | 96.25 |
| NO underdog by over 15.5, spread 7–11.5 | 390 / 398 | 97.99 | 96.08 |
| NO underdog by over 15.5, spread 3.5–6.5 | 531 / 552 | 96.20 | 94.25 |
| NO underdog by over 20.5, spread < 7 | 982 / 995 | 98.69 | 97.78 |
| Overtime rate, spread < 7 / spread ≥ 12 | 85 / 995; 12 / 840 | 8.54 / 1.43 | |

### 5.3 Tempo, style, fouls, rest and efficiency, conditional on the close (1,424 games)

Total residual (slope SE 0.44, dispersion SE 0.019):

| Feature (KenPom column it twins) | Slope | Dispersion b | NO Over + 25 bust % by tercile | YES Over − 25 bust % by tercile |
|---|---:|---:|---|---|
| Expected pace (`AdjTempo`) | −0.10 | +0.006 | 6.8 / 8.0 / 6.7 | 5.9 / 6.3 / 5.7 |
| Tempo mismatch \|tf − td\| | +0.82 | −0.025 | 8.0 / 6.3 / 7.2 | 7.4 / 6.3 / 4.2 |
| Closing spread | −0.46 | −0.018 | 8.2 / 6.9 / 6.3 | 5.5 / 6.9 / 5.5 |
| Closing total | +0.14 | +0.006 | 7.2 / 7.8 / 6.5 | 6.1 / 6.5 / 5.3 |
| Open-to-close total move | +0.16 | −0.008 | 9.3 / 6.1 / 6.1 | 4.9 / 7.4 / 5.7 |
| 3-point attempt rates (`FG3Rate`, `OppFG3Rate`) | +0.19 | +0.029 | 5.9 / 7.8 / 7.8 | 5.3 / 7.2 / 5.5 |
| Free-throw rates (`off_FTRate`, `def_FTRate`) | +0.24 | −0.017 | 7.4 / 7.6 / 6.5 | 6.8 / 5.9 / 5.3 |
| Foul rate | +0.14 | −0.013 | 7.6 / 7.6 / 6.3 | 6.1 / 6.1 / 5.7 |
| Turnover rates (`off_TOPct`, `def_TOPct`) | −0.82 | +0.003 | 7.2 / 5.5 / 8.8 | 4.6 / 6.7 / 6.5 |
| Shorter rest of the two teams | −0.44 | +0.017 | 8.0 / 6.3 / 7.2 | 5.3 / 7.8 / 4.8 |

Margin residual (slope SE 0.31, dispersion SE 0.019):

| Feature | Slope | Dispersion b | NO favourite + 20 bust % by tercile |
|---|---:|---:|---|
| Closing spread | +0.71 | +0.024 | 4.0 / 5.3 / 6.5 |
| Expected pace | +0.44 | +0.035 | 4.4 / 5.3 / 6.1 |
| Raw efficiency-margin gap (`AdjEM` difference) | +0.51 | +0.033 | 4.2 / 6.1 / 5.5 |
| Closing total | +0.54 | +0.031 | 4.9 / 3.8 / 7.2 |
| Both teams' 3-point attempt rate | −0.43 | +0.004 | 5.5 / 5.9 / 4.4 |
| Favourite turnover rate | −0.76 | −0.007 | 5.9 / 5.3 / 4.6 |
| Rest difference | +0.13 | +0.028 | 3.8 / 6.5 / 5.5 |

Reading:
- **Tempo is priced.** Expected pace moves the total residual by −0.10 ± 0.44 and leaves its spread unchanged (0.006 ± 0.019). CLA-061 found the same.
- No total feature reaches 2 SE. Tempo mismatch (+0.82) and turnover rate (−0.82) are at 1.9 SE; both are leads already registered by CLA-061.
- On the margin, the closing spread (+0.71, 2.3 SE) and favourite turnover rate (−0.76, 2.5 SE) shift the mean. Margin tails widen slightly with pace, total and efficiency gap (b ≈ +0.03, 1.6–1.8 SE each). The high-total tercile busts NO favourite + 20 at 7.2% against 4.4% (z ≈ 2.1): the basis for demotion C-V3.
- Rest shows nothing.

### 5.4 November-to-December replication of the spread-band rules

Rules written from November alone, scored on December:

| Candidate rule (from November) | November | December | Replicated? |
|---|---|---|---|
| NO Over + 25 is safer at spread 25+ | 95.3% (n = 213) vs 92.7% elsewhere (1,089) | 98.4% (124) vs 93.3% elsewhere (807); z ≈ 3.6 | **Yes** |
| NO Over + 25 is safer at spread 12–24.5 | 95.3% (301) | 91.1% (202) | **No** (reversed) |
| YES Over − 30 is safest at spread 12–24.5 | 98.7% (301) | 98.5% (202) vs 96.6–97.6% at lower spreads | **Yes** |
| YES Over − 30 is weaker at spread 25+ | 96.2% (205 / 213) | 92.7% (115 / 124) | **Yes**, and stronger |
| NO favourite + 25 is weaker at spread 12–24.5 | 95.7% vs 99.3 / 98.7% below | 97.5% vs 97.0 / 98.2% below | **No** |
| NO favourite + 20 is weaker at spread 12+ | 93.8% vs 96.3% | 94.5% vs 94.5% | **No** |

Three of six band rules replicated. The three that did are the ones with a mechanism: overtime nearly vanishes at 25+ (0.3%), and games with a 25+ favourite run 2.0 points under their total on average.

### 5.5 Garbage time in NCAAB: the last ten minutes (2,108 regulation games with play-by-play)

| Lead with 10:00 left | Games | Leader's change in margin over the last 10 minutes | Scoring rate, last 10 minutes ÷ first 30 |
|---|---:|---:|---:|
| 0–4 | 447 | +0.85 ± 0.33 | 1.18 |
| 5–9 | 461 | +0.50 ± 0.35 | 1.19 |
| 10–14 | 418 | +0.44 ± 0.33 | 1.18 |
| 15–19 | 255 | +2.03 ± 0.44 | 1.16 |
| 20–29 | 320 | +2.55 ± 0.47 | 1.12 |
| 30+ | 207 | +4.41 ± 0.51 | 1.06 |

- **There is no blowout brake in college.** Leads of 15+ keep growing through the final ten minutes, the opposite of the NBA. NO-favourite ceilings get no garbage-time help.
- Late scoring runs 16–19% above the first 30 minutes in games within 19 points (fouling and free throws) and 6% above in 30-point games. With overtime at 8.5% for spreads under 7, close-spread games carry the fat upper tail. Lopsided games run slow late, which is why YES Over floors fail there.
- Spread ceilings are decided early. When the favourite was already 10+ points ahead of its spread with 10:00 left (290 games, 13.8%), NO favourite + 20 busted 33.4% and + 25 busted 15.5%. In the other 1,818 games the bust rates were 0.8% and 0.2%.

### 5.6 Walk-forward calibration and Brier score

1,630 test games in six weekly blocks, 26,080 legs. Offsets: totals 20/25/30/35; NO favourite 15/20/25/30; NO underdog by over 5.5/10.5/15.5/20.5.

| Family | Legs | Realized hit % | Pooled predicted % | Brier, pooled | Brier, banded | Log loss, pooled | Log loss, banded |
|---|---:|---:|---:|---:|---:|---:|---:|
| NO Over | 6,520 | 93.74 | 94.21 | 0.0576 | 0.0577 | 0.2249 | 0.2257 |
| YES Over | 6,520 | 94.74 | 94.40 | 0.0487 | 0.0487 | 0.1943 | 0.1943 |
| NO favourite | 6,520 | 95.17 | 95.77 | 0.0444 | 0.0445 | 0.1756 | 0.1765 |
| NO underdog (line-relative) | 6,520 | 93.33 | 93.44 | 0.0554 | 0.0556 | 0.1956 | 0.1969 |
| NO underdog (absolute table) | 6,520 | 93.33 | | 0.0597 | | 0.2267 | |

| Predicted bin (pooled) | Legs | Predicted % | Realized % | Difference ± SE (points) |
|---|---:|---:|---:|---:|
| < 85% | 1,037 | 77.21 | 76.18 | −1.03 ± 1.51 |
| 85–90% | 3,663 | 88.66 | 89.03 | +0.37 ± 0.49 |
| 90–95% | 6,007 | 92.58 | 91.91 | −0.67 ± 0.35 |
| 95–98% | 8,550 | 96.65 | 96.49 | −0.16 ± 0.23 |
| 98%+ | 6,823 | 99.08 | 99.03 | −0.05 ± 0.14 |

Per rung, realized against predicted: NO Over + 25 93.01 vs 93.86, + 30 95.89 vs 96.17, + 35 97.55 vs 97.62; YES Over − 25 94.05 vs 93.52, − 30 96.81 vs 96.79, − 35 98.71 vs 98.69; NO favourite + 20 94.72 vs 95.38, + 25 97.67 vs 98.02, + 30 99.51 vs 99.37.

Pooled-table calibration **by spread band**, out of sample (z = difference ÷ binomial SE):

| Leg | Spread < 7 (n = 806) | 7–11.5 (291) | 12–24.5 (334) | 25+ (199) |
|---|---|---|---|---|
| NO Over + 25 (predicted 93.8–93.9) | 92.43, z −1.72 | 93.13, −0.50 | 92.51, −0.99 | 95.98, +1.26 |
| NO Over + 30 (predicted 96.1–96.2) | 95.78, −0.59 | 94.85, −1.18 | 95.81, −0.33 | 97.99, +1.36 |
| YES Over − 25 (predicted 93.5) | 94.67, +1.32 | 91.75, −1.23 | 96.11, +1.92 | 91.46, −1.17 |
| YES Over − 30 (predicted 96.8) | 97.02, +0.38 | 96.91, +0.11 | 98.20, +1.45 | **93.47, −2.67** |
| NO favourite + 25 (predicted 98.0) | 97.89, −0.25 | 98.28, +0.32 | **96.41, −2.14** | 97.99, −0.03 |
| NO favourite + 30 (predicted 99.4) | 99.75, +1.37 | 99.66, +0.61 | 98.80, −1.32 | 99.50, +0.24 |

Reading:
- The pooled table is calibrated to within 0.7 points in every bin above 85%, and slightly generous. Using the Wilson lower bound (0.7–1.1 points under the point estimate at these sample sizes) covers the gap.
- The banded table is no better in aggregate. It is slightly worse in the 95–98% bin (−0.48 ± 0.26 against −0.16 ± 0.23).
- Band-level errors that matter: YES Over at spread 25+ (−2.67 SE) and NO favourite + 25 at spread 12–24.5 (−2.14 SE; this one did not replicate November to December, §5.4).

### 5.7 Independence across games

Dispersion = variance of bust counts per date ÷ binomial variance; 53 dates, 2,233 games.

| Bust event | Bust rate | Dispersion | Dates with 2+ busts |
|---|---:|---:|---:|
| NO Over + 25 | 6.54% | 1.055 | 38 |
| NO Over + 30 | 4.03% | 0.985 | 27 |
| YES Over − 25 | 6.22% | 0.749 | 32 |
| NO favourite + 20 | 5.02% | 0.746 | 30 |

No same-date clustering. CLA-073 §6 measured the NBA at 1.10 (NO Over + 25) and 0.64 (NO favourite + 20) on 49 dates [R]. Legs from different games can be multiplied. GB-145 found the same from pricing: an independent leg received 99–101% of its standalone multiplier and a same-game leg 92–96% [R].

---

## 6. The paid feeds: fidelity and look-ahead leak [M]

### 6.1 Cleaning the Glass (NBA)

- The capture has team `Offense` and `Defense` (points per 100 possessions, garbage time removed) and last-two-weeks versions. It has **no pace column** [R, header of `league_summary_12_26_2026.csv`]. Pace must come from the box twin.
- Fidelity of the twin: each team's as-of rating at its last game against the Dec 26 CtG value, 30 teams: offence r = 0.873, defence r = 0.936, net r = 0.958. The twin's level is lower (mean 111.3 against 114.7) because the possession formulas differ; only the ordering matters for a filter.
- Look-ahead test (CtG Dec 26 ratings applied to all 266 games, which leaks each game's own result): CtG-implied total minus the close moved the total residual +1.60 ± 1.06 per SD (r = 0.093). The margin version moved +2.81 ± 0.86 (r = 0.199). **Even with the leak, the total filter is not significant.** The margin number is leak-inflated and cannot be read.

### 6.2 KenPom (NCAAB)

- 1,908 of 2,233 lined games matched on a normalised team name (no alias table was applied).
- KenPom-implied total = (AdjT_f × AdjT_d / league AdjT) × (AdjOE_f × AdjDE_d + AdjOE_d × AdjDE_f) / (league AdjOE × 100). It correlates 0.842 with the close. The gap has SD 5.97 points.
- **Look-ahead result:** the gap "predicts" the total residual with r = 0.491 (slope 8.26 ± 0.39 per SD). By tercile the mean residual is −8.90 / −0.55 / +9.27, and NO Over + 25 busts 1.9% / 4.2% / 13.2% of the time. Restricted to the last ten days (n = 330) r is 0.537.
- **This is the leak, not signal** [C]. A game that finishes 20 points over its total raises both teams' season offence and defence figures. With about nine games per team, the implied total for that same matchup rises by roughly 2 × 20 / 9 ≈ 4 points, a slope of 0.2 per residual point, which implies r ≈ 0.2 × 16.75 / 5.97 = 0.56. The observed 0.49 is fully explained. The as-of twin shows no relation at all: expected pace r = −0.006 against `AdjTempo` sum r = 0.129 from the snapshot.
- CLA-061 showed season-to-date box sums reproduce the snapshot's raw rates at r ≥ 0.9993 [R], so the twin is a fair stand-in for the unadjusted columns. The adjusted columns (`AdjOE`, `AdjDE`, `AdjTempo`, `AdjEM`) can only be tested from a daily archive (job J1).

### 6.3 Mapping for forward logging

| Shadow field | NBA source | NCAAB source |
|---|---|---|
| `pace_exp` | Box twin `pace_h + pace_a − league` | KenPom `AdjTempo_f × AdjTempo_d ÷ league`; twin `nhat` |
| `off_def_total` | CtG `Offense`/`Defense` of both teams through `xt`; twin `ortg`/`drtg` | KenPom-implied total above |
| `model_total_gap` | `off_def_total − anchor total` | same |
| `model_margin_gap` | `xm − anchor spread` | KenPom margin (+3.3 home, 0 neutral) − anchor spread |
| `last2w_gap` | CtG last-two-weeks ratings − season ratings | not in the feed |
| `three_rate`, `ft_rate`, `to_rate` | CtG four-factor files | `FG3Rate`, `off_FTRate`, `off_TOPct` and defensive twins |
| `snapshot_id` | feed directory date and `manifest.json` capture time | same |

Eligibility rule: a snapshot may be attached to a candidate only if its `captured_at_utc` is earlier than the quote time. A snapshot captured after tip must never be joined to that game.

---

## 7. Real Kalshi legs against their asks [M]

Source: `CLA-057_scripts/dataset_a_dedup.jsonl`, unique settled contracts from real tickets, Oct 16–Dec 25 2026. 1,341 game-level NBA and NCAAB rows; 1,250 have an ask and an outcome. Errors are clustered by date.

| Set | Legs | Dates | Mean ask ¢ | Hit % | Hit − ask (points) |
|---|---:|---:|---:|---:|---:|
| All, ask ≥ 90¢ | 382 | 21 | 92.52 | 92.15 | −0.37 ± 1.11 |
| All, ask ≥ 90¢, December | 294 | 12 | 92.47 | 90.82 | −1.65 ± 0.98 |
| All, ask ≥ 95¢ | 36 | 12 | 95.76 | 97.22 | +1.46 ± 3.22 |
| NBA, ask ≥ 90¢ | 106 | | about 92.5 | 95.28 (101 / 106; lower bound 89.43) | |
| — NBA NO sides (spread, total, team total) | 43 | | | 100 (43 / 43; lower bound 91.80) | |
| — NBA YES sides | 63 | | | 92.06 (58 / 63) | |
| NCAAB, ask ≥ 90¢ | 276 | | about 92.5 | 90.94 (251 / 276; lower bound 86.97) | |
| — `KXNCAAMBSPREAD` NO, 90–95¢ | 93 | 8 | 92.41 | 96.77 | +4.36 ± 2.06 |
| — `KXNCAAMBTOTAL` YES, 90–95¢ | 80 | 6 | 92.44 | 83.75 | −8.69 ± 7.40 |
| — `KXNCAAMBTOTAL` NO, 90–95¢ | 42 | 5 | 91.50 | 83.33 | −8.17 ± 5.71 |
| `KXNBASPREAD` NO, 80–90¢ | 108 | 11 | 84.07 | 80.56 | −3.51 ± 4.26 |
| `KXNBATOTAL` NO, 80–90¢ | 59 | 11 | 84.08 | 88.14 | +4.06 ± 4.41 |
| `KXNCAAMBSPREAD` NO, 80–90¢ | 87 | 8 | 86.07 | 80.46 | −5.61 ± 3.44 |

Reading:
- At 90¢ and above, real game-level legs landed where they were priced, within about a point. They were a payout lever, not an edge. This matches CLA-073's Dec 26 price check, where three pre-game NBA tail legs were asked 1.5–2.4¢ above their historical rate [R].
- **NCAAB totals at 90–95¢ hit 83.6% (102 / 122; lower bound 76.0%).** Only six dates, so the error bar is wide, but it is the worst cell in the table and it is the leg type the line-relative ladder says needs 25–30 points of room.
- These are legs a model selected, on few dates, from tickets built before the NCAAB ban. The rung of each leg was not reconstructed, and the quote time relative to tip is not recorded in this extract [U]. Use the table as a sanity check on price level only.

---

## 8. Thresholds and vetoes

### 8.1 Probability rule

`p_table` = pooled line-relative hit rate at the largest tabulated offset not above the leg's offset. `p_final` = Wilson 95% lower bound of that cell. No extrapolation beyond offset 40. Tiers follow CLA-073 §9.3: **A** `p_final` ≥ 95%; **B** 92–95%; **C** 90–92%; below 90% is not a booster.

### 8.2 NBA rung thresholds (pre-game, anchor = fresh consensus close)

| Class | Leg | Minimum offset | `p_table` | `p_final` | Tier | Gate today |
|---|---|---:|---:|---:|---|---|
| N-O40 | NO Over | total + 40 | 98.55 | 96.64 | A | BP-88 if rung ≥ 255.5 |
| N-O35 | NO Over | total + 35 | 97.38 | 95.10 | A | BP-88 if rung ≥ 255.5 |
| N-O30 | NO Over | total + 30 | 95.93 | 93.29 | B | BP-88 if rung ≥ 255.5 |
| N-O25 | NO Over | total + 25 | 93.31 | 90.17 | C | BP-88 if rung ≥ 255.5 |
| N-U40 | YES Over | total − 40 | 98.84 | 97.05 | A | none: shadow |
| N-U35 | YES Over | total − 35 | 97.97 | 95.86 | A | none: shadow |
| N-U30 | YES Over | total − 30 | 96.22 | 93.64 | B | none: shadow |
| N-F35 | NO favourite by over | spread + 35 | 98.84 | 97.05 | A | none: shadow |
| N-F30 | NO favourite by over | spread + 30 | 97.67 | 95.48 | A | none: shadow |
| N-F25 | NO favourite by over | spread + 25 | 95.35 | 92.58 | B | none: shadow |
| N-D25 | NO underdog by over 25.5 | spread ≥ 4.5 | 100 (218 / 218) | 98.27 | A | none: shadow |
| N-D20 | NO underdog by over 20.5 | spread ≥ 4.5 | 98.17 | 95.38 | A | none: shadow |
| N-D25x | NO underdog by over 25.5 | spread < 4.5 | 97.62 (123 / 126) | 93.23 | B | none: shadow |
| N-D20x | NO underdog by over 20.5 | spread < 4.5 | 93.65 | 87.97 | — | not a booster |

Worked mapping: a close of 220.5 puts N-O35 at NO Over 255.5 or higher and N-U35 at YES Over 185.5 or lower. A favourite of 8.5 puts N-F30 at NO "wins by over 38.5" or higher.

### 8.3 NCAAB rung thresholds (shadow only; every leg is refused by the gate)

| Class | Leg | Minimum offset | `p_table` | `p_final` | Tier |
|---|---|---:|---:|---:|---|
| C-O35 | NO Over | total + 35 | 97.58 | 96.86 | A |
| C-O30 | NO Over | total + 30 | 95.97 | 95.07 | A |
| C-O25 | NO Over | total + 25 | 93.46 | 92.36 | B |
| C-U35 | YES Over | total − 35 | 98.79 | 98.25 | A |
| C-U30 | YES Over | total − 30 | 96.82 | 96.01 | A |
| C-U25 | YES Over | total − 25 | 93.78 | 92.70 | B |
| C-F30 | NO favourite by over | spread + 30 | 99.42 | 99.01 | A |
| C-F25 | NO favourite by over | spread + 25 | 97.81 | 97.11 | A |
| C-F20 | NO favourite by over | spread + 20 | 94.98 | 94.00 | B |
| C-D20 | NO underdog by over 20.5 | spread < 7 | 98.69 | 97.78 | A |
| C-D15 | NO underdog by over 15.5 | spread 7–11.5 | 97.99 | 96.08 | A |
| C-D10 | NO underdog by over 10.5 | spread 12–17.5 | 98.52 | 96.25 | A |

At spreads of 18+ the underdog-margin leg is a moneyline in disguise (the underdog lost outright in 567 of 570 games) and adds almost no payout.

### 8.4 Veto and filter register

Status: **ENFORCE** = a design rule supported out of sample or already a production gate; **SHADOW-DEMOTE** = logged, and applied to the shadow tier in the conservative direction only; **SHADOW** = logged and graded, no effect; **NOT SUPPORTED** = tested here and failed.

| Code | Rule | Evidence | Status |
|---|---|---|---|
| X-1 | Line-relative offsets only; never an absolute rung | §4.2; NCAAB underdog Brier 0.0554 vs 0.0597 | ENFORCE |
| X-2 | Pre-game only: scheduled start ≥ 10 minutes after the quote; live markets go to CLA-075 | CLA-073 §7.2 | ENFORCE |
| X-3 | Anchor freshness: consensus total and spread ≤ 30 minutes old; recompute the offset if the total moved 3+ or the spread 2+ | Offsets are defined from the anchor | ENFORCE |
| X-4 | One booster per game; none from a game already on the ticket | §5.7; GB-145 same-game credit 92–96% | ENFORCE |
| X-5 | Quote: ask 0.90–0.985, side spread ≤ 4¢, size ≥ 5; skip 99–100¢ legs | BP-87/BP-88 guard; GB-145 | ENFORCE |
| X-6 | Capped rung: if the qualifying rung is at its BP-87 cap (one ticket per NO leg per slate), unlisted or unquoted, switch game. Never use a tighter rung | Standing rule; `preplacement_gate.py:3551` | ENFORCE |
| N-V1 | NBA YES Over with favourite spread < 7: one tier down (−25: 90.05% vs 96.99%) | z ≈ 2.7; same sign in both halves; concentrated at spreads ≤ 4 (18 busts in 126) | SHADOW-DEMOTE |
| N-V2 | NBA NO favourite with spread ≥ 10.5 needs a wider offset | + 25: 89.66% (n = 58) vs 96.50%, but 6 of the busts sit in the 10–12.5 band and 13+ had none | NOT SUPPORTED; log the spread band |
| N-V3 | NBA underdog missing ≥ 60 baseline minutes: NO-favourite ceilings preferred | Cell 98.1% vs 90.3%, but the 45–60 band busts 19.1% and the cut decides the sign | NOT SUPPORTED; log `dog_vout` |
| N-V4 | NBA star out on either team: NO Over preferred | + 25: 96.6% vs 90.5%, z ≈ 2.1; confounded with season phase | SHADOW |
| N-V5 | NBA first four weeks of a season: offsets + 3 points | Total SD 18.1 before Nov 16 vs 16.5 in December; walk-forward table conservative later | SHADOW-DEMOTE |
| N-V6 | NBA slow matchup (pace sum ≥ 0.5 SD below average): thinner tails | Two-sided z ≈ 2.0; effect too large for the mechanism | SHADOW |
| N-V7 | NBA fast team pace (z ≥ 1) veto on NO Over | 93.0% (n = 43) vs 96.0%; z < 1 | NOT SUPPORTED as a team-pace rule; the crew-pace version is untested |
| N-V8 | NBA close-spread overtime veto | 1 overtime in 86 games at spread ≤ 3; hit 95.2% vs 95.6% | NOT SUPPORTED |
| N-V9 | NBA back-to-back | 1–2 point gap in each half | NOT SUPPORTED |
| N-V10 | NBA model-vs-market total gap, offensive or defensive rating sums, garbage-time tendency | All under 1.2 SE; CtG look-ahead gap 1.5 SE even with the leak | NOT SUPPORTED |
| C-V1 | NCAAB YES Over at spread ≥ 25: require total − 40 (98.81%, bound 96.99); − 30 is only 94.96% | Out of sample −2.67 SE; November and December agree | SHADOW-DEMOTE |
| C-V2 | NCAAB NO Over at spread < 7: require total + 35 for Tier A (97.39%, bound 96.20) | Overtime 8.5% vs 1.4% at spread ≥ 12; + 30 bound 94.23 | SHADOW-DEMOTE |
| C-V3 | NCAAB NO favourite + 20 with close ≥ 153: use + 25 (97.23%, bound 95.76) | 93.49% vs 95.70%, z ≈ 2.1; bust rate 6.6% vs 3.6% in November and 6.3% vs 5.2% in December | SHADOW-DEMOTE |
| C-P1 | NCAAB NO Over at spread ≥ 25 preferred | + 25: 96.44%; November 95.3, December 98.4 | SHADOW (preference only) |
| C-P2 | NCAAB YES Over at spread 12–24.5 preferred | − 30: 98.61% (bound 97.16); both months | SHADOW (preference only) |
| C-V4 | NCAAB tempo, tempo mismatch, 3-point rate, foul and free-throw rate, rest | All under 2 SE on 1,424 games | NOT SUPPORTED |
| C-V5 | NCAAB NO favourite weaker at spread 12–24.5 | November yes, December no | NOT SUPPORTED |

A preference never raises a tier. Only the pooled table sets `p_final`; demotions lower it.

### 8.5 Stacking arithmetic in dollars [C]

- A $10.00 ticket quoted 1.31× returns $13.10. Adding one N-O35 leg at 97¢ with full credit makes it 1.3505×, or $13.51.
- Conditional on the rest of the ticket winning, the expected return is $13.51 × 0.9738 = $13.15 at the table rate (+$0.05) and $13.51 × 0.9510 = $12.84 at the lower bound (−$0.26).
- At 96¢ the same leg is +$0.19 at the table rate and −$0.12 at the lower bound. At 98¢ it is −$0.08 and −$0.39.
- Three independent Tier A legs at their lower bounds (0.951, 0.955, 0.959) all hit 87.1% of the time. CLA-073's guard rail is P(all boosters hit) ≥ 0.85.

---

## 9. Candidate schema and shadow output

### 9.1 Candidate record (one per market side)

```json
{
  "candidate_id": "2026-12-26|KXNBATOTAL-26DEC26MEMLAC-255|no",
  "schema": "cla085.v1",
  "asof_utc": "2026-12-27T01:02:00Z",
  "sport": "NBA",
  "series": "KXNBATOTAL",
  "event_ticker": "KXNBATOTAL-26DEC26MEMLAC",
  "market_ticker": "...",
  "side": "no",
  "side_allowed_in_combo": true,
  "family": "no_over",
  "rung": 255.5,
  "start_utc": "2026-12-27T03:30:00Z",
  "pregame": true,
  "lead_min": 148,
  "anchor": {"total": 220.5, "fav": "MEM", "fav_spread": 8.5, "source": "sharp_consensus",
             "captured_utc": "...", "age_min": 11, "open_total": 222.5, "kalshi_main_gap": 0.5},
  "offset_k": 35,
  "class_id": "N-O35",
  "table": {"id": "nba_2026_27_pooled_v1", "n_games": 344, "hits": 335,
            "p_table": 0.9738, "p_lcb": 0.9510, "period": "2026-10-20..2026-12-25"},
  "p_final": 0.9510,
  "tier": "A",
  "tier_before_demotion": "A",
  "quote": {"ask": 0.97, "bid": 0.95, "spread_c": 2, "size": 40, "quote_utc": "..."},
  "hit_minus_ask_pp": 0.38,
  "lcb_minus_ask_pp": -1.90,
  "lift_pct": 3.09,
  "lambda": 0.86,
  "lambda_lcb": 1.61,
  "filters": [
    {"code": "X-2", "status": "ENFORCE", "value": {"lead_min": 148}, "result": "PASS"},
    {"code": "X-3", "status": "ENFORCE", "value": {"age_min": 11, "move_total": -2.0}, "result": "PASS"},
    {"code": "N-V4", "status": "SHADOW", "value": {"star_out": 1, "team": "LAC"}, "result": "PREFER"},
    {"code": "N-V5", "status": "SHADOW-DEMOTE", "value": {"season_week": 10}, "result": "PASS"},
    {"code": "N-V7", "status": "SHADOW", "value": {"team_pace_z": 0.4, "crew_pace_z": null}, "result": "NA"}
  ],
  "features": {"pace_exp": 101.2, "model_total_gap": -1.8, "model_margin_gap": 0.6,
               "fav_vout": 18.0, "dog_vout": 64.8, "fav_star_out": 0, "dog_star_out": 1,
               "fav_rest": 2.0, "dog_rest": 1.0, "fav_bsh": 0.38, "dog_bsh": 0.14,
               "ctg_snapshot_id": "2026-12-26T17:25Z", "kenpom_snapshot_id": null},
  "independence": {"game_key": "NBA|2026-12-26|MEM@LAC", "on_ticket_game": false},
  "gate": {"bp88_admissible": true, "bp87_no_leg_tickets_this_slate": 0, "ncaab_banned": false},
  "rules": {"protected_picks_ticket_required": true, "yes_player_prop": false,
            "prot_series_required": false, "dabble_slip_legs": 16, "capped_rung_action": "switch_game"},
  "notes": "Display and grading only. This record creates no order, RFQ or stake."
}
```

`lambda` = (1 − `p_table`) ÷ ln(1 / ask); `lambda_lcb` uses `p_final`. A fairly priced leg has λ ≈ 1.

### 9.2 Shadow output (appended after settlement, one row per candidate)

```json
{
  "candidate_id": "...",
  "graded_utc": "...",
  "final_total": 231, "fav_margin": 6, "overtime": false,
  "hit": 1,
  "close": {"total": 219.5, "fav_spread": 8.0, "captured_utc": "..."},
  "offset_k_at_close": 36,
  "clv_k": 1,
  "q3": {"total": 171, "fav_margin": 9},
  "selected_for_ticket": false,
  "p_final": 0.9510, "ask": 0.97, "tier": "A", "class_id": "N-O35",
  "filter_results": {"N-V1": "NA", "N-V4": "PREFER", "N-V5": "PASS"},
  "logged_only": {"fav_spread_band": "7-9.5", "dog_vout": 64.8, "team_pace_z": 0.4}
}
```

Files: `booster_candidates_<slate>.jsonl` and `booster_shadow_<slate>.jsonl`. Every candidate that passes X-1 to X-5 is written, whether or not any ticket uses it, so the graded set is not a selected sample.

### 9.3 Ranking

1. Drop anything failing an ENFORCE rule, YES-only NO sides, live markets, and (for Kalshi) all NCAAB.
2. Sort by tier, then `p_final` descending, then `lambda_lcb` ascending, then spread, then size.
3. Keep one candidate per game; skip games already on the ticket.
4. Stop when the product of `p_final` over selected boosters would fall below 0.85.

---

## 10. Prototype (Python; not executed in this runner)

Saved as `CLA-085_scripts/cla085_tail_boosters_proto.py`. Pure functions, no network, no database, no orders. Python was refused here, so the file has not been run; the tables in it are the ones measured above.

```python
"""CLA-085 prototype: NBA/NCAAB tail-total and alt-spread booster candidates.
Read-only. Emits candidate dicts for shadow logging. NOT EXECUTED in the research runner."""
from __future__ import annotations
import math
from typing import Optional

YES_ONLY = {"KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE", "KXNCAAMB1H", "KXNCAAWBGAME"}
NCAAB_PREFIXES = ("KXNCAAMB", "KXNCAAWB", "KXNCAAB")

# (hits, n) at each tabulated offset; pooled line-relative tables (report sections 4.1, 5.1)
LADDER = {
    "nba": {
        "no_over": {25: (321, 344), 30: (330, 344), 35: (335, 344), 40: (339, 344)},
        "yes_over": {25: (319, 344), 30: (331, 344), 35: (337, 344), 40: (340, 344)},
        "no_fav": {20: (315, 344), 25: (328, 344), 30: (336, 344), 35: (340, 344)},
    },
    "ncaab": {
        "no_over": {25: (2087, 2233), 30: (2143, 2233), 35: (2179, 2233), 40: (2199, 2233)},
        "yes_over": {25: (2094, 2233), 30: (2162, 2233), 35: (2206, 2233)},
        "no_fav": {20: (2121, 2233), 25: (2184, 2233), 30: (2220, 2233)},
    },
}
# NO underdog by over R: (spread_lo, spread_hi, floor(R)) -> (hits, n); band cells only (sections 8.2, 8.3)
DOG = {
    "nba": [(4.5, 99, 25, (218, 218)), (4.5, 99, 20, (214, 218)), (0, 4.5, 25, (123, 126))],
    "ncaab": [(0, 7, 20, (982, 995)), (7, 12, 15, (390, 398)), (12, 18, 10, (266, 270))],
}


def wilson_lcb(hits: int, n: int, z: float = 1.96) -> float:
    p = hits / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def offset_k(family: str, rung: float, total: float, fav_spread: float) -> int:
    if family == "no_over":
        return math.floor(rung - total)
    if family == "yes_over":
        return math.ceil(total - rung)
    if family == "no_fav":
        return math.floor(rung - fav_spread)
    return math.floor(rung)  # no_dog: absolute rung


def table_cell(sport: str, family: str, k: int, fav_spread: float) -> Optional[tuple]:
    if family == "no_dog":
        best = None
        for lo, hi, kk, cell in DOG[sport]:
            if lo <= fav_spread < hi and k >= kk and (best is None or wilson_lcb(*cell) > wilson_lcb(*best)):
                best = cell
        return best
    rungs = [kk for kk in LADDER[sport][family] if kk <= k]
    return LADDER[sport][family][max(rungs)] if rungs else None


def tier_of(p: float) -> Optional[str]:
    return "A" if p >= 0.95 else "B" if p >= 0.92 else "C" if p >= 0.90 else None


def demote(t: Optional[str]) -> Optional[str]:
    return {"A": "B", "B": "C", "C": None}.get(t)


def evaluate(c: dict) -> dict:
    """c: sport, series, side, family, rung, total, fav_spread, ask, bid, size, lead_min, anchor_age_min,
    on_ticket_game, season_week, star_out (the last two may be None)."""
    out = dict(c, filters=[], tier=None, p_table=None, p_final=None)
    fail = []
    if c["series"] in YES_ONLY and c["side"] == "no":
        fail.append("yes_only_series")
    if c["lead_min"] < 10:
        fail.append("X-2 not_pregame")
    if c["anchor_age_min"] > 30:
        fail.append("X-3 stale_anchor")
    if c["on_ticket_game"]:
        fail.append("X-4 same_game")
    if not (0.90 <= c["ask"] <= 0.985) or (c["ask"] - c["bid"]) > 0.04 or c["size"] < 5:
        fail.append("X-5 quote")
    k = offset_k(c["family"], c["rung"], c["total"], c["fav_spread"])
    early = c["sport"] == "nba" and c["family"] != "no_dog" and (c.get("season_week") or 99) <= 4
    k_eff = k - 3 if early else k  # N-V5: first four weeks of an NBA season need 3 more points
    cell = table_cell(c["sport"], c["family"], k_eff, c["fav_spread"])
    out["offset_k"], out["offset_k_effective"] = k, k_eff
    if cell is None:
        fail.append("offset_below_table")
    out["blocked"] = fail
    out["kalshi_banned"] = c["series"].startswith(NCAAB_PREFIXES)  # CoS-037: shadow only
    if cell is None:
        return out
    out["p_table"] = cell[0] / cell[1]
    out["p_final"] = wilson_lcb(*cell)
    t = t0 = tier_of(out["p_final"])
    sp, fam, sport = c["fav_spread"], c["family"], c["sport"]
    if sport == "nba":
        if early:
            out["filters"].append("N-V5 offset+3")
        if fam == "yes_over" and sp < 7:
            t = demote(t); out["filters"].append("N-V1 demote")
        if fam == "no_over" and (c.get("star_out") or 0) >= 1:
            out["filters"].append("N-V4 prefer")  # logged; never raises a tier
    else:
        if fam == "yes_over" and sp >= 25 and k < 40:
            t = None; out["filters"].append("C-V1 block_below_40")
        if fam == "no_over" and sp < 7 and k < 35:
            t = demote(t); out["filters"].append("C-V2 demote")
        if fam == "no_fav" and c["total"] >= 153 and k < 25:
            t = demote(t); out["filters"].append("C-V3 demote")
        if fam == "no_over" and sp >= 25:
            out["filters"].append("C-P1 prefer")
        if fam == "yes_over" and 12 <= sp < 25:
            out["filters"].append("C-P2 prefer")
    out["tier_before_demotion"], out["tier"] = t0, (None if fail else t)
    out["lambda_lcb"] = (1 - out["p_final"]) / math.log(1 / c["ask"])
    return out
```

Hand check against the tables: NBA NO Over 255.5 with a 220.5 close gives k = 35, cell (335, 344), `p_table` 0.9738, `p_final` 0.9510, Tier A. NCAAB YES Over 118.5 with a 149.5 close and a 27-point favourite gives k = 31, cell (2,162, 2,233), `p_final` 0.9601, then C-V1 blocks it because k < 40.

---

## 11. Promotion criteria

A class (sport × family × tier) or a filter moves out of shadow only on forward data written by §9.2.

**Rung class, shadow → booster-eligible**

| Test | Threshold |
|---|---|
| Sample | ≥ 200 graded pre-game candidates from ≥ 30 slate dates, all candidates logged (not only selected ones) |
| Hit rate, Tier A | ≥ 191 of 200 (95.5%) |
| Calibration | \|mean `p_final` − hit rate\| ≤ 2.0 points, date-clustered |
| Brier | ≤ the pooled table's Brier on the same legs |
| Price | Mean (hit − ask) ≥ −1.0 point |
| Independence | Per-date dispersion ≤ 1.5 |
| Owner | Sign-off; for NCAAB, an explicit decision on the CoS-037 ban first |

Pass probabilities for the hit-rate test [C]:

| Rule | True p = 0.90 | 0.93 | 0.95 | 0.965 | 0.98 |
|---|---:|---:|---:|---:|---:|
| ≥ 96 of 100 | 0.024 | 0.163 | 0.436 | 0.727 | 0.949 |
| ≥ 191 of 200 | 0.004 | 0.101 | 0.455 | 0.834 | 0.993 |
| ≥ 286 of 300 | 0.001 | 0.065 | 0.463 | 0.892 | 0.999 |
| ≥ 381 of 400 | 0.000 | 0.042 | 0.468 | 0.927 | 1.000 |

The 200-leg rule passes a 90% class 0.4% of the time and a 98% class 99.3% of the time. A class that is truly 95% passes about half the time, which is the intended behaviour for a Tier A claim.

**Filter, SHADOW → ENFORCE**

- Direction and threshold fixed in advance (the §8.4 row).
- Conditional on the closing line, on data after the period that chose the threshold.
- Same sign in two chronological halves, and either z ≥ 2.5 on the holdout or the smaller arm holds ≥ 825 legs. That is the sample for 80% power to tell a 6.5% bust rate from 3.5% at the 5% level [C]. A filter that flags a third of NBA games reaches it in about two regular seasons; an NCAAB filter reaches it inside one.
- Brier improvement over the pooled table with a date-clustered SE above 2.

**Kill rules (booster-eligible → shadow):** two busts in the first 20 legs of a Tier A class; rolling 100-leg hit rate under 90%; or the anchor feed stale on more than 5% of candidates in a week.

---

## 12. Follow-up jobs

| ID | Job | Why |
|---|---|---|
| J1 | Archive the KenPom and Cleaning the Glass feeds daily with capture time; never overwrite | §6: one snapshot cannot be tested |
| J2 | Rebuild both ladders from the Odds API parquet closes (3+ seasons) in a Python runner; re-test N-V1 to N-V6 and C-V1 to C-V3 with ≥ 825 legs per arm | One season; NBA bounds are 2–3 points wide |
| J3 | Log pre-game Kalshi quotes for `KXNBATOTAL`, `KXNBATOTALPRECISE`, `KXNBASPREAD`, `KXNCAAMBTOTAL`, `KXNCAAMBSPREAD` with start time and full rung grid | §7 has no quote time or rung; grid unverified |
| J4 | Rebuild `vout`, `star` from injury-report statuses at T−60 (`data/raw/nba_injury_pdf`, `data/_guardian_injury_archive`) | §3.3: realised lineup used here |
| J5 | Test BP-88's referee-crew `pace_z` veto against the ladder | §4.7: only team pace was tested |
| J6 | Reconstruct the rung of each real settled leg in §7 and compare ask with the ladder | NCAAB totals at 90–95¢ hit 83.6% |
| J7 | NCAAB late-season and conference-play ladders (January–March) | This sample is 87% non-conference |
| J8 | NBA first-half and first-quarter ladders once period lines are captured | CLA-073 used proxies |

---

## 13. Limits

- **One season, part of it.** NBA 344 games with a hole in late November; NCAAB 53 days of mostly non-conference play. Conference games (n = 166) had a tighter total SD (14.8 against 16.75), so January ladders may differ.
- **Closing lines are DraftKings values from ESPN** with no capture time. A line saved after tip would understate residuals. CLA-062 found that contamination in two college football bowls; it was not audited here.
- **Offsets are from the close.** A leg bought hours earlier sits at a different offset once the line moves; rule X-3 handles this, and `clv_k` in the shadow file measures it.
- **NBA absences use who actually played.** Late scratches are in the feature but would not be known at T−60.
- **Cell effects were found on the same season they are reported on.** Split-half, November-to-December and finer-band checks are the only protection. Every cell rule is shadow. Two NBA cells passed a split-half check and still failed the finer-band check (§4.4), so a same-sign split is not sufficient on its own; the finer-band check was not run on N-V4 (a yes/no flag) or N-V6.
- **The KenPom join used name matching** (1,908 of 2,233 games). The conclusion there is about the leak, which does not depend on the missing 15%.
- **Kalshi prices:** no tail-total or alt-spread quote history is on disk. §7 scores real legs at their purchase ask; it is not a quote-calibration study.
- **Women's college basketball** has listed spread and total series but no line history here; nothing above applies to it.
- **No web access** in this runner; nothing here was checked against an outside source.
- The prototype was written, hand-checked on two cases, and not run.
