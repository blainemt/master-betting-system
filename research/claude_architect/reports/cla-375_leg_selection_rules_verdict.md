# CLA-375: Leg-selection rules from the "Verdict" heading (Dec 24 discovery note)

Worker 3, Claude Architect. Written Dec 27, 2026, 8:36–9:10 PM PT. This is research and spec only. No bets, RFQs, database opens, production edits, daemon restarts, commits or pushes. Python was refused in this runner, so every number below comes from inline `jq` passes over saved JSONL extracts. The passes are saved in `CLA-375_scripts/` and listed in its README. Results for games on Dec 27 or later were not opened. The worked example uses only pre-bet prices from the current prewarm pool.

---

## 0. Summary for Blaine (one minute)

The "Verdict" heading of `research/discovery/2026-12-24_discovery.md` reads: "No new edge. Two arXiv papers support parlay-markup and horizon-calibration hypotheses." CLA-187 and CLA-185 already tested both as pricing claims and rejected them as calibrators. This brief turns what survived into rules for choosing legs. Six findings matter:

1. **The leg probability is the tight mid, never the model alone.** Model legs rated 98%+ hit 92.3% (Dec 3–14, n 376) and 95.7% (Dec 15–25, n 278). The mid had a lower Brier score than `cal_p` in 8 of 8 band-by-fold cells. Clipping the model at 97% still lost to the mid in every cell.
2. **A quote taken 12 or more hours before start is provisional.** At the quote in force 12 hours out, tight 90–95c mids ran 1.4 pp (SE 0.9) and 1.6 pp (SE 1.5) above the hit rate in the two folds. At 6 hours or less they were within 0.6 pp in every cell. Re-quote within 6 hours of start. If a ticket must be built earlier, haircut 90–95c legs by 1.5 pp in the ticket math. This is shadow-grade: pooled z is −1.9.
3. **Price each leg at the lower of the selection mid and the late mid.** On legs picked 6 hours out:
   - Legs whose mid fell 2c or more by 10 minutes before start hit 87.6% (n 547), in line with the later mid (86.8c).
   - Legs whose mid rose did not earn the rise. They ran 1.4 to 1.7 pp under the later mid.
   - `min(selection, late)` improved Brier by a small amount in both folds. Not significant; keep it as a conservative convention.
4. **No in-play legs on pre-game tickets, and no leg whose start time cannot be verified.** Placed legs bought after the start ran 3.2 pp under their ask (n 321, SE 1.8). CLA-185 measured −6.2 pp and CLA-182 −5.2 pp. Five legs in tonight's pool have an "unreliable" start source; three of them are the only `*PROT` floors.
5. **Leg count does not set the price; the posted multiple does.** In a date-clustered regression over 339 real tickets, the markup coefficient on ln(legs) is 0.026 (SE 0.077) once ln(multiple) is held fixed. The share of the posted multiple Kalshi pays falls from about 0.65 at 100x to about 0.37 at 1000x. To break even at the ask, each leg's true probability needs to beat its ask by about 1.0% (relative) at 100x and 1.6% at 1000x. At 90c legs that is +0.9 pp and +1.4 pp. No measured selector reaches that, so the ladder rungs above 25x are priced as lottery tickets. Of the 281 real tickets at 25x or more, none came in clean.
6. **Capacity is the binding problem tonight.** The current pool (46 legs, 15 games, 8:29 PM PT) has 22 legs after the V vetoes and one-leg-per-entity. Dropping the 3 legs with unverified start times leaves 19. Those 19 post only 3.0x at the ask, with a 25.1% chance of all hitting at the mid. A 100x ticket cannot be built from this pool without breaking the rules. A 16-leg Dabble proxy from the same 19 has P(16/16) = 39% at the mid (34% after the 12-hour haircut), with 0.92 expected misses. Its weakest leg is 0.885, below the 0.92 Dabble floor (D3), so the Dabble board itself has to supply more legs.

Every Kalshi ticket keeps Protected Picks on. `*PROT` stays mandatory on YES player props, and the 96c ask floor stands. NCAAB stays off live tickets. Dabble slips stay at exactly 16 legs. When a safer rung is at its exposure cap, switch players rather than drop to a tighter rung.

---

## 1. What the "Verdict" heading claims and what was tested before

| Claim (Dec 24 note) | Source | Earlier test | Status before this brief |
|---|---|---|---|
| Parlay price rises above the product of leg prices, more so with more legs | Moshrefi, arXiv 2607.14430 | CLA-187: a leg-count step lost to one slope in the posted multiple (z 2.9). CLA-311: under 25x fills at the product of asks | Markup is real; it tracks the multiple, not the leg count |
| Leg calibration departs from 1 near expiry and at long horizons | Le, arXiv 2602.19520 | CLA-185 and CLA-187: horizon-specific Platt never beat the raw mid. 12h+ tight 90c+ mids ran −0.8 to −0.9 pp (SE 0.6) | Calibrator rejected. The long-horizon shortfall stayed as a lead |
| Season-grouped CV, isotonic calibration, probability clipping (Kaggle) | MMLM 2026 write-ups | CLA-183 rejected the recipes; CLA-184 kept min(model, mid) | Mid is the anchor |

