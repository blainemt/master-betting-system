# CLA-387: Leg-selection rules for BUM (Baseball Umpire Metric), catalog item 1

**Topic:** r/Sabermetrics thread 1yja7zz (posted 2026-12-12, u/Medium-Green-7282), `research/discovery/reddit_alpha/catalog.md:5-47`.
**Author:** Claude (Chief Quant and Pre-Live Auditor). **Written:** 2026-12-27, about 9:00 PM PT.
**Status:** research and spec only. This follows the 2026-12-27 12:36 PM PT research-only override. No bet was placed and no RFQ sent. No production file was edited. No database (`*.db`, `-wal`, `-shm`) or box-store snapshot was opened, no daemon was touched, and nothing was committed.
**Scripts:** `research/claude_architect/reports/CLA-387_scripts/`. Everything there was **executed with Python in this session** (§12).

---

## Executive summary

1. **BUM never selects, vetoes, re-rungs, re-prices, ranks or sizes any leg.** It is a log-only tag on MLB legs (weight 0), printed in the pre-bet audit and carried into the post-mortem.
2. **New test: BUM as an accuracy tier, not a zone direction.** On 5,326 real 2026 Kalshi strikeout legs at 90c and above (2,037 safest YES floors and 3,823 safest NO ceilings), a pitcher-friendly umpire would push floors and ceilings in opposite directions. A bad, noisy umpire should make **both** miss more often. That second idea is the only BUM-specific rule worth testing. It fails, and in the wrong direction. The pooled slope is **−0.39 points per SD of BUM (SE 0.39)**, so high-accuracy umpires' legs did slightly *worse* against the mid. Floors in high-BUM games minus floors in low-BUM games: **+0.02 points (SE 1.48)**.
3. **Out of sample it loses.** A month-ahead "trust low-BUM games less" model makes Brier worse (+0.47e-4, SE 0.53e-4). Its fitted coefficient has the wrong sign in all five test months.
4. **The mechanism is far too small to matter.** One SD of umpire accuracy adds about 0.4 random missed calls per starter. That moves a 92% strikeout floor by about **0.03 points**, a hundredth of one SE in a season.
5. **Vetoes and rankings cost real probability.** A low-BUM veto removes 26% of supply. On ceiling blocks it cut the four-leg all-hit rate from 83.1% to 78.2%. Ranking floors by BUM first gives up 1.0 point of mid per leg and 3.2 points of four-leg product (75.7% → 72.5%).
6. **Dabble:** the BUM-favoured side hit 49.98% against a 49.94% mid (4,012 sides). The higher-mid side remains the pick.
7. **Today nothing here can reach a live Kalshi ticket anyway.** The placer has no MLB strikeout series (`research/live_snipe/fast_parlay_placer.py:62-75`). Player YES legs need `*PROT`, which MLB lacks, and MLB is out of season until late March 2027. **2027 is the untouched holdout.** The promotion gates in §11 are pre-registered, and they are expected to fail on power.
8. **Housekeeping closed:** CLA-289's Python port (`bum_shadow.py`), never run before, passes all 14 of its parity and unit tests here. CLA-289 ticket T4 is done.

---

## 1. Verdict table

| Question | Answer | Evidence (2026 Kalshi legs, date-clustered SE) |
|---|---|---|
| Do low-accuracy umpires make 90c+ strikeout legs miss more? | No. The sign is wrong | Pooled floors + ceilings: −0.39 pp per SD of BUM (SE 0.39); L-tier legs +0.36 (SE 0.60), H-tier −0.47 (SE 0.59) |
| Should a low-BUM (L or L1) game veto a floor? | No | Floors in L games: +0.43 (SE 1.08); L1 (z ≤ −1): +1.93 (SE 1.58). Low-BUM floors did *better* |
| Should a low-BUM game veto a NO ceiling or booster? | No | Ceilings in L games: +0.32 (SE 0.73), H games −0.96 (SE 0.70). In-sample, the veto made ceiling blocks worse |
| Does BUM add anything beyond the called-strike index (CSAE)? | No | Partial slope given CSAE: −0.43 (SE 0.39) pooled; 0.00 (SE 0.85) on floors |
| Does a fitted BUM confidence shrink beat the mid out of sample? | No | ΔBrier +0.47e-4 (SE 0.53e-4); worse in 2 of 5 months; fitted c < 0 every month |
| Is there an umpire-level effect at all? | Not detectable | Heterogeneity across 79 umpires: z = 1.17 |
| Do same-game legs correlate more in low-BUM games? | No reliable sign | Floor pairs in L games −0.07 (z −0.7). Ceiling pairs in L1 games +0.10 (z 1.4, 2 joint misses vs 0.7 expected) |
| Dabble side pick by BUM? | No | 49.98% vs 49.94% mid (SE 0.80); higher-mid side 54.96% |

---

## 2. Scope and standing rules applied

