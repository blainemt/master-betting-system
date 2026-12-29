# CLA-466: Failure-mode and post-mortem review of the "Verdict" heading (Dec 24 discovery note)

Worker 7, Claude Architect. Written Dec 27, 2026, about 11:00–11:20 PM PT. Research and spec only. I placed no bets, sent or accepted no RFQs, opened no databases, edited no production code, restarted no daemons, and made no commits or pushes. Python was refused in this runner, so every number below comes from inline `jq` passes over saved JSONL extracts. The passes and outputs are in `CLA-466_scripts/` (section 9). I did not open results for games on Dec 27 or later.

---

## 0. Summary for Blaine (one minute)

The "Verdict" heading of `research/discovery/2026-12-24_discovery.md` says: "No new edge. Two arXiv papers support parlay-markup and horizon-calibration hypotheses." CLA-375 turned those two claims into leg-selection rules. This brief asks the post-mortem question: **did either mechanism actually cost us tickets, and would any fix have raised ticket hit rates?** It checks both sides: legs a rule would have dropped that missed, and legs it would have dropped that won.

1. **The horizon mechanism cost no December tickets.** None of December's 19 one-miss tickets lost to a leg bought in play or 12+ hours early (12 of the 19 had a usable start time). Dropping in-play legs from 107 complete placed tickets rescues 5 tickets, against 5.95 expected from shortening alone. Added on top of the standing vetoes, the horizon rules rescue 5 more against 5.54 expected. Both are null.
2. **The early-placement losses were class mix, not horizon.** Unique legs placed 12+ hours early hit 76.9% against an 83.8c ask (n 134, 15 games, SE 4.6). Within the Dec 23 slate, early legs ran −7.0 pp and late legs −1.7 pp. But the misses sit in sub-96c `*PROT` YES (27/37), unprotected YES props (17/25) and tails. After the standing vetoes, early legs run −1.5 pp (SE 5.6), and early legs at 85c+ hit 22 of 23. A rule to re-quote at 6 hours and drop legs whose price fell would have cut 23 winners for 2 misses.
3. **In-play legs are the one horizon gap that survives the standing vetoes, but it does not move tickets.** Compliant legs bought after the start hit 86.5% against an 89.4c ask (−2.9 pp, SE 2.5, n 244, 29 games). In the first hour of play the gap is −4.0 pp (SE 3.1). Compliant legs bought 0–6 hours pregame ran **+1.3 pp** (SE 0.8, n 1,848). In the Dec 1–14 fold, in-play ticket legs ran +0.8 pp. This is shadow-grade and goes in as a pregame-hygiene block, not as a hit-rate promotion.
4. **Rungs above 25x are where the money went, and they were priced as lotteries.** Since Sep 23, 473 tickets at posted multiples above 25x took $1,258.27 and won 0. Their own prices implied 3.38 wins (Poisson p 0.034). The priced subset implied 1.83 wins at the ask (p 0.16). The median share of the at-ask multiple that Kalshi paid was 1.01 at 5x or less, 0.87 at 5–25x, 0.73 at 25–100x, 0.68 at 100–300x and 0.48 at 300–1000x. On the 334 priced tickets above 25x, that markup alone cost **$202.37 of $575.54 staked (35%)** before any leg missed. At 5x or less it cost $2.12 of $43.67 (5%).
5. **The 5–25x rung is where leg accuracy decided tickets.** 51 priced tickets expected 3.63 wins at the ask and won 0 (Poisson p 0.027). The rung had 14 one-miss tickets. Standing orders now cover 12 of the 14 sole misses: 5 unprotected YES props, 4 player NO ceilings, 2 copies of one sub-96c `*PROT` leg (Giannis 8+ rebounds, Dec 25), and 1 game-total YES at 73c. The leg-count and horizon mechanisms explain none of them.
6. **Dabble's 16-leg failure is the leg-count problem in its purest form.** Across 32 graded 16-leg slips (Oct 21–Dec 11), the median chance of all 16 hitting was about 0.1%. The slips expected 0.32 clean in total and got 0. They expected 183.6 misses and got 193. Leg probabilities were overconfident in Oct–Nov (70–80% band −16.8 pp, 80–90% band −31 pp) and calibrated in December. A 16-leg slip from 0.55–0.75 legs cannot be fixed by calibration. The fix is a per-leg floor: p ≥ 0.92 gives P(16/16) ≈ 0.26 at calibrated prices.

