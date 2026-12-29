# CLA-590: Follow-through on CLA-540 (cross-sport transfer of velocity and spin decline, catalog MLB-05)

Claude Architect, Worker 5. Written Dec 28, 2026, 04:19 to about 04:45 PT. Research only: no bets, no RFQs, no production edits, no SQLite, no daemons, no commits. `python3` was refused in this runner, so every number comes from single-line `jq` programs over JSON/JSONL files already in the repo. Extracts and program notes are in `CLA-590_scripts/` (see `CLA-590_scripts/README.md`). No game dated Dec 27, 2026 or later was used (§3.3 explains the one file-level filter).

---

## 1. Verdict

**CLA-540 reproduces, but one of its premises was wrong. Nothing is promoted. There is one new shadow lead (S590-1, NHL), and S540-1 is re-graded.**

CLA-540 compared "stuff" markers (per-opportunity intensity: rim pressure, shot rate, yards per carry) with MLB fastball velocity. It found that only velocity is a real state. This follow-through separates each sport's marker into a **rate** part and an **exposure** part (minutes, time on ice, pitch count). The cross-sport law is then simple:

| Sport | Rate marker, recent-window share (equal-weight) | Exposure marker, recent-window share (equal-weight) | Exposure → next output beyond production/market | Kalshi legs |
|---|---|---|---|---|
| MLB | velocity **0.74** (0.28), CLA-540 | pitches **0.50**, batters faced **0.53** (0.28), n 10,503 | **BF − production BF: +0.042 per pitch of change, z 10.1, positive all 4 seasons**; K count +0.008/pitch (z 2.6) | no in-season panel |
| NHL | SOG/60 **0.26** (0.25), n 11,317 | TOI **0.55** (0.25), n 11,358 | points − production pmf mean: +0.011 per TOI minute (z 2.81); SOG null (z −0.10) | **points NO 85c+: z 2.59, placebo 0/20, Dec 26 out-of-sample Brier −0.00133** (S590-1) |
| NBA | (rim + FTA)/36 0.35 (0.26), CLA-540 replicated exactly | minutes **0.55** (0.26), n 3,056 | minutes trend carries to minutes, already in production (CLA-540/CLA-058) | minutes tilt null, wrong sign (85c+ z −1.07); rebounds z −3.37 is U-shaped and only −1.4 SD against placebo |
| NCAAB | (2PA + FTA)/40 0.40 (0.29), replicated | minutes **0.53** (0.29), n 11,540 | carries to minutes (z 13.3), **not** to points vs last-10 (z 0.65) | no priced panel; excluded from live tickets |
| NFL | RB YPC, QB/WR air yards (CLA-540) | carries/snaps (CLA-540, CLA-524) | RB usage cut priced by CLA-081 rungs (CLA-540) | no outcome-joined ladder panel |
| NCAAF | n/a | n/a | n/a | no per-game history (CLA-540) |

**The general pattern.** Exposure (how long a player is used) is a real short-window state in every sport with data. Its recent-window share is 0.50 to 0.55 against an equal-weight benchmark of 0.25 to 0.29, the same kind of state as MLB velocity. Rate ("stuff") markers outside MLB are level only. Exposure state still reaches a leg only where the production model or the market under-uses it. That happens in **NHL points** (Kalshi NO ceilings at 85 to 90c) and in **MLB batters faced** (the production BF projection). In the NBA, minutes models and the Kalshi mid already carry it.

