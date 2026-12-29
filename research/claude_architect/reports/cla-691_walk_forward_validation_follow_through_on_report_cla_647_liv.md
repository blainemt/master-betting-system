# CLA-691: Walk-forward validation, follow-through on CLA-647 ("Live and Sharp-Market Integration: Not done"), pass 2

Research only. I placed no bets, sent no RFQs, opened no SQLite database, parquet file or `-wal`/`-shm` file, edited no production code, restarted no daemon and made no git commit or push. Every graded row is on a game dated before 2026-12-27, so the holdout stays sealed.

Run: December 28, 2026, from about 07:19 PT, as Claude Architect worker 2. `python3 -c` needed approval and did not get it, so every number below comes from the inline `jq` passes saved verbatim in `CLA-691_scripts/README.md`. The prototype `cla691_tail_shape_gate.py` was **not executed**.

## Executive summary

CLA-647 (pass 1) left four items open:
- (a) Does the Kalshi tail-total quote already price the level-scaled empirical shape behind its lead S647-1? CLA-647 tested only sportsbook closes.
- (b) NFL steam × tail, and steam × key number. CLA-647 lacked the join.
- (c) NHL with the level-scaled map.
- (d) Forward checks for S647-1 and S647-2.

This pass closes (a) and (b) with new data. It reports (c) and (d) as still blocked and explains why.

1. **Real Kalshi quotes, NCAAB tail totals (T3; 7,246 graded legs, 697 games, 19 dates, Dec 3–23).**
   - In the booster band (side mid at least 0.85, width at most 5c; 3,644 legs), the **Kalshi mid is calibrated**: NO Over hit 91.7% against a 90.8% mid (z +0.75), YES Over 90.1% against 90.9% (z −0.75).
   - None of the walk-forward tail arms beat the mid: the Normal, the empirical map and the level-scaled empirical map (EL). EL minus mid ΔBrier is +0.00016 on NO Over (z +0.88, worse) and −0.00026 on YES Over (z −1.02).
   - **S647-1 is inert in NCAAB.** The flag (Normal minus EL at least 2 pp) fires on **5 of 3,644** legs, because NCAAB closes span a narrow range and level scaling barely moves the probability.
   - Model-versus-mid disagreement is **not a veto in either direction**. Where the mid is at least 2 pp more confident than EL, NO Over legs hit 77/78 (mid 0.901, exact binomial p 0.003) and YES Over legs hit 163/189 (mid 0.885, −2.3 pp, z −0.8). Pooled across both sides, those legs run +0.9 pp against the mid. This confirms once more that **the mid is the leg probability**.
2. **NFL steam, tails and key numbers (T4/T5; 800 games from 2024 to 2026 joined to Odds API open/close paths, 16,000 walk-forward events, training on every NFL game from 1999).**
   - **The totals distribution is right-skewed.** YES Over floors at close − kσ hit **97.3% against the fixed-SD Normal's 95.2%** (+2.1 pp, z 5.3), with the same sign in all three seasons (+2.4, +1.7, +2.2). NO Over tails hit 94.2% against 95.2% (−1.0 pp, z −1.7).
   - The empirical map removes most of the YES gap (+0.85 pp left, ΔBrier E−N −0.00044, z −3.64). The level-scaled map adds nothing (EL−E z −0.56).
   - This is the only result here that **survives Bonferroni over this pass's 158 looks** (|z| ≥ 3.6). It is shadow lead **S691-1**.
   - **S647-1 replicates in sign on NFL, but weakly.** Flagged NO Over tails hit 1.65 pp below the Normal (z −1.34), with the same sign in 2024, 2025 and 2026. That is below every promotion bar.
   - **Steam does not shape the totals tail** (corr(steam, residual) 0.013). Spread steam does continue past the close (r 0.092, slope 0.26 points per point, z 2.6). But the effect is decaying: r 0.17 in 2024, 0.09 in 2025 and **−0.02 in 2026**. It sits in the early (open to 7 days) part of the move and is absent in the last 24 hours (r 0.037). **REJECT** it as a probability term; steam stays a freshness gate.
   - **Key numbers:** the 112 alt-spread events whose strike sits at ±2.5/3.5/6.5/7.5 hit 98.2% against N's 91.0%. All of them are floors on favourites of 7 points or more, so this is a **big-favourite effect**, not a key-number effect.
     - Favourites of 10 or more in 2024–26 had 1 of 74 games fail a 16.5-point cushion against 6.4 expected from 1999–2023 (p ≈ 0.01). Their mean cover residual was +3.2 points.
     - The walk-forward spread-size map trained on 1999+ predicts only 0.960 for those floors, against 0.997 realised. So this is a 3-season regime, not a stable shape.
     - It is logged as watch-only lead **S691-2**. The mirror check fits a regime: big-underdog floors hit 93.5% against 95.2%.