This brief asks a different question: which **leg-selection rules** follow from those verdicts, and do they hold up chronologically on leg hit rates?

---

## 2. Data and method

| Extract | Rows used | Content | Built by |
|---|---|---|---|
| `CLA-187_scripts/asof.jsonl` | 134,472 rows; about 31,000 legs, Dec 3–25 | Quote in force at 10 min, 1h, 3h, 6h, 12h and 24h before start (`hk` 0–5), with ask, bid, `cal_p` and outcome | CLA-187, from `research/forward_tracker/log.jsonl` plus `results.jsonl` |
| `CLA-187_scripts/plc_hz.jsonl` | 7,363 placed ticket legs | Hours from placement to start (negative means in play), ask, class, outcome | CLA-187, from the CLA-175 ticket-leg table |
| `CLA-187_scripts/tk.jsonl` | 339 real tickets | Legs, games, ask product A, fee-stripped price P, markup `yv = ln(P/A)`, `u = −ln A` | CLA-187 |
| `data/prewarm_pool/latest_pool.json` | 46 legs, written 8:29 PM PT Dec 27 | Pre-bet bid and ask, leg type, start time and its source | `prewarm_pool.py` (read only) |

**Definitions.**
- Mid m = (ask + bid)/2.
- Tight quote: width w = ask − bid ≤ 0.0501. The extra 0.0001 keeps exact 5c widths, following CLA-185.
- Gap = hit − mid, in pp.
- Brier = mean (y − p)².
- Folds: F1 is slates Dec 3–14 and F2 is Dec 15–25 (Dec 26 for placed legs), split by date.
- Standard errors are clustered by game: SE = sqrt(Σ_g (Σ_{i∈g} (y_i − p_i))²) / n.
- "Entity" means game key plus the player or team code (the third ticker segment with digits removed). This is the CLA-362 definition.

**Leakage.** Every quote is the one in force at or before its checkpoint. Outcomes come only from slates up to Dec 25 or 26. No Dec 27 result was opened. The fold split is chronological. Rules were fixed on F1 and read on F2. Where a threshold was chosen after seeing both folds, the text says so and the rule is marked shadow.

**Scope.** Tracker legs cover NBA, NCAAB and NHL. NFL, NCAAF and MLB are not in `asof.jsonl`, so the horizon rule is measured on the basketball and hockey legs only and carried to football as a prior. NCAAB legs are used for calibration but never for live tickets.

---

## 3. Results

### 3.1 Calibration by price band and lead (Pass A)

Tight mid ≥ 85c, quote in force at each checkpoint. Gap in pp (SE).

| Band | Lead | F1 n | F1 hit | F1 gap | F2 n | F2 hit | F2 gap | Brier F1 / F2 |
|---|---|---|---|---|---|---|---|---|
| 85–90c | 10 min | 3,146 | 87.8 | +0.4 (0.6) | 2,399 | 87.7 | +0.3 (0.7) | 0.1069 / 0.1074 |
| 85–90c | 1h | 3,046 | 87.8 | +0.4 (0.6) | 2,268 | 87.9 | +0.5 (0.8) | 0.1073 / 0.1061 |
| 85–90c | 3h | 2,793 | 87.9 | +0.5 (0.6) | 1,654 | 87.7 | +0.3 (0.9) | 0.1058 / 0.1075 |
| 85–90c | 6h | 2,316 | 88.0 | +0.6 (0.7) | 1,406 | 87.6 | +0.2 (1.1) | 0.1060 / 0.1084 |
| 85–90c | 12h | 1,109 | 87.7 | +0.5 (0.9) | 477 | 84.7 | **−2.8 (2.0)** | 0.1077 / 0.1305 |
| 85–90c | 24h | 88 | 89.8 | +2.4 (4.2) | 92 | 91.3 | +4.0 (3.8) | — |
| 90–95c | 10 min | 3,352 | 91.9 | −0.3 (0.5) | 2,606 | 92.5 | +0.3 (0.6) | 0.0744 / 0.0695 |
| 90–95c | 1h | 3,242 | 91.9 | −0.2 (0.5) | 2,390 | 92.3 | +0.1 (0.6) | 0.0739 / 0.0707 |
| 90–95c | 3h | 2,890 | 91.5 | −0.6 (0.6) | 1,783 | 92.3 | +0.1 (0.7) | 0.0775 / 0.0709 |
| 90–95c | 6h | 2,199 | 91.6 | −0.6 (0.6) | 1,465 | 91.9 | −0.3 (0.8) | 0.0771 / 0.0741 |
| 90–95c | 12h | 888 | 90.8 | **−1.4 (0.9)** | 518 | 90.5 | **−1.6 (1.5)** | 0.0843 / 0.0856 |
| 90–95c | 24h | 98 | 89.8 | −2.4 (3.5) | 81 | 91.4 | −0.6 (3.7) | — |
| 95–98c | 10 min | 1,736 | 96.9 | +0.6 (0.5) | 1,317 | 97.2 | +0.9 (0.5) | 0.0302 / 0.0274 |
| 95–98c | 1h–6h | 1,156–1,668 | 96.5–97.4 | +0.2 to +1.1 | 768–1,218 | 96.7–97.4 | +0.4 to +1.1 | 0.025–0.033 |
| 95–98c | 12h | 513 | 96.1 | −0.2 (0.9) | 384 | 97.1 | +0.7 (0.9) | 0.0372 / 0.0277 |
| 98c+ | 10 min | 205 | 98.5 | +0.4 (0.8) | 266 | 98.1 | −0.1 (0.8) | 0.0144 / 0.0184 |
| 98c+ | 1h | 149 | 94.0 | −4.2 (2.7) | 232 | 98.7 | +0.5 (0.7) | 0.0583 / 0.0128 |

