# CLA-645 — Live and sharp-market integration: Gap context (from MASTER_FINDINGS.md and queue.json)

Claude Architect, Worker 6. Written 2026-12-28, 6:15–6:50 AM PT. Research, spec and prototype only. I placed no orders, sent no RFQs, opened no SQLite database, edited no production code and restarted nothing. I read no result for any game on or after 2026-12-27: every graded row ends on Dec 26.

**Runner limits.** `python3` was refused in this runner, so every number below comes from inline `jq` programs. They are saved verbatim in `CLA-645_scripts/README.md`. The Python in §7.3 is a port of the jq gate. **I did not execute it.**

---

## 0. Bottom line

The "Gap context" heading of `research/discovery/2026-12-26_discovery.md` lists four open gaps and two deployable fixes:

1. Real-ask calibration of 90%+ legs, with NCAAB overconfident.
2. Proxy-to-ask transfer.
3. RFQ haircut and leg-count markup.
4. Calibrator drift.
5. The deployable fixes: the NCAAB ask-or-0.94–0.95 cap and the split-sport RFQ rule.

I asked how each one interacts with steam, injury news and in-game state. I used a new per-leg extract of 32,356 settled Kalshi tracker legs (NBA, NCAAB, NHL; Dec 3–26). Each leg carries its first and last pre-tip quote and the age of the model snapshot behind the last quote. I also re-used the sibling fill and sportsbook-steam tables.

**What carries accuracy (use it):**

- **(G1) Re-quote at placement and price every leg at the current mid. Do not use the screening quote.** Legs that were 90c+ with a clean book at the first quote, and whose mid then fell by 2c or more, hit **87.7%** (359 legs, 158 games) against a first ask of **93.2%**. That is −5.4 pp. Against their own last mid they were −0.6 pp. At the last clean quote, 90c+ legs are calibrated to the mid in every steam bucket: against +1.0 (SE 1.4), flat +0.3 (0.4), with +0.1 (0.5), on 11,424 legs. Steam is already in the price. The money is lost by acting on a stale screen.
- **(G2) The NCAAB cap is a live re-check, not a morning filter.** Take NCAAB legs the model rated 90%+ that passed `min(cal_p, ask) ≥ 0.90` at the first quote but failed it at the last quote. They hit **83.6%** (177 legs, Dec 17–26) and **80.1%** (382 legs, Dec 3–16), against a first ask of 94.4 and 96.1. Applying the cap once at the first quote keeps 90% of the set at a 92.7% hit rate. Applying it at the last quote keeps 82% at 93.6%. That 0.9 pp gap is worth 1.3 expected misses per 16-leg slip.
- **(G3) Any in-play leg in a pregame combo costs you twice.**
  - Accuracy: in-play legs run −4 to −5.5 pp against their live ask (CLA-635, CLA-640, CLA-641).
  - Price: fills with an in-play leg sat **+0.30 log** above the fitted RFQ markup forward (21 fills, SE 0.13), against +0.07 for fills with no in-play leg (38). In training the figures were +0.76 (8 fills) and −0.11 (80). Keep live legs out.
- **(G4) The split-sport RFQ rule holds forward.** Single-sport fills priced −0.24 log below the fitted markup (15 fills, SE 0.055) on Dec 17–26 and −0.27 (32) on Dec 1–16. Multi-sport fills priced +0.11 and +0.09. At an equal posted multiple, the payout gap is about ×1.4.

**What does not carry accuracy (do not build on it):**

- **Model–mid blending is null walk-forward in all three sports.** Brier on Dec 10–26 test dates:

  | Sport | Mid | Blend | Raw model |
  |---|---|---|---|
  | NBA | 0.13364 | 0.13365 | 0.13358 |
  | NCAAB | 0.11800 | 0.11807 | 0.12842 |
  | NHL | 0.12144 | 0.12184 | 0.12076 |

  The model's disagreement with the first quote barely predicts the later move. The NBA slope is 0.11 (corr 0.06). NCAAB and NHL are about 0. So proxy edge does not turn into closing-line value we could capture by placing early.
- **Model-snapshot age adds nothing once legs are priced off the mid.** NCAAB 90%+ `cal_p` overstates by −2.5 pp with a snapshot 30 minutes old or less (3,413 legs, SE 0.7). It overstates by −3.8 pp with a snapshot older than 12 hours (1,175 legs, SE 1.2). The mid is within ±1.1 pp at every age. The calibrator drift is a level problem, not a freshness problem.
- **Up-steam on legs already at 90c+ overshoots in NBA,** but the offset fails walk-forward. 198 NBA legs hit 89.9% against a last mid of 93.2. The walk-forward offset scored a Brier of 0.0855, the same as the mid, and won on only 6 of 13 days. This is shadow lead **S645-1**, nothing more.

Nothing here is promotable alpha. G1–G4 are process gates: re-quote, re-check, exclude, split. They rest on findings already established: the mid is the leg probability (CLA-184/274/586), the NCAAB cap holds (CLA-181/208), and live legs lose (CLA-635/641). They still need Blaine's sign-off before any live use.

---

## 1. Scope and compliance

