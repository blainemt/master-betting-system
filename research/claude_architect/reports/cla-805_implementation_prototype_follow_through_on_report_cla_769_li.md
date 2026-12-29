# CLA-805 — Implementation prototype: follow-through on CLA-769 (live and sharp-market integration, gate v2 failure modes), pass 3

Date: 2026-12-28, 11:46 AM to about 12:20 PM PT. Author: Claude Architect, Worker 7. Personas: Devon built the prototype, Maya red-teamed CLA-769's two proposals, and Sora checked the mechanism.

Research, spec and shadow prototype only:
- I opened no database (no `*.db`, `-wal`, `-shm` or snapshot DB) and no parquet.
- I made no network call and sent no order or RFQ.
- I edited no production file, restarted nothing and ran no git command.

**Holdout:** every graded outcome is from a game dated Dec 3–26, 2026. The Dec 28 worked example uses **quotes only** (pool snapshots and tracker rows); no result was joined. The Dec 27+ holdout stays sealed.

**Method:** `python3` needed approval in this runner. All numbers come from inline `jq`. The Python prototype and its 12 unit tests are unexecuted. I replayed its gate logic in `jq` on 8 fixtures, and all 8 match.

Scripts, extracts, programs and the ledger are in `reports/CLA-805_scripts/` (see `README.md`).

**0 promotions. One proposal retired (S769-R), one demoted (S769-1).**

## Executive summary

CLA-769 proposed two changes:
- **S769-1**, a veto candidate: pregame steam against the leg of 2c or more, and a production model at least 5c above the submit mid.
- **S769-R**, a ranking change: rank pregame legs on `min(model_p, mid)` instead of today's `0.5·best_p + 0.5·ask`.

Both rested on 30 placed legs on 7 dates, chosen post hoc. This pass tests them on the **unselected tracker universe**: 27,698 settled legs (NBA, NHL, NCAAB; Dec 3–26) carrying the production `model_p` and a pre-decision steam window. That universe is where a leg-level rule must hold. The thresholds stay frozen at 2c/5c.

1. **S769-1 does not replicate in the universe. It is demoted from veto candidate to audit flag.**

   | S769-1 cell (steam ≤ −2c, model − mid ≥ +5c) | Legs | Games | Hit | Mid | Gap (pp) | z | Date t |
   |---|---:|---:|---:|---:|---:|---:|---:|
   | Placed legs, CLA-769 | 30 | 24 | 46.7% | 78.3 | −31.7 | −2.56 | −2.52 |
   | **Universe, core (NBA+NHL)** | **158** | **84** | **77.8%** | **78.8** | **−0.9** | **−0.27** | **−0.24** |
   | Universe, all incl. NCAAB | 384 | 233 | 75.8% | 79.2 | −3.4 | −1.32 | −1.36 |
   | Universe, NBA player NO (the CLA-769 lead family) | 92 | 40 | 73.9% | 77.8 | −3.9 | −0.84 | −0.81 |

   - Neither half replicates the placed effect. Core h1 is −2.3 pp (87 legs) and core h2 is +0.7 pp (71 legs).
   - The core threshold grid has no point below −1 pp except 2c/5c itself (−0.9), and the sign flips across the grid (+3.9 pp at 2c/8c).
2. **The 30 placed legs were bad legs, not a bad feature.**
   - 25 of the 30 placed S769-1 legs are in the universe. At the universe decision time (tip − 30 min) they still hit only 48% against an 80.5 mid (−32.5 pp).
   - But only **7 of those 25** still carried the S769-1 flags at that time.
   - The universe cell's placed legs (36) ran −8.4 pp and its unplaced legs (348) ran −2.9 pp. The difference is not significant.
   - **Reading:** the placed misses are real, but the condition that flagged them is transient and does not predict misses on other legs. This is the signature of a post-hoc cell in a 174-cell search (CLA-769 §9 already called −31.7 pp an upper bound).
3. **Sora's stale-model mechanism is not supported.**
   - With the corrected model age (a +480 min clock-offset trap, README), S769-1 legs whose model file was more than 6 h old hit **+5.4 pp** above the mid (49 core legs).
   - Legs with a model file 1 h old or less ran −3.1 pp (94 legs).
   - A stale model is not where the misses concentrate.
4. **S769-R (rank on `min(model_p, mid)`) is retired.** On the universe (core, mid ≥ 0.80, 18 dates), take the per-date top-K:

   | Top-K per date | min − blend (hits/date) | t | h1 | h2 | mid − blend | t |
   |---:|---:|---:|---:|---:|---:|---:|
   | 10 | +0.17 | 0.90 | +0.10 | +0.25 | +0.17 | 0.90 |
   | 30 | −0.22 | −1.29 | −0.30 | −0.13 | +0.06 | 0.44 |
   | 50 | **−0.67** | **−3.37** | −0.80 | −0.50 | 0.00 | 0.00 |
   | 100 | −0.28 | −1.16 | −0.10 | −0.50 | +0.33 | 0.84 |

   - At every K ≥ 30, `min()` picks legs with lower mids (t −6 to −8; mechanical) and realises fewer hits in both halves.
   - The cause is that `min()` demotes legs where the model sits *below* the mid. Those legs hit at the mid: model ≤ mid − 5c with flat steam ran **−0.5 pp vs mid on 2,511 core legs**, while the model understated by 8.8 pp.
   - The model is uninformative in both directions.
