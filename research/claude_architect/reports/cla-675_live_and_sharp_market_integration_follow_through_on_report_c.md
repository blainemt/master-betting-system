# CLA-675 — Live and sharp-market integration: follow-through on CLA-645 (Gap context)

Claude Architect, Worker 8. Written 2026-12-28. Research, spec and prototype only. I placed no orders, sent no RFQs, opened no SQLite database, edited no production code, restarted nothing and committed nothing. I read no result for any game on or after 2026-12-27. The new path extract keeps only tracker rows whose tip is before Dec 27, and outcomes come only from `CLA-637_scripts/legs637.jsonl`, which ends on Dec 26.

**Runner limits.** `python3 -c` needed approval in this runner, so every number comes from inline `jq`. The programs are saved verbatim in `CLA-675_scripts/README.md`. `CLA-675_scripts/gate675.py` is a prototype of the v2 gate. **I did not execute it.** I read `research/live_snipe/fast_parlay_placer.py` and did not change it. For one Dec 26 bet record, I listed field names only.

---

## 0. Bottom line

CLA-645 found that a screened leg loses money only when it is placed on a stale screening price. Once a leg is re-quoted, the current Kalshi mid is its probability. This follow-through asks four questions:

1. How stale can a screen get before it must be rebuilt?
2. When in the day do 90c+ legs move against us?
3. Does the production placer already enforce the CLA-645 gates?
4. Do the open items CLA-645 left (the NHL model edge, path memory, injury news in the tracker, the CLA-184 sign question) change anything?

**What to use. These are process gates. All of them need Blaine's sign-off before live use.**

- **(F1) Rebuild the screen after 120 minutes.** Take a 90c+ clean-book screen quote. The share whose mid has fallen by 2c or more by placement rises with the screen's age:
  - under 2 h: 2.0%
  - 2–4 h: 3.4%
  - 4–8 h: 5.1%
  - 8–16 h: 8.9%
  - over 16 h: 11.2%

  That is 32,356 legs and 27,338 screen-quote cells. The same ordering holds in both walk-forward windows: 1.8 / 4.5 / 9.8 / 10.8% on Dec 3–16 and 2.2 / 3.5 / 6.9 / 11.9% on Dec 17–26. In every age bin those AGAINST legs hit 83–88%, against a screening ask of 92–93%. A re-quote prices them correctly, but only a re-screen finds the replacement legs. CLA-645 found ADD_LATE legs hit 93.9%.
- **(F2) Qualify on the mid, inside a 5c book. The placer qualifies on the ask, inside an 8c book.**
  - `fast_parlay_placer.py` does re-quote every leg at placement (`refresh_leg`), so CLA-645 rule R1 is already live in that sense.
  - But it applies `--min-price` to the refreshed **ask** and allows spreads up to `--max-spread 0.08`.
  - Legs at a 90–99c ask with a 6–8c book hit **91.4%** against an ask of **95.8** (−4.3 pp, 605 legs, 268 games). Against their mid they were −1.0 (SE 1.4).
  - Legs with an ask of 90c or more but a mid under 90c are **14.7%** of everything a 90c ask floor admits. They hit **89.8%** (1,767 legs), so they fail a 90% probability floor, and they are calibrated to their 89.0 mid.
  - The fix is a spec change (§5): width ≤ 5c, bid ≥ 0.30, and floor on the mid.
- **(F3) Three more placer gaps, spec only.**
  - **Live block.** The live-game count comes from the pool `phase` field, not from a tip-time check made at placement. CLA-649 found the Kalshi fallback start runs 3 h late.
  - **96c `*PROT` band.** There is no class-specific 96c floor for `*PROT` YES. `--min-price` is one global number.
  - **Stale model edge.** The shared-leg-cap exemption uses `model_p − side_ask`, where `model_p` comes from the pool at screen time. CLA-645 showed the model must never lift a leg above the mid.
- **(F4) Timing.** The placement mid is calibrated from 1 to 12 h before tip. By time to tip:

  | Time to tip | Hit − mid (pp) | SE |
  |---|---:|---:|
  | 1–3 h | +0.04 | 0.33 |
  | 3–6 h | +0.12 | 0.37 |
  | 6–12 h | −0.11 | 0.37 |
  | 12–24 h | −1.05 | 0.56 |

  So placing early after the injury checks is fine on calibration. Screening early and placing late is not.

  The hazard of a 2c move against the leg is highest late for NBA: 2.25% per leg-hour at 1–3 h before tip, against 0.54% at 3–6 h. For NHL it peaks at 6–12 h (1.68%), the morning-skate and goalie window. The tracker has almost no quotes inside the final hour (18 pairs), so placement inside T−60 min is untested.

**What not to build (closed or null).**

