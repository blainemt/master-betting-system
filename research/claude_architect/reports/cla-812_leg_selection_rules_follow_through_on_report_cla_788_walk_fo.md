# CLA-812 — Leg-selection rules: follow-through on CLA-788 (walk-forward validation of CLA-754's cross-sport transfer of CLA-725: re-read, width, lead time, anchors), pass 3

## Executive summary

1. **The Normal booster tail measured from the current line holds up walk-forward. Neither an empirical-residual tail nor a fitted σ multiplier beats it.** This held on 68,810 booster legs over 5 sports. Pooled Brier differences are ≤ 0.0002. A σ multiplier fitted on the first half of dates loses or ties on the second half in 8 of 9 sport × family cells (6 lose, NBA's 2 fit 1.00), including NFL totals (×1.08). **No tail-shape change is promoted.** [M]
2. **NFL totals are the one fat tail.** Normal overstates the hit rate by 0.6–0.7 pp in every 93%+ bin, and by 1.17 pp at 2σ (SE 0.40). The new rule is a **k ≥ 2.0σ minimum for NFL total boosters**, plus a shadow tag; there is no repricing. CLA-788's X2a (NFL margin k ≥ 1.75) is **withdrawn**: measured from the close, NFL margins are calibrated (+0.3 pp at 96%+). [M]
3. **Re-read quotes are trustworthy at any lead from 6 h down to 10 min. Width, not lead, decides multiplier efficiency.** The mid stays unbiased at every width. The ask overstates the hit rate by 0.2 / 1.0 / 3.5 pp at 0–1c / 2–4c / ≥ 5c widths. Compounded over legs, that leaves a fair-value ratio of 0.97 / 0.88 / 0.63 for a 12-leg ticket. A walk-forward width haircut does not help (Brier 0.08807 vs 0.08785). [M]
4. **Dec 28 pool, prices only (17 builds):** at real Kalshi build leads, **no NBA, NHL or NFL booster lost the 90 floor** on either p_use or sharp_p. That confirms CLA-788's 0.1–1.5% X2 trigger rate on new sports. NBA *PROT floors **narrow from 79% wide (≥ 5c) at about 13 h before tip to 4% at about 5 h**. Only 12.5% → 5.9% of them sit at ask ≥ 96c. [M]
5. **Rung feasibility is the binding constraint, not leg quality.** The 11:55 rung files carry 98 to 239 legs (posted 236x to 3×10¹¹x). Under the full rule set, 23 legs pass (posted **2.22x**, joint p_use 0.30). At a 0.90 floor and the 26-leg cap, the maximum posted multiple is **15.5x**, so 100x–1000x rungs are not reachable without a lower floor that Blaine would have to set. **New rule L0: report "rung infeasible" rather than lowering a floor or adding legs.** [M]
6. **CLA-788's prototype was executed for the first time.** It reproduces its jq extract on all 7,152 total legs (max diff 2×10⁻¹⁶). It also has six defects, including **a swap that can move to a tighter strike** and **no *PROT 96c check**. The fixed `lsr812_shadow.py` passes 11 tests. [M]
7. **Verdict: REJECT as alpha (nothing reaches forward t ≥ 3).** Keep X1′/X2′/X3 as integrity rules. Add rules L0 (rung feasibility), L4 (NFL total k ≥ 2.0) and the never-tighter swap guard as **shadow/integrity rules pending Blaine's yes**. Drop X2a.

- **Worker:** Claude (frontier Chief Quant / pre-live auditor), 2026-12-28, 12:00–12:35 PM PT. Research, specification and an executed prototype only.
- **Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. NCAAB is a calibration cross-check; it stays off Kalshi tickets and, by default, off Dabble. MLB has no data on disk (off-season) [U].
- **Labels:** **[M]** measured in this run. **[V]** read from a repo file or an earlier report. **[H]** a design choice of mine. **[U]** not verified.
- **Safety:** no SQLite database (including `odds_hist.db`), `-wal`/`-shm` or box-store file was opened. No production file was edited. No order, RFQ, trading call, daemon action or git write was made. **No Dec 27+ outcome was read.** The Dec 28 pool and rung files were read for prices only, and no Dec 28 game had been graded.

---

## 1. What this pass adds (and does not repeat)

| Question left open by CLA-788 | This pass |
|---|---|
| Is the Normal tail the right shape out of sample, especially for NFL (key numbers)? | **T1:** Normal vs walk-forward ECDF vs blend on 68,810 legs, strikes from the close, 5 k levels, reliability bins, NFL halves (§3.1) |
| Should NFL totals or margins get a σ adjustment? | **T4:** σ multiplier fitted on H1 and scored on H2 for all 9 sport × family cells (§3.2) |
| Does the re-read quote's width or lead change how far to trust it? | **T2:** 12,311 tracker legs by class × width / lead / price; walk-forward width haircut (§3.3) |
| What is the X2 trigger rate at Kalshi leads outside NFL? | **T3:** 17 Dec 28 pool builds, 281 legs, first vs last build, p_use and sharp_p (§3.4). Prices only |
| *PROT width persistence (CLA-754 X4, not extendable in CLA-788) | **T3:** *PROT width and ask ≥ 96c across one full build day (§3.4) |
| Can the 100/250/500/1000x ladder be built under these rules? | **T3/T4:** lint of the live-format 11:55 rung files and the ladder arithmetic (§3.5) |
| Does `lsr788_shadow.py` work? | **Executed**: parity test and a desk check, with six defects fixed in `lsr812_shadow.py` (§6) |

No CLA-725, CLA-754 or CLA-788 table is re-run here except as a parity check.

---

## 2. Data and leakage control

| Source | Rows | Use |
|---|---:|---|
| `CLA-754_scripts/gl754.jsonl` [V] | 3,891 games (date ≤ Dec 26) | Close total/spread and final score, for T1/T4 |
| `CLA-725_scripts/legs725.jsonl` [V] | 12,928 tracker legs (Dec 3–26); 12,311 with last mid ≥ 0.85 | Last pre-tip quote (`mL`, `aL`, `wL`, `ldL`), outcome `y`, for T2 |
| `CLA-788_scripts/bl788.jsonl` [V] | 55,048 | Parity check of CLA-788's prototype |
| `data/prewarm_pool/pool_20261228T*.json` | 17 builds, 04:31–11:55 PT | Prices, `best_p`, width and lead only (T3) |
| `data/prewarm_pool/rung_{100,250,500,1000}X.json` | 11:55 build | Lint only |

- **Walk-forward:** σ and the ECDF use residuals from **strictly earlier dates** per (sport, family), with ≥ 40 prior games. Each day is scored, then added to the state. The T4 multiplier is fitted on dates before the per-cell median date and scored after it.
- **Clustering:** booster SEs are clustered by date; tracker SEs by game.
- **Strikes** are set at close ± kσ, rounded outward to .5. NO wins when the final is inside the strike. Margin: the expected home margin is −(home spread close).

---

## 3. Findings

### 3.1 T1 — tail shape, walk-forward, strikes from the close [M]

Pooled, all 5 sports (NHL has totals only):

| Family | k | Legs | Hit | Normal p | ECDF p | Hit − Normal (pp, SE) | Brier Normal / ECDF / blend |
|---|---:|---:|---:|---:|---:|---|---|
| total | 1.5 | 7,152 | 0.9364 | 0.9332 | 0.9375 | +0.32 (0.26) | 0.05951 / 0.05953 / 0.05948 |
| total | 1.75 | 7,152 | 0.9603 | 0.9590 | 0.9613 | +0.13 (0.20) | 0.03812 / 0.03811 / 0.03807 |
| total | 2.0 | 7,152 | 0.9772 | 0.9777 | 0.9772 | −0.05 (0.16) | 0.02228 / 0.02222 / 0.02221 |
| margin | 1.5 | 6,610 | 0.9312 | 0.9338 | 0.9314 | −0.26 (0.29) | 0.06410 / 0.06427 / 0.06415 |
| margin | 1.75 | 6,610 | 0.9590 | 0.9595 | 0.9563 | −0.05 (0.24) | 0.03931 / 0.03938 / 0.03932 |
| margin | 2.0 | 6,610 | 0.9769 | 0.9770 | 0.9753 | −0.01 (0.17) | 0.02261 / 0.02267 / 0.02262 |

- **Pooled, the Normal tail is within ±0.35 pp at every k.** ECDF and blend change Brier by ≤ 0.00007. That is noise.

By sport, the cells that matter for live boosters:

| Sport, family | k 1.5: hit − Normal | k 1.75 | k 2.0 | k 2.25 | Note |
|---|---|---|---|---|---|
| **NFL total** | −0.24 (0.62) | −0.70 (0.46) | **−1.17 (0.40)** | −0.63 (0.30) | Fat right/left tail; ECDF −0.68 at 2.0 |
| NFL margin | −0.43 (0.57) | +0.49 (0.45) | +0.29 (0.34) | +0.29 (0.25) | Calibrated from the close; ECDF *under*-predicts by 0.8–1.5 pp |
| NHL total | +0.04 (0.85) | −0.08 (0.91) | −0.64 (0.53) | −0.52 (0.46) | Live NO Over 9.5 analog; small n (542) |
| NBA total | +0.56 (0.78) | +0.53 (0.61) | +0.56 (0.42) | −0.02 (0.35) | Slightly conservative |
| NBA margin | −0.46 (0.92) | −0.52 (0.79) | +0.04 (0.51) | −0.13 (0.48) | Fine |
| NCAAF total | +1.10 (1.06) | +1.15 (0.73) | +1.49 (0.37) | +0.68 (0.33) | Conservative; n 378 |

NFL reliability bins (Normal, all k pooled): totals 93–96 / 96–98 / 98+ hit **0.936 / 0.965 / 0.982** against predicted 0.943 / 0.972 / 0.988 (−0.7 / −0.7 / −0.6 pp). Margins hit 0.944 / 0.975 / 0.991 against 0.943 / 0.972 / 0.988.

NFL date halves (split 2025-11-09), totals hit − Normal: k 1.75 H1 −1.29 / H2 −0.10; k 2.0 H1 −1.45 / H2 **−0.89**. The overstatement shrinks in H2 but does not reverse.

**Reading.**
- CLA-788's NFL margin shortfall (−1.1 pp vs p_now) came from strikes set on the **open**. From the close, NFL margins are calibrated, and key numbers do not break the 1.75–2.25σ tails. **X2a is withdrawn.**
- **NFL totals are the real NFL tail problem.** It is strongest at 2σ, the region a live NFL Over 58.5+ booster lives in.

### 3.2 T4 — does a σ multiplier fix it out of sample? No [M]

The multiplier is fitted on H1 by a Brier grid over 0.90–1.25 and scored on H2 (legs with k ≥ 1.5).

| Sport, family | H1 fit | H2 Brier plain | H2 Brier fit | H2 gain | H2 hit | H2 mean p plain / fit |
|---|---:|---:|---:|---:|---:|---|
| NFL total | 1.08 | 0.035846 | 0.035947 | **−0.00010** | 0.9624 | 0.9645 / 0.9535 |
| NFL margin | 1.02 | 0.029563 | 0.029592 | −0.00003 | 0.9690 | 0.9646 / 0.9620 |
| NHL total | 1.06 | 0.031258 | 0.031373 | −0.00012 | 0.9675 | 0.9660 / 0.9581 |
| NCAAF total | 0.91 | 0.023156 | 0.023066 | +0.00009 | 0.9758 | 0.9643 / 0.9754 |
| NCAAF margin | 1.08 | 0.026286 | 0.026598 | −0.00031 | 0.9727 | 0.9650 / 0.9541 |
| NBA total / margin | 1.00 / 1.00 | — | — | 0 / 0 | — | — |
| NCAAB total / margin | 0.96 / 1.02 | — | — | −0.00003 / −0.00001 | — | — |

- **The NFL ×1.08 that H1 asks for over-corrects H2.** It predicts 0.9535 against an actual 0.9624, while plain σ predicts 0.9645.
- Only NCAAF totals gain, by +0.00009 on 952 legs. That is one of 9 cells and is consistent with noise.
- **Rule: no σ multiplier.** The NFL fat tail is handled by a minimum distance (k ≥ 2.0, §4 L4), not by repricing. I first coded ×1.08 into the scorer and removed it after this test. The code comment says so.

### 3.3 T2 — how far to trust the re-read quote: width, lead, price [M]

There are 12,311 tracker legs with last mid ≥ 0.85, across 712–869 games. "Hit − ask" uses the last ask on the leg's side.

**By width at the re-read:**

| Group | Width | n | Hit | Last mid | Hit − mid (pp, SE) | **Hit − ask (pp)** |
|---|---|---:|---:|---:|---|---:|
| ALL | 0–1c | 3,877 | 0.910 | 0.907 | +0.30 (0.47) | **−0.20** |
| ALL | 2–4c | 7,668 | 0.917 | 0.915 | +0.27 (0.37) | **−1.01** |
| ALL | ≥ 5c | 766 | 0.910 | 0.913 | −0.30 (1.34) | **−3.54** |
| ex-NCAAB | ≥ 5c | 192 | 0.896 | 0.909 | −1.30 (2.26) | −4.36 |
| NBA YES props (≈ *PROT floors) | 2–4c | 778 | 0.911 | 0.895 | +1.62 (1.15) | +0.39 |
| NBA YES props | ≥ 5c | 40 | 0.850 | 0.893 | −4.31 (4.25) | −7.50 |

**By lead of the re-read (minutes to tip):** ALL ≤ 30 m −0.17 (0.72); 30–120 m +0.26 (0.37); 2–6 h +1.34 (0.90). Ex-NCAAB: +0.36 / +0.72 / +0.68. **No class has a lead bucket more than 1.7 SE from zero.** There is no "re-read inside X minutes" rule beyond the existing 10-minute floor.

**By price × width, ex-NCAAB:**
- At 96c+ with a tight quote, hit − mid is −1.04 pp (SE 0.90).
- For NBA player NO ceilings at 96c+ it is −1.44 (SE 1.03). These are banned anyway.
- NBA YES props at 96c+ tight: +1.24 (2.06, n 48).

**Walk-forward width haircut** (prior-date mean of y − mL on wide legs, shrunk n/(n+300), applied to wide legs only): Brier **0.08807 vs 0.08785** for the raw mid on 551 legs. **Rejected.**

**Reading.**
- The mid is the probability at every width. CLA-788's X1′ holds.
- **The ask is what overstates, and the gap grows with width.** Kalshi's posted multiple is ≈ 1/Π ask (CLA-798 [V]), so width is a direct tax on multiplier efficiency, compounded per leg:

| Width bucket | true p / ask per leg | 6 legs | 12 legs | 16 legs | 26 legs | 44 legs |
|---|---:|---:|---:|---:|---:|---:|
| 0–1c | 0.9978 | 0.987 | 0.974 | 0.965 | 0.945 | 0.908 |
| 2–4c | 0.9891 | 0.936 | 0.877 | 0.839 | 0.752 | 0.618 |
| ≥ 5c | 0.9626 | 0.795 | 0.633 | 0.543 | 0.371 | 0.186 |

  Each cell is the expected payout per $1 of fair value if every leg sits in that bucket [M on T2 inputs].
- **This is why the ≥ 5c width veto matters more on bigger tickets.** It also argues for preferring 0–1c legs over 2–4c legs when both clear the floor (rule L6).

### 3.4 T3 — Dec 28 pool builds, prices only [M]

17 builds from 04:31 to 11:55 PT. A leg is scored if it was seen in ≥ 2 builds ≥ 1 h apart before its start.

| Sport, leg type | Legs | Median lead first → last (h) | Mean Δmid (c) | \|Δmid\| ≥ 2c | Floor lost (p_use) | Floor lost (sharp/model only) | Mid − best_p at last (c) | best_p binds (best_p < mid) |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| NBA *PROT YES | 136 | 12.6 → 5.2 | +0.01 | 10.3% | **0%** | 0% | **+2.68** | **74%** |
| NFL *PROT YES | 17 | 9.1 → 5.3 | +0.79 | 41% | 0% | 0% | +1.27 | 64% |
| NBA spread NO | 8 | 12.6 → 6.2 | 0 | 0% | 0% | 0% | −1.50 | 0% |
| NHL spread NO | 23 | 34.8 → 28.2 | +0.15 | 4% | 4.3% (1) | 0% | −4.44 | 0% |
| NHL team-total NO | 20 | 32.9 → 28.2 | +0.17 | 0% | 0% | 0% | −3.32 | 0% |
| NHL team-total YES | 15 | 30.9 → 28.2 | −0.03 | 0% | 0% | 0% | −2.87 | 0% |
| NCAAF spread NO | 12 | 26.8 → 23.1 | −0.04 | 0% | 8.3% (1) | 0% | +1.49 | 90% |
| NCAAF team-total YES | 5 | 26.8 → 23.1 | −0.10 | 0% | 20% (1) | 25% (1) | +2.37 | 100% |
| NFL / NBA team totals, NFL spread | 1–5 each | — | ~0 | 0% | 0% | 0% | — | — |

*PROT width and price across the day:

| | NBA *PROT (136) | NFL *PROT (17) |
|---|---:|---:|
| Width ≥ 5c at first build | **79.4%** | 47.1% |
| Width ≥ 5c at last build | **4.4%** | 29.4% |
| Wide at first, still wide at last | 5.6% | 37.5% |
| Ask ≥ 96c, first → last | 12.5% → 5.9% | 0% → 5.9% |
| Fell below 96c during the day | 6.6% | 0% |

**Reading.**
- **Confirmed on new sports: at real build leads, booster floor loss on the line model (sharp_p) was zero for NBA, NHL and NFL legs.** One NCAAF team-total YES lost it. X2′ stays an integrity rule that almost never fires.
- **The NBA *PROT model (`best_p`) sits 2.7c under the mid on 74% of legs.** So p_use = min(mid, model) is set by the model, and the floor test is effectively a model test. This matches CLA-725's anchor gate [V].
- **NBA *PROT quotes are wide early and tight late.** About 17 of every 18 legs that were ≥ 5c wide at about 13 h had narrowed by about 5 h. The 12 h HOLD plus a re-read inside 6 h is what makes them width-legal (rule L5).
- **Supply at *PROT ≥ 96c is thin: 8 of 136 NBA legs at the last build.**
- NHL boosters quote 3–4c **under** sharp_p at about 28 h out. Kalshi is cheaper than the books there, but p_use takes the mid, so nothing changes in the floor test. Outcomes are sealed, so whether that gap is edge is not testable now [U].

### 3.5 Rung feasibility: 11:55 rung files and ladder arithmetic [M]

Lint of the 11:55 rung files (`paper_only: true`, `protected_picks: true`) against the rules in §4, with legs processed in order of p_use:

| Rung file | Legs | Posted (1/Π ask) | Games | Max legs/game | *PROT ask < 96c | p_use < 0.90 | Width ≥ 5c | Lead > 12 h | Lead < 10 min | Player repeats |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100X | 98 | 236x | 28 | 12 | 28 | 24 | 16 | 24 | 7 | 5 |
| 250X | 109 | 684x | 28 | 16 | 35 | 35 | 17 | 25 | 7 | 7 |
| 500X | 118 | 1,676x | 28 | 16 | 42 | 44 | 17 | 27 | 7 | 12 |
| 1000X | 239 | 3.0×10¹¹x | 28 | 44 | 139 | 165 | 26 | 43 | 8 | 90 |

- 109 of 239 unique legs appear in more than 2 rungs. The placer's shared-leg cap would reduce that at submit (`FAST_PARLAY_PLACER.md:59-66` [V]).
- The full lsr812 run on the 11:55 pool (239 legs) gives **PASS 23, CAP 13, BLOCK 195, HOLD 8**. The passing set posts **2.22x** with joint p_use **0.296**.
- Legs needed to reach a rung at a given mean ask: N = ⌈ln(R) / −ln(a)⌉.

| Rung | a = 0.80 | 0.85 | 0.90 | 0.93 | 0.96 | Max mean ask at 26 legs | at 12 legs |
|---|---:|---:|---:|---:|---:|---:|---:|
| 100x | 21 | 29 | 44 | 64 | 113 | 0.838 | 0.681 |
| 250x | 25 | 34 | 53 | 77 | 136 | 0.809 | 0.631 |
| 500x | 28 | 39 | 59 | 86 | 153 | 0.787 | 0.596 |
| 1000x | 31 | 43 | 66 | 96 | 170 | 0.767 | 0.562 |

- **Maximum posted multiple at a leg floor F and leg cap N is F⁻ᴺ:** 0.85 → 68x (26 legs), 7.0x (12); 0.90 → **15.5x** (26), 3.5x (12); 0.96 → 2.9x (26).
- The placer's late-slate caps are 12/17/21/26 legs (`FAST_PARLAY_PLACER.md:51-58`, `fast_parlay_placer.py:80` [V]). Kalshi's own maximum outside the late slate is [U].
- **So a 100x ticket of ≥ 90% legs is arithmetically impossible inside 26 legs.** Today's files reach 236x+ only by using 98+ legs. A ticket that long faces the T2 width tax at 44+ legs (0.62 at 2–4c) and the per-game correlation that CLA-782 found (same-game stacks) [V].

---

## 4. Rule set `lsr812_v1` (shadow; amends `lsr788_v1`)

### 4.1 Feature definitions

| Feature | Definition |
|---|---|
| `mid_now` | (side_ask + side_bid)/2 at the re-read, at most 15 s before submit |
| `width_c` | round(100 × (side_ask − side_bid)) |
| `best_p_now` | pool `best_p` when `prob_source ∈ {model, sharp}`, else null |
| `p_use` | min(`mid_now`, `best_p_now`, `p_model_now` for boosters). No build weight, class offset, width haircut or σ multiplier |
| `sigma_wf[sport, family]` | √(mean squared close residual), strictly earlier dates, ≥ 40 games. **Keyed by family:** total and margin differ (NBA 17.7 vs 14.1) |
| `cushion_now_sigma` | Upper-tail NO: (strike − line_now)/σ. Lower-tail NO: (line_now − strike)/σ. Margin line = −(team spread) |
| `p_model_now` | Φ(`cushion_now_sigma`) |
| `lead_min` | (start_utc − now) in minutes, start from `odds_api_commence` |
| `ask_gap` | ln(side_ask / p_use): the multiplier overstatement per leg |
| `eff_floor(ticket)` | posted_mult × Π p_use: a conservative ticket fair-value ratio for the pre-bet audit |

### 4.2 Leg inclusion and vetoes (applied in this order)

| ID | Rule | Threshold | Evidence | Class |
|---|---|---|---|---|
| L1 | Sport gate | Core 6 only. **NCAAB BLOCK** on Kalshi; off Dabble by default | standing order | integrity |
| L2 | *PROT mandatory | YES player prop must be `protected`, else BLOCK. Player NO ceilings BLOCK | standing order; FAST_PARLAY_PLACER.md:31-39 [V] | integrity |
| L3 | *PROT price | side_ask ≥ **0.96** | CLA-276/296 [V]: under 96c fails | integrity |
| **L4** | **NFL total booster distance** | cushion_now_sigma ≥ **2.0** (other boosters ≥ 1.5). Tag `WARN_NFL_TOTAL_FAT_TAIL` below 2.0 | §3.1: −1.17 pp at 2σ, −0.7 at 1.75σ | **new**, shadow |
| L5 | Lead window | lead < 10 min: BLOCK. lead > 12 h: **HOLD** and re-read inside 6 h | §3.4: *PROT 79% → 4% wide; §3.3 no lead effect inside 6 h | integrity (CLA-725 [V]) |
| **L6** | Width | width ≥ 5c BLOCK. Among legs that clear the floor, prefer 0–1c over 2–4c | §3.3: ask overstates by 0.2 / 1.0 / 3.5 pp | veto kept; preference **new** [H on M] |
| L7 | Floor on p_use | p_use ≥ floor (0.90, or Blaine's requested floor) | X1′ (CLA-788) | integrity |
| L8 | Booster re-read (X2′) | p_use < floor → SWAP. Target = same-k strike from line_now, **only if farther from the line than the current strike**; else another game's booster | CLA-788 §3.1; §6 defect D4 | integrity, guard **new** |
| L9 | Multiplier inefficiency | ask_gap > 0.025 → WARN. Prefer a leg with a smaller gap at equal p_use | CLA-725 anchor gate [V]; 129 of 239 pool legs | shadow |
| L10 | Missing model/sharp p | WARN. Leg judged on the mid alone | 7 of 239 pool legs | shadow |

### 4.3 Ticket-level exposure caps and independence

| ID | Cap | Value | Basis |
|---|---|---|---|
| C1 | Legs per game (Kalshi) | ≤ 3 | [H]; CLA-782 same-game stack correlation [V] |
| C2 | Boosters per game | ≤ 1 (total OR team-total OR spread NO) | placer dedupe ≤ 1 total/team-total NO per game, ≤ 1 spread NO per team (FAST_PARLAY_PLACER.md:46-47) [V]; tightened to 1 booster per game [H] |
| C3 | Legs per player per ticket | 1. **At cap, switch player, never a tighter rung** | standing order |
| C4 | Ticket reuse per wave | A leg in ≤ 2 tickets unless edge ≥ 5 pp | placer (FAST_PARLAY_PLACER.md:59-60) [V] |
| C5 | Independence | Booster and *PROT floor in the same game only if the booster is on the opposite-direction tail of the player's team script (for example a star floor and a game-total Under-side NO) [H]. Otherwise switch game | CLA-782 [V]: NHL stack ratio 1.50 |
| C6 | Dabble | ≤ 2 legs per game, 1 per player, exactly 16 legs | CLA-788 replay [V] |

### 4.4 Ladder rules (100x / 250x / 500x / 1000x)

- **L0 (new): rung feasibility gate.** Before building a rung R with floor F and leg cap N, compute the maximum posted multiple from the passing legs (safest first) = 1/Π ask over the first N passing legs. If it is below R, return **`RUNG_INFEASIBLE`** with the reachable multiple. **Never lower F, drop *PROT, add NCAAB, or exceed C1–C3 to reach R.** Only Blaine can change F.
- Fill order inside a feasible rung: highest p_use first, then lowest ask_gap, then lowest width, subject to C1–C5.
- Build rungs low to high. A higher rung reuses lower-rung legs only within C4.
- Pre-bet audit records: `eff_floor`, Σ ask_gap, legs by width bucket, and the L0 verdict per rung.

### 4.5 Pseudocode (as implemented in `lsr812_shadow.py`)

```
for leg in pool:                                  # re-read quote <= 15 s before submit
    p_use = min(mid_now, best_p_now?, p_model_now? if booster)
    vetoes: NCAAB | YES prop not *PROT | player NO | *PROT ask < .96 | width >= 5c | lead < 10m
    hold:   lead > 12h                           -> re-read later
    booster and p_use < floor:
        far = round_out(line_now ± 1.5 σ_wf[sport, family])
        SWAP(far) if far is farther from the line than the current strike else SWAP(other game)
    NFL total booster with cushion < 2.0σ        -> WARN_NFL_TOTAL_FAT_TAIL (shadow)
    ln(ask/p_use) > .025                          -> WARN_ASK_ABOVE_P_USE
apply caps by p_use desc: game <= 3, booster/game <= 1, player 1 (switch player)
for R in (100, 250, 500, 1000):
    legs = passing legs, safest first, up to the leg cap
    if 1/prod(ask) < R: RUNG_INFEASIBLE(reachable = 1/prod(ask))
```

---

## 5. Worked examples (11:55 PT Dec 28 pool, prices only; no bet implied)

**E1 — a *PROT star floor that passes.** `KXNBAREBPROT-26DEC28MINDEN-MINJMCDANIELS3-2` YES: ask 0.98, bid 0.94 (4c), model 0.9837.
- p_use = min(0.96, 0.9837) = **0.960**, which is at least 0.90.
- Ask is at least 96c, width is under 5c, protected: **PASS**.
- ask_gap = ln(0.98/0.96) = 0.021 < 0.025, so no warning.

**E2 — a *PROT leg that clears the floor but taxes the multiplier.** `KXNBAASTPROT-26DEC28CLEBOS-BOSDWHITE9-2` YES: ask 0.96, bid 0.93, model 0.9256.
- p_use 0.926 passes L7 and L3 (at exactly 96c).
- ask_gap = ln(0.96/0.926) = 0.037: **WARN**. Prefer an alternative with the same p_use and a smaller gap.

**E3 — game cap: switch player.** `KXNBAASTPROT-26DEC28GSWPHX-PHXDBOOKER15-2` (p_use 0.923) is the fourth GSW–PHX leg after the GSW17 spread NO, the PHX96 team total and Bridges' *PROT.
- Verdict **CAP_GAME**. The replacement is a *PROT floor on a different game, never a tighter Booker rung.

**E4 — one booster per game.** Both `MINDEN-MIN23` NO (p_use 0.975) and `MINDEN-DEN32` NO (0.970) are spread tails on one game.
- The second is **CAP_BOOSTER_PER_GAME**. Take a booster from another game, for example `KXNHLTEAMTOTAL-26DEC28LAVAN-VAN6` NO (p_use 0.955).

**E5 — X2′ swap with the never-tighter guard (constructed, from test fixtures).**
- Case A: NBA total Over-NO at 251.5, σ 17.7. The book total moves from 224.5 to 232.0, so p_model = Φ(19.5/17.7) = 0.865 < 0.90 → **SWAP to 258.5**, which is farther.
- Case B: strike 260.5, line 225.0, but the Kalshi mid is 0.88. The same-k strike from the line would be 251.5, which is tighter. lsr812 returns `same_game_strike: null` and falls back to another game's booster.
- **CLA-788's prototype returns the tighter 251.5 (defect D4).**

**E6 — NFL total booster distance.** For an NFL game total of 44.5 with σ 13.0:
- An Over-NO at 67.5 is 1.77σ out, Normal p 0.962, but expect ≈ 0.955 (§3.1): **WARN**.
- At 71.5 (2.08σ) it passes cleanly.
- (The live BP-88 floor is NFL Over 58.5+ [V]. At a 44.5 total that is only 1.08σ, and it would fail L7 on p_model.)

**E7 — rung feasibility in dollars.** The 23 passing legs post 2.22x.
- A $5.00 ticket pays $11.10 if every leg hits. Π p_use = 0.296, so the floor estimate of expected payout is $3.29 (eff_floor 0.66).
- Π ask is 0.450, so the posted multiple charges for a 45% win chance against a p_use of 30%. That is the mid-vs-ask tax (CLA-796 [V]: ticket haircut ≈ half-spread) plus the model-below-mid gap on *PROT legs.
- **The 100X file's 98 legs post 236x with Π p_use = 0.00031.** A $5.00 ticket pays $1,181 with a floor expected payout of $0.37 (eff_floor 0.07).
- **L0 marks 100x/250x/500x/1000x infeasible at the 0.90 floor.** The decision on a lower floor is Blaine's.

**E8 — Dabble 16.**
- Take PASS ∪ CAP legs with Dabble-available markets. Keep ≤ 2 per game and 1 per player, and judge each on p_use from the sharp line (Dabble's posted line is only the strike).
- Exactly 16 legs. At a mean p_use of 0.95, P(16/16) = 0.95¹⁶ = 0.44; at 0.966 it is 0.57.
- NHL legs wait for the ~2:30 PM PT goalie reports and NFL legs for inactives. Blaine places the slip himself.

---

## 6. CLA-788 prototype: first execution and defects [M]

`test_lsr812.py` imports `CLA-788_scripts/lsr788_shadow.py` unchanged.
- **Parity:** `booster_p` on 7,152 k = 1.5 total legs (σ from bl788, close total from gl754) equals bl788 `pn` on every leg, max |diff| 2.2×10⁻¹⁶.
- So CLA-788's jq numbers and its Python agree on the totals path.

| # | Defect in `lsr788_shadow.py` | Line | Effect | Fixed in lsr812 |
|---|---|---|---|---|
| D1 | σ keyed by sport only | 29–44 | Total and margin residuals would be pooled (NBA 17.7 vs 14.1) | `WalkForwardSigma(sport, family)` |
| D2 | `booster_p` handles totals only | 47–50 | Margin boosters get no correct cushion | `cushion()` with margin line = −spread |
| D3 | K fixed at 1.5 everywhere | 21, 76 | No NFL-specific distance | L4 (k ≥ 2.0 NFL totals, WARN) |
| **D4** | Swap strike computed from line_now with no "farther" check | 74–78 | **Can return a tighter strike** when mid < floor but the cushion is large (test `test_788_defect_tighter_swap`) | Farther-only guard; else other game |
| **D5** | No *PROT ask ≥ 96c, protected flag or player-NO check | 80–83 | A 93c *PROT leg returns KEEP (test `test_788_defect_prot_not_checked`) | L2, L3 |
| D6 | No width, lead or model-gap check | — | Wide or stale quotes pass | L5, L6, L9 |

`lsr812_shadow.py` passes 11 tests: booster pass/swap, the never-tighter guard, the family σ split, the NFL k warning, the *PROT rules, NCAAB and lead, caps with switch-player, parity, and two defect demonstrations.

---

## 7. Shadow-output schema `cla812.lsr.v1`

One JSON line per leg per re-read, beside `cla788.wf_reread.v1`. It never gates.

```json
{
  "schema": "cla812.lsr.v1", "mode": "shadow", "promotes": false,
  "ticker": "KXNBASPREAD-26DEC28MINDEN-DEN32", "side": "no", "sport": "NBA",
  "leg_type": "spread_no", "game_key": "26DEC28MINDEN",
  "ask_now": 0.98, "bid_now": 0.96, "width_c": 2, "mid_now": 0.97,
  "best_p_now": 0.9863, "p_use": 0.97, "floor": 0.90,
  "sigma_wf": null, "cushion_now_sigma": null, "p_model_now": null,
  "verdict": "CAP", "swap_to": null,
  "tags": ["CAP_BOOSTER_PER_GAME"]
}
```

Ticket-level row (`cla812.rung.v1`): `{rung, floor, leg_cap, passing_legs, reachable_mult, verdict: FEASIBLE|RUNG_INFEASIBLE, eff_floor, sum_ask_gap, width_mix: {w0_1, w2_4}, games, max_legs_per_game}`.

New post-mortem tags: `RUNG_INFEASIBLE`, `WARN_NFL_TOTAL_FAT_TAIL`, `WARN_ASK_ABOVE_P_USE_2_5PCT`, `CAP_BOOSTER_PER_GAME`, `CAP_PLAYER_SWITCH_PLAYER_NOT_RUNG`, `HOLD_LEAD_GT_12H`. Sample output: `CLA-812_scripts/shadow_pool_1155.jsonl`.

---

## 8. Impact on each priority

| Area | Finding | Action |
|---|---|---|
| Protected star floors | Model sets p_use on 74% of NBA *PROT legs (2.7c under mid). Only 6–12% sit at ≥ 96c. Width narrows by about 5 h | L3, L5 HOLD/re-read, L9; switch player at cap |
| Right-tail breakouts | No breakout ladders with outcomes in this data | not tested [U] |
| Tail-total boosters | Normal from the current line is calibrated pooled. NFL totals run −0.7 to −1.2 pp at 1.75–2σ. No σ fix survives walk-forward | L4, L8; no multiplier |
| Spread boosters | NFL margin calibrated from the close; X2a withdrawn | X2′ only |
| Dabble 16 | Leg rules unchanged; ≤ 2 per game; P(16/16) 0.44–0.57 at mean p 0.95–0.966 | §5 E8 |
| Multiplier efficiency | Width tax compounds: 12 legs at 2–4c = 0.88, at ≥ 5c = 0.63. Rungs 100x+ infeasible at 0.90 inside 26 legs | L0, L6, eff_floor |
| Pre-bet / post-mortem | Rung lint shows 98–239-leg rung files with 24–165 sub-floor legs | Run lsr812 lint on every rung file in shadow |

---

## 9. Promotion criteria

1. **Blaine sees it and says yes.** No live code change before that.
2. **L0 (rung feasibility), the L8 never-tighter guard and D1/D2/D5 fixes (integrity):** Blaine's yes, plus 10+ core slates of shadow rows covering ≥ 95% of rung legs with no false BLOCK on a hand-audited sample of 50. No t-stat is required: they enforce standing orders or arithmetic.
3. **L4 (NFL total k ≥ 2.0):** forward only, on 2026 Kalshi NFL game-total NO legs after the seal. The rule needs ≥ 4 Sundays and hit − p_model ≤ −0.5 pp at 1.5–2σ with game-clustered t ≥ 2. To become a price adjustment it needs forward t ≥ 3.
4. **L6 width preference and L9 gap warning:** promote as ranking tie-breakers only after a forward test where tickets built with the preference out-hit (true/ask ratio) tickets built without it, at t ≥ 3 on leg-level hit − ask.
5. **Holdout:** Dec 27+ outcomes stay sealed, and one untouched holdout is kept. Every cell here is in `multiple_testing_ledger.jsonl`.
6. **Never:** no rule may force a tighter rung, drop *PROT, turn Protected Picks off, admit NCAAB to live tickets, or change Dabble's 16-leg count.

**Verdict: REJECT as alpha. KEEP X1′/X2′/X3. ADD L0, the L8 guard and L4 in shadow pending Blaine. WITHDRAW X2a and any σ multiplier.**

---

## 10. Multiple-testing ledger (this brief)

The cumulative count is 4 briefs (CLA-725, 754, 788, 812).

| Family | Cells | Best statistic | Status |
|---|---:|---|---|
| H1 tail shape Normal/ECDF/blend × sport × family × k | 135 | NFL total 2σ −1.17 pp (SE 0.40) | Normal kept; NFL WARN |
| H2 reliability bins, 3 models | 96 | descriptive | Normal ±0.7 pp pooled |
| H3 σ multiplier H1 → H2 | 9 | NCAAF total +0.00009 | null; rejected |
| H4 re-read width × class | 27 | w5+ hit − ask −3.5 pp | mid unbiased |
| H5 re-read lead × class | 24 | max 1.7 SE | null |
| H6 price × width × class | 44 | NBA NO 96+ −1.44 (1.03) | descriptive |
| H7 walk-forward width haircut | 1 | Brier worse | rejected |
| H8 Dec 28 pool drift (prices) | 15 | descriptive | no outcomes |

## 11. Not verified

- Whether a sharp_p from `odds_api_derived_team_total` or `ml_margin_model` is calibrated at 95%+. Pool outcomes are sealed.
- Kalshi's maximum combo leg count outside the placer's late-slate caps.
- NHL Kalshi-under-sharp gap (3–4c at about 28 h) as edge: needs post-seal outcomes.
- NBA/NHL book-total intraday paths for the X2′ swap target (`line_now` is not in the pool; CLA-788 §10 [V]).
- MLB everything. C5 same-game direction rule [H].
- Line numbers in §6 refer to `lsr788_shadow.py` as of 11:11 PT Dec 28 (4,180 bytes).

## 12. Files

All under `research/claude_architect/reports/CLA-812_scripts/` (see `README.md` for check values):
- Analyses: `t1_tail_shape_wf.py`, `t2_reread_quote_quality.py`, `t3_pool_drift_and_rung_lint.py`, `t4_sigma_mult_and_ladder.py`, with outputs `t1_tail_shape.json`, `t1_legs.jsonl`, `t2_quote_quality.json`, `t3_drift.json`, `t3_lint.json`, `t3_lint_legs.jsonl`, `t4.json`.
- Prototype: `lsr812_shadow.py`, `test_lsr812.py` (11 tests OK), `run_pool_shadow.py`, `shadow_pool_1155.jsonl`.
- `multiple_testing_ledger.jsonl`.
