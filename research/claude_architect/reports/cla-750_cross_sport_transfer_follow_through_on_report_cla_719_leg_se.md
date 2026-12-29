# CLA-750: Cross-sport transfer of CLA-719 (leg-selection rules, follow-through on CLA-691 / CLA-647), pass 2

Research only. I placed no bets, sent no RFQs, opened no SQLite, parquet, `-wal` or `-shm` file, edited no production code, restarted nothing and made no git commit or push.
- Every graded row is on a game dated **before 2026-12-27**, so the holdout stays sealed.
- Two current files were read for **counts and quotes only**: `data/prewarm_pool/latest_pool.json` (generated 09:16 PT Dec 28) and the series names in `research/forward_tracker/log.jsonl`.

Run: December 28, 2026, 09:08–09:30 PT, Claude Architect Worker 5. Every number comes from inline `jq` passes. Their bodies are in `CLA-750_scripts/README.md`. The prototype `cla750_shape_transfer_shadow.py` was **not executed**, because `python3 script.py` is refused in this runner.

## Executive summary

CLA-719 found three things in one sport each: NFL team-total YES floors beat a fixed-SD Normal, same-game negative pairs cost exactly m₁·m₂, and tighter rungs are fair at their mid on NCAAB team ladders. This pass tests each idea in the other core sports, on new data: 153,612 walk-forward book-close events in five sports, 38,676 NHL events, and 6,855 real Kalshi prop legs.

1. **The thin left tail transfers to football, the NBA and MLB, but not to NCAAB or the NHL** (X2, team-total YES floors against the fixed-SD Normal):

   | Sport | Events | Hit | N | Gap | z |
   |---|---|---|---|---|---|
   | MLB | 14,772 | 0.903 | 0.868 | +3.5 pp | 11.1 |
   | NCAAF | 1,206 | 0.932 | 0.904 | +2.8 pp | 5.3 |
   | NFL (replicates CLA-719) | 6,098 | 0.931 | 0.908 | +2.3 pp | 4.8 |
   | NBA | 1,896 | 0.934 | 0.911 | +2.3 pp | 2.3 |
   | NCAAB | 15,464 | 0.915 | 0.911 | +0.4 pp | 1.2 |
   | NHL (Poisson at an as-of rate; ≥1 and ≥2 goals) | 12,892 | | | ±0.1 pp | null |

   - The effect has the same sign in both chronological halves in every sport where it exists.
2. **MLB has a right-skew trap on team-total NO ceilings.** They hit 0.896 against the Normal's 0.911 (−1.5 pp, z −4.75), and **−2.1 pp (z −7.6) at N ≥ 0.90**. MLB's own multi-season empirical map is calibrated (+0.3 pp). This is a new cross-sport lead, **S750-2**.
3. **"Use the empirical map, never the Normal" (CLA-719 R9) does not transfer as written.** A sport's own map helps only with multi-season history (NFL, MLB: Brier better, z −4.1 each). Single-season maps (NBA, NCAAF) are **worse** than the Normal (Brier z +2.5 and +4.3). The NFL standardized shape, learned before 2024, transfers to NCAAF: Brier better than the Normal (z −4.9) and better than NCAAF's own map (z −5.1). It hurts NCAAB. So R9 becomes a per-sport map table (section 4).
4. **R4's cost formula holds exactly in all five sports with lines (X3).**
   - Negative same-team pairs (spread NO X with team-total YES X, or ML YES X) **never missed together**: 0 joint misses in 22,000+ pairs, against 0.5–3.4% expected under independence.
   - At booster-band rungs, an ML YES favourite with spread NO on that favourite costs **1.9–3.4 pp per ticket**. A spread NO with a team-total YES costs 0.5–1.1 pp.
   - **New coupling:** in basketball and the NFL, the two teams' same-side team totals are pace-coupled. Both NO ceilings miss together 2.3–3.4x as often as independence implies (NCAAB 0.025 against 0.007), and both YES floors 1.4–2.4x. This is rule **S750-3**: count them as one exposure unit.
5. **Big favourites (S719-4 analog, four sports).** Two placeable forms move, in opposite directions:
   - NO "favourite wins by k" against big favourites runs **−2.5 pp** pooled against the Normal (NFL −2.1, NCAAF −2.5, NBA −3.0, NCAAB −2.6; Stouffer z −2.5).
   - NO "underdog wins by k" against big favourites runs **+2.6 pp** (pooled z 3.6). That is driven by football (NFL +3.4, z 3.0; NCAAF +3.6, z 2.7), with basketball +1.0 to +2.0 (not significant).
   - Both stay REVIEW flags (**S750-4**). Neither survives the 527-look family.
6. **Rung rank on real Kalshi player ladders (X1, NBA and NHL).**
   - The tight mid is calibrated on 6,855 in-band prop legs. Pooled gaps are +0.1 to +0.9 pp, no cell has |z| > 1.5, and the 96c+, 90–96c and 80–90c bands are all within ±0.6 pp in the NBA.
   - The next rung down is also fair at its own mid (NBA +0.1 pp, NHL −1.1 pp).
   - The cost of tightening is the **mid drop: 15.5 pp per rung for NBA props and 19.6 pp for NHL points**, against 3.3 pp on NCAAB team ladders.
   - "Switch players, never tighten" (R7) transfers, and costs 5–6x more on player ladders.
