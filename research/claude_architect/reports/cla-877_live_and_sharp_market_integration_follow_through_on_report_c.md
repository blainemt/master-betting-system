# CLA-877 — Live and sharp-market integration: follow-through on CLA-805 (prototype for CLA-769, gate v2 failure modes), pass 3

Date: 2026-12-30, 1:43 AM to about 2:30 AM PT. Author: Claude Architect, Worker 6. Personas: Devon built the v2 stage, Maya audited CLA-805's open items and its Python port, Sora read the mechanism.

Research, spec and shadow prototype only:
- I opened no database (no `*.db`, `-wal`, `-shm`) and no parquet file.
- I made no network call and sent no order or RFQ.
- I edited no production file, restarted nothing and ran no git command.

**Holdout:** every graded outcome is from a game dated Dec 3–26, 2026 (the CLA-781 tracker universe and the CLA-769 placed-leg join). Everything dated Dec 27–30 is **quotes only**: pool snapshots and tracker quote rows, with no result joined. The Dec 27+ holdout stays sealed.

**Method:** `python3` needed approval in this runner, so every number comes from inline `jq`. The v2 shadow stage ran as `jq` on the latest pool build. The Python port of v2 (`CLA-877_scripts/cla877_live_steam_audit_v2.py`) is **unexecuted**. A background reviewer desk-checked the CLA-805 port by hand (25 defects, section 4).

Scripts, extracts and the ledger are in `reports/CLA-877_scripts/` (see `README.md`).

**0 promotions. S769-1 stays an audit field. One rule tightened (steam is measured in integer half-cents; the flag needs a true 2c). One fallback demoted (the standard-twin steam source). One compliance observation for Blaine (NCAAB legs in the prewarm pool since Dec 29, 9:40 PM PT).**

## Executive summary

CLA-805 left four things open: its universe test used one decision time (tip − 30 min) that did not match when tickets are built; its pool-snapshot and twin steam sources were shown on one build only; its `selection_alarm` and its Python port were never run; and its promotion gate P3 had no slates behind it. This pass closes each with new data.

1. **S769-1 fails at every decision time, not only at tip − 30 min.** I rebuilt the universe at five decision horizons (30, 90, 180, 360 and 720 min before tip), each with its own steam window and its own as-of model value. Core is NBA + NHL props; thresholds stay frozen at 2c / 5c.

   | Decision time | Core legs (true 2c) | Hit − mid (pp) | z | Core legs (CLA-805 rounding) | Hit − mid (pp) | z |
   |---|---:|---:|---:|---:|---:|---:|
   | tip − 30 min | 104 | −0.2 | −0.06 | 166 | 0.0 | 0.01 |
   | tip − 90 min | 52 | +6.0 | 1.19 | 99 | +3.7 | 1.05 |
   | tip − 3 h | 59 | −0.7 | −0.13 | 103 | +2.7 | 0.68 |
   | tip − 6 h | 66 | +5.3 | 0.99 | 108 | +4.7 | 1.19 |
   | tip − 12 h | 26 | +14.5 | 2.10 | 39 | +4.4 | 0.53 |

   No horizon shows a miss signal on core. NCAAB swings between −7.5 and +5.4 pp with no |z| above 1.7. The window mismatch CLA-805 listed as unverified is not hiding an effect.
2. **The flag is transient at every horizon.** Of core legs flagged S769-1 at tip − 90 min that got a later quote, 6 of 34 (18%) still carry the flag at tip − 30 min. From tip − 3 h it is 6 of 49 (12%), and from tip − 6 h it is 2 of 61 (3%). After a true 2c move against, the mid drifts +0.0 to +0.2c on average by tip − 30 min: there is no continuation to front-run.
3. **CLA-805's steam flag mixed real 2c moves with 1.5c moves.** Its rounding turned a −1.5c mid move into −2c. In the universe, 388 of 856 core "steam against" legs (45%) were 1.5c moves, and 62 of 166 S769-1 legs. On Dec 27–29 pool builds the loose rule flags 752 `*PROT` rows against 298 for a true 2c. v2 measures steam in integer half-cents from the books and flags only a move of 4 half-cents or more.
4. **`selection_alarm`, run for the first time on nine flags, finds no leg feature and no clean alarm.**
   - Unflagged legs agree: placed +0.7 pp vs mid (1,344 core legs), universe +0.3 pp (7,594).
   - The one split is steam against: placed legs run −8.6 pp (88 legs, z −1.74) and universe legs +2.2 pp (1,635 legs, z 2.03), a difference of −10.8 pp (z about −2.1).
   - That is below the alarm bar (placed z ≤ −2.0) and far below the promotion bar. It is a builder-selection lead, with a plain mechanism: after a price drop the production `rank_p` still averages in the unmoved model and the ask, so the fallen leg keeps its rank.
5. **On `*PROT` legs a steam-against flag is quote noise, and it is redundant with the 0.955 floor** (quotes only, Dec 27–30 slates, 25,863 pregame `*PROT` row-builds with a screen quote).
   - 165 unique `*PROT` legs were flagged at least once. **164 were already under 0.955** at that moment, so the existing SWAP applies.
   - Of 114 with a quote 60–180 min later, 85 had recovered, 11 had fallen further and 18 were flat. The average recovery was +1.72c after an average drop of −2.36c (73% retraced).
   - Rises do not revert the same way (−0.17c after a +2c move).
   - Anchor flips are a different event: of 1,357 row-builds whose screen mid was 0.955 or better, 108 (8.0%) were under 0.955 at the build, and **101 of those 108 moved by less than 2c**. A steam flag cannot protect the anchor. Only the submit-time floor check can.