- **Sport.** BUM grades MLB home-plate umpires. It has no counterpart in NBA, NFL, NHL, NCAAB or NCAAF. Officiating rules for those sports already exist in separate briefs: referee crew whistle CLA-148/156/238/246 (null), NHL officiating CLA-341, and NCAAB foul matchups CLA-344. This brief adds nothing for them. No soccer, tennis, UFC or other sport appears, and the lint blocks any non-core leg (`BUM387_NON_CORE_SPORT`).
- **Kalshi.** Every parlay keeps Protected Picks on. `*PROT` is mandatory on every YES player prop, and no player NO ceiling traps are allowed. MLB strikeout YES legs have no `*PROT` series, so they cannot be on a live ticket (`BUM387_PLAIN_YES`, `BUM387_NO_KALSHI_K_SERIES`). There are no CBB/NCAAB legs on live Kalshi tickets (`BUM387_NCAAB_ON_LIVE_KALSHI`; the placer already excludes them at `fast_parlay_placer.py:70,354`).
- **Rung discipline.** If a safer rung is at its exposure cap, switch to a different player rather than taking a tighter rung on the same player (`BUM387_TIGHTER_RUNG_AFTER_CAP`).
- **Dabble.** Exactly 16 legs (`BUM387_DABBLE_LEGS_NE_16`). Blaine places Dabble slips himself.
- **Priority.** True leg hit probability and calibration come before quote EV. The leg probability is the Kalshi mid (CLA-184, 273, 274), and nothing here moves it.
- **Stakes** are in dollars. Examples use the $5 placer default; Blaine sets real stakes.

---

## 3. Data, provenance and leakage controls

| File (under `research/claude_architect/reports/`) | Rows | Used for |
|---|---:|---|
| `CLA-355_scripts/st355.jsonl` (built from `CLA-351_scripts/starters351.jsonl`) | 4,423 starter-games, 2026-03-25 to 09-27 | One row per starter. Holds the safest and tightest YES strikeout floor and NO ceiling, each with its last pre-game ask, mid and settled result. One row per starter means nested rungs are never double counted |
| `CLA-289_scripts/replay2026_games.jsonl` | 2,375 games | CLA-289 stage C rows: plate umpire (`hp_id`), `bum_z`, `csae_z`, `qualified`. **Frozen at the 2025-12-31 seed** (2023–2025 data only) |
| `CLA-355_scripts/q50_355.jsonl` | 4,413 | One mid-band (35–70c) strikeout quote per starter, used for the Dabble side-pick test |

- **Join.** Starter `gp` to game `pk`. 4,168 of 4,423 starter rows have an umpire in the prior table. Tiers: L 1,186, M 1,539, H 1,295, U0 (no assignment) 249, U1 (unqualified) 148, X (no game row) 6.
- **What BUM measures.** Across the 2,163 rated games, `bum_z` correlates **−0.59** with `csae_z`. Low-accuracy umpires tend to call extra strikes, matching CLA-289 (−0.58) and CLA-199. This is why the accuracy test needs the CSAE control in §6.2.
- **No look-ahead in the feature.** Every 2026 tag uses only 2023–2025 games. The one assumption is that the plate assignment was public before each quote. The assignment comes from a final backfill (flag `BACKFILL_ASSIGNMENT`), and no file on disk records posting times. That assumption can only flatter BUM, and BUM is null even with it.
- **Band coverage.** The starter extract carries floors only at ask ≥ 90c and ceilings only at NO ask ≥ 90c. My 85c classes are therefore identical to the 90c ones. The 85–90c band rests on FBQ-822's own check (10,989 sides from 85 to 99c: high-BUM minus low-BUM success −0.70 points, CI −2.3 to +0.8) **[F, not rerun]**.
- **2026 is spent evidence.** These legs have now been used by CLA-260, 289, 350, 351, 355 and this brief. Nothing from 2026-12-27 onward was opened, and MLB has no games then anyway.

---

## 4. Feature definitions (exact)

| Field | Definition |
|---|---|
| `bum_shrunk` | CLA-289 stage B: surprisal-weighted accuracy, `100·(1 − actual weighted misses / expected weighted misses)`, with miss weight `−ln(1 − g)` and `g` the league call accuracy at that location. It is centred on each season's league line and shrunk by `N/(N + 220)` close calls. Positive means more accurate than the league |
| `bum_z` | (`bum_shrunk` − mean) / SD over qualified umpires in the same as-of state |
| `bum_tier` | `U0` if no plate assignment. `U1` if `bum_z` is null or the umpire has under 300 prior close calls (`qualified` false). Otherwise `L` if z ≤ −0.4307, `H` if z ≥ +0.4307, else `M`. The cuts are the normal terciles |
| `bum_ext` | `L1` if tier L and z ≤ −1; `H1` if tier H and z ≥ 1; else null |
| `csae_z` | CLA-289 called strikes above expected per game, z-scored. Carried only as the control and for CLA-355's MLB-06 tag |
| `assignment_public_prebet` | `first_seen_utc < first_pitch_utc`; null if either is missing |
| Leg classes | **F90**: safest YES floor, 0.90 ≤ ask < 0.995. **F93**: the same at ask ≥ 0.93. **TF90**: tightest floor at 90c+. **C90**: safest NO ceiling, NO ask ≥ 0.90. **C96**: the same at 96c+. **TC90**: tightest NO ceiling. Asks of 1.00 are dropped as untradeable |
| Gap | hit − mid, in points, SE clustered by slate date |

---

## 5. Mechanism prior: how big could a BUM accuracy effect be?

- **Misses.** On the one real day of located pitches, umpires missed about 10.7 calls per game (160 misses in 15 games, CLA-289 §5.1). One SD of BUM is 11.4 raw points, about 11% more weighted misses, or roughly 1.2 extra misses per game. A starter faces about 62% of his team's plate appearances while he is in, so he sees about 0.37 of those extra misses.
- **Each miss** flips one ball or strike. That is worth about 0.21 strikeouts per called strike (CLA-095 count-leverage constant), with a random sign. The added strikeout variance is 0.37 · 0.21² ≈ 0.016 K².
- **On a 92% floor** with a strikeout SD of about 2.5, that variance raises the SD by 0.13%. The floor's hit probability falls by about **0.03 points** per SD of worse accuracy (normal approximation, computed in this session).
- **The directional channel** (low BUM correlates with more called strikes) is worth 0.15–0.5 points per SD (CLA-095, 170, 355). It belongs to MLB-06, and CLA-355 already rejected it.

