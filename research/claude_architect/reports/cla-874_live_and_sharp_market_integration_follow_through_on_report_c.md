# CLA-874 — Live and sharp-market integration: follow-through on CLA-812 (leg-selection rules: re-read, width, lead time, anchors), pass 3

## Executive summary

1. **Sharp steam is fully handled by re-reading the line. No steam haircut is needed.** On 41,286 booster legs whose strike was set from the open, the current-line Normal is within ±0.8 pp in every steam bucket (largest 1.4 SE). The open-line number overstates by 2.5 pp (totals) and 4.6 pp (margins) after a move of ≥ 0.15σ toward the strike. CLA-812's L8 re-read is confirmed; nothing is added to it. [M]
2. **New: the tail error CLA-812 found in NFL totals is a side effect, not an NFL effect.** Splitting its 68,810 legs by side: NFL **NO Over** tails hit 0.939 against a Normal 0.965 (−2.5 pp, SE 0.65, both date halves negative), while NFL **NO Under** tails hit 0.976 (+1.2 pp). NHL shows the same pattern (−1.8 / +1.2 pp). NBA is symmetric. CLA-812 pooled the two sides, so they partly cancelled. [M]
3. **Replicated on 27 NFL seasons (7,146 scored games, 1999–2026), walk-forward.** NO Over: −0.94 pp, calibration z −4.7, negative in all three eras. NO Under: +1.50 pp, z +10.9. Team totals: −0.74 / +1.02 pp. Margins: symmetric. The Normal's miss rate on the Over side is understated 1.35x at 2σ, 2.0x at 2.5σ and 3.5x at 3σ. [M]
4. **A walk-forward side offset fixes calibration but only the Under side clears t ≥ 3 on Brier.** NO Under: Brier 0.02004 → 0.01982, date-clustered z **6.17** (era z 5.0 / 2.8 / 2.9). Team-total floors: z **4.01**. NO Over: z 2.03 (1.2 / 1.0 / 1.6 by era). So the Over-side correction is a **shadow gate** (minimum distance 2.0σ, negative offset on the model term only); the Under-side result is a **ranking boost in shadow**, never a raise of p_use. [M]
5. **Protected anchors (ask ≥ 96c, width < 5c) are lost to book width, not to anything the pool's news fields saw.** Over 215 pool builds (Dec 26–29, prices only), an NBA anchor survives to the next build 88% of the time at 2–6 h, 82% at 30–120 min and 67% inside 30 min. Of 259 losses, **0** coincided with an injury-label, projected-minutes or model change in the pool (those fields rarely change, so this test has low power); 40% were back one build later. Rule: a width-only loss is a re-quote, an ask loss is a switch of player. [M]
6. **The pool's staleness fields cannot support an injury gate today.** `injury_fetched_at` was absent on every *PROT row on Dec 26–28 (22,307 rows) and, where present on Dec 29, was a median 39 min and p90 115 min old inside two hours of the start. 4,752 pool rows were already in play; 43 of them were labelled pregame. Label changes (49 seen) moved neither the Kalshi mid (≤ 0.3c) nor the model (0.000). [M]
7. **Rung infeasibility is permanent, not a one-build accident.** Applying CLA-812's rules to all 215 builds: a median of 12 legs pass (max 48); the safest 26 post a median 1.40x (max 2.42x; best case 2.84x); **no build reaches 10x**. Compliant supply peaks 06:00–15:00 PT (18–46 legs) and is 0–3 legs after 18:00 PT. [M]
8. **Verdict: REJECT as alpha; ADD a live/sharp layer `lsr874_v1` in shadow.** It adds a trusted-clock and staleness stage, the anchor re-quote rule, the side-aware booster gate and a build window. Nothing changes live code or live tickets before Blaine's yes.

- **Worker:** Claude Architect (Worker 3), 2026-12-30, 1:18–2:10 AM PT. Research, specification and prototype only.
- **Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. NCAAB is a calibration cross-check and stays off live tickets. MLB has no data on disk (off-season) [U].
- **Labels:** **[M]** measured in this run. **[V]** read from an earlier report. **[H]** a design choice of mine. **[U]** not verified.
- **Method note:** `python3` was refused in this runner, so every analysis ran as inline `jq`. The Python port `lsr874_live_shadow.py` is **unexecuted**.
- **Safety:** no SQLite database, `-wal`/`-shm` or protected file was opened. No production file was edited. No order, RFQ, daemon action or git write was made. **No Dec 27+ outcome was read**: Dec 27–29 pool files were used for prices only, and rows at or after the start were excluded from every price-path pass.

---

## 1. What this pass adds

| Open after CLA-812 | This pass |
|---|---|
| Does sharp steam need its own haircut on top of the L8 re-read? | T1: open-strike boosters by steam size and direction, by side (§3.1) |
| Is the NFL total tail fat on both sides? (812 pooled them) | T2: side split, 5 sports; 27-season NFL replication; walk-forward side offset (§3.2) |
| Do team totals, the booster type actually in the pools, share it? | T3: walk-forward team-total tails by side (§3.2) |
| "NHL Kalshi-under-sharp gap" and Kalshi's response to sharp moves | T4: mid vs sharp p and build-to-build lead-lag, 4 days (§3.3) |
| *PROT anchor persistence beyond one day, and what causes a loss | T5: 1,940 anchor transitions by lead, with news attribution (§3.4) |
| Which staleness checks can run on today's pool fields | T6: injury stamp, model age, sharp age, start source, in-play rows (§3.5–3.6) |
| Is rung infeasibility specific to the 11:55 Dec 28 build? | T7: lsr812 lint on all 215 builds, by time of day (§3.7) |
| Does the width tax interact with Kalshi steam? | T8: width × steam on 12,311 tracker legs (§3.8) |

No CLA-725, 754, 788 or 812 table is re-run.

## 2. Data and leakage control

| Source | Rows | Use |
|---|---:|---|
| `CLA-788_scripts/bl788.jsonl` [V] | 55,048 booster legs, strikes from the open | T1 |
| `CLA-812_scripts/t1_legs.jsonl` [V] | 68,810 booster legs, strikes from the close, 5 sports | T2 |
| `CLA-073_scripts/nfl.jsonl` [V] | 7,504 NFL games 1999–2026 (closing total, spread, roof, overtime) | T2 replication |
| `CLA-754_scripts/gl754.jsonl` [V] | 3,891 games, date ≤ Dec 26 | T3 |
| `CLA-725_scripts/legs725.jsonl` [V] | 12,311 tracker legs with last mid ≥ 0.85, Dec 3–26 | T8 |
| `data/prewarm_pool/pool_2026*.json` | 215 builds, Dec 26 19:19 – Dec 29 23:53 PT; 57,016 leg rows | T4–T7, **prices only** |