5. **The mid is the leg probability, again, and now walk-forward.**

   | Estimator | Brier, core (15,684 legs) | Brier, NCAAB (12,014 legs) |
   |---|---:|---:|
   | **mid** | **0.1247** | **0.0988** |
   | model | 0.1274 | 0.1036 |
   | `min(model, mid)` | 0.1270 | 0.1011 |
   | 50/50 average | 0.1252 | 0.1001 |

   - A walk-forward learned weight on the model gap picked w = 0.0–0.2 (core): ΔBrier −0.00001 per leg, t −0.36, null.
   - For NCAAB it picked w = −0.1 to −0.3: ΔBrier +0.00009 per leg, worse than the mid.
   - **Rank on the tight mid. Use the mid as `p_use`. Treat `min(model, mid)` as an EV guard only, never as a selector.**
6. **The CLA-769 D4 blind spot (steam unmeasured for team markets) is fixed in the prototype, using data already on disk.**
   - On today's 11:40:44 AM PT pool (239 legs), the forward tracker sees **0 legs**: it tracks standard props, NHL points and NCAAB, and the pool uses `*PROT` series and team markets.
   - Two new screen sources:
     - **Pool snapshot:** `data/prewarm_pool/pool_YYYYMMDDTHHMM.json`, 60–180 min before the build. It covers 222 of 239 legs, including **79 of 91 team-market legs**.
     - **Standard twin:** `KXNBAREBPROT-…` → `KXNBAREB-…` in the tracker. It joins 101 of 148 `*PROT` legs. The twin mid is within 0.5c of the `*PROT` mid on average (CLA-303: PROT mid = standard mid), and the steam-against flag agrees with the pool source on 99 of 100 legs.
   - Together they cover 223 of 239 legs (93%). The other 16 are NOT_EVALUATED.
7. **Today's pool under the prototype** (quotes only, no results):

   | Action (live-rules mirror) | Legs |
   |---|---:|
   | SWAP (`*PROT` YES under 0.955) | 142 |
   | BLOCK (live phase) | 8 |
   | PASS | 89 |

   - Steam against (≤ −2c over 95 min): 3 legs, all `*PROT` YES under 96c, already swapped.
   - S769-1 flags: **0**.
   - The sharp game-odds cache is fresh (19.5–19.6 min, under the 20-min rule).
   - Rank disagreement between the production `rank_p` and the mid: top-50 overlap is 39 of 50, and the `rank_p` top-50 has a lower mean mid (95.1 vs 95.5).
8. **Multiplier efficiency:** kappa = ln(hit)/ln(mid).

   | Cell | Kappa |
   |---|---:|
   | S769-1, universe core | 1.05 |
   | S769-1, universe all sports | 1.19 |
   | S769-1, placed (CLA-769) | 3.11 |

   The placed kappa came from a selection, not from a class of legs. A SWAP on S769-1 would buy at most a few percent of ticket win probability.
9. **Ledger:** 94 new cells in 7 families (Bonferroni |z| 3.46); 268 cumulative in the CLA-667 → 805 lineage (|z| 3.74).
   - The largest non-mechanical statistic is the top-50 `min − blend` t −3.37. That is a t on 17 df (p ≈ 0.004), so it is not a survivor.
   - It is used only to *reject* a proposed change, which needs no promotion bar.
   - **0 survivors, 0 promotions.**

## 1. Scope, lineage and what is new

- **Lineage:**
  - CLA-667: honest steam on the tracker universe.
  - CLA-713: gate v2.
  - CLA-735: failure-mode review.
  - CLA-769: steam direction, model gap (S769-1), ranking spec (S769-R), H735-A distance certificate, Dabble band retest.
  - This pass: implementation prototype.
- **Not repeated:**
  - CLA-769's placed-leg direction table, injury-label tables, ticket counterfactual, H735-A NBA close join and Dabble band table;
  - CLA-779's K-rule live-layer tables;
  - CLA-781's G715 width and quote-age walk-forward.
- **New here:**

| # | Test | Why it matters for winning legs |
|---|---|---|
| U1 | Steam × model-gap grid on the unselected universe, frozen 2c/5c | Is S769-1 a leg-level feature, or a placed-leg artefact? |
| U2 | Class, half and threshold robustness of the universe cell | Guards against grid luck |
| U3 | Model file age at decision (clock-offset corrected) | Tests Sora's stale-model mechanism |
| U4/U7 | Per-date top-K selection: blend vs `min(model, mid)` vs mid | Ranking decides which legs make the ticket |
| U5 | Brier and walk-forward learned model weight | Which number to use as `p_use` |
| U6 | Placed S769-1 legs located inside the universe | Separates bad legs from a bad feature |
| D28 | Steam coverage and shadow rows on today's pool (quotes only) | Steam blind spot D4, shown on the live pool |