7. **The data gap that blocks every forward test.** The forward tracker logs only `KXNCAAMB*` team series and NBA/NHL props. Today's pool holds 155 `KXNHLTEAMTOTAL`, 89 `KXNHLSPREAD`, 48 `KXNCAAFTEAMTOTAL`, 38 `KXNBATEAMTOTAL` and 11 `KXNFLTEAMTOTAL` quotes, and **none of them get outcomes**. Logging them is a production change for Blaine (section 7).
8. **Promotions: 0.** The December 27 research-only hold stays in force.

---

## 1. What CLA-719 left open and what this pass adds

| CLA-719 item | Pass 2 test | Status |
|---|---|---|
| S719-1: NFL team-total floors beat the Normal. Is it NFL-specific? | X2: identical walk-forward in NBA, NCAAB, NCAAF and MLB; NHL via Poisson | **Transfers** to NCAAF, NBA and MLB; null in NCAAB and NHL |
| R9: "empirical map, never Normal" | X2 ΔBrier E−N per sport; X2b NFL-map transfer | **Revised.** Map source by sport (section 4, R9′) |
| R4: negative pair cost = m₁m₂ (NFL, NHL only) | X3 in five sports | **Confirmed** (joint miss = 0 everywhere) |
| R5: aligned stacks (NFL, NHL) | X3 aligned and pace pairs | **Extended.** Pace coupling of both teams' totals, S750-3 |
| S719-4: big-favourite floors (NCAAB Kalshi only) | X2 margin events by favourite size in four sports | **Partly transfers.** Football only for the placeable floor; the NO-fav mirror is negative everywhere |
| R7: switch rather than tighten (NCAAB team ladders) | X1 on real Kalshi NBA and NHL prop ladders | **Transfers.** Rung step 15–20 pp; both rungs fair |
| Real non-NCAAB Kalshi team ladders | Tracker series audit | **Still absent** (section 7) |

## 2. Data and design

| Sport | Source (all under `research/claude_architect/reports/`) | Test window | Games tested | Training rows (min–max) | σ team / σ margin |
|---|---|---|---|---|---|
| NFL | `CLA-691_scripts/nflg.jsonl` (nflverse closes 1999–) | 2024-09-05 → 2026-12-26 | 800 | 13,412–15,008 | 9.43 / 13.23 |
| NCAAF | `CLA-062_scripts/gx.jsonl` (ESPN close) | 2026-11-15 → 12-26 | 173 | 276–618 | 11.16 / 16.37 |
| NBA | `CLA-077_scripts/nba_games.jsonl` (DK close) | 2026-11-04 → 12-25 | 237 | 214–684 | 11.49 / 14.32 |
| NCAAB | `CLA-044_scripts/analysis_2027.jsonl` (DK close) | 2026-11-08 → 12-23 | 1,933 | 600–4,448 | 10.22 / 11.74 |
| MLB | `CLA-086_scripts/mlb_feat.jsonl` (close total + home win p) | 2024-03-20 → 2025-08-16 | 3,993 | 4,718–12,676 | 3.11 / 4.36 |
| NHL | `CLA-084_scripts/g_hist.jsonl` + `g_2026.jsonl` (exact finals, no closes) | 2024-10-04 → 2026-12-22 | 3,223 | all prior rows | Poisson |
| Kalshi props | `CLA-635_scripts/st635.jsonl` (forward tracker, L = last pre-tip quote) | 2026-12-03 → 12-25 | 104 NBA / 97 NHL games | n/a | n/a |

- **Implied team total:** `imp_home = (T + mh)/2`, where `mh` is the home expected margin. For MLB, `mh = a + b·logit(p_home)` is fit on prior seasons only.
- **Events:** for each team and k ∈ {1, 1.25, 1.5, 2}:
  - YES floor "team scores S+", with S = ⌈imp − kσ⌉;
  - NO ceiling "team does not score U+1", with U = ⌊imp + kσ⌋;
  - the same two forms on the favourite's margin. The margin floor becomes NO "underdog by k" when the line is ≤ 0, and YES "favourite by k" otherwise. The margin ceiling is NO "favourite by k".
- **Arms:** N is a fixed-SD Normal with continuity correction. E is the sport's own tie-safe empirical map, from every earlier row. X (X2b) is the NFL pre-2024 standardized map, rescaled by the target sport's σ.
- **NHL:** λ is an as-of team rate (own goals for, opponent goals against, both shrunk 10 games to the league mean, times a home or away factor). P is the Poisson; E is empirical inside 0.25-wide λ buckets. **This is a model mean, not a market price.**
- **z** is date-clustered for X2 and game-clustered for X1. Every row is pre-Dec 27.

## 3. Results

### 3.1 X2: team-total YES floors and NO ceilings against the fixed-SD Normal, by sport