**Verdict for this brief:** neither Verdict mechanism caused losses beyond what the standing vetoes already remove. The fixes that raise ticket hit rates are the ones already in force: sub-96c `*PROT` YES, unprotected YES props, NCAAB legs, and player NO ceilings stay out. This brief adds three shadow lint items: (a) block legs whose game has started or whose start time is unverified; (b) report each ticket's credit share and dollar markup drag before placement; (c) enforce the Dabble per-leg floor. **No promotion.** Live code and live tickets are unchanged under the research-only hold.

Standing rules hold throughout. Every Kalshi ticket keeps Protected Picks on. `*PROT` stays mandatory on YES player props, with the 96c ask floor. NCAAB stays off live tickets. Dabble slips stay at exactly 16 legs. When a safer rung is at its exposure cap, switch players rather than drop to a tighter rung. Stakes are in dollars.

---

## 1. What the Verdict heading claims and what earlier work found

| Claim (Dec 24 note) | Source | Earlier result | What this brief adds |
|---|---|---|---|
| Parlays are priced above the product of the leg prices, and the markup grows with leg count | Moshrefi, arXiv 2607.14430 (moneyline only) | CLA-187: the markup tracks the posted multiple, not the leg count. CLA-375: the ln(legs) coefficient is 0.026 (SE 0.077) once the multiple is held fixed | Dollar cost by rung; which rungs could have won; anatomy of sole misses |
| Leg calibration drifts near expiry and at long horizons | Le, arXiv 2602.19520 | CLA-185/187: a horizon calibrator never beat the raw mid. CLA-375: 12h+ tight 90–95c mids run 1.4–1.6 pp high; in-play placed legs −3.2 pp | Did horizon cost tickets? Is the gap still there after the standing vetoes? Do horizon rules pass the passed-winner check? |
| Season-grouped CV, isotonic calibration, clipping | Kaggle MMLM 2026 | CLA-183 rejected; CLA-184 kept min(model, mid) | Not re-tested |

---

## 2. Data, definitions and leakage controls

| Extract | Rows | Content | Built by |
|---|---|---|---|
| `CLA-187_scripts/plc_hz.jsonl` | 7,363 ticket legs, 195 tickets, slates Dec 3–25 | Placed leg: ticker, side, ask at placement `a`, class, sport, outcome `y`, `hrs` from placement to start (negative means in play) | CLA-187, from `CLA-175_scripts/tl.jsonl` joined to tip times in `CLA-090_scripts/legs_fl.jsonl` |
| `CLA-187_scripts/asof.jsonl` | 134,472 | Quote in force at 10 min, 1h, 3h, 6h, 12h and 24h before start | CLA-187 |
| `CLA-456_scripts/tk.jsonl` | 561 tickets, Sep 23–Dec 26 (558 with stake and contracts) | Ticket: legs, stake, contracts, win, ask product `A`, missed legs with class and ask | CLA-456 |
| `CLA-055_scripts/legs_graded.jsonl` | 704 Dabble legs (654 with p and outcome), 41 slips | Model p, outcome, slip id, date | CLA-055 |

**Checks I ran on the inputs.**
- *Time zones.* Both the placement time (`tl.jsonl ts`) and the tip time (`legs_fl.jsonl tip`) are in Pacific local time with an offset. CLA-187 dropped the offset from both, so `hrs` is consistent. Spot check: DEN@LAC on Dec 21 tipped at 7:30 PM PT and was placed at 12:00 PM, so `hrs` = 7.49. Correct.
- *Coverage.* Tip times exist only for legs CLA-090 tracked, so `plc_hz` covers Dec 3–25 only. Only 107 of its 195 tickets have every leg present. Ticket counterfactuals use those 107. Leg panels use all rows.
- *Price.* All-in cost per contract is c = stake/contracts. The fee-stripped price P inverts c = P + 0.07·P·(1 − P), so P = (1.07 − √(1.1449 − 0.28c))/0.14. Posted multiple = 1/P. **Credit share** = A/P is the fraction of the at-ask multiple actually paid.

