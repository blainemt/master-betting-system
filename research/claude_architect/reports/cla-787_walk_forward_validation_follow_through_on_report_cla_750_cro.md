# CLA-787: Walk-forward validation of CLA-750 (cross-sport transfer of the CLA-719 leg rules), pass 3

Research only. I placed no bets, sent no RFQs, opened no database (`*.db`, `*.sqlite`, `-wal`, `-shm`) or parquet file, edited no production code, restarted nothing and ran no state-changing git command.
- Every graded row is on a game dated **before 2026-12-27**. In the placed-ticket replay, any ticket holding a leg whose ticker date token is Dec 27 or later was dropped whole (32 of 604 tickets) before anything was counted. The holdout stays sealed.
- Run: December 28, 2026, 10:46–11:35 PT. `python3` ran in this session (numpy 2.5, scipy 1.18). Every number below comes from the scripts in `CLA-787_scripts/` and is reproducible from their logs.

## Executive summary

CLA-750 picked a map source per sport (rule R9′) and proposed four flags by looking at the whole test window at once. This pass replays those choices **strictly forward**: each arm and each correction uses only events dated before the day it scores. It adds three data sources CLA-750 did not use: real Kalshi team-total legs from 572 placed tickets, a chronological re-scoring of about 14,000 real Kalshi tracker legs, and a 332-date simulation of 16-leg slips.

1. **A walk-forward map selector beats the fixed R9′ table, and the Normal by a wide margin, at picking 16-leg slips.** It picks the arm with the lowest Brier score so far, per sport and leg family. With exactly 16 legs, at most 2 per game, and the R4 and R14 vetoes, slip wins rise from **0.247 to 0.413** (paired t 5.2), and legs hit rise from **0.914 to 0.942** (t 6.4). That holds in 2024, 2025 and 2026. The fixed R9′ table gets 0.380 (t 4.0). The Normal builder loads up on MLB NO ceilings, which is the S750-2 trap.
2. **R9′ is wrong for MLB floors.** MLB's own expanding map **over-states** team-total YES floors forward: −1.06 pp (z −3.3) overall and −1.32 pp (z −3.7) at 90%+. A one-parameter **negative binomial** (mean = implied total, dispersion by moments on earlier games) is calibrated: +0.35 pp overall, +0.05 pp at 90%+, ECE 0.29 pp, and Brier better than the Normal at z −7.8. For MLB **NO ceilings** the own map stays best (90%+: +0.32 pp), while the NB fails (−1.07 pp). The new rule is **R9″**: MLB floors use NB, MLB ceilings use the own map.
3. **S750-2 replicates forward.** Normal-priced MLB team NO ceilings at 90%+ hit 0.926 against 0.947 (−2.1 pp, z −7.45, n 18,425). A uniform logit shift learned forward does **not** repair it (−1.35 pp, z −5.0). The trap is in the shape of the tail, so only a map fixes it.
4. **Real Kalshi quotes do not show the S750-1 edge.**
   - On 126 placed **NBA team-total YES** legs joined to the DraftKings close, the Kalshi ask (0.811) sits **above** both the close Normal (0.783) and the NFL map (0.789). The flag "map − ask ≥ 2 pp" fired on only 5 legs.
   - Across 14 tracker families, a per-family offset to the last pre-tip mid, learned forward, **never** improved Brier (best z −1.2).
   - R1 (`p_leg = mid`) holds. S750-1 as a Kalshi flag is **parked**.
5. **Protected floors under 96c fail again on unique placed legs.**
   - NBA `*PROT` YES: 0.839 hit against a 0.885 ask (−4.7 pp, z −3.3, 712 legs). Every band under 96c is negative; 88 of 88 legs at 96c+ hit.
   - NFL `*PROT` YES: −16.1 pp (z −3.0, 84 legs).
   - R2 (`*PROT` YES needs a 96c+ ask) stands.