| Sport | Leg | Events | Games | Hit | N | E (own) | hit − N (z) | hit − E (z) | ΔBrier E − N (z) | At N ≥ 0.90: n, hit vs N (z) |
|---|---|---|---|---|---|---|---|---|---|---|
| NFL | YES floor | 6,098 | 800 | 0.931 | 0.908 | 0.916 | **+2.33 (4.78)** | +1.50 (3.08) | −0.0003 (−4.06) | 3,137: 0.968 vs 0.949 (5.10) |
| NFL | NO ceiling | 6,400 | 800 | 0.907 | 0.911 | 0.898 | −0.45 (−0.78) | +0.83 (1.41) | 0.0000 (0.32) | 3,481: 0.945 vs 0.951 (−1.31) |
| NCAAF | YES floor | 1,206 | 173 | 0.932 | 0.904 | 0.896 | **+2.78 (5.31)** | +3.56 (6.68) | +0.0007 (4.32) | 581: 0.972 vs 0.947 (5.05) |
| NCAAF | NO ceiling | 1,384 | 173 | 0.921 | 0.911 | 0.903 | +0.93 (0.65) | +1.74 (1.19) | +0.0002 (0.62) | 739: 0.966 vs 0.952 (1.66) |
| NBA | YES floor | 1,896 | 237 | 0.934 | 0.911 | 0.901 | **+2.26 (2.34)** | +3.27 (3.15) | +0.0009 (2.50) | 986: 0.971 vs 0.953 (2.74) |
| NBA | NO ceiling | 1,896 | 237 | 0.910 | 0.911 | 0.917 | −0.12 (−0.11) | −0.76 (−0.74) | +0.0002 (0.90) | 986: 0.952 vs 0.953 (−0.06) |
| NCAAB | YES floor | 15,464 | 1,933 | 0.915 | 0.911 | 0.911 | +0.42 (1.15) | +0.39 (1.02) | 0.0000 (0.93) | 8,121: 0.958 vs 0.952 (2.53) |
| NCAAB | NO ceiling | 15,464 | 1,933 | 0.915 | 0.911 | 0.912 | +0.34 (0.79) | +0.25 (0.56) | 0.0000 (0.29) | 8,121: 0.951 vs 0.952 (−0.40) |
| MLB | YES floor | 14,772 | 3,990 | 0.903 | 0.868 | 0.912 | **+3.51 (11.08)** | −0.96 (−3.03) | −0.0012 (−4.10) | 3,362: 0.952 vs 0.919 (7.41) |
| MLB | **NO ceiling** | 31,944 | 3,993 | 0.896 | 0.911 | 0.893 | **−1.49 (−4.75)** | +0.28 (0.90) | −0.0003 (−2.69) | 19,193: **0.926 vs 0.947 (−7.61)** |

Brier (N / E / constant hit rate), floors: NFL 0.0624 / 0.0622 / 0.0640; NCAAF 0.0623 / 0.0630 / 0.0634; NBA 0.0607 / 0.0616 / 0.0620; NCAAB 0.0749 / 0.0749 / 0.0775; MLB 0.0873 / 0.0862 / 0.0878.

Stability of the floor gap against N:

| Sport | H1 / H2 (z) | Favourite / underdog (z) | k = 1 / 1.25 / 1.5 / 2 (gap pp) |
|---|---|---|---|
| NFL | +2.6 (3.83) / +2.1 (2.93) | +2.7 (4.05) / +1.9 (2.62) | +2.7 / +2.7 / +2.1 / +1.6 |
| NCAAF | +2.9 (5.03) / +2.7 (3.12) | +2.7 (2.50) / +2.9 (1.95) | +2.9 / +3.2 / +3.5 / +0.9 |
| NBA | +2.8 (2.33) / +1.8 (1.21) | +2.4 (1.96) / +2.1 (1.79) | +2.8 / +2.9 / +2.3 / +1.0 |
| NCAAB | +0.8 (1.50) / 0.0 (0.03) | +0.2 (0.37) / +0.7 (1.40) | +0.2 / +0.4 / +0.7 / +0.3 |
| MLB | +4.5 (9.97) / +2.6 (5.90) | +2.5 (5.79) / +5.2 (10.91) | +3.2 / +4.2 / +2.7 / +0.9 (n 59) |

MLB NO ceiling halves: −1.4 (z −3.06) and −1.5 (z −3.71).

Reading:
- In football, the NBA and MLB, **teams collapse far below their implied total less often than a Normal says**. The size is a consistent +2 to +3.5 pp at 84–95% legs.
- MLB is a skewed small-count distribution: floors are under-rated and NO ceilings are **over-rated** by the Normal. That is the mirror trap. A Normal-priced MLB team NO ceiling at 0.947 really hits 0.926.
- NCAAB, the sport with the most data and real Kalshi mids, is the one with **no** shape effect. That fits CLA-719 T6 (Kalshi NCAAB mids calibrated).
- **These are tests of a pricing model against outcomes, not of Kalshi.** Whether Kalshi's NFL, NCAAF, NBA or MLB team-total mids carry the Normal's bias is unknown until the tracker logs them.

### 3.2 X2b: does the NFL shape transfer as a map?

| Target | Leg | X (NFL map) | hit − X (z) | ΔBrier X − N (z) | ΔBrier X − own E (z) | Verdict |
|---|---|---|---|---|---|---|
| NCAAF | YES floor | 0.915 | +1.74 (3.33) | **−0.0005 (−4.90)** | **−0.0012 (−5.10)** | Use the NFL map |
| NCAAF | margin floor | 0.919 | +2.18 (1.84) | −0.0005 (−1.80) | −0.0016 (−2.47) | Use the NFL map |
| NBA | YES floor | 0.921 | +1.22 (1.26) | −0.0004 (−1.79) | −0.0013 (−2.58) | NFL map ≥ N > own E |
| NCAAB | NO ceiling | 0.900 | +1.43 (3.31) | +0.0002 (2.20) | +0.0002 (1.62) | Do **not** transfer; keep N |
| MLB | YES floor | 0.877 | +2.54 (8.03) | −0.0006 (−10.0) | +0.0005 (2.45) | Own multi-season E best |
| MLB | margin ceiling | 0.905 | +1.72 (4.77) | +0.0002 (4.04) | +0.0003 (2.77) | Own E best |