3. **Placed Kalshi tail-total legs outside NCAAB (Dec 2026, unique legs, ask only):** NHL NO 51/64 at 84.2c, NHL YES 47/53 at 84.4c, NBA NO 72/80 at 84.2c, NBA YES 86/107 at 82.4c, NFL 15/18. That is too few to test S647-1 against real NHL quotes. NHL stays **not done**.
4. **Promotions: 0.** Deliverables:
   - The shadow spec `cla691.tailshape.v1`, an extension of `cla647.steamtail.v1` (section 6).
   - The unexecuted prototype.
   - Two new shadow leads, S691-1 and S691-2.
   - An updated verdict table: S647-1 is KILLED for NCAAB and kept in SHADOW for MLB, NHL and NFL.
   - The ledger entry (158 looks).

   The December 27 research-only hold stays in force.

---

## 1. What pass 1 left open and what this pass adds

| Pass-1 "not done" item (CLA-647, section 6) | This pass | Status |
|---|---|---|
| "Whether Kalshi tail-total rungs already price the level-scaled shape is untested" | T3: 7,246 real Kalshi NCAAB total legs (F/H/L quotes from the forward tracker) scored against walk-forward N, E and EL arms | **Done.** The mid wins, and S647-1 is inert in NCAAB |
| NFL steam × tail and steam × key number (S554-1) | T4/T5: nflverse finals 1999–2026 joined to the CLA-594 Odds API open/close paths (800 of 823 games matched) | **Done.** The skew is real, the steam effect is not, and the "key number" cell is really a big-favourite effect |
| NHL steam-up tail with EL (S619-1) | Real NHL closes on disk are still the 139 CLA-113 games (40 testable). Placed NHL total legs number 117 unique | **Not done**: under-powered (section 7) |
| S647-2 (NCAAB halftime) forward weeks | Every week after Dec 26 is sealed holdout | **Not done**: needs the owner to open forward weeks |
| Live in-game beyond halftime | Unchanged since CLA-641/643: never place in play | No new test |

## 2. Data and design

**T3: real Kalshi NCAAB totals.** The source is `CLA-643_scripts/nc643.jsonl`: forward-tracker legs with the first (F), at least 60 minutes pre-tip (H) and last pre-game (L) side mids and widths, joined to the DraftKings open `to`, close `tc` and final `tot`.
- The rung is "total ≥ k", so `line = k − 0.5`.
- Outcomes were re-derived from `tot` and `k`, and **7,246 of 7,246 matched** the stored `y`.
- Training residuals: `CLA-113_scripts/games_ncaab.jsonl` (2,233 games, `r = ft − tc`), using only games dated strictly before each leg's date. Training n ran from 1,417 to about 2,100, and σ from 16.71 to 16.84.

Arms at strike distance `t = line − tc`:

| Arm | YES Over (total > line) | NO Over (total < line) |
|---|---|---|
| `pN` | `1 − Φ(t/σ)` | `Φ(t/σ)` |
| `pE` | `(n − #{r ≤ t} + 0.5)/(n + 1)` | `(#{r < t} + 0.5)/(n + 1)` |
| `pEL` | same as `pE`, on `r/√(tc/m̄)` at `t/√(tc_g/m̄)` | same |

- Counts use `bsearch` with a ±1e-6 offset, which makes them tie-safe. A first pass without the offset was off by up to about 0.3 pp on single legs and changed no table entry at three decimals.
- Anchor: the L mid (the last pre-game tight quote). Booster band: L mid ≥ 0.85 and L width ≤ 0.0501.
- SEs are game-clustered.

**T4: NFL.** `data/raw/nfl_games.csv` (nflverse) gives 7,506 games from 1999 to Dec 26, 2026, with the final score, `spread_line` (positive means the home side is favoured) and `total_line`. That file was reduced to `CLA-691_scripts/nflg.jsonl`, with every score identity checked (0 mismatches).
- It was joined to `CLA-594_scripts/nfl_lines_v2.jsonl` (Odds API snapshot paths: earliest line about 57 days out, close, and the full path) on home|away within ±1 day. **800 of 823** matched (285, 285 and 230 games in 2024, 2025 and 2026).
- Steam: total `s = tl_close − tl_open`. Home-spread steam is `hs = −(sp_close − sp_open)`, so positive means the line moved toward the home side.
- The two close sources agree closely: mean |nflverse − Odds API| is 0.20 points on spreads and 0.25 on totals. Swapping the close does not change any correlation below.
- Folds are (season, week). Each test week trains on **all games before the week's first game**, from 1999 on (about 6,700–7,500).
- Strikes:
  - Totals: NO Over at `floor(tc + kσ) + 0.5`; YES Over at `ceil(tc − kσ) − 0.5`.
  - Spreads: home floor at `ceil(sc − kσ_m) − 0.5`; away floor at `floor(sc + kσ_m) + 0.5`.
  - k ∈ {1.25, 1.5, 1.75, 2, 2.5}. σ ≈ 13.45 (totals) and 13.2 (margin).