- **Sports.** NBA, NCAAB and NHL tracker legs carry the per-leg quote paths. NFL, NCAAF and MLB enter through the sportsbook-steam tail-leg tables of CLA-640/CLA-113 (§3.6). No soccer, tennis, UFC or any other sport.
- **Standing rules carried into the spec:**
  - Protected Picks on every Kalshi parlay, and `*PROT` on every YES player prop.
  - `*PROT` YES needs an ask of 96c or more (CLA-184/274/296/635).
  - No NCAAB legs on live Kalshi tickets, so the NCAAB cap results apply to research and Dabble only.
  - Dabble slips are exactly 16 legs.
  - If the safer rung is at its cap, switch player; never step to a tighter rung.
  - Stakes are in dollars.
- **Walk-forward.** Training is Dec 3–16 and testing is Dec 17–26. The rolling tests (§3.3, §3.10) refit on all earlier dates for each test date from Dec 10. Every feature uses only quotes logged before the leg's tip, and the decision quote comes before any later one.
- **Holdout.** `log.jsonl` contains pre-tip quote rows for Dec 27+ legs (they are in `e645_raw.jsonl`, 34,356 legs). They have no outcomes. The outcome join keeps only the 32,356 legs graded in `CLA-637_scripts/legs637.jsonl`, which ends on Dec 26.

## 2. Data

| File (under `research/claude_architect/reports/`) | Rows | Built from |
|---|---:|---|
| `CLA-645_scripts/e645_raw.jsonl` | 34,356 | `research/forward_tracker/log.jsonl` (228,423 quote rows). One row per leg: first and last pre-tip ask, bid, `cal_p`, `model_p`, model-snapshot time (`model_generated`), number of distinct snapshots, `cal_p` min and max |
| `CLA-645_scripts/e645.jsonl` | 32,356 | Plus the outcome `y` from `CLA-637_scripts/legs637.jsonl`. NBA 15,312, NCAAB 14,615, NHL 2,429; 22 dates, Dec 3–26 |
| `CLA-645_scripts/shadow_gate645_dec03_26.jsonl` | 32,356 | Gate replay (§7), schema `cla645.gate_leg.v1` |
| `CLA-181_scripts/fills_sp.jsonl` + `CLA-641_scripts/fills_rows.jsonl` | 230 fills | December combo fills: price P, product of asks A, legs, sport count, in-play legs at fill time |
| `CLA-640_scripts/r3`, `r7`, `r8` | — | Placement-time news and snapshot cells, and sportsbook open→close steam on tail legs for all six sports |

**Definitions.**

- mid `m = (ask + bid)/2`.
- Clean book: width ≤ 5c and bid ≥ 0.30. CLA-637 found that one-sided books, with bid < 0.30, are where quote-age losses sit.
- Drift `Δ = m_last − m_first`. Steam bucket is AGAINST if Δ ≤ −0.02, WITH if Δ ≥ +0.02, otherwise FLAT.
- Model age = last quote time − `model_generated`. The median is 28 minutes and the 90th percentile is 1,308 minutes.
- "First quote" stands in for the morning screening snapshot. "Last quote" stands in for the placement re-quote. The median first quote is about 17–23 h before tip for NCAAB and the last about 2–5 h before. The tracker logs only legs with model ≥ 0.70 that are not Out or Doubtful (`logger.py`, per CLA-637), so the panel is selected.

SEs are game-clustered unless marked otherwise.

---

## 3. Results

### 3.1 Gap 1 × steam: 90c+ legs at the last quote are calibrated to the mid in every steam bucket

Clean last book, last ask 0.90–0.99 (`p1_last90_by_drift.json`):

| Sport | Steam | n | Games | Hit | Last mid | Last ask | Hit − last mid (SE) | Hit − last ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | against | 154 | 67 | 93.5 | 91.1 | 91.9 | +2.5 (1.9) | +1.6 |
| NBA | flat | 3,617 | 117 | 93.0 | 92.6 | 93.5 | +0.4 (0.5) | −0.5 |
| NBA | with | 694 | 104 | 91.2 | 92.1 | 93.1 | −0.9 (1.1) | −1.9 |
| NCAAB | against | 116 | 93 | 87.9 | 90.3 | 91.7 | −2.3 (3.4) | −3.8 |
| NCAAB | flat | 2,531 | 618 | 93.9 | 93.7 | 94.9 | +0.2 (0.6) | −1.0 |
| NCAAB | with | 3,613 | 641 | 94.2 | 93.9 | 95.2 | +0.3 (0.5) | −1.0 |
| NHL | against | 181 | 72 | 92.8 | 91.0 | 91.8 | +1.8 (2.0) | +1.0 |
| NHL | flat | 492 | 107 | 92.1 | 91.8 | 92.8 | +0.2 (1.3) | −0.8 |
| NHL | with | 26 | 18 | 96.2 | 91.5 | 92.6 | +4.7 (3.8) | +3.6 |
| **All** | against | 451 | 232 | 91.8 | 90.8 | 91.8 | +1.0 (1.4) | 0.0 |
| **All** | flat | 6,640 | 842 | 93.3 | 93.0 | 94.0 | +0.3 (0.4) | −0.7 |
| **All** | with | 4,333 | 763 | 93.7 | 93.6 | 94.8 | +0.1 (0.5) | −1.1 |

The ask runs about 1 pp high at 90c+, as CLA-103 and CLA-274 found. The mid is the leg probability whatever the earlier move. No steam bucket needs its own offset at the last quote.