Reading:
- A football shape is a better prior for NCAAF than 300 NCAAF games.
- Basketball is split. The NBA's floors want a thinner left tail; NCAAB's do not.
- MLB needs its own map.

### 3.3 X2-NHL: team-goal legs against an as-of Poisson

| Leg | Events | Hit | Poisson | E (λ bucket) | hit − P (z) | Seasons 2024 / 2025 / 2026 (gap pp) |
|---|---|---|---|---|---|---|
| YES ≥ 1 | 6,446 | 0.951 | 0.951 | 0.944 | +0.02 (0.06) | −0.9 / +0.6 / +0.7 |
| YES ≥ 2 | 6,446 | 0.808 | 0.806 | 0.803 | +0.13 (0.29) | −1.2 / +0.7 / +1.8 |
| YES ≥ 3 | 6,446 | 0.606 | 0.591 | 0.602 | +1.52 (2.88) | +0.1 / +2.6 / +2.3 |
| NO 4+ (≤ 3) | 6,446 | 0.612 | 0.628 | 0.611 | −1.56 (−2.98) | −0.4 / −2.2 / −2.7 |
| NO 5+ (≤ 4) | 6,446 | 0.791 | 0.796 | 0.795 | −0.52 (−1.16) | +0.3 / −0.6 / −2.1 |
| NO 6+ (≤ 5) | 6,446 | 0.907 | 0.902 | 0.907 | +0.51 (1.47) | +0.7 / +0.4 / +0.2 |

- Around an as-of rate, NHL team goals at booster-band levels (YES ≥ 1 at 0.95, NO 6+ at 0.91) **are Poisson**. The S719-1 shape does not transfer.
- The mid-distribution cells (≥ 3, ≤ 3) drift by about 2 pp from 2025 on. That is a scoring-level shift (goals up), not a tail effect, and they are not booster-band legs.
- Kalshi NHL team totals in today's pool are mostly 2+ YES (mean mid 0.851) and NO 6 (0.912). The Poisson is an adequate ranking model for them, and Poisson shutouts are not under-stated.

### 3.4 X3: same-game coupling by sport (booster-band rungs, pairs keyed by game and k)

Two rates are given for each pair: the joint miss rate observed, then the joint miss expected under independence.

| Pair | NFL | NCAAF | NBA | NCAAB | MLB |
|---|---|---|---|---|---|
| **NEG** spread NO fav × team YES fav: joint miss, observed / independent | 0 / 0.0056 | 0 / 0.0050 | 0 / 0.0057 | 0.0001 / 0.0077 | 0 / 0.0106 |
| ticket cost (pp) | 0.56 | 0.50 | 0.57 | 0.76 | 1.06 |
| **NEG** ML YES fav × spread NO fav: joint miss, observed / independent | 0 / 0.0292 | 0 / 0.0189 | 0 / 0.0284 | 0 / 0.0225 | 0 / 0.0343 |
| ticket cost (pp) | **2.92** | **1.89** | **2.84** | **2.25** | **3.43** |
| ALIGN spread NO fav × team NO fav (φ; joint-hit lift, pp) | 0.44; +3.8 | 0.57; +4.5 | 0.47; +4.0 | 0.31; +2.4 | 0.60; +4.9 |
| ALIGN spread NO fav × team YES dog (φ; lift) | 0.40; +3.1 | 0.39; +2.8 | 0.43; +3.1 | 0.37; +2.9 | 0.23; +2.2 |
| ALIGN fav floor × team YES fav (φ; lift) | 0.44; +2.7 | 0.54; +3.1 | 0.38; +2.6 | 0.36; +2.9 | 0.28; +2.7 |
| **PACE** team YES home × team YES away: joint miss, observed / independent (φ) | 0.0072 / 0.0052 (0.03) | 0.0057 / 0.0060 (0.00) | **0.0095 / 0.0044 (0.08)** | **0.0169 / 0.0071 (0.13)** | 0.0088 / 0.0115 (−0.03) |
| **PACE** team NO home × team NO away: joint miss, observed / independent (φ) | **0.020 / 0.0087 (0.13)** | 0.0058 / 0.0062 (−0.01) | **0.020 / 0.0081 (0.15)** | **0.025 / 0.0073 (0.23)** | 0.0145 / 0.0108 (0.04) |

Pair counts: NFL 2,900–3,200; NCAAF 522–692; NBA 948; NCAAB 7,732; MLB 5,541–15,972. ML YES is the realised favourite win, because no ML prices are on disk.

Reading:
- **R4 is exact in every sport with lines.** The misses of a spread NO on X and a YES on X never coincide, so the loss against independence is m₁m₂. At booster-band rungs, an ML YES pair always clears the 0.003 veto threshold, because the ML miss rate is 0.24–0.44.
- **Pace coupling is new for leg selection.** Both teams' same-side totals in one basketball game, or both NO ceilings in an NFL game, share a pace or shootout factor. They are not independent boosters, so they go in one exposure unit, like an aligned stack.
- NCAAF and MLB team totals across teams are independent.

### 3.5 X2: big favourites, the S719-4 analog

