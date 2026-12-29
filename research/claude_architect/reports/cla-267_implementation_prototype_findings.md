# CLA-267 — Implementation prototype: the GB-145 "Findings" rule engine

Chief Quant and Pre-Live Auditor, 2026-12-27 (08:44–09:15 AM PT). Research and prototype only: no orders, no RFQs, no database opened, no production file edited, nothing committed.

## Executive summary

1. **What this is.** "Findings" is the six-item list in `research/discovery/all_sport_booster_universe.md` §3 (lines 110–122): independent legs are paid at full odds, same-game legs are haircut, 99–100¢ legs can cost payout, makers differ, tick rounding, caveats. CLA-177 and CLA-206 tested it and left a rule set whose Python was never run. This brief delivers that rule set as a **working, executed, unit-tested module** with a shadow-output schema.
2. **It runs and it reproduces the earlier work.** `CLA-267_scripts/cla267_findings_shadow.py` (standard library only) passed 18 of 18 unit tests and rebuilt the CLA-206 replay from the raw extracts: same 344-row pricing panel, same walk-forward curve error (0.306 against 0.631 for the product of asks), same 51 trimmed tickets and 224 trimmed legs.
3. **Verdict on hit rate is unchanged: REJECT as a hit-rate or calibration feature.** Nothing in the Findings list improves the chance that a leg hits. The engine is a pricing-hygiene and audit tool.
4. **New evidence on the one open assumption.** The trim assumes a shorter ticket re-prices on the curve with the same residual. On real nested ticket pairs this held within 5% for 1–2 legs removed (4 pairs), but the shorter ticket came in 18–25% dearer than predicted in the only two walk-forward pairs with 3–5 legs removed above 300x. The trim therefore ships with an **8% safety margin**, which keeps 39 of the 51 trims and a 7% gain in expected wins (12% with no margin).
5. **The trim still saves no losing ticket** at any margin (0 of 117). Trimmed legs were ordinary legs: 90.2% hit against a 91.5¢ ask, Brier 0.088.
6. **The audit flags separate good legs from bad ones.** On the replayed tickets, legs with no flag hit 85.3% against an 86.1¢ ask. `*PROT` YES legs under 95¢ hit 80.7% against 87.6¢. NCAAB game totals hit 76.0% against 85.3¢. Both flags are counts in the shadow row; one is already blocked by the pre-bet audit.
7. **The 98.5¢ gate never fired** on a surplus leg in the replay (1 of 151 targeted tickets held any such leg). Placed legs at 99¢ in permitted classes went 72 for 72; all 3 misses were unprotected YES props, which the `*PROT` rule already bars.
8. **Nothing is promoted.** Everything is shadow. Promotion tests are in §9.

---

## 1. Scope, data, method, limits

**Scope.** Six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). The module flags any other sport as `NON_CORE_SPORT`. Protected Picks stays on and `*PROT` stays mandatory on every YES player prop; the module only counts breaches, it never swaps a leg. Dabble slips stay at exactly 16 legs. Stakes are in dollars.

**Data (all JSONL extracts made by earlier briefs; no database).**

| Panel | Rows | Dates | File |
|---|---|---|---|
| Pricing panel | 344 core-sport tickets with every leg ask known; 219 test fills | 21 days, Oct 21 – Dec 26; test days Dec 2 – Dec 26 | `CLA-079_scripts/obs.jsonl` |
| Ticket-leg table | 18,202 graded ticket-leg rows on 561 tickets; 8,062 unique priced leg-sides | Sep 23 – Dec 26 | `CLA-206_scripts/tl2.jsonl` |
| Targeted fills | 151 fills with a logged rung target | 15 days, Dec 3 – Dec 26 | join of the two above |
| Nested ticket pairs | 28 pairs (47 tickets) where one leg set is a strict subset of the other | Oct 29 – Dec 25 | `CLA-176_scripts/nested_pairs.jsonl` |
| CLA-206 reference replay | 151 rows | | `CLA-206_scripts/replay_wf.jsonl` |