**Definitions.**
- Gap = hit rate − ask, in pp, unless the text says mid.
- Brier = mean (y − p)².
- **Unique leg** = ticker plus side. A leg used on several tickets is counted once, at its closest-to-start placement. This removes the reuse correlation that invalidates ticket-clustered SEs (the CLA-452 trap).
- SE is clustered by game (the second ticker segment): SE = √(Σ_g (Σ_{i∈g}(y_i − a_i))²)/n.
- **Folds** by slate date: F0 Sep 23–Nov 30, F1 Dec 1–14, F2 Dec 15–26.
- **Compliant** means a leg that passes today's standing hit-rate vetoes: not NCAAB, not an unprotected YES prop, not `*PROT` YES under 96c, ask ≥ 80c. Player NO ceilings are not dropped in this filter because CLA-450/452 found them calibrated. They are vetoed by standing order, and section 4.3 counts them separately.
- **Rescue test** (CLA-456 method): a ticket is rescued if every miss is a dropped leg. Under an ask-calibrated null, the expected rescue count is Σ A_keep·(1 − A_drop). The **kill test** looks only at tickets whose kept legs all hit, and compares how many had a dropped-leg miss with Σ(1 − A_drop).

**Leakage.** Every quote is the one in force at or before its checkpoint, and every outcome is from Dec 26 or earlier. No threshold was fitted here: the 0h, 12h, 2c and 96c cut-offs come from CLA-375, CLA-394 and CLA-452. The standing-veto replay (S_std) is *in-sample*, because those vetoes were chosen on Dec 21–26 data. The text says so wherever it is used.

---

## 3. The horizon mechanism on placed legs

### 3.1 Hit rate versus ask by hours before start (ticket legs, pass p1)

| Placed at | n | Hit | Ask | Gap (pp) | SE | Brier at ask |
|---|---|---|---|---|---|---|
| In play | 664 | 84.6 | 87.8 | −3.2 | 1.8 | 0.127 |
| 0–1 h | 1,650 | 87.0 | 88.5 | −1.5 | 1.7 | 0.106 |
| 1–3 h | 2,192 | 85.3 | 87.3 | −2.0 | 1.6 | 0.118 |
| 3–6 h | 2,074 | 86.1 | 87.6 | −1.5 | 1.8 | 0.115 |
| 6–12 h | 565 | 86.4 | 87.2 | −0.9 | 3.3 | 0.123 |
| 12 h+ | 218 | 76.1 | 84.8 | −8.6 | 4.9 | 0.181 |

By fold, in-play legs ran +0.8 pp in F1 (n 92) and −3.8 pp in F2 (n 572, SE 2.0). A rule fixed on F1 would not have flagged in-play legs. All 218 legs placed 12+ hours early are F2 NBA legs from two placement events: Dec 23 (8 tickets placed 20–23 hours out) and Dec 25 (7 tickets placed about 3 days out). Two clusters cannot support a horizon rule on their own.

### 3.2 Unique legs, and the same legs after the standing vetoes (passes p8, p12)

| Placed at | All unique legs: n / games / gap (SE) | Compliant legs: n / games / gap (SE) | Non-compliant legs: n / gap (SE) | Compliant at 85c+: n / gap (SE) |
|---|---|---|---|---|
| In play | 465 / 55 / −2.3 (1.7) | 244 / 29 / **−2.9 (2.5)** | 221 / −1.7 (2.1) | 202 / −1.0 (2.3) |
| 0–6 h | 3,263 / 278 / −0.7 (0.7) | 1,848 / 125 / **+1.3 (0.8)** | 1,415 / −3.4 (1.3) | 1,621 / +1.3 (0.8) |
| 6–12 h | 172 / 41 / +1.9 (3.1) | 73 / 14 / +0.3 (2.9) | 99 / +3.0 (4.4) | 60 / −1.9 (4.1) |
| 12 h+ | 134 / 15 / −6.9 (4.6) | 77 / 15 / −1.5 (5.6) | 57 / **−14.2 (9.9)** | 23 / +8.2 (5.6) |