| Sport (big = fav ≥) | NO "fav wins by k" (placeable): n, hit vs N (z) | NO "dog wins by k" (placeable): n, hit vs N (z) | YES "fav wins by k" (not placeable) |
|---|---|---|---|
| NFL (7) | 828: 0.890 vs 0.912, **−2.1** (−1.40) | 795: 0.948 vs 0.914, **+3.4** (3.01) | 33 of 33 hit vs 0.846 (binomial tail 0.004) |
| NCAAF (14) | 176: 0.886 vs 0.911, −2.5 (−0.68) | 116: 0.966 vs 0.929, **+3.6** (2.68) | 60: 0.917 vs 0.876, +4.0 (1.11) |
| NBA (9.5) | 228: 0.882 vs 0.911, −3.0 (−0.82) | 216: 0.935 vs 0.915, +2.0 (0.95) | 12: 0.917 vs 0.840 |
| NCAAB (14.5) | 2,244: 0.887 vs 0.913, **−2.6** (−2.03) | 418: 0.969 vs 0.959, +1.0 (0.91) | 1,826: 0.907 vs 0.902, +0.5 (0.42) |
| Pooled four sports | 3,476: about −2.5 pp (Stouffer z −2.47) | 1,545: 0.953 vs 0.928, **+2.6** (3.60) | 1,931: +0.9 (0.81) |
| MLB (exp. margin ≥ 1 run) | 5,000: 0.927 vs 0.910, +1.8 (2.64) | n/a (run line) | n/a |

Reading:
- In football, big favourites win by more than the close says **and** big underdogs rarely win big. Both placeable forms move. "NO underdog by k" gains and "NO favourite by k" loses.
- On real Kalshi NCAAB mids (CLA-719 T6), the same cells were +0.2 pp (fav-not-blown) and −1.7 pp (dog cover NO 15+). So on the one sport with real quotes, the market had absorbed the floor side.
- Basketball shows only the NO-favourite side.
- **REVIEW flags only.**

### 3.6 X1: real Kalshi player-prop ladders (NBA, NHL), Dec 3–25

| Cell (L mid ≥ 0.85, L width ≤ 5c) | Legs | Games | Hit | Mid | Gap pp (z) | Brier |
|---|---|---|---|---|---|---|
| NBA NO r1 (all four stats) | 3,805 | 104 | 0.916 | 0.913 | +0.3 (0.64) | 0.0762 |
| NBA NO r2 | 369 | 95 | 0.900 | 0.877 | +2.3 (1.48) | 0.0907 |
| NBA YES r1 | 1,741 | 104 | 0.906 | 0.897 | +0.9 (1.17) | 0.0849 |
| NHL points NO r1 | 931 | 97 | 0.898 | 0.897 | +0.1 (0.06) | 0.0913 |
| NBA points / rebounds / assists / threes, YES r1 | 315 / 676 / 416 / 334 | | 0.889 / 0.910 / 0.911 / 0.910 | 0.889 / 0.898 / 0.909 / 0.889 | 0.0 / +1.2 / +0.2 / +2.1 | |

**Next rung down from an in-band r1, at any mid:**

| Ladder family | Pairs | r1 hit vs mid | r2 hit vs mid | Mean mid drop per rung |
|---|---|---|---|---|
| NBA props | 3,617 | 0.924 vs 0.920 (+0.4, z 0.97) | 0.766 vs 0.766 (+0.1, z 0.08) | **15.5 pp** |
| NHL points | 217 | 0.899 vs 0.913 (−1.4, z −0.56) | 0.705 vs 0.716 (−1.1, z −0.33) | **19.6 pp** |
| NCAAB team (reference) | 2,566 | 0.947 vs 0.947 | 0.912 vs 0.914 | 3.3 pp |

**By mid band, NBA YES / NO:**
- 80–90c: +0.6 / −0.4.
- 90–96c: −0.4 / +0.5.
- 96c+: +1.5 (55 legs) / −0.5.
- Width 4–5c YES: −3.2 pp (138 legs, z −1.06). This is directionally consistent with "the ask overstates as width grows" and with the REQUOTE rule.

Reading:
- CLA-305's "safest rung +14.6 pp" is the **mid drop between rungs**. On real mids both rungs are calibrated.
- One rung of tightening costs **15–20 pp on a player leg**, against about 3 pp on a team ladder. An 8-leg ticket of all-r1 NBA props wins 0.924⁸ = 0.531; all-r2 wins 0.766⁸ = 0.119. That is fair in multiple but 4.5x more likely to bust.
- So when a safer rung is capped, **switch players**. This is the standing rule, now quantified across two sports.
- These are standard (non-`*PROT`) quotes. CLA-303 found PROT mid = standard mid, and the CLA-276/296 "PROT under 96c" shortfall was measured against the **ask**, so this result does not contradict R2. R2 (PROT mid ≥ 0.96) stays.

## 4. Cross-sport transfer table (analog, data, expected effect on leg hit, test plan)