- Steam buckets come from the RMS of steam in joined training games (`with` / `against` the leg at 0.75·RMS; buckets are scored only once at least 80 joined training games exist).
- SEs are date-clustered.

**T5: spread-size map.** Empirical CDF of the favourite-relative margin residual `favm`, conditioned on the |spread| bucket (0–3, 3–7, 7–10, 10+). It is walk-forward by date over the same 1999+ training data.

## 3. Results

### 3.1 T3: real Kalshi NCAAB total legs, booster band

"hit − mid" and the ΔBrier entries are the mean (z, game-clustered). ΔBrier < 0 means the arm beats the mid.

| Side | Band (L mid) | Legs | Games | Hit | Mid | pN | pE | pEL | hit − mid | ΔBrier EL − mid | ΔBrier N − mid | ΔBrier EL − N |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NO Over | 0.85–0.90 | 761 | 514 | 0.887 | 0.876 | 0.872 | 0.879 | 0.878 | +1.1 pp (0.71) | +0.00022 (0.67) | +0.00041 (1.01) | −0.00019 (−0.60) |
| NO Over | 0.90–0.95 | 773 | 494 | 0.931 | 0.919 | 0.915 | 0.917 | 0.919 | +1.3 pp (1.01) | +0.00013 (0.67) | 0.00000 (0.01) | +0.00012 (0.56) |
| NO Over | 0.95+ | 287 | 164 | 0.955 | 0.966 | 0.962 | 0.960 | 0.964 | −1.1 pp (−0.55) | +0.00011 (0.51) | −0.00004 (−0.14) | +0.00014 (0.58) |
| YES Over | 0.85–0.90 | 615 | 516 | 0.849 | 0.872 | 0.861 | 0.862 | 0.863 | −2.4 pp (−1.41) | −0.00057 (−1.10) | −0.00065 (−1.14) | +0.00008 (0.32) |
| YES Over | 0.90–0.95 | 970 | 625 | 0.918 | 0.920 | 0.908 | 0.916 | 0.917 | −0.3 pp (−0.25) | −0.00014 (−0.62) | −0.00017 (−0.41) | +0.00003 (0.10) |
| YES Over | 0.95+ | 238 | 170 | 0.971 | 0.961 | 0.953 | 0.959 | 0.956 | +1.0 pp (0.90) | 0.00000 (0.00) | −0.00001 (−0.02) | +0.00001 (0.03) |
| **NO Over** | **all** | **1,821** | 624 | **0.917** | **0.908** | 0.904 | 0.908 | 0.909 | +0.8 pp (0.75) | +0.00016 (0.88) | +0.00017 (0.63) | 0.00000 (−0.02) |
| **YES Over** | **all** | **1,823** | 655 | **0.901** | **0.909** | 0.898 | 0.903 | 0.904 | −0.8 pp (−0.75) | −0.00026 (−1.02) | −0.00031 (−0.83) | +0.00005 (0.20) |

Reading:
- The mid is calibrated within 1.1 pp in every 90%+ cell.
- The two sides lean opposite ways (NO slightly safer than the mid, YES slightly less safe). That is the December NCAAB under-lean already logged by CLA-682 ("the NCAAB gap is resolution"), not a shape effect.
- No arm built from the DraftKings close beats the Kalshi mid. EL equals N on NCAAB (z −0.02 and +0.20), which replicates CLA-554 and CLA-647 on real quotes.

### 3.2 T3: disagreement flags against the Kalshi mid (booster band)