What this shows:
- **The early-placement loss is a class-mix loss.** Non-compliant legs placed 12+ hours early ran −14.2 pp. Compliant ones ran −1.5 pp, inside one SE. By class, the early legs hit as follows: `*PROT` YES 27/37 at an 86.8c ask, unprotected YES props 17/25 at 82.7c, tails 19/28 at 80.7c, NO ceilings 43/48 at 84.2c (pass p11). The standing vetoes already remove the classes that failed.
- **The Dec 23 same-slate control.** Early legs ran −7.0 pp (n 126, 10 games) and late legs on the same slate −1.7 pp (n 639). The difference has the right sign, but it shares a cause with the class mix: the early waves were the `*PROT` and YES-prop-heavy waves.
- **The in-play gap survives the vetoes.** Compliant legs bought in play ran −2.9 pp against +1.3 pp for compliant legs bought 0–6 hours pregame. The contrast is about −4.2 pp, z about −1.6. The loss is concentrated in the first hour of play: −4.0 pp (SE 3.1, n 154, 10 games) within 60 minutes of the start, against +1.1 pp beyond 60 minutes. This fits the stale-quote reading in CLA-182/185 (asks that have not yet repriced to early game events) better than the paper's "last 10 minutes before expiry" effect. Too few placed legs fall inside the last minutes before start to test the latter (CLA-187 README).

### 3.3 Late price moves on placed legs (pass p2)

These are unique legs placed at least 1 hour before start, with a tight quote 10 minutes before start (n 1,638).

| Ask at placement → ask 10 min before start | n | Hit | Placement ask | Late mid | Gap vs placement ask | Gap vs late mid |
|---|---|---|---|---|---|---|
| Fell 2c+ | 83 | 80.7 | 83.3 | 79.5 | −2.6 | +1.3 |
| Flat | 1,444 | 85.5 | 86.4 | 85.6 | −0.9 | −0.1 |
| Rose 2c+ | 111 | 86.5 | 85.1 | 86.4 | +1.4 | +0.1 |

The late mid is calibrated in every cell, and only 5% of placed legs moved down 2c or more. Brier is 0.1204 at the placement ask and 0.1205 at the late mid or at min(placement, late). This agrees with CLA-375 item 3 and adds nothing at ticket level.

---

## 4. Ticket counterfactuals, both sides

### 4.1 Horizon drop rules on 107 complete tickets (pass p3)

| Rule (drop these legs) | Tickets touched | Legs dropped | Dropped that hit (passed winners) | Dropped that missed | Rescued | Expected rescued (null) | Kill test: observed / expected | Median multiple given up |
|---|---|---|---|---|---|---|---|---|
| H1: in play | 9 | 244 | 198 | 46 | 5 | 5.95 | 5 / 5.58 | 29.1x |
| H2: placed 12h+ | 0 | 0 | — | — | 0 | 0 | — | — |
| H3: ask fell 2c+ by 10 min before start | 53 | 81 | 54 | 27 | 0 | 0.26 | 0 / 0 | 1.16x |
| S_std: standing vetoes (in-sample) | 97 | 1,442 | 1,192 | 250 | 20 | 12.92 | 20 / 15.23 | 4.9x |
| S_std plus in-play plus 12h+ | 97 | 1,602 | 1,316 | 286 | 25 | 18.46 | 25 / 20.56 | 7.1x |

Reading the table:
- **H1 is pure shortening.** It rescues 5 tickets against 5.95 expected from removing legs alone. The 9 tickets it touches had 24–48 legs each, and the 244 dropped legs carried a median 29x of multiple.
- **H2 cannot be tested on tickets.** No complete ticket contains a 12h+ leg; those waves lack full tip coverage.
- **H3 rescues nothing.** The early-leg version is worse: legs placed 12h+ early whose 6-hour ask had fallen 2c+ hit **23 of 25** (pass p11). A re-quote-and-drop rule would mostly have removed winners.
- **The standing vetoes beat the null in-sample.** S_std rescues 20 against 12.92 expected (z about 2.0 on Poisson variance) and kills 20 of 21 against 15.23. This replicates CLA-452/455 on a different ticket subset. It is not out of sample.
- **The horizon rules add nothing on top.** Adding the in-play and 12h+ drops to the standing vetoes rescues 5 more tickets against 5.54 more expected.