Reading:
- From 85c to 98c, at 6 hours or less, the tight mid is calibrated to within 0.6 pp in every cell of both folds.
- The 90–95c band at the 12-hour quote is short in both folds. Inverse-variance pooled, the gap is −1.45 pp (SE 0.77, z −1.9). The 85–90c band at 12 hours goes the opposite way in F1, so a haircut keyed on that band is not stable.
- Mids of 95–98c are slightly **under**-confident (hit above mid) at every lead. That is no licence for 95c+ filler. Tickets pay the **ask**, and CLA-357 found quoted NBA and NHL ceilings at 96–98c had negative efficiency at the ask.

By sport (Pass F, 85–98c tight, gap in pp, SE):

| Sport | ≤1h | 3–6h | 12h+ |
|---|---|---|---|
| NBA | +0.6 (0.4), n 12,139 | +0.7 (0.4), n 8,675 | −0.5 (0.7), n 2,245 |
| NCAAB (research only) | +0.1 (0.4), n 14,353 | −0.4 (0.5), n 10,685 | −0.4 (0.8), n 2,130 |
| NHL | 0.0 (1.3), n 1,896 | +0.6 (1.4), n 1,555 | no rows |

The tracker has no NHL quotes 12 or more hours out. The NHL goalie-confirmation timing rule (finalise after about 2:30 PM PT) therefore rests on CLA-110 and CLA-114 (Kalshi lags ESPN injury news by 10–20 minutes), not on this panel.

### 3.2 Re-checking a selected leg (Pass B, Pass H)

Legs selected on the 6-hour quote (tight, 85–98c), then re-quoted 10 minutes before start:

| Move from 6h to 10 min | n (F1 / F2) | Hit | Mid at 6h | Mid at 10 min | Gap vs 6h | Gap vs 10 min (SE) |
|---|---|---|---|---|---|---|
| Fell 2c+ | 547 (332 / 215) | 87.6 | 89.6 | 86.8 | −2.1 | +0.8 (1.7) |
| Fell 1c | 1,364 | 91.2 | 90.7 | 89.5 | +0.5 | +1.7 (0.8) |
| Flat | 5,514 | 92.0 | 91.7 | 91.7 | +0.3 | +0.3 (0.4) |
| Rose 1c | 1,406 | 90.1 | 90.6 | 91.8 | −0.5 | −1.7 (0.9) |
| Rose 2c+ | 479 | 90.0 | 88.9 | 91.4 | +1.1 | −1.4 (1.6) |

- When a mid falls, the later price is right; keep the lower number.
- When a mid rises, the leg does not earn the rise. Both rise classes ran under the later mid, and the 6-hour Brier beat the late Brier in three of the four rise-by-fold cells and tied in the fourth.
- Pricing at `min(m_6h, m_10min)` instead of the late mid changed Brier by −0.59 × 10⁻⁴ (SE 0.84) in F1 and −0.68 × 10⁻⁴ (SE 1.01) in F2. The sign held in both folds but the effect is small; pooled z is −0.97.
- Legs whose late mid fell below 85c (224 in F1, 127 in F2) hit 87.9% and 86.6%, against 91.2% and 91.6% for legs kept. Re-checking matters mainly because it removes legs that are no longer in the band.

### 3.3 When placed legs were bought (Pass C, C2)

Unique placed legs, ask 85–99.5c, NCAAB excluded:

| Hours before start | n | Hit | Ask | Gap (SE) | F1 gap | F2 gap |
|---|---|---|---|---|---|---|
| In play (< 0) | 321 | 87.2 | 90.5 | **−3.2 (1.8)** | −6.4 (9.3), n 29 | −2.9 (1.8), n 292 |
| 0–1h | 991 | 90.7 | 90.8 | 0.0 (1.1) | +3.3 (1.7) | −1.1 (1.4) |
| 1–3h | 1,025 | 91.3 | 90.7 | +0.6 (1.1) | +2.1 (1.4) | +0.3 (1.3) |
| 3–6h | 740 | 88.5 | 90.2 | −1.7 (1.3) | −0.9 (1.6) | −2.6 (2.0) |
| 6–12h | 128 | 88.3 | 90.0 | −1.7 (2.5) | −0.2 (4.1) | −3.1 (2.9) |
| 12h+ | 46 | 89.1 | 88.0 | +1.1 (3.0) | — | +1.1 (3.0) |