| Flag | Side | Flagged legs | Games | Dates | Hits | Hit | Mid | pEL | hit − mid (z) | Exact binomial |
|---|---|---|---|---|---|---|---|---|---|---|
| **S647-1**: pN − pEL ≥ 2 pp | YES / NO | 4 / 1 | 4 / 1 | 2 / 1 | 4 / 1 | 1.00 / 1.00 | 0.862 / 0.910 | — | inert | — |
| mid − pEL ≥ 2 pp | YES | 189 | 136 | 18 | 163 | 0.862 | 0.885 | 0.855 | −2.3 pp (−0.77) | — |
| mid − pEL ≥ 2 pp | NO | 78 | 50 | 12 | 77 | 0.987 | 0.901 | 0.873 | +8.6 pp | P(≥ 77 \| 0.901) = 0.003 |
| pEL − mid ≥ 2 pp | YES | 27 | 23 | 8 | 25 | 0.926 | 0.892 | 0.916 | +3.4 pp (0.48) | — |
| pEL − mid ≥ 2 pp | NO | 82 | 52 | 16 | 75 | 0.915 | 0.887 | 0.913 | +2.8 pp (0.77) | — |
| mid − pN ≥ 2 pp | YES | 487 | 259 | 18 | 426 | 0.875 | 0.904 | 0.887 | −3.0 pp (−1.51) | — |
| mid − pN ≥ 2 pp | NO | 197 | 115 | 15 | 181 | 0.919 | 0.899 | 0.882 | +2.0 pp (0.70) | — |
| pN − mid ≥ 2 pp | YES | 18 | 15 | 7 | 18 | 1.000 | 0.890 | 0.914 | +11 pp | P(18/18 \| 0.89) = 0.12 |
| pN − mid ≥ 2 pp | NO | 45 | 31 | 15 | 40 | 0.889 | 0.890 | 0.911 | −0.1 pp (−0.01) | — |

For cells that hit nearly every leg, the game-clustered z is meaningless: the variance is close to zero, which gives z of 7 to 20. For those cells I quote the exact binomial instead.

Reading:
- When the model and the mid disagree, the sign of the next outcome depends on the side, not on the model:
  - NO Over legs that Kalshi prices safer than DraftKings implies hit **more**, not less.
  - YES Over legs that Kalshi prices safer hit a little less.
  - Pooled, the "mid more confident than EL" legs ran +0.9 pp against the mid.
- A disagreement **veto would have removed 77 winners to avoid 1 loser** on the NO side.
- This is the CLA-274/586/682 conclusion on a new slice: **keep `p_leg` = the tight Kalshi mid**. Use the tail model only to rank or audit.

### 3.3 T4: NFL tail shape, walk-forward (800 games, 2024–26)

| Market | Side | Events | Games | Hit | N | E | EL | hit − N (z) | hit − E (z) | ΔBrier E − N (z) | ΔBrier EL − E (z) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Total | NO Over (tail booster) | 4,000 | 800 | 0.942 | 0.952 | 0.939 | 0.938 | −1.04 pp (−1.73) | +0.34 pp (0.57) | −0.00009 (−0.52) | −0.00006 (−0.54) |
| Total | **YES Over (floor)** | 4,000 | 800 | **0.973** | 0.952 | 0.965 | 0.964 | **+2.09 pp (5.27)** | +0.85 pp (2.14) | **−0.00044 (−3.64)** | −0.00004 (−0.56) |
| Spread | home floor | 4,000 | 800 | 0.964 | 0.952 | 0.951 | — | +1.15 pp (2.43) | +1.23 pp (2.59) | +0.00002 (2.31) | — |
| Spread | away floor | 4,000 | 800 | 0.953 | 0.952 | 0.944 | — | +0.08 pp (0.14) | +0.86 pp (1.58) | +0.00008 (0.87) | — |

90%+ subset (N ≥ 0.90):
- YES Over floors: 3,200 events, hit 0.983 against N 0.966 (+1.70 pp, z 5.33). E is 0.978 (+0.59 pp, z 1.86). ΔBrier E−N −0.00031 (z −3.63).
- NO Over tails: hit 0.954 against N 0.966 (−1.24 pp, z −2.31). E is 0.953 (+0.10 pp).

By season, YES Over hit − N: +2.4 pp (2024), +1.7 pp (2025), +2.2 pp (2026).

**S647-1 on NFL totals.** The flag (pN − pEL ≥ 2 pp) fires on 1,071 NO Over events (342 games):

| NO Over events | n | Hit | N | EL | hit − N (z) | hit − EL (z) | By season, hit − N |
|---|---|---|---|---|---|---|---|
| Flagged | 1,071 | 0.921 | 0.937 | 0.911 | −1.65 pp (−1.34) | +0.94 pp (0.76) | −2.0 / −1.3 / −1.7 |
| Not flagged | 2,929 | 0.950 | 0.958 | 0.947 | −0.81 pp (−1.34) | +0.26 pp (0.43) | −0.2 / −1.6 / −0.6 |

The flag's sign is right and stable. EL slightly over-corrects. The flagged-minus-unflagged contrast is only −0.84 pp, and NFL Kalshi total ladders with outcomes are absent from disk, so S647-1 cannot be tested against real NFL quotes either.

### 3.4 T4: steam buckets (scored only with at least 80 joined training games)

Rows are hit − E in pp (z). Totals rows also show hit − EL.