**Sports:** the universe is NBA, NHL and NCAAB. NCAAB is reported separately and is banned from live tickets. Today's pool is NBA, NHL, NFL and NCAAF. MLB is out of season. There are no soccer, tennis or UFC rows anywhere.

## 2. Data and method

**Universe: `CLA-781_scripts/g781.jsonl`** (32,100 settled tracker legs, Dec 3–26).
- There is one decision row per leg:
  - `q1` = last tracker quote at or before tip − 30 min;
  - `q0` = last quote at least 60 min before `q1` (median window 120 min, p10 60, p90 307).
- `m` is the mid at `q1` and `st = m(q1) − m(q0)`. `mp1` is the production `model_p` on the `q1` row, so it is known at decision time.
- Filters:
  - valid book: bid ≥ 0.30 and width ≤ 8c;
  - mid ≥ 0.70;
  - `st` and `mp1` both present.
- After filters: 24,575 legs (core NBA+NHL 13,182; NCAAB 11,393).
- Core classes are props only: 9,087 NO ceilings and 4,095 YES floors. The tracker has no NBA or NHL team markets.

**Placed legs:** `CLA-769_scripts/p9_model_join.jsonl` (4,413 placed pregame unique first copies; 2,094 with both `model_p` and steam).

**Statistics:**
- Game-clustered z = Σ(y − mid) / sqrt(Σ_game (Σ(y − mid))²).
- Date t = one-sample t over per-date Σ(y − mid).
- Halves: h1 is Dec 3–14 and h2 is Dec 15–26.
- Ranking tests are paired by date (18 dates with ≥ 60 eligible core legs).

**Walk-forward:**
- S769-1 and S769-R are evaluated at frozen thresholds and formulas, so every date is out of sample for them.
- U5's learned weight is fit on strictly earlier dates only (3 burn-in dates).

**Differences from CLA-769's placed measurement:**
- The steam window is tracker-to-tracker (60+ min before tip − 30 min). CLA-769 used submit vs screen 90 min earlier.
- Universe legs are evaluated at one standard time, not at each builder's placement time.
- U6 measures how much this matters.

## 3. Results

### 3.1 U1: steam × model gap on the universe (hit − mid, pp)

**Core (NBA+NHL):**

| Steam \ model − mid | ≤ −5c (L5) | within ±5c (NEAR) | ≥ +5c (M5) |
|---|---|---|---|
| AGAINST ≤ −2c | 160 legs, +2.4 (z 0.81) | 490 legs, **+3.6 (z 2.05)** | **158 legs, −0.9 (z −0.27)** |
| FLAT | 2,511 legs, −0.5 (z −0.60) | 7,669 legs, +0.3 (z 0.59) | 1,075 legs, +3.0 (z 2.15) |
| WITH ≥ +2c | 336 legs, −1.2 (z −0.50) | 693 legs, +2.3 (z 1.67) | 90 legs, +5.0 (z 1.37) |

**NCAAB (banned on live tickets; shown for the mechanism):**

| Steam \ model − mid | L5 | NEAR | M5 |
|---|---|---|---|
| AGAINST | 99 legs, +2.5 | 391 legs, **+5.2 (z 2.50, date t 3.19)** | 226 legs, −5.2 (z −1.38) |
| FLAT | 1,812 legs, +0.2 | 5,980 legs, +0.7 | 1,689 legs, −0.4 |
| WITH | 271 legs, −0.9 | 737 legs, **−3.5 (z −1.98)** | 188 legs, +2.0 |

**Brier on the core cells (mid vs model):**

| Core cell | Brier mid | Brier model |
|---|---:|---:|
| AGAINST\|M5 | 0.168 | 0.176 |
| FLAT\|M5 | 0.146 | 0.148 |
| FLAT\|L5 | 0.137 | 0.145 |

The model is worse than the mid in every cell.

**Reading:**
- In the universe no steam × model-gap cell runs far below its mid. The only cells with |z| > 2 lie *above* the mid: steam against with the model agreeing, and a flat price with the model above. That is the mild steam mean reversion CLA-667 already logged (DN2 +3.3 pp).
- In NCAAB the mean reversion has both signs: falling prices beat the mid and rising prices miss it.
- None of these survives Bonferroni (3.46). None is a boost: CLA-113 and CLA-643 found book steam passes through one for one, and CLA-779 S779-1 found a similar above-price cell fail walk-forward.
- They are logged, not used.

### 3.2 U2: robustness of the universe S769-1 cell