So a pure accuracy rule is about 50 times smaller than one season's SE (about 1.4 points on floors). Any cell below that looks large is noise by construction.

---

## 6. Results

### 6.1 Hit rate against the mid by BUM tier, one leg per starter

| Class | Legs | Hit | Mid | Ask | Gap (SE) | L | M | H | L1 | H1 | H − L (SE) |
|---|---:|---:|---:|---:|---|---|---|---|---|---|---|
| F90 safest floor | 2,037 | 92.05 | 91.48 | 92.65 | +0.57 (0.61) | +0.43 (1.08), n 535 | +0.05 (1.04), 733 | +0.45 (1.01), 593 | +1.93 (1.58), 262 | −0.22 (1.41), 360 | +0.02 (1.48) |
| F93 floor | 1,002 | 93.01 | 92.93 | 94.32 | +0.09 (0.81) | +0.77 (1.41), 271 | −2.08 (1.52), 369 | +0.69 (1.28), 285 | +2.95 (1.63), 144 | −1.30 (1.88), 166 | −0.07 (1.90) |
| TF90 tightest floor | 2,037 | 92.05 | 91.39 | 92.56 | +0.66 (0.61) | +0.49 (1.08) | +0.15 (1.04) | +0.57 (1.01) | +2.00 (1.58) | −0.11 (1.42) | +0.07 (1.48) |
| C90 safest NO ceiling | 3,823 | 93.33 | 93.88 | 94.85 | −0.55 (0.39) | +0.32 (0.73), 1,008 | −0.74 (0.71), 1,326 | −0.96 (0.70), 1,131 | −0.50 (1.08), 516 | −1.15 (0.90), 708 | −1.28 (1.01) |
| C96 NO ceiling 96c+ | 1,471 | 94.43 | 95.75 | 96.97 | −1.33 (0.59) | +0.61 (0.98), 380 | −1.54 (0.94), 518 | −1.21 (1.18), 443 | −0.21 (1.41), 202 | −0.61 (1.37), 270 | −1.82 (1.53) |
| TC90 tightest NO ceiling | 3,915 | 91.16 | 92.12 | 93.11 | −0.96 (0.45) | −0.35 (0.87) | −0.84 (0.79) | −1.45 (0.82) | −0.09 (1.14) | −1.84 (1.04) | −1.10 (1.19) |

Under the accuracy hypothesis, H − L should be **positive** in every row. It is about zero on floors and negative on all three ceiling classes. Under the direction hypothesis (low BUM = pitcher zone), L would help floors and hurt ceilings. Ceilings in L games did best, so that hypothesis fails too. The ceiling shortfall against the mid (−0.55 to −1.33) appears in every tier. It is the known NO-ceiling problem (CLA-351, 355), not an umpire effect.

### 6.2 Slopes per SD of BUM, with and without the CSAE control

| Class | Slope on `bum_z` (pp per SD) | Given `csae_z`: BUM | Given BUM: CSAE | First half / second half |
|---|---|---|---|---|
| F90 | −0.54 (0.63) | 0.00 (0.85) | +0.87 (0.75) | −0.65 (1.01) / −0.46 (0.79) |
| F93 | −0.96 (0.82) | −0.11 (1.05) | +1.37 (1.03) | −1.79 (1.10) / −0.10 (1.18) |
| C90 | −0.31 (0.46) | −0.24 (0.53) | +0.11 (0.55) | −0.58 (0.58) / −0.02 (0.72) |
| C96 | −0.62 (0.70) | −0.81 (0.74) | −0.32 (0.69) | −0.31 (0.86) / −1.18 (1.19) |
| **Pooled F90 + C90, accuracy sign** (5,326 legs) | **−0.39 (0.39)** | **−0.43 (0.39)** | +0.22 (0.34), signed toward the leg | |
| Pooled, direction sign (low BUM helps floors, hurts ceilings) | −0.03 (0.35) | | | |

Not one slope reaches |z| = 2. Every BUM slope on floors is negative, in both half-seasons. Read as a direction proxy, that is the CSAE effect leaking through the −0.59 correlation: once CSAE is controlled, the floor BUM slope goes to 0.00. Read as accuracy, the sign is wrong. Either way, BUM adds nothing CSAE lacks, and CSAE is itself rejected (CLA-355).

### 6.3 Calibration of the mid by bucket and tier (pooled floors and ceilings, 90c+ ask)

| Mid bucket | L: n, hit vs mid | M | H |
|---|---|---|---|
| < 0.90 | 153: 91.5 vs 89.0 | 199: 91.5 vs 89.0 | 159: 86.2 vs 89.0 |
| 0.90–0.93 | 616: 91.9 vs 91.7 | 822: 91.9 vs 91.6 | 665: 91.1 vs 91.6 |
| 0.93–0.96 | 607: 94.4 vs 94.4 | 811: 92.9 vs 94.4 | 695: 94.8 vs 94.4 |
| 0.96+ | 167: 97.0 vs 96.6 | 227: 95.2 vs 96.6 | 205: 95.1 vs 96.6 |

The mid is calibrated within about 1.5 points in every tier and bucket with real sample, and no tier is consistently off. Brier against the mid: L 0.0614, M 0.0688, H 0.0676. If anything, low-BUM games were the *easiest* to forecast, which is the opposite of the accuracy idea.

### 6.4 Walk-forward: a confidence-shrink model against the mid