- **Walk-forward:** σ and every offset use strictly earlier dates. The NFL replication uses an expanding σ after 256 games; offsets are scored only once a key has ≥ 400 earlier legs.
- **Offset:** `Σ(y − p_normal) / (n + 300)` over earlier dates, per (sport, family, side), legs with 1.5 ≤ k ≤ 2.25.
- **Clustering:** by date. z for a Brier gain is `Σ diff / sqrt(Σ_date (Σ diff)²)`.
- **Sides:** "up" = NO on the upper tail (NO Over X, NO team 6+ goals). "dn" = NO on the lower tail, which is the same contract as a YES floor (YES Over a low line).
- **Pool passes:** only rows with a start later than the build time. Consecutive builds are paired when ≤ 45 minutes apart.

---

## 3. Findings

### 3.1 T1 — sharp steam and the booster re-read [M]

Strike set from the open; the "re-read" is the Normal from the closing line. `u` = line move toward the strike, in σ. All 5 sports, k ≥ 1.5.

| Family | Steam bucket | Legs | Hit | p at open | p re-read | Hit − re-read (pp, SE) | Brier re-read / open |
|---|---|---:|---:|---:|---:|---|---|
| total | away ≥ 0.15σ | 4,374 | 0.9698 | 0.9565 | 0.9755 | −0.56 (0.39) | 0.02901 / 0.02930 |
| total | flat | 4,320 | 0.9532 | 0.9569 | 0.9569 | −0.37 (0.48) | 0.04420 / 0.04418 |
| total | toward 0.05–0.15σ | 4,194 | 0.9540 | 0.9565 | 0.9480 | +0.60 (0.50) | 0.04350 / 0.04351 |
| total | **toward ≥ 0.15σ** | 4,374 | **0.9312** | 0.9565 | 0.9234 | +0.77 (0.58) | 0.06283 / 0.06395 |
| margin | away ≥ 0.15σ | 3,777 | 0.9756 | 0.9569 | 0.9770 | −0.13 (0.39) | 0.02359 / 0.02406 |
| margin | flat | 5,034 | 0.9555 | 0.9566 | 0.9566 | −0.11 (0.41) | 0.04219 / 0.04218 |
| margin | toward 0.05–0.15σ | 3,621 | 0.9412 | 0.9567 | 0.9481 | −0.69 (0.52) | 0.05472 / 0.05497 |
| margin | **toward ≥ 0.15σ** | 3,777 | **0.9105** | 0.9569 | 0.9135 | −0.30 (0.67) | 0.07723 / 0.08279 |

- **A stale open-line probability overstates by 2.5 pp (totals) and 4.6 pp (margins) once the line has moved ≥ 0.15σ toward the strike.** The re-read removes it: no bucket is more than 1.4 SE from zero.
- There is no continuation and no reversal. Splitting totals by side and steam direction gives no monotone gradient within a side (NO Over: −0.86 / −1.35 / −0.31 pp for away / flat / toward; NFL NO Over: −2.0 / −5.6 / −2.0). The sign is set by the **side**, which leads to §3.2.
- **Rule consequence:** 0.15σ is the re-read trigger (`STEAM_REREAD`). It is about 2 points on an NFL or NCAAB total, 2.7 on an NBA total and 0.35 goals in the NHL.

### 3.2 T2/T3 — the tail error is a side effect [M]