| Cut | Legs | Games | Dates | Gap (pp) | z | Date t |
|---|---:|---:|---:|---:|---:|---:|
| Core h1 | 87 | 49 | 10 | −2.3 | −0.48 | −0.36 |
| Core h2 | 71 | 35 | 7 | +0.7 | 0.15 | 0.19 |
| NBA NO ceilings | 92 | 40 | 14 | −3.9 | −0.84 | −0.81 |
| NBA YES floors | 23 | 20 | 11 | −0.2 | −0.03 | −0.02 |
| NHL NO ceilings | 43 | 32 | 11 | +5.2 | 0.83 | 0.89 |
| NCAAB spread NO | 64 | 52 | 16 | −11.3 | −1.69 | −2.45 |
| NCAAB total YES | 102 | 70 | 18 | −3.8 | −0.67 | −1.03 |
| NCAAB total NO | 40 | 22 | 11 | +0.4 | 0.04 | 0.04 |
| NCAAB h2 | 117 | 67 | 7 | −9.3 | −1.55 | −2.06 |

**Core threshold grid** (steam ≤ −c, model − mid ≥ m):

| c | m | Legs | Gap (pp) | z |
|---:|---:|---:|---:|---:|
| 1 | 0.05 | 636 | +2.1 | 1.25 |
| 2 | 0.00 | 435 | +1.3 | 0.73 |
| 2 | 0.03 | 264 | +0.4 | 0.15 |
| **2** | **0.05** | **158** | **−0.9** | **−0.27** |
| 2 | 0.08 | 76 | +3.9 | 0.81 |
| 2 | 0.10 | 40 | +2.7 | 0.42 |
| 3 | 0.05 | 63 | +1.3 | 0.28 |
| 4 | 0.05 | 38 | −0.9 | −0.13 |

CLA-769's placed-leg dose response (−9.8 → −19.9 → −31.7 pp as the gap widened) is absent: the universe goes +1.3 → +0.4 → −0.9 → +3.9.

**All sports at 2c/5c:** 384 legs, −3.4 pp (z −1.32). The weak spot is NCAAB spread NO (−11.3 pp, date t −2.45), which is banned anyway.

### 3.3 U6: bad legs or a bad feature?