| Sport | Analog of the CLA-719 idea | Data available now | Measured effect on true leg hit | Expected effect on Kalshi legs | Test plan |
|---|---|---|---|---|---|
| **NFL** | S719-1 team-total YES floors; big-fav "NO dog by k" | nflverse closes 1999–2026; Kalshi `KXNFLTEAMTOTAL` and `KXNFLSPREAD` quoted (11 and 9 legs today), **not tracked** | Floors +2.3 pp vs N (z 4.8; both halves). NO dog by k vs 7+ favs +3.4 pp (z 3.0). NO fav by k vs 7+ favs −2.1 pp | Up to +2 pp per floor leg **if** Kalshi prices like N; 0 if the mid already absorbs it | Log NFL team markets; 150+ legs from 40+ games; mid-vs-map gap; t ≥ 3.0 after Holm. Mostly Sep 2027 |
| **NCAAF** | Same floor shape; NFL map transfer | 311 ESPN-close games (2026); 48 `KXNCAAFTEAMTOTAL` + 37 spreads today, **not tracked** | Floors +2.8 pp vs N (z 5.3; both halves). NFL map beats N and the own map (Brier z −4.9 / −5.1). NO dog by k vs 14+ favs +3.6 pp | Same as NFL; bowls now, then 2027 | Log NCAAF team markets through the bowls and CFP; score in Sep–Dec 2027 |
| **NBA** | Floor shape; pace coupling | 344 DK-close games; real Kalshi props (calibrated); 38 team totals + 33 spreads today, **not tracked** | Floors +2.3 pp vs N (z 2.3; H2 z 1.2). Both teams' totals pace-coupled (joint miss 2.2–2.5x) | Small; pace coupling matters for ticket P, not leg P | Log `KXNBATEAMTOTAL` and `KXNBASPREAD`; 300+ legs; test floor gap and pace joint-miss ratio |
| **NCAAB** | None (control) | Real Kalshi team mids (T6) and DK closes | Floors +0.4 pp (null); pace coupling strongest (ceilings 3.4x); NO fav by k vs 14.5+ favs −2.6 pp | Excluded from live tickets | Control sport only; keep the CLA-719 S719-4 watch |
| **MLB** | Floor shape **plus** NO-ceiling mirror trap | 6,352 games 2023–Aug 2025 (no 2026 extract); no Kalshi MLB in the offseason pool | Floors +3.5 pp vs N (z 11.1); **NO ceilings −1.5 pp (z −4.75), −2.1 pp at N ≥ 0.90**; own E calibrated | NO ceilings are a trap if any builder prices them by Normal; floors may be under-priced | Build the 2026 MLB extract (Freebuff brief); log Kalshi MLB team totals from Opening Day 2027; 500+ legs |
| **NHL** | Poisson in place of Normal | Exact finals 2023–Dec 22 2026; 155 team totals + 89 spreads + 19 totals today, **not tracked** | Booster-band team-goal legs calibrated to an as-of Poisson (±0.1 pp); no shape effect | None from shape; the R4/R5 NHL coupling from CLA-719 stands | Log NHL team markets; test the mid against the Poisson; largest daily volume, so fastest to 300 legs (about 2–3 weeks) |

## 5. Rules `cla750.legrules.v2` (shadow; changes on top of `cla719.legrules.v1`; thresholds fixed before any forward look)

| Id | Rule | Threshold | Evidence |
|---|---|---|---|
| R1 (kept) | `p_leg = mid`; width > 5c → REQUOTE | | X1 calibrated in NBA, NHL and NCAAB; wide YES −3.2 pp |
| R4 (confirmed, five sports) | Veto same-team negative pairs at `(1−m₁)(1−m₂) ≥ 0.003`. **ML YES X with spread NO X is always vetoed in the booster band** | 0.003 | X3: joint miss 0 everywhere |
| R7 (confirmed, player ladders) | Never step down a player ladder. Switch players; the cost is 15–20 pp per rung | | X1 |
| **R9′ (replaces R9)** | Map used by any model that ranks or prices team-ladder legs (Dabble builder, booster ranker): NFL = own multi-season E; NCAAF = NFL standardized map; NBA = NFL map (rank only); NCAAB = fixed-SD Normal; MLB = own multi-season E (**never a Normal**); NHL = as-of Poisson. A sport's own map may replace these only once it has ≥ 5,000 training team rows | | X2, X2b, X2-NHL |
| **R13 (S750-2)** | MLB team-total NO ceilings: a model number comes only from the MLB own map. If `p_normal − p_map ≥ 1.5 pp` → REVIEW_MLB_CEIL. For a Dabble slip, rank by the map | 1.5 pp | X2 MLB ceiling −1.5 / −2.1 pp, z −4.75 / −7.6 |
| **R14 (S750-3)** | In the NBA, NCAAB and NFL, two team-total legs on **both teams of one game on the same side** form one exposure unit and count against the 3-per-game cap. In Dabble, at most one such pair per slip | | X3 pace rows |
| **R15 (S750-4)** | NO "favourite wins by k" against a big favourite (NBA ≥ 9.5, NCAAB ≥ 14.5, NCAAF ≥ 14, NFL ≥ 7) → REVIEW, and prefer another game. NO "underdog by k" against a big football favourite → `rank_up` flag (never a p change) | | X2 3.5; CLA-719 T6 |
| R10′ | `flag_s719_1` widens to NCAAF and NBA team-total YES legs (`S750_1_SHAPE_FLOOR`): map p − mid ≥ 2 pp → REVIEW. Never raises `p_leg` | 2 pp | X2 |

### 5.1 Pseudocode (implemented in `CLA-750_scripts/cla750_shape_transfer_shadow.py`, not executed)

```
for leg in pool:
    mid, width = (ask+bid)/2, ask-bid ; p_leg = mid
    decision = cla719_decide(leg)                      # scope, REQUOTE, PROT>=96c, R4 veto, band
    if leg.kind == team_total and close(game) stamped before T_dec:
        imp   = (T ± mh)/2
        p_N   = Normal(line, imp, sigma_sport)
        p_map = MAP_SOURCE[sport](line, imp)           # own E | NFL map | Normal | Poisson
        if side == yes and sport in {nfl,ncaaf,nba,mlb} and p_map - mid >= 0.02: flag S750_1
        if sport == mlb and side == no and p_N - p_map >= 0.015:             flag S750_2
    if sport in {nba,ncaab,nfl} and both teams' team_total legs on the same side in one game:
        decision = PASS_STACK_UNIT (one exposure unit)                        # S750-3
    if spread NO on the favourite and |mh| >= BIG[sport]:                     flag S750_4 REVIEW
build: CLA-719 ladder builder unchanged (safest rung, switch never tighten, <=3 legs/game,
       game in <= floor(N/2) tickets, no model-edge exemption)
```