### 3.2 Gap 1 × staleness: legs screened at 90c+ that later steam against lose 5.4 pp against the screening ask

Clean first book, first ask 0.90–0.99 (`p1b_first90_by_drift.json`):

| Sport | Later steam | n | Hit | First ask | First mid | Last mid | Hit − first ask | Hit − first mid (SE) | Hit − last mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | against | 268 | 88.1 | 93.1 | 91.6 | 88.3 | −5.1 | −3.5 (2.0) | −0.2 |
| NCAAB | against | 60 | 85.0 | 93.2 | 91.3 | 88.5 | −8.2 | −6.3 (5.0) | −3.5 |
| NHL | against | 31 | 90.3 | 93.5 | 91.7 | 89.2 | −3.2 | −1.4 (5.5) | +1.1 |
| **All** | against | 359 | 87.7 | 93.2 | 91.5 | 88.4 | **−5.4** | −3.8 (1.8) | −0.6 |
| All | flat | 4,979 | 93.1 | 94.3 | 93.0 | 93.0 | −1.1 | +0.2 (0.4) | +0.1 |
| All | with | 282 | 91.5 | 92.5 | 91.0 | 93.5 | −1.0 | +0.5 (1.7) | −2.0 |

By leg class (`p9_first90_class_steam.json`), the AGAINST cell is negative against the screening ask in every class. It sits at the last mid in every class except game YES:

| Class | AGAINST n | Hit − screen ask | Hit − place mid |
|---|---:|---:|---:|
| Player NO ceilings | 232 | −4.5 (SE 2.2) | +0.5 |
| Player YES floors | 67 | −6.2 (3.9) | −1.9 |
| Game NO (totals, spreads) | 36 | −4.2 (5.4) | +0.6 |
| Game YES (moneyline, spread, total) | 24 | −14.3 (9.0) | −9.6 |

Takeaways:

- A leg qualified from a morning pool keeps the price it had then. If the mid has since fallen by 2c or more, the ticket is carrying about 5 pp of phantom probability on that leg.
- At 16 legs this is cheap to avoid: about 7% of screened legs are in the AGAINST bucket, and one re-quote fixes it.
- For `*PROT` YES star floors the same logic applies through the protected-twin mid. CLA-303 found that the `*PROT` mid equals the standard mid. A floor screened at 96c that has since fallen under 96c leaves the `*PROT` 96c+ class and must be dropped (§6, rule R5).

### 3.3 Gap 2 (proxy-to-ask transfer) × steam: model disagreement does not become price movement, and blending is null

`p3a_model_predicts_drift.json`: legs clean at both quotes. x0 = `cal_p` at the first quote − first mid.

| Sport | n | Mean x0 | Slope of drift on x0 | Corr |
|---|---:|---:|---:|---:|
| NBA | 11,823 | +0.008 | 0.114 | 0.057 |
| NCAAB | 2,747 | +0.027 | −0.003 | −0.013 |
| NHL | 1,595 | +0.021 | −0.038 | −0.049 |

The market moves toward our model by about 11% of the gap in NBA and not at all in NCAAB or NHL. The NCAAB model sits +2.7c above the market on average, and the market never comes to it.

`p3b_wf_blend.json`: an expanding walk-forward fit of `y − m = α + w·(cal_p − m)` on earlier dates, scored on each test date from Dec 10.

| Sport | Test legs | Dates | w at end | Brier mid | Brier blend | Brier blend, no intercept | Brier raw model | Days blend better |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 11,997 | 12 | 0.90 | 0.13364 | 0.13365 | 0.13362 | 0.13358 | 8 / 12 |
| NCAAB | 8,033 | 13 | −0.03 | 0.11800 | 0.11807 | 0.11808 | 0.12842 | 4 / 13 |
| NHL | 1,307 | 8 | 0.00 | 0.12144 | 0.12184 | 0.12187 | 0.12076 | 4 / 8 |

- NBA model and mid tie. CLA-586 found the NBA `cal_p` is ask-anchored, so this is expected.
- The NCAAB raw model costs 0.0104 of Brier.
- The NHL raw model edges the mid by 0.0007 on 1,307 legs, but the walk-forward blend cannot capture it. I did not test whether that edge is significant, so it is a watch item, not a lead.
- **Gate consequence:** model disagreement may rank legs within a tier (CLA-184 found the mid ranks better), but it must never lift `p_leg` above the mid. The proxy-to-ask gap is closed by pricing at the mid, not by a transfer coefficient.

### 3.4 Gap 4 (calibrator drift) × model staleness: the NCAAB overstatement is a level, present at every snapshot age

`p4_model_age.json`: clean last book.