Split by class:

| Class | Ask | In play | 0–3h | 3h+ |
|---|---|---|---|---|
| `*PROT` YES | 85–96c | −7.3 (4.2), n 60 | −5.7 (3.2), n 220 | −4.3 (3.0), n 201 |
| `*PROT` YES | 96c+ | — | +2.3 (0.6), n 33, 33 of 33 hit | +3.6 (1.2), n 13, 13 of 13 hit |
| Other | 85–96c | −1.7 (2.2), n 236 | **+1.5 (0.8)**, n 1,464 | −0.2 (1.3), n 642 |
| Other | 96c+ | −8.2 (8.2), n 25 | −0.3 (1.4), n 108 | −1.6 (2.9), n 26 |

- `*PROT` YES under a 96c ask loses at every lead, so its shortfall is not a timing effect. This is the CLA-276, CLA-297, CLA-299 and CLA-359 veto again.
- For other legs, buying 0–3 hours before start beat buying 3 or more hours out by 1.7 pp (SE 1.5). That is the same direction as §3.1 but not significant.

### 3.4 What the ladder costs (Pass D and the OLS)

The OLS has 339 tickets and 42 date clusters. The dependent variable is markup `yv = ln(P/A)`; the regressors are `u = ln(posted multiple at ask)` and ln(legs).

| Term | Coefficient | Date-clustered SE |
|---|---|---|
| Constant | −0.781 | — |
| ln multiple | **0.244** | 0.042 |
| ln legs | **0.026** | 0.077 |

Median credit (A/P, the fraction of the posted multiple actually paid) by multiple and leg count:

| Posted multiple | ≤15 legs | 16–30 legs | 31+ legs | Clean tickets |
|---|---|---|---|---|
| < 25x | 1.01 (27 tickets) | 0.99 (23) | 0.87 (8) | 6 of 58 |
| 25–100x | 0.91 (13) | 0.81 (19) | 0.73 (33) | 0 of 65 |
| 100–250x | 0.96 (9) | 0.66 (25) | 0.67 (22) | 0 of 56 |
| 250–500x | 0.89 (7) | 0.66 (8) | 0.67 (22) | 0 of 37 |
| 500–1000x | 0.77 (5) | 0.55 (10) | 0.62 (22) | 0 of 37 |
| 1000x+ | 0.42 (7) | 0.51 (20) | 0.29 (59) | 0 of 86 |

The cells with 15 legs or fewer above 25x are small (5 to 13 tickets). Their legs are well below our 85% band (the median 100x ticket in that cell has 12 legs, so legs average about 68c). With the multiple held fixed, the regression finds no leg-count effect.

Credit the regression predicts at 40 legs: 0.645 at 100x, 0.516 at 250x, 0.436 at 500x, 0.368 at 1000x. CLA-362's medians on fills were 0.78, 0.60, 0.47 and 0.48.

**Break-even surplus per leg.** A ticket at rung M with n legs has expected value per $1 of credit(M) × ∏ (p_i / ask_i). For it to break even, each leg needs on average

  s* = −ln(credit(M)) / n, so the required p_i / ask_i is about exp(s*).

| Rung | Legs at 90c needed | Credit | Required p / ask per leg |
|---|---|---|---|
| 100x | 44 | 0.643 | 1.010 (about +0.9 pp at 90c) |
| 250x | 52 | 0.512 | 1.013 (+1.2 pp) |
| 500x | 59 | 0.431 | 1.014 (+1.3 pp) |
| 1000x | 66 | 0.363 | 1.016 (+1.4 pp) |

In this table, credit is evaluated at the leg count shown, not at 40 legs.

For comparison, the best measured selector, CLA-362's compliance flag, ran +0.5, +1.4 and +0.6 pp against the ask across its three folds, and the 85–94c band has efficiency of about 0 (CLA-357). No rule set clears s* at 250x or above with t ≥ 3.

### 3.5 Model versus mid at the top end (Pass E)

Quote in force 1 hour before start, tight, grouped by `cal_p` band:

| `cal_p` band | Fold | n | Hit | Mean `cal_p` | Mean mid | Brier `cal_p` | Brier mid | Brier min(`cal_p`, mid) | Brier `cal_p` clipped at 0.97 |
|---|---|---|---|---|---|---|---|---|---|
| 85–90 | F1 | 2,534 | 87.4 | 87.7 | 86.8 | 0.1098 | **0.1082** | 0.1084 | 0.1098 |
| 85–90 | F2 | 1,952 | 87.8 | 87.7 | 86.6 | 0.1074 | **0.1061** | 0.1063 | 0.1074 |
| 90–95 | F1 | 3,244 | 90.3 | 92.1 | 91.0 | 0.0877 | **0.0843** | 0.0847 | 0.0877 |
| 90–95 | F2 | 2,358 | 91.0 | 92.2 | 91.0 | 0.0817 | **0.0793** | 0.0795 | 0.0817 |
| 95–98 | F1 | 1,468 | 95.4 | 97.0 | 94.8 | 0.0438 | **0.0410** | 0.0410 | 0.0437 |
| 95–98 | F2 | 1,261 | 94.9 | 97.0 | 95.2 | 0.0487 | **0.0456** | 0.0457 | 0.0486 |
| 98+ | F1 | 376 | **92.3** | 98.7 | 93.8 | 0.0753 | **0.0680** | 0.0680 | 0.0734 |
| 98+ | F2 | 278 | **95.7** | 98.7 | 93.3 | 0.0422 | **0.0411** | 0.0411 | 0.0415 |