| Market / side | Steam against leg | Flat | Steam with leg |
|---|---|---|---|
| Total NO Over | +0.60 (0.38); EL +1.60 (1.01) | −0.02 (−0.02); EL +0.24 | +0.44 (0.44); EL −0.06 |
| Total YES Over | +1.33 (2.42); EL +0.89 | +0.44 (0.61); EL +0.62 | +0.30 (0.26); EL +1.11 |
| Spread home floor | +0.91 (0.82) | +1.61 (2.91) | +2.18 (2.20) |
| Spread away floor | −1.70 (−1.00) | +1.23 (1.75) | +2.86 (2.52) |

Totals show no monotone steam pattern; "against" is in fact the better YES cell. Spreads show a with-minus-against contrast of about 2.9 pp pooled (z ≈ 2.2–2.9 by hand from the cell SEs). That is the continuation measured directly below.

**Steam versus residual (800 games).**

| Season | n | RMS spread steam | corr(hs, margin residual) | Slope (points per point) | Open to 7 days | 7 days to 24 h | Last 24 h |
|---|---|---|---|---|---|---|---|
| 2024 | 285 | 4.35 | **0.171** | 0.50 | 0.166 | 0.064 | 0.027 |
| 2025 | 285 | 4.44 | 0.090 | 0.25 | 0.077 | 0.034 | 0.063 |
| 2026 | 230 | 4.11 | **−0.024** | −0.07 | −0.057 | 0.055 | 0.002 |
| All | 800 | 4.32 | 0.092 (z 2.59) | 0.26 | 0.072 | 0.052 | 0.037 |

Totals: corr(s, r) = 0.013 against the nflverse close and 0.013 against the Odds API close.

So NFL spread steam carried some information past the close in 2024. It has faded to zero in 2026, the most recent and most relevant season, and it lives in the very early look-ahead move. Totals steam carries nothing. **REJECT** a steam term. The freshness gate from CLA-647 stays as the only use of steam.

### 3.5 T5: key number versus big favourite (alt-spread floors)

| Spread size | Leg side | Events | Games | Hit | N | E | ES (size-conditioned) | hit − ES (z) | ΔBrier ES − E (z) |
|---|---|---|---|---|---|---|---|---|---|
| < 3 | underdog / favourite | 925 / 925 | 185 | 0.962 / 0.950 | 0.952 | 0.948 | 0.952 / 0.941 | +1.05 / +0.93 pp | −0.00014 (−0.9) / +0.00018 (1.2) |
| 3–7 | underdog / favourite | 2,040 / 2,040 | 408 | 0.954 / 0.961 | 0.952 | 0.947 | 0.943 / 0.952 | +1.19 / +0.87 pp | +0.00009 (0.9) / −0.00018 (−1.9) |
| 7–10 | underdog / favourite | 665 / 665 | 133 | 0.952 / 0.964 | 0.952 | 0.948 | 0.934 / 0.956 | +1.83 / +0.75 pp | +0.00036 (0.7) / −0.00007 (−0.2) |
| **10+** | underdog | 370 | 74 | 0.935 | 0.952 | 0.945 | 0.947 | −1.23 pp (−0.64) | +0.00016 (0.9) |
| **10+** | **favourite** | 370 | 74 | **0.997** | 0.952 | 0.950 | 0.960 | +3.75 pp | −0.00111 |
| All | | 8,000 | 800 | 0.958 | 0.952 | 0.948 | 0.947 | +1.08 pp (3.46) | −0.00004 (−0.56) |

The "key-number" cell from T4 (112 events whose strike is at ±2.5/3.5/6.5/7.5, hit 0.982 against N 0.910) is **entirely** favourite floors on spreads of 7 or more. Controlling for that, big-favourite floors away from key numbers also beat N (+1.8 pp, z 2.2).

Era check, favourites of 10 or more (all 1999–2026 games, the favourite-relative residual):

| Era | Games | Mean cover residual | Failed a 16.5-pt cushion | Cover rate | Outright loss |
|---|---|---|---|---|---|
| 1999–2014 | 533 | +0.08 | 45 (8.4%) | 0.452 | 0.158 |
| 2015–23 | 317 | −0.10 | 29 (9.1%) | 0.467 | 0.151 |
| 2024 | 18 | +5.22 | 1 | 0.611 | 0.111 |
| 2025 | 35 | +3.16 | 0 | 0.600 | 0.057 |
| 2026 | 21 | +1.67 | 0 | 0.571 | 0.143 |