| Sport | `cal_p` band | Snapshot age | n | Hit | `cal_p` | Hit − `cal_p` (SE) | Hit − mid |
|---|---|---|---:|---:|---:|---:|---:|
| NCAAB | 0.90+ | ≤30 min | 3,413 | 92.1 | 94.7 | **−2.5 (0.7)** | 0.0 |
| NCAAB | 0.90+ | 30–120 min | 573 | 92.1 | 94.5 | −2.3 (1.4) | +0.2 |
| NCAAB | 0.90+ | 2–12 h | 197 | 94.4 | 95.3 | −0.9 (2.2) | +0.3 |
| NCAAB | 0.90+ | >12 h | 1,175 | 91.1 | 94.9 | **−3.8 (1.2)** | −1.1 |
| NBA | 0.90+ | ≤30 min | 2,745 | 93.3 | 93.5 | −0.2 (0.5) | +0.3 |
| NBA | 0.90+ | 30–120 min | 505 | 91.9 | 93.6 | −1.7 (1.4) | −1.2 |
| NBA | 0.90+ | 2–12 h | 334 | 95.5 | 93.4 | +2.1 (1.4) | +2.4 |
| NBA | 0.90+ | >12 h | 276 | 93.1 | 93.2 | −0.1 (1.6) | +0.2 |
| NHL | 0.90+ | >12 h | 560 | 91.6 | 92.6 | −1.0 (1.4) | +0.2 |
| NBA | 0.70–0.90 | ≤30 min / >12 h | 7,445 / 984 | — | — | +0.1 / −1.1 | +0.7 / −0.8 |

- A fresh NCAAB model is as overconfident as a stale one. A model-freshness gate would not fix gap 4.
- The `min(cal_p, ask)` cap and the mid do fix it, at every age.
- On placed NBA legs, CLA-640 found snapshots older than 45 minutes ran −3.3 pp against the ask (381 legs, z −1.16, 6 days). That is consistent with this table once you allow for the 1 pp ask premium, and it is not significant.
- Rule: keep `model_age_min` in the audit row and use it to order re-runs. It is not a veto.

### 3.5 Gap 3 (RFQ haircut and leg-count markup) × live state; split-sport rule forward

`p5_rfq_live_markup.json`. I fit `ln(P/A) = a + b·ln(posted multiple)` on 130 fills from Dec 1–16, which gave a = −0.541 and b = 0.203. I scored it on 100 fills from Dec 17–26. Mean absolute error was 0.349 for the fit against 0.711 for the plain product of asks (CLA-181 got 0.35). Residuals by group:

| Group | Training n | Training residual (SE) | Test n | Test residual (SE) |
|---|---:|---:|---:|---:|
| Any leg in play at fill (≥80% of legs timed) | 8 | +0.755 (0.204) | 21 | **+0.303 (0.134)** |
| No leg in play | 80 | −0.113 (0.049) | 38 | +0.071 (0.104) |
| Single-sport | 32 | −0.272 (0.067) | 15 | **−0.241 (0.055)** |
| Multi-sport | 98 | +0.089 (0.051) | 78 | +0.107 (0.066) |

- **In-play legs widen the RFQ markup.** The test gap is +0.23 log (SE 0.17) and the training gap is +0.87. CLA-641's day-fixed-effect regression gave a coefficient of 1.04 (SE 0.21) on the in-play share. Makers price in-play uncertainty, and at an equal posted multiple a fill with in-play legs pays roughly 20–55% less.
- **Split-sport rule.** Single-sport against multi-sport is −0.35 log forward (SE 0.086, z ≈ −4.0) and −0.36 in training. The deployable fix stands. CLA-184 reported single-sport fills at +0.27 log from its posted-bucket control (19 fills). I have not reconciled its sign convention with this one (here a negative residual means a cheaper fill, so a better payout), so do not cite the two as independent confirmations until someone checks it.
- **Leg-count markup** under a posted-multiple control stays null (CLA-181 coefficient 0.001–0.005; CLA-184 −0.01 forward). Leg count matters only through the multiple.

### 3.6 Sportsbook steam on tail legs, all six sports (re-used from CLA-640, §3.3; CLA-113 panel)

These are synthetic tail legs priced from the book's open and close lines (`CLA-640_scripts/r8_steam_pooled_wf.json`, pooled excluding NCAAB, 2026).

| Book move, open→close | n | Games | Open p | Close p | Hit |
|---|---:|---:|---:|---:|---:|
| Fell 4+ pts | 687 | 363 | 89.9 | 81.9 | 84.3 |
| Fell 2–4 pts | 627 | 383 | 91.0 | 88.2 | 89.5 |
| Flat | 3,250 | 589 | 91.8 | 91.9 | 92.6 |
| Rose 2+ pts | 1,101 | 456 | 89.9 | 93.9 | 94.0 |

MLB totals from 2022–2025 (43,134 legs) show the same pattern: when the book fell 4+ pts, the open said 89.4, the close 84.0, and the legs hit 84.7. The close is calibrated. An open-line booster that steamed 4+ pts against itself has lost 5–6 pp, the same thing §3.2 shows on Kalshi.

**Booster rule:** price extreme tail-total and spread boosters off the current devigged book (power devig, CLA-188) or the Kalshi mid. Never use the price they were screened at. Book moves pass through to the leg one-for-one (CLA-113, CLA-594). No residual steam term survives (CLA-637: NCAAB t −0.47, NFL t 0.32).

### 3.7 Injury news timing (re-used)

- **Latency.** Kalshi lags ESPN status changes by 10–20 minutes (CLA-114). Injury-label transitions are priced once Kalshi catches up (CLA-635). Rebound, threes, self-creation and drive legs inherit teammate absences already priced (CLA-602/605/608/609/607).
- **The window is the hazard.** A leg re-quoted inside the 20 minutes after a status change for its player, or for a same-team starter, may still carry the pre-news price.
- **Rule:** hold the leg until 20 minutes after the status stamp, then re-quote. This is a process gate. It carries no accuracy offset.
- **NHL goalies.** Wait for goalie confirmation, about 2:30 PM PT on NHL slates (standing Dabble rule), before final pricing of any NHL leg.