- **NHL model over mid: closed.** CLA-645 left this as a watch item. Paired, game-clustered Brier of `cal_p` against the mid gives −0.00023 (SE 0.00054, z −0.42, 2,375 legs, model better on 6 of 15 days). Raw `model_p` from Dec 10 gives −0.00049 (z −0.30). NBA `cal_p` ties the mid (z +0.88). NCAAB `cal_p` loses (z −6.5).
- **Path memory: null.** Take legs whose mid dipped 2c or more below their placement mid at some earlier quote and then recovered. They hit their placement mid: +0.05 pp (4,791 legs). The gate needs only the current quote.
- **Up-steam at the final interval: null.** Legs whose mid rose 2c or more in the last interval hit −1.2 pp against the mid (372 legs, naive SE 1.4). S645-1 stays a shadow flag.
- **Injury news inside the tracker cannot be tested.**
  - `proj_min` did not change between first and last quote on 3,268 of 3,269 NBA 90c+ player legs.
  - Own-status changes cover 50 legs.
  - Only 10 NBA players dropped out of the tracker before tip.

  R6 (news hold) still rests on CLA-114's 10–20 minute latency. It needs real ESPN status stamps written into the shadow row.
- **CLA-184 against CLA-645, the single-sport sign: reconciled.**
  - CLA-184's "keep" is the ask product divided by the fill price, so ln keep = −ln(P/A).
  - CLA-184's +0.27 ln keep and CLA-645's −0.24 ln(P/A) therefore say the same thing: single-sport fills pay better.
  - They overlap on the Dec 17–26 fills, so they are **not** independent confirmations.

**Two new shadow leads, neither promotable.**

- **S675-1 (fresh drop).** The mid fell 2c or more within 75 minutes before the placement quote. Dec 3–16: −6.6 pp against the mid (38 legs, SE 5.8). Dec 17–26: −1.5 pp (19 legs, SE 7.2).
- **S675-2 (overnight mid).** A placement quote 12–24 h before tip. Dec 3–16: −0.72 pp (2,153 legs, SE 0.58). Dec 17–26: −1.68 pp (1,146 legs, SE 1.21).

---

## 1. Scope and compliance

- **Sports.** NBA, NCAAB and NHL carry per-leg Kalshi quote paths in `research/forward_tracker/log.jsonl`. NFL, NCAAF and MLB come in only through CLA-645 §3.6, the sportsbook-steam tail tables, which I did not re-run. No soccer, tennis, UFC or other sports.
- **Standing rules carried into the spec:**
  - Protected Picks on every Kalshi parlay, and `*PROT` on every YES player prop, with an ask of 96c or more (CLA-184/274/296).
  - No NCAAB legs on live Kalshi tickets (`BLOCK_SPORT` in the prototype). The NCAAB numbers here apply to Dabble and research only.
  - Dabble slips are exactly 16 legs.
  - If the safer rung is at its exposure cap, switch to another player; never step to a tighter rung.
  - Stakes in dollars.
- **Walk-forward.** Dec 3–16 is training and Dec 17–26 is testing. No parameter in this report was fitted on the test window. The 120-minute threshold is read from the pooled curve, and the same ordering holds in both windows (§3.1).
- **Information timing.** Every screen and placement quote is a pre-tip tracker quote. Outcomes are joined only after the features are built.

## 2. Data

| File (under `research/claude_architect/reports/`) | Rows | Built from |
|---|---:|---|
| `CLA-675_scripts/paths_raw.jsonl` | 32,773 legs | `forward_tracker/log.jsonl` rows with a pre-tip quote and tip before Dec 27. Each leg holds every quote as `[t, ask, bid, cal_p, injury, proj_min, model_generated]` |
| `CLA-675_scripts/paths.jsonl` | 32,356 legs | Plus outcome `y` from `CLA-637_scripts/legs637.jsonl`. NBA 15,312, NCAAB 14,615, NHL 2,429; 22 dates; 218,813 quotes (mean 6.8 per leg) |
| `CLA-645_scripts/e645.jsonl` | 32,356 legs | First and last quote per leg (re-used for Q5, Q7, Q8) |
| `live_snipe/fast_parlay_placer.py` | — | Read-only code inspection (§4) |

**Definitions.**

- Clean book: width ≤ 5c and bid ≥ 0.30.
- Mid `m = (ask + bid)/2`.
- AGAINST: the mid fell by 2c or more between the screen quote and the placement quote.
- Placement = the last pre-tip tracker quote. Screen age = placement time − screen time.
- In Q1 and Q6, each leg contributes at most one screen quote per age bin: the latest quote in that bin.
- SEs are game-clustered unless marked naive.

---

## 3. Results

### 3.1 Staleness curve: the AGAINST share grows with screen age, and AGAINST legs lose against the screen in every bin

Pooled Dec 3–26. Screen quote clean and 90–99c (`q1_staleness_curve.json`):

