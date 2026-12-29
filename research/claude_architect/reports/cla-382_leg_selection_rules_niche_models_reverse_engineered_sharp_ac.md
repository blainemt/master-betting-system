# CLA-382 — Leg-selection rules: niche models and reverse-engineered sharp accounts

Author: Claude Architect (Worker 5). Written 2026-12-27, 20:50–21:35 PT.
Reference: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "Niche Models & Reverse-Engineered Sharp Accounts" (sub-headings "Reverse-engineered top traders" and "Niche open models / repos").
Builds on: CLA-194 (sharp-account recipes), CLA-195 (top-trader rules), CLA-196 (niche repos), CLA-284/285 (sportsbook prop join, trader shadow), CLA-286 (niche-repo shadow fields), and the leg-rule briefs CLA-356 to CLA-378.
Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research, specification and shadow prototype only. No bet, RFQ, database, production file, daemon or git action. No result from a game on or after Dec 27, 2026 was opened.

---

## 1. Rule card

Five earlier briefs tested every claim in this section of the gap audit as a probability model or a buy signal, and rejected all of them. This brief turns those verdicts, plus nine new walk-forward passes on the live-eligible universe, into rules a ticket builder can follow. Each rule is **STANDING** (already in force, re-confirmed here), **PROPOSED** (needs Blaine's yes before it affects a live ticket) or **SHADOW** (log only, no effect on any decision).

| # | Rule | Status | Evidence (this report unless cited) |
|---|---|---|---|
| A1 | **Leg probability = the mid of a tight two-sided Kalshi quote.** Not the production `cal_p`, not a sportsbook number, not an isotonic model | STANDING | Live-eligible NBA/NHL legs at 85c+: hit 90.1% against a 89.9% mid (+0.25 pp, SE 0.34, 7,634 legs, 19 dates). Brier: mid 0.08763, ask 0.08767, `cal_p` 0.08760; on the latest fold `cal_p` is worse than the mid (0.08992 against 0.08966) |
| A2 | Admit on `p_leg ≥` Blaine's floor (default 0.85) and width ≤ 5c | STANDING | Bands 85–97c are calibrated within 0.5 pp of the mid (§3.2) |
| V1 | Veto any ask ≥ 98c | STANDING | 98–99c legs hit 94.9% against a 97.0% mid (−2.1 pp, SE 0.87, 292 legs); multiplier efficiency κ falls to 0.33 |
| V2 | Veto `*PROT` YES under 96c; veto any standard YES player prop (swap to its `*PROT` twin) | STANDING | Tickets holding a sub-96c `*PROT` leg won 0 of 54 against 1.82 expected at the ask (§3.8) |
| V3 | Veto NCAAB on Kalshi tickets; veto any non-core sport | STANDING | Standing order |
| V4 | **Never admit or up-rank a leg because a model or a sportsbook shows "edge"** (Swisstony 3 pp gap, edge-nba isotonic EV, OctagonAI edge gate) | STANDING (re-confirmed) | Production `cal_p` sits within 2c of the ask on 97.8% of live-eligible 85c+ legs, so an EV gate almost never fires; where it does, the earlier window's +5.7 pp did not recur (no such legs after Dec 19). Book gap on NBA props: +1.2 pp (SE 6.6) on 30 legs (CLA-285) |
| V5 | **Never auto-block a category on its realized record** (ryanfrigo) | STANDING (re-confirmed) | Cells whose earlier record was 3+ pp under the ask then ran −0.67 pp (SE 1.15, 628 legs); cells with an earlier record 3+ pp *over* ran −2.17 (SE 3.9). No ordering (§3.5) |
| V6 | Book numbers are usable only if stamped **before** the decision | STANDING (CLA-285 `tt_book_asof`) | Every close-stamped "book agrees" lead vanished once the earlier line was used (NCAAB tails +4.2 → −0.1 pp) |
| R1 | **Rank admitted legs by κ = ln(ask)/ln(p_leg), highest first; break ties by p_leg** | PROPOSED | Dec 27 pool, one leg per player: κ ranking reaches 100x in 46 legs with P(win) 0.74% against 84 legs and 0.41% under mid ranking; same pattern at 250x, 500x, 1000x (§6). The mid stays calibrated in every κ bucket (§3.7) |
| C1 | One leg per player per ticket; if that player's safest rung is at its exposure cap, switch players, never tighten | STANDING | Same-entity double misses 3.8x (CLA-362) |
| C2 | Game share ≤ 25% of a ticket's legs; at most 2 line/total legs per game | PROPOSED | Price, not accuracy: game share above 25% costs 0.43 in log fill (CLA-372); line legs correlate 0.10–0.17 (CLA-374) |
| C3 | At most 1 `NEW_CATEGORY` leg (sport-and-class cell with under 30 earlier placed legs) per ticket | PROPOSED | Placed non-NCAAB legs at 85c+: new-category −1.66 pp (SE 1.14, 391 legs) against +0.08 (SE 0.48, 4,471) |
| C4 | Flat dollar stakes per ticket at Blaine's requested amount; no conviction or Kelly sizing | STANDING | Model 3+ pp over the ask was the weakest bucket (CLA-195); top 5% of tickets by stake won 0 of 15 (CLA-194) |
| D1 | Dabble: exactly 16 legs ranked by no-vig implied probability (or the equivalent Kalshi mid); one per player; at most 2 per game; never ranked by model edge | STANDING + PROPOSED caps | Model 3+ pp above implied: 86 Dabble legs hit 51.2% against 71.5% implied (CLA-194); top-16 by price beat top-16 by model, 98.0% against 95.0% leg hit (CLA-196) |
| S1 | `MODEL_DISAGREE`: `cal_p` 2c+ under the ask | SHADOW | −7.7 pp against the mid (SE 4.1, 107 legs); −12.2 on Dec 3–19, −1.0 on Dec 20–26 |
| S2 | `RISE_SINCE_OPEN`: mid rose 1–2c since the first quote | SHADOW | −0.96 pp against the last mid (SE 0.41, 2,947 legs), same sign in both halves |
| S3 | `BOOK_DISAGREE_ASOF`: as-of book ≤ ask − 3 pp | SHADOW | −3.2 pp (SE 3.4, 32 legs at 90c+, CLA-285, close-stamped) |
| P1 | Post-mortem: grade every leg against the entry ask and the last pre-game mid (CLV) | STANDING (post-mortem only) | Legs whose mid fell 3c+ after entry hit 5.35 pp under the entry ask but exactly at the last mid (−0.01, SE 1.9) |

Nothing in this report is promoted. Protected Picks stays on for every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, a capped safer ceiling rung is replaced by a different player and never by a tighter rung, and stakes are stated in dollars.

---

## 2. What the topic contains and what is already settled

### 2.1 The two sub-sections

| Source | Claimed mechanic | Earlier verdict |
|---|---|---|
| "88M" Polymarket wallet (tennis and soccer, out of scope) | Enter at 50–70c; never below 30c; taker probe then a cascade of resting orders; top 5% of fills hold 51.5% of capital | Band rule flips sign by sport and window; under-30c already satisfied (12 of 7,670 placed legs); conviction stakes rejected; probe-then-maker not testable (CLA-195) |
| Swisstony (Polymarket sports) | Devigged sportsbook − market price > 3 pp; hold to settlement; fractional Kelly | Rejected on NCAAB game lines (legs hit 2.8–4.2 pp under the ask; CLA-195) and on NBA props (+1.2 pp, SE 6.6; CLA-285) |
| Kalshi aggregate flow (Becker, CEPR) | Makers beat takers by about 2.2 pp; makers buying NO do better | Side offset learned on earlier dates loses to the mid (CLA-195); filled maker legs hit 1.8 pp under unfilled ones but equal at the mid (CLA-194) |
| edge-nba, edge-models | Isotonic calibration plus EV selection | Isotonic adds no sharpness (Brier +0.0028 against the mid, z 3.7); EV-selected legs at 90c+ hit 4.1 pp under the ask (CLA-196) |
| SharpLab | CLV tracking, line shopping | Valid post-mortem measure, not a pre-bet signal (CLA-196) |
| ryanfrigo Kalshi bot | Forward-only evidence gate; category auto-block | Auto-block anti-predictive (+1.5 pp after blocking; CLA-196) |
| OctagonAI CLI | Edge gate, half-Kelly, 5-gate risk engine | Half-Kelly on EV legs lost $1,137 on $65,450 staked in replay (CLA-196) |
| Homerun, ayan-goel | L2 replay, shadow fills | Not a leg-probability model; the shadow-fill replay is in CLA-194 |

### 2.2 What this brief adds

The earlier tests pooled NCAAB with NBA and NHL. NCAAB is excluded from live tickets, and it made up 44% of the tracked panel (11,919 of 26,977 legs). This brief re-runs the key tests on the **live-eligible universe only** (NBA and NHL tracked legs; non-NCAAB placed legs), adds four tests none of the earlier briefs ran (auto-block walk-forward on placed legs, mid-move buckets by half, κ-bucket calibration, ticket outcomes by flag content), and builds the worked ladders from the Dec 27 candidate pool.

---

## 3. New walk-forward results

### 3.1 Data and method

| Panel | File | Rows used | Dates |
|---|---|---:|---|
| Tracked Kalshi legs, last pre-game quote, live-eligible (NBA 6,539, NHL 1,095), tight (≤5c), ask 85c to under 100c | `CLA-286_scripts/s4_trk_flags.jsonl` | 7,634 | Dec 3–26 (19 slates) |
| Placed ticket legs, NCAAB excluded | `CLA-286_scripts/s2_wf_placed.jsonl` | 7,341 (4,862 at 85c+) | Sep–Dec 26 |
| Graded tickets | `CLA-286_scripts/s5_ticket_replay.jsonl` | 339 | Sep–Dec 26 |
| Dec 27 candidate legs, pre-game quotes only | `CLA-286_scripts/shadow_legs_2026-12-27.jsonl` | 1,310 (1,310 non-NCAAB) | Dec 27 |

The tracked panel holds no NFL, NCAAF or MLB legs; those sports appear only in the placed-leg panel. Python is refused in this runner, so every number comes from single-line `jq` programs saved in `CLA-382_scripts/README.md`. Standard errors are clustered by slate date with the G/(G−1) factor. Folds: F1 Dec 3–12, F2 Dec 13–19, F3 Dec 20–26; halves H1 Dec 3–19, H2 Dec 20–26. Every feature uses only quotes and records dated before the leg's slate; outcomes are read only to score.

### 3.2 Is the mid the right leg probability? (A1, A2)

| Fold | Legs | Dates | Hit % | Ask % | Mid % | Hit − mid, pp (SE) | Brier mid | Brier ask | Brier `cal_p` |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| F1 Dec 3–12 | 3,481 | 10 | 89.9 | 90.5 | 89.7 | +0.16 (0.56) | 0.09028 | 0.09029 | 0.09019 |
| F2 Dec 13–19 | 1,760 | 4 | 91.1 | 91.0 | 90.1 | +1.03 (0.38) | 0.07961 | 0.07951 | 0.07932 |
| F3 Dec 20–26 | 2,393 | 5 | 89.8 | 91.0 | 90.0 | −0.21 (0.63) | 0.08966 | 0.08986 | 0.08992 |
| All | 7,634 | 19 | 90.1 | 90.8 | 89.9 | +0.25 (0.34) | 0.08763 | 0.08767 | 0.08760 |

The ask overstates the hit rate by 0.7 pp; the mid is within noise in every fold. The production `cal_p` ties the mid (it is price-anchored) and loses on the latest fold. **A1 stands: price the leg at the mid.**

Calibration by ask band (all live-eligible classes; κ here is mean ln(ask) divided by ln(hit rate), the share of the true log-probability cost that is paid back as multiplier):

| Ask band | Legs | Dates | Hit % | Ask % | Mid % | Hit − mid (SE) | Hit − ask | κ |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| 85–89c | 3,080 | 19 | 86.4 | 87.1 | 86.2 | +0.20 (0.70) | −0.6 | 0.950 |
| 90–93c | 2,576 | 19 | 91.1 | 91.4 | 90.6 | +0.50 (0.47) | −0.3 | 0.959 |
| 94–95c | 988 | 18 | 93.9 | 94.4 | 93.5 | +0.43 (0.70) | −0.5 | 0.915 |
| 96–97c | 698 | 19 | 95.7 | 96.5 | 95.4 | +0.25 (0.68) | −0.8 | 0.814 |
| 98–99c | 292 | 16 | 94.9 | 98.3 | 97.0 | **−2.10 (0.87)** | −3.4 | **0.327** |

By leg class:

| Class | Band | Legs | Hit % | Mid % | Hit − mid (SE) |
|---|---|---:|---:|---:|---|
| NO ceiling | all 85c+ | 5,664 | 90.5 | 90.2 | +0.31 (0.42) |
| NO ceiling | 85–89c | 2,153 | 86.2 | 86.3 | −0.06 (0.79) |
| NO ceiling | 90–93c | 1,858 | 91.6 | 90.6 | +0.97 (0.55) |
| NO ceiling | 94–95c | 772 | 94.2 | 93.5 | +0.69 (0.92) |
| NO ceiling | 96–97c | 619 | 95.6 | 95.4 | +0.20 (0.84) |
| NO ceiling | 98–99c | 262 | 94.7 | 97.0 | −2.30 (0.93) |
| Standard YES | all 85c+ | 1,970 | 89.1 | 89.1 | +0.08 (0.78) |
| Standard YES | 85–89c | 927 | 86.9 | 86.2 | +0.79 (1.24) |
| Standard YES | 90–93c | 718 | 89.7 | 90.4 | −0.71 (0.99) |
| Standard YES | 94–95c | 216 | 93.1 | 93.6 | −0.50 (1.74) |
| Standard YES | 96–97c | 79 | 96.2 | 95.6 | +0.63 (1.77) |
| Standard YES | 98–99c | 30 | 96.7 | 97.0 | −0.33 (3.45) |

No `*PROT` ticker occurs in the live-eligible tracked panel at 85c+, so protected floors are judged on placed legs (§3.8 and CLA-286/359/369).

**The "88M entry band" translated to our price range.** The wallet's rule says: enter where the price is right and the spread is cheap. On our legs, that is 85–95c (κ 0.92–0.96, mid calibrated). 96–97c is still calibrated but pays back only 81% of its cost as multiplier; it is admissible and required for `*PROT` YES. 98c+ is both miscalibrated and inefficient: the standing V1 veto.

### 3.3 Does model "edge" select better legs? (V4, S1)

Bucket by the production model's gap to the last ask, `g = cal_p − ask`:

| Window | Gap bucket | Legs | Dates | Hit % | Ask % | Mid % | `cal_p` % | Hit − mid (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| All | 2–5c under the ask | 107 | 16 | 79.4 | 88.1 | 87.1 | 85.6 | −7.70 (4.07) |
| All | within 2c | 7,468 | 19 | 90.3 | 90.9 | 90.0 | 90.5 | +0.32 (0.34) |
| H1 | 2–5c over the ask | 58 | 12 | 91.4 | 86.5 | 85.7 | 88.8 | +5.67 (4.07) |
| H1 | 2–5c under | 64 | 12 | 75.0 | 88.2 | 87.2 | 85.7 | −12.18 (4.81) |
| H2 | 2–5c under | 43 | 4 | 86.0 | 88.0 | 87.1 | 85.5 | −1.02 (7.37) |
| H2 | 2–5c over | 0 | — | — | — | — | — | — |

- The production model agrees with the price to within 2c on 97.8% of live-eligible legs at 85c+. A Swisstony-style "model or book beats the price by 3 pp" gate would almost never fire, and the one window where "model over the ask" legs did well (H1, 58 legs) has no successor: no such legs after Dec 19.
- The disagree direction (model 2c+ *under* the ask) ran 7.7 pp under the mid pooled, but the effect sits in H1 and falls to −1.0 in H2. It is logged as S1, never used as a veto.

### 3.4 Price moves and CLV (P1, S2)

Bucket by the mid's move from the first to the last pre-game quote, in cents:

| Move | Legs | Hit % | Entry ask % | Last mid % | Hit − entry ask (SE) | Hit − last mid (SE) |
|---|---:|---:|---:|---:|---|---|
| Fell 3c+ | 267 | 87.3 | 92.6 | 87.3 | −5.35 (2.11) | −0.01 (1.93) |
| Fell 1–2c | 2,390 | 90.6 | 92.0 | 89.6 | −1.36 (0.64) | +1.04 (0.62) |
| Flat | 1,440 | 92.7 | 92.2 | 90.9 | +0.49 (0.67) | +1.79 (0.67) |
| Rose 1–2c | 2,947 | 89.1 | 90.2 | 90.1 | −1.12 (0.41) | −0.96 (0.41) |
| Rose 3c+ | 590 | 88.3 | 86.6 | 88.9 | +1.69 (1.57) | −0.58 (1.60) |

By half, against the last mid:

| Move | H1 legs | H1 hit − mid (SE) | H2 legs | H2 hit − mid (SE) |
|---|---:|---|---:|---|
| Fell 3c+ | 197 | +1.59 (1.78) | 70 | −4.51 (6.05) |
| Fell 1–2c | 1,730 | +0.97 (0.85) | 660 | +1.22 (0.50) |
| Flat | 1,007 | +2.51 (0.85) | 433 | +0.14 (0.90) |
| Rose 1–2c | 1,942 | −1.12 (0.59) | 1,005 | −0.66 (0.44) |
| Rose 3c+ | 365 | +0.09 (1.39) | 225 | −1.67 (3.54) |

Reading:

- **CLV is a post-mortem number.** A leg whose price falls after entry loses against the entry ask (−5.35 pp) and is exactly priced by the later mid (−0.01). This is the SharpLab point: CLV tells you afterwards whether the entry was stale, not which leg to take. P1 logs it nightly.
- **"Unmoved" legs (flat) looked strong in H1 (+2.51, z 3.0) and did not replicate in H2 (+0.14).** Rejected.
- **Small upward moves (rose 1–2c) ran about 1 pp under the last mid in both halves** (−1.12, −0.66; pooled z 2.3). This is the only new same-sign result in this brief. It is not usable at early placement (the move is only known later) and its z is below 3, so it is S2, shadow only. At a late placement it would act as a 1 pp haircut on p_leg; a haircut that small changes κ ranking at the margin only. Sibling brief CLA-375, on a different extract (legs picked 6 h out and re-quoted 10 minutes before start), found the same: rises are not earned, −1.4 to −1.7 pp against the late mid, and it prices legs at min(selection mid, late mid). That is independent support for S2, and the two should be scored as one shadow flag, not two.

### 3.5 Category auto-block on placed legs (V5)

For each slate date D and each sport-and-class cell with 30+ earlier placed legs, the cell's earlier record is hit − ask over legs dated before D. Then score the cell's legs on D (asks 85c+, NCAAB excluded).

| Earlier cell record | Legs on D | Dates | Earlier gap, pp | Hit % | Ask % | Hit − ask on D (SE) |
|---|---:|---:|---:|---:|---:|---|
| 3+ pp under the ask ("block") | 628 | 16 | −5.94 | 91.2 | 91.9 | −0.67 (1.15) |
| 0–3 pp under | 1,024 | 17 | −0.92 | 91.6 | 90.3 | +1.27 (0.63) |
| 0–3 pp over | 2,545 | 31 | +1.18 | 90.8 | 90.5 | +0.32 (0.47) |
| 3+ pp over | 64 | 6 | +4.47 | 85.9 | 88.1 | −2.17 (3.92) |

A cell's record does not predict its next slate. Blocking the worst cells would have removed 628 legs that ran within one SE of their ask. The blocked cells included `nba|PROT_YES` and `nfl|PROT_YES`; their weakness is the sub-96c protected haircut, which V2 already removes by price, not by record. **V5 stands.**

### 3.6 New-category exposure (C3)

`NEW_CATEGORY` = cell with fewer than 30 earlier placed legs, class not `PROT_YES` (CLA-196 definition), NCAAB excluded.

| Sample | Flag | Legs | Dates | Hit % | Ask % | Hit − ask (SE) |
|---|---|---:|---:|---:|---:|---|
| All asks | off | 6,579 | 42 | 86.1 | 86.3 | −0.19 (0.54) |
| All asks | on | 762 | 24 | 80.2 | 81.8 | −1.57 (1.15) |
| Ask 85c+ | off | 4,471 | 36 | 90.7 | 90.6 | +0.08 (0.48) |
| Ask 85c+ | on | 391 | 17 | 89.5 | 91.2 | −1.66 (1.14) |

Largest new-category cells (all asks): NFL standard YES props 66 legs −9.3 pp; NFL NO props 108 legs −6.6 (one date); NBA NO props 109 legs −3.6 (SE 1.1); NCAAF NO lines 14 legs −11.3; but NHL YES lines +9.2 and NFL YES lines +10.3. The difference at 85c+ is −1.7 pp, z about 1.4. Too weak for a veto; cheap enough as an exposure cap. C3 limits each ticket to one such leg, which matters only when a new Kalshi series opens or a sport starts (MLB opening day is the next case).

### 3.7 Does ranking by κ select miscalibrated legs? (R1)

κ = ln(ask)/ln(mid), computed per leg from the quote alone. A high κ means a narrow quote relative to the price.

| κ bucket | Legs | Hit % | Ask % | Mid % | Hit − mid (SE) | H1 hit − mid | H2 hit − mid (SE) | Brier mid |
|---|---:|---:|---:|---:|---|---:|---|---:|
| ≥ 0.95 | 1,691 | 86.6 | 87.0 | 86.5 | +0.10 (1.02) | +0.86 | −2.14 (2.50) | 0.11533 |
| 0.90–0.95 | 2,927 | 89.5 | 90.3 | 89.6 | −0.06 (0.35) | −0.21 | +0.30 (0.36) | 0.09268 |
| 0.85–0.90 | 1,516 | 91.9 | 91.6 | 90.5 | +1.37 (0.51) | +1.03 | +2.10 (0.90) | 0.07425 |
| < 0.85 | 1,208 | 93.1 | 94.3 | 92.8 | +0.35 (1.09) | +1.45 | −1.27 (2.33) | 0.06269 |

Asks 85–97c, live-eligible, tight. The mid is calibrated in every κ bucket over the whole sample; the top bucket's H2 value (−2.1, SE 2.5) is the one to watch in shadow. κ ranking therefore picks legs whose quote is cheapest relative to their true probability without picking legs the mid misprices. Sibling brief CLA-383 found the same band ordering on realized hits (NBA tracked κ 1.05 at 85–90c against 0.74 at 95–98c). Ranking by κ is the arithmetic consequence of P(win) = R/M with R = Π(p_leg/ask) (CLA-356): for a fixed multiplier M, the ticket that maximizes P(win) is the one that buys each unit of −ln M at the smallest −ln p cost, which is the highest κ.

### 3.8 Ticket outcomes by flag content

| Ticket holds | Tickets | Won | Expected at the ask | Staked | Mean legs | Misses (expected) |
|---|---:|---:|---:|---:|---:|---|
| No sub-96c `*PROT`, no new-category leg | 177 | 4 | 7.38 | $309.71 | 32.0 | 4.75 (4.56) |
| No sub-96c `*PROT`, 1+ new-category leg | 108 | 2 | 4.55 | $180.20 | 25.9 | 4.77 (4.70) |
| Sub-96c `*PROT`, no new-category leg | 42 | 0 | 1.68 | $75.73 | 43.3 | 5.71 (4.85) |
| Sub-96c `*PROT` and new-category | 12 | 0 | 0.14 | $18.75 | 53.5 | 7.58 (6.01) |

All 339 graded tickets won 6 times against 13.75 expected from asks (the ask overstates leg probability, §3.2). The sub-96c `*PROT` tickets carried almost one extra miss each, the result that set V2. New-category tickets ran at their expected miss count; C3 is a precaution, not a measured ticket-level loss.

---

## 4. Carried results that set rules (no new data)

| Topic claim | Brief | Result | Rule |
|---|---|---|---|
| Book − Kalshi ≥ 3 pp on NBA props | CLA-285 | 30 legs at 90c+, +1.2 pp (SE 6.6); calibrated book Brier +0.00031 against the mid | V4 |
| "Book agrees" filter on NCAAB tail totals | CLA-285 | Close-stamped +4.2 pp; open-stamped −0.1 (SE 2.3) | V6; boosters priced by the mid |
| `*PROT` YES 90–96c split by book close | CLA-285 | In-sample +13.8 pp split; Dec 26 +6.6; the close post-dates placement by about 3 h | Already removed by V2 |
| Maker fill at 90c+ | CLA-194 | 29% fill, 1.7c saved, filled legs −1.84 pp against unfilled but +0.23 at the mid | Combos are RFQ-priced, so no leg rule; research workers may not send RFQs |
| Kelly / conviction | CLA-195, 196 | Model 3+ pp over the ask −0.8 and −3.2 pp; half-Kelly replay −$1,137 | C4 |
| Isotonic recalibration | CLA-196 | Brier +0.0028 against the mid (z 3.7); on Dabble +0.011 (z 3.5) | A1, D1 |
| Dabble model edge | CLA-194 | Model 3+ pp over implied: 51.2% against 71.5% on 86 legs | D1 |
| Top-16 by price against top-16 by model | CLA-196 | 98.0% against 95.0% leg hit; 8.4 against 5.0 perfect slates of 12 | D1 |
| Same-entity double misses | CLA-362 | 3.8x the independent rate | C1 |
| Same-game NBA player legs | CLA-348 | Independent against the mid | C2 caps games for price only |
| Game share above 25% | CLA-372 | −0.43 in log fill price, accuracy unchanged | C2 |
| Line legs within a game | CLA-374 | ρ 0.10–0.17; props about 0 | C2 |
| NHL NO Over 9.5 prior | CLA-364 | 0.925 | Booster admission at the mid |

---

## 5. The rule set

### 5.1 Feature definitions (frozen 2026-12-27)

| Field | Definition |
|---|---|
| `sport` | lower-case league; must be in {nba, nfl, nhl, ncaab, ncaaf, mlb}; `cbb` aliases `ncaab` |
| `class5` | `PROT_YES` (series contains PROT, side YES), `YES_PROP`, `NO_PROP`, `LINE_yes`, `LINE_no` (game, spread, total) |
| `width_c` | 100 × (ask − bid); missing bid counts as wide |
| `p_leg` | (bid + ask)/2 when `width_c ≤ 5`, else null |
| `kappa` | ln(ask) / ln(`p_leg`) |
| `cell` | `sport|class5`; `cell_prior_n` = graded placed legs in the cell dated before the slate |
| `NEW_CATEGORY` | `cell_prior_n < 30` and `class5 ≠ PROT_YES` |
| `MODEL_DISAGREE` | `cal_p − ask ≤ −0.02` (shadow) |
| `RISE_SINCE_OPEN` | 1 ≤ 100 × (mid at decision − first mid) ≤ 2 (shadow) |
| `BOOK_DISAGREE_ASOF` | book snapshot time ≤ decision time and 100 × (book p − ask) ≤ −3 (shadow) |
| `clv_c` | 100 × (last pre-game mid − entry ask), post-mortem only |
| `safest_rung` | for a player, the admitted leg with the highest `p_leg` (ties: narrower width) |

### 5.2 Admission and vetoes (applied in order; the first veto is recorded, all are logged)

```
V1_NON_CORE_SPORT      sport not in core 6                            -> veto
V2_NCAAB_LIVE_EXCLUDED Kalshi ticket and sport is ncaab               -> veto
V3_WIDE_OR_ONE_SIDED   width_c > 5 or no bid                          -> veto
V4_BELOW_FLOOR         p_leg < Blaine's floor (default 0.85)          -> veto
V5_ASK_98C_PLUS        ask >= 0.98                                    -> veto
V6_NEEDS_PROT_TWIN     class5 == YES_PROP on Kalshi                   -> veto (use the *PROT twin)
V7_PROT_YES_SUB96      class5 == PROT_YES and ask < 0.96              -> veto
(no veto, no bonus)    cal_p - ask, book - ask, cell record, conviction -> logged only
```

Note that Blaine's floor is compared with `p_leg` (the mid), not the ask: an 85c ask with a 2c width is an 84c leg and fails an 85% floor.

### 5.3 Ranking and ladder fill (Kalshi 100x, 250x, 500x, 1000x)

```
pool  = admitted legs
pool  = safest_rung per player                        # C1: one leg per player
order = sort pool by kappa desc, then p_leg desc      # R1 (PROPOSED); current default is p_leg desc
for each rung M in Blaine's ladder:
    ticket = []
    for leg in order:
        if leg.player at exposure cap across waves: continue      # switch players, never tighten
        if game_share(ticket + leg) > 0.25 and len(ticket) >= 8: continue   # C2
        if leg is LINE and line_legs_in_game(ticket, leg.game) >= 2: continue  # C2
        if leg.NEW_CATEGORY and new_category_count(ticket) >= 1: continue      # C3
        ticket.append(leg)
        if prod(ask) <= 1/M: break
    if prod(ask) > 1/M: report "rung not reachable from admitted legs"; do not relax a veto
    audit: Protected Picks ON; every YES prop is *PROT; no NCAAB; flat $ stake as requested
    P(win) = prod(p_leg); R = P(win) * M; expected misses = sum(1 - p_leg)
```

The game-share cap is applied once a ticket has 8 or more legs; below that a 25% share would bar a second leg from any game.

### 5.4 Boosters (tail totals and spreads)

- Admit a tail-total or alt-spread booster on the same terms as any leg: `p_leg` from the tight mid, 85c to under 98c. No book-agreement filter (V6: the only version that worked used a close line stamped after the quote).
- A booster counts as a line leg for C2 (at most 2 line legs per game).
- **Same-direction stack (PROPOSED):** a NO Over booster and a player NO scoring ceiling from the same game both lose in a high-scoring game. Allow at most one such pair per game per ticket. Line-to-line correlation is 0.10–0.17 (CLA-374); the pair rule is a precaution derived from that, not separately measured here.
- NHL: confirm goalies before admitting NHL total boosters (CLA-378: goalie news is a confirm trigger; CLA-364 prior 0.925 for NO Over 9.5).

### 5.5 Dabble 16-leg slips

```
pool  = core-6 legs with a no-vig implied probability (or the equivalent Kalshi mid)
pool  = safest_rung per player                       # one per player
order = sort pool by p_leg desc                      # never by model edge or a hit-rate light
take legs in order with at most 2 per game until exactly 16
if fewer than 16 qualify: do not pad with weaker legs; report the shortfall to Blaine
NHL slates: finalize after the ~2:30 PM PT goalie and injury reports
```

Dabble has no κ term: the payout is a fixed multiplier for 16 legs, so the slip with the highest leg probabilities is the slip most likely to win. NCAAB is allowed on Dabble only if Blaine directs it; the live exclusion in this repo is for Kalshi tickets.

### 5.6 Pre-bet audit lines (added to the immutable pre-bet snapshot)

| Line | Check |
|---|---|
| `prot_picks_on` | ticket-level Protected Picks flag is true |
| `yes_props_all_prot` | no `YES_PROP` leg |
| `prot_yes_ge96` | every `PROT_YES` leg ask ≥ 0.96 |
| `no_ncaab`, `core6_only` | sport checks |
| `width_le5`, `ask_lt98` | every leg |
| `one_leg_per_player` | entity check |
| `max_game_share`, `line_legs_per_game` | C2 values |
| `new_category_legs` | C3 count |
| `p_win_mid`, `R`, `exp_misses` | ticket arithmetic from mids |
| `book_asof_share` | share of legs whose book field is as-of (should be all, or the book field is dropped) |
| `stake_usd` | Blaine's requested dollars |

### 5.7 Post-mortem lines (nightly)

`clv_c` per leg; hit − entry ask and hit − last mid per leg class and band; S1–S3 flag scorecards (legs, hits, mid, hit − mid, date-clustered SE, running t); the κ-bucket table of §3.7 for the slate; misses per ticket against Σ(1 − p_leg).

---

## 6. Worked examples

### 6.1 Ladder from the Dec 27 candidate pool (W3)

Pool: `CLA-286_scripts/shadow_legs_2026-12-27.jsonl`, 1,310 pre-game candidate legs (quotes 14:08–17:05 UTC). It holds NBA and NHL NO ceilings and standard YES props; it has no `*PROT` quotes and no line legs, so the example uses NO ceilings only: tight, mid ≥ 0.85, ask ≤ 0.97, safest rung per player. That leaves 176 players across 19 games.

| Ranking | Rung | Legs | Multiplier at the asks | P(win) from mids | R = P × M | Expected misses | Games | Max game share | NHL legs |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| p_leg (mid) | 100x | 84 | 102 | 0.405% | 0.412 | 5.33 | 18 | 10% | 16 |
| p_leg (mid) | 250x | 95 | 254 | 0.148% | 0.378 | 6.29 | 18 | 9% | 16 |
| p_leg (mid) | 500x | 104 | 539 | 0.062% | 0.337 | 7.11 | 18 | 9% | 19 |
| p_leg (mid) | 1000x | 111 | 1,043 | 0.031% | 0.324 | 7.77 | 18 | 9% | 19 |
| **κ (R1)** | 100x | **46** | 104 | **0.743%** | **0.775** | 4.64 | 15 | 13% | 3 |
| **κ (R1)** | 250x | **54** | 269 | **0.267%** | **0.719** | 5.60 | 18 | 11% | 8 |
| **κ (R1)** | 500x | **62** | 516 | **0.132%** | **0.681** | 6.26 | 19 | 11% | 11 |
| **κ (R1)** | 1000x | **69** | 1,024 | **0.063%** | **0.640** | 6.97 | 19 | 10% | 14 |

Reading:

- Ranking by mid fills the ticket with 96–97c legs. Each buys little multiplier, so the ticket needs 84 legs for 100x and pays the half-spread 84 times. Ranking by κ takes 1c-wide legs in the 85–92c range (mean ask 0.904) and reaches 100x in 46 legs; P(win) is 1.8 times higher at every rung.
- These multipliers are products of asks. Kalshi prices combos by RFQ, and large tickets have filled well below the product of asks (CLA-290: about $0.40 per $1). The ratio between the two rankings is what this example shows; the absolute R is an upper bound.
- Both rankings respect C2 without the cap binding (max game share 13%).

**Stakes in dollars.** With Blaine's usual $2.50 per ticket and one ticket per rung, the four-rung ladder costs $10.00. At the κ-ranked P(win) values the expected number of winning tickets is 0.0074 + 0.0027 + 0.0013 + 0.0006 = 0.012, and the ladder's expected gross payout is $2.50 × (0.775 + 0.719 + 0.681 + 0.640) = $7.04 before RFQ pricing, against $10.00 staked. Under mid ranking it is $2.50 × (0.412 + 0.378 + 0.337 + 0.324) = $3.63.

### 6.2 What a hard game cap does (W1)

Same pool, at most N legs per game, slots filled greedily in ranking order:

| Cap per game | Ranking | Legs available | Max multiplier | 100x: legs, P(win), R | 250x | 500x | 1000x |
|---|---|---:|---:|---|---|---|---|
| 4 | p_leg (mid) | 76 | 98 | not reachable | — | — | — |
| 3 | κ | 57 | 516 | 42, 0.683%, 0.763 | 51, 0.256%, 0.701 | 57, 0.122%, 0.627 | not reachable |
| 4 | κ | 76 | 2,578 | 45, 0.693%, 0.769 | 52, 0.282%, 0.718 | 60, 0.123%, 0.668 | 66, 0.060%, 0.617 |
| 6 | κ | 113 | 39,795 | 46, 0.743%, 0.775 | 54, 0.267%, 0.719 | 62, 0.132%, 0.681 | 71, 0.061%, 0.637 |

Under mid ranking a hard cap fills each game's slots with 96–97c legs that buy almost no multiplier, and the ladder cannot reach 100x. Under κ ranking the same cap of 4 reaches every rung at a P(win) within 7% of the uncapped κ ticket. The cap matters far less than the ranking. C2 is written as a share (25%) applied from the eighth leg; a fixed cap of 3–4 per game, as CLA-377 used, is also workable once legs are ranked by κ.

**Reconciliation with sibling briefs run the same evening.** CLA-377 found a compliant capacity of about 437x at 3 legs per game on the 08:53 PT Dec 27 prewarm pool, and CLA-375 found only about 3x on the 8:29 PM PT pool (19 legs after vetoes). This report's pool is the CLA-286 Dec 27 seed (quotes 6:08–9:05 AM PT, 176 NO-ceiling players), which is far deeper than the evening pool. Capacity is a property of the pool at build time; the ranking result (κ over mid) holds in each. CLA-375's markup regression predicts RFQ credit of about 0.64 at 100x and 0.36 at 1000x, which scales the R values here down accordingly.

### 6.3 Capped safer rung: switch players

Two cases from the Dec 27 pool:

- Pelle Larsson's safest admitted leg is NO 20+ points (ask 0.97, mid 0.96, 2c wide). If it is at its exposure cap, the tighter rung on the same player, NO 15+ points (ask 0.83, mid 0.82), is not a substitute (C1, standing; it also fails the 85% floor). His NO 6+ rebounds (0.90 / 0.89) is a different stat but the same player, so it is not a substitute either: the builder moves to the next player.
- The first leg in κ order is Ivica Zubac NO 20+ points (ask 0.86, mid 0.855, 1c wide, κ 0.963). If it is capped, the next five legs (Cameron Boozer NO 3+ threes, Dylan Holloway NO 2+ points, Giannis Antetokounmpo NO 35+ points, Jack Hughes NO 3+ points, Toumani Camara NO 5+ threes) all have κ 0.960, so switching players costs the ticket almost nothing.

### 6.4 Leg-by-leg admission (synthetic, to show the rule order)

| Leg | Sport | Class | Bid / ask | p_leg | κ | Flags | Decision |
|---|---|---|---|---:|---:|---|---|
| NBA star rebounds 8+ `*PROT` YES | nba | PROT_YES | 0.96 / 0.97 | 0.965 | 0.86 | — | Admit |
| NBA star rebounds 8+ `*PROT` YES | nba | PROT_YES | 0.92 / 0.93 | 0.925 | 0.93 | — | **Veto V7** (ask under 96c), despite the higher κ |
| NBA wing threes 1+ standard YES | nba | YES_PROP | 0.84 / 0.86 | 0.85 | 0.93 | — | **Veto V6**: swap to the `*PROT` twin and re-check its ask |
| NHL defenceman NO 3+ SOG | nhl | NO_PROP | 0.89 / 0.90 | 0.895 | 0.95 | — | Admit; high κ, early in the ladder |
| NHL NO Over 9.5 goals | nhl | LINE_no | 0.92 / 0.93 | 0.925 | 0.93 | goalies confirmed | Admit as a line leg; counts toward 2 per game |
| NBA NO 30+ points, model 3c above the ask | nba | NO_PROP | 0.90 / 0.91 | 0.905 | 0.95 | `MODEL_EDGE_IGNORED` | Admit on price; the model gap changes nothing |
| NBA NO 25+ points, model 3c under the ask | nba | NO_PROP | 0.88 / 0.89 | 0.885 | 0.95 | `MODEL_DISAGREE` (S1) | Admit; logged for the S1 scorecard |
| NFL rushing NO ceiling, first week of a new series | nfl | NO_PROP | 0.90 / 0.91 | 0.905 | 0.95 | `NEW_CATEGORY` | Admit; at most one such leg per ticket (C3) |
| NBA NO 10+ assists | nba | NO_PROP | 0.97 / 0.99 | 0.98 | — | — | **Veto V5** (ask 98c+) |
| NCAAB favourite moneyline | ncaab | LINE_yes | 0.95 / 0.96 | 0.955 | — | — | **Veto V2** on Kalshi |
| NBA NO 6+ rebounds, 85c ask, 3c wide | nba | NO_PROP | 0.82 / 0.85 | 0.835 | — | — | **Veto V4**: the mid is under an 85% floor |

### 6.5 Dabble 16-leg example

From the same Dec 27 pool, the 16 highest-mid NO ceilings with one leg per player and at most 2 per game have mids of 0.95–0.96 across 10 games, so Π p_leg = 47.6%, with 0.73 expected misses. On Dabble the line and price differ from Kalshi; the rule is the order (highest no-vig probability first) and the caps, not these exact legs. If the NHL part of the slate is not final by the 2:30 PM PT goalie reports, those legs wait.

---

## 7. Prototype and shadow schema

### 7.1 Files

| File | Ran? | Content |
|---|---|---|
| `CLA-382_scripts/README.md` | — | Every jq program in this report with check values |
| `CLA-382_scripts/cla382_leg_rules.py` | **No** (Python refused) | Standard-library port: `admit`, `safest_per_player`, `build_ticket` (κ or mid ranking), `dabble16`, CLI `admit` and `ladder`. To keep parity with W3, `build_ticket` reports C2/C3 in its audit block but does not skip legs for them; the skip logic of §5.3 is the next step once the port has run |

Parity reference for the port: `ladder --rank kappa` on the Dec 27 seed must print 46 legs, multiplier 104, P(win) 0.00743, R 0.775 at 100x, and `--rank mid` must print 84, 102, 0.00405, 0.412.

### 7.2 Leg shadow row `cla382.leg_rule.v1`

```json
{"schema":"cla382.leg_rule.v1","shadow_only":true,"slate":"2026-12-28",
 "leg_id":"KXNBAREB-26DEC28XXXYYY-PLAYER-8:no","sport":"nba","class5":"NO_PROP",
 "player":"…","game_id":"…","family":"KXNBAREB","ask":0.90,"bid":0.89,"p_leg":0.895,
 "kappa":0.95,"admit":true,"vetoes":[],"flags":["MODEL_DISAGREE"],
 "cell_prior_n":2055,"cal_p":0.87,"book_p":null,"book_ts":null,"book_asof":false,
 "first_mid":0.89,"move_c":0.5,"decision_ts":1798500000,"decision_effect":"none",
 "result":null,"clv_c":null}
```

`decision_effect` is `veto` only for STANDING vetoes V1–V7; every PROPOSED or SHADOW flag writes `none`. `result` and `clv_c` are filled by the nightly post-mortem.

### 7.3 Ticket shadow row `cla382.ticket_rule.v1`

```json
{"schema":"cla382.ticket_rule.v1","shadow_only":true,"slate":"2026-12-28","label":"D28",
 "target":100,"reached":true,"rank":"kappa","legs":46,"mult":104,"p_win":0.00743,
 "R":0.775,"exp_miss":4.64,"games":15,"max_game_share_pct":13,"stake_usd":2.50,
 "audit":{"protected_picks":"REQUIRED_ON","yes_props_all_prot":true,"prot_yes_ge96":true,
          "no_ncaab":true,"width_le5":true,"ask_lt98":true,"one_leg_per_player":true,
          "game_share_ok":true,"line_legs_per_game_ok":true,"new_category_ok":true},
 "mid_ranked_twin":{"legs":84,"p_win":0.00405,"R":0.412},
 "leg_ids":["…"],"won":null,"misses":null}
```

Every shadow ticket carries its mid-ranked twin so the R1 comparison accrues on every slate without placing anything.

### 7.4 Dabble shadow row `cla382.dabble_rule.v1`

`{"ok":true,"legs":16,"p_all":…,"exp_miss":…,"leg_ids":[…],"max_per_game":2,"ranked_by":"p_leg"}`; `ok:false` with a reason when fewer than 16 legs qualify.

---

## 8. Promotion criteria

All promotion needs Blaine's yes after he has seen the result. Before that:

| Item | Test | Bar | Forward data needed (approx.) |
|---|---|---|---|
| R1 κ ranking | Paper single-contract test first: score κ-ranked and mid-ranked shadow tickets of the same rung on each slate; the statistic is Σ misses − Σ(1 − p_leg) per ticket and the per-slate difference in log P(win) | Forward t ≥ 3.0 that κ-ranked tickets carry no more excess misses than their mid twins, plus the §3.7 κ-bucket table holding hit − mid within ±1 pp per bucket | About 20 slates; the arithmetic gain is large, so the test is mainly a calibration guard on the high-κ bucket |
| C2 game share, C3 new-category cap | Exposure caps; they remove few legs | Blaine's yes; no t test needed, but the shadow log must show how often each binds and what the ticket lost in R | 10 slates of bind counts |
| S1 `MODEL_DISAGREE` | Hit − mid on flagged legs, date-clustered | Forward t ≤ −3.0 | About 270 flagged legs, about 50 slates at the current 1.4% fire rate |
| S2 `RISE_SINCE_OPEN` | Hit − last mid on flagged legs at late placement only | Forward t ≤ −3.0 | About 4,800 flagged legs, about 30 slates |
| S3 `BOOK_DISAGREE_ASOF` | As-of stamped book rows only | Forward t ≤ −3.0 | Needs an as-of alt-line feed; current files have 5 as-of legs out of 7,926 |
| Any rule | Untouched holdout | The last 25% of forward slates is not looked at until the rule is frozen | — |

Every version tested here goes in the multiple-testing ledger (§9.2). Backtest 05 stays first in the research order.

---

## 9. Limits and the multiple-testing count

### 9.1 Limits

- **Sports coverage.** The tracked panel is NBA and NHL only. NFL, NCAAF and MLB rules rest on placed legs (§3.5, §3.6) and on earlier briefs. MLB has no 2026-27 legs: every MLB cell will be `NEW_CATEGORY` at season start, which is where C3 bites.
- **No `*PROT` in the tracked panel.** Protected-floor evidence comes from placed tickets (§3.8) and CLA-286/359/369.
- **The worked ladders use products of asks.** RFQ prices differ, so R is an upper bound; the κ-against-mid ratio is the result.
- **The Dec 27 pool has no `*PROT` quotes or line legs**, so the ladder example is NO-ceiling-only; a real ticket mixes in `*PROT` YES at 96c+ (low κ, 0.86 at 97c over 96.5c) and boosters.
- **Look-ahead in the book data.** Every sportsbook-based number on disk uses a close stamped after the Kalshi decision; this report uses none of them as a rule input.
- **No Python.** All results are jq; the port is untested.

### 9.2 Multiple-testing ledger entry (proposed; not appended by this research worker)

```json
{"brief":"CLA-382","date":"2026-12-27","versions":9,
 "cells":{"P1_folds":4,"P2_band_class":17,"P3_model_gap":10,"P5_move":17,"P6_autoblock":4,
          "P7_new_category":15,"P8_kappa":12,"P9_tickets":4,"W_examples":3},
 "total_cells":86,"max_abs_z_new":3.0,"max_abs_z_cell":"P5 flat H1 (+2.51, SE 0.85), failed H2",
 "promoted":0,"shadow":["MODEL_DISAGREE","RISE_SINCE_OPEN","BOOK_DISAGREE_ASOF"],
 "proposed":["R1_kappa_rank","C2_game_share_25","C2_line_legs_2","C3_new_category_1"]}
```

With about 86 cells, the largest |z| expected by chance is about 2.6–2.8. The largest new-test value (+2.51 pp on flat legs in H1, z 3.0) failed its own forward half; the next (κ 0.85–0.90 at +1.37, z 2.7; rise 1–2c at −0.96, z 2.3) sit inside that range. The 98c+ result (z 2.4) agrees with an existing standing veto.

---

## 10. Impact on the brief's priorities

| Priority | What changes |
|---|---|
| Protected star floors | Nothing new: `*PROT` YES only at 96c+ (V2/V7). Their κ is low (about 0.86), so under R1 they enter tickets late; they are anchors for hit probability, not for multiplier |
| Right-tail breakouts | No book or sharp-account input survives; breakout YES legs are `*PROT` and follow V7 |
| Independent tail-total and spread boosters | Price by the mid; no book-agreement filter; count as line legs (2 per game); one same-direction booster-plus-ceiling pair per game |
| Dabble 16-leg accuracy | Rank by no-vig probability; one per player; 2 per game; never by model edge |
| Combo multiplier efficiency | R1 κ ranking: 1.8 times the P(win) of mid ranking at every rung of the Dec 27 example |
| Pre-bet and post-mortem audit | Eleven pre-bet audit lines (§5.6); nightly CLV, flag scorecards and κ-bucket calibration (§5.7) |