### 3.8 In-game state (re-used)

| Source | Legs | Hit or residual | Against |
|---|---:|---:|---:|
| CLA-635, NBA legs placed after tip | 156 | 84.6% | live ask 90.1 |
| CLA-640, LIVE placements | 253 | −4.7 pp | ask (z −1.44) |
| CLA-641, non-NCAAB legs in play, pooled | 424 | −4.1 pp (SE 2.1) | ask |

CLA-641's walk-forward offset barely moved Brier (0.1320 → 0.1301 on 208 legs). Together with the RFQ markup in §3.5, the rule is to **exclude any leg whose game has started from pregame combos and from Dabble finalization.**

### 3.9 Sixteen-leg accuracy: finalize on the last quote

Each slate takes one best leg per game, the top 16 by mid, from clean books, and compares picks made at the first quote with picks made at the last quote (`p6_sixteen_first_vs_last.json`, `p6b_sixteen_80_90.json`). The panel is NBA, NCAAB and NHL Kalshi mids. It stands in for Dabble selection; it is not Dabble prices.

| Mid band | Slates | Hits at first quote (expected) | Hits at last quote (expected) | Slates with 16/16 or ≥15 |
|---|---:|---:|---:|---|
| 0.80–0.97 | 16 | 15.50 (15.47) | 15.75 (15.51) | 16/16: 9 first, 12 last |
| 0.80–0.90 | 13 | 14.15 (14.30) | 14.85 (14.39) | ≥15: 5 first, 8 last; Δ +0.69 legs/slate (SE 0.46) |

Picks at either quote hit their own mid (calibrated). Picking at the last quote gains about 0.25–0.7 legs per slate. Where 16 legs carry at least two expected misses, that matters a great deal: a 16-leg slip at 0.90 per leg has about 18.5% to hit all 16, so +0.7 hits per slate is large. On average only 4.3 of the 16 picks overlap between the two snapshots, so late re-ranking changes most of the slip. **Rule:** build the Dabble 16 in the morning as a candidate pool, then finalize from a re-quote after the injury windows close. Each leg is priced at the mid, or at no-vig where only Dabble or book prices exist (CLA-274: no-vig 80%+ legs hit 91.9%).

### 3.10 Gate replay and the up-steam lead

The gate is run as a stage with screening at the first quote, re-checking at the last quote and a floor of 0.90. Its qualifier is `min(cal_p, ask)` for NCAAB and the mid elsewhere (`p7_gate_actions.json`, `p7b_drop_by_steam.json`). Test window Dec 17–26, pooled:

| Action | n | Hit | `p_leg` (place mid) | Screen ask |
|---|---:|---:|---:|---:|
| KEEP (passes at screen and at place) | 2,183 | 94.1 | 93.9 | 94.8 |
| ADD_LATE (fails at screen, passes at place) | 1,151 | 93.9 | 93.8 | 96.5 |
| DROP_REQUOTE (passes at screen, fails at place) | 101 | 91.1 | 88.6 | 92.0 |
| DROP_BOOK (book no longer clean) | 26 | 92.3 | 92.6 | 93.7 |

DROP_REQUOTE split by the steam path, training and test pooled:

- AGAINST: 126 legs hit **89.7%** against a screen ask of 92.7, or −3.0 pp. That is what the drop avoids.
- FLAT: 156 legs crossed the floor by about 1c and hit 93.6% against a screen ask of 92.2. Dropping them costs nothing in accuracy; it is floor compliance.
- KEEP-AGAINST: 111 legs that steamed down but stayed at 90c+ hit 91.9% against `p_leg` 92.1. They are calibrated, so keep them and re-price them.
- Many ADD_LATE NCAAB and NHL legs had an unclean first book: a 97–98c ask over a wide bid. A morning screen that requires a clean book misses them. The re-check recovers them at calibrated prices.

**Up-steam lead, S645-1, shadow only.** Legs at 90c+ with a clean first book, whose mid then rose by 2c or more:

- NBA: 198 legs hit 89.9% against a last mid of 93.2.
- NCAAB: 63 legs hit 95.2% against 94.5.
- Player NO ceilings: 182 legs at −2.7 pp. Player YES floors: 36 legs at −3.8 pp.

The walk-forward offset is null (`p8_upsteam_wf.json`): 204 test legs on 13 dates, mid Brier 0.0855 and offset Brier 0.0855, offset better on 6 of 13 days. KEEP-WITH on Dec 17–26 was 74 legs at 85.1% against 94.3, but only −1.5 pp on Dec 3–16. Log it; do not gate on it.

---

## 4. How each gap combines with live and sharp state (the spec answer)