6. **Construction rules hold on real tickets.**
   - **R4:** 45 distinct negative same-team pairs on 22 placed tickets had 0 joint misses (1.03 expected under independence).
   - **R14:** 53 pace pairs (both NBA teams' totals on the same side) on 24 tickets had 3 joint misses against 1.55 expected (1.9x, not significant). On book closes the ratio is stable across halves: NBA 2.1–2.6x, NCAAB 2.1–3.8x, NFL ceilings 1.9–2.9x.
   - **New:** MLB both-team NO ceilings run 1.23x and 1.46x in the two halves (231 joint misses against 173 expected). R14 widens to MLB ceilings as a soft unit.
7. **Promotions to live: 0.** The December 27 research-only hold stands. Section 7 has the paper and shadow gates for R9″, the selector and the R14 widening.

---

## 1. What this pass adds to CLA-750

| CLA-750 item | CLA-750 status | Pass 3 test | Pass 3 result |
|---|---|---|---|
| R9′ map table (NFL own E; NCAAF and NBA use the NFL map; NCAAB Normal; MLB own E) | Chosen in-sample on the full window | W1: score R9′ after a 15-date burn-in; the selector WFS picks the arm by prior Brier | **Revised to R9″** (MLB floors use NB). NCAAB Normal confirmed. The NBA and NCAAF NFL-map choice is not significant forward |
| S750-1 team-floor shape | Book-close only; "Kalshi untested" | W6b: placed Kalshi NBA team-total legs against the close N and X | **Parked.** The ask is already above both models; 5 flags in 126 legs |
| S750-2 MLB ceiling trap | z −4.75 in-sample | W1 forward and SHIFT arm | **Replicated** (90%+: z −7.45). A shift does not fix it; the map does |
| R1 `p_leg = mid` on props | Calibrated in-sample | W5: forward per-family offset on 14 families | **Holds.** No offset beats the mid |
| R2 `*PROT` YES ≥ 96c | Ask-based shortfall | W6a: unique placed legs by band | **Holds** (−4.7 pp NBA, −16 pp NFL under 96c) |
| R4 negative pairs | Book-close only | W6c: placed tickets | **Holds** (0 of 45) |
| R14 pace unit | In-sample; NBA, NCAAB, NFL | W7 halves; W6c placed tickets | **Stable.** Extend softly to MLB ceilings |
| Dabble effect | Arithmetic only (0.949¹⁶ against 0.968¹⁶) | W4: 332-date 16-leg slip simulation | **Large and stable** for the selector |

## 2. Data and walk-forward design

| Source (all derived files) | Rows | Window | Used in |
|---|---|---|---|
| `CLA-750_scripts/x2_events.jsonl` (N, E per event; geometry reconstructed exactly: 0 mismatches in 153,612) | 153,612 | MLB 2024-03-20 → 2025-08; NFL 2024-09 → 2026-12-26; NBA, NCAAB, NCAAF Nov–Dec 2026 | W1–W4, W7 |
| `CLA-750_scripts/rows_nfl.jsonl` (games before 2024-08-01: 6,706; RMS 9.455 team, 13.263 margin) | | | Arm X |
| `CLA-750_scripts/rows_mlb.jsonl` | 6,352 games | 2023 → Aug 2025 | Arm NB dispersion (earlier dates only) |
| `CLA-635_scripts/st635.jsonl` (last pre-tip mid `lm`, width `lw`, outcome) | about 14,000 scored after a 5-date burn-in (14 families) | Dec 3–25 | W5 |
| `data/real_kalshi_combos.jsonl`, `row_type == "leg_grades"` rows, latest per combo ticker | 572 tickets, 10,216 unique (ticker, side) legs | Oct 21 → Dec 26 | W6 |
| `CLA-077_scripts/nba_games.jsonl` (DraftKings close total and spread) | 344 games | to Dec 25 | W6b |

**Arms** (per event, using only earlier dates):
- **N:** fixed-SD Normal.
- **E:** the sport's own expanding empirical map.
- **X:** NFL standardized map from games before 2024-08-01, rescaled by the target sport's σ. It is legitimately forward for every non-NFL event and for NFL tests from 2024-09.
- **NB:** MLB team totals only. `Y ~ NegBin(mean = imp, r)`, with `r = Σμ² / Σ((y − μ)² − μ)` over all MLB team-games dated before the event.
- **R9P:** CLA-750's R9′ choice.
- **WFS:** per (sport, family), the arm among {N, E, X, NB} with the lowest cumulative Brier on earlier test dates. N is used until 15 earlier test dates exist.
- **SHIFT:** N plus one logit offset, fitted by Newton on all earlier test events of the same (sport, family).

**Scoring:**
- Only events after each family's 15-date burn-in are scored, so every arm is evaluated on the same rows.
- z is clustered by date for book-close tests and by game for Kalshi legs.
- ECE is the count-weighted mean |hit − p| over the buckets 0.80–0.85, 0.85–0.90, 0.90–0.93, 0.93–0.96 and 0.96+.
- Cells where every leg hit give a meaningless z (for example "z 35"). They are marked n/m and never used.

## 3. Results

### 3.1 W1: forward calibration by arm (team-total legs; hit − p in pp, with z; ΔBrier against N, with z)

| Sport, leg | n (dates) | Hit | N | E (own) | X (NFL map) | NB | WFS (selector) | SHIFT |
|---|---|---|---|---|---|---|---|---|
| MLB YES floor | 14,195 (309) | 0.902 | +3.40 (10.4) | −1.06 (−3.3); ΔB −0.0011 (−3.6) | +2.43 (7.5); ΔB −0.0006 (−9.4) | **+0.35 (1.1); ΔB −0.0020 (−7.8)** | +0.32 (1.0); ΔB −0.0019 (−7.6) | −0.77 (−2.4); ΔB −0.0009 (−3.0) |
| MLB NO ceiling | 30,648 (309) | 0.896 | −1.45 (−4.5) | **+0.31 (1.0); ΔB −0.0003 (−2.6)** | −0.44 (−1.4); ΔB −0.0002 (−3.5) | −1.10 (−3.4); ΔB −0.0000 (−0.4) | +0.13 (0.4); ΔB −0.0002 (−2.4) | −0.12 (−0.4); ΔB −0.0000 (−0.1) |
| NFL YES floor | 5,506 (166) | 0.932 | +2.38 (4.6) | +1.55 (3.0); ΔB −0.0003 (−4.0) | (selector only) | n/a | +1.18 (2.3); ΔB −0.0004 (−3.5) | −0.15 (−0.3); ΔB −0.0004 (−1.3) |
| NFL NO ceiling | 5,784 (166) | 0.907 | −0.38 (−0.6) | +0.91 (1.5); ΔB +0.0001 (0.4) | | | +0.34 (0.5); ΔB +0.0001 (0.9) | +0.26 (0.4); ΔB +0.0001 (0.9) |
| NBA YES floor | 1,008 (20) | 0.929 | +1.75 (1.2) | +2.19 (1.5); ΔB +0.0002 (1.9) | +0.71 (0.5); ΔB −0.0003 (−0.8) | | = X | −0.65 (−0.4); ΔB 0.0000 |
| NBA NO ceiling | 1,008 (20) | 0.915 | +0.36 (0.3) | +0.43 (0.3); ΔB +0.0002 (2.4) | +1.42 (1.0); ΔB +0.0002 (0.7) | | +0.51; ΔB +0.0002 (1.7) | ΔB +0.0002 (2.0) |
| NCAAB YES floor | 10,312 (31) | 0.911 | **+0.07 (0.2)** | −0.12; ΔB 0.0000 (0.5) | −0.93 (−2.7); ΔB +0.0001 (1.3) | | −0.68; ΔB +0.0001 (1.6) | ΔB +0.0001 (1.6) |
| NCAAB NO ceiling | 10,312 (31) | 0.915 | +0.42 (0.8) | +0.32; ΔB 0.0000 (−0.4) | +1.51 (3.0); ΔB +0.0002 (2.0) | | +0.38; ΔB 0.0000 (1.0) | ΔB 0.0000 |
| NCAAF YES floor | 140 (7) | 0.921 | +1.55 (0.5) | +1.83 | +0.55; ΔB −0.0002 (−0.4) | | = X | |

The margin families (favourite floor and ceiling) are in `res_wf_cells.json`. The ones that matter:
- **NFL favourite-margin floor** (placeable as NO "underdog by k" or YES "favourite by k"): +2.76 pp against N (z 4.3). WFS is +1.91 pp with ΔB −0.0006 (z −3.65); R9P/E is +2.28.
- **MLB favourite-margin ceiling** (NO "favourite by k", run line): N +1.28 pp (z 3.5); E +0.63 pp; X +1.80 pp.

Reading:
- **MLB floors:** E is too high and N far too low. NB is the only calibrated arm, and the selector found it on its own (it chose NB for 98% of MLB floor events).
- **MLB ceilings:** E is calibrated and NB is not. The run distribution's right tail (crooked innings) is heavier than a negative binomial fitted to the whole distribution. The selector chose E for 75% and X for 25%.
- **NFL floors:** every arm still under-states them, E included. NFL floors since 2024 hit even more often than the 1999–2023 history implies. SHIFT is the best-calibrated arm at 90%+ (+0.36 pp), but its Brier gain is not significant (z −1.3).
- **NCAAB:** N is best. The NFL map hurts floors (−0.9 pp at 90%+, z −3.0). R9′ "NCAAB = Normal" is confirmed forward.
- **NBA and NCAAF:** after a 15-date burn-in only 20 and 7 dates remain, so these cells cannot confirm or reject the NFL-map choice. CLA-750's full-window NCAAF result (X Brier z −4.9) needs no burn-in, because X uses no NCAAF data, so it stands as evidence. It still needs a forward season.

### 3.2 W2: reliability buckets (predicted bucket: n, mean p → hit)

**MLB team YES floors** (the S750-1 cell with the most data):

| Bucket | N | E (R9′) | NB (R9″) |
|---|---|---|---|
| 0.80–0.85 | 4,622: 0.826 → 0.851 | 1,902: 0.835 → 0.829 | 2,855: 0.828 → 0.837 |
| 0.85–0.90 | 6,271: 0.873 → **0.914** | 3,413: 0.876 → 0.869 | 1,994: 0.870 → 0.875 |
| 0.90–0.93 | 2,671: 0.914 → **0.949** | 3,836: 0.916 → 0.915 | 2,971: 0.920 → 0.920 |
| 0.93–0.96 | 507: 0.939 → 0.961 | 2,032: 0.945 → **0.927** | 5,553: 0.943 → **0.943** |
| 0.96+ | 57: 0.974 → 0.983 | 3,012: 0.976 → **0.952** | 270: 0.965 → 0.974 |
| ECE | 3.42 pp | 1.06 pp | **0.29 pp** |

The own map's error sits exactly in the 93c+ protected-floor band (−1.9 and −2.5 pp), which is where a ticket builder would anchor.

**MLB team NO ceilings** (S750-2):

| Bucket | N | E (R9′ = R9″) | NB |
|---|---|---|---|
| 0.85–0.90 | 7,501: 0.875 → 0.863 | 12,114: 0.876 → 0.877 | 9,350: 0.877 → 0.863 |
| 0.90–0.93 | 6,366: 0.916 → **0.891** | 5,330: 0.914 → 0.917 | 7,193: 0.914 → 0.896 |
| 0.93–0.96 | 4,397: 0.941 → **0.923** | 5,847: 0.952 → 0.958 | 6,512: 0.945 → 0.943 |
| 0.96+ | 7,662: 0.977 → **0.958** | 1,815: 0.962 → 0.955 | 4,055: 0.969 → 0.958 |
| ECE | 1.67 pp | **0.40 pp** | 1.11 pp |

**NFL team YES floors:**

| Bucket | N | E | WFS | SHIFT |
|---|---|---|---|---|
| 0.85–0.90 | 1,258: 0.893 → 0.923 | 738: 0.884 → 0.909 | 738: 0.857 → 0.879 | 1,380: 0.881 → 0.864 |
| 0.90–0.93 | 442: 0.917 → 0.937 | 946: 0.907 → 0.926 | 1,442: 0.908 → 0.925 | 1,207: 0.921 → 0.927 |
| 0.93–0.96 | 1,188: 0.935 → 0.957 | 1,430: 0.943 → 0.955 | 1,430: 0.947 → 0.955 | 1,678: 0.949 → 0.949 |
| 0.96+ | 1,188: 0.977 → 0.992 | 1,188: 0.987 → 0.992 | 1,188: 0.988 → 0.992 | 1,241: 0.983 → 0.989 |
| ECE | 2.38 | 1.54 | 1.18 | **0.69** |

**NCAAB team YES floors** (control): N ECE 0.34 pp, with every bucket within ±0.6 pp. No arm beats it.

### 3.3 W3: does a learned uniform shift transfer? (SHIFT against N, by chronological thirds, ΔBrier with z)

| Cell | Third 1 | Third 2 | Third 3 | Verdict |
|---|---|---|---|---|
| MLB floor | −0.0012 (−2.1) | −0.0015 (−3.0) | +0.0000 (0.1) | Gain fades in the last third; NB dominates (ΔB −0.0020) |
| MLB ceiling | +0.0001 (0.6) | −0.0000 (−0.2) | −0.0001 (−0.7) | **Null.** At 90%+ SHIFT is still −1.35 pp (z −5.0) |
| NFL floor | −0.0007 (−1.0) | −0.0001 (−0.2) | −0.0005 (−0.9) | Right sign, never significant |
| R9′ against N, MLB ceiling | −0.0001 (−0.7) | −0.0002 (−1.4) | −0.0004 (−2.6) | The map's gain **grows** over time |

A shift moves the whole curve; S750-1 and S750-2 are tail-shape effects. **Reject SHIFT** as a production method. It survives only as the NFL-floor calibration REVIEW (section 5, R16).

### 3.4 W4: 16-leg slip simulation (332 test dates, Mar 2024 → Dec 2026, NCAAB excluded)

Construction for every arm:
- exactly 16 legs at one rung k, with families tt floor, tt ceiling, margin floor and margin ceiling;
- at most 2 legs per game;
- R4 veto (spread NO on the favourite with the favourite's team YES floor);
- R14 veto (both teams' same-side totals in the NBA or NFL);
- rank by the arm's p and take the top 16.

The candidate pool and the outcomes are identical across arms. Only the ranking differs.

| k = 1.25 (rung p ≈ 0.89 under N) | Leg hit | Slip win (16/16) | Predicted slip win | Δ legs/slip vs N (t) | Δ slip win vs N (t) |
|---|---|---|---|---|---|
| N | 0.914 | 0.247 | 0.222 | | |
| R9′ (fixed table) | 0.937 | 0.380 | 0.374 | +0.36 (5.1) | +0.133 (4.0) |
| **WFS (selector)** | **0.942** | **0.413** | 0.331 | **+0.45 (6.4)** | **+0.166 (5.2)** |
| SHIFT | 0.932 | 0.358 | 0.299 | +0.29 (4.3) | +0.111 (3.6) |

| By year, slip win (N / R9′ / WFS) | 2024 (167 dates) | 2025 (141) | 2026 (24) |
|---|---|---|---|
| k = 1.25 | 0.293 / 0.395 / **0.443** | 0.191 / 0.355 / **0.369** | 0.250 / 0.417 / **0.458** |
| k = 1.5 | 0.425 / 0.425 / **0.455** | 0.319 / 0.411 / **0.433** | 0.333 / 0.625 / 0.625 |

At k = 1.5 the WFS gain is +0.22 legs (t 4.0) and +0.084 slip wins (t 2.8).

What changes is the mix. The N builder spends 2,268 of its 5,312 slip slots on MLB NO ceilings, the S750-2 trap. WFS spends 3,810 on MLB YES floors, 510 on NFL floors and 149 on MLB ceilings.
- The fixed R9′ table is **the best-calibrated** at slip level (predicted 0.374, realised 0.380).
- WFS is under-confident (predicted 0.331, realised 0.413) but **picks better legs**.
- So use WFS for ranking and the R9″ table for the probability a slip is quoted at.
- Dollars: at a fixed payout per slip, a $10 16-leg slip built by WFS returns **1.67x** what a Normal-ranked slip returns (0.413 / 0.247). At k = 1.5 it returns 1.23x.

**This is a ranking test on book-close synthetic rungs, not on Dabble lines.** Real Dabble legs are book main lines and props at Dabble's prices. What transfers is that **the probability model used to rank legs decides which legs fill a 16-leg slip**, and a Normal ranker fills it with MLB NO ceilings.

### 3.5 W5: real Kalshi tracker legs (last pre-tip mid ≥ 0.80, width ≤ 5c, Dec 3–25), forward offset against the mid

| Family | n (games, dates) | Hit | Mid | Gap pp (z) | ΔB OFF vs mid (z) | 90–96c: n, gap pp (z) | 96c+: n, gap pp |
|---|---|---|---|---|---|---|---|
| NBA points NO | 1,166 (86, 12) | 0.886 | 0.886 | +0.0 (0.0) | +0.00015 (1.0) | 423, +0.2 (0.2) | 61, all hit (n/m) |
| NBA rebounds NO | 1,142 | 0.890 | 0.888 | +0.1 (0.2) | +0.00019 (0.8) | 378, +1.2 (0.9) | 119, −1.6 (−0.8) |
| NBA threes NO | 1,279 | 0.885 | 0.889 | −0.4 (−0.4) | +0.00069 (**2.6**) | 477, +1.1 (1.0) | 100, −2.7 (−1.1) |
| NBA assists NO | 952 | 0.891 | 0.893 | −0.3 (−0.3) | +0.00018 (0.6) | 339, −0.5 (−0.4) | 116, +0.5 |
| NBA points / rebounds / assists / threes YES | 494 / 788 / 451 / 448 | | | −0.6 / −0.6 / −0.8 / +1.4 | all ≥ 0 | | |
| NHL points NO | 799 (59, 9) | 0.902 | 0.876 | **+2.7 (2.1)** | −0.00041 (−1.2) | 263, +1.1 (0.6) | 3 |
| NCAAB spread NO | 2,753 (484, 14) | 0.931 | 0.927 | +0.3 (0.5) | +0.00009 (2.1) | 913, +0.1 (0.1) | 1,118, +1.0 (2.0) |
| NCAAB total YES / NO | 1,608 / 1,525 | 0.887 / 0.890 | 0.892 / 0.892 | −0.5 / −0.2 | +0.00006 / +0.00069 | +0.1 / +0.2 | |
| **Pooled mid ≥ 0.90** | NBA 2,674 / NHL 266 / NCAAB 4,000 | 0.934 / 0.932 / 0.949 | 0.932 / 0.921 / 0.944 | +0.2 (0.3) / +1.1 (0.6) / +0.5 (1.1) | +0.0001 (1.0) / −0.0003 (−1.9) / +0.0002 (1.5) | | |

- A forward offset **never** helps, and it hurts NBA threes NO (z 2.6). **R1 holds forward.**
- The one recurring gap is **NHL player points NO at 80–90c: +3.5 pp (z 2.15)**. Placed legs agree (NHL prop NO at 90–93c: +3.5 pp, z 2.35, section 3.6). The two samples overlap in markets, so they are not independent.
- Blaine's standing order bars player NO ceiling traps on live tickets, so this is a research note only (**L787-1**). It is not a candidate rule.

### 3.6 W6: placed Kalshi legs (unique (ticker, side), median side ask; hit − ask)

**W6a: families most relevant to the brief.**

| Family | Legs (games) | Hit | Ask | Gap pp (z) | By ask band: gap pp (n) |
|---|---|---|---|---|---|
| **NBA `*PROT` YES** | 712 (168) | 0.839 | 0.885 | **−4.65 (−3.33)** | <85: −8.5 (172); 85–90: −1.5 (186); 90–93: −5.8 (151); 93–96: **−7.8 (115)**; **96+: 88/88 hit** |
| **NFL `*PROT` YES** | 84 (25) | 0.702 | 0.864 | **−16.1 (−2.98)** | <85: −21.9 (33); 85–90: −14.4 (22); 90–93: −21.9 (13) |
| NBA prop YES (non-PROT) | 1,681 (562) | 0.851 | 0.846 | +0.4 (0.5) | 90–93: −0.1; 93–96: +0.2; 96+: −4.8 (76) |
| NBA prop NO | 2,058 (534) | 0.892 | 0.886 | +0.6 (0.8) | 90–93: +0.4; 93–96: −0.1; 96+: −0.3 (175) |
| NHL prop NO | 1,087 (144) | 0.872 | 0.861 | +1.2 (0.9) | 90–93: **+3.5 (2.35)** (197); 93–96: −0.4; 96+: −6.9 (28) |
| NFL prop NO | 520 (115) | 0.821 | 0.840 | −1.9 (−1.3) | 90–93: +2.0; 93–96: +0.7; 96+: −2.0 |
| NBA team total YES | 162 (58) | 0.827 | 0.823 | +0.5 (0.1) | 93–96: +2.7 (25) |
| NBA game total NO (tail booster) | 83 (49) | 0.904 | 0.845 | +5.8 (1.65) | 85–90: +5.7 (27) |
| NHL game total NO (tail booster) | 72 (57) | 0.819 | 0.844 | −2.4 (−0.5) | |
| NBA / NHL / NCAAB spread NO | 148 / 76 / 224 | 0.831 / 0.763 / 0.862 | 0.843 / 0.818 / 0.873 | −1.1 / −5.5 / −1.1 | none significant |

- **`*PROT` YES under 96c** has failed on every placed-leg cut since CLA-276. This dedupe by unique leg, across 572 tickets, is the cleanest version: about −5 pp in the NBA and −16 pp in the NFL. Note that the `*PROT` deficit is measured against the ask, and CLA-303 found PROT mid = standard mid.
- **Tail-total boosters:** NBA game-total NO legs +5.8 pp (z 1.65, 83 legs); NHL −2.4 pp. Neither is significant. That is consistent with CLA-298's lead (z 1.9), with no new support.

**W6b: S750-1 on real Kalshi NBA team totals.** 152 legs (40 games for YES) were joined to the DraftKings close. The ticker convention (YES iff the team scores ≥ the strike) matched the market result on 152 of 152.

| Side, cut | n (games) | Hit | Ask | Close N | NFL map X | Hit − ask | ΔBrier X vs ask (z) | Flag X − ask ≥ 2 pp |
|---|---|---|---|---|---|---|---|---|
| YES, all | 126 (40) | 0.841 | 0.811 | 0.783 | 0.789 | +3.0 (0.65) | −0.0031 (−0.84) | 5 legs, 5 hit (ask 0.894) |
| YES, ask ≥ 0.90 | 32 (20) | 0.938 | 0.927 | 0.900 | 0.910 | +1.1 (0.18) | +0.0023 (0.85) | 4 legs, 4 hit |
| NO, all | 26 (11) | 0.923 | 0.867 | 0.853 | 0.845 | +5.7 (1.21) | +0.0048 (1.47) | 1 |

- Kalshi's NBA team-total YES asks run **2–3 pp above** both close-derived models, so the market already prices a thin left tail. A model-over-ask flag almost never fires.
- The 5 flagged legs all hit (+10.6 pp, z 3.3), but 5 legs from about 4 games is anecdote.
- **S750-1 on Kalshi is PARKED.** Re-open it only with ≥ 150 tracked NBA team-total legs (section 7).
- Caveats:
  - The close comes from ESPN pickcenter and can be later than the placement, which is mild look-ahead in the models' favour, and the models still lose.
  - Placed legs were chosen by a builder.
  - 49 legs did not join (team-code or date misses).

**W6c: construction pairs on the 572 kept tickets.**

| Pair type | Distinct pairs (tickets) | Joint misses observed | Expected under independence at asks | Reading |
|---|---|---|---|---|
| R4 negative same-team pairs (38 spread NO × team YES, 7 ML YES × spread NO) | 45 (22) | **0** | 1.03 | Mutually exclusive misses, as R4 says. Each pair carried about 2.3 pp of ticket win probability on average against an independence-priced ticket |
| R14 pace pairs (52 NBA, 1 NFL) | 53 (24) | 3 | 1.55 | 1.9x (Poisson p ≈ 0.2). In line with the 2.1–2.6x book-close ratio |

### 3.7 W7: R14 pace coupling by chronological half (book closes; joint miss ÷ independence)

| Sport | Both NO ceilings, H1 / H2 | Both YES floors, H1 / H2 |
|---|---|---|
| NBA | 2.47 / 2.55 (19 joint misses vs 7.5) | 2.25 / 2.13 |
| NCAAB | 3.12 / 3.78 (193 vs 56) | 2.14 / 2.56 |
| NFL | 1.94 / 2.88 (64 vs 27) | 1.11 / 1.66 |
| **MLB** | **1.23 / 1.46 (231 vs 173)** | 0.66 / 0.85 |
| NCAAF | 1.13 / 0 (small) | 1.22 / 0 |

The pace unit is stable in basketball and NFL ceilings. **New:** MLB both-team NO ceilings are mildly coupled (about 1.35x; Poisson z ≈ 4.4 on 231 vs 173), from a shared park, weather and umpire. CLA-750 reported φ 0.04 and called them independent; the joint-miss ratio is the measure that matters for a ticket.

## 4. Verified facts, hypotheses, not verified

- **Verified (computed here):** every table above. The CLA-750 event geometry was reproduced exactly (N recomputed from line, imp and σ: 0 mismatches). The CLA-750 S750-2 90%+ cell replicates after burn-in (−2.1 pp).
- **Hypotheses:**
  - The MLB floor-versus-ceiling split (NB for floors, empirical for ceilings) reflects a right tail heavier than an NB with a constant dispersion. A two-component or inning-level simulator might fit both; untested.
  - NFL floors since 2024 may sit above the long history because of rule or pace drift; untested.
- **Not verified:**
  - Dabble line or price behaviour (no Dabble prices were used).
  - Kalshi team-total mids for the NFL, NCAAF, NHL or MLB (still not tracked).
  - NHL arms (not re-run; CLA-750's Poisson result stands).
  - 2026 MLB (no extract on disk).

## 5. Rules `cla787.legrules.v3` (shadow; changes on top of `cla750.legrules.v2`)

| Id | Rule | Threshold | Evidence | Status |
|---|---|---|---|---|
| R1 | `p_leg = last pre-tip mid`; no learned offset | | W5: no family improves forward | Kept |
| R2 | `*PROT` YES only at an ask ≥ 0.96 | 0.96 | W6a: −4.7 pp NBA, −16 pp NFL below; 88/88 at 96+ | Kept |
| R4 | Veto same-team negative pairs at `(1−m₁)(1−m₂) ≥ 0.003` | 0.003 | W6c: 0/45 joint misses | Kept |
| R7 | Never step down a player ladder; switch players | | CLA-750 X1 | Kept |
| **R9″** (replaces R9′) | Map for **ranking and model numbers** of team-ladder legs: MLB floors = NB(mean imp, r by moments on prior games); MLB ceilings = own expanding E; NCAAB = Normal; NFL = own E (with R16 review); NCAAF and NBA = NFL map (provisional); NHL = as-of Poisson | | W1, W2 | Shadow |
| **R9-WFS** | The production ranker uses the **walk-forward selector**: per (sport, family), the candidate map with the lowest cumulative Brier on graded events, re-chosen nightly; R9″ until 15 graded dates exist | 15 dates | W4: +0.45 legs, +0.166 slip win (t 6.4 / 5.2) | Shadow, ranking only |
| R13′ | MLB team NO ceilings: REVIEW_MLB_CEIL if `p_normal − p_E ≥ 1.5 pp`; never price them with a Normal **or** an NB | 1.5 pp | W1, W2 | Shadow |
| R14′ | Same-game, both-team, same-side team totals form one exposure unit in the NBA, NCAAB and NFL. **MLB both-team NO ceilings** count as 1.35 correlated units (soft: allowed, at most one such pair per slip) | | W7, W6c | Shadow |
| R16 (new) | NFL team floors: REVIEW_NFL_FLOOR_CAL when `p_E < p_shift − 1 pp` (the own map lags recent seasons) | 1 pp | W1, W2 | REVIEW |
| S750-1 Kalshi flag | **Parked** (5 flags in 126 legs; the ask is above the models) | | W6b | Parked |
| L787-1 | NHL player points NO at 80–93c run +3.5 pp over the mid or ask in two overlapping samples. Research note only (live tickets bar player NO ceilings) | | W5, W6a | Note |

### 5.1 Pseudocode (prototype in `CLA-787_scripts/cla787_map_router.py`)

```
def p_map(sport, fam, side, line, imp, sigma, hist):
    if sport == "mlb" and fam == "tt_floor":  return nb_sf(line-1, r=hist.nb_r(), mu=imp)         # R9''
    if sport == "mlb" and fam == "tt_ceil":   return hist.emp_cdf(line + 0.5 - imp)                # own E
    if sport == "ncaab":                      return normal(line, imp, sigma, fam)
    if sport == "nhl":                        return poisson(line, lam_asof, fam)
    if sport in ("nba", "ncaaf"):             return nfl_map(line, imp, sigma, fam)                # provisional
    if sport == "nfl":                        return hist.emp(...)                                 # + R16 review
def rank_p(leg):  # R9-WFS: lowest cumulative Brier map per (sport, fam), else R9''
    arm = selector.best(leg.sport, leg.fam) if selector.dates(leg.sport, leg.fam) >= 15 else "R9pp"
    return arms[arm](leg)
p_leg = mid                                   # R1: the map ranks and audits, never prices
build_dabble16: sort by rank_p; <= 2 per game; R4 veto; R14' unit (NBA/NCAAB/NFL hard, MLB ceilings soft 1/slip); stop at exactly 16
```

### 5.2 Shadow-output schema `cla787.maprouter.v1` (one append-only row per candidate team-ladder leg)

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `"cla787.maprouter.v1"` |
| `ticker`, `side`, `sport`, `fam`, `game_key`, `team`, `line` | str/int | Core 6 only; NCAAB rows are logged but never ticketed |
| `mid`, `ask`, `width`, `quote_ts` | float/ISO | `p_leg = mid` |
| `imp`, `sigma`, `close_ts` | float/ISO | The close must be stamped before `T_dec` |
| `p_N`, `p_E`, `p_X`, `p_NB` | float/null | Every candidate arm, logged so the selector can be re-scored |
| `p_r9pp`, `wfs_arm`, `p_rank` | float/str/float | The R9″ value, the arm the selector chose, and the ranking p |
| `wfs_cum_brier` | dict | Per arm, as of the build |
| `pace_unit_id`, `pace_weight` | str/float | R14′ (1.0 hard, 1.35 for MLB ceilings) |
| `neg_partners` | list | R4 |
| `review_flags` | list | `REVIEW_MLB_CEIL`, `REVIEW_NFL_FLOOR_CAL`, `S750_4_*` |
| `outcome` | 0/1/null | Post-settlement join only |

## 6. Effects on the brief's priorities

- **Protected star floors:** R2 is reconfirmed on unique placed legs. Every `*PROT` YES under 96c costs about 5 pp of true hit probability in the NBA and about 16 pp in the NFL. On an 8-leg ticket, two such legs cost about 10 pp of ticket win probability relative to their asks.
- **Right-tail breakouts:** no new support. Team NO ceilings outside MLB are calibrated to N or E.
- **Independent extreme tail-total and spread boosters:** they are not independent in basketball and NFL ceilings (2–3.8x joint misses) or MLB ceilings (about 1.35x). Only NCAAF same-game team pairs look independent, on small samples.
- **Dabble 16:** the ranking model is the lever. A walk-forward selector lifts the slip win rate by 0.17 in absolute terms (1.67x) at a fixed rung on book-close legs, without changing any leg's price.
- **Combo multiplier efficiency:** no gain is available from S750-1 on Kalshi NBA team totals. The asks already exceed the models.
- **Pre-bet and post-mortem audit:** add `wfs_arm`, `p_rank`, `pace_unit_id` and the review flags to the immutable snapshot. On a miss, attribute `mlb_ceiling_skew` when a REVIEW_MLB_CEIL leg missed, and `pace_unit` when both legs of a unit missed.

## 7. Promotion criteria (all required, then Blaine's yes)

1. **R9″ and R9-WFS as the Dabble and booster ranker (paper).**
   - Re-run W4 on real graded Dabble legs (the `research/freebuff_runs/dabble_hedge_legs.csv` era, plus new slips) once each leg carries `p_rank`.
   - The selector must beat the current builder on legs hit per slip with paired t ≥ 3.0 over ≥ 60 slips, the same sign in both halves, and slips exactly 16 legs.
   - For MLB: needs the 2026 MLB extract (still not on disk) and a forward check from Opening Day 2027 that the NB floor stays within ±1 pp at 90%+ on ≥ 2,000 events.
2. **R14′ MLB extension.** At least 1,000 forward MLB both-ceiling pairs with a joint-miss ratio ≥ 1.2 (z ≥ 3).
3. **S750-1 on Kalshi (re-open).** Needs the tracker extension CLA-750 proposed (a production change for Blaine). Then ≥ 150 NBA team-total YES legs from ≥ 50 games with the flag firing on ≥ 30 legs, and flagged hit − mid ≥ 2 pp at t ≥ 3.0 after Holm.
4. **L787-1.** No promotion path while player NO ceilings are barred from live tickets. Keep it logged.
5. Every version goes in the multiple-testing ledger, single-contract paper tests come first, and one holdout stays untouched.

## 8. Multiple testing and limits

- **Looks in this pass: about 500.**
  - W1: 20 families × 6–7 arms × (gap, ΔBrier, 90%+) plus thirds ≈ 330.
  - W5: about 80.
  - W6: about 70.
  - W4: 8.
  - W7: 20.
- **Cumulative family (CLA-647 + 691 + 719 + 750 + 787): about 1,030.** Bonferroni needs |z| ≥ 4.27.
- **Survivors at that bar:**
  - MLB floor NB ΔBrier against N (z −7.8) and WFS (−7.6).
  - X against N on MLB floors (−9.4).
  - MLB ceiling N at 90%+ (−7.45, replication).
  - SHIFT failing on MLB ceilings at 90%+ (−5.0).
  - MLB floor N gap (10.4) and NFL floor N gap (4.6), both replications.
  - NFL margin floor (4.3).
  - The W4 WFS slip gains (t 6.4 legs, 5.2 wins).
  - MLB pace ceilings (≈ 4.4).
- **Not surviving:**
  - R9P slip win (t 4.0).
  - Every Kalshi-leg cell, including `*PROT` (z −3.3, which was a confirmatory test of an existing rule rather than a new claim).
  - NHL points NO.
  - Every NBA and NCAAF book-close cell.
- **Limits:**
  - The W4 slips use synthetic kσ rungs on book closes, not Dabble or Kalshi lines.
  - MLB covers 2024 to Aug 2025, and 2023 is training only.
  - The NBA and NCAAF forward windows are 20 and 7 dates after burn-in.
  - The placed-leg tables use the **ask** (the bid exists on only some legs), so ask-based gaps carry the half-width bias.
  - Placed legs are builder-selected.
  - Placed-ticket rows are the latest `leg_grades` row per combo ticker; cash-outs are irrelevant because only leg results are used.
  - The pace and negative pair counts on placed tickets are distinct leg pairs. The same pair on several tickets is counted once.

## 9. Verdicts

| Item | Verdict |
|---|---|
| R9′ as written | **REVISED to R9″** (MLB floors use NB; own E over-states them by 1.3 pp at 90%+) |
| Walk-forward map selector for 16-leg ranking | **PASS on book-close paper** (t 6.4 / 5.2). Advance to a shadow test on real Dabble legs |
| S750-2 MLB ceiling trap | **CONFIRMED forward** (z −7.45). The map fixes it; a shift does not |
| SHIFT (uniform learned offset) | **REJECT** |
| Forward offset on Kalshi mids (R1 challenge) | **REJECT** (R1 holds) |
| S750-1 as a Kalshi flag (NBA team totals) | **PARK** (the asks already exceed the models) |
| R2 `*PROT` YES ≥ 96c | **RECONFIRMED** on unique placed legs |
| R4 | **RECONFIRMED** on real tickets (0/45) |
| R14 pace unit | **STABLE**; extend softly to MLB ceilings (R14′) |
| NHL points NO under-priced (L787-1) | **NOTE only** (player NO ceilings barred live) |
| Promotions to live | **0** |

## 10. Files (`research/claude_architect/reports/CLA-787_scripts/`)

- `README.md`: inputs, programs and how to rerun them.
- `wf_arms.py` → `wf_events.jsonl` (153,612 events with every arm), `res_wf_cells.json`, `wf_arms.log` (W0–W3).
- `wf_dabble16.py` → `res_wf_dabble16.json`, `wf_dabble16.log` (W4).
- `wf_kalshi_legs.py` → `res_wf_kalshi_legs.json`, `wf_kalshi_legs.log` (W5).
- `wf_placed_legs.py` → `res_w6_placed.json`, `w6b_nba_teamtotal_legs.jsonl`, `wf_placed_legs.log` (W6).
- `wf_pace_halves.py` → `res_wf_pace_halves.json` (W7).
- `cla787_map_router.py`: the R9″, WFS and R14′ shadow prototype with a self-test.
- `inspect.py`, `inspect2.py`, `peek_tickets.py`: schema peeks. `inspect.py` shadows the standard-library module of the same name, so run the other scripts with `python3 -P`.