**Method.** Chronological walk-forward. The curve slopes for each test day are fitted on earlier days only; the first five days are training only. Rules with fixed numbers (98.5¢, 95¢, 0.30, 0.03) need no fit. Every rule input is known before placement (leg asks, the ticket's own quote, the rung label). Outcomes are used only for scoring. Standard errors are clustered by game date where shown.

**Limits.**

1. No ticket or RFQ round exists after Dec 26. `data/real_kalshi_combos.jsonl` was last written at 11:12 PM PT on Dec 26. This is a replay, not a forward test.
2. The ticket-leg table has asks but no bids, so `kappa_mid` and `p_hit_shadow` are null in the replay rows. Those fields are exercised only in the unit tests.
3. Nested pairs are different tickets placed minutes apart, not re-quotes of the same ticket. Three of the four small-removal pairs on Dec 3 share tickets.
4. Curve knots (20x, 300x, 3,000x) were chosen on the full sample in CLA-079. Only the slopes are walk-forward.
5. The replayed tickets won once in 117. Rules are scored on legs and on expected wins at the asks.
6. The R4′ surcharge detector is code and tests only. Sending RFQs is reserved to the order-authorised role.
7. MLB: no priced settled combo leg on disk. The MLB series names in the prop pattern are assumed, not checked against a live listing.

---

## 2. What was built

All files are in `research/claude_architect/reports/CLA-267_scripts/`.

| File | Content | Ran? |
|---|---|---|
| `cla267_findings_shadow.py` | The rule engine and the replay (469 lines, standard library) | Yes |
| `test_cla267_findings_shadow.py` | 18 unit tests | Yes, 18 passed |
| `parity_check.py` | Ticket-by-ticket comparison with the CLA-206 replay, margin sensitivity, nested-pair detail, 98.5¢ counts | Yes |
| `shadow_replay.jsonl` | 151 shadow rows, one per targeted real fill, schema `cla267_findings_shadow.v3` | Output |
| `res_replay.json`, `res_parity.json`, `replay_stdout.json` | Result tables behind this report | Output |
| `README.md` | Commands and check values | |

Commands (run from the repository root; `R` = `research/claude_architect/reports`):

```
python3 R/CLA-267_scripts/test_cla267_findings_shadow.py
python3 -I R/CLA-267_scripts/cla267_findings_shadow.py replay R/CLA-079_scripts/obs.jsonl R/CLA-206_scripts/tl2.jsonl R/CLA-176_scripts/nested_pairs.jsonl R/CLA-267_scripts
python3 -I R/CLA-267_scripts/parity_check.py R/CLA-079_scripts/obs.jsonl R/CLA-206_scripts/tl2.jsonl R/CLA-206_scripts/replay_wf.jsonl R/CLA-176_scripts/nested_pairs.jsonl R/CLA-267_scripts/shadow_replay.jsonl
```

The module refuses any path ending in `.db`, `.sqlite`, `-wal`, `-shm` or containing `box-store-snap` (`safe_path`, tested).

---

## 3. Parity with CLA-177 and CLA-206

Those two reports computed everything with inline `jq` because Python was refused in their sessions. This is an independent re-implementation from the same raw extracts.

| Quantity | CLA-177 / CLA-206 (jq) | This prototype (Python) | Match |
|---|---|---|---|
| Pricing panel | 344 rows, 21 days, 219 test rows on 16 days | 344, 21, 219, 16 | Yes |
| Full-sample curve slopes | 0.149, 0.284, 0.407 | 0.149, 0.284, 0.407 | Yes |
| Walk-forward error, curve / product of asks | 0.306 / 0.631 | 0.3064 / 0.6315 | Yes |
| Test fills with residual above +0.30 / below −0.30 | 32 / 52 | 32 / 52 | Yes |
| Unique priced leg-sides | 8,062 | 8,062 | Yes |
| Legs at 90¢+ | 3,183; ask 93.0; hit 92.5; 238 misses | 3,183; 92.97; 92.52; 238 | Yes |
| `*PROT` YES 95¢+ / 90–95¢ | 114 of 117 / 222 of 259 | 114 of 117 / 222 of 259 | Yes |
| NCAAB game totals at 90¢+ | 135 legs, 85.2% | 135 legs, 85.19% | Yes |
| Targeted fills | 151 on 15 days | 151 on 15 days | Yes |
| Reachable (posted multiple at or above the rung label) | 116 | 117 | See note 1 |
| Rung attainment: short / within 5% / over | 41 / 15 / 60 | 41 / 16 / 60 | See note 1 |
| Trim, highest ask first: tickets / legs | 51 / 224 | 51 / 224, same count on every one of the 151 tickets | Yes |
| Misses among trimmed legs / `*PROT` legs trimmed | 23 / 33 | 22 / 32 | See note 2 |
| Median win-chance gain | 1.33x | 1.334x | Yes |
| Losing tickets saved | 0 | 0 | Yes |
| Expected wins at asks, before → after | 1.283 → 1.437 | 1.274 → 1.429 | See note 1 |
| Largest gap in ln(ask product) / residual per ticket | | 0.0004 / 0.0005 | Rounding only |

Note 1. The reference file stores the posted multiple rounded to a whole number and its filter compared that rounded value with the label. Five boundary tickets flip: `D16_NBA90_LATE` (7.61x posted, label 8) and `D26W3_80_MAX` (61.917x, label 61.92) were counted reachable there and are not here; `D25W4_35`, `D26_COS089_25` and `D26W2B_F80_17X` (label equal to the posted multiple) are reachable here and were not there. None of the five is trimmed in either version. Swapping those five reproduces 1.283 from 1.274 to three decimals. On four of the five the logged "target" is the ticket's own posted multiple, so it is not a rung at all; §8 adds a rule for that.

Note 2. One trimmed leg in 224 differs. The per-ticket counts are identical, so this is a different choice between legs with the same ask on one ticket. I did not trace which ticket.

**Reading.** The jq numbers in CLA-177 and CLA-206 hold. The prototype can replace them as the reference implementation.

---

## 4. New results

### 4.1 Does a trimmed ticket price where the rule says? (nested real pairs)

CLA-206 listed this as its main unverified assumption. `nested_pairs.jsonl` has 28 real same-slate pairs where the smaller ticket's legs are a strict subset of the larger one's. For each pair I predicted the smaller ticket's price from the larger ticket's fill three ways and compared with the smaller ticket's actual fill. Error = ln(predicted price) − ln(actual price). Negative means the real shorter ticket was dearer than predicted, so it would fall short of the rung.

| Method | 8 pairs with 1–5 legs removed: MAE / bias | 11 pairs on walk-forward days, any size | 17 earlier pairs (full-sample slopes), 3–72 legs removed |
|---|---|---|---|
| Curve plus the larger ticket's residual (what the trim uses) | **0.140** / −0.078 | **0.256** / +0.108 | 0.709 / +0.366 |
| Full credit (price ÷ product of removed asks) | 0.161 / +0.061 | 0.493 / +0.483 | 1.628 / +1.587 |
| Curve only, no residual | 0.789 / −0.789 | 0.532 / −0.488 | **0.254** / −0.136 |

The eight small-removal pairs one by one:

| Date | Legs removed | Posted, small → large | Carry-residual error | Full-credit error |
|---|---|---|---|---|
| Dec 3 | 1 | 59x → 64x | −0.020 | −0.009 |
| Dec 3 | 1 | 142x → 176x | +0.002 | +0.032 |
| Dec 3 | 1 | 64x → 68x | −0.027 | −0.017 |
| Dec 3 | 2 | 59x → 68x | −0.047 | −0.026 |
| Nov 21 (full-sample slopes) | 3 | 9x → 17x | −0.348 | −0.348 |
| Dec 16 | 3 | 667x → 1,674x | −0.183 | +0.229 |
| Nov 11 (full-sample slopes) | 4 | 51x → 119x | +0.245 | +0.372 |
| Dec 22 | 5 | 363x → 1,093x | −0.248 | +0.253 |

- For one or two legs removed below 300x, both methods land within 5%, which is about one tick at those prices.
- For the two walk-forward pairs above 300x, the truth sat halfway. The implied price change per unit of posted multiple was 0.75 and 0.77; the curve uses about 0.57 in that zone (1 − 0.149 − 0.284) and full credit uses 1. The trim's predicted price was 18–25% too cheap.
- For large removals the ticket's residual does not carry at all; the curve alone is best. The trim removes a median of 3 legs, so that case does not arise.
- Sample: 8 small-removal pairs, 2 of them in the zone that matters. This is a lead, not a measurement.

**Decision.** Keep the carry-residual predictor and add a safety margin on the rung, default 8% (`margin=0.08`). Log the margin-0 trim next to it.

### 4.2 What a margin costs (walk-forward, 117 reachable targeted fills)

| Margin on the rung | Tickets trimmed | Legs dropped | Misses among them | Mean ask | Expected wins at asks, before → after | Losing tickets saved |
|---|---|---|---|---|---|---|
| 0 | 51 | 224 | 22 | 91.5¢ | 1.274 → 1.429 (+12.1%) | 0 |
| 5% | 45 | 183 | 17 | 91.4¢ | 1.274 → 1.401 (+9.9%) | 0 |
| **8%** | **39** | **152** | **14** | **91.6¢** | **1.274 → 1.367 (+7.3%)** | **0** |
| 10% | 37 | 145 | 14 | 91.6¢ | 1.274 → 1.358 (+6.5%) | 0 |
| 15% | 23 | 109 | 9 | 91.7¢ | 1.274 → 1.326 (+4.0%) | 0 |

In dollars, at a flat $5 a ticket and margin 0: expected return at the asks moves from $360 to $379 over the 117 tickets. On the 51 trimmed tickets at their real stakes ($60 in total) the payout if every leg hit falls from $19,361 to $14,893. That is the price of the higher win chance; the rung is still met on the predicted price.

### 4.3 Hit rate, calibration and Brier score by role and by flag

Ticket-leg rows on the 117 reachable targeted fills (Dec 3 – Dec 26). A leg on several tickets appears several times, so no clustered error is given for the flag rows.

| Group | Rows | Mean ask | Hit | Misses | Hit − ask | Brier (ask as forecast) |
|---|---|---|---|---|---|---|
| All legs | 4,493 | 86.2¢ | 83.8% | 727 | −2.4 | 0.1303 |
| Role: core | 4,269 | 85.9¢ | 83.5% | 705 | −2.4 | 0.1325 |
| Role: surplus (trimmed) | 224 | 91.5¢ | 90.2% | 22 | −1.3 (date-clustered SE 1.1) | 0.0876 |
| Surplus, Dec 3–12 | 117 | 92.2¢ | 89.7% | 12 | −2.5 | 0.0923 |
| Surplus, Dec 16–26 | 107 | 90.7¢ | 90.7% | 10 | 0.0 | 0.0823 |
| No flag | 2,643 | 86.1¢ | 85.3% | 389 | −0.8 | 0.1190 |
| `PROT_YES_BELOW_95` | 627 | 87.6¢ | 80.7% | 121 | −6.9 | 0.1566 |
| `*PROT` YES at 95¢+ | 34 | 95.2¢ | 94.1% | 2 | −1.1 | 0.0553 |
| `PROT_MISSING` (YES prop on a standard series) | 493 | 86.0¢ | 82.8% | 85 | −3.2 | 0.1355 |
| `NCAAB_GAME_TOTAL` | 379 | 85.3¢ | 76.0% | 91 | −9.3 | 0.1884 |
| `NCAAB_KALSHI_POOL_EXCLUDED` (all NCAAB) | 728 | 85.6¢ | 81.9% | 132 | −3.7 | 0.1452 |

Trimmed legs by class: NO props 95 legs, 95.8% against 91.2¢; spreads 44, 93.2% against 92.1¢; `*PROT` YES 32, 87.5% against 93.4¢; unprotected YES props 29, 79.3% against 90.1¢; game totals 23, 78.3% against 90.9¢.

- The trim removes ordinary legs. It does not find bad ones. Both halves of December agree.
- The standing-rule flags do find bad ones. Unflagged legs ran 0.8 points under their ask; `*PROT` floors under 95¢ ran 6.9 under; NCAAB game totals 9.3 under. This repeats CLA-178, CLA-205 and CLA-210 on a different cut of the same tickets, so it is confirmation of the flag wiring, not new evidence.

### 4.4 Unique legs at 90¢ and above (the brief's segments)

Unique leg-sides, earliest ticket, Oct 21 – Dec 26. The ask is the forecast and has no fitted part, so every date is a test date.

| Segment | Legs | Mean ask | Hit | Misses | Hit − ask (date-clustered SE) | Brier |
|---|---|---|---|---|---|---|
| All 90¢+ | 3,183 | 93.0¢ | 92.5% | 238 | −0.4 (0.5) | 0.0689 |
| Protected floors, `*PROT` YES | 376 | 93.6¢ | 89.4% | 40 | −4.2 (1.2) | 0.0949 |
| — at 90–95¢ | 259 | 92.0¢ | 85.7% | 37 | −6.3 (1.6) | 0.1268 |
| — at 95¢+ | 117 | 96.9¢ | 97.4% | 3 | +0.5 (1.2) | 0.0242 |
| NO ceilings (player prop NO) | 1,650 | 93.0¢ | 93.5% | 108 | +0.4 (0.7) | 0.0609 |
| Unprotected YES props | 668 | 92.8¢ | 92.4% | 51 | −0.5 (0.9) | 0.0706 |
| Tail totals (game totals), five sports | 89 | 92.4¢ | 94.4% | 5 | +2.0 (1.8) | 0.0533 |
| Team totals, five sports | 70 | 92.7¢ | 94.3% | 4 | +1.6 (2.9) | 0.0539 |
| Spreads, five sports | 47 | 92.1¢ | 89.4% | 5 | −2.7 (3.9) | 0.0960 |
| NCAAB game totals | 135 | 92.4¢ | 85.2% | 20 | −7.2 (2.7) | 0.1307 |

No Findings rule moves any row. The only rows far from their ask are the two the standing rules already cover.

### 4.5 The 98.5¢ gate on placed legs

| Set | Legs | Misses |
|---|---|---|
| Leg-sides ever placed at 98.5¢+ (six sports) | 87 | 3 |
| — NBA NO props | 36 | 0 |
| — `*PROT` YES (NBA 34, NFL 2) | 36 | 0 |
| — unprotected YES props (NBA 11, NFL 3) | 14 | 3 |
| — NCAAB moneyline | 1 | 0 |
| Targeted fills holding any such leg | 1 of 151 (2 legs, both core) | |
| Surplus legs at 98.5¢+ in the replay | 0 | |

- CLA-206 counted 64 legs with 3 misses because it took each leg's first placement price; this count takes any placement at 98.5¢+. Same three misses.
- In the classes we may still place, 99¢ legs went 72 for 72. Zero misses in 72 has probability 0.17 if the true rate is the 97.6% CLA-206 measured on quoted legs and 0.56 if it is 99.2%. The placed sample cannot tell those apart (95% upper bound on the miss rate: 4.1%).
- The gate costs nothing historically: it would not have fired once. Keep it as a shadow block on surplus legs and a warning on core legs. Do not call it a hit-rate rule.

---

## 5. Feature definitions and thresholds

Per ticket, at quote time:

| Feature | Definition |
|---|---|
| `ask_product` (`A`), `u` | Product of the side asks read with the quote; `u = ln(1/A)`; `posted_multiple = 1/A` |
| `curve_b` | Slopes `(b1, b2, b3)` of `ln(P/A) ~ b1·(u − ln 20)⁺ + b2·(u − ln 300)⁺ + b3·(u − ln 3000)⁺`, no intercept, ridge 1e-6, fitted on tickets from earlier days. Full-sample fallback 0.149, 0.284, 0.407 |
| `markup(u)` | The fitted sum above. Zero below 20x posted |
| `resid` | `ln(P_best / A) − markup(u)` |
| `rung`, `rung_valid` | Target gross multiple; valid only if `1/A ≥ rung` |
| `over_ratio` | `(1 / P_best) / rung` |
| `grid(p)` | Round up to $0.0001 if `p < $0.00995`, else to $0.001 |
| `p_hat(S)` | `grid(exp(−(u_S − markup(u_S) − resid)))` for a leg subset `S` |
| `quotes` | Count, best price, `second_gap = ln(P_second / P_best)`, `median_gap`, `took_best` |

Per leg:

| Feature | Definition |
|---|---|
| `cls` | `prot_yes`, `prop_yes`, `prop_no`, `game_total`, `team_total`, `spread`, `moneyline` (from the series name) |
| `band` | `<85`, `85-90`, `90-93`, `93-95`, `95-97`, `97+` |
| `kappa_mid` | `ln(ask) / ln(mid)` when the quote is two-sided and under 5¢ wide, else null |
| `p_hit_shadow` | `min(ask, mid)` when a bid is known, else null. A price anchor only; never above the ask |
| `role` | `surplus` if the trim drops the leg, else `core` |

Thresholds:

| Rule | Threshold | Action in shadow |
|---|---|---|
| R1′ trim to rung | `over_ratio ≥ 1.05`; drop highest ask first while `1 / p_hat(keep) ≥ rung × (1 + margin)`; `margin = 0.08` | `TRIM_AVAILABLE`, list of surplus legs, `p_hat_after` |
| R3 ask cap | ask ≥ 98.5¢ | `SURPLUS_ASK_985` (block) on surplus legs; `CORE_ASK_985` (warning) on core legs |
| R4′ surcharge | Two base and two base-plus-leg quotes in one burst; all legs pre-game; every quote under 5¢ wide; posted under 20x; void if a base ratio is outside ±0.02; flag if both with-leg ratios exceed 0.03 | `SAME_GAME_SURCHARGE` → swap the leg for one from another game or player |
| R5′ quote sanity | `resid > +0.30` → `QUOTE_DEAR`; `resid < −0.30` → `QUOTE_CHEAP`; `n_quotes_received < 2` → `QUOTE_THIN`; `second_gap > 0.50` → `QUOTE_WIDE`; accepted price above the best → `NOT_BEST_QUOTE` | Log; one re-quote on dear or thin |
| Rung state | `over_ratio < 0.95` → `SHORT_OF_RUNG`; `1/A < rung` → `RUNG_UNREACHABLE` | Builder adds a leg from a different player or game. Never a tighter rung on a player at an exposure cap |
| Standing rules | YES player prop on a non-`*PROT` series → `PROT_MISSING` (or `YES_PROP_NO_PROT_SERIES` where the sport has none); `*PROT` YES under 95¢ → `PROT_YES_BELOW_95`; NCAAB → `NCAAB_KALSHI_POOL_EXCLUDED`; other sports → `NON_CORE_SPORT`; `protected_picks` false → `PROTECTED_PICKS_OFF` | Counts in the row |
| Dabble | Exactly 16 legs, one leg per player, core sports | `NOT_16_LEGS`, `DUPLICATE_PLAYER`, `NON_CORE_SPORT` |

Firing rates on the 151 targeted real fills: `TRIM_AVAILABLE` 51, `SHORT_OF_RUNG` 41, `RUNG_UNREACHABLE` 34, `QUOTE_CHEAP` 29, `QUOTE_DEAR` 25, `QUOTE_WIDE` 3.

---

## 6. Core logic (as executed)

```python
def trim_to_rung(legs, price, rung, b, min_over=1.05, margin=0.0):
    u = -sum(log(l["ask"]) for l in legs)
    if exp(u) < rung:                      # label is not this ticket's rung
        return {"valid": False}
    resid = log(price) + u - markup(u, b)
    over = (1 / price) / rung
    keep, drop, uk, stopped = [], [], u, over < min_over
    for leg in sorted(legs, key=lambda l: (-l["ask"], l["ticker"])):   # highest ask first
        u2 = uk + log(leg["ask"])
        if not stopped and 1 / p_hat(u2, resid, b) >= rung * (1 + margin):
            drop.append(leg); uk = u2      # surplus: the rung is still met without it
        else:
            stopped = True; keep.append(leg)
    return {"valid": True, "over_ratio": over, "resid": resid, "keep": keep, "surplus": drop,
            "p_hat_after": p_hat(uk, resid, b), "win_chance_gain": exp(u - uk)}
```

Public functions: `fit_curve`, `walk_forward_curves`, `markup`, `grid`, `p_hat`, `trim_to_rung`, `r3_action`, `same_second_ratio`, `surcharge_flag`, `quote_stats`, `quote_sanity`, `leg_class`, `band`, `kappa_mid`, `leg_rule_flags`, `shadow_ticket`, `dabble16_check`, `replay`.

The curve is followed all the way down as legs come off, and the ticket keeps its own residual. A unit test checks that a 120-leg ticket far above 3,000x is not emptied (the failure CLA-206 hit with a local slope).

---

## 7. Shadow-output schema `cla267_findings_shadow.v3`

One JSON line per quoted ticket. It extends `cla206_combo_shadow.v2`; no v2 field is removed.

```json
{
  "schema": "cla267_findings_shadow.v3", "feed": "GB145-FINDINGS", "shadow_only": true,
  "ticket_id": "S2026…", "as_of": "2026-12-21T11:59:34-08:00",
  "n_legs": 46, "n_games": 12, "max_per_game": 6,
  "ask_product": 0.00231, "posted_multiple": 432.9, "price": 0.0030, "gross_multiple": 333.33,
  "stake_usd": 5.0, "payout_usd": 1666.67,
  "rung": 250, "rung_valid": true, "over_ratio": 1.333,
  "curve_b": [0.151, 0.279, 0.412], "curve_src": "walk_forward<2026-12-21", "resid": -0.094,
  "quotes": {"n": 4, "best": 0.0030, "second_gap": 0.21, "median_gap": 0.48, "took_best": true},
  "n_quotes_received": 4, "pregame_all": true, "max_leg_width": 0.03,
  "trim": {"n_surplus": 3, "surplus_tickers": ["…:yes", "…:no", "…:no"], "p_hat_after": 0.0038,
           "win_chance_gain": 1.37, "payout_after_usd": 1315.79,
           "requote_price": null, "requote_reached_rung": null},
  "surcharge_test": {"leg": null, "y_base": [], "y_with": [], "result": null},
  "protected_picks": true,
  "leg_flag_counts": {"PROT_YES_BELOW_95": 9},
  "ticket_flags": ["TRIM_AVAILABLE"],
  "legs": [{
    "ticker": "KXNBAPTSPROT-26DEC28DETCHI-…", "side": "yes", "sport": "nba", "cls": "prot_yes",
    "is_prot": true, "player": "…", "game": "26DEC28DETCHI",
    "ask": 0.97, "bid": 0.95, "mid": 0.96, "band": "97+", "kappa_mid": 0.7461, "p_hit_shadow": 0.96,
    "role": "surplus", "flags": [], "kalshi_action": "DROP_SURPLUS", "dabble_action": "USE_P_HIT_ONLY",
    "outcome": null
  }],
  "placed": false, "result": null, "revenue_usd": null, "graded_at_pt": null
}
```

Filled later and never otherwise rewritten: `requote_price`, `requote_reached_rung`, `outcome`, `placed`, `result`, `revenue_usd`, `graded_at_pt`. The numbers in the example are illustrative; 151 real rows are in `shadow_replay.jsonl`.

**Who reads what.** Line numbers are from the working tree at 08:58 AM PT on Dec 27 (`preplacement_gate.py` was 4,060 lines).

| Consumer | Reads | Where it would attach (read-only reference; nothing was edited) |
|---|---|---|
| Kalshi parlay builder and placer | `rung_valid`, `over_ratio`, `trim.surplus_tickers`, `trim.p_hat_after`, `ticket_flags`, per-leg `kalshi_action` | After the quote is validated: `research/live_snipe/preplacement_gate.py:2560` (`validate_rfq_quote`, which already takes `posted_mult` and `target_multiple`) and `:2684` (`target_from_ticket_id`, the rung parser). The best-quote rule of finding 4 is already live: `research/live_snipe/quote_accept.py:56` takes `min(qs, key=yes_of)` |
| Dabble 16-leg builder | Per-leg `p_hit_shadow`, `band`, `flags`; `dabble16_check` | `research/dabble_tracking/build_dabble16_v2.py:79` (`N_LEGS = 16`) and `:601` (`constraint_violations`: leg count, duplicate player, same team and stat). The builder's own check stays the authority. No combo-pricing field applies to Dabble: `dabble_action` is always `USE_P_HIT_ONLY` |
| Pre-bet audit | `leg_flag_counts`, `ticket_flags`, `protected_picks`, `quotes.n` | `research/preflight/prebet_audit.py:1028` (`audit_ticket`). It already blocks NCAAB on Kalshi and a YES prop without `*PROT` at `:1093–1103`, so `PROT_MISSING` and `NCAAB_KALSHI_POOL_EXCLUDED` here are replay counts, not new gates. New audit lines: `PROT_YES_BELOW_95` count, `CORE_ASK_985` count, `over_ratio`, `resid`, surplus-leg count |
| Post-mortem | `role`, `band`, `cls`, `flags`, `outcome` per leg; `trim.*`; `result` | Per settled ticket: misses by role and flag; would the kept legs all have hit; payout given up in dollars |

---

## 8. Unit tests (18, all passing)

| Test | What it pins |
|---|---|
| Goldens from CLA-206 | `markup(ln 1000) = 0.9248`; `p_hat(ln 1000) = $0.0026`; `grid(0.0091) = 0.0091`; `grid(0.0126) = 0.013` |
| No markup below 20x | `markup(ln 19.9) = 0` |
| Fit recovers known slopes | Synthetic data from (0.15, 0.28, 0.40) is recovered to three decimals |
| Walk-forward timing | A test day's slopes equal a fit on strictly earlier days; the first five days get none |
| Overshoot ticket trimmed | A quote 12% above the rung drops the 97¢ legs first and still meets the rung |
| No trim near or short | 3% over and 20% short both drop nothing |
| Rung above posted | Returns invalid |
| Long ticket not emptied | 120 legs at a 250x rung keeps more than 20 legs |
| R3 | 98¢ OK; 98.5¢ surplus block; 99¢ core warning |
| Surcharge flag | Flag, none, void base, in-play invalid, wide quote invalid |
| Same-second ratio | GB-145 base quote 0.765 against asks 0.94, 0.95, 0.90, 0.95 |
| Quote stats and sanity | Best quote, took-best, the four flags, the cheap flag |
| `*PROT` rule | Missing, present at 96¢, present at 93¢ (band flag), NO prop clean, NHL YES prop |
| Sport scope | EPL flagged; NCAAB total flagged twice |
| Classes and bands | Series to class; band edges; `kappa_mid` null on a wide quote |
| Dabble | 16 passes; 15 fails; duplicate player fails; non-core sport fails |
| Database paths | Five database-like paths refused |
| Shadow row | Shape, dollars, a 99¢ surplus leg blocked, a 93¢ `*PROT` floor flagged |

One rule the replay suggests and the module does not yet enforce: treat a logged target as a rung only if it is one of the placer's named rungs. On four Dec 25–26 fills the "target" equals the ticket's own posted multiple to four digits.

---

## 9. Promotion criteria

| Rule | Promote when | Kill when | Why this test |
|---|---|---|---|
| R1′ trim with margin | 40 re-quotes of trimmed tickets by the placer: 36 or more price at or above the rung. Run margin 0.08 first; try 0.05 only after it passes | Fewer than 28 of 40 reach the rung, or the re-quote is worse than `p_hat_after` by more than one tick on half of them | 36 of 40 passes with probability 0.95 if the true rate is 95%, 0.63 at 90%, 0.26 at 85%, 0.08 at 80%. Wins cannot be the test: about one ticket in a hundred wins |
| R1′ leg check | 300 graded surplus legs with hit − ask inside ±3 points | Outside ±5 points | Replay so far: 224 legs, −1.3 (SE 1.1) |
| R3 block on surplus legs | Stay in shadow until it fires 30 times; then promote if the blocked legs' hit rate is under 99.2% | 300 further graded legs at 98.5¢+ in permitted classes with 3 or fewer misses | 3 or fewer misses in 300 has probability 0.07 if the true rate is 97.6% and 0.78 if it is 99.2%. Placed legs so far: 72 of 72 |
| R4′ detector | 30 valid four-quote tests on pre-game same-game legs over at least 5 games and 3 sports; 10 or more flags → add a per-game charge to the price model | 2 or fewer flags: close finding 2 as an artefact of one in-play game | Unchanged from CLA-206 |
| R5′ quote sanity | 30 re-quotes triggered by `QUOTE_DEAR` or `QUOTE_THIN` improve the price by a median of 5% or more | Median improvement under one tick | Tests the action |
| Curve health | Walk-forward error at or under 0.35 on each new block of 100 tickets | Above 0.40 on a block: refit the knots | 0.306 on the 219 test fills so far |
| `PROT_YES_BELOW_95` count | Already covered by the CLA-178 / CLA-210 floor proposals; this log supplies the running table | | No separate promotion here |
| Any hit-rate use of the Findings | None proposed | | §4.4: no segment moves |

---

## 10. Verdicts by finding

| GB-145 finding | Status after this prototype |
|---|---|
| 1. Independent legs are paid at full odds | A price fact below 20x posted only. Implemented as the curve. No hit-rate content. **Reject** as a leg feature |
| 2. Same-game legs are haircut | Absent on real pre-game fills (CLA-175/177). Detector coded and tested; no data to run it. **Design only** |
| 3. A 99–100¢ leg can cost payout | Gate coded. Never fired on a surplus leg in 151 fills. 72 of 72 on placed permitted legs. **Shadow**, as a price rule |
| 4. Makers differ; take the best quote | Already live at `quote_accept.py:56`. Module adds the dispersion log. **No change** |
| 5. Tick rounding | `grid()` coded and used by the trim. **Shadow** |
| 6. Caveats (one base, one evening) | Still true. No RFQ round after Dec 26 |
| Trim to rung (from CLA-206) | Reproduced. New nested-pair check says the price after a 3–5 leg trim above 300x may be 18–25% dearer than predicted (2 pairs). **Shadow with an 8% margin** |

---

## 11. Not verified

- That a re-quote of a trimmed ticket lands at `p_hat_after`. The nested pairs are the only evidence: 4 pairs within 5%, 2 pairs 18–25% off, different tickets rather than re-quotes.
- The one trimmed leg that differs from the CLA-206 replay (same count, different leg on one ticket).
- `kappa_mid` and `p_hit_shadow` on real data: the ticket-leg table carries no bids.
- The R4′ detector on any live quote.
- Whether a logged `target` is always a named rung.
- MLB series names in the prop pattern; MLB has no settled combo leg on disk.
- Which collection "Protected Picks" means in the standing rule (CLA-207 found the ledger uses it for `*PROT` legs). The schema carries a `protected_picks` field and takes no position.
- Nothing was run on the Dec 27 slate: no ticket or quote for it is on disk.

---

## 12. Standing-rule check

| Rule | Status |
|---|---|
| Six core sports only | Enforced as a flag; tested with an EPL leg |
| Protected Picks on; `*PROT` on every YES player prop | Field and flags; the trim never swaps a protected leg for its standard twin |
| Dabble slips exactly 16 legs | `dabble16_check`; tested |
| At an exposure cap, switch player rather than tighten the rung | `SHORT_OF_RUNG` instructs a different player or game; the module never proposes a rung |
| Hit probability and calibration ahead of quote EV | §4.3–4.5 report hit rate, calibration, Brier and sample sizes first; the trim is scored on win chance at a fixed rung |
| Stakes in dollars | `stake_usd`, `payout_usd`, `payout_after_usd`; §4.2 |
| No database, orders, RFQs, production edits, commits | None |

---

## 13. Files

| File | Content |
|---|---|
| `CLA-267_scripts/cla267_findings_shadow.py` | Rule engine, shadow-row builder, replay |
| `CLA-267_scripts/test_cla267_findings_shadow.py` | 18 unit tests |
| `CLA-267_scripts/parity_check.py` | Parity, margin sensitivity, nested pairs, 98.5¢ counts |
| `CLA-267_scripts/shadow_replay.jsonl` | 151 shadow rows from real fills, Dec 3 – Dec 26 |
| `CLA-267_scripts/res_replay.json`, `res_parity.json`, `replay_stdout.json` | Result tables |
| `CLA-267_scripts/README.md` | Commands and check values |
| `CLA-267_scripts/_probe.py` | Two-line interpreter check left from the start of the session; safe to delete |
| Inputs reused | `CLA-079_scripts/obs.jsonl`, `CLA-206_scripts/tl2.jsonl`, `CLA-206_scripts/replay_wf.jsonl`, `CLA-176_scripts/nested_pairs.jsonl` |

**One stray write outside this folder, to be cleaned up by the owner.** At the end of the session I appended one index line to the agent memory index (`~/.claude/projects/-workspace-master-betting/memory/MEMORY.md`, last line, titled "GB-145 Findings executed prototype") in the same step as the note file it points to. The session's write guard (`research/claude_architect/write_guard_hook.py`) refused the note file, and then refused my attempt to remove the index line. I did not work around the guard. The line points to a file that does not exist and should be deleted. Nothing in the repository outside `research/claude_architect/reports/` was written.