| Gap or fix | Live / sharp interaction | Gate or boost | Evidence |
|---|---|---|---|
| 90%+ real-ask calibration | Steam is absorbed by the current mid. The screening quote goes stale. | **R1 re-quote at placement**; `p_leg` = current mid; floors qualify on the current mid; no steam offset | §3.1, §3.2, §3.10 |
| NCAAB overconfidence (cap) | The cap must be re-evaluated on the current ask | **R2 NCAAB cap at placement**: `min(cal_p, ask_now) ≥ floor`. NCAAB stays off live Kalshi; this applies to Dabble and research | §3.4, P2/P2b |
| Proxy-to-ask transfer | Model disagreement does not turn into a market move; blend null | **No boost.** Model may rank within a tier only; `p_leg` never above the mid | §3.3 |
| Calibrator drift | Not a freshness effect | **Audit field only** (`model_age_min`); no veto | §3.4 |
| RFQ haircut and markup | In-play legs and multi-sport mixes widen the markup | **R3 no in-play legs**; **R4 split-sport tickets** when the multiplier matters; price the RFQ with `a + b·ln(posted)` and add live and sport-mix residuals for audit | §3.5 |
| Sharp-book steam (5M feed) | Book moves pass through; the close is calibrated | Re-price boosters off the current devigged book. Sharp data is used **only as a veto** when a real per-book `last_update` shows a ≥4-pt move against the leg in the last 60 minutes that Kalshi has not matched (`|Δmid_kalshi| < 2c`); then hold and re-quote | §3.6; CLA-635 (pool `sharp_age_min` is file age, not book age) |
| Injury news | Kalshi lags ESPN 10–20 minutes | **R6 news hold**: a status change for the player or a same-team starter in the last 20 minutes → hold 20 minutes, then re-quote | §3.7 |
| In-game state | Live legs −4 to −5.5 pp; RFQ markup | **R3 exclude** | §3.8 |

---

## 5. Timing protocol (PT)

1. **Screen**, T−24 h to T−6 h. Build the candidate pool (`prewarm_pool.py` output or the tracker). Store the screening quote, `cal_p`, book state and model age per leg. The pool's `sharp_age_min` is the cache-file age (CLA-635 defect), so record per-book `last_update` from the Odds API response itself.
2. **News windows.** NBA: until 30 minutes before tip, re-check the ESPN status and teammate status stamps for every candidate. NHL: wait for goalie confirmations, about 2:30 PM PT.
3. **Re-quote**, T_place − 10 min. Make one GET orderbook pass over every candidate leg and one read of the 5-minute Odds API feed. Compute rules R1–R7 (§6).
4. **Place within 5 minutes of the re-quote.** If more than 5 minutes have passed, or a status stamp has arrived since, re-quote again. Legs whose last quote is more than 90 minutes old count as unquoted (CLA-629/607).
5. **Never place a pregame combo containing a leg whose game has started.**
6. **Post-placement audit.** Write the shadow row (§8) at placement. After settlement, grade it against the outcome, and against the screening ask, to keep measuring the DROP_REQUOTE avoided loss.

---

## 6. Gate rules (exact thresholds)

Evaluate them in this order. The first rule that fires sets `action`.

| Id | Condition at placement re-quote | Action |
|---|---|---|
| R0 | Game started (`t_place ≥ tip`) | `BLOCK_LIVE` |
| R1a | Width > 0.05 or bid < 0.30 | `HOLD_BOOK` (re-quote once; if still bad, `DROP_BOOK`) |
| R6 | ESPN status change for the player, or a same-team starter, within 20 minutes, and Kalshi `|m_now − m_prev| < 0.02` | `HOLD_NEWS` (20 minutes) |
| R7 | Sharp book (real `last_update` ≤ 10 minutes old) moved ≥ 4 pts against the leg in the last 60 minutes, and Kalshi `|Δmid| < 0.02` | `HOLD_SHARP` (re-quote in 10 minutes) |
| R5 | `*PROT` YES floor and `ask_now < 0.96` | `DROP_PROT_BAND`. Switch to another player's safer rung; never step to a tighter rung on the same player |
| R2 | NCAAB and `min(cal_p, ask_now) < floor` | `DROP_REQUOTE` (research and Dabble only; NCAAB never on live Kalshi) |
| R1b | `m_now < floor` (the requested probability floor) | `DROP_REQUOTE` |
| — | Otherwise | `KEEP` (or `ADD_LATE` if it was not in the screened set) |

Then for each surviving leg:

- `p_leg = m_now`. No steam, model, freshness or blend offset.
- Rank within a tier by `p_leg`. Model disagreement is a tie-break only.
- Ticket expected misses = Σ(1 − `p_leg`).
- RFQ fair check uses `ln(P/A)` predicted as `−0.541 + 0.203·ln(1/A)`. That is the Dec 1–16 fit, to be refit daily on earlier fills only. If the quoted price is more than 0.35 log above prediction, flag `RFQ_RICH`; do not accept automatically.
- **R4 split-sport:** when one ticket can be split into single-sport tickets at the same total stake in dollars, prefer the split. Single-sport fills priced 0.35 log cheaper forward.

Shadow flags, which never change the action: `S645_1_UPSTEAM` (screened at 90c+ and the mid rose ≥ 2c), `STEAM_AGAINST`, `MODEL_AGE_GT12H`, `MODEL_MINUS_MID_GT5C`.

---

## 7. Prototype

### 7.1 The jq stage that produced `shadow_gate645_dec03_26.jsonl`

This is the version that ran: one line, in `README.md` step P7. It covers R0, R1a/R1b and R2 on replay data. R5, R6 and R7 need fields the tracker extract does not hold (`*PROT` class, ESPN status stamps, per-book update times), so the replay cannot exercise them.

### 7.2 Pseudocode