### 5.2 Today's pool (09:16 PT, quotes only)

- **Team legs: 92.**
  - NHL: 22 spread NO, 18 team NO, 14 team YES.
  - NCAAF: 9 spread NO, 5 team YES, 4 team NO, 1 ML.
  - NBA: 8 spread NO, 4 team YES, 3 team NO.
  - NFL: 2 spread NO, 1 team YES, 1 team NO.
- **R4:** one negative pair, SCAR ML YES (0.825) with NO "SCAR by 36". The cost is now **0.014**, so veto; this matches CLA-719's 08:10 verdict.
- **R14:** no same-game, same-side team-total pairs on both teams in NBA, NFL or NCAAF today.
- **S750-1 and S750-4 flags need the book close for each game.** There is no Dec 28 close sidecar on disk that I may read, so the flags are **not computed**. The 10 NBA, NCAAF and NFL team-total YES legs (mean mids 0.946 / 0.959 / 0.975) are the candidates.

## 6. Shadow-output schema `cla750.shape.v1` (one append-only row per team-ladder leg, joined at the pre-bet snapshot)

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `"cla750.shape.v1"` |
| `ticker`, `side`, `sport`, `kind`, `game_key`, `team`, `line` | str/int | Core 6 only |
| `mid`, `width`, `quote_ts` | float/ISO | |
| `p_leg` | float | **Always the mid** |
| `imp`, `close_ts` | float/ISO | The implied team total (or λ for NHL) from a close stamped before `T_dec` |
| `p_normal`, `p_map`, `map_source` | float/str | `own`, `nfl_transfer`, `normal` or `poisson` (R9′) |
| `neg_partners` | list[[ticker, cost]] | R4 |
| `pace_partners` | list[ticker] | R14 |
| `decision_shadow` | enum | CLA-719 enums plus `PASS_STACK_UNIT` for pace pairs |
| `review_flags` | list | `S750_1_SHAPE_FLOOR`, `S750_2_MLB_CEIL_TRAP`, `S750_4_BIGFAV_NO_FAV_BY_K`, `S750_4_BIGFAV_NO_DOG_BY_K_PLUS` |
| `cla719_row_id` | str | Join |
| `outcome` | 0/1/null | Post-settlement join only |

Post-mortem:
- Attribute a miss to `pace_stack` when both pace partners missed.
- Attribute it to `mlb_ceiling_skew` when an S750-2-flagged NO ceiling missed.
- Report `p_map − mid` as information, never as the cause.

## 7. Promotion criteria (all required, then Blaine's yes)

1. **Logging prerequisite (production change, needs sign-off).** Extend the forward tracker to `KXNHLTEAMTOTAL`, `KXNHLSPREAD`, `KXNBATEAMTOTAL`, `KXNBASPREAD`, `KXNCAAFTEAMTOTAL`, `KXNCAAFSPREAD`, `KXNFLTEAMTOTAL`, `KXNFLSPREAD`, and `KXMLB*` team markets from Opening Day 2027, with First/Last mid, width and outcome. Without this, none of S750-1, -2 or -4 can be tested on real quotes.
2. **S750-1 (shape floors, per sport).**
   - At least 300 forward Kalshi legs from at least 80 games in that sport.
   - Flagged legs (map − mid ≥ 2 pp) hit ≥ mid + 2 pp, game-clustered t ≥ 3.0 after Holm over the cumulative 527-look family.
   - The same sign in both halves, with unflagged legs calibrated to their mid.
   - Order of readiness: NHL is not applicable (no shape); NBA team totals first (daily volume); NCAAF and NFL in Sep 2027; MLB from Apr 2027.
3. **S750-2 (MLB ceiling trap).** As a Dabble or model rule it needs only a paper test on the 2026 MLB season extract (not yet built): the Normal-priced NO ceiling at N ≥ 0.90 must hit ≥ 1.5 pp below N with t ≥ 3.0. On Kalshi it needs 300 or more 2027 legs.
4. **S750-3 (pace unit).** This is a construction rule. Replay graded Dec 1–26 tickets in `data/real_kalshi_combos.jsonl` that held both teams' totals in one game, and compare the joint-miss ratio with the X3 prediction (≥ 2x). Then 2 weeks of shadow logging after the holdout opens.
5. **S750-4.** REVIEW only. Re-open only on real Kalshi NFL or NCAAF spread quotes with t ≥ 3.0.
6. Every version is logged in the multiple-testing ledger, single-contract paper tests come first, and one untouched holdout is kept.

## 8. Effects on the brief's priorities (dollars and probabilities)