The mid wins all eight cells. A model rating of 98%+ means a 93–96% leg. `min(cal_p, mid)` is almost identical to the mid (within 0.0004). Use it where a model exists, because it never raises the probability above the market's.

---

## 4. Leg-selection rules

Rule IDs run L1 to L10 (Kalshi), D1 to D6 (Dabble) and A1 to A4 (audit). Each rule is tagged **[standing]** (an existing order, restated), **[adopt]** (a compliance or pricing convention with no promotion needed), or **[shadow]** (log only until it passes promotion in §7).

### 4.1 Features (exact definitions)

| Feature | Definition |
|---|---|
| `mid` | (side_ask + side_bid) / 2 at the quote used |
| `w` | side_ask − side_bid |
| `tight` | w ≤ 0.0501 |
| `hrs_to_start` | (verified start UTC − quote time) / 3600. Verified means `start_source` is not `kalshi_occurrence_datetime(unreliable)`, or it is cross-checked against an ESPN or Odds API start |
| `p_sel` | mid at selection time |
| `p_late` | mid at the final pre-placement re-quote |
| `p_leg` | min(p_sel, p_late, model_p if present), minus a 0.015 haircut if (hrs_to_start ≥ 12 and 0.90 ≤ mid < 0.95) [shadow] |
| `entity` | game_key + "\|" + third ticker segment with trailing digits removed (team or player code); with no third segment, game_key + "\|" + series with `PROT` removed |
| `band` | 85–90, 90–95, 95–98, 98+ by mid |
| `credit(M)` | exp(−(−0.781 + 0.244 ln M + 0.026 ln n)). Refit monthly on `tk.jsonl`-style data |
| `s*` | −ln(credit(M)) / n |
| `surplus_i` | ln(p_leg,i / ask_i) |

### 4.2 Kalshi protected combos (100x, 250x, 500x, 1000x)

- **L1 Price anchor** [adopt]
  - p_leg is the tight mid, or `min(model, mid)` when a model exists.
  - A model probability never admits a leg on its own; legs tagged `NO_MODEL_P` use the mid.
  - Evidence: §3.5, 8 of 8 cells; CLA-184, CLA-273, CLA-274.
- **L2 Band admission** [standing + adopt]
  - Admit non-`*PROT` legs with mid in [0.85, 0.95) and tight quotes. These are the core band, efficiency about 0 (CLA-357).
  - Legs at 95c and above that are not `*PROT` may be used only to finish a rung, at most two per ticket, and only with an ask no more than 1c above the mid.
  - `*PROT` YES requires an ask of at least 0.96 (§3.3: −4.3 to −7.3 pp under 96c at every lead; 46 of 46 hit at 96c+).
  - YES player props must be `*PROT` and Protected Picks stays on. No player NO ceilings.
- **L3 Width veto** [adopt]. Veto w > 0.0501 (CLA-125, CLA-363).
- **L4 Horizon** [shadow]
  - Do not lock a ticket on quotes 12 or more hours before a leg's start. Re-quote within 6 hours.
  - If Blaine asks for an early ticket, compute the ticket probability with the 1.5 pp haircut on 90–95c legs, and say so in the pre-bet snapshot.
  - Evidence: §3.1, −1.4 and −1.6 pp, pooled z −1.9.
- **L5 Re-check and min rule** [adopt as convention]
  - At final build, re-quote every leg and set p_leg = min(p_sel, p_late).
  - Drop the leg if p_late < 0.85, w > 0.0501, or a `*PROT` ask is now below 0.96.
  - Replace it with a different entity, never a tighter rung on the same player.
  - Evidence: §3.2.
- **L6 Start-time and phase veto** [adopt; this is already a standing order for pre-game tickets]
  - Veto any leg whose start is unverified and whose occurrence time is within 3 hours.
  - Veto any leg already in play on a pre-game ticket.
  - Evidence: §3.3 −3.2 pp, CLA-185 −6.2 pp, CLA-182 −5.2 pp. The CLA-303 trap (pool `start_utc` was start + 3 hours on Dec 26) means an "unreliable" start can hide a game already in play.