```
for leg in candidates:
    q = kalshi_orderbook(leg.ticker)            # GET only
    m = (q.ask + q.bid) / 2
    if now >= leg.tip:                                     action = BLOCK_LIVE
    elif q.ask - q.bid > 0.05 or q.bid < 0.30:             action = HOLD_BOOK
    elif news_change_within(leg, 20 min) and abs(m - leg.m_prev) < 0.02:
                                                           action = HOLD_NEWS
    elif sharp_against(leg, pts=4, window=60 min, fresh=10 min) and abs(m - leg.m_prev) < 0.02:
                                                           action = HOLD_SHARP
    elif leg.is_prot_yes and q.ask < 0.96:                 action = DROP_PROT_BAND
    elif leg.sport == "ncaab" and min(leg.cal_p, q.ask) < floor:
                                                           action = DROP_REQUOTE
    elif m < floor:                                        action = DROP_REQUOTE
    else:                                                  action = KEEP if leg.screened else ADD_LATE
    leg.p_leg = m
    emit shadow_row(leg, q, action)
```

### 7.3 Python port (not executed: `python3` refused in this runner)

```python
from dataclasses import dataclass
from typing import Optional

@dataclass
class Quote:
    ask: float
    bid: float
    t: int  # epoch seconds

@dataclass
class Leg:
    leg: str
    sport: str
    tip: int
    cal_p: Optional[float]
    is_prot_yes: bool = False
    screened: bool = True
    m_prev: Optional[float] = None
    news_age_min: Optional[float] = None        # minutes since the last ESPN status change (player or same-team starter)
    sharp_move_pts: Optional[float] = None      # devigged move against the leg over the last 60 min, in points
    sharp_update_age_min: Optional[float] = None  # age of the book's own last_update, not the cache-file age

def gate(leg: Leg, q: Quote, floor: float = 0.90) -> dict:
    m = (q.ask + q.bid) / 2.0
    moved = None if leg.m_prev is None else abs(m - leg.m_prev)
    quiet = moved is not None and moved < 0.02
    if q.t >= leg.tip:
        action = "BLOCK_LIVE"
    elif (q.ask - q.bid) > 0.0501 or q.bid < 0.30:
        action = "HOLD_BOOK"
    elif leg.news_age_min is not None and leg.news_age_min <= 20 and quiet:
        action = "HOLD_NEWS"
    elif (leg.sharp_move_pts is not None and leg.sharp_move_pts >= 4
          and leg.sharp_update_age_min is not None and leg.sharp_update_age_min <= 10 and quiet):
        action = "HOLD_SHARP"
    elif leg.is_prot_yes and q.ask < 0.96:
        action = "DROP_PROT_BAND"
    elif leg.sport == "ncaab" and leg.cal_p is not None and min(leg.cal_p, q.ask) < floor:
        action = "DROP_REQUOTE"
    elif m < floor:
        action = "DROP_REQUOTE"
    else:
        action = "KEEP" if leg.screened else "ADD_LATE"
    return {
        "schema": "cla645.gate_leg.v1", "leg": leg.leg, "sport": leg.sport,
        "ask_place": q.ask, "bid_place": q.bid, "mid_place": m, "p_leg": m,
        "drift": None if leg.m_prev is None else round(m - leg.m_prev, 3),
        "action": action, "floor": floor,
    }

def rfq_rich(price: float, ask_product: float, a: float = -0.541, b: float = 0.203, tol: float = 0.35) -> bool:
    import math
    pred = a + b * math.log(1.0 / ask_product)
    return math.log(price / ask_product) - pred > tol
```

---

## 8. Shadow output schema `cla645.gate_leg.v1`