### 4.2 Did the horizon mechanism cause any December sole miss? (pass p7)

December had 19 one-miss tickets. 12 of their sole-miss legs have a placement-to-start time: none was in play and none was 12h+ early (range 0.4–6.1 h). The sole misses were:
- 5 `*PROT` YES legs below 96c: four 90c copies of the same Giannis rebounds leg on Dec 25, and one at 80c;
- 6 unprotected YES props;
- 5 player NO ceilings;
- 2 NCAAB game lines: a Marquette spread NO at 89c and a game total YES at 82c;
- 1 unpriced NBA moneyline (BKN@CHI, Dec 7).

This matches CLA-455: every December sole miss except the moneyline now carries a standing veto.

### 4.3 The multiple mechanism: what each rung paid and won (passes p4, p5, p6)

All tickets Sep 23–Dec 26 with stake and contracts (n 558, 10 wins):

| Posted multiple | Tickets | Wins | Wins implied by price | Staked | Returned | ROI | Priced tickets | Wins implied at ask | Median credit share A/P |
|---|---|---|---|---|---|---|---|---|---|
| ≤ 5x | 26 | 7 | 9.70 | $68.66 | $59.06 | −14% | 25 | 9.31 | 1.007 |
| 5–25x | 59 | 3 | 5.11 | $148.25 | $142.35 | −4% | 51 | 3.63 | 0.871 |
| 25–100x | 114 | 0 | 2.19 | $310.03 | $0 | −100% | 97 | 1.31 | 0.729 |
| 100–300x | 124 | 0 | 0.80 | $381.72 | $0 | −100% | 84 | 0.38 | 0.684 |
| 300–1000x | 182 | 0 | 0.35 | $405.78 | $0 | −100% | 131 | 0.13 | 0.475 |
| 1000x+ | 53 | 0 | 0.04 | $160.74 | $0 | −100% | 22 | 0.01 | 0.544 |

Dollar decomposition on priced tickets (fair-at-ask return = Σ stake·A/P, the expected return if every leg hit at its ask):

| Posted multiple | Staked | Fair-at-ask return | Markup drag | Drag share | Realized | P(0 wins) at ask |
|---|---|---|---|---|---|---|
| ≤ 5x | $43.67 | $41.55 | $2.12 | 4.9% | $59.06 | ≈ 0 |
| 5–25x | $110.59 | $90.02 | $20.57 | 18.6% | $0 | 0.027 |
| 25–100x | $171.02 | $129.40 | $41.62 | 24.3% | $0 | 0.269 |
| 100–300x | $146.58 | $102.95 | $43.63 | 29.8% | $0 | 0.683 |
| 300–1000x | $224.80 | $120.29 | $104.52 | 46.5% | $0 | 0.874 |
| 1000x+ | $33.14 | $20.54 | $12.60 | 38.0% | $0 | 0.988 |

Reading the tables:
- **Above 25x the result is what the prices said.** Zero wins was the likely outcome at the ask (P(0) = 0.16 pooled) and still likely at the price paid (0.034). The markup took 35% of stake before any leg was graded. No leg-selection fix changes that arithmetic; only the rung choice does. CLA-375 already showed that breaking even at 100x or more needs each leg to beat its ask by 1.0–1.6% relative, and no measured selector does.
- **At 5–25x, leg accuracy decided the result.** The 3 wins in this rung were unpriced Dec 15 same-game stacks. The 51 priced tickets expected 3.63 wins at the ask and got 0 (p 0.027). Sole misses on the 14 one-miss tickets in the rung: 5 unprotected YES props (three at 97c on Nov 2, plus 93c and 83c); 4 player NO ceilings; 2 copies of the 90c Giannis `*PROT` rebound leg on Dec 25; 1 NBA game-total YES at 73c; 1 unpriced moneyline; 1 unpriced NHL spread NO. **12 of the 14 are now vetoed**: 8 by the hit-rate vetoes and 4 by the player-NO standing order.
- **Leg count alone does not explain it.** Wins by leg count: ≤5 legs 2 of 14, 6–10 legs 2 of 36, 11–20 legs 1 of 147, 21–40 legs 5 of 209 (three of them were Dec 15 same-game stacks), 41+ legs 0 of 152. Credit share falls with leg count (0.96 / 1.00 / 0.82 / 0.63 / 0.55), but CLA-375's regression shows this is the multiple acting through leg count.