- **Protected star floors.** X1 shows non-PROT Kalshi prop mids are calibrated in the NBA and NHL at every band. The 96c rule for `*PROT` YES stays (it is an ask-based shortfall). Tightening a player rung costs 15–20 pp, so switching players is the only safe response to a cap.
- **Right-tail breakouts.** No new evidence. Team NO ceilings are calibrated to the Normal in football and basketball and over-rated in MLB, so there is no right-tail lift to harvest on team ladders.
- **Independent extreme tail-total and spread boosters.** Only NCAAF and MLB team totals are independent across teams. NBA, NCAAB and NFL same-game pairs are pace-coupled (R14). Negative same-team pairs cost exactly m₁m₂, which is 1.9–3.4 pp for an ML pairing.
- **Dabble 16 legs** (exactly 16, at most 2 per game, no negative pairs):

  | Slip | Builder's estimate (Normal) | True rate | Ratio |
  |---|---|---|---|
  | 16 NFL floors, N ≥ 0.90 legs | 0.433 (0.949¹⁶) | 0.594 (0.968¹⁶) | 1.37x |
  | 16 NCAAF floors | 0.418 | 0.635 | 1.52x |
  | 16 NBA floors | 0.463 | 0.625 | 1.35x |
  | 16 MLB NO ceilings | 0.418 (0.947¹⁶) | **0.292** (0.926¹⁶) | 30% shortfall |

  - A Normal-priced builder therefore ranks the wrong legs. R9′ fixes the ranking without touching `p_leg`.
- **Combo multiplier efficiency.** This is hypothetical until Kalshi team mids are logged. If Kalshi priced 8 NFL floor legs like the Normal (0.949 each, fair 1.52x), the true win probability would be 0.771 and the EV +17% per $1 staked, so +$0.43 on a $2.50 ticket. If the mids already absorb the shape (as they do in NCAAB), the EV is 0.
- **Pre-bet and post-mortem auditing.** Add `pace_partners`, `map_source` and the S750 flags to the immutable snapshot (section 6).

## 9. Multiple testing, limits and what is not done

- **Looks in this pass: 222.**
  - X1: 48.
  - X2 main: 20.
  - X2 splits: 70.
  - X2-NHL: 24.
  - X2b: 15.
  - Placeable split: 10.
  - X3: 35 (structural).
- Bonferroni needs |z| ≥ 3.69 at 222 looks, and |z| ≥ 3.90 in the cumulative family (CLA-647 + 691 + 719 + 750 = 527).
- **Survivors at 527:**
  - MLB floor vs N (z 11.1; halves 10.0 / 5.9).
  - MLB NO ceiling vs N (z −4.75; −7.6 at N ≥ 0.90).
  - NCAAF floor vs N (z 5.3; halves 5.0 / 3.1).
  - NFL floor (replication, z 4.8).
  - NCAAF NFL-map Brier (z −4.9 vs N, −5.1 vs own E).
  - MLB own-E Brier (z −4.1).
- **Not surviving:** NBA floor (2.3), all big-favourite cells (max 3.6), and all X1 cells.
- **These are book-close tests, not Kalshi tests.** The thin left tail is a property of scores around a sportsbook close. A Kalshi mid can already contain it; on NCAAB, the only sport with real team mids, it does.
- **NCAAF clustering.** 173 games on about 20 test dates, and 4 nested k-rungs per team. Date clustering absorbs the nesting, but with this few clusters the z should be read as roughly t with 19 df.
- **NBA and NCAAF are single-season** (Nov–Dec 2026), with early-season training as short as 214 rows. That is partly why their own E loses to the Normal.
- **MLB** ends in Aug 2025 (no 2026 extract on disk). The win-probability-to-margin map is linear in the logit and fit on prior seasons. The run line is fixed at 1.5, so the margin cells are not Kalshi-shaped.
- **NHL** uses a model mean (as-of rate), not a market, so a Kalshi mid could differ from both P and E.
- **ML YES** is the realised win indicator (no ML prices on disk). The ML pair costs are therefore the structural m₁m₂ at the realised miss rate.
- **Today's pool** was rewritten between CLA-719 (08:10) and this run (09:16): the CLA-725 rewrite trap. Section 5.2 refers to the 09:16 file.
- **Not done:** the S750-1 flags on today's legs (no Dec 28 close sidecar), the 2026 MLB extract, and the R4/R14 ticket replay on placed Dec 1–26 tickets. These are the next steps.
- **Holdout:** no outcome dated 2026-12-27 or later was read.

## 10. Files (`research/claude_architect/reports/CLA-750_scripts/`)

- `README.md`: inputs, outputs and jq bodies.
- `res_x1_prop_rung_rank.json`.
- `rows_{nba,ncaab,ncaaf,mlb,nfl}.jsonl`, `x2_events.jsonl` (153,612), `res_x2_cells.jsonl`.
- `x2_nhl_events.jsonl` (38,676).
- `res_x3_coupling.jsonl`.
- `cla750_shape_transfer_shadow.py` (unexecuted prototype).

## 11. Verdicts

| Item | Verdict |
|---|---|
| S719-1 floor shape: NCAAF / NBA / MLB / NCAAB / NHL | **TRANSFERS** (z 5.3) / **LEAN** (z 2.3) / **TRANSFERS** (z 11.1) / **NULL** / **NULL (Poisson fits)** |
| MLB team NO ceilings over-rated by the Normal | **NEW LEAD S750-2** (z −4.75; −7.6 at 90%+) |
| R9 "empirical never Normal" | **REVISED to R9′** (map source by sport) |
| R4 cost = m₁m₂ | **CONFIRMED** in five sports |
| Both teams' same-side totals (NBA, NCAAB, NFL) | **SHADOW rule R14** (one exposure unit) |
| Big-favourite floors | **WATCH S750-4** (football only for "NO dog by k"; NO-fav side negative in four sports) |
| Kalshi prop mid = leg p; tighter rung fair; step 15–20 pp | **CONFIRMED** (NBA, NHL) |
| Forward test feasible today | **No.** The tracker logs no non-NCAAB team markets (production change for Blaine) |
| Promotions to live | **0** |