One JSON line per candidate leg per placement re-quote, written to `research/live_tracker/shadow/cla645_gate_<date>.jsonl` (proposed path; nothing written there by this brief).

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla645.gate_leg.v1` |
| `leg`, `sport`, `market`, `game`, `date` | str | Ticker:side, core-6 sport, market class, event id, slate date (PT) |
| `tip_ts`, `t_screen`, `t_place` | int | Epoch seconds (PT parsed as Z in the replay) |
| `lead_min_place`, `live` | int, bool | Minutes to tip at placement; game started |
| `ask_screen`, `bid_screen`, `ask_place`, `bid_place`, `width_place`, `one_sided` | num, bool | Book state |
| `mid_screen`, `mid_place`, `drift`, `steam_flag` | num, str | Kalshi steam (AGAINST / FLAT / WITH at ±0.02) |
| `cal_p_place`, `model_age_min`, `model_minus_mid` | num | Model audit fields |
| `qual_screen`, `qual_place`, `floor` | num | Qualifier (NCAAB `min(cal_p, ask)`, else mid) |
| `p_leg` | num | Leg probability used for ticket math (= `mid_place`) |
| `action` | str | KEEP / ADD_LATE / DROP_REQUOTE / DROP_BOOK / DROP_PROT_BAND / HOLD_BOOK / HOLD_NEWS / HOLD_SHARP / BLOCK_LIVE / NONE |
| `news_age_min`, `sharp_move_pts`, `sharp_update_age_min` | num/null | Live-feed fields (null in the replay) |
| `flags` | [str] | Shadow-only flags (S645_1_UPSTEAM, …) — add in v2 |
| `y` | 0/1/null | Outcome, filled at grading only |

Ticket-level companion row, `cla645.gate_ticket.v1`: `ticket_tag`, `n_legs`, `sports`, `any_live`, `exp_miss = Σ(1 − p_leg)`, `ask_product`, `rfq_price`, `ln_markup_resid`, `rfq_rich`, `split_sport_alt` (bool), `stake_usd`.

---

## 9. Promotion criteria and multiple-testing ledger

**Ledger for this brief.** About 110 tested cells or versions:

| Pass | Cells |
|---|---:|
| P1 | 12 |
| P1b | 12 |
| P2 | 30 |
| P2b | 8 |
| P3a | 3 |
| P3b | 9 |
| P4 | 24 |
| P5 | 8 |
| P6 / P6b | 2 |
| P7 / P7b | 32 |
| P8 | 1 |
| P9 | 12 |

None is promoted. The only new candidate offset, S645-1, failed walk-forward.

**Process rules R1, R2, R3, R4.** These are re-check, exclusion and split rules built on the established mid anchor. They do not need a t ≥ 3.0 alpha test, but they do need Blaine's sign-off. Shadow them for 7 slates (Dec 27+ stays sealed for research grading until that window is unsealed). Confirm all three:

1. Pooled DROP_REQUOTE-AGAINST legs hit at least 2 pp below their screening ask.
2. KEEP and ADD_LATE legs hit within ±1.5 pp of `p_leg`, with SE ≤ 1.0.
3. No ticket that would have been placed carries a `BLOCK_LIVE` leg.

**Shadow leads S645-1, and the NHL model-over-mid watch item.** Promotion needs all of:

- A pre-registered offset fit only on dates before the forward window.
- Forward t ≥ 3.0 on ≥ 400 legs across ≥ 10 dates.
- A Brier gain on ≥ 70% of forward days.
- An untouched holdout slate.
- Single-contract paper tests first.

**R7 (sharp hold)** cannot be validated until the pool writes the per-book `last_update`. It stays a hold rule, not a price.

---

## 10. Impact on each priority

- **Protected star floors.** R5 enforces the 96c+ `*PROT` YES band at the placement quote, not the screen. A floor screened at 96c and then steamed to 94c is the −6 to −9 pp band (CLA-184/274/296/635). If the safer rung is capped, switch to another player.
- **Right-tail breakouts.** No live or steam signal adds accuracy beyond the mid. Up-steam on high-priced props slightly overshoots (S645-1, shadow). Do not chase late up-moves into the mid-90s.
- **Independent extreme tail-total and spread boosters.** Price at the current book or Kalshi mid (§3.6). A booster that steamed 4+ pts against itself since screening has lost 5–6 pp and must be re-qualified. A sharp move not yet on Kalshi is a hold (R7), not an edge.
- **Dabble 16-leg accuracy.** Finalize from the post-news re-quote: +0.25 to +0.7 hits per 16 against morning picks, and 12 of 16 against 9 of 16 slates fully hit in the 0.80–0.97 proxy. Always exactly 16 legs, one per game where possible, priced at mid or no-vig.
- **Combo multiplier efficiency.** No in-play legs (+0.23 to +0.87 log markup). Prefer single-sport tickets (−0.35 log). Compare RFQ quotes with the fitted markup before accepting (R4 / `RFQ_RICH`).
- **Pre-bet and post-mortem auditing.** The shadow row stores both the screening and the placement quote. A post-mortem can then separate "lost at a calibrated price" from "lost because we placed on a stale screen" (DROP_REQUOTE-AGAINST, −3.0 pp, plus the −5.4 pp first-ask cell).

## 11. Limits and traps

- First and last tracker quotes stand in for screen and placement times. The tracker re-quotes hourly or so, so real placement gaps are shorter than in the replay, and the AGAINST share will be smaller in production.
- The tracker logs only model ≥ 0.70 legs that are not Out or Doubtful. A leg that falls out of the log before tip is missing, so the panel under-represents the worst injury cases. R6 is built from CLA-114 latency, not from this panel.
- NFL, NCAAF and MLB enter only through the sportsbook-steam tail tables (synthetic legs priced off book lines). None of their Kalshi per-leg quote paths are in `log.jsonl`.
- The in-play RFQ groups are small: 29 fills with any in-play leg. Read the sign, not the size.
- In P2b, "passes at first" for NCAAB did not require a clean first book. With the clean-book requirement (P7), NCAAB DROP_REQUOTE shrinks to 15 test legs. Most of the NCAAB first-screen loss comes from screening against a wide first book's ask. R1a and R2 together cover both cases.
- Time stamps: the tracker's local −08:00 strings are parsed as Z, consistently for `tip` and `logged_at`. `model_generated` (UTC) is shifted by −28,800 s. Every December stamp is PST, so differences are exact.

## 12. Reproduction

Every program is in `research/claude_architect/reports/CLA-645_scripts/README.md`, as one-line inline jq. The result JSON files sit beside it:

- `p1_last90_by_drift.json`
- `p1b_first90_by_drift.json`
- `p2_cap_screens.json`
- `p2b_cap_transitions.json`
- `p3a_model_predicts_drift.json`
- `p3b_wf_blend.json`
- `p4_model_age.json`
- `p5_rfq_live_markup.json`
- `p6_sixteen_first_vs_last.json`
- `p6b_sixteen_80_90.json`
- `p7_gate_actions.json`
- `p7b_drop_by_steam.json`
- `p8_upsteam_wf.json`
- `p9_first90_class_steam.json`