### 4.4 Passed winners on the multiple side

No ticket above 25x won, so capping the rung gives up no realized winner. The forgone upside is expected value only. At the ask, the 334 priced tickets above 25x carried $373.18 of fair-at-ask return on $575.54 staked (0.65 per dollar), against 0.95 per dollar at 5x or less. A rung cap cannot lose a realized winner, but its expected-value case rests on the credit-share column, not on hit rates.

---

## 5. Dabble 16-leg accuracy (passes p9, p10)

32 of the 41 graded slips have exactly 16 legs with probabilities.

| Measure | Value |
|---|---|
| Clean 16/16 slips: expected / observed | 0.32 / 0 |
| Misses: expected / observed | 183.6 / 193 (+5%) |
| Median P(16/16) per slip | about 0.001 |
| Weakest leg per slip | 0.36–0.88 (only `2026-11-01_td_safe` was above 0.85: P(16/16) 0.248, 2 misses) |

Leg calibration by band and era (654 legs):

| p band | Oct–Nov: n / hit / p / gap | Dec: n / hit / p / gap | All: Brier |
|---|---|---|---|
| 90%+ | 13 / 92.3 / 92.3 / 0.0 | — | 0.071 |
| 80–90% | 26 / 53.8 / 84.8 / −31.0 | 1 / 100 / 80.8 | 0.338 |
| 70–80% | 82 / 58.5 / 75.4 / −16.8 | 28 / 75.0 / 75.3 / −0.3 | 0.252 |
| 60–70% | 188 / 56.9 / 64.6 / −7.7 | 149 / 66.4 / 64.7 / +1.7 | 0.238 |
| < 60% | 74 / 55.4 / 56.2 / −0.8 | 93 / 53.8 / 54.1 / −0.3 | 0.250 |

The December Dabble model is calibrated, so calibration is not what broke December slips. Leg level is: at calibrated p ≈ 0.65, a 16-leg slip clears about once in a thousand. This is the Verdict leg-count point applied to a fixed-length slip. Because the length is fixed at 16, the only lever is per-leg probability:

| Per-leg p (all 16 equal, calibrated) | P(16/16) | Expected misses |
|---|---|---|
| 0.65 | 0.0010 | 5.6 |
| 0.85 | 0.074 | 2.4 |
| 0.92 | 0.26 | 1.3 |
| 0.95 | 0.44 | 0.8 |
| 0.965 (CLA-393 Dabble mid floor) | 0.57 | 0.6 |

CLA-393 found Dabble legs at mid ≥ 0.965 hit about 95%. The Dabble rule is therefore a 0.92 per-leg floor (D3, already on the CLA-375 lint), with the board supplying 16 such legs or the slip not built. Blaine places Dabble slips himself; this is a candidate-list rule only.

---

## 6. Shadow specification

### 6.1 Feature definitions