6. **Gate P3 (steam data quality) now has three slates.**

   | Slate | Coverage, all legs | `*PROT` joint rows | Flag agreement, true 2c | Flag agreement, CLA-805 rounding | Twin confirms a pool flag |
   |---|---:|---:|---:|---:|---:|
   | Dec 27 | 88.8% | 6,812 | 99.1% | 97.3% | 55 of 86 |
   | Dec 28 | 91.9% | 3,608 | 98.9% | 96.4% | 16 of 30 |
   | Dec 29 | 88.1% | 7,041 | 97.8% | **93.0%** | 60 of 84 |

   - Coverage passes the 85% bar on all three slates from the pool source alone. The twin rescues 184 rows (0.6%).
   - The 95% agreement bar passes at a true 2c, but it is a base-rate statistic: flags are about 1% of rows, so "never flag" would also score 98%. On the flags themselves the twin confirms only **131 of 200 (65.5%)**, and its quote is 150–179 min old at the median.
   - **The twin is demoted** to NOT_EVALUATED unless its quote is fresh. P3 is rewritten on flag recall (section 8).
7. **Two staleness checks in the CLA-805 design cannot fire.**
   - `sharp_age_min` exceeded 20 min on **0 of 17,639** sharp-priced rows on Dec 27–29. It is one cache age per build (1.15–1.23 distinct values), and 54% of rows read exactly 0.0.
   - The pool `phase` never contradicts its own start time (0 pregame rows with a start before the build), so a phase check cannot find a late clock. The risk sits in the start source: 0.7% to 4.8% of pregame rows per build day carry an unverified source (a new `espn_schedule` source appeared Dec 29). v2 fails those closed.
8. **Ranking on the mid, replicated on 170 builds.** The production `rank_p` top-50 and the mid top-50 share 39.6–44.3 legs, and the `rank_p` set has a mean mid 0.2–0.4c lower on every build day. CLA-805 saw this on one build.
9. **One boost-direction cell is logged, not used (S877-1).** Core legs with a true 2c move against, measured at tip − 90 min, hit +7.2 pp above the mid (299 legs, 119 games, z 3.18). It is +2.9 pp in the first half of the month and +13.3 pp in the second, lives in 70–90c props (illegal families), and is −1.2 pp on the 33 legs at 90c or better. It is below the Bonferroni bar (3.52).
10. **Compliance observation.** The ten pool builds from Dec 29, 9:40 PM PT to 11:53 PM PT contain 1,343 NCAAB rows (135 of 242 legs in the latest build). The standing order bans NCAAB on live tickets, and the runbook says the prewarm pool excludes it by default. I did not look for the cause. The v2 mirror blocks all of them.
11. **Ledger:** 118 new outcome cells in 5 families (Bonferroni |z| 3.52); 386 cumulative in the CLA-667 → 877 lineage (|z| 3.83). **0 survivors, 0 promotions.**

## 1. Scope, lineage and what is new

- **Lineage:** CLA-667 (honest steam) → CLA-713 (gate v2) → CLA-735 (failure modes) → CLA-769 (S769-1, S769-R) → CLA-805 (prototype, universe test) → this pass.
- **Not repeated:** CLA-805's steam × model-gap grid, model-age check, top-K ranking test, Brier and walk-forward weight, and its Dec 28 worked example. CLA-868's horizon calibration of the plain mid. CLA-870's small-move reversion on tracker props. CLA-871's `*PROT` band and injury-gap work.

| # | New test | Data | Why it matters for winning legs |
|---|---|---|---|
| H1 | S769-1 at five decision horizons, strict vs loose rounding | 96,026 graded leg-horizon rows, Dec 3–26 | Closes the window mismatch: does the flag predict misses at the time tickets are built? |
| H2 | Flag persistence, later drift and re-quote value | Same | Decides veto vs re-quote |
| H3 | Robustness of the tip − 90 min steam-against cell | Same | Guards against a horizon-search artefact |
| A1 | `selection_alarm` executed on nine flags, placed vs universe | 2,054 placed legs, 24,575 universe legs | Separates builder selection from leg features |
| Q1 | Pool-snapshot steam: coverage, flag rate, forward path, anchor flips | 215 pool builds, 57,016 rows, quotes only | First measurement on `*PROT` and team markets, which the tracker cannot see |
| Q2 | Gate P3 on three slates: pool vs standard-twin steam | 17,461 joint row-builds, quotes only | Is the fallback source trustworthy? |
| Q3 | Staleness checks: sharp age, start source, rank overlap | Same pools | Which checks can actually fire |
| D1 | Desk-check of the unexecuted CLA-805 port | Code read | Stops a wrong port reaching the bet path |
| V2 | v2 shadow stage on the Dec 29 11:53 PM PT build | 242 legs, quotes only | Executed prototype |

**Sports:** the graded universe is NBA, NHL and NCAAB (NCAAB reported separately and banned on live tickets). Pools hold NBA, NHL, NFL, NCAAF and, since Dec 29 evening, NCAAB. MLB is out of season. There are no soccer, tennis or UFC rows.

## 2. Data and method