| Screen age | n | Games | P(AGAINST) | Hit | Screen ask | Hit − screen ask | AGAINST n | AGAINST hit | AGAINST screen ask | AGAINST place mid | Brier, screen mid → place mid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 30–60 min | 2,566 | 635 | 2.0% | 92.2 | 94.1 | −1.9 | 52 | 88.5 | 92.9 | 88.8 | 0.0712 → 0.0711 |
| 1–2 h | 4,779 | 794 | 2.0% | 92.7 | 94.0 | −1.3 | 95 | 88.4 | 92.2 | 88.0 | 0.0665 → 0.0665 |
| 2–4 h | 6,280 | 820 | 3.4% | 92.9 | 94.0 | −1.1 | 211 | 83.4 | 92.7 | 88.5 | 0.0655 → 0.0654 |
| 4–8 h | 6,853 | 727 | 5.1% | 92.5 | 93.8 | −1.2 | 349 | 87.1 | 92.2 | 87.9 | 0.0682 → 0.0681 |
| 8–16 h | 4,826 | 640 | 8.9% | 92.1 | 94.0 | −1.9 | 427 | 87.4 | 92.8 | 88.1 | 0.0723 → 0.0722 |
| 16 h+ | 2,034 | 372 | 11.2% | 91.5 | 93.9 | −2.4 | 227 | 83.3 | 92.7 | 87.6 | 0.0766 → 0.0761 |

(The tracker re-quotes about hourly, so there is no bin under 30 minutes.)

Walk-forward split (`q6_staleness_wf.json`, `q6b_staleness_wf_se.json`). AGAINST cells:

| Window | Screen age | P(AGAINST) | AGAINST n | Hit − screen ask (SE) | Hit − place mid (SE) | Expected misses avoided per 16 legs |
|---|---|---:|---:|---:|---:|---:|
| Dec 3–16 | < 2 h | 1.8% | 82 | −5.6 (3.7) | −1.4 (3.8) | 0.018 |
| Dec 3–16 | 2–8 h | 4.5% | 287 | −9.3 (2.7) | −4.8 (2.7) | 0.072 |
| Dec 3–16 | 8–16 h | 9.8% | 318 | −6.0 (2.1) | −1.4 (2.1) | 0.091 |
| Dec 3–16 | 16 h+ | 10.8% | 150 | −6.7 (3.2) | −1.6 (3.3) | 0.097 |
| Dec 17–26 | < 2 h | 2.2% | 48 | −4.8 (5.4) | −0.8 (5.4) | 0.017 |
| Dec 17–26 | 2–8 h | 3.5% | 88 | −0.7 (3.7) | +3.7 (3.7) | 0.012 |
| Dec 17–26 | 8–16 h | 6.9% | 109 | −3.6 (3.9) | +1.0 (3.9) | 0.037 |
| Dec 17–26 | 16 h+ | 11.9% | 77 | −14.7 (5.4) | −9.7 (5.4) | 0.316 |

"Expected misses avoided" = 16 × P(AGAINST) × (non-AGAINST hit − AGAINST hit). It assumes each dropped leg is replaced by an average non-AGAINST leg from the same bin.

Reading:

- **The AGAINST share is the stable part.** It roughly doubles from under 2 h to 8–16 h, and it rises again after 16 h, in both windows.
- **The AGAINST loss against the screening ask is negative in 8 of 8 cells.** Against the placement mid it is negative in 6 of 8. None of the cells is significant on its own, and pooled it is about −1 pp (CLA-645: −0.6). So the placement mid is the right price, and no extra haircut is needed.
- **The two mids score the same on Brier.** Re-pricing the same set of legs barely changes the score. The value comes from dropping AGAINST legs and refilling the slot from a fresh screen.
- **Threshold.** The AGAINST share stays at about 2% up to a 2-hour screen and then rises. Rule R9: a screen older than 120 minutes must be **rebuilt** (fresh pool, so ADD_LATE legs enter), not just re-quoted. `prewarm_pool.py --loop --interval-min 15` already exists to keep a pool this fresh.
- **Size for a 16-leg slip screened 16 h+ ahead.** Dropping the AGAINST legs avoids 0.10–0.32 expected misses. At about 0.925 per leg, P(16/16) moves from about 28.7% to between 31.9% and 40.3%, assuming independent legs. For screens under 2 hours old the gain is about 0.02 misses, which is noise.

### 3.2 When legs move against us: down-move hazard by time to tip

Consecutive tracker quote pairs, earlier quote clean and 90c+ (`q2_drop_hazard_by_lead.json`). The hazard is ≥2c drops per leg-hour.

| Time to tip | Pairs | Median gap (h) | Drops | Hazard, all | NBA | NCAAB | NHL |
|---|---:|---:|---:|---:|---:|---:|---:|
| < 1 h | 18 | 1.0 | 0 | — | — | — | — |
| 1–3 h | 7,713 | 1.0 | 142 | 1.61% | **2.25%** | 1.20% | 0.93% |
| 3–6 h | 11,613 | 1.1 | 137 | 0.71% | 0.54% | 0.85% | 0.51% |
| 6–12 h | 16,804 | 1.0 | 285 | 0.93% | 0.88% | 0.88% | **1.68%** |
| 12–24 h | 5,038 | 4.8 | 182 | 0.64% | 0.60% | 0.67% | — |
| 24 h+ | 1,016 | 1.1 | 38 | 1.31% | 1.94% | 0.73% | — |