1 of 74 recent games failed the cushion against 8.7% historically: P(≤ 1 | 74, 0.087) = 0.0096 at the game level. The recent big-favourite cover streak is a **mean shift of +3 points**, not a key-number or tail-shape effect, and it is shrinking (+5.2, +3.2, +1.7). The size-conditioned walk-forward map, which already knows big-favourite history, claims 0.960. Logged as **S691-2, watch only**. No Kalshi alt-spread quotes with outcomes exist on disk to test it against the mid.

### 3.6 Context: placed Kalshi tail-total legs outside NCAAB

Unique (market, side) legs from `CLA-177_scripts/tl.jsonl`, Dec 2026, settled before Dec 27, at the first placement:

| Series | Side | Legs | Games | Hits | Hit | Mean ask | Ask ≥ 90c (hits) |
|---|---|---|---|---|---|---|---|
| NHL total | NO Over | 64 | 53 | 51 | 0.797 | 0.842 | 16 (15) |
| NHL total | YES Over | 53 | 41 | 47 | 0.887 | 0.844 | 10 (9) |
| NBA total | NO Over | 80 | 46 | 72 | 0.900 | 0.842 | 14 (14) |
| NBA total | YES Over | 107 | 63 | 86 | 0.804 | 0.824 | 22 (20) |
| NFL total | NO / YES | 6 / 12 | 2 / 9 | 6 / 9 | — | 0.842 / 0.748 | 1 / 2 |

The NHL NO Over shortfall (−4.5 pp on 64 legs, SE about 5 pp) is the same sign as S647-1, but it is selected by the production builder, ask-only and under-powered. It is not evidence.

## 4. What this means for each leg type

| Leg type | Rule after pass 2 (shadow only) | Evidence |
|---|---|---|
| **Protected star floors (`*PROT` YES player props)** | Unchanged from CLA-647: no steam or news probability term; freshness and news re-quote gates; `*PROT` YES only at 96c+ (CLA-276/296). Every Kalshi parlay keeps Protected Picks on. | Nothing here touches props. |
| **Right-tail breakouts / NO ceilings** | Unchanged. The tail-total skew result is about game totals, not player ceilings. Do not import it. | — |
| **Independent extreme tail-total boosters (NO Over)** | `p_leg` = tight Kalshi mid. **No** model-vs-mid veto: in NCAAB it would have removed 77 winners for 1 loser. Keep S647-1 as an *audit* flag only for MLB, NHL and NFL, where it has the right sign; drop it for NCAAB and NBA. | T3, T4 |
| **Team-total / game-total floors (YES Over at close − kσ)** | Never price an NFL total floor with the fixed-SD Normal; it understates by 2.1 pp (z 5.3). If a builder needs a model number, use the empirical map E. Shadow lead S691-1: flag a Kalshi NFL total-floor quote whose mid is at least 2 pp below E for review. Never raise `p_leg` above the mid on that flag. | T4 |
| **Extreme spread boosters** | No steam term and no key-number term. The big-favourite floor run (S691-2) is a fading 3-season mean shift; watch only. If a safer rung is at its exposure cap, switch to a different game rather than a tighter rung. | T4/T5 |
| **Dabble 16-leg accuracy** | A 2.1 pp error on each of 16 legs compounds: 0.952^16 = 0.455 against 0.973^16 = 0.645. A slip modeller that prices NFL totals floors with a Normal will badly under-rate safe slips and pick the wrong legs. For any slip-builder model use E, not the Normal. Slips stay exactly 16 legs. If a gate removes a leg, replace it with an independent leg from another game. | T4 |
| **Combo multiplier efficiency** | The tight mid is already calibrated on NCAAB tail totals in every 90%+ band (within 1.1 pp), so the only efficiency gain is from **freshness** (re-quote stale legs) and switching games, not from re-pricing. | T3 |
| **Pre-bet and post-mortem audit** | Log `cla691.tailshape.v1` next to `cla647.steamtail.v1` at the immutable pre-bet snapshot. In the post-mortem, attribute tail-total misses to `normal_overstates` only when the leg's sport is MLB, NHL or NFL. Report the model-vs-mid gap as information, never as a cause. | Section 6 |

## 5. Walk-forward verdict on the CLA-647 items