**Five sports, 2024–26 sample (CLA-812's legs, strikes from the close, k 1.5–2.25 pooled):**

| Sport, family | Side | Legs | Hit | Normal | Hit − Normal (pp, SE) | First / second date half |
|---|---|---:|---:|---:|---|---|
| **NFL total** | **NO Over** | 3,024 | **0.9392** | 0.9645 | **−2.54 (0.65)** | −3.35 / −1.72 |
| NFL total | NO Under | 3,024 | 0.9762 | 0.9645 | +1.17 (0.41) | +1.02 / +1.31 |
| **NHL total** | **NO Over** | 1,084 | 0.9474 | 0.9652 | **−1.78 (1.06)** | −1.80 / −1.75 |
| NHL total | NO Under | 1,084 | 0.9769 | 0.9652 | +1.18 (0.77) | +0.98 / +1.37 |
| NCAAB total | NO Over | 7,824 | 0.9608 | 0.9642 | −0.34 (0.34) | −0.15 / −0.52 |
| NCAAB total | NO Under | 7,824 | 0.9723 | 0.9642 | +0.81 (0.25) | +0.91 / +0.71 |
| NCAAF total | NO Over / Under | 756 each | 0.9709 / 0.9802 | 0.9645 | +0.64 (1.01) / +1.57 (0.62) | — |
| NBA total | NO Over / Under | 1,616 each | 0.9697 / 0.9678 | 0.9647 | +0.50 (0.62) / +0.32 (0.71) | — |
| NFL margin | up / dn | 3,024 each | 0.9597 / 0.9729 | 0.9646 | −0.50 (0.57) / +0.82 (0.47) | — |

NFL NO Over by distance: k 1.5 **0.909** (Normal 0.933); 1.75 **0.931** (0.960); 2.0 **0.948** (0.977); 2.25 **0.968** (0.988).

**NFL replication, 1999–2026, nflverse closing lines, expanding σ (2026: total 13.44, margin 13.20, team total 9.42):**

| Family, side | 1999–2011 | 2012–2023 | 2024–2026 | All: hit vs Normal | Calibration z |
|---|---|---|---|---|---:|
| total, NO Over | −0.96 (0.31) | −0.77 (0.28) | −1.43 (0.59) | 0.9552 vs 0.9646 | **−4.67** |
| total, NO Under | +1.65 (0.18) | +1.22 (0.19) | +1.77 (0.34) | 0.9796 vs 0.9646 | **+10.94** |
| team total, up | −1.20 (0.22) | −0.40 (0.19) | −0.31 (0.34) | 0.9571 vs 0.9645 | −5.33 |
| team total, dn (YES floor) | +1.18 (0.18) | +0.66 (0.19) | +1.82 (0.27) | 0.9706 vs 0.9604 | +7.94 |
| margin, up / dn | −0.66 / −0.27 | −0.31 / +0.23 | −0.11 / +1.08 | 0.9601 / 0.9657 vs 0.9645 | −2.36 / +0.67 |

Cells are hit − Normal in pp (date-clustered SE); 12,764–26,072 legs per era cell before 2024 and 3,192–6,384 after.

NFL total NO Over by distance, games before 2024 (6,450) and 2024+ (798):

| k (σ) | 1.5 | 1.75 | 2.0 | 2.25 | 2.5 | 3.0 |
|---|---:|---:|---:|---:|---:|---:|
| Normal | 0.9331 | 0.9602 | 0.9774 | 0.9877 | 0.9937 | 0.9987 |
| Hit, pre-2024 | 0.9225 | 0.9507 | 0.9696 | 0.9808 | 0.9874 | 0.9955 |
| Hit, 2024+ | 0.9211 | 0.9461 | 0.9612 | 0.9737 | 0.9887 | 0.9975 |
| Miss rate ÷ Normal miss rate, pre-2024 | 1.16 | 1.24 | 1.35 | 1.56 | 2.0 | 3.5 |

- Splits of the NO Over error (k ≤ 2.25): **indoor −1.59 (0.42) vs outdoor −0.71 (0.23)**; by closing total < 41 / 41–46 / > 46: −1.03 / −0.71 / −1.14 (no gradient). **Overtime is 6.2% of games and 14.5% of the 227 misses at 2σ.**
- The 2024–26 figure is −1.4 pp on nflverse closes and −2.5 pp on Odds API closes with a shorter σ history. Both are negative; the size is uncertain by about 1 pp.

**Team totals, five sports, 2024–27 (walk-forward σ: NBA 11.5, NCAAB 10.2, NCAAF 11.4, NFL 8.9, NHL 1.70):**

| Sport | Up (NO team Over): hit − Normal | Dn (YES team Over low line) | Halves, up |
|---|---|---|---|
| NFL | −1.14 (0.40), n 6,048 | +1.16 (0.31), n 5,366 | −1.79 / −0.49 |
| NHL | −1.25 (0.62), n 2,168 | +2.19 (0.74), n 968 | −1.55 / −0.95 |
| NCAAB | −0.37 (0.30) | +0.47 (0.19) | −0.57 / −0.17 |
| NBA | −0.13 (0.62) | +0.43 (0.51) | +0.46 / −0.68 |
| NCAAF | +0.96 (0.69) | +1.14 (0.79) | — |

NHL NO team Over by distance: k 1.5 0.913 (Normal 0.927); 1.75 0.945 (0.959); 2.0 0.961 (0.976); 2.25 0.980 (0.987). The NHL team mean uses margin = 3.6 × (home win probability − 0.5) [H].

**Walk-forward side offset vs the plain Normal:**

| Sample, cell | Legs (dates) | Hit | Normal | Offset p | Brier Normal → offset | z (Brier gain) |
|---|---:|---:|---:|---:|---|---:|
| NFL 1999–2026, total NO Under | 28,577 (1,413) | 0.9796 | 0.9646 | 0.9776 | 0.02004 → 0.01982 | **6.17** |
| NFL 1999–2026, team total dn | 45,047 (1,415) | 0.9706 | 0.9604 | 0.9702 | 0.02833 → 0.02823 | **4.01** |
| NFL 1999–2026, total NO Over | 28,584 (1,413) | 0.9552 | 0.9646 | 0.9557 | 0.04238 → 0.04230 | 2.03 |
| NFL 1999–2026, team total up | 57,504 (1,419) | 0.9571 | 0.9645 | 0.9547 | 0.04057 → 0.04053 | 1.69 |
| NFL 1999–2026, margin up / dn | 28,584 each | 0.9601 / 0.9657 | 0.9645 | 0.9594 / 0.9634 | flat | 0.26 / −1.62 |
| NFL 2024–26 (812 legs), total NO Over | 2,600 (145) | 0.9400 | 0.9645 | 0.9395 | 0.05650 → 0.05598 | 1.51 |
| NHL 2026–27, total NO Over | 652 (22) | 0.9571 | 0.9660 | 0.9517 | 0.04086 → 0.04091 | −0.16 |
| All 5 sports, totals / margins | 24,048 / 22,744 | — | — | — | 0.03352 → 0.03346 / 0.03487 → 0.03492 | 1.47 / −1.77 |

By era, the NFL z values are: NO Under 5.02 / 2.82 / 2.93; team total dn 3.25 / 1.03 / 4.25; NO Over 1.21 / 1.02 / 1.63; team total up 2.95 / −0.41 / −0.24.

**Reading.**
- Scoring is right-skewed in the NFL and NHL. A symmetric Normal **over-claims the NO Over tail and under-claims the NO Under tail**. CLA-812's "NFL totals −1.17 pp at 2σ" was the average of the two.
- The Over-side error is a robust calibration fact (z −4.7 over 27 seasons) but its Brier gain is z 2.0. **It does not meet t ≥ 3 as a price change.** It is used as a conservative gate on the model term only.
- The Under-side offset clears t ≥ 3 in the pooled NFL walk-forward. It would *raise* a probability, so it stays a shadow ranking field. p_use is never raised by it.
- Margins need nothing. CLA-812's withdrawal of X2a stands.
- **The mirror matters for construction:** NO Under a far-low total and YES team Over a low line are the calibrated-or-better booster side. NO Over a far-high total is the side CLA-812's L4 was really about.

### 3.3 T4 — Kalshi mid versus the sharp-derived probability; lead-lag [M, prices only]

Pre-start pool rows with a sharp-derived p, Dec 26–29:

| Sport, leg type | Rows (keys) | Mid | Sharp p | Mid − sharp (c) | Sharp binds (sharp < mid) |
|---|---:|---:|---:|---:|---:|
| NHL spread NO | 2,741 (46) | 0.850 | 0.895 | **−4.48** | 0.2% |
| NHL team-total NO | 2,314 (47) | 0.925 | 0.953 | **−2.74** | 0% |
| NHL team-total YES | 2,214 (39) | 0.850 | 0.878 | **−2.81** | 2% |
| NBA spread NO | 3,147 (205) | 0.964 | 0.980 | −1.63 | 0.7% |
| NBA team-total NO / YES | 1,070 / 1,542 | 0.954 / 0.949 | 0.932 / 0.923 | +2.15 / +2.61 | 99.8% / 99.9% |
| NFL spread NO | 840 (25) | 0.926 | 0.907 | +1.84 | 100% |
| NFL team-total NO / YES | 163 / 403 | 0.968 / 0.975 | 0.966 / 0.972 | +0.12 / +0.22 | 40% / 67% |
| NFL / NBA tail-total NO | 157 (7) / 74 (7) | 0.918 / 0.924 | 0.929 / 0.934 | −1.05 / −0.94 | 0% |

- **Which number is the floor test depends on the sport.** NHL boosters are judged on the Kalshi mid (it sits 2.7–4.5c under the sharp number on every type). NBA team totals and NFL spreads are judged on the sharp number.
- CLA-812 left the NHL gap open. It persists on four days and on both tail sides, so it is not only skew. Whether it is edge needs outcomes, which are sealed [U].

Build-to-build response, 15,233 consecutive pairs:

| | Count | Share |
|---|---:|---:|
| Sharp p moved ≥ 1 pp / ≥ 2 pp | 69 / 9 | 0.45% / 0.06% |
| Kalshi mid moved ≥ 1c / ≥ 2c | 421 / 29 | 2.8% / 0.19% |

When the sharp p moved ≥ 1 pp (mean 1.4 pp), the Kalshi mid moved in the same step by **+0.57c in the NBA (14 events), +0.65c in NCAAF (13), +0.33c in the NFL (3) and −0.01c in the NHL (39)**, and by 0.00c in the next step in every sport. The gap between mid and sharp p does not close over time (slope −0.005 per build).

- At a 15–20 minute cadence a sharp move on a booster is rare, and Kalshi takes about 40% of it at once in the NBA and none in the NHL. **There is no one-build lag to exploit and no lag to fear.** The re-read at submit is sufficient. 69 events is a small sample.

### 3.4 T5 — protected anchors: supply and persistence by lead [M, prices only]

An anchor is a *PROT YES row with ask ≥ 96c and width < 5c.

| NBA *PROT YES, lead | Rows | Anchor | Ask ≥ 96c | Width < 5c | p_use ≥ 0.90 |
|---|---:|---:|---:|---:|---:|
| > 12 h | 2,852 | 4.4% | 11.2% | **42.1%** | 28.0% |
| 6–12 h | 8,552 | 7.6% | 10.3% | 83.5% | 20.2% |
| 2–6 h | 11,673 | 6.5% | 10.0% | 82.3% | 20.2% |
| 30–120 min | 4,826 | 7.5% | 11.0% | 84.1% | 20.8% |
| ≤ 30 min | 1,461 | 7.5% | 14.2% | **69.1%** | 22.3% |

NFL *PROT YES: anchors are 0–2.2% of rows at every lead (3,869 rows); width < 5c on 4% at > 12 h, 25% at 6–12 h and 71–75% inside 6 h.

Next-build outcome for a row that is an anchor now (NBA, 1,906 transitions):

| Lead | n | Still anchor | Lost: width only | Lost: ask −1c tick | Lost: ask with mid −2c or more |
|---|---:|---:|---:|---:|---:|
| > 12 h | 104 | 92.3% | 4.8% | 1.9% | 1.0% |
| 6–12 h | 645 | 89.0% | 9.0% | 2.0% | 0% |
| 2–6 h | 756 | 87.6% | 11.1% | 1.3% | 0% |
| 30–120 min | 352 | 81.5% | 17.3% | 0.6% | 0.6% |
| ≤ 30 min | 49 | 67.3% | 24.5% | 8.2% | 0% |

- **Of 259 lost anchors (all sports), 0 had an injury-label change, 0 a projected-minutes change ≥ 2 and 0 a model change ≥ 1 pp in the same step.** 39.9% of 238 were anchors again one build later.
- Anchor loss is book microstructure. At most 4 of 1,940 transitions were a real down-move (mid −2c or more; this pass rounds a 1.5c fall up, so 4 is an upper bound).
- **Power caveat:** the pool's injury, minutes and model fields changed on only 0.1% of kept transitions, and a leg that drops out of the next build is not seen. The zero shows the pool registered no news at those steps, not that none existed. That is why S3b still orders an injury re-fetch after a real down-move.
- Width is worst far out (> 12 h) and again in the last 30 minutes. **The clean window for anchors is T−12 h to T−30 min.** CLA-812's L5 (HOLD beyond 12 h) is confirmed on four days; the last-30-minutes widening is new.

### 3.5 T6 — what the pool's staleness fields can and cannot do [M]

| Check | Measured | Consequence |
|---|---|---|
| `injury_fetched_at` on *PROT rows | Absent on all 22,307 rows Dec 26–28. Present on 10,668 of 10,926 on Dec 29: median 166 min, p90 403, max 1,411 | A gate that treats a missing stamp as healthy would have passed three full days. **Missing = HOLD** |
| Same, inside 120 min of the start | 2,186 stamped rows: median 39 min, p90 115; 26% older than 60 min | The news window CLA-767 found (T−120 to T−30) [V] is where the stamp is oldest. Re-fetch before submit |
| `model_generated` age | Median 166–855 min by day; inside 120 min: median 42, p90 587 | Model is frozen intraday [V CLA-662]. Telemetry only |
| `sharp_age_min` | 0.0 on 52–56% of sharp rows on Dec 27–29, the rest mostly 5–10 | It is the cache file's age [V CLA-635], not the book's update time. It cannot detect a stale book line |
| `start_source` | Odds API on 50,347 pre-start rows; Kalshi occurrence ("unreliable") on 1,111; none on 505; ESPN schedule on 301 | Untrusted start = BLOCK (CLA-704, CLA-804 [V]) |
| Rows at or past the start | 4,752 rows; 43 labelled pregame (Dec 28) | Recompute lead at submit; never trust `phase` |

### 3.6 Injury labels are not news [M, prices only]

| Status (lead 10 min–12 h) | Rows (keys) | Ask | Mid | Model | Anchor share | Width ≥ 5c |
|---|---:|---:|---:|---:|---:|---:|
| Not listed | 24,413 (870) | 0.890 | 0.873 | 0.846 | 7.0% | 17.5% |
| Active | 2,333 (129) | 0.880 | 0.858 | 0.844 | 1.4% | 44.2% |
| Day-To-Day | 1,172 (58) | 0.896 | 0.880 | 0.864 | **11.3%** | 16.0% |
| Questionable | 155 (19) | 0.874 | 0.853 | 0.884 | **0%** | 32.3% |

- 49 label changes were seen: Day-To-Day → Not listed 30, Not listed → Day-To-Day 11, Questionable → Not listed 6, Day-To-Day → Questionable 2. The Kalshi mid moved by −0.15c to +0.09c at the change, and by ≤ 0.3c over the three builds before and after in the three cells with ≥ 6 events (+0.75c before the two Day-To-Day → Questionable changes). The model p moved by 0.000 in all 49.
- Questionable rows are the one status where the model sits **above** the mid (0.884 vs 0.853): the market discounts and the frozen model does not. None is an anchor, so the 96c rule already keeps them out.
- This agrees with CLA-676 and CLA-708 [V]: the label feed is too slow and too coarse to be an edge. It is a **re-fetch trigger**, not a block. Out and Doubtful stay hard blocks.

### 3.7 T7 — rung feasibility across 215 builds [M, prices only]

Rules applied per build: core sport, lead 10 min–12 h, width < 5c, p_use ≥ 0.90, *PROT YES ask ≥ 96c, no player NO; then caps (≤ 3 legs per game, ≤ 1 booster per game, 1 leg per player), safest first.

| Day, block (PT) | Builds | Pool legs | *PROT in window (ask ≥ 96c) | **Passing legs** | Anchors / boosters | Posted, safest 26 | Best case, 26 | In-play rows |
|---|---:|---:|---|---:|---|---:|---:|---:|
| Dec 27, 06–09 | 4 | 590 | 452 (37) | **46** | 18 / 28 | 1.58x | 2.64x | 0 |
| Dec 27, 09–12 | 12 | 567 | 391 (41) | 43 | 19 / 22 | 1.69x | 2.59x | 46 |
| Dec 27, 12–15 | 12 | 483 | 327 (40) | 35 | 17 / 18 | 1.91x | 2.38x | 36 |
| Dec 27, 15–18 | 13 | 263 | 123 (18) | 11 | 5 / 6 | 1.36x | 1.36x | 71 |
| Dec 27, 18–24 | 24 | 68–78 | 0 | 0 | 0 / 0 | — | — | 30 |
| Dec 28, 06–09 | 4 | 240 | 148 (16) | 20 | 6 / 14 | 2.11x | 2.11x | 0 |
| Dec 28, 09–12 | 12 | 239 | 148 (9) | 19 | 6 / 14 | 2.03x | 2.03x | 0 |
| Dec 28, 12–15 | 12 | 242 | 154 (11) | 18 | 6 / 12 | 1.87x | 1.87x | 6 |
| Dec 28, 15–18 | 12 | 252 | 157 (9) | 13 | 5 / 6 | 1.38x | 1.38x | 45 |
| Dec 28, 18–24 | 24 | 144–248 | 36 → 0 | 2 → 0 | 1 / 1 | 1.03x | 1.03x | 35 |
| Dec 29, 06–09 | 3 | 371 | 263 (25) | 36 | 14 / 22 | 1.88x | 2.73x | 0 |
| Dec 29, 09–12 | 13 | 375 | 270 (24) | 34 | 12 / 22 | 2.00x | 2.73x | 0 |
| Dec 29, 12–15 | 12 | 388 | 281 (24) | 33 | 12 / 21 | 2.02x | 2.67x | 4 |
| Dec 29, 15–18 | 12 | 353 | 195 (18) | 24 | 11 / 13 | 1.92x | 2.03x | 66 |
| Dec 29, 18–24 | 23 | 148–218 | 25 → 0 | 1 | 0 / 1 | 1.02x | 1.02x | 52 |

Cells are block medians. Boosters are spread, team-total and game-total legs. Across all 215 builds: passing legs median 12, max 48; 53 builds had none and 78 had fewer than 6; posted multiple of the safest 26 median 1.40x, max 2.42x; best case (lowest ask first) max **2.84x**; **0 builds reach 10x**. Joint p_use of the safest 26 was 0.34–0.46 in the morning blocks. This lint has no start-source, injury or quote-age stage: 86 passing leg-rows in 45 builds carried an untrusted start and would be blocked by S0a, so the counts are an upper bound.

- **CLA-812's L0 result holds on every build of four days.** A 100x ticket of compliant legs does not exist at any time of day.
- **Timing:** compliant supply is largest 06:00–15:00 PT and is cut by half or more in the 15:00–18:00 block, as early games start and in-play rows appear (45–71 per build).
- Only 6–15% of in-window *PROT rows are at ask ≥ 96c. That rule alone removes about 90% of the protected supply.

### 3.8 T8 — width and Kalshi steam do not interact [M]

12,311 tracker legs, last mid ≥ 0.85; steam = last mid − first mid, threshold a true 2c.

| Width at re-read | Down ≥ 2c: hit − mid (SE) / hit − ask | Flat | Up ≥ 2c |
|---|---|---|---|
| 0–1c | −1.6 (1.8) / −2.1, n 374 | +0.2 (0.6) / −0.3, n 2,250 | +1.1 (0.8) / +0.6, n 1,253 |
| 2–4c | −0.5 (1.6) / −1.8, n 456 | +0.6 (0.5) / −0.7, n 3,994 | 0.0 (0.6) / −1.3, n 3,218 |
| ≥ 5c | +2.1 (5.5) / −1.0, n 41 | −0.4 (2.1) / −3.3, n 292 | −0.5 (1.7) / −3.9, n 433 |

- The mid is unbiased in all nine cells (largest 1.4 SE). The ask overstatement follows width alone, as in CLA-812 §3.3.
- Ex-NCAAB, steam alone gives +0.5 / +0.6 / +0.7 pp vs the mid (down / flat / up). One cell stands out (tight, up ≥ 2c, ex-NCAAB: +3.1 pp, SE 1.2, n 463); it is 1 of 21 cells and was not predicted. **No width × steam rule.**

---

## 4. Rule set `lsr874_v1` — live/sharp layer on `lsr812_v1` (shadow)

### 4.1 Feature definitions

| Feature | Definition |
|---|---|
| `lead_min_now` | (trusted start − submit time) in minutes. Trusted start = earliest of Odds API commence and ESPN schedule. Recomputed at submit, never read from the pool |
| `start_trusted` | `start_source ∈ {odds_api_commence, espn_schedule}` |
| `quote_age_s` | Seconds since the Kalshi book for this leg was read |
| `odds_age_min` | Minutes since the Odds API response was **fetched** (wall clock of the HTTP call). Not `sharp_age_min` |
| `injury_age_min` | Minutes since `injury_fetched_at`. Null stamp = unknown = not healthy |
| `mid_now`, `width_c`, `p_use` | As CLA-812 §4.1: p_use = min(mid, best_p, p_model for boosters) |
| `steam_sigma` | \|line_now − line_at_build\| / σ_wf[sport, family] |
| `side` | up = NO on the upper tail; dn = NO on the lower tail or a YES floor on a total or team total |
| `side_offset_wf[sport, family, side]` | Σ(y − p_normal)/(n + 300) over strictly earlier dates, k 1.5–2.25. Current values: NFL total up −0.0094, dn +0.0150; NFL team total up −0.0074, dn +0.0102; NHL total up −0.014, dn +0.009; NHL team total up −0.011, dn +0.017; NCAAB total up −0.003, dn +0.008; all others 0 |
| `p_model_now` | Φ(cushion_now_sigma) + **min(0, side_offset)**. Enters p_use |
| `p_model_side` | Φ(cushion_now_sigma) + side_offset. Shadow ranking field only |
| `anchor_now`, `anchor_prev` | *PROT YES with ask ≥ 0.96 and width < 5c, at this read and at the previous build |
| `mid_drop_c2` | round(200 × (mid_now − mid_prev)); ≤ −4 is a true 2c fall (avoids the half-cent rounding trap of CLA-680/718 [V]) |

### 4.2 Timing

| Window | Action | Evidence |
|---|---|---|
| Lead > 12 h | Screen only. HOLD every leg | §3.4: width < 5c on 42% of NBA and 4% of NFL *PROT rows |
| Game day 06:00–15:00 PT | Build and rank the pool | §3.7: 18–46 passing legs vs 0–3 after 18:00 |
| T−12 h to T−30 min | Placement window. Re-read every leg ≤ 15 s before submit | §3.4 keep rate 82–92% per build; CLA-812 §3.3 no lead effect [V] |
| NHL legs | Not before the goalie reports, about 2:30 PM PT | Standing order |
| T−30 to T−10 min | Allowed, but expect re-quotes; do not start a new ticket here | §3.4: width < 5c falls to 69%, anchor keep to 67% |
| < T−10 min or started | BLOCK. A live wave needs Blaine's explicit request; even then never in the first 25% of a game and only on tight books | CLA-868, CLA-700 [V] |

### 4.3 Stages, in order

| ID | Check | Threshold | Verdict | Evidence | Class |
|---|---|---|---|---|---|
| S0a | Trusted start | `start_trusted` false | BLOCK_START_UNVERIFIED | §3.5: 1,616 untrusted pre-start rows | integrity |
| S0b | Phase at submit | `lead_min_now` ≤ 0, whatever `phase` says | BLOCK_INPLAY | §3.5: 43 false-pregame rows | integrity |
| S0c | Lead | < 10 min BLOCK; > 720 min HOLD | — | CLA-812 L5 | integrity |
| L1–L2 | Sport, *PROT, player NO | As CLA-812. Protection read from the series suffix, not a ticker substring | BLOCK | Standing orders; Protas trap [V CLA-712] | integrity |
| S1a | Quote age | > 15 s | REQUOTE | CLA-812 §4.1 | integrity |
| S1b | Odds fetch age (sharp-priced legs) | null or > 10 min | HOLD_ODDS_REFETCH | §3.5: cache age is not book age | integrity |
| S1c | Injury fetch age (player props) | null, or > 30 min when lead ≤ 120 min, or > 120 min otherwise | HOLD_INJURY_REFETCH | §3.5: null on 3 of 4 days; p90 115 min near the start | integrity |
| S2a | Status Out / Doubtful | — | BLOCK_INJURY_OUT | Standing practice | integrity |
| S2b | Status Questionable / Day-To-Day, or a label change since the last build | Not fetched inside the S1c limit | HOLD_INJURY_REFETCH; after a fresh unchanged fetch, tag WARN_STATUS_LISTED and judge on price | §3.6: labels move neither mid nor model | shadow |
| L3 | *PROT price | ask ≥ 0.96 | else S3 | CLA-276/296 [V] | integrity |
| **S3a** | **Anchor lost on width only** (ask still ≥ 0.96, width ≥ 5c, anchor at last build) | up to 2 re-reads | WAIT_REQUOTE, then SWITCH_PLAYER | §3.4: 40% revert; 0 of 259 news-linked | **new**, shadow |
| **S3b** | **Anchor lost on ask** | `mid_drop_c2` ≤ −4: tag STEAM_AGAINST and HOLD_INJURY_REFETCH | SWITCH_PLAYER (a safer rung of the same player is allowed; **never a tighter rung**) | §3.4: 4 of 1,940; standing order | **new**, shadow |
| L6 | Width (non-anchor legs) | ≥ 5c | BLOCK_WIDTH | CLA-812 §3.3; §3.8 no steam interaction | integrity |
| **S4a** | **Steam re-read (boosters)** | `steam_sigma` ≥ 0.15 | Tag STEAM_REREAD; recompute cushion from line_now. No haircut | §3.1 | **new**, integrity |
| **S4b** | **Side-aware model** | `p_model_now` as §4.1 | Enters p_use | §3.2: Over side z −4.7 (calibration) | **new**, shadow |
| **S4c** | **Minimum distance by side** (replaces CLA-812 L4) | NFL and NHL total and team-total **up** side: cushion ≥ 2.0σ. Every other booster: ≥ 1.5σ | WARN_MIN_K_SIDE | §3.2: NFL NO Over hits 0.961–0.970 at 2σ, 0.946–0.951 at 1.75σ | **new**, shadow |
| L7 | Floor | p_use ≥ floor (0.90, or Blaine's floor) | else L8 for boosters, BLOCK otherwise | CLA-788 X1′ | integrity |
| L8 | Booster swap | Same-k strike from line_now only if farther than the current strike; else another game | SWAP | CLA-812 | integrity |
| L9 | Ask above p_use | ln(ask/p_use) > 0.025 | WARN | CLA-812 | shadow |

**Ranking ("boost") inside the passing set, shadow only.** Order by p_use, then: (1) prefer the dn side of an NFL or NHL total or team total over the up side at equal p_use (`p_model_side` is 1.0–1.5 pp higher and the walk-forward gain is z 4–6); (2) prefer width 0–1c over 2–4c; (3) prefer an anchor that has held for ≥ 2 consecutive builds. No boost ever raises p_use or admits a leg that failed a stage.

### 4.4 Caps and ladder

Unchanged from CLA-812 §4.3–4.4: ≤ 3 legs per game, ≤ 1 booster per game, 1 leg per player (**at the cap switch player, never a tighter rung**), a leg in ≤ 2 tickets per wave, Dabble exactly 16 legs with ≤ 2 per game. **L0 stays first:** if the safest N passing legs post less than the rung, return `RUNG_INFEASIBLE` with the reachable multiple. Never lower the floor, drop *PROT, add NCAAB or add in-play legs to reach a rung.

### 4.5 Pseudocode (as in `lsr874_live_shadow.py`, unexecuted)

```
for leg in pool at submit time:
    lead = trusted_start - now                         # never the pool's phase or lead
    if not start_trusted:            BLOCK_START_UNVERIFIED
    if lead <= 0:                    BLOCK_INPLAY
    if lead < 10:                    BLOCK_LEAD_LT_10M
    if lead > 720:                   HOLD_LEAD_GT_12H
    lsr812 L1-L2 (sport, *PROT by series suffix, no player NO)
    if quote_age_s > 15:             REQUOTE
    if sharp-priced and (odds_age is None or odds_age > 10):          HOLD_ODDS_REFETCH
    if player prop and (inj_age is None or inj_age > (30 if lead <= 120 else 120)):
                                     HOLD_INJURY_REFETCH
    if status in {Out, Doubtful}:    BLOCK_INJURY_OUT
    if status listed or changed:     tag WARN_STATUS_LISTED            # fresh fetch already required
    if *PROT YES:
        if ask >= .96 and width < 5: anchor
        elif ask >= .96 and anchor_prev and rereads < 2:               WAIT_REQUOTE
        elif ask < .96 and anchor_prev and mid_drop_c2 <= -4:          STEAM_AGAINST -> HOLD_INJURY_REFETCH -> SWITCH_PLAYER
        else:                                                          SWITCH_PLAYER
    elif width >= 5:                 BLOCK_WIDTH
    if booster:
        if |line_now - line_build| / sigma >= .15: tag STEAM_REREAD
        c = cushion(side, strike, line_now, sigma)
        p_model = clip(Phi(c) + min(0, side_offset[sport, family, side]))
        if c < min_k[sport, family, side]: tag WARN_MIN_K_SIDE
    p_use = min(mid, best_p?, p_model?)
    if p_use < floor: SWAP (never tighter) if booster else BLOCK
apply caps by p_use desc (game <= 3, booster/game <= 1, player 1 -> switch player)
rank passing legs: p_use, then dn side, then width, then anchor age
for R in (100, 250, 500, 1000): RUNG_INFEASIBLE if 1/prod(ask of safest N) < R
```

---

## 5. Worked examples (constructed or prices only; no bet implied)

**E1 — NFL game total, side-aware.** Total 44.5, σ 13.44.
- NO Over 71.5: cushion 2.01σ. Normal 0.978; side-adjusted **0.968**; measured 0.970 before 2024 and 0.961 since. Clears the 2.0σ minimum.
- NO Over 67.5: cushion 1.71σ. Normal 0.956; adjusted 0.947; **WARN_MIN_K_SIDE**. It still clears a 0.90 floor, so the tag is shadow only.
- Mirror, YES Over 24.5: cushion 1.49σ. Normal 0.932 enters p_use unchanged; `p_model_side` is 0.947. Measured hit on this side is 1.5 pp above the Normal.

**E2 — steam re-read.** NBA total, NO Over 251.5, built at 224.5, σ 17.7: cushion 1.53σ, p 0.936.
- Line steams to 228.5 (0.23σ ≥ 0.15σ): **STEAM_REREAD**. Cushion 1.30σ, p 0.903. Still above 0.90: keep, with p_use = min(mid, 0.903).
- Line at 229.5: cushion 1.24σ, p 0.893 < 0.90: **SWAP**. Same-k strike from the new line is 256.5, farther than 251.5, so it is allowed. If the Kalshi ladder has no 256.5, take another game's booster.

**E3 — width flicker on an anchor.** A *PROT floor quoted 98/95 becomes 98/92 at the next read. Ask is still ≥ 96c: **WAIT_REQUOTE**. If it is still wide after two re-reads, **SWITCH_PLAYER**.

**E4 — real down-move on an anchor.** 97/94 becomes 94/91 (mid −3c): **STEAM_AGAINST**, injury re-fetch, then **SWITCH_PLAYER**. Do not take the same player's tighter rung to recover the price.

**E5 — stale injury stamp.** A *PROT leg 100 minutes before the start with a stamp 115 minutes old (the Dec 29 p90): **HOLD_INJURY_REFETCH**. After a fetch 2 minutes old reading "Not listed": PASS.

**E6 — false pregame.** A row with `phase: pregame`, start 20:10 UTC, submit at 20:25 UTC: lead −15 minutes: **BLOCK_INPLAY**.

**E7 — rung feasibility in dollars (Dec 29, 09–12 PT block medians).** 34 legs pass; the safest 26 post 2.00x with joint p_use 0.338.
- A $5.00 ticket pays $10.00 if every leg hits. The floor estimate of expected payout is $5.00 × 2.00 × 0.338 = **$3.38** (eff_floor 0.68).
- The 100x rung returns `RUNG_INFEASIBLE` (reachable 2.00x; best case 2.73x).

**E8 — Dabble 16.** Take passing and capped legs with a Dabble market, ≤ 2 per game, 1 per player, exactly 16. Finalise NHL legs after the goalie reports. As arithmetic only [H]: sixteen independent legs at 0.955 give 0.48; at 0.980 they give 0.72. Side choice on game-line tails is worth more than any steam signal measured here.

---

## 6. Shadow-output schema `cla874.live_lsr.v1`

One JSON line per leg per re-read, beside `cla812.lsr.v1`. It never gates.

```json
{
  "schema": "cla874.live_lsr.v1", "mode": "shadow", "promotes": false,
  "ticker": "KXNFLTOTAL-27JAN03BUFNYJ-T71", "side": "no", "sport": "NFL",
  "leg_type": "tail_total_no", "family": "total", "tail_side": "up",
  "game_key": "27JAN03BUFNYJ", "player": null,
  "ask_now": 0.97, "bid_now": 0.95, "width_c": 2, "mid_now": 0.96,
  "best_p_now": 0.975, "line_build": 44.5, "line_now": 44.5, "steam_sigma": 0.0,
  "sigma_wf": 13.44, "cushion_now_sigma": 2.01, "min_k": 2.0,
  "p_normal": 0.9777, "side_offset": -0.0094, "p_model_now": 0.9683, "p_model_side": 0.9683,
  "p_use": 0.96, "floor": 0.90,
  "lead_min_now": 185, "start_source": "odds_api_commence", "phase_now": "pregame",
  "quote_age_s": 6, "odds_age_min": 3.2,
  "injury_status": null, "injury_age_min": null,
  "anchor_now": null, "anchor_prev": null, "rereads": 0,
  "verdict": "PASS", "swap_to": null, "tags": []
}
```

Ticket row `cla874.rung.v1`: the CLA-812 rung row plus `build_block_pt`, `inplay_rows_in_pool`, `hold_injury_refetch`, `wait_requote`, `steam_reread`, `warn_min_k_side`.

Post-mortem tags added: `BLOCK_START_UNVERIFIED`, `BLOCK_INPLAY`, `HOLD_ODDS_REFETCH`, `HOLD_INJURY_REFETCH`, `WARN_STATUS_LISTED`, `WAIT_REQUOTE`, `STEAM_AGAINST`, `STEAM_REREAD`, `WARN_MIN_K_SIDE`, `SWITCH_PLAYER`. A missed leg carries its tags, its `tail_side` and its `side_offset`, so the side table updates itself after each graded slate.

---

## 7. Impact on each priority

| Area | Finding | Action |
|---|---|---|
| Protected star floors | Anchors are 6–8% of NBA *PROT rows; loss is width flicker, never news; clean window T−12 h to T−30 min | S3a/S3b, S1c, timing table |
| Right-tail breakouts | Scoring tails are right-skewed in the NFL and NHL, so the breakout side is under-priced by a Normal. No breakout ladder with outcomes was available | S4b/S4c guard the NO side; YES breakout legs not tested [U] |
| Tail-total and spread boosters | NO Over over-claimed (NFL −0.9 to −2.5 pp, NHL −1.3 to −1.8); NO Under and team-total floors under-claimed; margins symmetric; steam absorbed by the re-read | S4a–S4c, side ranking |
| Dabble 16 | Same leg rules; prefer floor-side game-line legs; finalise after reports | §5 E8 |
| Multiplier efficiency | Width tax unchanged and independent of steam; safest 26 post 1.4–2.4x all day; rungs ≥ 10x never reachable | L0, L6, build window |
| Pre-bet audit | Injury stamp missing on 3 of 4 days; 4,752 in-play pool rows; cache age is not book age | S0–S1 fail closed |
| Post-mortem | Side and anchor-loss type explain misses that steam does not | New tags, self-updating side table |

## 8. Promotion criteria

1. **Blaine sees it and says yes.** No live code or live ticket changes before that.
2. **S0, S1 and S4a (integrity):** Blaine's yes, plus 10 core slates of shadow rows covering ≥ 95% of pool legs, with no false BLOCK or HOLD in a hand-audited sample of 50 and the injury stamp present on ≥ 99% of *PROT rows. No t-stat is required: they enforce the clock, the data's age and a re-read.
3. **S4b/S4c (Over-side gate):** forward only, on graded Kalshi NFL and NHL NO Over and NO team-Over legs after the seal. Needs ≥ 150 legs over ≥ 6 slates per sport with hit − Normal ≤ −0.5 pp and date-clustered t ≤ −2 to stay as a gate; **t ≥ 3 on the Brier gain against min(mid, Normal)** to become a price term.
4. **Under-side ranking boost:** paper-test on single contracts first. Promote as a tie-breaker only if floor-side legs out-hit their **Kalshi mid** (not the Normal) at forward t ≥ 3. The z 6.2 here is against a book-line Normal, not against Kalshi prices.
5. **S3a/S3b (anchor re-quote):** 10 slates of shadow rows; WAIT_REQUOTE must recover an anchor in ≥ 30% of cases with no rise in the miss rate of recovered anchors versus never-lost anchors (one-sided test, t > −2).
6. **Holdout:** Dec 27+ outcomes stay sealed; one untouched holdout is kept; every cell is in `multiple_testing_ledger.jsonl`.
7. **Never:** no rule may force a tighter rung, drop *PROT, turn Protected Picks off, admit NCAAB or an in-play leg to a pregame ticket, lower a floor to reach a rung, or change Dabble's 16-leg count.

**Verdict: REJECT as alpha. KEEP lsr812 L0–L9. ADD S0–S4 in shadow pending Blaine. REPLACE L4 (NFL total k ≥ 2.0 on both sides) with S4c (2.0σ on the Over side of NFL and NHL totals and team totals; 1.5σ elsewhere).**

## 9. Multiple-testing ledger (this brief)

Cumulative: 5 briefs (CLA-725, 754, 788, 812, 874).

| Family | Cells | Best statistic | Status |
|---|---:|---|---|
| H1 steam bucket × family, open strikes | 10 | total away ≥ 0.15σ −0.56 pp (0.39) | null; re-read absorbs |
| H2 total side × sport × k | 40 | NFL up k 2.0 −2.89 pp (0.69) | side skew found |
| H3 side × steam × sport | 24 | no gradient within side | null |
| H4 side halves and ECDF, 5 sports | 18 | NFL total up −2.54 (0.65) | descriptive |
| H5 walk-forward side offset, 5 sports | 24 | NFL total up z 1.51 | below 3; shadow |
| H6 team-total side × sport × k | 34 | NFL dn +1.16 (0.31) | shadow |
| H7 pool build feasibility | 215 builds | best case 2.84x | descriptive |
| H8 anchor persistence by lead | 9 | keep 67–92% | descriptive |
| H9 anchor-loss attribution | 3 | 0 of 259 | descriptive |
| H10 sharp–Kalshi lead-lag | 4 | 69 events | descriptive |
| H11 injury label changes | 4 | \|Δmid\| ≤ 0.3c | descriptive |
| H12 width × steam | 21 | tight up ≥ 2c ex-NCAAB +3.1 (1.2) | null |
| H13 NFL 1999–2026 era × family × side | 18 | total dn z +10.9; up z −4.7 | replicated in 3 eras |
| H14 NFL total up by k × era | 12 | pre-2024 k 2.0 −0.77 (0.21) | descriptive |
| H15 roof, total level, overtime | 6 | indoor −1.59 (0.42) | descriptive |
| H16 walk-forward side offset, long NFL | 18 | total dn z 6.17; team total dn 4.01; total up 2.03 | dn passes t ≥ 3 vs Normal; up does not |

## 10. Not verified

- **Whether the Kalshi mid already prices the skew.** p_use is min(mid, model), so the Over-side offset only matters where the model binds. Booster outcomes at Kalshi prices are sealed.
- NHL offsets rest on 271 games of one season, and the NHL team mean uses a win-probability approximation [H]. A multi-season NHL closing-total file was not found.
- The size of the current NFL Over-side error (−0.9 to −2.5 pp depending on closing-line source and σ history).
- The Odds API book-level update time. Only the cache age is in the pool, so S1b needs the fetch stamp to be logged.
- Pool cadence is 15–20 minutes; anything faster is invisible here. Injury labels were on disk for three days only.
- Halftime and in-game re-pricing of boosters was not re-tested; CLA-617, 655 and 687 cover it [V]. NFL has only 80 games with half scores on disk.
- MLB everything. The Python port (379 lines) and its 15 tests are unexecuted.
- Under S1c every *PROT leg would HOLD on a pool like Dec 26–28, where the injury stamp is not written. That is the intended fail-closed behaviour, and it is why promotion step 2 requires the stamp first.
- The first run of the per-build lint missed game-total legs in the booster cap and one probability-source value (`model+sharp`); §3.7 reports the corrected run.

## 11. Files

All under `research/claude_architect/reports/CLA-874_scripts/` (programs and check values in `README.md`):
- Extracts: `pool874.jsonl` (57,016 pool leg rows, prices only), `pl874.jsonl` (derived lead, width, ages), `builds874.jsonl` (215 per-build lint rows), `wf_side874.json` (walk-forward side offset, 5 sports), `nflwf874.jsonl` (309,357 NFL walk-forward legs, 1999–2026).
- Prototype: `lsr874_live_shadow.py`, `test_lsr874_live_shadow.py` (both unexecuted).
- `multiple_testing_ledger.jsonl`.