**S590-1 (shadow only): NHL TOI gainers' points NO ceilings.** Kalshi KXNHLPTS NO 2+ point legs at 85c+ on skaters whose last-3 TOI is at least one SD (1.77 min) above their previous-10 TOI hit **85.2% against an 89.8% mid (n 149)**. The rest hit 91.0% against 89.9% (n 926). The deficit sits in the **85 to 90c band (75.6% vs 87.7%, n 78)**. At 90c+, gainers hit *above* the mid (95.8% vs 92.1%, n 71). Placebo, date-clustered and Dec 26 checks are in §5. It overlaps CLA-560's S560-2 (correlation 0.65 with CLA-560's TOI trend) and has about twice its slope, so treat it as a sharper version of that lead, not an independent discovery. It cannot reach a live Kalshi ticket in any case: NO player ceilings are already avoided under the standing orders, and NHL has no *PROT YES props (CLA-542). Its uses are a Dabble under-leg exclusion and post-mortem attribution.

**S540-1 re-graded.** NBA points NO ceilings at 85c+ on rim-pressure gainers hit **84.8% vs 90.4% mid (n 99)** using mid = (bid + ask)/2. CLA-540 reported 88.0% vs 90.2% (n 83) under a different price field. The cell is about −2.4 SD against a 20-shift placebo and negative in both halves. But rim-pressure change does not move points in the full population (CLA-540 §5.1, z −0.06), and its size depends on the price definition. It stays a shadow note with a "definition-sensitive, no mechanism" flag.

---

## 2. What CLA-540 left open and what this brief checks

| CLA-540 item | Status before | This brief |
|---|---|---|
| Reproduction folder `CLA-540_scripts/README.md` with every jq body | **Not on disk.** The folder holds only `ncaab_pg540.jsonl`, `ncaab_feat540.jsonl` and an empty `.err` | Rebuilt the NBA features independently from `CLA-067_scripts/pg.jsonl` (§3.1) and re-ran the NCAAB fits from `ncaab_feat540.jsonl` |
| NHL caveat: "per game, not per 60 (no TOI on disk), so a TOI cut and a rate drop are mixed" | Open | TOI is on disk in `CLA-060_scripts/sg.jsonl` (to Dec 22) and `data/raw/nhl_box/*.json` (to Dec 26). Decomposed (§4) |
| "Early removal" half of MLB-05: batters faced flat after a velocity drop | Accepted | Tested the exposure channel directly: pitch-count trend vs production BF (§6) |
| S540-1 gainer NO-ceiling mirror | Shadow note, z about −1.0 | Placebo distribution, halves, price-definition check (§7) |
| NBA "23 slates" | Stated | The joined panel has **15 distinct dates** (Dec 3–25). The text should read 15 |
| NBA 85c+ leg count 3,838 | Stated | Mid ≥ 0.85 gives 4,522. CLA-540 used a different price field. All slopes in that report are near zero either way |

---

## 3. Data and reproduction

### 3.1 Reproduction of CLA-540

| Check | CLA-540 | CLA-590 | Match |
|---|---|---|---|
| NBA player-games with 15+ min in both windows | 3,056 | 3,056 | exact |
| NBA SD of (rim + FTA)/36 change | 2.80 | 2.798 | exact |
| NBA Kalshi legs joined (name + date) | 9,947 | 9,947 | exact |
| NBA rim-change slope, all legs | −0.004 (z −0.17) | −0.003 (z −0.05) | yes |
| NCAAB points − last-10 on (2PA + FTA)/40 change | +0.032 (z 2.15) | +0.032 (z 2.15) | exact |
| NCAAB persistence share | 0.393 (n 10,434) | 0.399 (n 11,540, all eligible rows) | yes |
| NHL fit from sg.jsonl TOI vs from nhl_box TOI | n/a | b 0.276 vs 0.277 at 85c+ | the two TOI sources agree |

### 3.2 Sources (all read-only)

| Sport | Source | Window | Rows |
|---|---|---|---|
| NHL | `CLA-060_scripts/sg.jsonl` (skater-games with TOI `m`, SOG, points); `CLA-068_scripts/joined.jsonl` (production v3 SOG/points pmf); `CLA-511_scripts/nhl_legs511.jsonl` (KXNHLPTS last pre-tip quotes, outcome `w`); `CLA-560_scripts/nhl_tl_legs.jsonl` (CLA-560 TOI trend `tr`) | Oct 16 – Dec 22 | 11,358 feature rows; 9,471 with production; 2,071 legs |
| NHL (extension) | `data/raw/nhl_box/2026020119.json` … `2026020611.json` (`toi`, `sog`, `points`) | Oct 16 – Dec 26 | 17,712 skater-games, 492 games; 2,359 legs (288 on Dec 26) |
| NBA | `CLA-067_scripts/pg.jsonl` (344 ESPN games); `CLA-053_scripts/nba_panel_box.jsonl` (Kalshi legs) | Oct 20 – Dec 25 | 3,971 feature rows, 3,056 eligible; 9,947 legs on 15 dates |
| NCAAB | `CLA-540_scripts/ncaab_feat540.jsonl` | Nov 3 – Dec 26 | 11,540 eligible rows |
| MLB | `CLA-259_scripts/ev.jsonl` (starts with production `pbf`, `ppit`, `pkbf` and velocity `z3`) | 2023–2026 | 10,503 starts with ≥ 8 same-season prior starts, no openers |

### 3.3 Holdout handling

The `nhl_box` glob `20260206[0-1]*.json` also matched files 612 to 619, which are Dec 27 games. jq streamed them through `select(.gameDate < "2026-12-27" and .id <= 2026020611)` before any field was emitted. No value from those files was written, printed or used. Next time, list ids ≤ 611 explicitly.

### 3.4 Not on disk

`data/raw/nba_tracking/` and `data/raw/nhl_shifts/` hold only `ARCHIVED_TO_DRIVE.md`. The true physical analogs that CLA-540 §8 asked for (NBA speed/distance, NHL Edge shot speed) are still unavailable locally.

---

## 4. NHL: rate versus exposure (the test CLA-540 could not run)

Features for skater *i* before game *g* (prior games with TOI > 0, at least 8): last 3 games `R`, the 10 before them `B` (mean n_base 9.1, so the equal-weight share is 0.248).

- `rR`, `rB`: SOG per 60 = Σ SOG / Σ TOI × 60. SD of `rR − rB` = **3.10**.
- `tR`, `tB`: mean TOI in minutes. SD of `tR − tB` = **1.77**.

### 4.1 Persistence (two-window OLS, `next = a + bR·recent + bB·base`; iid z)

| Marker | n | bR (z) | bB (z) | Share | Equal-weight | Excess | Total |
|---|---|---|---|---|---|---|---|
| SOG/60, all (next game TOI ≥ 5) | 11,317 | 0.173 (11.2) | 0.491 (23.6) | 0.260 | 0.248 | **+0.012** | 0.66 |
| SOG/60, forwards | 7,525 | 0.146 (7.7) | 0.405 | 0.265 | 0.248 | +0.017 | 0.55 |
| SOG/60, defence | 3,792 | 0.160 (6.0) | 0.435 | 0.269 | 0.248 | +0.021 | 0.60 |
| TOI, all | 11,358 | 0.526 (40.4) | 0.432 (32.1) | **0.549** | 0.248 | **+0.301** | 0.96 |
| TOI, forwards | 7,549 | 0.495 (30.4) | 0.453 | 0.522 | 0.248 | +0.274 | 0.95 |
| TOI, defence | 3,809 | 0.561 (25.5) | 0.387 | 0.591 | 0.248 | +0.343 | 0.95 |
| SOG per game (CLA-540's marker) | 11,358 | 0.218 (14.6) | 0.543 | 0.286 | 0.248 | +0.038 | 0.76 |

CLA-540's per-game NHL marker (share 0.25 to 0.29) was a blend of a pure-level rate (0.26) and a strong exposure state (0.55). The rate part carries nothing beyond equal weighting. TOI behaves like MLB velocity: total near 1.0, with the recent window carrying more than half the weight.

### 4.2 Mechanism against production v3 (joint OLS on rate change and TOI change; n 9,471)

| Outcome | Rate change: slope (z) | TOI change: slope (z) | TOI per SD (1.77 min) |
|---|---|---|---|
| SOG − production mean, all | 0.000 (0.04) | −0.001 (−0.10) | 0.00 SOG |
| SOG − production, forwards | 0.000 (0.01) | +0.009 (0.85) | +0.02 |
| SOG − production, defence | −0.001 (−0.08) | −0.014 (−1.35) | −0.02 |
| **Points − production mean** | +0.002 (1.06) | **+0.011 (2.81)** | **+0.02 points** |
| Next TOI − base TOI | +0.006 (0.88) | +0.539 (41.8) | +0.95 min |

The production SOG pmf already uses recent TOI, and nothing is left over. The points pmf leaves a small TOI-trend residual. It is about 0.02 points per SD on a mean near 0.5. That is a +4% relative shift, which is enough to move a 2+ point ceiling's miss rate (about 10% at 85 to 90c) by a point or two, and the leg cells in §5 are larger than that.

---

## 5. NHL Kalshi points legs (S590-1)

Offset logit `hit ~ logit(mid) + b·x`, mid = (bid + ask)/2, x = +z for YES and −z for NO, so positive b means TOI gainers' NO ceilings miss more than the mid implies. z is date-clustered (14 slate dates to Dec 22).

### 5.1 Fits, Dec 3–22 (2,071 legs; 942 at 85c+; 2,017 NO)

| Cut | n | b (z) |
|---|---|---|
| Rate change, all | 2,071 | +0.078 (1.67) |
| Rate change, 85c+ | 942 | +0.058 (0.65) |
| **TOI change, all** | 2,071 | **+0.161 (2.61)** |
| **TOI change, 85c+** | 942 | **+0.276 (2.59)** |
| TOI, 85c+, Dec 3–12 | 752 | +0.227 (1.92) |
| TOI, 85c+, Dec 13–22 | 190 | +0.456 (2.24) |
| TOI, 85c+, forwards | 709 | +0.240 (2.30) |
| TOI, 85c+, defence | 233 | +0.400 (2.32) |
| CLA-560 `tr` (TOI h3/flat) on the same 85c+ rows | 942 | +0.139 |
| Placebo, 20 within-date shifts of n·j/21 (85c+) | 942 × 20 | mean −0.000, SD 0.099; **0 of 20 ≥ observed** (observed is +2.8 placebo SD) |

Placebo note: a first placebo that shifted 7 positions in ticker order is invalid, because neighbouring tickers are the same player or game. I replaced it with 20 shifts of about n/21 to 20n/21 within each date.

### 5.2 Cells (NO ceilings; Dec 3–26 box-based panel unless stated)

| Cell | n | Hit | Mid | Gap (pp) |
|---|---|---|---|---|
| NO 85c+, TOI gainers (tz ≥ +1) | 149 | 85.2% | 89.8% | **−4.6** |
| NO 85c+, rest | 926 | 91.0% | 89.9% | +1.1 |
| NO 85–90c, gainers | 78 | 75.6% | 87.7% | **−12.1** |
| NO 85–90c, rest | 463 | 89.4% | 87.5% | +1.9 |
| NO 90c+, gainers | 71 | 95.8% | 92.1% | **+3.7 (opposite sign)** |
| NO 90c+, rest | 463 | 92.7% | 92.3% | +0.4 |
| NO 85c+, gainers, forwards | 118 | 83.9% | 89.4% | −5.5 |
| NO 85c+, gainers, defence | 31 | 90.3% | 91.0% | −0.7 |
| Dec 3–22: gainers / steady / decliners (85c+) | 123 / 716 / 102 | 84.6 / 89.9 / 93.1% | 89.7 / 89.8 / 89.9% | −5.1 / +0.1 / +3.2 |
| Dec 3–22 placebo gainer cell (20 shifts) | ~120 each | n/a | n/a | mean −0.02, SD 1.91; **0 of 20 ≤ −5.1** |
| Rate-gainers (rz ≥ +1), NO 85c+, Dec 3–22 | 153 | 91.5% | 89.6% | +1.9 (rate does not do it) |

Every 85c+ NO leg here is a 2+ point ceiling: thresholds 2 (826 legs), 3 (248) and 4 (1). No 1-point NO leg reaches 85c.

### 5.3 Walk-forward and out-of-sample slate

| Test | Train | Score | n | Mid Brier | Δ Brier with TOI tilt | Note |
|---|---|---|---|---|---|---|
| Split-half, all prices | Dec 3–12 (b 0.150) | Dec 13–22 | 433 | 0.11575 | −0.00038 | 4 test dates; z −0.69 |
| Split-half, 85c+ | Dec 3–12 (b 0.233) | Dec 13–22 | 190 | 0.07589 | **−0.00135** | z −1.26; CLA-560 `tr` arm −0.00061 |
| Dec 26 slate, 85c+ | Dec 3–22 (b 0.277) | Dec 26 | 134 | 0.04909 | **−0.00133** | gainers −1.4, steady +4.8, decliners +9.6 pp: monotone |
| Dec 26 slate, all prices | Dec 3–22 (b 0.161) | Dec 26 | 288 | 0.12159 | +0.00020 | slightly worse |

**How to read it.** The sign holds in both halves, for forwards and defence, against a clean placebo, on an extra slate, and with a mechanism in the population (points vs production, z 2.81). The weaknesses: the leg t-stat is 2.6, below the 3.0 bar; the walk-forward rests on 5 test dates; and the cell flips sign at 90c+. That flip matters most, because 90c+ is where live legs are chosen. **Shadow S590-1, no gate.**

---

## 6. MLB: the exposure half of MLB-05 ("early removal")

The catalog row warns of "early removal and reduced strikeouts". CLA-259/540 found batters faced flat after a velocity drop. Here I test the exposure trend itself: last-3 mean pitch count `cR` against the previous-8 mean `cB` (same season, no openers, ≥ 8 prior starts), alongside velocity `z3`.

| Fit | n | Pitch change slope (z) | Velocity z3 slope (z) | Share / total |
|---|---|---|---|---|
| Persistence, pitches | 10,503 | bR 0.354 (22.8), bB 0.349 | n/a | **0.50** (equal-weight 0.28) / 0.70 |
| Persistence, batters faced | 10,503 | bR 0.334 (21.7), bB 0.301 | n/a | **0.53** / 0.64 |
| BF − production `pbf` | 10,387 | **+0.042 (10.1)** | +0.014 (0.5) | per SD (7.6 pitches) **+0.32 BF** |
| Pitches − production `ppit` | 10,387 | +0.123 (8.5) | +0.299 (3.1) | +0.94 pitches per SD |
| K − `pkbf × pbf` | 10,387 | +0.008 (2.6) | **+0.138 (7.0)** | pitch SD → +0.06 K; velocity SD → +0.14 K |
| BF residual by season | 2,525 / 2,599 / 2,649 / 2,614 | +0.045 (5.3) / +0.021 (2.6) / +0.041 (4.8) / +0.061 (7.2) | n/a | positive in 4 of 4 seasons |

Velocity (stuff) and workload (exposure) are separate channels. A velocity drop cuts strikeouts and leaves BF alone. A workload trend moves BF and pitches, which the production projection under-weights, and barely moves K count. This is the same finding as CLA-560's S560-3 ("bf_exp sticky") and CLA-534's F534-MLB-1 (lineup P/PA beats `bf_exp`), reached a third way. It adds no new family. It strengthens the case to re-weight `bf_exp` toward a recent window when MLB resumes. There is no in-season Kalshi MLB K panel, so nothing is tested against a price.

---

## 7. NBA: minutes trend and S540-1

### 7.1 Minutes change (SD 4.01 min) on Kalshi legs (9,947; 15 dates; 4,522 at 85c+)

| Cut | n | b (z) |
|---|---|---|
| All | 9,947 | −0.028 (−0.68) |
| 85c+ | 4,522 | −0.072 (−1.07) |
| 85c+, Dec 3–14 / Dec 15–25 | 2,427 / 2,095 | −0.043 (−0.41) / −0.109 (−1.49) |
| 85c+ points / assists / threes | 1,057 / 1,004 / 1,174 | −0.081 (−0.92) / −0.104 (−0.61) / +0.061 (0.49) |
| 85c+ rebounds | 1,287 | **−0.166 (−3.37)** |
| 85c+ NO / YES | 3,179 / 1,343 | −0.059 (−0.61) / −0.099 (−0.86) |
| Rim-pressure change, 85c+ | 4,522 | +0.037 (0.47) |

The NHL sign does not transfer: NBA minutes slopes are negative or null. The rebounds cut fails on three counts. Its 20-shift placebo has mean −0.044 and SD 0.087, so the observed value is only −1.4 placebo SD. Its cells are U-shaped: NO gainers +5.9, NO decliners +5.7, steady +0.5. And it has no mechanism. Dead. NBA *PROT YES floors at 85c+: minutes decliners +2.3 pp, rest +1.8 (n 101 / 1,242). Rim-pressure star decliners −1.4 (n 70), star rest +1.3 (n 341). No floor veto.

### 7.2 S540-1 (points NO 85c+ on rim-pressure gainers, rz ≥ +1)

| Cell | n | Hit | Mid | Gap |
|---|---|---|---|---|
| Gainers | 99 | 84.8% | 90.4% | **−5.5** |
| Rest | 714 | 91.5% | 90.5% | +1.0 |
| Gainers, Dec 3–14 / Dec 15–25 | 66 / 33 | 86.4 / 81.8% | 90.2 / 90.8% | −3.8 / −9.0 |
| 20-shift placebo | 78–114 each | n/a | n/a | mean +1.02, SD 2.71; 1 of 20 ≤ −5.5 |
| Minutes gainers (mz ≥ +1), points NO 85c+ | 165 | 91.5% | 90.7% | +0.8 |
| Points NO 85c+, all | 813 | n/a | n/a | +0.1 |

The gap is about −2.4 placebo SD and holds in both halves. Against that, CLA-540 measured −2.2 pp on n 83 with another price field, so the size depends on the definition. Rim-pressure change does not move points in the full population (z −0.06). And the minutes channel, which is the transferable one, shows nothing here. **S540-1 stays a shadow note**, flagged "definition-sensitive, no mechanism". It and S590-1 share a direction ("NO ceilings on recent risers miss"), but through different channels: rate in NBA, exposure in NHL. That is not one cross-sport law, and neither cell should be cited as support for the other.

---

## 8. NCAAB, NFL, NCAAF

- **NCAAB** (`ncaab_feat540.jsonl`, n 11,540). Minutes persistence share 0.529 vs 0.293 (total 0.90). The minutes trend carries to next minutes (+0.184 per minute against the last-10 mean, z 13.3) but not to points against the last-10 mean (+0.008, z 0.65). Exposure is a real state with no scoring channel. There is no priced NCAAB player panel, and NCAAB stays off live tickets. For Dabble, nothing passes.
- **NFL.** CLA-540's RB usage cut (+0.28 carries per YPC, z 3.3) is already in the CLA-081 rungs and flips in 2026. CLA-524 found NFL snap jumps carry 64%. The exposure state is therefore known and modelled. I did not rerun it: 2026 week 16+ (Dec 24–28) is sealed, and no outcome-joined Kalshi ladder panel exists.
- **NCAAF.** No per-game history (CLA-540). Closed.

---

## 9. Impact on each leg class

| Leg class | Effect found | Recommendation |
|---|---|---|
| *PROT YES star floors 85c+/90c+ | NBA: minutes and rim decliners hit at or above the mid (+2.3, −1.4 star rim, n ≤ 101). NHL: no *PROT YES props. MLB: velocity gate unchanged (CLA-307 P6) | **No veto.** *PROT stays on every YES prop. Protected floors stay 96c+. Switch player rather than drop to a tighter rung when a safer rung is capped |
| Right-tail breakouts (YES ≤ 30c) | NHL TOI gainers carry +0.02 points per SD: too small for a breakout selector. NBA panel has 7 such legs | No selector |
| Independent extreme tail-total/spread boosters | Team-level exposure is the game clock. No player exposure state maps to totals. MLB starter workload trend moves BF (+0.32 per SD), not runs, and CLA-354 found velocity class does not move totals | No booster input |
| NO player ceilings | S590-1: NHL TOI-gainer 2+ point NO ceilings at 85–90c, −12 pp (n 78). S540-1: NBA rim-gainer points NO −5.5 (n 99) | NO ceilings stay avoided on live Kalshi tickets (standing orders). Both cells go to the shadow ledger only |
| Dabble 16-leg accuracy | NHL points unders on TOI gainers are the only cell with a mechanism | Shadow tag only. If Blaine later approves it, the action is **swap the player** inside the 16, never shrink the slip. Dabble stays exactly 16 legs |
| Combo multiplier efficiency | No veto, so no forced swap toward cheaper legs | No change |
| Pre-bet audit | n/a | Add `toi_change_z` (NHL), `min_change_z` (NBA/NCAAB) and `pitch_change_z` (MLB) to the pre-bet snapshot as **information only** |
| Post-mortem | NHL points NO ceiling misses on TOI gainers are attributable | The grader tags misses with `exposure_flag` so the S590-1 forward count accrues automatically |

---

## 10. Spec

### 10.1 Feature definitions (exact; use only games that tipped before the prediction timestamp)

For player *i*, take prior appearances with positive exposure, newest first. `R` is the first 3; `B` is the next 10 (MLB: 8 same-season starts; NFL: 8). Require |R| = 3 and |B| ≥ 5.

| Sport | `exp` (exposure) | `rate` | SD of exposure change (training) | Eligibility |
|---|---|---|---|---|
| NHL | mean TOI (min) | Σ SOG / Σ TOI × 60 | 1.773 min (rate 3.102) | ≥ 8 prior games with TOI > 0 |
| NBA | mean minutes | Σ (rim + FTA) / Σ min × 36 | 4.01 min (rate 2.80) | mean minutes ≥ 15 in R and in B |
| NCAAB | mean minutes | Σ (2PA + FTA) / Σ min × 40 | estimate in training window | mean minutes ≥ 15 in R and in B |
| MLB | mean pitches | velocity per CLA-259 | 7.62 pitches | no opener, ≥ 8 same-season starts |

`exp_change = mean(R.exp) − mean(B.exp)`; `exp_z = exp_change / SD`. `exposure_flag` = `GAIN` if `exp_z ≥ +1`, `DROP` if `exp_z ≤ −1`, `STEADY` otherwise, and `MISSING` if not eligible.

S590-1 tag fires when sport = NHL, market = KXNHLPTS, side = NO, threshold ≥ 2, 0.85 ≤ mid < 0.90, and `exposure_flag = GAIN`. The 90c+ band is **excluded** because the sign is opposite there.

### 10.2 Prototype (Python; **not executed**: `python3` is refused in this runner. The jq programs in `CLA-590_scripts/README.md` are the reference that ran)

```python
from dataclasses import dataclass
from typing import Optional, Sequence

EXP_SD = {"NHL": 1.773, "NBA": 4.01, "MLB": 7.62}   # CLA-590 training windows
RATE_SD = {"NHL": 3.102, "NBA": 2.80}

@dataclass
class App:
    tip_utc: str     # ISO-8601, must be < asof_utc
    exp: float       # TOI min / minutes / pitches
    num: float = 0.0 # rate numerator (SOG, rim + FTA)

def exposure_state(hist: Sequence[App], asof_utc: str, sport: str,
                   n_recent: int = 3, n_base: int = 10, min_base: int = 5,
                   min_minutes: Optional[float] = None) -> dict:
    past = sorted((a for a in hist if a.tip_utc < asof_utc and a.exp > 0),
                  key=lambda a: a.tip_utc, reverse=True)
    if len(past) < n_recent + min_base:
        return {"exposure_flag": "MISSING", "why": "FEW_APPEARANCES"}
    R, B = past[:n_recent], past[n_recent:n_recent + n_base]
    eR = sum(a.exp for a in R) / len(R)
    eB = sum(a.exp for a in B) / len(B)
    if min_minutes is not None and (eR < min_minutes or eB < min_minutes):
        return {"exposure_flag": "MISSING", "why": "LOW_MINUTES"}
    z = (eR - eB) / EXP_SD[sport]
    out = {"exp_recent": eR, "exp_base": eB, "exp_change": eR - eB, "exp_z": z,
           "recent_n": len(R), "base_n": len(B),
           "exposure_flag": "GAIN" if z >= 1 else "DROP" if z <= -1 else "STEADY"}
    if sport in RATE_SD:
        rR = sum(a.num for a in R) / sum(a.exp for a in R)
        rB = sum(a.num for a in B) / sum(a.exp for a in B)
        scale = 60.0 if sport == "NHL" else 36.0
        out["rate_z"] = (rR - rB) * scale / RATE_SD[sport]
    return out

def s590_tag(sport: str, market: str, side: str, threshold: int, mid: float, state: dict) -> bool:
    return (sport == "NHL" and market.startswith("KXNHLPTS") and side == "no"
            and threshold >= 2 and 0.85 <= mid < 0.90
            and state.get("exposure_flag") == "GAIN")
```

Shadow writer rule: compute for every candidate leg at pool-build time, write one row, and **never** change a price, rank or selection. `action` is always `"none"`.

### 10.3 Shadow output schema `cla590.xsport.exposure_state.shadow.v1`

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla590.xsport.exposure_state.shadow.v1` |
| `asof_utc` | str | Pool-build time; every input appearance tipped before it |
| `sport`, `event_id`, `ticker`, `side`, `threshold` | str/str/str/str/int | Kalshi leg identity (Dabble: slip leg id) |
| `player_id`, `player_name` | str | |
| `price_bid`, `price_ask`, `price_mid` | num | Mid = (bid + ask)/2 is the leg probability (standing finding) |
| `model_p` | num or null | Production pmf probability where one exists |
| `exp_recent`, `exp_base`, `exp_change`, `exp_z`, `recent_n`, `base_n` | num/int | §10.1 |
| `rate_z` | num or null | NHL/NBA rate marker (information only; null family) |
| `exposure_flag` | str | GAIN / DROP / STEADY / MISSING |
| `s590_tag`, `s540_1_tag` | bool | S540-1 = NBA points NO, mid ≥ 0.85, rim-pressure rate z ≥ +1 |
| `action` | str | always `none` |
| `source_files` | list[str] | Paths, no secrets |
| `outcome`, `hit`, `graded_utc` | num/int/str | Filled by the grader after settlement |

### 10.4 Promotion criteria for S590-1 (all required; none met today)

1. **Forward only.** At least 300 tagged NHL NO 2+ point legs at 85–90c, graded after the shadow starts, and at least 1,500 untagged comparison legs in the same band.
2. **Against the market.** Offset slope on `exp_z` against the Kalshi mid with the pre-registered sign (b > 0 under the §5 convention), date-clustered t ≥ 3.0, same sign in both calendar halves of the forward window.
3. **Placebo.** 20 within-date shifts (n·j/21) give |mean| < 1 placebo SD and at most 1 shift at or beyond the observed value.
4. **Calibration.** Walk-forward Brier improvement against the mid in the 85–90c NO band on at least 20 forward slates. The 90c+ band must show no harm, or the tag stays restricted to 85–90c.
5. **Ticket level.** For Dabble: a date-paired replay of "swap a tagged NHL under for the next best untagged leg, keep 16 legs" beats a placebo swap on slip hit rate. For Kalshi: none, because NO ceilings are not used.
6. **Ledger.** Counted in the multiple-testing ledger (§11), Holm-adjusted with CLA-560 S560-2 as one family, with one untouched holdout slate.
7. **Blaine has seen it and said yes.**

Sunset: if the forward slope is below t 1.0 after 300 tagged legs, close S590-1 and S560-2 together.

---

## 11. Multiple-testing ledger entry

Looks in this brief, counted generously. NHL: persistence 7 fits × 2 coefficients, mechanism 5 × 2, legs 10 fits, 13 cells, 2 placebo distributions, 4 walk-forward/out-of-sample scores, 9 Dec 26 and full-panel cells. NBA: 13 fits, 14 cells, 2 placebo distributions, 7 rebound checks, 1 persistence. MLB: 6 fits × 2 plus 4 seasons. NCAAB: 5. **About 125 looks.** The Holm threshold at 125 looks is |z| ≈ 3.55.

- Passing: the *state* facts (NHL TOI persistence z 40, NBA/NCAAB minutes persistence z 20–33, MLB BF vs production z 10.1 in all 4 seasons). These are facts about the data, not leg edges.
- Largest leg-level statistics: NBA rebounds minutes z −3.37 (fails placebo), NHL TOI 85c+ z 2.59 / all-price z 2.61. **No leg result passes.**

Family status:
- `cross_sport_stuff_decline_proxy`: **closed** (CLA-540), confirmed. Rate markers are level-only in NHL as well, now measured per 60.
- `cross_sport_exposure_state`: **new family, opened and mostly closed on the same day**. NBA and NCAAB are closed (priced or no scoring channel). NFL is modelled (CLA-081/524). MLB merges into S560-3 / F534-MLB-1. NHL stays open as shadow S590-1, merged with S560-2.
- S540-1: shadow, re-graded "definition-sensitive, no mechanism".

---

## 12. Caveats

- Population OLS z values are iid, not clustered. With many players and dates, clustering would widen them, which matters for the NHL points mechanism (z 2.81) but not for the persistence facts. Leg slopes are date-clustered.
- The NHL leg panel has 14 slate dates to Dec 22 plus Dec 26. Date-clustered SEs with about 15 clusters are themselves noisy.
- The NHL leg outcome field `w` was checked against `ypts` and the threshold: NO wins when points < threshold on 2,362 of 2,363 NO legs (1 mismatch). Quotes are the last pre-tip quote from CLA-511.
- MLB `pbf`/`ppit`/`pkbf` are the production as-of projections carried in CLA-259's extract. I did not re-verify their as-of construction here; CLA-259/560 treated them as as-of.
- The NBA panel joins by player name and date. CLA-540's join gives the same 9,947 rows.
- The 85–90c NHL cell (n 78) is a band split chosen after seeing the 90c+ reversal. It is reported as the location of the effect, not as a tested result. The pre-registered forward test in §10.4 applies to it.

---

## 13. Reproduction

Folder `research/claude_architect/reports/CLA-590_scripts/`:

| File | What |
|---|---|
| `nhl_feat590.jsonl` | 11,358 NHL skater-games: R3/B10 SOG/60 (`rR`,`rB`), TOI (`tR`,`tB`), SOG/points per game, production `sm`,`pm`,`ps1`,`ps2`,`pp1` |
| `nhl_box_sg590.jsonl` | 17,712 skater-games from `data/raw/nhl_box` (ids ≤ 2026020611, dates < Dec 27): `g`,`date`,`id`,`dm`,`m` TOI,`s`,`p` |
| `nhl_legs590.jsonl` / `nhl_legs590b.jsonl` | KXNHLPTS legs joined to features (sg-based to Dec 22 / box-based to Dec 26) |
| `nba_feat590.jsonl`, `nba_legs590.jsonl` | NBA rim-pressure and minutes windows; 9,947 joined Kalshi legs |
| `mlb_exp590.json` | 10,503 MLB starts with pitch/BF windows |
| `out_*.json` | Every table above, one file per section |
| `README.md` | Program notes |