Model: `logit(p) = logit(mid) · max(0.2, 1 + c · bum_z)`. A positive c means "trust low-BUM games less". For each month M, c is fit by grid search (−0.30 to +0.30, step 0.01) on all earlier months, then scored on M. Pooled 90c+ floors and ceilings.

| Month | c fitted on earlier months | Test legs | ΔBrier × 1e4 (positive = worse than the mid) |
|---|---:|---:|---:|
| 2026-05 | −0.01 | 869 | −0.52 |
| 2026-06 | −0.08 | 976 | +1.71 |
| 2026-07 | −0.05 | 963 | +1.44 |
| 2026-08 | −0.02 | 1,033 | −0.40 |
| 2026-09 | −0.03 | 718 | −0.06 |
| **Pooled** | | **4,559** | **+0.47 (SE 0.53)** |

The fitted c is negative in every month, the wrong sign for the accuracy story. Applying it still loses to the mid. The full-sample in-sample c is −0.03, which is 3% more confidence per SD and economically nothing.

### 6.5 Extremes and per-umpire heterogeneity

- **Heterogeneity.** A moment estimator across 79 umpires with at least 5 legs (5,325 legs) gives Q = 92.6 on 78 df, z = 1.17. There is no detectable per-umpire effect, so no "avoid umpire X" list.
- **The eight lowest-BUM umpires** (z −1.26 to −2.76; Laz Diaz, Hunter Wendelstedt, Rob Drake and others): 424 legs, gap +0.48 (SE 1.24).
- **The eight highest-BUM umpires** (z +1.25 to +1.85): 561 legs, gap −2.47 (SE 1.16), z −2.1. This is the "best umpires" cell, and its sign is the **opposite** of the accuracy hypothesis. It is a post hoc extreme-ranking cell, one of about 130 looks (§13), and has no mechanism. It is not a rule and not a lead; it is recorded so that nobody mines it later.

### 6.6 Same-game dependence (opposing starters, safest legs, mid ≥ 0.90)

| Pair set | Floor pairs: residual corr (z), joint misses vs expected | Ceiling pairs: residual corr (z), joint misses vs expected |
|---|---|---|
| All | 340: −0.026 (−0.48), 1 vs 2.1 | 1,487: −0.033 (−1.27), 3 vs 5.3 |
| L games | 92: −0.073 (−0.70), 0 vs 0.5 | 391: +0.056 (+1.11), 2 vs 1.4 |
| L1 games | 45: −0.036 (−0.24), 0 vs 0.3 | 197: +0.098 (+1.38), 2 vs 0.7 |
| H games | 88: −0.076 (−0.72), 0 vs 0.5 | 436: −0.070 (−1.47), 0 vs 1.5 |

A noisy umpire adds independent noise per call, so it should not correlate the two starters, and the floors show no correlation. The L1 ceiling pairs (+0.10, two joint misses against 0.7 expected) are the only cell pointing toward shared risk. It is not significant, and player NO ceilings are banned on live tickets anyway. It earns an INFO code and nothing more (§7.4).

### 6.7 Veto capacity and four-leg block replays

**Eligible pool:** safest floors at mid ≥ 0.90 (1,615 legs, 175 slates) and safest NO ceilings at mid ≥ 0.90 (3,687 legs, 184 slates).

| Policy | Floors kept | Floor gap | Floor slates with 4+ | Ceilings kept | Ceiling gap | Ceiling slates with 4+ |
|---|---:|---|---:|---:|---|---:|
| No BUM rule | 1,615 | +0.70 (0.61) | 152 | 3,687 | −0.65 (0.40) | 181 |
| Veto L | 1,193 (74%) | +0.95 (0.71) | 132 | 2,719 (74%) | −0.95 (0.49) | 175 |
| Veto L1 | 1,406 (87%) | +0.43 (0.66) | 141 | 3,190 (87%) | −0.64 (0.44) | 180 |
| H only | 467 (29%) | +1.03 (1.03) | 53 | 1,098 (30%) | −0.77 (0.72) | 142 |

**Top-4 blocks per slate** (one leg per game, ranked by mid, ties broken by the safer rung and then player id):

| Rule | Slates | All four hit | Product of mids | Mean leg mid |
|---|---:|---:|---:|---:|
| Floors, neutral | 144 | 78.5% | 75.7% | 93.27 |
| Floors, BUM as tie-break (high first) | 144 | 77.8% | 75.7% | 93.27 |
| Floors, BUM as tie-break (low first) | 144 | 78.5% | 75.7% | 93.27 |
| Floors, BUM first, then mid | 144 | 74.3% | 72.5% | 92.27 |
| Floors, veto L, then mid | 125 | 76.8% | 74.8% | 92.99 |
| Ceilings, neutral | 177 | 83.1% | 85.4% | 96.13 |
| Ceilings, veto L, then mid | 170 | 78.2% | 84.6% | 95.90 |

The L veto on floors looks like +0.25 points per kept leg, but it is in-sample and within one SE. It costs 19 four-leg slates, and its block hit rate is lower. On ceilings, the same veto lowers both the per-leg gap and the block hit rate. Ranking by BUM first always gives up about 1 point of mid per leg. Tie-breaks change at most one slate's outcome in either direction, so the tie-break order does not matter. Rule: never trade mid for BUM.

### 6.8 Dabble-style side pick (mid-band 35–70c, 4,012 two-sided contracts)

| Rule | Hit | Mid | Gap (SE) |
|---|---:|---:|---|
| Take the side a low-BUM umpire favours (YES if `bum_z` < 0) | 49.98 | 49.94 | +0.03 (0.80) |
| Take the higher-mid side | 54.96 | 55.10 | −0.14 (0.74) |