| CLA-647 item | Pass-1 verdict | Pass-2 evidence | Pass-2 verdict |
|---|---|---|---|
| Steam-conditioned tail probability | KILL | NFL totals: no steam pattern (corr 0.013). NFL spreads: continuation fading to −0.02 in 2026 | **KILL (all 6 sports tested)** |
| S647-1 level-scaled flag | SHADOW (MLB/NHL) | NCAAB real Kalshi quotes: fires on 5 of 3,644, mid wins. NFL closes: right sign, z −1.34 | **KILL for NCAAB/NBA; SHADOW for MLB, NHL and NFL, audit only** |
| Empirical tail map instead of fixed-SD Normal | Replicated (MLB) | NFL: E beats N on totals floors (ΔBrier z −3.64; hit − N +2.1 pp, z 5.3) | **SHADOW (S691-1)**: needs real Kalshi NFL total quotes |
| Disagreement gate (model vs mid) | not tested | T3: side-dependent, pooled +0.9 pp against the mid | **REJECT** as a veto |
| NFL key-number × steam (S554-1) | not done | The key-number cell is a big-favourite mean shift | **S554-1 unchanged; S691-2 watch only** |
| S647-2 NCAAB halftime | SHADOW | No unsealed weeks left | Unchanged |
| Freshness / news / in-play gates | SHADOW | Steam carries no tail information beyond the close, so the gate's only job is quote currency | Unchanged |

## 6. Implementable spec: `cla691.tailshape.v1`

### 6.1 Feature definitions (computed at `T_dec` from data stamped before it)

| Feature | Definition |
|---|---|
| `sport`, `market` | Core 6 only. `market` ∈ {`total_no_over`, `total_yes_over`, `spread_fav_floor`, `spread_dog_floor`} |
| `close` | The sharp-book close at `T_dec` (Pinnacle first, else consensus), with the book's own `last_update` (not the cache mtime; the CLA-635 defect) |
| `strike_dist t` | NO Over: `line − close`. YES Over: `close − line`. Spread floors: cushion in points from the close |
| `res_train` | `final − close` for the sport, games strictly before the slate date. NFL: all games from 1999 (nflverse). MLB/NHL: as in CLA-647. Require n ≥ 200 |
| `sigma` | `sqrt(mean(res_train²))` |
| `p_normal` | `Φ(t/σ)` |
| `p_emp` | `(#{res < t} + 0.5)/(n + 1)` for NO Over; `(n − #{res ≤ −t} + 0.5)/(n + 1)` for YES Over (tie-safe counts) |
| `p_emp_level` | The same count on `res/√(close_i/m̄)` at `t/√(close/m̄)` |
| `p_emp_size` (spreads) | `p_emp` on the favourite-relative residual within the |spread| bucket {<3, 3–7, 7–10, 10+} |
| `p_mid` | Kalshi side mid at `quote_ts`, valid only if width ≤ 5c and bid ≥ 0.30 |
| `gap_mid_emp` | `p_mid − p_emp_level` (audit only) |

### 6.2 Flags and decision (shadow; thresholds fixed now, before any forward look)

```
p_leg = p_mid                                    # never replaced by a model number
flag_s647_1  = sport in {mlb, nhl, nfl} and market == total_no_over and p_normal - p_emp_level >= 0.02
flag_s691_1  = sport == nfl and market == total_yes_over and p_emp - p_mid >= 0.02      # possible underpriced floor
flag_s691_2  = sport == nfl and market == spread_fav_floor and abs(spread) >= 10        # watch only
info_gap     = round(gap_mid_emp, 4)                                                   # logged, no action
decision_shadow = REQUOTE if any CLA-647 freshness/news/book-age gate fires
                  else REVIEW if flag_s647_1 or flag_s691_1
                  else PASS
# REVIEW never changes p_leg, never adds or removes a leg; it is read in the post-mortem only.
```

The prototype `CLA-691_scripts/cla691_tail_shape_gate.py` implements exactly this. It was not executed.

### 6.3 Shadow-output schema `cla691.tailshape.v1` (one append-only row per candidate leg)

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `"cla691.tailshape.v1"` |
| `ticker`, `sport`, `market`, `side`, `line` | str/str/str/str/float | Core 6 only |
| `close`, `close_src`, `book_update_ts` | float/str/ISO | Book's own stamp |
| `t`, `sigma`, `n_train`, `train_end_date` | float/float/int/date | `train_end_date` < slate date (leak audit) |
| `p_normal`, `p_emp`, `p_emp_level`, `p_emp_size` | float or null | |
| `p_mid`, `width`, `bid`, `quote_ts` | float/float/float/ISO | |
| `p_leg` | float | Always equal to `p_mid` |
| `flag_s647_1`, `flag_s691_1`, `flag_s691_2` | bool | |
| `gap_mid_emp` | float | Info only |
| `decision_shadow` | `PASS` / `REQUOTE` / `REVIEW` | Never enforced |
| `cla647_row_id` | str | Joins to the `cla647.steamtail.v1` row |
| `outcome` | 0/1/null | Post-settlement join only |

### 6.4 Promotion criteria (all required; Blaine's yes is still needed after these)