- **NBA:** late news (the afternoon injury report and the final statuses) makes 1–3 h before tip the riskiest window, at four times the 3–6 h rate. Re-quote within 5 minutes of placement, and never place on an NBA quote from more than 60 minutes before inside T−3 h.
- **NHL:** risk peaks at 6–12 h (morning skate and goalie confirmation). The standing rule to wait for goalies (about 2:30 PM PT) is the right gate.
- **The tracker has no pairs inside the final hour.** Placement at T−60 min or later is unmeasured. The shadow log must cover it before any claim is made.

### 3.3 Placing early is calibrated; overnight quotes run about 1 pp high (S675-2)

Latest clean 90c+ quote per leg in each time-to-tip bin (`q9_mid_calibration_by_lead.json`, `q9b_overnight_mid_wf.json`):

| Time to tip | n | Games | Hit | Mid | Hit − mid (SE) | Hit − ask | Brier (mid) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1–3 h | 10,092 | 891 | 92.8 | 92.8 | +0.04 (0.33) | −1.1 | 0.0658 |
| 3–6 h | 7,661 | 785 | 92.9 | 92.8 | +0.12 (0.37) | −1.1 | 0.0655 |
| 6–12 h | 7,294 | 630 | 92.4 | 92.6 | −0.11 (0.37) | −1.4 | 0.0690 |
| 12–24 h | 3,299 | 516 | 91.6 | 92.7 | **−1.05 (0.56)** | −2.7 | 0.0757 |
| 24 h+ | 489 | 166 | 92.8 | 93.0 | −0.15 (1.27) | −1.8 | 0.0643 |

- By sport, every 1–12 h cell is within ±0.8 pp, with SEs of 0.5–1.5.
- The 12–24 h cell is −1.19 for NBA (SE 0.81) and −0.94 for NCAAB (SE 0.78).
- Walk-forward, the 12–24 h cell is −0.72 (SE 0.58, 2,153 legs, 7 of 13 days negative) on Dec 3–16 and −1.68 (SE 1.21, 1,146 legs, 5 of 7 days) on Dec 17–26.
- The direction holds, but the effect is not significant in either window.
- **Shadow flag S675-2 only.** Operationally, place in the T−12 h to T−1 h window, after the injury checks, and do not place overnight lines the evening before. That respects "place early after injury checks" without leaning on an unproven haircut.

### 3.4 Last-interval moves and path memory

Legs with three or more quotes and a clean 90c+ placement quote (`q4_last_move_and_path_dip.json`, `q4b_fresh_drop_wf.json`):

| Cell | n | Games | Hit | Place mid | Hit − mid | SE |
|---|---:|---:|---:|---:|---:|---:|
| Last interval fell ≥ 2c | 71 | 62 | 88.7 | 90.6 | −1.9 | 3.7 (naive) |
| … and within 75 min (S675-1) | 42 | 39 | 83.3 | 90.6 | −7.3 | 5.7 (naive) |
| Last interval flat | 8,995 | 882 | 93.5 | 93.1 | +0.4 | 0.3 (naive) |
| Last interval rose ≥ 2c (S645-1 re-check) | 372 | 220 | 92.2 | 93.4 | −1.2 | 1.4 (naive) |
| Path dipped ≥ 2c below place mid, then recovered | 4,791 | 770 | 93.5 | 93.4 | +0.05 | 0.35 (naive) |
| Path dipped ≥ 4c below, then recovered | 2,910 | 627 | 93.6 | 93.6 | −0.02 | 0.45 (naive) |
| No dip | 4,647 | 762 | 93.3 | 92.7 | +0.6 | 0.4 (naive) |

The fresh drop, walk-forward, on legs with two or more quotes: Dec 3–16 had 38 legs at −6.6 pp (clustered SE 5.8), and Dec 17–26 had 19 legs at −1.5 pp (SE 7.2).

- **Path memory is null.** A leg that dipped and recovered is priced correctly by its current mid. Many of these "dips" are early quotes on wide books, whose mid is low.
- **S675-1 is consistent in sign, but its sample is tiny.** It is a shadow flag, not a gate. The cheap operational form is to re-quote once after 10 minutes, and it carries no accuracy claim.

### 3.5 Model against mid: the NHL watch item is closed

Paired Brier gain of the model over the mid, clean placement book, game-clustered (`q5_model_vs_mid_brier.json`):

| Sport | Field | Window | n | Games | Gain (model − mid) | SE | z | Days model better |
|---|---|---|---:|---:|---:|---:|---:|---|
| NBA | `cal_p` | Dec 3–26 | 14,640 | 117 | +0.00009 | 0.00011 | +0.88 | 13 / 18 |
| NCAAB | `cal_p` | Dec 3–26 | 13,233 | 730 | −0.00960 | 0.00147 | −6.52 | 3 / 20 |
| NHL | `cal_p` | Dec 3–26 | 2,375 | 110 | −0.00023 | 0.00054 | −0.42 | 6 / 15 |
| NBA | `model_p` | Dec 10–26 | 11,997 | 97 | −0.00372 | 0.00080 | −4.65 | 1 / 12 |
| NCAAB | `model_p` | Dec 10–26 | 8,033 | 450 | −0.01045 | 0.00216 | −4.83 | 2 / 13 |
| NHL | `model_p` | Dec 10–26 | 1,307 | 59 | −0.00049 | 0.00161 | −0.30 | 3 / 8 |