The BUM side agrees with the higher-mid side on 49.2% of contracts, a coin flip. Overriding price with BUM costs about 5 points per leg. CLA-289 found the same on 7,597 contracts (50.19% vs 50.05%).

### 6.9 The unassigned-game lead again (not BUM)

Floors in games with no plate assignment in the backfill (U0) hit +5.09 points over the mid (115 legs, SE 1.58). This is CLA-355's lead L355-U0 reproduced on the same rows, so it is not new evidence. It has nothing to do with umpire skill, and "missing from the final backfill" cannot be observed before a bet. The F93 U0 cell (55 legs, all hit, SE 0.14) is degenerate: with y ≡ 1, the clustered SE measures only the spread of the mids. Neither cell is a rule.

---

## 7. Leg-selection rules (BUM)

### 7.1 Inclusion thresholds

- **B1. BUM is not an inclusion criterion.** Eligibility for any MLB leg is set by price, the existing class rules and supply:
  - strikeout floors: mid ≥ 0.90, quote width ≤ 3c, lowest listed rung (CLA-350, 351);
  - MLB NO Over totals: close + 7, 8 or 9 runs for 92%, 94.5% or 96% (CLA-352), priced with the CLA-121 parity model.

  A BUM tag never moves a leg across a threshold.
- **B2. The leg probability is the mid.** `p_leg = mid`, `p_shift = 0`, `rank_weight = 0`, `stake_delta_usd = 0`. Any non-zero BUM shift is `BUM387_PROB_SHIFT` (BLOCK).
- **B3. Ranking must not read BUM.** The ranked candidate list must be byte-identical with and without the `bum_*` fields. A selection trace that uses BUM is `BUM387_RANK_USES_BUM` (BLOCK). Reason: §6.7, a 1-point mid loss per leg and 3.2 points per four-leg block.
- **B4. No Kalshi MLB player legs** until a Protected MLB player series exists and Blaine approves it: `BUM387_NO_KALSHI_K_SERIES` and `BUM387_PLAIN_YES` (BLOCK).

### 7.2 Vetoes

- **B5. No BUM veto** on any class: floors, ceilings, totals, team totals, run lines or moneylines. A leg kept or dropped by an umpire gate is `BUM387_UMP_GATE` (BLOCK). Evidence: §6.1 (L floors and ceilings both at or above the mid), §6.4 (out-of-sample loss), §6.7 (supply cost), and CLA-216 (0 of 16 umpire veto tests on totals passed).
- **B6. The standing veto classes apply regardless of umpire:** player NO ceilings (`BUM387_PLAYER_NO_CEILING`), nested rungs on the same player (`BUM387_NESTED_RUNG`), and a tighter rung after the safer rung is capped (`BUM387_TIGHTER_RUNG_AFTER_CAP`: switch players). No non-core sports, and no NCAAB on live Kalshi.
- **B7. Data-quality flags are not vetoes.** `NO_ASSIGNMENT`, `UNQUALIFIED_UMP`, `BACKFILL_ASSIGNMENT` and `NO_CLOCK` are logged. A tag built after first pitch is `BUM387_TAG_LATE` (WARN). An MLB leg with no tag is `BUM387_TAG_MISSING` (WARN). Neither blocks, because the tag carries no weight.

### 7.3 Exposure caps

- **B8. No umpire-specific cap.** One plate umpire covers exactly one game, so a per-umpire cap is the per-game cap. Keep the existing ledger: starter at most 30% and game at most 40% of a wave's dollars (CLA-351 `stage_x_exposure.jq`, as quoted in CLA-355 §5.3 **[R]**; I could not re-read the constants in this session).
- **B9. No BUM-tier diversification quota.** A wave need not spread its MLB legs across L/M/H games. Forcing a mix trades mid for tier (§6.7).

### 7.4 Independence