- **L7 Placement window** [shadow]. Prefer placing 0–3 hours before the ticket's earliest start (+1.7 pp over 3h+ for non-`*PROT` legs, SE 1.5). This must never override Blaine's requested time.
- **L8 Independence and exposure caps** [standing + adopt]
  - One leg per entity per ticket. Same-entity pairs show residual correlation 0.166 and 3.8 times the expected double misses (CLA-362).
  - At most 3 legs per game per ticket.
  - No NCAAB.
  - Within a wave, no single leg on more than 50% of tickets (the CLA-361 reuse lead was −2.9 pp; CLA-326 found one leg on 68% of a slate). When a leg reaches the cap, switch to a different player; never move to a tighter rung on the same player.
- **L9 Capacity gate** [adopt]
  - Build rung M only if the clean pool (after L1–L8, one leg per entity) reaches ln M at the ask.
  - If it does not, report "capacity short" with the shortfall, and offer a lower rung or a later re-pull.
  - Never fill the gap with vetoed legs.
- **L10 Rung efficiency** [shadow]
  - Before building rung M, compute s* and the pool's mean surplus (using the CLA-362 compliance credit of +0.5 pp, or a better forward-validated number once one exists).
  - If the mean surplus is below s*, flag the ticket as "lottery-priced" in the snapshot, with its expected value per $1 = credit × ∏ (p_leg / ask). At today's numbers that is about $0.65 at 100x and $0.37 at 1000x.
  - Blaine still decides the stake. Rungs under 25x fill at the product of asks (CLA-311), so small tickets are not penalised by the markup.

### 4.3 Boosters (independent extreme tail totals and spreads)

- **B1.** A booster must pass L1–L8 like any other leg and come from a game with no other leg on the ticket, or from a different entity in the same game when cross-entity correlation there is at most 0.05 (CLA-362: rest of the game 0.005).
- **B2.** NHL NO Over 9.5 and other tail-total NO legs keep the CLA-364 filters (goalies, xG, referees). Their prior of 0.925 is not to be raised by the model (L1).
- **B3.** Tail-total legs 12 or more hours out get the L4 treatment (re-quote). The tracker has no long-lead NHL quotes, so this is a prior, not a measurement.

### 4.4 Dabble 16-leg slips

- **D1.** Exactly 16 legs. Blaine places Dabble slips himself.
- **D2.** Rank by p_leg (L1 with L5), not by payout. A slip's P(16/16) is ∏ p_leg; report it with the expected number of misses Σ(1 − p_leg).
- **D3.** Minimum p_leg of 0.92. One leg per entity, at most 3 legs per game, and no same-player stacks (Dabble same-player correlation 0.384, CLA-362).
- **D4.** On NHL slates, finalise after the goalie and injury reports (about 2:30 PM PT) and re-quote every NHL leg (L5) after that time.
- **D5.** If a leg's late mid drops below 0.92, swap in the next-ranked leg from a new entity, keeping 16.
- **D6.** Treat legs priced 12 or more hours out as provisional; apply the L4 haircut when computing slip probability [shadow].

### 4.5 Pre-bet and post-mortem audit

- **A1.** The pre-bet snapshot for each leg records: ticker, side, entity, bid, ask, mid, w, p_sel, p_late, p_leg, model_p, start_utc, start_source, hrs_to_start, band, rule flags, wave label, reuse share. For each ticket it records: n, games, maximum per game, ln multiple at the ask, ∏ p_leg, ∏ (p_leg / ask), credit(M), s*, and the capacity verdict.
- **A2.** Post-mortem: every missed leg is classified by its flags at placement (L4 early quote, L5 rise, L6 start unverified, L7 outside the window, L8 cap reached). A flag class has to beat its expected misses by its own SE before it is cited as a cause (CLA-098 trap).
- **A3.** Count every tested rule variant in `CLA-375_scripts/multiple_testing_ledger.jsonl` (8 rows from this brief).
- **A4.** Keep Dec 27 onward sealed as the holdout. Shadow rules write rows from the date they are logged; they are graded only after the forward window (§7) closes.

---

## 5. Pseudocode

```text
def build_kalshi_ticket(pool, M, stake_usd, now, wave):
    legs = []
    for leg in pool:
        q = requote(leg)                                  # GET-only
        mid, w = (q.ask + q.bid) / 2, q.ask - q.bid
        start, ok = verify_start(leg)                     # ESPN / Odds API cross-check
        if leg.sport == "NCAAB":                     veto("V1")
        if leg.is_yes_player_prop and not leg.prot:  veto("V2")
        if leg.prot and q.ask < 0.96:                veto("V3")
        if w > 0.0501:                               veto("V4")
        if mid < 0.85:                               veto("V5")
        if now >= start:                             veto("V6")
        if not ok and hours(start - now) < 3:        veto("W1")
        p = min(leg.p_sel or mid, mid, leg.model_p or 1)
        if hours(start - now) >= 12 and 0.90 <= mid < 0.95:
            p -= 0.015                                # shadow L4
        if not leg.prot and mid >= 0.95:  tag("filler")
        legs.append(leg | {p, mid, w, ask: q.ask})
    legs = one_per_entity(legs, prefer = band 85-95 then higher p)
    legs = cap_per_game(legs, 3)
    legs = cap_reuse(legs, wave, share = 0.5)         # switch player, never tighter rung
    pick legs in order (PROT 96c+, then 85-95c by p desc, then <= 2 fillers)
         until sum(-ln ask) >= ln M
    if sum < ln M: return CAPACITY_SHORT(shortfall = ln M - sum)
    credit = exp(-(-0.781 + 0.244 ln M + 0.026 ln n))
    ev_per_dollar = credit * prod(p / ask)
    s_star = -ln(credit) / n
    snapshot(legs, M, stake_usd, credit, ev_per_dollar, s_star, flags)
    return ticket (dry-run unless Blaine asked for live)
```