| Feature | Definition | Source at decision time |
|---|---|---|
| `hrs_to_start` | (verified start time − placement time) in hours, both in UTC | Pool `start_utc` and `start_source`; placement clock |
| `start_verified` | `start_source` ∈ {espn, league, kalshi_event} and not "unreliable" | Pool |
| `in_play` | `hrs_to_start < 0` | Derived |
| `early_12h` | `hrs_to_start ≥ 12` | Derived (informational, no veto) |
| `standing_veto` | First match of: NCAAB; unprotected YES prop; `*PROT` YES with ask < 0.96; player NO ceiling; ask < 0.80 | Pool |
| `A` | ∏ leg asks | Pool |
| `P_mid` | ∏ leg mids, where mid = (ask + bid)/2 | Pool |
| `P_paid` | Fee-stripped quoted price, (1.07 − √(1.1449 − 0.28c))/0.14 with c = cost per contract | Placer quote |
| `credit_share` | A / P_paid | Derived |
| `markup_drag_usd` | stake × (1 − credit_share) | Derived |
| `dabble_min_p` | min leg p on a 16-leg slip | Dabble candidate list |

### 6.2 Rules (shadow; not wired into live code)

```
for each candidate ticket T:
    for each leg L in T:
        if not L.start_verified or L.in_play:
            flag L "PREGAME_HYGIENE"          # block on a pregame ticket
        if L.standing_veto:
            flag L L.standing_veto            # already in force by standing order
        if L.early_12h:
            note L "EARLY_12H"                # informational; no veto (sections 3.2, 4.1)
    compute A, P_mid, P_paid, credit_share, markup_drag_usd
    if any leg flagged PREGAME_HYGIENE: verdict = BLOCK_PREGAME_HYGIENE
    elif any standing veto:             verdict = BLOCK_STANDING_VETO
    elif A < 0.04 or credit_share < 0.80: verdict = LOTTERY_PRICED   # report, do not block
    else:                               verdict = OK
    report to Blaine: n, A, P_mid, posted multiple, credit_share, markup_drag_usd, verdict

for each Dabble slip D:
    require len(D) == 16
    flag every leg with p < 0.92; report P(16/16) = prod p and expected misses
```

`LOTTERY_PRICED` is a report, not a block. Blaine sets rungs and stakes. When he asks for 50x–1000x, the pre-bet summary should show the credit share and dollar markup drag beside the multiple. Where a safer rung is at its exposure cap, the builder switches players; it never moves to a tighter ceiling rung on the same player.

### 6.3 Post-mortem attribution (after settlement)

Each miss gets exactly one cause, checked in this order: standing veto → `IN_PLAY` → `EARLY_12H` → `COMPLIANT_MISS`. A ticket counts as rescued by the standing rules only if every miss carries a standing-veto cause. Each attribution row also logs the ask-calibrated null `A_keep·(1 − A_drop)` and the number of dropped legs that hit (passed winners), so the rescue count can always be read against the null.

### 6.4 Shadow output schema (`cla466_shadow_v1`, one JSON line per ticket)

```json
{"schema": "cla466_shadow_v1",
 "lint": {"tk": "str", "n": 0, "A": 0.0, "P_mid": 0.0, "P_paid": 0.0,
          "credit_share": 0.0, "posted_mult": 0.0, "markup_drag_usd": 0.0,
          "verdict": "OK|BLOCK_PREGAME_HYGIENE|BLOCK_STANDING_VETO|LOTTERY_PRICED",
          "legs": [{"m": "ticker", "s": "yes|no", "a": 0.0, "mid": 0.0, "cls": "str",
                    "sp": "nba|nfl|nhl|ncaaf|mlb|cbb", "hrs": 0.0,
                    "flags": ["IN_PLAY_AT_PLACEMENT|START_UNVERIFIED|EARLY_12H"],
                    "standing_veto": "str|null", "y": "0|1|null"}]},
 "postmortem": {"tk": "str", "n_miss": 0,
                "causes": ["standing veto code|IN_PLAY|EARLY_12H|COMPLIANT_MISS"],
                "rescued_by_standing": false, "null_rescue_prob": 0.0, "passed_winners": 0}}
```

Prototype: `CLA-466_scripts/cla466_verdict_postmortem.py`, pure functions, **not executed** (Python is refused in this runner). Its logic mirrors passes p3, p5, p8 and p12, which did run.

### 6.5 Promotion criteria