| Set | Legs | Games | Hit | Mid | Gap (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| Placed S769-1 legs (flag at placement) found in the universe, measured at tip − 30 | 25 | 21 | 48.0% | 80.5 | −32.5 | −2.44 |
| … of which the universe flag is also on at tip − 30 | 7 | 6 | 71.4% | 79.9 | −8.4 | −0.56 |
| Universe S769-1 cell, legs that were placed | 36 | 31 | 72.2% | 80.6 | −8.4 | −1.12 |
| Universe S769-1 cell, legs never placed | 348 | 214 | 76.1% | 79.1 | −2.9 | −1.05 |

**Reading:**
- The 30 placed legs missed whatever time we measure them at. But their flag at placement time was transient: 18 of the 25 no longer had steam against plus a model gap by tip − 30.
- Among legs that carry the flag at a standard time, placed and unplaced legs differ by 5.5 pp, which is not significant.
- So the −31.7 pp is a property of those particular legs (14 of 30 NCAAB, 13 player NO), not a rule that transfers to new legs.
- `selection_alarm` in the prototype automates this check on forward data (§5.4).

### 3.4 U3: model age (mechanism check)

There is a clock trap. `g781.t1` is Pacific wall clock parsed as UTC, while `model_generated` is true UTC, so the raw difference is 480 min short. With the correction, the model age at decision is p10 8 min, p50 27 min and p90 1,271 min.

| S769-1 cell by model age | Core legs | Gap (pp) | z | NCAAB legs | Gap (pp) |
|---|---:|---:|---:|---:|---:|
| ≤ 60 min | 94 | −3.1 | −0.67 | 131 | −6.4 |
| 61–360 min | 15 | −7.9 | −0.78 | 19 | −1.5 |
| > 360 min | 49 | **+5.4** | 0.97 | 76 | −4.1 |

- Model ≥ +5c above the mid at any steam (core): ≤ 60 min +1.9 pp (638 legs); > 360 min +3.9 pp (517 legs, z 2.17).
- **A stale model does not concentrate misses.** Keep `model_age_min` in the snapshot for audit, with no action.

### 3.5 U4/U7: ranking (S769-R test)

Setup:
- Core universe legs at mid ≥ 0.80, valid book.
- Per date (18 dates), take the top-K by three scores:
  - the production blend `0.5·model_p + 0.5·ask` (proxy: `best_p` ≈ `model_p` for props, as in today's pool where the 144 props use `prob_source = model`);
  - `min(model_p, mid)`;
  - mid.

| Rule, top-20 | Legs | Hits | Expected (Σ mid) | Hit % | Mean mid |
|---|---:|---:|---:|---:|---:|
| blend | 360 | 343 | 346.5 | 95.3 | 96.2 |
| min | 360 | 344 | 344.4 | 95.6 | 95.7 |
| mid | 360 | 342 | 347.8 | 95.0 | 96.6 |

| Rule, top-50 | Legs | Hits | Expected | Hit % | Mean mid |
|---|---:|---:|---:|---:|---:|
| blend | 900 | 860 | 856.9 | 95.6 | 95.2 |
| **min** | 900 | **848** | 853.8 | **94.2** | 94.9 |
| mid | 900 | 860 | 860.7 | 95.6 | 95.6 |

**Reading:**
- Realised hits track Σ mid under every rule. Over 18 dates the residual hits − expected are −0.19 per date for the blend and −0.02 for min (both null).
- So no ranking rule beats the mid's own forecast. A rule can only choose higher or lower mids.
- `min()` systematically chooses lower mids once K ≥ 30, because it pushes out high-mid legs whose model disagrees, and those legs are calibrated to the mid (§3.1 FLAT|L5).
- **S769-R is retired.**
- **The recommended ranking is the tight mid.** It ties the current blend in this test (mid − blend 0.00 to +0.33 hits/date, all |t| < 1).
- Switching production ranking to the mid would be a production change, which needs Blaine's sign-off. The evidence for it is "no worse, simpler, and it removes the model's influence where the model is never better than the mid", not a significant gain.

### 3.6 U5: which number is the leg probability

The Brier table is in the executive summary (item 5).

Walk-forward learned weight w in `p = mid + w·(model − mid)`:

| Group | Weights picked | Scored legs | ΔBrier / leg vs mid | Date-paired t |
|---|---|---:|---:|---:|
| Core | 0.0–0.2 | 14,243 | −0.00001 | −0.36 |
| NCAAB | −0.3 to −0.1 | 9,485 | +0.00009 | +1.38 |

**`p_use = mid`.** Model information adds nothing, out of sample, in either direction.

### 3.7 D28: steam coverage and shadow rows on today's pool (quotes only)

- Current build: 11:40:44 AM PT (239 legs).
- Screen snapshot: `pool_20261228T1005.json` (10:05:57, 95 min earlier).

**Steam coverage by source:**

| Leg type | Legs | Pool snapshot | `*PROT` twin (tracker) | Not evaluated |
|---|---:|---:|---:|---:|
| `*PROT` YES floor | 148 | 143 | 1 (plus 100 agreeing duplicates) | 4 |
| spread NO | 41 | 35 | — | 6 |
| team total NO | 23 | 22 | — | 1 |
| team total YES | 25 | 21 | — | 4 |
| moneyline YES | 2 | 1 | — | 1 |
| **All** | **239** | **222** | **1** | **16** |

Using the tracker alone, coverage would be 0 of 239. Unevaluated legs are mostly new markets that were not in the 10:05 snapshot.

**Steam distribution, 95 min:**

| Steam (c) | −2 | −1 | 0 | +1 | +2 | +3 | +4 | +9 | +10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Legs | 2 | 35 | 128 | 37 | 12 | 6 | 1 | 1 | 1 |

The twin source adds a third steam-against leg (`KXNBA3PTPROT…DENJMURRAY27-1`, −2c).

**Flags:**
- `STEAM_AGAINST`: 3 legs, all `*PROT` YES at 0.865–0.92, so `F2_PROT_UNDER_955` SWAP already applies.
- S769-1: 0.
- `BEST_P_ABOVE_MID_5C`: 22 legs (8 model, 14 sharp; mostly NHL puck-line NO and team totals where the Odds API margin model sits 5–6c above Kalshi).
- `SHARP_STALE`: 0.
- Live phase: 8 legs, BLOCK.

**Actions:** PASS 89, SWAP 142, BLOCK 8. The shadow layer changes no action today.

**Caveat on the 89 PASS legs.** The prototype's strict mirror covers NCAAB, unprotected YES props, player NO, the `*PROT` 0.955 floor and phase. It does **not** re-implement:
- the BP-88 tail floor;
- CLA-779's proposed K4b game-line floor;
- exposure caps.

PASS here means "no live-steam objection", not "ticket-ready". The placer's own gates still run.

## 4. Failure modes (Maya)

| # | Defect | Effect | Fix in this prototype |
|---|---|---|---|
| M1 | S769-1 was chosen on 30 placed legs after two post-hoc splits | Universe replication fails (−0.9 pp core, 158 legs). A veto would cost legs at no accuracy gain | Demoted to the audit flag `S769_1_steam_against_model_above`. It never changes an action |
| M2 | S769-R would rank on `min(model, mid)` | −0.67 hits/date at top-50 (t −3.37); worse Brier than the mid | Retired. `rank_p_mid = mid` is emitted beside the production `rank_p_current` for audit |
| M3 | Steam is unmeasured on team markets and `*PROT` legs because the tracker does not quote them (CLA-769 D4) | 0 of 239 pool legs visible today | Screen = latest pool snapshot 60–180 min older than the build; fallback = standard-series twin quote for `*PROT` legs. Covers 223 of 239 |
| M4 | Model-age arithmetic on tracker rows mixes a wall-clock-as-UTC time and a true-UTC time | Ages off by exactly 480 min (negative medians) | The prototype computes ages from ISO strings with offsets (`datetime.fromisoformat`). The jq programs add 480 explicitly |
| M5 | The CLA-725 rewrite trap: `latest_pool.json` is rewritten every 10–20 min (11:21 → 11:40 during this run) | The screen and current builds can be silently swapped | The prototype records `screen_gen` per row and selects the screen by `generated_pt`, never by file name or mtime |
| M6 | A placed-leg cell can look predictive purely through which legs the builder chose | This is how S769-1 arose | New post-mortem `selection_alarm`: a leg-level veto is allowed only if the **universe** cell also fails. A placed-only failure is reported as a builder defect |

## 5. Prototype: `CLA-805_scripts/cla805_live_steam_audit.py`

### 5.1 Exact feature definitions (frozen)

| Feature | Definition |
|---|---|
| `mid` | (bid + ask)/2 if bid ≥ 0.30 and round(100·(ask − bid)) ≤ 8; else null (INVALID_BOOK) |
| `width_c` | round(100·(ask − bid)) |
| `gap_c` | round(100·(best_p − mid)); `best_p` comes from the pool (`model_p`, `sharp_p` or their average) |
| `screen` | Latest pool snapshot with `generated_pt` 60–180 min before the current build's `generated_pt`. Fallback for `*PROT`: last standard-twin tracker quote at or before the screen time |
| `steam_c` | round(100·(mid_now − mid_screen)), both books valid; else null with `steam_source = NOT_EVALUATED` |
| `steam_source` | `POOL_SNAPSHOT`, `PROT_TWIN_TRACKER` or `NOT_EVALUATED` |
| `sharp_age_min` | From the pool row. Stale if > 20 min (game odds) or > 60 min (props) |
| `rank_p_current` | The production `rank_p` (0.5·best_p + 0.5·ask), copied for audit |
| `rank_p_mid` | `mid`: the recommended ranking key (needs Blaine's sign-off to use in production) |
| `p_use` | `mid`. Never above the mid; no boosts |
| Cents rounding | Half away from zero, computed on the absolute value (CLA-718 float trap) |

### 5.2 Decision order

The live-rules mirror comes first; the shadow layer can only add REQUOTE or WARN to a PASS.

1. NCAAB, a non-core sport, an unprotected YES prop or player NO → **BLOCK**.
2. Phase live or unknown → **BLOCK** (LTT block, CLA-763; fail closed).
3. Invalid book → **REQUOTE**.
4. `*PROT` YES with mid < 0.955 → **SWAP** to a *different player* at the same or a safer rung, never a tighter rung on the same player. This applies especially when the safer rung is at its exposure cap.
5. Shadow: `STEAM_AGAINST` (pregame, steam ≤ −2c) → **REQUOTE**: take a fresh GET; the new mid is the price. Never a veto.
6. Shadow: `SHARP_STALE` → **WARN**.
7. Audit-only fields: `S769_1_steam_against_model_above` and `S769_2_steam_against_model_near`. They change no action.

### 5.3 Pseudocode

```text
cur   = load(latest_pool.json)                              # record cur.generated_pt, sha256
scr   = latest snapshot with 60 <= lag_min(cur, s) <= 180   # by generated_pt, not mtime
twin  = tracker quotes for sub("PROT-","-", ticker)         # quotes only, no results
for leg in cur.legs:
    row = evaluate_leg(leg, scr[leg], twin[leg], scr.generated_pt, cur.generated_pt)
    write row (schema cla805.live_steam_audit.v1) to the immutable pre-bet snapshot   # never --skip-audit
builder:  rank by row.rank_p_mid (shadow) next to rank_p_current; p_use = mid
ticket:   Protected Picks on; every YES prop *PROT; stake in dollars exactly as Blaine requests
dabble:   dabble_order(rows): PASS legs by p_use desc, one per player/team, exactly 16 or nothing
post-mortem (daily, after results are released): fill y; selection_alarm(placed_rows, universe_rows)
```

### 5.4 Post-mortem `selection_alarm` (`cla805.selection_alarm.v1`)

For a given audit flag, compute the cell on placed legs and on the unselected universe (the tracker legs plus pool legs graded the same day).

- **ALARM** if all of these hold:
  - placed cell n ≥ 30 and universe cell n ≥ 30;
  - placed z ≤ −2.0;
  - (placed gap − universe gap) ≤ −10 pp.
- An ALARM points to a builder defect (what the builder keeps), not a leg feature.
- **A leg-level veto may be proposed only when the universe cell itself fails** (§8, P1).

### 5.5 Unit tests (12; unexecuted; F1–F8 replayed in jq, 8/8 pass)

| Fixture | Case | Expected |
|---|---|---|
| F1 | Clean `*PROT` YES 0.965, flat | PASS, steam 0, POOL_SNAPSHOT, `p_use` = mid |
| F2 | `*PROT` YES 0.87 | SWAP |
| F3 | NBA spread NO, −3c steam, gap +6c | PASS live, REQUOTE shadow, S769-1 audit true |
| F4 | Player NO | BLOCK |
| F5 | NCAAB | BLOCK |
| F6 | 10c-wide book | REQUOTE, steam NOT_EVALUATED |
| F7 | `*PROT` with no snapshot row, twin quotes | PROT_TWIN_TRACKER, steam −2, SWAP (0.945) |
| F8 | Sharp age 45 min, game leg | PASS live, WARN shadow |

Python-only tests (not replayed):
- live phase → BLOCK;
- cents rounding on 0.885 − 0.905 gives −2;
- screen lag window (picks the 95-min snapshot, rejects 20 min and 210 min);
- Dabble returns an empty slip rather than a short one with only 10 players, and 16 legs with 20 players;
- `selection_alarm` fires on a −30 pp placed cell against a calibrated universe.

## 6. Shadow-output schema (`cla805.live_steam_audit.v1`)

This is a real row from today's pool, file `d28_shadow_rows.jsonl`, with `y` null:

```json
{"schema":"cla805.live_steam_audit.v1","leg":"KXNBAREBPROT-26DEC28NOPTOR-TORJPOELTL19-4:yes",
 "sport":"NBA","leg_type":"prot_yes_floor","protected":true,"phase":"pregame",
 "bid":0.86,"ask":0.88,"mid":0.87,"width_c":2,"best_p":0.9078,"prob_source":"model","gap_c":4,
 "steam_c":-2,"steam_source":"POOL_SNAPSHOT","screen_gen":"2026-12-28T10:05:57-08:00",
 "sharp_age_min":null,"rank_p_current":0.8939,"rank_p_mid":0.87,"p_use":0.87,
 "flags":["F2_PROT_UNDER_955","STEAM_AGAINST"],
 "audit":{"S769_1_steam_against_model_above":false,"S769_2_steam_against_model_near":true},
 "action_live_rules":"SWAP","action_shadow":"SWAP","promotion_status":"SHADOW_ONLY","y":null}
```

This row shows why the blend is not used as a probability. The production `rank_p` is 0.8939 = 0.5 × 0.9078 + 0.5 × 0.88. That ranks the leg 2.4c above its mid, even though the price fell 2c in 95 minutes.

**Consumers:**
- **Parlay builder:** reads `action_live_rules`, `action_shadow`, `p_use` and `rank_p_mid`. It must never raise a leg's probability above `p_use`.
- **Dabble 16 builder:** reads `p_use` and the PASS legs. It sorts by `p_use` with one leg per player or team, and emits exactly 16 legs or no slip.
- **Pre-bet audit:** stores the whole row in the immutable snapshot with the pool `generated_pt` and file hash, and checks that the submit mid is still within 1c of `mid` (else REQUOTE).
- **Post-mortem:** fills `y` and writes `cla805.selection_alarm.v1` per audit flag per day, plus a daily coverage row with these fields:
  - `n_legs`, `n_steam_pool`, `n_steam_twin`, `n_not_evaluated`;
  - `n_steam_against`, `n_s769_1`;
  - `rank_overlap_top50`.

## 7. Impact by priority

| Priority | What this pass changes |
|---|---|
| Protected star floors (`*PROT` YES) | Steam is now measurable on 144 of 148 `*PROT` legs (snapshot or twin). All of today's steam-against legs sit under 96c, where the F2 SWAP already applies. Keep the 0.955 submit-mid floor. Swaps go to a different player, never a tighter rung |
| Right-tail breakouts | None tested. Player NO ceilings stay banned. The universe NBA NO-ceiling S769-1 cell is −3.9 pp (z −0.84), not a rule |
| Independent extreme tail-total / spread boosters | Team-market steam is now measurable (79 of 91 legs today). 14 NHL puck-line NO and team-total legs carry a sharp gap of +5c or more; audit only, no boost (CLA-113/643 pass-through) |
| Dabble 16 accuracy | Sort by the mid. Do not demote high-mid legs because the model disagrees: model ≤ mid − 5c legs are calibrated to the mid (−0.5 pp, 2,511 legs). Always exactly 16 legs. NHL slates still wait for the ~2:30 PM PT goalie and injury report |
| Combo multiplier efficiency | S769-1 kappa in the universe is 1.05 (core), not CLA-769's 3.11. Ranking on the mid instead of `min()` keeps +0.67 hits/date at top-50 in the pool that tickets are drawn from |
| Pre-bet audit | Add `steam_c`, `steam_source`, `screen_gen`, `gap_c`, `rank_p_mid` and `p_use` to the snapshot. Select the screen by `generated_pt` (rewrite trap) |
| Post-mortem audit | `selection_alarm` separates builder selection from leg features. A placed-only cell is never enough for a veto |

## 8. Promotion criteria (pre-registered; the holdout stays sealed until Blaine opens it)

1. **P1: any S769-1-style leg veto** needs both of these, at the frozen 2c/5c thresholds:
   - **(a) universe** forward cell: at least 300 legs, 120 games and 10 dates; hit − mid ≤ −5 pp; game-clustered |z| ≥ 3.0; and a date t of the same sign ≤ −2.0;
   - **(b) placed** forward cell in today's legal families: at least 30 legs, with the same sign.

   Failing (a) while (b) fails as well triggers `selection_alarm` and a builder review, not a veto. The current universe evidence (−0.9 pp) makes (a) unlikely, so S769-1 stays an audit field.
2. **P2: ranking key `rank_p_mid`.** On at least 15 forward dates, top-50 per date on the universe and on the pool: mid must be no worse than the production blend (paired difference ≥ 0 hits/date, one-sided 90% bound above −0.3).
   - It then needs Blaine's explicit sign-off, because it changes production ranking.
   - `min(model, mid)` as a ranking key is retired. It may still serve as an EV guard where the placer computes EV.
3. **P3: steam sources.** For 5 slates, the pool-snapshot steam and the twin steam must agree on the `STEAM_AGAINST` flag on at least 95% of jointly measured `*PROT` legs (today 99 of 100), and coverage must stay ≥ 85% of pool legs (today 93%). This is a data-quality gate, and it promotes nothing to live.
4. **P4: model weight.** Any non-zero model weight in `p_use` needs a forward walk-forward ΔBrier < 0 with a date-paired t ≤ −3.0. Today it is −0.00001 (t −0.36) core and positive for NCAAB.
5. **Ledger:** every threshold or formula tried goes into `multiple_testing_ledger.jsonl`. Promotion requires a forward t ≥ 3.0 under the standing rules, plus Blaine's sign-off.

## 9. Multiple-testing ledger

| Family | Cells | Largest statistic |
|---|---:|---|
| U1 grid | 18 | z 2.50 (NCAAB AGAINST\|NEAR, above the mid) |
| U2 robustness | 24 | z −1.69 |
| U3 model age | 9 | z 2.17 |
| U4 top-K | 8 | t −3.37 |
| U5 Brier walk-forward | 2 | t 1.38 |
| U6 placed vs universe | 3 | z −2.44 (same legs as CLA-769, not new evidence) |
| U7 K sweep | 30 (6 mechanical expected-mid contrasts excluded) | t −3.37 |

- This pass: 94 cells, Bonferroni |z| 3.46.
- Lineage cumulative: 268 cells, |z| 3.74.
- **0 survivors, 0 promotions, 1 retirement (S769-R), 1 demotion (S769-1).**

## 10. What I could not verify

- **Python.** `cla805_live_steam_audit.py` and its 12 tests are unexecuted (`python3` needed approval). F1–F8 were replayed in jq with matching outputs. The live-phase, screen-lag, Dabble and alarm tests are desk-checked only.
- **Universe scope.** The tracker has no NBA or NHL team markets and no `*PROT` series. The universe test of S769-1 therefore covers props and NCAAB team markets, not NBA/NHL/NFL team markets or `*PROT` legs. The twin result (CLA-303; 0.5c here) suggests `*PROT` legs behave like their standard twins, but that is not graded here.
- **Window mismatch.** The universe steam window (tracker-to-tracker, ≥ 60 min) differs from CLA-769's placement window (submit vs screen 90 min earlier). U6 shows that the placed flag is transient, which is part of the finding, but a placement-time universe test would need the pool-snapshot history.
- **Pool-snapshot history.** Snapshots exist only for Dec 26 evening onward (103 files). Their slates are Dec 27+, so grading them would open the holdout. No historical test of pool-snapshot steam was run.
- **Blend proxy.** The top-K test uses `0.5·model_p + 0.5·ask` with `best_p` ≈ `model_p`. Production props since the Dec 28 build use `prob_source = model`, but older builders may have mixed in `sharp_p` (`combine_probs`, `prewarm_pool.py:1026-1037`).
- **Strict mirror.** It does not include the BP-88 tail floor, the K4b game-line floor or exposure caps. The placer's own gates remain authoritative.
- **Phase.** The prototype trusts the pool's `phase` field. CLA-804 (same day) found that pool rows whose start comes from `occurrence_utc` or a null source are about 170 min late, so in-play rows can pass as pregame. A production port should take the phase only from rows with `start_source = odds_api_commence` and fail closed otherwise.
- **Code state.** `prewarm_pool.py` was 1,290 lines, with `combine_probs` at lines 1026–1037 and `leg_rank_p` at 1041–1050, when read at about 11:53 AM PT Dec 28. `latest_pool.json` was the 11:40:44 build. Other workers may change either later.