1. **S691-1 (NFL total floors).**
   - 150 or more forward **real Kalshi NFL total-floor quotes** (mid and width at the quote time) from at least 40 games after the sealed holdout.
   - The flagged legs must hit at least 2 pp above their mid, with a game-clustered t ≥ 3.0 that holds after Holm across the 230-look CLA-647 + CLA-691 family.
   - `p_emp` must have a lower Brier than the mid on the flagged legs.
   - With about 4 regular-season weeks and the playoffs left, this probably cannot be met this season. Plan the paper test for September 2027.
2. **S647-1 (MLB/NHL/NFL NO Over audit flag).** As in CLA-647: 300 forward flagged real quotes, at least 2 pp below the mid, t ≥ 3.0 after Holm. NCAAB and NBA rows do not count.
3. **S691-2.** No promotion path while it is a mean shift. Re-open only if 2027 shows big-favourite floors above the size-conditioned map with t ≥ 3.0 on real Kalshi alt-spread quotes.
4. The single-contract paper test comes first, one untouched holdout is kept, and every version is logged in the multiple-testing ledger.

## 7. Multiple testing, limits and what is still not done

- **Looks in this pass: 158.**
  - T3 cells: 8 × 4 = 32.
  - T3 flags: 10.
  - T4 sides: 14.
  - T4 steam: 30.
  - Key-number cells: 4.
  - 90%+ cells: 12.
  - S647-1 on the NFL: 9.
  - T5: 27.
  - Steam correlations: 20.
  - Bonferroni at 158 needs |z| ≥ 3.60. The cumulative CLA-647 + CLA-691 family is 230 looks (|z| ≥ 3.72).
- **Survivors at 158 looks:** NFL YES Over floor, hit − N (z 5.27, and 5.33 on the 90%+ subset). E against N on those floors reaches z −3.64 / −3.63: that passes the 158-look bar but not the 230-look one.
- **Excluded artifacts:** near-all-hit cells (z 7–20 from near-zero variance) are judged by exact binomial. None survives: p 0.003, 0.0096 and 0.12, against the per-look threshold of 0.0003.
- **No Kalshi legs in NFL.** T4/T5 score line-relative events on sportsbook closes. Only 18 placed NFL total legs exist, and the tracker logs no NFL team-market quotes (CLA-643). S691-1 therefore needs forward tracker logging of NFL total ladders first. That is a production logging change and needs Blaine's sign-off.
- **Discrete lattice.** NFL finals are integers and strikes are half-points. E absorbs the lattice; N does not. Part of "E beats N" is the lattice, which is fine for pricing.
- **NHL (not done).** There are 40 testable closes and 117 placed total legs. NHL history with exact finals exists (CLA-084) but has no closes on disk in a readable form. The zstd odds parquet was not opened.
- **MLB (not done).** Out of season, with no Kalshi MLB total quotes on disk.
- **NCAAB sample.** 19 dates in December only. The YES/NO lean opposite to the mid is the known December under-lean (CLA-682), and this report does not try to model it.
- **Open-line definition (NFL).** The "open" is the earliest Odds API snapshot, about 57 days out, so most steam is look-ahead movement. The 24-hour split (section 3.4) handles this.
- **Holdout.** No row on or after 2026-12-27 was read.

## 8. Files (`research/claude_architect/reports/CLA-691_scripts/`)

- `README.md`: every jq body as run, plus input provenance.
- `t3_ncaab_kalshi.jsonl` (7,246 legs with arms), `res_t3_cells.jsonl` and `res_t3_flags.jsonl`: T3.
- `nflg.jsonl` (7,506 NFL games, 1999 to Dec 26, 2026), `t4_nfl_events.jsonl` (16,000 events) and `res_t4_cells.jsonl`: T4.
- `res_t5_nfl_spreadsize.jsonl`: T5.
- `cla691_tail_shape_gate.py`: shadow prototype (not executed).

## 9. Verdicts

| Item | Verdict |
|---|---|
| S647-1 on real Kalshi NCAAB tail totals | **KILL** (inert: 5 of 3,644; the mid wins) |
| S647-1 on MLB / NHL / NFL | **SHADOW, audit only** (NFL right sign, z −1.34) |
| Model-vs-mid disagreement veto on tail totals | **REJECT** (would remove 77 winners for 1 loser on NCAAB NO Over) |
| Steam term in NFL totals or spreads | **REJECT** (totals r 0.013; spreads r −0.02 in 2026) |
| NFL total-floor skew (Normal understates YES Over by 2.1 pp) | **SHADOW (S691-1)**: needs real Kalshi NFL quotes, t ≥ 3.0 |
| NFL "key-number" alt-spread effect | **REJECT as key-number**; it is the big-favourite mean shift **S691-2, watch only** |
| Promotions to live | **0** |