**Graded universe.** `CLA-781_scripts/rows781.jsonl` holds 220,855 tracker quote rows for games dated Dec 3–26. For each of the 32,100 settled legs and each horizon H:
- `q1` = last quote at or before tip − H min; `q0` = last quote at least 60 min before `q1` (the CLA-781 rule, so H = 30 reproduces CLA-805's rows).
- `mid` from integer cents; `steam_hc` = (ask + bid at `q1`) − (ask + bid at `q0`), in half-cents; model gap = as-of `model_p` at `q1` − mid.
- Filters as CLA-805: bid ≥ 0.30, width ≤ 8c, mid ≥ 0.70, steam and model present.
- Result: 96,026 leg-horizon rows (`x1_hrows.jsonl`). At H = 30 there are 13,182 core and 11,393 NCAAB legs, the same counts as CLA-805.

**Flags.** Strict = `steam_hc` ≤ −4 (a true 2c). Loose = `steam_hc` ≤ −3 (what CLA-805's rounding counted). Model above = gap ≥ +5c.

**Placed legs.** `CLA-769_scripts/p9_model_join.jsonl`: 2,094 placed pregame unique legs with steam and model; 2,054 at mid ≥ 0.70.

**Pools (quotes only).** All 215 `data/prewarm_pool/pool_2026*.json` builds (Dec 26, 7:19 PM PT to Dec 29, 11:53 PM PT). For each build the screen is the latest build 60–180 min older by `generated_pt`, and the forward quote is the earliest build 60–180 min later. Pool analysis keeps pregame rows with `start_source = odds_api_commence`, a valid book, and a ticker dated Dec 27 or later: 44,758 row-builds, 39,424 with a valid screen quote.

**Twins (quotes only).** 32,568 tracker quote rows for tickers dated Dec 27–29. The twin of `KX…PROT-…` is the same ticker with `PROT` removed from the series. Twin steam follows the executed CLA-805 definition: current `*PROT` mid − twin mid at or before the screen.

**Statistics.** Game-clustered z = Σ(y − mid) / sqrt(Σ over games of (Σ(y − mid))²). Date t = one-sample t over per-date sums. Halves: Dec 3–14 and Dec 15–26. Every S769-1 number is at frozen thresholds, so every date is out of sample for it. Pool rows repeat across builds, so pool counts are descriptive; leg-level counts use each leg's first flagged build.

## 3. Results

### 3.1 H1: S769-1 by decision horizon

Core is in the executive summary. NCAAB (banned on live tickets; shown for the mechanism):

| Decision time | Legs (true 2c) | Hit − mid (pp) | z | Legs (loose) | Hit − mid (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| tip − 30 min | 133 | −6.4 | −1.24 | 247 | −4.0 | −1.13 |
| tip − 90 min | 134 | −0.7 | −0.16 | 232 | −0.1 | −0.04 |
| tip − 3 h | 131 | +5.4 | 1.59 | 232 | +1.1 | 0.38 |
| tip − 6 h | 151 | −7.5 | −1.64 | 242 | −4.7 | −1.38 |
| tip − 12 h | 137 | −6.4 | −1.31 | 207 | −4.3 | −1.11 |

The two parent cells, core, true 2c for steam:

| Decision time | Steam against, any model: legs | Gap (pp) | z | Model ≥ mid + 5c, any steam: legs | Gap (pp) | z | Date t |
|---|---:|---:|---:|---:|---:|---:|---:|
| tip − 30 min | 468 | +2.0 | 1.13 | 1,323 | +2.7 | 2.11 | 2.80 |
| tip − 90 min | 299 | **+7.2** | **3.18** | 1,200 | +3.1 | 2.39 | 3.98 |
| tip − 3 h | 351 | +2.5 | 1.19 | 1,072 | +3.0 | 2.16 | 3.58 |
| tip − 6 h | 366 | −0.5 | −0.24 | 879 | +2.4 | 1.49 | 1.98 |
| tip − 12 h | 195 | +0.2 | 0.08 | 216 | +3.0 | 0.98 | 0.87 |

**Reading:**
- Neither ingredient of S769-1 points down on core at any horizon. Steam against is flat to positive; the model sitting above the mid is mildly positive (+2.4 to +3.1 pp).
- The model-above cell is the same lead CLA-805 logged (+3.0 pp, z 2.15). It repeats at four horizons on overlapping legs, so the horizons are not independent evidence. Its game-clustered z never passes 2.4, and CLA-805's walk-forward weight on the model was null. It stays logged. For NCAAB the same cell is −0.7 to −1.4 pp.

### 3.2 Half-cent rounding

| Set, tip − 30 min, core | Legs | Hit − mid (pp) | z |
|---|---:|---:|---:|
| Steam against, true 2c or more | 468 | +2.0 | 1.13 |
| Steam against, exactly 1.5c | 388 | +3.9 | 2.22 |
| S769-1, true 2c | 104 | −0.2 | −0.06 |
| S769-1, exactly 1.5c | 62 | +0.5 | 0.11 |

- CLA-805 reported 158 core S769-1 legs. The integer rule gives 166 loose and 104 strict. The 8-leg difference is float noise: the desk-check enumerated every book pair at 80–98c and found a −1.5c move rounds to −2 in 104 pairs and to −1 in 24.
- The verdict does not change. The flag count does: a 1.5c "move" is usually one side of the book ticking, which is why v2 does not act on it.

### 3.3 H2: persistence, drift and re-quote value

"Re-quoted" means the leg has a later valid quote by tip − 30 min. "Still on" means the same rule, evaluated at tip − 30 min, still fires.

| Flag at | Group | Flag | Legs | Re-quoted | Still on | Mean drift to tip − 30 (c) | Up / down |
|---|---|---|---:|---:|---:|---:|---:|
| tip − 90 min | core | steam against | 299 | 167 | 36 (22%) | +0.2 | 95 / 68 |
| tip − 90 min | core | S769-1 | 52 | 34 | 6 (18%) | +0.9 | 22 / 12 |
| tip − 3 h | core | steam against | 351 | 260 | 25 (10%) | +0.1 | 131 / 100 |
| tip − 3 h | core | S769-1 | 59 | 49 | 6 (12%) | +0.1 | 26 / 19 |
| tip − 6 h | core | steam against | 366 | 317 | 13 (4%) | 0.0 | 131 / 136 |
| tip − 6 h | core | S769-1 | 66 | 61 | 2 (3%) | +0.3 | 33 / 21 |
| tip − 90 min | NCAAB | steam against | 336 | 192 | 33 (17%) | +0.3 | 105 / 74 |
| tip − 3 h | NCAAB | S769-1 | 131 | 100 | 3 (3%) | +1.5 | 66 / 25 |
| tip − 6 h | NCAAB | S769-1 | 151 | 127 | 4 (3%) | +1.2 | 75 / 37 |

For comparison, 3.3% of core legs that were flat at tip − 90 min show steam against at tip − 30 min (194 of 5,815).

**Re-quote value** (Brier of the flag-time mid → Brier of the tip − 30 mid, re-quoted legs only):

| Flag at | Core steam against | Core S769-1 | Core flat legs |
|---|---|---|---|
| tip − 90 min | 0.0942 → 0.0933 | 0.1095 → 0.1055 | 0.1204 → 0.1203 |
| tip − 3 h | 0.1283 → 0.1254 | 0.1717 → 0.1646 | 0.1191 → 0.1192 |
| tip − 6 h | 0.1366 → 0.1362 | 0.1202 → 0.1177 | 0.1225 → 0.1227 |

- The fresh mid is better in 6 of 6 flagged core cells and 5 of 6 NCAAB cells, against about no change on flat legs.
- The gain is small (4 to 71 per 10,000 in Brier) and the cells are thin. It supports the CLA-805 choice of **REQUOTE, never veto**, and it says where a re-quote is worth a GET: on legs that moved.

### 3.4 H3: the tip − 90 min steam-against cell (lead S877-1, log only)

| Cut (core, true 2c against, tip − 90 min) | Legs | Games | Hit − mid (pp) | z |
|---|---:|---:|---:|---:|
| All | 299 | 119 | +7.2 | 3.18 |
| Dec 3–14 | 176 | 66 | +2.9 | 0.95 |
| Dec 15–26 | 123 | 53 | +13.3 | 4.05 |
| NBA NO ceilings | 177 | 67 | +7.6 | 2.51 |
| NBA YES floors | 73 | 53 | +7.4 | 1.67 |
| NHL NO ceilings | 49 | 34 | +5.4 | 1.24 |
| Move of 2–2.5c | 215 | 103 | +8.6 | 3.60 |
| Move of 3c or more | 84 | 53 | +3.7 | 0.85 |
| Mid 70–90c | 266 | 110 | +8.2 | 3.37 |
| Mid 90c or better | 33 | 26 | −1.2 | −0.24 |

- It is one of 60 horizon cells, it has no dose response (bigger moves do worse) and it is three times larger in the second half than the first.
- It beats the mid, so it could only ever be a boost, and the standing rule is that nothing raises a leg above its mid. It also sits in 70–90c props, which are not legal ticket legs.
- The re-quoted subset still runs +9.8 pp against the tip − 30 mid, so it is not explained by the price recovering.
- **Logged as S877-1 with forward criteria (section 8). No action.**

### 3.5 A1: `selection_alarm` executed

Schema `cla805.selection_alarm.v1`; file `t2_selection_alarm.jsonl`. Placed legs are measured at placement and universe legs at tip − 30 min, both with the loose steam rule so they match CLA-769.

| Group | Flag | Placed legs | Placed gap (pp) | Placed z | Universe legs | Universe gap (pp) | Universe z | Difference (pp) | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| core | none (flat, model near) | 1,344 | +0.7 | 0.79 | 7,594 | +0.3 | 0.61 | +0.4 | baseline |
| core | steam against | 63 | −7.4 | −1.38 | 856 | +2.9 | 2.10 | −10.3 | NULL |
| core | steam with | 128 | −1.1 | −0.36 | 1,190 | +0.9 | 0.70 | −2.0 | NULL |
| core | model ≥ mid + 5c | 193 | −1.8 | −0.65 | 1,323 | +2.7 | 2.11 | −4.5 | NULL |
| core | model ≤ mid − 5c | 39 | +1.1 | 0.26 | 3,008 | −0.4 | −0.56 | +1.5 | NULL |
| core | S769-1 | 13 | −33.2 | −2.08 | 166 | 0.0 | 0.01 | −33.2 | THIN |
| core | S769-2 (against, model near) | 49 | −0.8 | −0.15 | 519 | +3.8 | 2.33 | −4.6 | NULL |
| NCAAB | model ≥ mid + 5c | 95 | −7.8 | −1.42 | 2,104 | −0.7 | −0.54 | −7.1 | NULL |
| all | S769-1 | 26 | −30.3 | −2.36 | 413 | −2.4 | −0.96 | −27.9 | THIN (26 < 30) |
| all | steam against | 88 | −8.6 | −1.74 | 1,635 | +2.2 | 2.03 | −10.8 | NULL |

The other eight group × flag rows are THIN (under 30 placed legs) and are in the file.

**Reading:**
- No universe cell fails, so there is no leg-level veto candidate. This is the P1(a) test of CLA-805 applied to all nine flags.
- The alarm as specified does not fire on the case it was written for. With the 0.70 mid floor the placed S769-1 cell has 26 legs, under the 30-leg minimum. Without the floor (CLA-805's 30 legs) it fires.
- The broader steam-against cell is the more useful one: 88 placed legs, −8.6 pp, against +2.2 pp in the universe. Difference −10.8 pp, z about −2.1 (independent standard errors 4.9 and 1.1 pp).
- Placed steam-against legs by family, all thin: `*PROT` YES floors 8 legs (5 hit; mid 84.5), total YES floors 13 (8 hit; 82.9), player NO ceilings 43 (79.1% vs 85.0), alternate spread NO 9 (7 hit; 87.1).
- **Mechanism (Sora).** The production `rank_p` is 0.5 × `best_p` + 0.5 × ask. The model is frozen intraday (CLA-662), so after a price drop `best_p` now sits above the mid and holds the rank up. The universe does not rank, so it shows no effect. Ranking on the mid removes the mechanism without any veto.
- **Change to the alarm (v2):** add a WATCH tier (placed n ≥ 60, difference ≤ −10 pp, difference z ≤ −2.0) and report a pooled row beside the group rows. Steam against is in WATCH today.

### 3.6 Q1: pool-snapshot steam on `*PROT` and team markets (quotes only)

**Coverage and flag rates** (pregame, verified start, valid book; row-builds):

| Slate | Type | Row-builds | Unique legs | With screen steam | Against, true 2c | Against, 1.5c | With, 2c or more |
|---|---|---:|---:|---:|---:|---:|---:|
| Dec 27 | `*PROT` YES | 11,501 | 576 | 10,261 | 126 | 170 | 284 |
| Dec 27 | team | 3,798 | 188 | 3,321 | 7 | 20 | 16 |
| Dec 28 | `*PROT` YES | 6,075 | 188 | 5,727 | 60 | 106 | 128 |
| Dec 28 | team | 3,303 | 96 | 2,890 | 9 | 6 | 20 |
| Dec 29 | `*PROT` YES | 10,964 | 348 | 9,655 | 110 | 177 | 179 |
| Dec 29 | team | 5,960 | 174 | 5,252 | 13 | 15 | 29 |
| Dec 30 (partial) | both | 3,157 | 265 | 2,318 | 8 | 17 | 15 |

- Overall coverage is 39,424 of 44,758 row-builds (88.1%). The Dec 30 slate is at 73% so far, because new markets have no older snapshot yet.
- A true 2c move against appears on 1.15% of `*PROT` row-builds and 0.26% of team-market row-builds. Team markets barely move inside a 60–180 min window.

**What a `*PROT` steam-against flag is** (298 flagged row-builds):

| Property | Row-builds |
|---|---:|
| Both bid and ask fell | 248 (83%) |
| Bid only | 42 (14%) |
| Ask only | 6 |
| Spread widened | 190 (64%) |
| Screen mid was 0.955 or better | 9 (3%) |

**Forward path after the first flag per leg:**

| Type | Unique legs flagged | Already under 0.955 | With a quote 60–180 min later | Up | Down | Flat | Mean forward move (c) | Mean flagged move (c) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `*PROT` YES, against | 165 | 164 | 114 | 85 | 11 | 18 | +1.72 | −2.36 |
| Team, against | 11 | n/a | 8 | 2 | 1 | 5 | +0.19 | −2.05 |
| `*PROT` YES, with | 263 | n/a | 175 | 52 | 62 | 61 | −0.17 | n/a |
| Team, with | 33 | n/a | 27 | 4 | 7 | 16 | −0.22 | n/a |

**Reading:**
- A `*PROT` dip is mostly a maker pulling or lowering a bid that comes back within three hours. Picking the first flagged build selects a low point, so some of the recovery is regression of a noisy quote; that is the point. The dip carries little information and the rise does not revert.
- 164 of 165 flagged legs were under 0.955, where SWAP to a different player already applies. **For `*PROT` anchors the steam flag adds nothing to the floor.**
- **Anchor flips happen below the steam threshold.** Of 1,357 row-builds (58 legs) with a screen mid of 0.955 or better, 108 (8.0%) were under 0.955 at the build; 7 had moved 2c or more and 101 less than 2c. In the other direction 125 row-builds crossed up. This agrees with CLA-778 (5 of 10 anchors flip in 2 h) and CLA-801 (75% width flicker).
- **Rule:** check the 0.955 floor on the submit-time book, never on the pool row. If an anchor has dropped under it, switch to a different player at a rung that is still at or above the floor. Never take a tighter rung on the same player.

### 3.7 Q2: gate P3 on three slates

The slate table is in the executive summary. Detail, pooled over Dec 27–29:

| Measure | Value |
|---|---:|
| `*PROT` row-builds with any twin quote | 19,952 of 28,540 (69.9%) |
| Jointly measured row-builds | 17,461 |
| Twin vs `*PROT` mid at the screen: mean absolute gap | 0.42–0.56c |
| Within 1c | 16,361 (93.7%) |
| Flag agreement, true 2c | 17,199 (98.5%) |
| Flag agreement, loose rounding | 16,656 (95.4%) |
| Pool flags / twin flags / both | 200 / 324 / 131 |
| Twin confirms a pool flag | 65.5% |
| Pool confirms a twin flag | 40.4% |
| Same, twin quote under 4 h old at the build | 119 of 171 (69.6%) |
| Median twin quote age at the build | 150–179 min |
| Rows where only the twin gives steam | 184 (0.6%) |

**Reading:**
- The twin and the `*PROT` book agree on price level (CLA-303, CLA-808) but not on short moves. The tracker quotes each standard prop every 91–137 min (CLA-668), so the twin's "screen" quote is often hours old and the difference picks up moves outside the window.
- The desk-check found a second problem (defect D4): when no tracker row lands between screen and build, the port returns a false flat 0. On Dec 28 that was 376 of 983 tracker legs.
- **Decision:** the pool snapshot is the steam source. The twin is used only when its screen quote is at most 60 min older than the screen and its current quote at most 30 min old; otherwise the leg is NOT_EVALUATED and gets a shadow WARN. With those limits the twin will rarely qualify, which is the honest state of the data.

### 3.8 Q3: staleness checks, start source, ranking

**Sharp age (Odds API cache).**

| Build day | Sharp-priced rows | Age exactly 0.0 | Age over 20 min | Max age (min) | Distinct ages per build |
|---|---:|---:|---:|---:|---:|
| Dec 26 | 2,567 | 953 | 185 | 261.4 | 1.77 |
| Dec 27 | 5,719 | 3,025 | 0 | 18.9 | 1.15 |
| Dec 28 | 5,553 | 2,881 | 0 | 19.8 | 1.23 |
| Dec 29 | 6,367 | 3,626 | 0 | 20.0 | 1.19 |

- The field is the cache file's age (CLA-635, CLA-801), refreshed at 20 min by construction. `SHARP_STALE` at "over 20 min" is inert.
- The Odds API `last_update` is the poll stamp, not the book's change time (CLA-182 lineage), so it cannot replace it.
- **v2 definition:** keep the last two polls per event and market. `sharp_move_c` = change in the de-vigged sharp price between them; `sharp_poll_age_min` = now − latest poll. A sharp-priced leg is fresh only if the latest poll is at most 10 min old. A null age on a sharp-priced leg is `SHARP_AGE_UNKNOWN` (shadow WARN), never "fresh".

**Start source and phase.**

| Build day | Pregame rows | Verified start (`odds_api_commence`) | Unverified | Unverified share |
|---|---:|---:|---:|---:|
| Dec 26 | 3,798 | 3,248 | 550 | 14.5% |
| Dec 27 | 18,144 | 18,020 | 124 | 0.7% |
| Dec 28 | 12,991 | 12,605 | 386 | 3.0% |
| Dec 29 | 17,356 | 16,517 | 839 | 4.8% |

- No pregame row has a start earlier than its build, under any source. A phase label cannot expose a clock that is itself late (CLA-804 measured the occurrence source at about +170 min).
- Dec 29 adds a third source, `espn_schedule` (283 rows). I have not audited it.
- **v2:** any leg whose start is not `odds_api_commence` is BLOCK with `START_UNVERIFIED`. In-play is recomputed at evaluation and again at submit as now ≥ start − 10 min.

**Ranking.**

| Build day | Builds | Top-50 overlap, `rank_p` vs mid | Mean mid, `rank_p` top-50 (c) | Mean mid, mid top-50 (c) |
|---|---:|---:|---:|---:|
| Dec 26 | 18 | 44.3 | 96.3 | 96.5 |
| Dec 27 | 40 | 40.8 | 96.0 | 96.4 |
| Dec 28 | 58 | 42.2 | 95.0 | 95.4 |
| Dec 29 | 54 | 39.6 | 96.2 | 96.5 |

About 6 to 10 of the top 50 differ, and the `rank_p` set gives up 0.2–0.4c of mid per leg, about 0.1–0.2 expected hits per 50 legs. This is quotes only; the graded test is CLA-805's (mid no worse than the blend).

### 3.9 V2: the latest build under the v2 stage (quotes only)

Build Dec 29, 11:53:32 PM PT; screen 10:51:22 PM PT (62 min older); 242 legs; file `d29_shadow_rows_v2.jsonl`.

| Field | Count |
|---|---:|
| BLOCK (live rules) | 141 |
| … NCAAB | 135 |
| … start unverified | 28 (some also NCAAB) |
| … not pregame | 3 |
| SWAP (`*PROT` YES under 0.955) | 57 |
| PASS | 44 (23 team total, 20 spread, 1 moneyline) |
| Steam measured from the pool snapshot | 202 |
| Steam not evaluated | 40 |
| True 2c against | 1 (an NCAAB moneyline, already blocked) |
| 1.5c against (audit only) | 3 |
| Shadow WARN among PASS (steam not evaluated) | 6 |

- No `*PROT` YES leg passes: none is at 0.955 or better at this hour. That matches CLA-673 (overnight pools are too early for anchors).
- PASS means "no live-steam objection", as in CLA-805. The BP-88 tail floor, the game-line floor and exposure caps are the placer's.

## 4. D1: desk-check of the unexecuted CLA-805 port

Full table: `CLA-877_scripts/DEFECTS_CLA805_PORT.md`. **25 defects: 2 crash, 6 wrong result, 10 spec gap, 7 cosmetic.** All 12 of its tests trace to a pass by hand; the gaps are in what they do not cover.

| # | Severity | Defect | Fix in v2 |
|---|---|---|---|
| D1 | crash | `selection_alarm` reads a game field that shadow rows do not carry; it would raise on real rows | Row carries `game`; alarm derives it from the ticker if absent |
| D3 | wrong result | Half-cent moves round to −2c (104 of 128 book pairs) or −1c (24) by float noise | Integer half-cents from the books; flag at ≤ −4 |
| D4 | wrong result | Twin steam has no freshness test; a same-row pair returns a false flat 0 | Twin freshness limits (section 3.7), else NOT_EVALUATED |
| D5 | wrong result | Port computes twin − twin; the executed jq computed `*PROT` mid − twin | One definition, stated; a fixture where they differ |
| D7 | wrong result | Model gap tested on a rounded cent, so 4.5c counts as 5c | Test the raw value |
| D8 | wrong result | Alarm does not de-duplicate leg copies | Unique legs, first copy by time |
| D9 | spec gap | Phase trusted whatever the start source | `START_UNVERIFIED` block; recompute in-play |
| D10 | spec gap | Null sharp age treated as fresh | `SHARP_AGE_UNKNOWN` |
| D11 | spec gap | An unmeasured leg looks like a measured flat one | Shadow WARN |
| D13 | spec gap | Dabble order takes a REQUOTE leg at its old mid | Re-quote first, then order |
| D14 | spec gap | Alarm says "no alarm" when both cells fail, which is the veto-candidate case | Three-way reading plus WATCH |

Checked and correct: no action is ever raised above the live-rules mirror; there is no Protas trap (the series prefix is tested); the screen is chosen by `generated_pt`; Dabble returns exactly 16 legs or nothing and excludes NCAAB.

## 5. How this combines with sharp steam, injury news and in-game state

One timeline per ticket. "Gate" can remove or delay a leg. Nothing boosts: `p_use` is never above the fresh tight mid.

| When | Input | Check | Staleness rule | Action |
|---|---|---|---|---|
| Over 12 h before start | Any | None | n/a | DEFER (CLA-679). Anchors are not yet at 0.955 |
| Pool build | Pool snapshot | Screen = latest build 60–180 min older, by `generated_pt` | No screen, or leg absent from it → NOT_EVALUATED | Shadow WARN |
| Pool build | Kalshi steam, `steam_hc` | ≤ −4 half-cents | Both books valid (bid ≥ 30c, width 1–8c) | REQUOTE at submit; the fresh mid is the price. Never a veto. 1.5c is audit only |
| Pool build | Odds API 5-minute feed, same market only | `sharp_move_c` against the leg of 2c or more between the last two polls | Latest poll ≤ 10 min old; otherwise `SHARP_AGE_UNKNOWN` | REQUOTE. Sharp steam passes through to the Kalshi mid one for one (CLA-113, CLA-643) and is own-market only (CLA-686), so it is a reason to refresh, not to re-price |
| Pool build | Injury news | Player listed Out or Doubtful; or the injury fetch is older than 30 min at submit | ESPN detection lags a median 128 min (CLA-708); the 6 h rule passed 2 Out players on Dec 29 (CLA-871) | HOLD the leg until a fresh fetch. A teammate being out is not a boost (CLA-708) |
| Submit | `*PROT` YES floor | Submit-time mid ≥ 0.955 | Book read at submit, not the pool row | Below the floor: SWAP to a different player, never a tighter rung on the same player |
| Submit | Start clock | Start source is `odds_api_commence` and now < start − 10 min | Any other source fails closed | BLOCK (`START_UNVERIFIED` or in-play) |
| In game | Score and clock | None used for placement | The first quarter of a game runs −8.4 pp against the ask (CLA-868); tight in-game mids are calibrated but books are rarely tight (CLA-700) | BLOCK all live-phase legs. Live cash-out stays locked off |
| After settlement | Shadow rows | Fill `y`; run `selection_alarm` v2 pooled and by group | Sealed until Blaine opens the holdout | Report only |

## 6. Prototype v2

### 6.1 Feature definitions (frozen)

| Feature | Definition |
|---|---|
| `bid_c`, `ask_c` | floor(100 × price + 0.5), integers |
| Valid book | `bid_c` ≥ 30, 1 ≤ `ask_c` − `bid_c` ≤ 8, `ask_c` ≤ 99 |
| `mid_hc` | `bid_c` + `ask_c` (half-cents); `p_use` = `mid_hc` / 200 |
| `steam_hc` | `mid_hc`(now) − `mid_hc`(screen), both books valid, else null |
| `STEAM_AGAINST_2C` | `steam_hc` ≤ −4 |
| `STEAM_HALF_CENT_AUDIT` | `steam_hc` = −3; no action |
| Screen | Latest pool build with 60 ≤ lag ≤ 180 min by `generated_pt` |
| Twin fallback | Only if twin screen quote ≤ 60 min before the screen and twin current quote ≤ 30 min old |
| `PROT_UNDER_955` | Series ends in `PROT`, YES side, `mid_hc` < 191 |
| `START_UNVERIFIED` | `start_source` ≠ `odds_api_commence` |
| `protected` | Series prefix before the first dash ends in `PROT` (not a substring of the ticker: the Protas trap) |
| Model gap (audit) | `best_p` − `p_use` ≥ 0.05 on the raw value |

### 6.2 Decision order

1. NCAAB, a non-core sport, an unprotected YES prop or a player NO → **BLOCK**.
2. Not pregame, or start unverified → **BLOCK** (fail closed).
3. Invalid book → **REQUOTE**.
4. `PROT_UNDER_955` → **SWAP** to a different player.
5. Shadow: `STEAM_AGAINST_2C` → **REQUOTE**. Steam not evaluated, or sharp age unknown on a sharp-priced leg → **WARN**.
6. Audit only: S769-1, S769-2, the 1.5c flag, the model-gap flag.

The shadow layer can only turn a PASS into REQUOTE or WARN.

### 6.3 Core logic (Python, unexecuted; the same logic ran as jq, `stage_v2_shadow.jq`)

```python
def cents(x):                      # 0.945 -> 95, integer cents, half up
    return int(x * 100 + 0.5)

def book(bid, ask):                # -> (bid_c, ask_c) or None
    if bid is None or ask is None:
        return None
    b, a = cents(bid), cents(ask)
    return (b, a) if (b >= 30 and 1 <= a - b <= 8 and a <= 99) else None

def steam_hc(now, screen):         # half-cents; None if either book is invalid
    if now is None or screen is None:
        return None
    return (now[0] + now[1]) - (screen[0] + screen[1])

def evaluate(leg, screen_leg):
    series = leg["ticker"].partition("-")[0]
    prot = series.endswith("PROT")
    side = leg.get("side") or "yes"
    now = book(leg.get("side_bid"), leg.get("side_ask"))
    scr = book(screen_leg.get("side_bid"), screen_leg.get("side_ask")) if screen_leg else None
    h = steam_hc(now, scr)
    if leg.get("sport") == "NCAAB" or (leg.get("kind") == "prot_prop" and (not prot or side != "yes")):
        act = "BLOCK"
    elif leg.get("phase") != "pregame" or leg.get("start_source") != "odds_api_commence":
        act = "BLOCK"
    elif now is None:
        act = "REQUOTE"
    elif prot and now[0] + now[1] < 191:
        act = "SWAP"                # different player, never a tighter rung
    else:
        act = "PASS"
    shadow = act
    if act == "PASS":
        shadow = "REQUOTE" if (h is not None and h <= -4) else ("WARN" if h is None else "PASS")
    return {"action_live_rules": act, "action_shadow": shadow, "steam_hc": h,
            "p_use": None if now is None else (now[0] + now[1]) / 200.0}
```

Ticket and slip rules stay as in CLA-805: Protected Picks on; every YES prop a `*PROT` market; stakes in dollars as Blaine requests; a Dabble slip is the top 16 PASS legs by re-quoted `p_use`, one per player or team, **exactly 16 or no slip**, and NHL slates wait for the 2:30 PM PT goalie and injury report.

### 6.4 Shadow-output schema (`cla877.live_steam_audit.v2`)

A real row from the Dec 29 11:53 PM PT build, `y` null:

```json
{"schema":"cla877.live_steam_audit.v2","leg":"KXNCAAMBGAME-26DEC30LASDAY-DAY:yes",
 "game":"26DEC30LASDAY","sport":"NCAAB","kind":"moneyline","protected":false,
 "phase":"pregame","start_source":"odds_api_commence","bid_c":82,"ask_c":83,"mid_hc":165,
 "steam_hc":-4,"steam_source":"POOL_SNAPSHOT","screen_gen":"2026-12-29T22:51:22-08:00",
 "screen_lag_min":62,"pool_gen":"2026-12-29T23:53:32-08:00","sharp_age_min":0.0,
 "prob_source":"model+sharp","rank_p_current":0.8376,"p_use":0.825,
 "flags":["NCAAB","STEAM_AGAINST_2C"],"action_live_rules":"BLOCK","action_shadow":"BLOCK",
 "promotion_status":"SHADOW_ONLY","y":null}
```

The row shows the ranking problem again: the price fell 2c in an hour to a 0.825 mid, and `rank_p_current` is 0.8376.

**Daily coverage row** (`cla877.coverage.v1`): `slate`, `n_legs`, `n_steam_pool`, `n_steam_twin`, `n_not_evaluated`, `n_against_2c`, `n_against_half_cent`, `n_prot_anchor_rows`, `n_anchor_flip_down`, `n_start_unverified`, `n_ncaab`, `rank_overlap_top50`, `twin_flag_recall`.

**Alarm row** (`cla877.selection_alarm.v2`): the v1 fields on unique legs, plus `diff_z`, a pooled row, and `verdict` in {`LEG_FEATURE_CANDIDATE`, `BUILDER_SELECTION`, `WATCH`, `THIN`, `NONE`}.

## 7. Impact by priority

| Priority | What this pass changes |
|---|---|
| Protected star floors (`*PROT` YES) | A steam-against flag adds nothing to the 0.955 floor (164 of 165 flagged legs were already under it) and 75% of dips recover. Anchors fall out through sub-2c moves (101 of 108 flips), so the floor must be read on the submit-time book. On a flip, switch player; never tighten the rung |
| Right-tail breakouts | Nothing new is legal. Player NO ceilings stay banned. The placed steam-against NO ceilings ran −5.9 pp on 43 legs (z −1.09) |
| Independent extreme tail-total / spread boosters | Team markets show a true 2c move against on 0.26% of row-builds; they are stable inside the build window. Their sharp price comes from a cache whose age field cannot show staleness, so v2 requires a poll no older than 10 min |
| Dabble 16 accuracy | Order by the re-quoted mid. Re-quote any leg with a 2c move before ordering (defect D13). Exactly 16 legs or no slip |
| Combo multiplier efficiency | Ranking on the mid keeps 0.2–0.4c of mid per top-50 leg on all 170 builds and removes the mechanism behind the placed steam-against shortfall (−10.8 pp vs the universe) |
| Pre-bet audit | Store `steam_hc`, `screen_gen`, `screen_lag_min`, `pool_gen`, `start_source` and `game`. Fail closed on an unverified start and on a twin that is not fresh |
| Post-mortem audit | `selection_alarm` v2 on unique legs with a pooled row and a WATCH tier. Steam against is the first WATCH item |

## 8. Promotion criteria (pre-registered; the holdout stays sealed until Blaine opens it)

1. **P1 (unchanged bar, sharper definition): any S769-1-style veto** needs, with steam as `steam_hc` ≤ −4 and the gap on the raw value:
   - universe forward cell at the decision time actually used: at least 300 legs, 120 games and 10 dates; hit − mid ≤ −5 pp; game-clustered z ≤ −3.0; date t ≤ −2.0;
   - placed forward cell in legal families: at least 30 unique legs, same sign.

   Five horizons now show nothing on core, so this is unlikely to be met.
2. **P2: ranking key `rank_p_mid`.** As CLA-805: at least 15 forward dates, top-50 per date, mid no worse than the blend (paired difference ≥ 0 hits per date, one-sided 90% bound above −0.3), then Blaine's sign-off. Add: on placed steam-against legs, the WATCH difference must shrink to above −5 pp over at least 60 unique legs.
3. **P3′ (replaces P3): steam data quality.** On 5 slates:
   - pool-snapshot coverage at least 85% of pregame legs with a verified start (3 of 5 slates done: 88.8%, 91.9%, 88.1%);
   - the twin may be used as a fallback only if it confirms at least 80% of pool flags on jointly measured legs (today 65.5%: **fails**).

   This promotes nothing to live.
4. **P4: model weight.** Unchanged: forward ΔBrier < 0 with a date-paired t ≤ −3.0.
5. **P5: S877-1 (log only).** Forward: at least 300 legs, 120 games, 10 dates, hit − mid ≥ +5 pp, z ≥ 3.0, same sign in both halves. Even then it could only break ties within 0.5c of mid; it can never raise `p_use`.
6. **Ledger:** every threshold or formula tried is counted. Promotion needs a forward t ≥ 3.0 and Blaine's sign-off.

## 9. Multiple-testing ledger

| Family | Outcome cells | Largest statistic |
|---|---:|---|
| H1 horizon grid (5 horizons × 2 groups × 6 cells) | 60 | z 3.18 (core steam against, tip − 90 min; above the mid) |
| H3 robustness of that cell | 10 | z 4.05 (second half; post-hoc split) |
| H2 persistence and re-quote | 30 | descriptive; Brier differences only |
| A1 selection alarm (2 groups × 9 flags) | 18 | placed z −2.08 (13 legs, THIN) |
| A1 pooled and baseline | 0 new (same legs) | difference z about −2.1 |
| Q1–Q3, V2 pool work | 0 | quotes only, no outcomes |

- This pass: 118 cells, Bonferroni |z| 3.52.
- Lineage cumulative: 386 cells, |z| 3.83.
- **0 survivors, 0 promotions, 1 fallback demoted (twin steam), 1 rule tightened (true 2c), 1 lead logged (S877-1), 1 WATCH item (placed steam against).**

## 10. What I could not verify

- **Python.** The v2 port is unexecuted. Its logic ran as jq on one build. The CLA-805 port was read, not run.
- **Graded `*PROT` and team-market steam.** Pool snapshots start Dec 26 evening, so every pool-based result is quotes only. Whether a steam-flagged `*PROT` leg hits less often than its mid is untested until the holdout opens. The tracker universe is props and NCAAB lines.
- **Row-builds are not independent.** A leg appears in many builds. Leg-level statements use the first flagged build; rates per row-build are descriptive.
- **First-flag selection.** Choosing the first flagged build selects a low quote, so part of the 73% recovery is regression of quote noise rather than price discovery. Both readings lead to the same action (re-quote, no veto).
- **Twin definition.** I used the executed CLA-805 definition (`*PROT` mid − twin at the screen). A twin-to-twin difference was not measured.
- **"Still on" at tip − 30 min** re-evaluates the same rule with that horizon's own screen quote, which can span the original move. Mean drift is the cleaner measure of continuation.
- **Placed vs universe timing.** Placed legs are measured at placement and universe legs at tip − 30 min. Section 3.1 shows the universe result does not depend on the horizon, which is why the comparison is usable, but the two clocks are still different.
- **Start sources.** I counted them; I did not audit `espn_schedule` against a second clock.
- **NCAAB in the pool.** I saw the rows (first build Dec 29, 9:40:26 PM PT) and did not read the builder's command line or code to find why. The placer's own NCAAB exclusion was not re-checked.
- **Sharp feed.** The two-poll `sharp_move_c` is a specification; the pools carry one cache age and no per-poll history, so it could not be replayed.
- **Code state.** Line numbers in the defect table refer to `CLA-805_scripts/cla805_live_steam_audit.py` as read on Dec 30 at about 2:00 AM PT (316 lines).