Nothing in this brief is promoted. Each shadow item would need all of the following:
1. Blaine has seen it and said yes.
2. A forward t-stat ≥ 3.0 on unique legs, game-clustered, on slates after Dec 26. For the in-play block: compliant in-play legs vs compliant 0–6h pregame legs, with the gap measured against the ask.
3. The rule passes the passed-winner check: the dropped legs' hit rate is below their ask, and the ticket rescue count beats Σ A_keep·(1 − A_drop) at t ≥ 3.0.
4. Every tested variant is in the multiple-testing ledger (12 entries from this brief), and the Dec 27+ holdout stays sealed until the forward window closes.

The credit-share report and the Dabble 0.92 floor are reporting items, not hit-rate claims. They need only Blaine's yes to appear in pre-bet summaries.

---

## 7. Limits and caveats

- **Horizon coverage.** Placed-leg horizon data covers Dec 3–25, mostly NBA, NHL and NCAAB. NFL, NCAAF and MLB placed legs have no tip join, so the horizon findings carry to football and baseball only as a prior.
- **Small clusters.** The 12h+ result rests on two placement events, and the in-play result on 29 compliant games. Neither reaches z 2.
- **Sole-miss timing.** 7 of 19 December sole-miss legs have no placement-to-start time. Six of the 7 are unprotected YES props or player NO ceilings, which the standing orders already remove; the seventh is the unpriced moneyline. So the "zero horizon-caused sole misses" statement could change by at most those 7.
- **Price model.** The price inversion assumes the standard 7% fee curve. Small-ticket pricing (the dollar floor, CLA-311) inflates credit share losses at low stakes, so the drag column partly reflects ticket size as well as rung.
- **Unpriced tickets.** 148 tickets have no ask product. They are in the win and stake columns but not in the credit-share columns.
- **Dabble data ends Dec 11.** It has no placement timing, so the horizon question cannot be asked for Dabble.

---

## 8. Recommendation

1. Keep the standing vetoes exactly as they are. They are the only rules here that rescue tickets beyond shortening (in-sample).
2. Shadow-log `PREGAME_HYGIENE` blocks (in-play or unverified start) and attribute misses with the section 6.3 order from the next slate. Re-read after 10 slates.
3. Add credit share and dollar markup drag to the pre-bet summary Blaine sees, next to the posted multiple. This is reporting, not a change to construction.
4. Do not add an early-placement or price-drop veto. Both fail the passed-winner check.
5. For Dabble, build 16-leg candidate lists only from legs at p ≥ 0.92, and show P(16/16) beside each slip.

All of this waits for Blaine. The research-only hold stays in force.

---

## 9. Files (`research/claude_architect/reports/CLA-466_scripts/`)

| File | Content |
|---|---|
| `p1_placed_horizon.json` | Ticket-leg hit/ask/gap/Brier by horizon, fold, class, sport |
| `late_q.jsonl`, `q6h.jsonl` | Quote at 10 min and 6 h before start, keyed by ticker:side (from `CLA-187 asof.jsonl`) |
| `plc_late.jsonl` | Placed legs joined to the 10-min quote |
| `p2_late_move.json` | Late price move vs hit, unique legs |
| `p3_ticket_cf.json` | Ticket rescue and kill tests for six drop rules |
| `p4_multiple_ladder.json` | Wins, stake, return and credit share by posted multiple and leg count, plus the 10 winning tickets |
| `p5_markup_drag.json` | Dollar markup drag by rung |
| `p6_rung5_25.json` | Anatomy of the 5–25x rung and its 14 sole misses |
| `p7_sole_miss_horizon.json` | Horizon of December sole-miss legs |
| `p8_unique_horizon.json` | Unique-leg horizon panel, in-play by minutes, Dec 23 control |
| `p9_dabble_slips.json`, `p10_dabble_bands.json` | Dabble slip results and band calibration |
| `p11_early_requote.json` | 12h+ legs against their 6 h re-quote; class mix |
| `p12_horizon_after_standing.json` | Horizon gap for compliant and non-compliant legs |
| `multiple_testing_ledger.jsonl` | 12 tested variants |
| `cla466_verdict_postmortem.py` | Shadow lint and attribution prototype (not executed) |

Every pass is a single inline `jq` program over the inputs in section 2; the command for each is the obvious `jq -s` over the named input with the cells shown in its output file.