- I could not reproduce CLA-645's NHL figures (raw model 0.12076 against mid 0.12144). On all 1,350 NHL legs from Dec 10, I get mid 0.12464, `cal_p` 0.12566 and `model_p` 0.12491.
- With clustering, there is no NHL edge under any definition. The watch item is closed.
- NBA `cal_p` is ask-anchored (CLA-586), so it ties the mid.
- The model stays a tie-break within a tier only.

### 3.6 What the placer admits beyond CLA-645's clean book

Last quote, ask 0.90–0.99 (`q7_width_band_placer_gap.json`):

| Cell | n | Games | Hit | Ask | Mid | Hit − ask | Hit − mid (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Width ≤ 1c | 3,601 | 686 | 92.9 | 93.5 | 93.0 | −0.6 | −0.1 (0.4) |
| Width 2–5c | 7,823 | 919 | 93.6 | 94.6 | 93.2 | −1.0 | +0.4 (0.3) |
| **Width 6–8c (placer admits, CLA-645 rejects)** | 605 | 268 | 91.4 | 95.8 | 92.4 | **−4.3** | −1.0 (1.4) |
| … NBA only | 94 | 42 | 91.5 | 94.8 | 91.5 | −3.3 | 0.0 (3.2) |
| … NCAAB only | 507 | 223 | 91.3 | 95.9 | 92.6 | −4.6 | −1.3 (1.5) |
| Width > 8c (both reject) | 547 | 196 | 83.0 | 96.9 | 79.3 | −13.9 | +3.7 (2.0) |
| **Ask ≥ 90c, mid < 90c, width ≤ 8c** | 1,767 | 700 | 89.8 | 90.4 | 89.0 | −0.6 | +0.8 (0.8) |
| Ask ≥ 90c, mid ≥ 90c, width ≤ 8c | 10,262 | 948 | 93.9 | 95.0 | 93.8 | −1.1 | +0.1 (0.3) |

- In every band, the mid is the probability and the ask is not.
- An ask floor of 90c admits 14.7% of legs whose true probability is under 90%.
- A 6–8c book turns a 95.8c ask into a leg that hits about 91–92%.
- Both effects are invisible to the current placer filter, which checks `side_ask ≥ min_price` and `spread ≤ 0.08`.

### 3.7 The `*PROT` 96c band at placement: not testable on twins

The tracker has no `*PROT` YES legs (only 14 `*PROT` NO legs). On the standard NBA YES-floor twins (CLA-303: `*PROT` mid = standard mid), the mid is calibrated in both bands (`q8_yes_floor_96_band_at_place.json`):

- 96–99c: 113 legs, −0.4 pp against the mid (SE 1.9).
- 90–95c: 1,088 legs, −0.2 pp (SE 1.0).

Band transitions are tiny. Screened at 96c+ and placed under 96c: 39 legs. Screened under 96c and placed at 96c+: 12 legs. So the 96c rule still rests on placed `*PROT` history (CLA-184 F3: 96c+ hit 91 of 91, 90–95c hit 85.4%; CLA-296 −6 pp). R5 must be applied to the **placement** ask, because that is the price the band was measured on. The tracker cannot test it further.

### 3.8 Injury news: the tracker cannot carry it (dead end, logged)

- `proj_min` is constant along each leg's path: 3,268 of 3,269 NBA 90c+ player legs show no change between first and last quote. It is a model-file field (CLA-649), not a live feed.
- Own-status changes (Not listed ↔ Day-To-Day ↔ Questionable) cover 50 legs. The 31 adverse ones hit 96.8% against a 93.9 screening ask, and the 19 favourable ones hit 94.7% against 93.4 (`q3_nba_news_first_last.json`). Too few to read.
- Only 10 NBA players in 10 games dropped out of the tracker more than 90 minutes before their game's last quote.
- So R6 (news hold) stays a CLA-114 latency rule: Kalshi lags ESPN by 10–20 minutes. Validating it needs `espn_status_ts` per player and per same-team starter, written into the shadow row at screen and at placement (§6).

### 3.9 The CLA-184 / CLA-645 single-sport sign

- CLA-184 defines keep = (product of leg asks) / (fill price), the paid multiple over the posted multiple (its line 262). So ln keep = −ln(P/A).
- CLA-184's single-sport residual of +0.27 ln keep (19 fills, SE 0.06) is a fill **better** than control.
- CLA-645's −0.24 ln(P/A) (15 fills, SE 0.055) is also a **cheaper**, better fill.
- The two agree in sign and size. Both draw on the Dec 17–26 single-sport fills, though, so they are one confirmation, not two.
- R4 (prefer split-sport tickets when it is the same total stake in dollars) stands as a tie-break and process rule.

---

## 4. Production placer against the CLA-645 and CLA-675 gates (read-only inspection)

| Gate | CLA-645/675 spec | `fast_parlay_placer.py` today | Gap | Evidence |
|---|---|---|---|---|
| R1 re-quote at placement | GET every leg, price at the current quote | `refresh_leg` (line 315) refreshes ask and bid on every leg before `standing_rule_problems` | **None** | — |
| R1b floor on mid | `m_now ≥ floor` | `min_price ≤ side_ask` (line 378) | Admits ask ≥ floor with mid < floor | §3.6: 14.7% of admitted legs, 89.8% hit |
| R1a clean book | width ≤ 0.05 and bid ≥ 0.30 | `spread ≤ max_spread`, default 0.08 (lines 380, 1065) | Admits 6–8c books | §3.6: −4.3 pp against ask |
| R0 live block | Tip from ESPN or league at placement | `count_live_games` reads pool `phase` (line 514) | Stale or late phase | CLA-649: fallback start +3 h |
| R5 `*PROT` YES band | `ask_place ≥ 0.96` for `*PROT` YES | Global `--min-price` only | Missing unless the operator passes 0.96 and accepts losing boosters | CLA-184/296 |
| Model never lifts | `p_leg = mid`; model as tie-break only | `leg_edge` = pool `model_p` − fresh ask exempts legs from the shared-leg cap (lines 503, 551) | Stale model edge sets exposure | §3.5, CLA-645 §3.3 |
| R9 screen age | Pool ≤ 120 min old at placement, or rebuild | No pool-age check | Old pools miss ADD_LATE legs | §3.1 |
| R6/R7 holds | News and sharp holds | Not present | Needs `espn_status_ts` and per-book `last_update` | CLA-114, CLA-635 |
| R3 no in-play legs | Exclude started games | Only through pool phase | As R0 | CLA-645 §3.5, §3.8 |

**None of these is a code change in this brief.** Each one needs Blaine's sign-off before anyone edits live code.

---

## 5. Gate v2: exact rules (`cla675.gate_leg.v2`)

Evaluate them in order. The first rule that fires sets `action`. Prototype: `CLA-675_scripts/gate675.py` (not executed).

| Id | Condition at the placement re-quote | Action |
|---|---|---|
| R0a | Tip time unknown, or source not ESPN or league (pool `phase` or Kalshi fallback start) | `HOLD_TIP` |
| R0 | `now ≥ tip` | `BLOCK_LIVE` |
| R0n | Live Kalshi ticket and sport = NCAAB | `BLOCK_SPORT` |
| R10 | Placement quote older than 5 minutes | `HOLD_REQUOTE` |
| R9 | Screen (pool) quote older than 120 minutes | `HOLD_RESCREEN` (rebuild the pool, then re-gate) |
| R1a | Width > 0.05 or bid < 0.30 | `HOLD_BOOK` (once), then `DROP_BOOK` |
| R6 | ESPN status stamp for the player, or a same-team starter, within 20 minutes, and Kalshi `|m − m_prev| < 0.02` | `HOLD_NEWS` (20 minutes) |
| R7 | Book's own `last_update` ≤ 10 minutes old, devigged move ≥ 4 pts against the leg in the last 60 minutes, and Kalshi `|Δm| < 0.02` | `HOLD_SHARP` (re-quote in 10 minutes) |
| R5 | `*PROT` YES floor and `ask_place < 0.96` | `DROP_PROT_BAND`. Switch player; never step to a tighter rung |
| R2 / R1b | Qualifier < floor. The qualifier is `min(cal_p, m)` for NCAAB and `m` elsewhere | `DROP_REQUOTE` |
| — | Otherwise | `KEEP`, or `ADD_LATE` if the leg was not in the screen |

Then, for each surviving leg:

- `p_leg = m_place`. No steam, path, model, freshness or blend offset (§3.1, §3.4, §3.5).
- Rank within a tier by `p_leg`. Model disagreement is a tie-break only.
- `edge_exempt = False`. Do not exempt a leg from the shared-leg cap on pool `model_p`.
- The ticket is placeable only if no intended leg is in a `HOLD_*` or `BLOCK_LIVE` state.

Shadow flags. These never change the action:

- `STEAM_AGAINST`
- `S645_1_UPSTEAM`
- `S675_1_FRESH_DROP`: the last interval fell ≥ 2c within 75 minutes.
- `S675_2_OVERNIGHT`: the placement quote is 12–24 h before tip.
- `MODEL_MINUS_MID_GT5C`

### 5.1 Pseudocode

```
pool = load_pool(); if now - pool.generated_at > 120 min: rebuild_pool()        # R9
for leg in candidates:
    q = GET orderbook(leg)                                                        # R1, R10
    tip = espn_schedule(leg.game)                                                 # R0 source
    row = gate_leg(leg, q, now, floor=requested_floor, live_kalshi=True)
    shadow_write(row)
legs = [r for r in rows if r.action in (KEEP, ADD_LATE)]
if any(r.action startswith HOLD or == BLOCK_LIVE for r in intended): wait/requote; do not place
ticket = gate_ticket(legs, stake_usd=requested_stake, rfq_price=quote)            # RFQ_RICH check
```

### 5.2 Timing protocol (PT)

1. **Screen** with `prewarm_pool.py --loop --interval-min 15` so the pool is never more than 120 minutes old. Store `t_screen`, the ask, the bid and `cal_p` for each leg.
2. **Placement window**, after the injury checks: from T−12 h to T−1 h before each leg's tip. Avoid overnight placement on the evening before (S675-2). NBA inside T−3 h: only with a quote under 5 minutes old (hazard 2.25% per leg-hour). NHL: after goalie confirmations (about 2:30 PM PT).
3. **Re-quote** every leg within 5 minutes of submission. If more than 5 minutes have passed, or a status stamp has arrived, re-quote again.
4. **Never** include a leg whose game has started (checked against the ESPN or league tip time).
5. **Audit.** At placement, write the shadow row with the screen and placement quotes, `screen_age_min` and the flags. At grading, add `y`.

### 5.3 Dabble 16

- Blaine places Dabble slips himself, so the slip list we hand him is a screen.
- Each list carries `t_screen` and `valid_until = t_screen + 120 min`, plus "after goalies" on NHL slates.
- After `valid_until`, regenerate the list from a re-quote. Never re-use a morning list.
- Always exactly 16 legs, one per game where possible, priced at the mid or no-vig (`dabble_finalize` in the prototype raises an error rather than padding).
- For a list screened 16 h+ before Blaine places it, F1 is worth 0.10–0.32 expected misses per slip.

---

## 6. Shadow output schema

**`cla675.gate_leg.v2`.** One JSON line per candidate leg per placement re-quote. Proposed path: `research/live_tracker/shadow/cla675_gate_<date>.jsonl`. This brief wrote nothing there.

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla675.gate_leg.v2` |
| `leg`, `sport`, `leg_class` | str | ticker:side; core-6 sport; `prot_yes_floor` / `player_no` / `game_yes` / `game_no_booster` |
| `tip_ts`, `tip_source` | int, str | Authoritative start; `espn` / `league` / `kalshi_fallback` / `pool_phase` |
| `t_screen`, `t_place`, `screen_age_min`, `quote_age_min`, `lead_min_place` | int/num | Timing |
| `ask_screen`, `bid_screen`, `mid_screen` | num | Screen quote |
| `ask_place`, `bid_place`, `mid_place`, `width_place` | num | Placement quote |
| `drift`, `qual_place`, `floor`, `p_leg` | num | `p_leg = mid_place` |
| `edge_exempt` | bool | Always false in v2 |
| `news_age_min`, `espn_status_screen`, `espn_status_place`, `espn_status_ts` | num/str/int | **New, needed to validate R6** |
| `sharp_move_pts`, `sharp_update_age_min`, `sharp_book` | num/str | Per-book `last_update` from the Odds API response, not the cache-file age |
| `action` | str | KEEP / ADD_LATE / DROP_REQUOTE / DROP_BOOK / DROP_PROT_BAND / HOLD_TIP / HOLD_REQUOTE / HOLD_RESCREEN / HOLD_BOOK / HOLD_NEWS / HOLD_SHARP / BLOCK_LIVE / BLOCK_SPORT |
| `flags` | [str] | STEAM_AGAINST, S645_1_UPSTEAM, S675_1_FRESH_DROP, S675_2_OVERNIGHT, MODEL_MINUS_MID_GT5C |
| `y` | 0/1/null | Filled at grading only |

**`cla675.gate_ticket.v2`** carries `ticket_tag`, `n_legs`, `sports`, `any_live`, `any_hold`, `exp_miss = Σ(1 − p_leg)`, `p_all = Π p_leg`, `ask_product`, `rfq_price`, `ln_markup_resid` (CLA-645 fit: −0.541 + 0.203·ln(1/A), refit daily on earlier fills), `rfq_rich` (> 0.35 log), `split_sport_alt`, `stake_usd` and `placeable`.

---

## 7. Promotion criteria and multiple-testing ledger

**Ledger for this brief: about 102 tested cells.**

| Pass | Cells |
|---|---:|
| Q1 | 6 |
| Q2 | 20 |
| Q3 | 8 |
| Teammate vanish | 1 |
| Q4 | 13 |
| Q4b | 4 |
| Q5 | 6 |
| Q6 / Q6b | 8 |
| Q7 | 9 |
| Q8 | 7 |
| Q9 | 18 |
| Q9b | 2 |

Nothing is promoted, and no accuracy offset is proposed.

**Process rules R0a, R1a (5c), R1b (mid floor), R5 at placement, R9 (120 minutes) and R10 (5 minutes).** These are re-check and exclusion rules on the established mid anchor, so they do not need a t ≥ 3 alpha test. They do need Blaine's sign-off, and a 7-slate shadow run once the Dec 27+ window is unsealed for grading. Confirm all of these:

1. `DROP_BOOK` legs from the 6–8c band hit at least 2 pp below their placement ask.
2. `DROP_REQUOTE` legs from the mid-floor rule (ask ≥ floor, mid < floor) hit below the floor.
3. Legs dropped under R9 or as AGAINST hit at least 2 pp below their screening ask.
4. KEEP and ADD_LATE legs hit within ±1.5 pp of `p_leg`, with SE ≤ 1.0.
5. `tip_source ∈ {espn, league}` on at least 99% of rows, and no placed ticket carries a `BLOCK_LIVE` leg.
6. Shadow rows cover placements inside T−60 min (currently untested, §3.2).

**Shadow leads S675-1 and S675-2.** Promotion needs all of:

- An offset pre-registered on dates before the forward window.
- Forward t ≥ 3.0 on at least 400 legs across at least 10 dates.
- A Brier gain on at least 70% of forward days.
- An untouched holdout slate.
- Single-contract paper tests first.

S675-1 currently has 57 legs, so it is far from that bar.

**R6 and R7** cannot be validated until the shadow row carries `espn_status_ts` and the per-book `last_update`. They stay holds, not prices.

---

## 8. Impact on each priority

- **Protected star floors.** Apply the 96c `*PROT` YES band to the placement ask, by leg class, not through a global `--min-price`. If a floor's safer rung is at its cap, or the floor has slipped under 96c, switch player. Never step to a tighter rung.
- **Right-tail breakouts.** No late move adds accuracy. Up-steam in the final interval is −1.2 pp (null) and S645-1 is a shadow flag. Do not chase late up-moves.
- **Independent extreme tail-total and spread boosters.**
  - Qualify on the current mid inside a 5c book. Wide-book NO boosters at a 95c+ ask are where the 6–8c band sits.
  - Use the current devigged book for NFL, NCAAF and MLB boosters (CLA-645 §3.6).
  - A fresh sharp move not yet on Kalshi is a hold (R7), not an edge.
- **Dabble 16-leg accuracy.** Each list has a 120-minute validity, is finalized after the news windows, and is always exactly 16 legs. This avoids 0.10–0.32 expected misses on lists screened 16 h+ ahead.
- **Combo multiplier efficiency.**
  - No in-play legs.
  - Single-sport tickets as a tie-break; the sign is now reconciled (§3.9).
  - Use the `RFQ_RICH` check.
  - Dropping 6–8c-book legs also removes the legs whose ask most overstates their probability. The posted multiple then reflects real probability, not book width.
- **Pre-bet and post-mortem auditing.**
  - Every row stores `screen_age_min`, `tip_source` and both quotes.
  - A post-mortem can then separate three kinds of loss: a loss at a calibrated price, a loss on a stale screen (R9), and a loss on a wide book (R1a).
  - The placer's `--skip-audit` stays forbidden on live tickets.

## 9. Limits and traps

- **Proxy timestamps.** Placement is the tracker's last pre-tip quote, typically 1–3 h before tip. Real placements can come later. The tracker has no quotes inside the final hour.
- **Selected panel.** The tracker logs only model ≥ 0.70 legs that are not Out or Doubtful (CLA-637). The worst injury cases drop out of the panel.
- **Overlapping screen cells.** In Q1 and Q6, the same leg can contribute screens in several age bins. The bins are not independent; within a bin, SEs are game-clustered.
- **"Avoided misses" assumes a replacement.** It assumes the dropped leg is replaced by an average non-AGAINST leg from the same bin. In practice the replacement comes from a fresh pool, and CLA-645 found ADD_LATE legs hit 93.9%.
- **Wrong SE column.** In `q6_staleness_wf.json`, the `ag_se` column divides by games instead of legs. Use `q6b`.
- **Different panels from CLA-645.** Q5 uses clean placement books on all dates for `cal_p`, and Dec 10+ for `model_p`, so the numbers differ from CLA-645's walk-forward test panel. I could not reproduce CLA-645's NHL Brier pair.
- **Unverified line numbers.** The placer line numbers refer to the file as read on 2026-12-28. I did not run it.

## 10. Reproduction

All programs are in `research/claude_architect/reports/CLA-675_scripts/README.md`, with their outputs beside them:

- Extracts: `paths_raw.jsonl`, `paths.jsonl`
- Results: `q1_staleness_curve.json`, `q2_drop_hazard_by_lead.json`, `q3_nba_news_first_last.json`, `q4_last_move_and_path_dip.json`, `q4b_fresh_drop_wf.json`, `q5_model_vs_mid_brier.json`, `q6_staleness_wf.json`, `q6b_staleness_wf_se.json`, `q7_width_band_placer_gap.json`, `q8_yes_floor_96_band_at_place.json`, `q9_mid_calibration_by_lead.json`, `q9b_overnight_mid_wf.json`
- Prototype (not executed): `gate675.py`