`CLA-375_scripts/cla375_verdict_lint.py` implements the lint and the ticket summary as a pure function over a pool file. It was not executed (Python is refused in this runner). Its logic mirrors the Pass G jq program, which did run.

---

## 6. Worked examples (tonight's pool, pre-bet prices only)

Pool `data/prewarm_pool/latest_pool.json`, written 8:29 PM PT Dec 27, read at 8:42 PM PT. It has 46 legs across 15 games: NBA 12, NHL 21, NFL 7, NCAAF 6, NCAAB 0. Leg types: 6 `*PROT` YES floors, 17 spread NO, 10 team-total NO, 12 team-total YES, 1 tail-total NO.

**Lint flags** (a leg may carry several):

| Flag | Legs |
|---|---|
| V3 `*PROT` ask under 96c | 1 |
| V4 width over 5c | 7 |
| V5 mid under 85c | 9 |
| V6 not pre-game | 2 |
| W1 start unverified | 5 |

29 legs pass every V veto. After one leg per entity, 22 remain. Three of those 22 also fail W1 (Example 2), which leaves 19.

**Example 1: the 100x request cannot be met.**
- With the 3 W1 legs included, the 22 legs post 3.1x at the ask. ∏ mid = 0.2275 (0.1892 with the shadow 12-hour haircut), and drag ∏ (mid / ask) = 0.707. A large share of that drag is the three NBA `*PROT` floors, which ask 99c against a 96.5–97c mid.
- After L6 removes those three, 19 legs post **3.0x**. ∏ mid = 0.2505 (0.2084 with the haircut), and drag is 0.756.
- L9 verdict: CAPACITY_SHORT for 100x. The shortfall is ln 100 − ln 3.0 = 3.5 nats, which is about 33 more legs at 90c.
- What to do: re-pull the pool within 6 hours of the Dec 28 starts. NHL games start at 4:10 PM PT and NFL NYG-DET at 5:15 PM PT, so the re-pull should come after about 10 AM PT, and after the 2:30 PM goalie reports for NHL. Building 100x tonight would need legs that fail V4 or V5, or a second leg per entity, and none of those is allowed.

The "haircut" figures in Examples 1 and 4 apply the 1.5 pp to every leg under 95c that is 12 or more hours out, so 85–90c legs are included. L4 itself is limited to 90–95c, which makes these figures slightly conservative. The README has the details.

**Example 2: the three `*PROT` NBA floors fail W1.**
- `KXNBAREBPROT-26DEC27MEMLAL-MEMCBOOZER27-2` (ask 99c, bid 95c), `KXNBAREBPROT-26DEC27PHILAC-LACYNIEDERHAUSER14-2` and `KXNBABLKPROT-26DEC27PHILAC-PHIABONA30-3` all carry `start_source = kalshi_occurrence_datetime(unreliable)` with `start_utc` 05:00 UTC, 18 minutes after the read time.
- If the occurrence time is start + 3 hours, as on Dec 26 (CLA-303), those games tipped at about 6:00 PM PT and are in play. L6 vetoes them unless a cross-check confirms the start.
- They are the only 96c+ `*PROT` floors in the pool, so tonight a ticket that needs a protected star floor has none that is verifiably pre-game.

**Example 3: one leg per entity.**
- Within entity `26DEC28ARMYVT|VT`, `KXNCAAFTEAMTOTAL-…-VT38` NO (mid 0.96) and `KXNCAAFSPREAD-…-VT21` NO (mid 0.95) are the same team's scoring; keep one.
- `26DEC28NYGDET|NYG` carries NYG team total YES 4+ (0.975) and NYG spread NO 15 (0.965); keep one.
- `26DEC28EDMWSH|EDM` carries EDM team total NO 6 (0.93) and EDM spread NO 3 (0.855). The rule keeps the 85–95c leg with the higher p, which is the team-total NO.

**Example 4: a Dabble 16 from the same legs.** The Kalshi pool stands in for the Dabble board here, so treat this as arithmetic only.
- Taking the 16 best by mid from the 19 W1-clean legs, one per entity, gives 10 games, at most 3 per game, and 5 NHL legs.
- P(16/16) = **0.387** at the mid, **0.340** with the 12-hour haircut. Expected misses 0.92.
- The weakest leg is 0.885, below the D3 floor of 0.92, so D3 is not met. The slip needs at least 4 legs from the Dabble board at a mid of 0.92 or better, each from a new entity.
- If the three start-unverified `*PROT` legs were wrongly kept, the slip would read 0.482 (0.445 with the haircut), with a minimum leg of 0.925. That looks better only because it includes legs that may already be in play.
- On a Dec 28 NHL slate, D4 holds the five NHL legs until after 2:30 PM PT, then re-quotes them (L5).