- **B10. Opposing starters' floors may share a slip.** Their residual correlation is −0.026 overall and −0.07 in low-BUM games (§6.6). No BUM same-game penalty.
- **B11. A starter's floor is still a script leg.** It is dependent on its own game's winner and total (CLA-350: after a missed floor, that starter's team won 36.7% against 51.9%). CLA-351's `MLB02_SAME_GAME_OTHER` warning stands, and BUM adds nothing to it.
- **B12. INFO only: L1 games and ceiling pairs.** If a Dabble slip holds both opposing starters' *lower* (ceiling-type) strikeout picks in an L1 game, print `BUM387_INFO_L1`. It never changes the slip. Evidence: §6.6, +0.10 correlation, z 1.4.

### 7.5 By product and priority area

| Product / area | BUM rule |
|---|---|
| Kalshi 100x / 250x / 500x / 1000x ladders | No effect on leg choice, rung, count or wave. MLB enters Kalshi only through game legs (`KXMLBTOTAL`, `KXMLBTEAMTOTAL`, `KXMLBSPREAD`, `KXMLBGAME`; `fast_parlay_placer.py:62-75`), and BUM is barred from all of them (B5). The ladder rules from the combo briefs (CLA-357, 360, 374, 377) govern |
| Protected star floors | Not available for MLB today. When a `*PROT` MLB series exists, B1–B5 still hold: price first, CLA-276/359's *PROT YES ≥ 96c floor, BUM logged only |
| Right-tail breakouts (high strikeout rungs) | Shadow only. Never use an umpire to justify a higher rung. The mid-band slope is +0.58 pp per SD (SE 0.70, CLA-289), not usable |
| Independent extreme tail-total and spread boosters | BUM never vetoes, confirms or re-rungs a booster. Use the CLA-352 distance thresholds and the CLA-121 parity price. A low-BUM tag beside an MLB NO Over booster is print-only |
| Dabble 16-leg slips | Exactly 16 legs. Pick each side by the higher mid, never by BUM (§6.8). Both opposing starters may appear (B10). INFO B12 is the only BUM output |
| Combo multiplier efficiency | Any BUM-driven swap that lowers the mid lowers ticket hit probability by the ratio of the mids (§8.2). BUM does not change leg correlation, so it gives no correlation credit |
| Pre-bet audit | One `cla387.bum.leg_tag.v1` row per MLB leg, stored in the immutable pre-bet snapshot; lint codes as above (§9) |
| Post-mortem | Missed MLB legs get `bum_tier`, `bum_ext` and `csae_z` attached for the season-end aggregate only, never for a single-ticket explanation (§10) |

---

## 8. Worked examples

### 8.1 Real 2026 slate: 2026-09-23 (11 eligible safest floors at mid ≥ 0.90)

Tags come from `bum387_rules.tag_leg` (`CLA-387_scripts/example_slate.json`). Leg keys are game-starter-rung strings, not Kalshi tickers.

| Leg | Mid | Ask | Umpire | `bum_z` | `csae_z` | Tier | Result |
|---|---:|---:|---|---:|---:|---|---|
| 823492-669438 K2+ | 0.940 | 0.96 | James Hoye | +0.02 | −0.31 | M | hit |
| 824625-592332 K3+ | 0.940 | 0.95 | Vic Carapazza | +0.21 | +0.88 | M | hit |
| 822841-674003 K1+ | 0.925 | 0.93 | Lance Barrett | −1.18 | +1.56 | L (L1) | hit |
| 824710-656492 K2+ | 0.925 | 0.94 | Paul Clemons | +0.46 | +0.41 | H | hit |
| 822841-690997 K3+ | 0.920 | 0.93 | Lance Barrett | −1.18 | +1.56 | L (L1) | hit |
| 824060-607625 K2+ | 0.915 | 0.93 | Clint Vondrak | +0.10 | −0.63 | M | hit |
| 823410-605400 K3+ | 0.910 | 0.92 | Dan Bellino | −0.22 | −0.79 | M | hit |
| 823492-543037 K3+ | 0.905 | 0.91 | James Hoye | +0.02 | −0.31 | M | hit |
| 823168-687570 K3+ | 0.905 | 0.91 | (none) | n/a | n/a | U0 | hit |
| 823894-808967 K4+ | 0.905 | 0.91 | Ryan Additon | +0.08 | +0.09 | M | hit |
| 823410-701656 K3+ | 0.900 | 0.91 | Dan Bellino | −0.22 | −0.79 | M | hit |

Four-leg blocks (shadow, Dabble-style; not placeable on Kalshi):

| Rule | Legs | Product of mids | Product of asks | Result |
|---|---|---:|---:|---|
| **Neutral (B1–B3):** mid, then safer rung, then id; one per game | 669438, 592332, 674003 (L1), 656492 | 0.7560 | 0.7973 | all hit |
| Veto L | 669438, 592332, 656492, 607625 | 0.7479 | 0.7973 | all hit |
| BUM first, then mid | 656492, 592332, 607625, 808967 | 0.7200 | 0.7557 | all hit |

What this slate shows:

- The L1 umpire (Lance Barrett) is the clearest case of BUM and zone direction pulling apart. He is low-accuracy (z −1.18) but strongly pitcher-zone (CSAE z +1.56). An accuracy veto drops his K1+ floor, the safest rung on the board, and a direction tilt would favour it. Both are rejected: the neutral rule just takes the price.
- Veto-L replaced a 0.925 leg with a 0.915 leg, which cost 0.8 points of block probability. BUM-first ranking cost 3.6 points (0.756 → 0.720) by pulling in a K4+ rung at 0.905.
- Both Barrett-game starters are eligible. The one-per-game block rule (a same-game choice, not a BUM rule) takes only the higher mid. B10 would allow both on a Dabble slip.
- The post-mortem stores `bum_ext = L1` on 674003. A hit is the expected outcome; nothing is learned from one leg.

### 8.2 Dollar arithmetic on a Kalshi ladder ticket

Take a $5 Kalshi ticket at 250x that includes an MLB NO Over game-total booster at a 0.94 mid. The game has an L1 umpire, and an accuracy veto would swap the booster for the next qualifying leg at a 0.92 mid.

- The ticket's hit probability scales by 0.92 / 0.94 = 0.979, a 2.1% relative loss.
- The gross payout is 250 × $5 = $1,250. Expected payout falls from $1,250 · P to about $1,223 · P on the same $5 stake.
- BUM's mechanism offers about +0.03 points on that leg (§5) against a −2.0 point price cost. The same holds at 100x ($500 gross), 500x ($2,500) and 1,000x ($5,000): the relative loss is 2.1% at every rung.

### 8.3 Dabble 16-leg slip

A 16-leg slip holds three MLB strikeout picks. Suppose a BUM rule moves each to a leg that is 1.0 point lower in mid, the average cost of BUM-first ranking in §6.7 (93.3 → 92.3). The slip's hit probability scales by (0.923/0.933)³ = 0.968, a 3.2% relative loss. On a $10 slip paying $200, that is about $6.40 × P(slip) of expected value, for an umpire effect of about 0.1 point. The correct slip keeps the 16 legs chosen by price. Each MLB leg carries a printed BUM line and nothing else.

### 8.4 Lint on nine fixture tickets (`fixture_tickets.jsonl` → `golden_lint.jsonl`)

| Ticket | What it does | Verdict | Codes |
|---|---|---|---|
| T1 | Live Kalshi ticket with a plain YES strikeout floor (`KXMLBKS`, no `*PROT`) | BLOCK | `BUM387_NO_KALSHI_K_SERIES`, `BUM387_PLAIN_YES` |
| T2 | Kalshi MLB NO Over total kept because the umpire "passed" a BUM veto | BLOCK | `BUM387_UMP_GATE` |
| T3 | Dabble 16 legs; the L1-game strikeout leg priced at mid − 2c | BLOCK | `BUM387_PROB_SHIFT` |
| T4 | Dabble slip with 15 legs | BLOCK | `BUM387_DABBLE_LEGS_NE_16` |
| T5 | Dabble 16 legs: the 2026-09-23 neutral block plus 12 other-sport legs, BUM logged only | PASS | `BUM387_INFO_L1` (information) |
| T6 | Dabble: tighter rung on a player whose safer rung was capped | BLOCK | `BUM387_TIGHTER_RUNG_AFTER_CAP` |
| T7 | Dabble: ranking trace uses BUM | BLOCK | `BUM387_RANK_USES_BUM` |
| T8 | Live Kalshi ticket with an NCAAB game leg | BLOCK | `BUM387_NCAAB_ON_LIVE_KALSHI` |
| T9 | Kalshi MLB total with no BUM tag | WARN | `BUM387_TAG_MISSING` |

---

## 9. Implementation (prototype, executed)

### 9.1 Files

- `bum387_rules.py`
  - `bum_tier(ump)`, `tag_leg(leg, ump, built_utc)` and `lint_ticket(ticket)`.
  - The input umpire row is CLA-289's stage C `cla289.bum.game.v1`, built by CLA-289's stage B as-of state. For 2027, re-seed the state on the 2026 season.
- `test_bum387_rules.py`
  - 11 tests, all passing in this session.
  - The golden-file test is self-referential (the goldens come from the same code). The independent checks are `test_expected_verdicts` and the hand cases.
- `analysis.py` produces every number in §6 (`res_all.json`). `example_and_fixtures.py` produces §8.1 and §8.4.

Run from `research/claude_architect/reports/`:

```bash
python3 CLA-387_scripts/analysis.py
python3 CLA-387_scripts/example_and_fixtures.py
python3 -m unittest discover -s CLA-387_scripts -p "test_bum387_rules.py" -v
python3 -m unittest discover -s CLA-289_scripts -p "test_bum_shadow.py" -v   # CLA-289 port: 14/14 pass
```

### 9.2 Pseudocode of the consumer contract

```python
for leg in candidate_pool:                     # prewarm / placer / Dabble builder, unchanged ranking
    if leg.sport == "MLB":
        ump = stage_c_row(leg.game_pk)          # CLA-289 cla289.bum.game.v1, built before first pitch
        snapshot.tags[leg.leg_key] = tag_leg(leg, ump, built_utc=now_utc())
ranked = rank(candidate_pool)                   # must not read any bum_* field (B3)
ticket = build(ranked)
lint = lint_ticket(ticket) + existing_lints(ticket)   # CLA-351 stage_l, CLA-355 MLB06 lint
if lint.verdict == "BLOCK": stop
print_audit(ticket, snapshot.tags)              # one BUM line per MLB leg
```

### 9.3 Shadow-output schema `cla387.bum.leg_tag.v1` (one row per MLB leg considered)

| Field | Type | Notes |
|---|---|---|
| `schema`, `mode` | string | `"cla387.bum.leg_tag.v1"`, `"shadow"` |
| `leg_key`, `venue`, `sport`, `slate_date`, `game_pk` | | `venue` is `kalshi` or `dabble` |
| `market`, `side`, `rung`, `player_id` | | `market` is one of `pitcher_k`, `game_total`, `team_total`, `spread`, `game`, … |
| `mid`, `ask` | float | Quote at build time |
| `ump_id`, `ump_name`, `bum_shrunk`, `bum_z`, `csae_z` | | Null when unassigned or unqualified |
| `bum_tier` | `L`, `M`, `H`, `U0`, `U1` | |
| `bum_ext` | `L1`, `H1` or null | |
| `assignment_public_prebet` | bool or null | |
| `tag_built_utc` | ISO-8601 | Must be earlier than first pitch |
| `flags` | list | `NO_ASSIGNMENT`, `UNQUALIFIED_UMP`, `BACKFILL_ASSIGNMENT`, `NO_CLOCK`, `TAG_AFTER_FIRST_PITCH` |
| `p_leg` | float | Always equals `mid` |
| `p_shift`, `stake_delta_usd`, `rank_weight` | 0 | Constants |
| `action`, `gate_effect` | `"log"`, `"none"` | Constants |
| `outcome` | 0, 1 or null | Filled at grading |

Lint output `cla387.bum.lint.v1`: `ticket_id, verdict (BLOCK|WARN|PASS), block[], warn[], info[]`. The lint runs beside CLA-351's `stage_l_lint.jq` and CLA-355's `stage_l_lint355.jq` and does not replace them. Where codes overlap (`MLB06_*`), either one blocking is enough.

---

## 10. Pre-bet and post-mortem audit

- **Pre-bet.**
  - Every MLB leg in a pool gets a tag before first pitch, stored in the immutable pre-bet snapshot.
  - The lint runs on every ticket, and any BLOCK stops it.
  - Audit line format: `BUM | Ump <name> | z <bum_z> <tier>/<ext> | csae_z <x> | p_leg = mid <m> | weight 0 | <flags>`.
- **Free market check.** Compare each tagged leg's build mid with its last pre-game mid by tier. If the market priced umpire accuracy, L-tier floors and ceilings would drift down into first pitch once assignments post. Log this and never gate on it.
- **Post-mortem.**
  - Missed MLB legs get `bum_tier`, `bum_ext` and `csae_z` attached.
  - Attribute misses to the umpire only in a season-end aggregate: hit − mid by tier, date-clustered, floors and ceilings separately.
  - One L1 miss is ordinary: about 7% of L1 legs at 93c miss anyway.
  - Count every aggregate in the multiple-testing ledger. Do not propose a rule from post-mortem tags; that is the CLA-098 post-mortem bias.

---

## 11. Promotion criteria and kill rule (2027 only; 2026 is spent)

Promotion means any non-zero use. It needs Blaine's explicit yes after he has seen the evidence, single-contract paper tests first, and a forward t ≥ 3.0, with this report's looks counted.

| Gate | Test | Pass bar |
|---|---|---|
| G0, centring | Mean `bum_z` of qualified umpires over 2027 as-of dates, state re-seeded on 2026 | Within ±0.10 after day 7 (CLA-289 gate I2) |
| G1, clock | Share of MLB legs with `assignment_public_prebet` true and the tag built before first pitch | ≥ 95% |
| G2, accuracy effect (pre-registered, one-sided) | Pooled 90c+ floors and NO ceilings: slope of hit − mid on `bum_z`, **controlling for `csae_z`**, date-clustered | Forward t ≥ 3.0 with a positive sign |
| G3, forward Brier | The §6.4 shrink model, month-ahead | ΔBrier < 0 with t ≥ 3, and better in ≥ 5 of 6 months |
| G4, mechanism | 2027 starter strikeout residual variance is higher in L games than in H games | Variance ratio z ≥ 2 |
| G5, approval | Blaine has seen the evidence and said yes | Required for any live ticket, Dabble slip or model change |

**Power.** §5 puts the true accuracy effect near 0.03 points per SD. One season's pooled SE is about 0.39, so even a 10× larger effect (0.3 points) would need about (3 × 0.39 / 0.3)² ≈ 15 seasons to reach t = 3. **Expect G2 to fail.** **What passing could buy:** at most an additive ±0.3-point log-odds shift on MLB strikeout legs, printed in the audit. Never a gate, veto, rung choice, stake change or Dabble side pick.

**Kill rule.** If G2's forward t is below 1.0 on 2027-11-15, retire BUM to a permanent audit-line field. Stop queuing BUM leg-rule briefs: this is the seventh look at the topic, after CLA-095, 199, 289, FBQ-822, and the MLB-06 work in 170, 216, 260 and 355.

---

## 12. What ran, what did not, and what is unverified

- **Executed in this session (Python 3):**
  - `analysis.py`: every §6 number, written to `res_all.json`.
  - `example_and_fixtures.py`: §8.1 and §8.4.
  - `test_bum387_rules.py`: 11 of 11 pass.
  - CLA-289's `test_bum_shadow.py`: 14 of 14 pass, including stage A–D parity against the jq outputs. This closes CLA-289 ticket T4.
- **Read from earlier reports, not rerun [R]:**
  - the CLA-351 exposure constants (30% per starter, 40% per game);
  - CLA-216's totals veto result;
  - CLA-350's script-leg dependence;
  - CLA-352's NO Over distances;
  - FBQ-822's 85–99c check.
- **Blocked in this session:** two shell commands to read the exposure constants and the placer's git history were refused by the runner's approval policy, so B8's constants are quoted from CLA-355 rather than re-read.
- **Unverified assumptions:**
  - plate assignments were public before each 2026 quote (backfill only);
  - the 2.5-strikeout SD and the 0.21 strikeouts-per-call constant in §5;
  - the thread's stability numbers (YoY r 0.709 and the ABS-era drop to 0.393 after the 2026 break) are **[T]**, from the thread, and not reproduced.

---

## 13. Multiple-testing ledger entry

| Field | Value |
|---|---|
| Brief | CLA-387 (catalog item 1, BUM leg rules) |
| Looks at outcomes | About 132: 6 distinct leg classes × 13 cells (tiers, extremes, H − L, slope, partials, halves) = 78; pooled accuracy and direction slopes and cells, 8; calibration 12; walk-forward 5 months plus pooled, 6; veto capacity 8; block replays 7; dependence 8; heterogeneity 1; extreme-umpire lists 2; side pick 2 |
| Family-wise bar (two-sided 0.05) | \|z\| ≥ 3.6 |
| Largest \|z\| | 3.2: the U0 floors (the L355-U0 lead re-seen, not BUM). The F93 U0 cell is degenerate (§6.9). Next: best-8 umpires −2.1 (wrong sign); F93 L1 +1.8 |
| Promoted | 0 |
| Holdout | 2027 season, untouched |
| Add to ledger | 132 tested versions under "BUM / umpire skill (MLB)" |

---

## 14. Files (`research/claude_architect/reports/CLA-387_scripts/`)

| File | What |
|---|---|
| `analysis.py`, `res_all.json`, `res_all.stdout.txt` | §6 analysis program and results |
| `bum387_rules.py` | Tag and lint module (schemas `cla387.bum.leg_tag.v1`, `cla387.bum.lint.v1`) |
| `test_bum387_rules.py` | 11 unit tests (pass) |
| `example_and_fixtures.py`, `example_slate.json`, `example_stdout.txt` | §8.1 worked example on 2026-09-23 |
| `fixture_tickets.jsonl`, `golden_lint.jsonl` | §8.4 lint fixtures and outputs |