**Example 5: stakes in dollars.** For a $2.50 ticket at 100x built later from a full pool:
- Fill value at credit 0.645 is about $161 if it wins. The posted payout would be $250.
- Probability of winning at mid-calibrated legs ≈ ∏ p_leg. For 44 legs at a 90c mid, that is 0.9⁴⁴ ≈ 0.97%.
- Expected value ≈ $2.50 × 0.645 × ∏ (p / ask) ≈ $1.61 when legs sit at their asks. That is $0.89 of expected loss per ticket before fees. These numbers are arithmetic from §3.4; none is a measured forward result.

---

## 7. Shadow output schema and promotion criteria

**Shadow leg row**, one per leg per build, at `research/claude_architect/reports/CLA-375_scripts/shadow/<slate>_legs.jsonl` (proposed path):

```json
{"schema":"cla375.leg.v1","built_at":"2026-12-28T17:05:00Z","slate":"2026-12-28","wave":"D28a",
 "ticker":"KXNHLTEAMTOTAL-26DEC28EDMWSH-EDM6","side":"no","sport":"NHL","entity":"26DEC28EDMWSH|EDM",
 "bid":0.91,"ask":0.95,"mid":0.93,"w":0.04,"p_sel":0.93,"p_late":0.93,"model_p":null,
 "p_leg":0.93,"haircut_12h":0.0,"start_utc":"2026-12-29T00:10:00Z","start_source":"odds_api_com",
 "start_verified":true,"hrs_to_start":7.1,"band":"90-95","prot":false,
 "veto":[],"flags":["L7_outside_0_3h"],"reuse_share":0.25,"admitted":true}
```

**Shadow ticket row** (`<slate>_tickets.jsonl`):

```json
{"schema":"cla375.ticket.v1","built_at":"…","rung":100,"stake_usd":2.50,"n":44,"games":17,"max_per_game":3,
 "ln_mult_ask":4.62,"p_ticket":0.0097,"drag":0.97,"credit":0.645,"ev_per_dollar":0.63,"s_star":0.0100,
 "mean_surplus":-0.0007,"capacity":"OK","verdict":"LOTTERY_PRICED","vetoed_legs":12,"switch_player_events":2}
```

**Promotion criteria** (required before any shadow rule touches live tickets, and only after Blaine says yes):
1. Forward window starting Dec 28. The Dec 27 slate stays sealed as the untouched holdout.
2. The forward test is a paired Brier difference, or the gap against the mid, with game-clustered SE.
   - Each rule needs **t ≥ 3.0**.
   - At least 1,500 forward legs for L4 and L5. At least 600 placed legs for L7.
3. The sign must hold in each forward week and in at least two sports.
4. L10 is promoted only if a leg selector shows mean surplus ≥ s* at the target rung with t ≥ 3 on single-contract paper tests first.
5. Every tested version is logged in the multiple-testing ledger. Holm correction runs across the ledger rows that are live at once.

**Current status:**

| Rule | Status |
|---|---|
| L1, L3, L5, L6, L8, L9 | Conventions or compliance; ready for the placer lint once approved |
| L4, L7, L10, D6 | Shadow |
| L2 and the `*PROT` 96c floor | Standing |

---

## 8. Limits

- The horizon panel covers NBA, NCAAB and NHL tracker legs only. It has no NHL quotes 12 or more hours out and no NFL, NCAAF or MLB legs.
- Placed-leg timing uses placement timestamps against tracker tip times. Legs whose game key failed to join are absent.
- The markup regression is in-sample on 339 tickets. CLA-187's walk-forward on the same table already showed the multiple slope beats leg-count steps (z 2.9).
- The 1.5 pp horizon haircut was chosen after seeing both folds. It is shadow-only for that reason.
- The worked example uses a pool written at 8:29 PM PT. Its start times and quotes will move. The W1 finding depends on the start-source label, and no score was checked.

---

## 9. Reproducibility

The passes and their outputs are in `research/claude_architect/reports/CLA-375_scripts/`:

| File | What it holds |
|---|---|
| `pA_band_horizon.jsonl` | §3.1 |
| `pB_recheck.jsonl` | §3.2 |
| `pH_min_rule_brier.jsonl` | §3.2 |
| `pC_placement_lead.jsonl`, `pC2_placement_prot.jsonl` | §3.3 |
| `pD_markup_rung_legs.jsonl` | §3.4 (the OLS output is in the README) |
| `pE_clip_anchor.jsonl` | §3.5 |
| `pF_sport_horizon.jsonl` | §3.1, by sport |
| `pG_worked_example.jsonl` | §6 |
| `multiple_testing_ledger.jsonl` | 8 rows |
| `README.md` | Every program, verbatim |
| `cla375_verdict_lint.py` | Unexecuted prototype |
