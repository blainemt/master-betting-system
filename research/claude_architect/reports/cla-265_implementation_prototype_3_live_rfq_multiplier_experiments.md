# CLA-265 — Implementation prototype: live RFQ multiplier experiments (GB-145 §3)

Worker 7, 2026-12-27 (8:36–9:20 AM PT). Reference input: `research/discovery/all_sport_booster_universe.md` §3.
Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research prototype; nothing here places a bet, sends an RFQ, opens a database or edits production code.

## 1. Summary

**What was built.** A four-stage pipeline plus a design-only experiment planner, saved in `CLA-265_scripts/`:

| Stage | Input | Output | What it answers |
|---|---|---|---|
| A. RFQ replay | saved RFQ result files | `stage_a_rfq_obs.jsonl` (40 rows) | What did each maker pay relative to the product of leg asks read in the same second? Which added legs drove the best maker away? |
| B. Quote curve | saved quote/fill table | `stage_b_curve_wf.json` | Given a posted multiple, what multiple will the ticket actually be quoted? |
| C. Leg shadow | candidate legs with ask, bid, model probability | `shadow_rfq_legs_<slate>.jsonl` (787 rows today) | Per leg: calibrated hit probability, quote-quality flags, multiplier gained per unit of survival spent |
| D. Ticket shadow | a ticket = list of stage C rows + stake in dollars | `shadow_rfq_tickets_<slate>.jsonl` | Predicted payout in dollars, survival probability, expected misses, pre-bet audit verdict |
| Planner | stage C rows | `rfq_experiment_plan_<slate>.json` | The next RFQ experiment, as a spec for an order-authorised session |

All five ran today as inline `jq` programs. `python3` is refused in this worker session, so the Python port (`rfq_multiplier_shadow.py`) and its unit tests were written against the `jq` outputs and **have not been executed**. The 26 fixture assertions ran in `jq`: 26 of 26 pass, and a negative control with three altered values fails on exactly those three.

**Main results.**

| # | Finding | Evidence | Status |
|---|---|---|---|
| 1 | The quote **mid** is the calibrated leg probability. `min(model, mid)` is not. | 3,969 tight-quote legs at mid 90%+ (five sports ex-NCAAB, 19 dates): hit 93.1% against mid 92.9% (+0.3 pp, SE 0.4). Where the model sat below 90% and the mid did not, legs hit at the mid: NCAAB 93.4% against mid 92.6% and model 82.9% (n 1,295). Walk-forward Brier at ask 90c+: mid 0.0635, ask 0.0652, min 0.0656 (n 9,796). | Ready for the pre-bet audit as a read-only field |
| 2 | Wide, empty or low-efficiency quotes overstate hit rate by 4.5 pp. | 2,646 legs at ask 90c+ carrying the `L1_INEFF` label: ask 97.5%, hit 93.0% (SE 1.1). | Replicates earlier briefs; keep as an exclusion |
| 3 | Past 300x posted, an added leg no longer pays for itself. | Legs on tickets at 300–3,000x posted hit 84.9% against a break-even of 92.0% (−7.1 pp, SE 0.6, n 4,407); above 3,000x, 84.4% against 97.1% (n 1,245). None of 112 such tickets won. | Shadow flag `STOP_ADDING_LEGS` |
| 4 | The posted product over-predicts payout above 20x; a regional curve plus a same-day anchor cuts the error by 60%. | Walk-forward on 255 quotes and fills, 16 days: error 0.547 log units for the product, 0.286 for the curve, 0.219 with the anchor. | Use for dollar payout display only |
| 5 | The same-second ratio is the right experiment control; a base re-quote is not. | Reference maker's base ratio moved from +0.2% to −5.1% and back within twelve minutes. Round 1 → round 2 hold-out error: 0.0006 with the same-second ratio, 0.0205 with the last-base difference. | Built into the planner |
| 6 | The same-game surcharge is an in-play effect. | Four in-play fills from late Dec 26, not in any fit: product error of 0.046–0.078 log units per extra same-game leg (mean 0.065), matching the RFQ experiment's 0.059. Pre-game stacked fills show none (CLA-177). | Shadow; n = 4 tickets, one evening |
| 7 | A 99c leg is a poor trade. | Reference maker absent on 4 of 7 variants with an added ask of 99c+. Tight 99c legs hit 98.3% (n 473); wide ones 95.0% (n 978). | `REQUOTE_CHECK` action |

**Verdict.** The leg-probability and quote-quality fields (rows 1 and 2) are ready to be read by the pre-bet audit in warn-only mode. Everything that prices a ticket (rows 3, 4, 6) stays shadow until the experiment in section 9 has run on two or more pre-game slates. No rule here tightens a rung or drops `*PROT`.

## 2. Data, method and limits

| Source | Rows used | Use |
|---|---|---|
| `research/discovery/gb145_rfq_experiments/rfq_round{1,2}_results.json` | 40 RFQs, 206 quotes, 15 makers, Dec 26 5:06–5:19 PM PT | Stage A |
| `CLA-079_scripts/obs.jsonl` | 409 core-sport quotes and fills with every leg ask known, 21 days, Oct 21 – Dec 26 | Stage B |
| `CLA-175_scripts/tl.jsonl` | 18,202 graded ticket-leg rows, 561 real tickets, Sep 23 – Dec 26 | Ticket-leg and survival backtests, forward check |
| `CLA-182_scripts/panel.jsonl` + `CLA-174_scripts/panel_dec26.jsonl` | 32,365 unique tracked legs with bid, ask, model probability and result, 22 dates, Dec 3–26 | Leg reliability |
| `research/forward_tracker/log.jsonl`, slot 8:00 AM PT Dec 27 | 787 legs (NBA 720, NHL 67), logged 8:13 AM, first start 12:00 PM | Today's shadow file |

- **Leakage control.** Stage B fits each test day on strictly earlier days. Ticket-leg tests use the curve fitted before the ticket's placement date and class offsets from earlier leg dates only. Stage A's base control and reference maker use earlier RFQs only. Leg reliability uses the last pre-start quote; the Dec 26 panel is filtered to quotes logged before the start. Today's file has zero rows with `as_of` at or after the start.
- **Standard errors** are clustered by date throughout.
- **What did not run.** Python. The port is a transcription checked by reading, with goldens taken from the `jq` runs.
- **What is thin.** The RFQ file is one evening, one base ticket and one same-game game. Three of its four base games started mid-session. Today's leg pool holds player props only: no `*PROT` quotes, no game-level legs, no NFL, NCAAB, NCAAF or MLB rows. The stage C logic for those is exercised by fixtures, not by live data.

## 3. Feature definitions

### 3.1 Stage A — RFQ replay (`cla265.rfq_obs.v1`)

For each RFQ, in time order:

- `yes_price(maker) = 1 − no_bid`. Placeholder quotes at 0.995 or above are dropped.
- `posted_product = Π side asks`, each leg's ask read in the same second as the RFQ.
- `ln_rho(maker) = ln(yes_price / posted_product)`. Zero means the maker charged exactly the product; positive means the buyer pays more.
- `ref_maker_asof` = the maker that was best on the most earlier base RFQs.
- `ln_rho_ref`, `ref_present`: the reference maker's ratio on this RFQ, and whether it quoted at all.
- `d_ref = ln_rho_ref − (reference maker's ln_rho on the last earlier base)`. Kept for comparison; see 4.1 for why it is not the primary control.
- `control_drift` = absolute change in the reference maker's base ratio between the last two bases; `control_stable` = drift ≤ 0.005.
- `mult_vs_last_base` = best multiple on this RFQ ÷ best multiple on the last base. Below 1 means adding legs lowered the payout.
- `same_game` = an added leg's game is one of the base games. `in_scope` = every added leg is in the six core sports.
- `max_add_ask`; near-certain = 0.99 or higher.

### 3.2 Stage B — quote curve

`u = −ln(posted_product)`, `q = −ln(quote price)`. Regions by posted multiple: r1 below 20x, r2 20–300x, r3 300–3,000x, r4 above. Per region `q = a + b·u` by least squares on earlier days (8 rows minimum, else `q = u`).

Frozen through Dec 26, used by stages C and D:

| Region | a | b (credit slope) | Rows |
|---|---|---|---|
| r1 | −0.002 (price = product × 1.002) | 1.000 | 68 |
| r2 | −0.0029 | 0.938 | 115 |
| r3 | 2.0262 | 0.571 | 190 |
| r4 | 5.1130 | 0.180 | 36 |

In r1 the product rule beat the fitted line out of sample (0.044 against 0.056), so r1 uses the rule. The fitted r1 line was a = −0.0077, b = 0.993.

Same-day anchor: `anchor = Σ(q − q_pred) / (n + 1)` over earlier fills that day in the same region; add it to `q_pred`.

### 3.3 Stage C — leg shadow (`cla265.rfq_leg.v1`)

| Field | Definition |
|---|---|
| `mid`, `width` | `(ask + bid) / 2`; `ask − bid` |
| `p_hit` | `mid`. No bid: `ask − 0.01`. `*PROT` YES: `min(mid, standard twin's mid)` when `twin_mid` is supplied, else `min(mid, ask − 0.04)` |
| `p_hit_src` | `mid`, `mid_wide`, `ask_less_1pp`, with `+prot_twin_mid` or `+prot_class_haircut` appended |
| `p_gate` | `min(cal_p, p_hit)`. The existing builder gate value; not a probability |
| `kappa_mid` | `ln(ask) / ln(mid)`: share of the leg's survival cost that comes back as posted multiple |
| `leg_u`, `surv_cost` | `−ln(ask)`, `−ln(p_hit)` |
| `breakeven_p[r]` | `ask ^ b_r`: hit probability at which adding the leg leaves expected payout unchanged in region r |
| `eff[r]` | `b_r · leg_u / surv_cost`: log-multiple gained per unit of log-survival spent |
| `unit` | Player code for player legs; series + event for game legs. One leg per unit |
| `ladder` | Ticker without its last segment |

Flags and thresholds:

| Flag | Rule | Source of threshold |
|---|---|---|
| `IN_PLAY` | `as_of ≥ start` | 4.3 |
| `EMPTY_BOOK` | bid missing or below 30c | CLA-213 |
| `WIDE_QUOTE` | width above 5c | CLA-125 |
| `LOW_KAPPA` | `kappa_mid` below 0.60 | CLA-176, CLA-207 |
| `NEAR_CERTAIN_ASK` | ask 99c or higher | 4.1 |
| `YES_PROP_NEEDS_PROT` | YES player prop on a standard series | standing rule |
| `PROT_NO_TWIN_MID` | `*PROT` YES with no twin mid supplied | CLA-171, CLA-207 |
| `NCAAB_KALSHI_EXCLUDED` | NCAAB leg | owner rule in GB-145 §1 |
| `OUT_OF_SCOPE_SPORT` | not one of the six sports | brief |
| `MODEL_BELOW_MID` | `cal_p < mid − 0.03` | information only; no hit-rate signal (4.4) |
| `P_BELOW_90` | `p_hit < 0.90` | builder floor |

`label` = `L1_INEFF` when `EMPTY_BOOK`, `WIDE_QUOTE` or `LOW_KAPPA` is set, else `L2_OK`.

`kalshi_action`, first match wins: `EXCLUDE` (out of scope, in play, empty book, wide quote, NCAAB) → `SWAP_TO_PROT` (YES prop on a standard series: use the `*PROT` twin; if the twin is at its exposure cap, switch player, do not tighten the rung) → `REQUOTE_CHECK` (ask 99c+) → `OK`.

`dabble_action`: `EXCLUDE` when out of scope or in play, else `USE_P_HIT_ONLY`. The multiplier fields do not apply to Dabble; the 16-leg builder reads `p_hit`, `unit` and the flags.

### 3.4 Stage D — ticket shadow (`cla265.rfq_ticket.v1`)

```
A        = Π ask                      u = −ln A        region = reg(1 / A)
q        = a_r + b_r · u (+ anchor)   P = min(exp(−q), 0.999)
cost     = ceil(P · (1 + 0.07 · (1 − P)) · 10000) / 10000        # all-in dollars per contract
contracts = floor(stake_usd / cost · 100) / 100                    # payout_usd = contracts
p_survive = Π p_hit                   exp_misses = Σ (1 − p_hit)
```

Ticket flags: `SAME_UNIT_PAIR`, `HAS_EXCLUDED_LEG`, `NEEDS_PROT_SWAP` → verdict `FAIL`. `HAS_NEAR_CERTAIN_LEG`, `HAS_L1_LEG`, `STOP_ADDING_LEGS` (region r3 or r4) → `REVIEW`. Otherwise `PASS`. Per leg the row carries `breakeven_p` and `eff` at the ticket's region and `shortfall_pp = (breakeven_p − p_hit) × 100`.

The executed `jq` stage D has no anchor term (anchor = 0). The Python port takes it as an optional argument.

## 4. Results

### 4.1 Stage A: the 40 saved RFQs

Counts match CLA-076: 40 RFQs, 6 bases, 34 variants, 206 quotes, 15 makers. 169 quotes are real; 37 are placeholders at 99.5c or above and are dropped. 30 variants are in scope (4 carry an EPL leg).

Reference maker `3bfc7aa4` was best on all six bases. Its base ratio `ln_rho`:

| Time (PT) | 5:06:10 | 5:12:34 | 5:13:19 | 5:15:34 | 5:18:35 | 5:19:34 |
|---|---|---|---|---|---|---|
| `ln_rho` | +0.0019 | −0.0515 | −0.0513 | −0.0194 | +0.0014 | +0.0020 |

Three of the four base games started at about 5:11 PM. For the next few minutes the maker priced the same four legs 5% below the product of displayed asks.

| Variant class | Round | n | Reference maker quoted | Median same-second `ln_rho_ref` | Median `d_ref` (vs last base) | Best multiple below last base |
|---|---|---|---|---|---|---|
| Independent | 1 | 13 | 11 | +0.0022 | +0.0003 | 1 |
| Independent | 2 | 9 | 9 | +0.0020 | +0.0208 | 3 |
| Same game | 1 | 6 | 3 | +0.0639 | +0.0620 | 1 |
| Same game | 2 | 6 | 5 | +0.0547 | +0.1060 | 4 |

- The same-second ratio is stable across rounds for independent legs (0.0022, 0.0020). The last-base difference is not (0.0003, 0.0208), because the base it is compared with was one of the −5% quotes.
- Hold-out, fit on round 1 and test on round 2, median absolute error: same-second ratio 0.0006 (independent) and 0.0092 (same game); last-base difference 0.0205 and 0.0440.
- Same-game additions carried a premium of 0.059 (median, n = 8 with the reference maker present): the buyer paid about 6% more than the product.
- Near-certain additions (ask 99c+, n = 7): the reference maker was absent on 4. On one of the 3 it did quote, it charged +6.4%. The best multiple fell below the last base on 3 of 7, against 6 of 27 for other variants.
- 9 of 34 variants returned a lower best multiple than the base they extended.
- Graded afterwards (outcome map from CLA-175): 12 of the 16 in-scope added legs hit, against 15.2 expected at their asks.

**Consequence for the prototype.** `ln_rho_ref` is the primary experiment metric. `d_ref` is reported only when `control_stable` is true and is never used alone.

### 4.2 Stage B: quote curve, walk-forward

409 rows (246 fills, 127 quotes, 36 experiment rows), 21 days. Test days are day 6 onward: 255 rows on 16 days from Dec 2. Error is mean `|q − q_pred|` in log units (0.10 ≈ 10% of the multiple).

| Posted region | n | Product rule | Regional curve | Product + dollar floor | Curve + same-day anchor | Floor + anchor |
|---|---|---|---|---|---|---|
| Below 20x | 56 | 0.044 | 0.056 | 0.044 | 0.055 | 0.046 |
| 20–300x | 94 | 0.338 | 0.262 | 0.252 | 0.182 | 0.187 |
| 300–3,000x | 85 | 0.737 | 0.455 | 0.430 | 0.353 | 0.356 |
| Above 3,000x | 20 | 2.137 | 0.324 | 0.418 | 0.282 | 0.286 |
| **All** | **255** | **0.547** | **0.286** | **0.279** | **0.219** | **0.220** |
| 20x and above | 199 | 0.689 | 0.351 | 0.345 | 0.265 | 0.269 |

- Mean signed error: product −0.531 (the product over-states the multiple), curve +0.044, floor +0.027.
- The product-rule and curve columns reproduce CLA-176 exactly (0.547, 0.286). The dollar floor (`price = product + median earlier (price − product)` at posted 100x+, currently $0.00144 per contract) and the anchor are this brief's additions to the same test.
- Curve and floor are equivalent overall; the curve is better above 3,000x and gives a slope, so stage D uses the curve. The anchor is worth 0.04–0.10 log units in each region above 20x (0.08, 0.10, 0.04) and nothing below 20x.

### 4.3 Forward check on Dec 26 fills, and the in-play surcharge

The quote table was built at 6:52 PM PT on Dec 26. Four tickets were placed after that (8:08–8:15 PM), so no fit has seen them. All four were in play and heavily stacked: 15–25 legs from 4 games.

| Ticket tag | Legs | Games | Most legs in one game | Posted | Actual all-in multiple | Curve error (log) | Product error (log) | Product error per extra same-game leg |
|---|---|---|---|---|---|---|---|---|
| `D26LATE_PROT_1000X` | 25 | 4 | 17 | 302.9x | 55.0x | +1.214 | +1.639 | 0.078 |
| `D26LATE_PROT_500X` | 21 | 4 | 12 | 54.1x | 18.4x | +0.765 | +1.015 | 0.060 |
| `D26LATE_PROT_250X` | 15 | 4 | 8 | 17.4x | 9.9x | +0.503 | +0.505 | 0.046 |
| `D26LATE_PROT_100X` | 16 | 4 | 8 | 25.1x | 9.5x | +0.707 | +0.910 | 0.076 |

- The curve fails on all four, by 0.50–1.21 log units. A ticket posted at 303x filled at 55x.
- Dividing the product error by the number of extra same-game legs gives 0.046–0.078 per leg, mean 0.065. The RFQ experiment, also in play, measured 0.059. Pre-game stacked fills priced at the product (CLA-177: 24 tickets, mean −0.2%, SE 2.1%).
- My reading: the same-game surcharge in GB-145 finding 2 is what makers charge once the game is live. Four tickets and eight RFQ variants from one evening is not enough to price it, so stage C excludes in-play legs and stage D makes no in-play prediction.
- The 12 pre-evening Dec 26 fills (in the fit sample) all filled at a higher multiple than the frozen curve says, by 0.26 on average (0.19 in r2, 0.31 in r3, 0.40 in r4). The curve's level drifts by day; that is what the anchor corrects.

### 4.4 Leg probability: hit rate, calibration, Brier

32,365 unique tracked legs with bid, ask and model probability, 22 dates. "Tight" = not `L1_INEFF`. "Five sports" = the panel's NBA and NHL legs (it holds no NFL, NCAAF or MLB).

**Which number is the probability?**

| Segment | n | Dates | Ask | Mid | Model | Hit | Brier ask | Brier mid | Brier min(model, mid) |
|---|---|---|---|---|---|---|---|---|---|
| All legs | 32,365 | 22 | 84.3% | 82.8% | — | 83.3% | 0.1282 | 0.1270 | 0.1282 |
| Ask 90c+ | 12,579 | 22 | 94.4% | 92.5% | — | 92.9% | 0.0663 | 0.0642 | 0.0663 |
| Tight, ask below 99c, mid 90%+, NBA + NHL | 3,969 | 19 | 93.7% | 92.9% | 93.3% | 93.1% | 0.0640 | 0.0639 | 0.0639 |
| Same, NCAAB | 4,181 | 20 | 94.5% | 93.4% | 91.1% | 93.5% | 0.0599 | 0.0598 | 0.0641 |

- Across all legs `min(model, mid)` averages 81.6% against a hit rate of 83.3%: 1.7 pp too low (SE 0.2). The mid is 0.5 pp low. The ask is 0.9 pp high.
- Hit minus mid on the selected NBA and NHL legs: +0.3 pp (SE 0.4). NCAAB: +0.2 (0.4).

**Does a model reading below the mid mean anything?** Selected legs (tight, mid 90%+), split by whether the model is also at 90%+:

| Group | n | Mid | Model | Hit | Hit − mid (SE) |
|---|---|---|---|---|---|
| NBA + NHL, model 90%+ | 3,907 | 92.9% | 93.4% | 93.2% | +0.3 (0.4) |
| NBA + NHL, model below 90% | 62 | 90.4% | 89.6% | 90.3% | −0.0 (3.4) |
| NCAAB, model 90%+ | 2,886 | 93.8% | 94.7% | 93.6% | −0.1 (0.6) |
| NCAAB, model below 90% | 1,295 | 92.6% | 82.9% | 93.4% | +0.8 (0.5) |

Legs the model marks down hit at their mid. In NBA and NHL the two rarely disagree at this level (62 of 3,969), so the `min` gate is nearly inert there. In NCAAB it would remove 31% of otherwise eligible legs that hit 93.4%. This does not overturn CLA-184, which tested the `min` as a selection gate. It says the `min` must not be used as the probability in survival arithmetic, which is why `p_hit` and `p_gate` are separate fields.

**Reliability of `p_hit` = mid, tight quotes, NBA + NHL:**

| Mid band | n | Mean mid | Hit | Hit − mid (SE) |
|---|---|---|---|---|
| 80–85% | 2,970 | 82.5% | 82.1% | −0.4 (0.7) |
| 85–90% | 3,622 | 87.4% | 88.4% | +0.9 (0.6) |
| 90–93% | 2,364 | 91.5% | 92.1% | +0.6 (0.6) |
| 93–96% | 1,195 | 94.3% | 94.0% | −0.4 (0.7) |
| 96%+ | 416 | 96.5% | 96.4% | −0.1 (1.0) |

No band is off by more than one standard error and a half. NCAAB bands run −0.8 to +1.1.

**Chronological walk-forward.** Test dates Dec 8 onward (17 dates, 25,233 legs). The fourth forecast adds an offset to the mid learned on earlier dates, `Σ(hit − mid) / (n + 200)` by sport group and label.

| Segment | n | Hit | Brier ask | Brier mid | Brier min | Brier mid + learned offset |
|---|---|---|---|---|---|---|
| All | 25,233 | 83.3% | 0.1282 | 0.1271 | 0.1282 | 0.1273 |
| Ask 90c+ | 9,796 | 93.0% | 0.0652 | 0.0635 | 0.0656 | 0.0635 |
| Selected NBA + NHL | 3,240 | 93.2% | 0.0630 | 0.0630 | 0.0630 | 0.0630 |
| `L1_INEFF`, ask 90c+ | 2,072 | 93.0% | 0.0667 | 0.0590 | 0.0611 | 0.0591 |

A learned offset adds nothing to the mid. `p_hit` needs no recalibration layer.

**Stability by period**, selected NBA + NHL legs:

| Period | n | Dates | Mid | Hit | Hit − mid (SE) | Hit, all ask-90c+ legs (n) |
|---|---|---|---|---|---|---|
| Dec 3–14 | 1,804 | 11 | 92.8% | 92.1% | −0.8 (0.6) | 90.4% (2,412) |
| Dec 15–25 | 1,855 | 7 | 92.9% | 94.0% | +1.1 (0.6) | 92.6% (2,577) |
| Dec 26 | 310 | 1 | 92.9% | 94.2% | +1.3 | 94.0% (418) |

Selecting on the label and mid 90%+ raised hit rate over "ask 90c+" by 1.7, 1.4 and 0.2 pp in the three periods.

**Quote-quality flags** (thresholds inherited from earlier briefs; this is a replication on the port, not a fresh discovery):

| Group | n | Ask | Mid | Hit | Hit − ask (SE) |
|---|---|---|---|---|---|
| Ask 90c+, `L1_INEFF` | 2,646 | 97.5% | 92.2% | 93.0% | −4.5 (1.1) |
| Ask 90c+, `L2_OK` | 9,933 | 93.6% | 92.6% | 92.8% | −0.8 (0.2) |
| Ask 99c, width ≤ 2c | 473 | 99.0% | 98.2% | 98.3% | −0.7 (0.5) |
| Ask 99c, width above 2c | 978 | 99.0% | 93.9% | 95.0% | −4.0 (1.2) |
| Ask 97–98c, tight | 1,404 | 97.4% | 96.5% | 97.4% | −0.1 (0.3) |

A tight 99c leg adds 1.0% of multiple and misses 1.7% of the time. A wide one misses 5.0%.

### 4.5 Real ticket-legs: does an added leg pay for itself?

247 fully priced real tickets placed Dec 2–26 (16 days), 9,844 ticket-leg rows at asks 50c–99c. Region = the ticket's posted multiple. Break-even `ask ^ b` uses the slope fitted on days before placement.

| Ticket posted | Leg rows | Mean ask | Break-even | Hit | Hit − ask (SE) | Hit − break-even (SE) |
|---|---|---|---|---|---|---|
| Below 20x | 517 | 89.9% | 90.1% | 88.2% | −1.6 (0.8) | −1.9 (0.8) |
| 20–300x | 3,675 | 87.7% | 88.5% | 85.9% | −1.8 (0.6) | −2.6 (0.5) |
| 300–3,000x | 4,407 | 87.1% | 92.0% | 84.9% | −2.2 (0.7) | −7.1 (0.6) |
| Above 3,000x | 1,245 | 87.7% | 97.1% | 84.4% | −3.2 (0.6) | −12.6 (1.4) |

Legs at ask 90c+ only: −2.2 (3.0), −2.0 (1.0), −4.7 (0.6), −9.5 (0.5) against break-even, on 291, 1,717, 1,979 and 598 rows.

- Below 300x a placed leg is short of break-even by about 2 pp, which is its own shortfall against the ask.
- Above 300x the shortfall is 7–13 pp, and almost all of it is the curve: the quote stops crediting the leg, while the leg still fails 15% of the time.
- Rows repeat legs across tickets. On the 5,105 unique legs (19 dates): ask 86.9%, hit 85.8%, Brier 0.1160 at the ask, 0.1158 with walk-forward class offsets, 0.1159 at ask − 1 pp.

By class, unique legs:

| Class | n | Ask | Hit | Hit − ask | Brier ask | Brier with offset |
|---|---|---|---|---|---|---|
| NO ceilings | 2,488 | 87.8% | 88.3% | +0.6 | 0.0985 | 0.0985 |
| Protected YES floors | 776 | 88.5% | 83.1% | −5.4 | 0.1371 | 0.1353 |
| Tail totals and spreads | 978 | 85.4% | 83.4% | −2.0 | 0.1308 | 0.1309 |
| Standard YES props | 791 | 84.8% | 83.4% | −1.4 | 0.1306 | 0.1308 |
| Moneylines | 72 | 81.2% | 83.3% | +2.1 | 0.1335 | 0.1337 |

Protected floors under-hit their own ask by 5.4 pp, in line with CLA-175 and CLA-207. That is the basis for the 4 pp class haircut stage C applies when no twin mid is supplied. It is a probability correction for the audit, not an instruction to drop `*PROT`.

### 4.6 Ticket survival calibration

Same 247 tickets. Expected wins = sum over tickets of `Π p`.

| Posted | Tickets | Mean legs | Wins | Expected wins at asks | Expected with class offsets | Misses per ticket | Expected misses at asks | With offsets |
|---|---|---|---|---|---|---|---|---|
| Below 20x | 27 | 19.1 | 1 | 4.58 | 4.21 | 2.26 | 1.94 | 2.04 |
| 20–300x | 108 | 34.0 | 0 | 1.39 | 1.26 | 4.80 | 4.19 | 4.36 |
| 300–3,000x | 93 | 47.4 | 0 | 0.13 | 0.11 | 7.17 | 6.12 | 6.54 |
| Above 3,000x | 19 | 65.7 | 0 | 0.004 | 0.003 | 10.21 | 8.08 | 8.79 |
| **All** | **247** | | **1** | **6.09** | **5.58** | **5.83** | | **5.27** |

- One win against 5.6 expected. Realised misses run 11% above the offset-adjusted expectation (5.83 against 5.27).
- The ask is too generous as a leg probability on placed tickets, and class offsets close only part of the gap. This table could not be re-run with `p_hit = mid` because the ticket ledger stores asks, not bids. Storing the bid at placement is promotion prerequisite P0 (section 8).
- Ticket Brier is uninformative above 20x (wins are too rare); below 20x it is 0.060 with offsets against 0.065 at asks on 27 tickets.

### 4.7 Leg budget by target multiple

From the frozen curve: the posted multiple needed to be quoted the target, the legs that takes at a given ask, and the survival at `p_hit = ask − 1 pp`. "Full-credit" columns show what the posted product alone would promise.

| Target quote | Posted needed | Legs at 92c / 95c / 97c | Survival at 92c / 95c / 97c | Full-credit legs | Survival ÷ full-credit survival |
|---|---|---|---|---|---|
| 10x | 10x | 28 / 45 / 76 | 7.13% / 6.18% / 4.49% | 28 / 45 / 76 | 1.00 |
| 19x | 19x | 36 / 58 / 97 | 3.35% / 2.76% / 1.91% | 36 / 58 / 97 | 1.00 |
| 50x | 65x | 51 / 82 / 138 | 0.82% / 0.63% / 0.36% | 47 / 77 / 129 | 0.69–0.73 |
| 100x | 136x | 59 / 96 / 162 | 0.38% / 0.26% / 0.13% | 56 / 90 / 152 | 0.67–0.75 |
| 250x | 455x | 74 / 120 / 201 | 0.093% / 0.060% / 0.027% | 67 / 108 / 182 | 0.46–0.52 |
| 500x | 1,533x | 88 / 144 / 241 | 0.025% / 0.014% / 0.005% | 75 / 122 / 205 | 0.23–0.29 |
| 1,000x | 21,394x | 120 / 195 / 328 | 0.001% / 0.001% / 0.000% | 83 / 135 / 227 | 0.02–0.03 |

- From 100x up, a 92c build cashes about three times as often as a 97c build (0.38% against 0.13% at 100x); at 10x the ratio is 1.6. Lower-ask tight legs reach the rung with fewer legs.
- A 1,000x quote needs about 21,000x posted. The r4 slope rests on 36 rows, so read that row as "roughly 20 times the posted product", not as a precise number.
- The curve is discontinuous at 20x (CLA-176 trap). The table uses 19x rather than 20x for that reason.

## 5. Unit tests

Fixtures are in `CLA-265_scripts/tests/`. `fixture_legs.jsonl` holds 13 synthetic legs, one per branch; `fixture_tickets.jsonl` holds three tickets.

| Leg fixture | Expected |
|---|---|
| `*PROT` YES, ask 94 / bid 92, twin mid 0.90 | `p_hit` 0.90, source `mid+prot_twin_mid`, no flags |
| `*PROT` YES, ask 95 / bid 93, no twin | `p_hit` 0.91 (= 0.95 − 0.04), flag `PROT_NO_TWIN_MID` |
| NHL total NO, 93 / 91 | `p_hit` 0.92, `kappa_mid` 0.8703, `eff.r3` 0.497, unit `KXNHLTOTAL-27JAN05EEEFFF` |
| NBA points NO, 92 / 90, model 0.87 | `p_hit` 0.91, `p_gate` 0.87, flag `MODEL_BELOW_MID`, action `OK` |
| NBA assists YES on a standard series | `SWAP_TO_PROT` |
| NFL spread NO, 99 / 97 | `NEAR_CERTAIN_ASK` + `LOW_KAPPA`, `L1_INEFF`, `REQUOTE_CHECK` |
| NHL goal NO, 97 / 20 | `EMPTY_BOOK`, `WIDE_QUOTE`, `LOW_KAPPA`, `P_BELOW_90`; `EXCLUDE` |
| NCAAB total NO | Kalshi `EXCLUDE`, Dabble `USE_P_HIT_ONLY` |
| EPL total NO | `OUT_OF_SCOPE_SPORT`; both `EXCLUDE` |
| NBA total NO logged after the start | `IN_PLAY`; both `EXCLUDE` |
| MLB total NO, 92 / 86 | `WIDE_QUOTE`, `L1_INEFF` |
| NCAAF total NO, 96 / 95 | sport `ncaaf`, `breakeven_p.r3` 0.9770 |

| Ticket fixture | Expected |
|---|---|
| `FX_SHORT`: 4 legs, 4 games, $5 | product 0.797270, r1, cost $0.8102 per contract, 6.17 contracts, payout $6.17, all-in 1.23x, survival 0.719573, expected misses 0.315, `PASS` |
| `FX_LONG`: 90 legs at 93c, $5 | posted 686.33x, r3, price 0.003165, cost $0.0034, 1,470.58 contracts, all-in 294.12x, survival 0.000551, expected misses 7.2, leg break-even 0.9594, shortfall 3.9 pp, `STOP_ADDING_LEGS`, `REVIEW` |
| `FX_BAD`: two rungs of one player, a standard YES prop, a 99c leg, an empty-book leg | all five ticket flags, `same_units` = the player, survival 0.453099, `FAIL` |

Result: `tests/assertions_result.json` = `{"n":26,"pass":26,"fail":[]}`. Every expected value above was checked by hand arithmetic before the run. With three values altered in the input (a leg's `p_hit`, a ticket's cost, a verdict) checks c1, d4 and d7 fail and the others pass.

`test_rfq_multiplier_shadow.py` asserts the same values and compares the Python functions with `tests/out_stage_c.jsonl` and `tests/out_stage_d.jsonl` row by row. Not executed.

## 6. Shadow-output schema

All files are JSON Lines under `research/claude_architect/reports/CLA-265_scripts/`. Every row has `schema`, `feed` (`GB145-3`), `scope`, `shadow_only: true` and `as_of`.

### 6.1 Leg rows — `cla265.rfq_leg.v1`, 36 keys

| Key | Type | Notes |
|---|---|---|
| `schema`, `feed`, `scope`, `shadow_only`, `as_of`, `slate` | string / bool | `scope` = `leg` |
| `sport`, `game_id`, `teams`, `tip` | string | `sport` normalised to `nba, nfl, nhl, ncaab, ncaaf, mlb` |
| `ticker`, `side`, `leg` | string | `leg` = `ticker:side`, the join key used by the tracker and the builders |
| `unit`, `ladder` | string | one leg per `unit` on any ticket |
| `player`, `market`, `thr`, `is_prot` | string / number / bool | |
| `ask`, `bid`, `mid`, `width` | number | dollars per contract |
| `cal_p` | number or null | production calibrated probability, passed through |
| `p_hit`, `p_hit_src` | number, string | the probability to use in survival and expected-miss arithmetic |
| `p_gate` | number | `min(cal_p, p_hit)`; for the existing gate only |
| `kappa_mid`, `leg_u`, `surv_cost` | number | |
| `breakeven_p`, `eff` | object `{r1, r2, r3, r4}` | |
| `flags` | array of strings | section 3.3 |
| `label` | `L1_INEFF` or `L2_OK` | |
| `kalshi_action` | `OK`, `SWAP_TO_PROT`, `REQUOTE_CHECK`, `EXCLUDE` | |
| `dabble_action` | `USE_P_HIT_ONLY`, `EXCLUDE` | |

### 6.2 Ticket rows — `cla265.rfq_ticket.v1`, 29 keys

`ticket_id`, `n_legs`, `n_units`, `n_games`, `posted_product`, `posted_mult`, `region`, `credit_slope`, `pred_price`, `pred_mult`, `cost_per_contract`, `stake_usd`, `contracts`, `payout_usd`, `allin_mult`, `p_survive`, `exp_misses`, `exp_return_per_usd`, `same_units`, `flags`, `audit_verdict`, `weakest_leg {leg, p_hit}`, `least_efficient_leg {leg, eff}`, `legs [{leg, ask, p_hit, breakeven_p, shortfall_pp, eff, kalshi_action}]`, plus the five header keys.

### 6.3 RFQ observation rows — `cla265.rfq_obs.v1`

`name`, `t`, `hms`, `round`, `is_base`, `n_legs`, `posted_product`, `posted_mult`, `n_quotes`, `n_real_quotes`, `best_price`, `best_maker`, `best_mult`, `ln_rho_best`, `ref_maker_asof`, `ref_present`, `ln_rho_ref`, `control_gap_s`, `control_drift`, `control_stable`, `d_best`, `d_ref`, `credit_ref`, `credit_best`, `mult_vs_last_base`, `makers [{m, p, ln_rho, d_own}]`, `added [{tk, ser, game, side, ask, bid, sport, w, same_game, graded_y}]`, `add_u`, `same_game`, `in_scope`, `max_add_ask`.

### 6.4 How each consumer reads it

| Consumer | Join key | Reads | Does |
|---|---|---|---|
| Kalshi parlay builder | `leg` | `kalshi_action`, `p_hit`, `unit`, `eff[region]`, `label` | Skip `EXCLUDE`. Replace `SWAP_TO_PROT` legs with the `*PROT` twin (or another player if the twin is capped). Keep one leg per `unit`. Among eligible legs rank by `p_hit`; `eff` only breaks ties. Call stage D on the draft and stop extending when `STOP_ADDING_LEGS` appears |
| Dabble 16-leg builder | `leg` or `unit` + `market` + `thr` | `dabble_action`, `p_hit`, `unit`, `flags` | Use `p_hit` as the hit probability of the matching Dabble line; expected misses on the slip = `Σ(1 − p_hit)` over exactly 16 legs. Ignore every multiplier field |
| Pre-bet audit | `ticket_id`, `leg` | ticket row | Show `payout_usd`, `p_survive`, `exp_misses`, `weakest_leg`; warn on `REVIEW`, block-list reasons on `FAIL` (warn-only while shadow) |
| Post-mortem | `leg`, ticket tag | leg row at placement + result | Tag each miss with its `label`, flags and `shortfall_pp`; compare `payout_usd` with the fill to update the same-day anchor |

## 7. Today's shadow output (Dec 27, logged 8:13 AM PT)

`shadow_rfq_legs_2026-12-27.jsonl`: 787 rows, 36 keys, zero rows logged at or after the start.

| | Count |
|---|---|
| NBA legs / games | 720 / 12 |
| NHL legs / games | 67 / 7 |
| `kalshi_action` `OK` / `SWAP_TO_PROT` / `REQUOTE_CHECK` / `EXCLUDE` | 525 / 262 / 0 / 0 |
| `L1_INEFF` | 6 (all `LOW_KAPPA`) |
| `P_BELOW_90` | 617 |
| `OK` with `p_hit` 90%+ | 115 legs, 90 players, 18 games |
| …of which `p_gate` below 90% | 2 |
| YES props at `p_hit` 90%+ that need their `*PROT` twin | 55 |

The 115 eligible legs average ask 93.5c, `p_hit` 92.4%, `kappa_mid` 0.844, and `eff` 0.48 at 300–3,000x.

A clean build (one leg per player, at most three per game, `p_hit` 90%+) has 48 legs and tops out at **16.2x posted**. With this pool no rung above 16x can be reached without game-level legs, `*PROT` floors or more than three legs a game.

`shadow_rfq_tickets_2026-12-27.jsonl` holds three illustrative builds from that pool (highest `p_hit` first, NO legs only because the pool has no `*PROT` quotes). They are pipeline examples, not recommendations.

| Example | Legs | Games | Posted | Stake | Predicted payout | All-in multiple | Survival | Expected misses | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| `EX_2026-12-27_08` | 8 | 6 | 1.30x | $5.00 | $6.39 | 1.28x | 69.9% | 0.35 | `PASS` |
| `EX_2026-12-27_20` | 20 | 10 | 2.39x | $5.00 | $11.44 | 2.29x | 34.5% | 1.04 | `PASS` |
| `EX_2026-12-27_40` | 40 | 17 | 8.50x | $5.00 | $39.93 | 7.99x | 7.4% | 2.52 | `PASS` |

Expected return per dollar at `p_hit`: $0.89, $0.79, $0.59. Each leg costs its half-spread, and the fee is on top.

**Dabble 16-leg read of the same file.** Taking the 16 highest-`p_hit` legs with `dabble_action = USE_P_HIT_ONLY`, one per player and at most three per game, gives 16 legs across 9 games (12 NO, 4 YES), lowest `p_hit` 94.5%, mean 95.3%. Probability all 16 hit: **46.6%** at `p_hit` (54.8% if the asks were used instead), expected misses 0.75. This is an illustration of the arithmetic on Kalshi quotes; the Dabble builder has to match each leg to the Dabble line and stat before using its `p_hit`.

## 8. Promotion criteria

| ID | Item | Promote when | Kill when |
|---|---|---|---|
| P0 | Store bid and mid at placement for every placed leg | Prerequisite for P1 on real tickets | — |
| P1 | `p_hit` (mid) as the audit's leg probability | 14 further dates and 1,500+ tight legs at mid 90%+ with hit − mid inside ±1.5 pp, and walk-forward Brier no worse than the ask's | Hit − mid below −2.0 pp on 1,500+ legs |
| P2 | `L1_INEFF` as an audit warning | Already replicated (−4.5 pp, SE 1.1); promote to warn-only now | Flagged ask-90c+ legs hit within 1 pp of their ask on 1,000+ legs |
| P3 | Curve + anchor for the dollar payout shown before placement | 30 further pre-game fills at 20x+ with mean absolute error ≤ 0.25 log units and mean signed error inside ±0.10 | Error above 0.40 on 30 fills |
| P4 | `STOP_ADDING_LEGS` at 300x posted | r3 slope stays below 0.70 on two more weeks of fills, and legs on 300x+ tickets stay 4+ pp short of break-even on 2,000+ rows | Slope above 0.85 |
| P5 | In-play same-game surcharge | 24+ sandwiched RFQ variants (12 pre-game, 12 in play) with the pre-game median below 0.01 and the in-play median above 0.04 | Pre-game median above 0.03 (then it is a correlation charge, not an in-play one) |
| P6 | `REQUOTE_CHECK` on 99c+ legs | 12 further near-certain variants with the reference maker absent on a third or more | Absent on fewer than 2 of 12 |
| — | `MODEL_BELOW_MID` as a probability haircut | Not proposed | Retired as a haircut by 4.4; kept as an information flag |

None of these changes a rung, an exposure cap, or the `*PROT` requirement.

## 9. Next experiment (design only)

`rfq_experiment_plan_2026-12-27.json` was generated from today's leg file. A research worker may not send RFQs (`research/freebuff_runs/HARNESS_CONTRACT.md` §2); an order-authorised session would have to run it, with zero accepts.

- **Rules written into the plan:** $5 target cost; read every leg's book in the same second as the RFQ; wait 9 s; delete by 12 s; never accept; every game at least 30 minutes from its start; base → variant → base, and discard the variant if the two bases differ by more than 0.005 in the reference maker's `ln_rho`.
- **Base chosen today:** four NBA NO legs at 95c ask / 94c bid from four games (`INDDEN` Siakam 5+ threes, `CHAMIA` Larsson 6+ assists, `ATLSAS` Daniels 20+ points, `WASCLE` Merrill 20+ points). When `*PROT` quotes are in the pool the base should be four `*PROT` YES floors, as in GB-145.
- **Variants:** independent leg at 85c, 92c, 97c; same-game leg at 92c and 97c; a second leg on a base player (expected to be refused or heavily charged); a 99c leg (none in today's pool); the 92c leg submitted first instead of last; the base at $1 and $25.
- **Candidates available today:** 346 independent, 155 same-game, 15 same-player.
- **Sample sizes.** Independent credit: the same-second ratio has a spread (MAD) of 0.0006, so 12 variants per ask band fix the median to about ±0.0003. Same-game: values ranged 0.012–0.077, so 12 pre-game plus 12 in-play variants separate 0.00 from 0.06 easily. The 20x and 300x steps need paired ladders (the same ticket extended by one leg across the knot), six ladders on each of two slates; today's clean pool cannot build one (maximum 16.2x).
- **Analysis:** run stage A unchanged on the result files.

## 10. Prototype code

Stage programs as executed (single-line `jq`, re-typed with line breaks): `stage_a_rfq_replay.jq`, `stage_b_curve_wf.jq`, `stage_c_leg_shadow.jq`, `stage_d_ticket_shadow.jq`, `plan_experiment.jq`. Python port: `rfq_multiplier_shadow.py`. Core of the port:

```python
CURVE = {"r1": (-0.002, 1.0), "r2": (-0.0029, 0.938), "r3": (2.0262, 0.571), "r4": (5.113, 0.18)}

def region(posted):            # posted = 1 / product of asks
    return "r1" if posted < 20 else "r2" if posted < 300 else "r3" if posted < 3000 else "r4"

def leg_shadow(row):           # row: sport, tk, side, ask, bid, cal_p, twin_mid, logged_at, tip
    mid = (row["ask"] + row["bid"]) / 2 if row.get("bid") else None
    p = mid if mid is not None else row["ask"] - 0.01
    if is_prot(row) and row["side"] == "yes":
        p = min(p, row["twin_mid"]) if row.get("twin_mid") is not None else min(p, row["ask"] - 0.04)
    kappa = math.log(row["ask"]) / math.log(mid) if mid and 0 < mid < 1 and row["ask"] < 1 else None
    u, s = -math.log(row["ask"]), -math.log(p)
    return {"p_hit": p, "p_gate": min(row["cal_p"], p) if row.get("cal_p") is not None else p,
            "kappa_mid": kappa,
            "breakeven_p": {r: row["ask"] ** b for r, (_, b) in CURVE.items()},
            "eff": {r: b * u / s for r, (_, b) in CURVE.items()}, ...}

def ticket_shadow(legs, stake_usd, anchor=0.0):
    A = math.prod(l["ask"] for l in legs); u = -math.log(A); r = region(1 / A)
    a, b = CURVE[r]; P = min(math.exp(-(a + b * u + anchor)), 0.999)
    cost = math.ceil(P * (1 + 0.07 * (1 - P)) * 10000) / 10000
    contracts = math.floor(stake_usd / cost * 100) / 100
    return {"payout_usd": contracts, "p_survive": math.prod(l["p_hit"] for l in legs),
            "exp_misses": sum(1 - l["p_hit"] for l in legs), "region": r, ...}
```

Daily run order: stage B refit (adds yesterday's fills) → stage C on each tracker slot → stage D on each draft ticket → after grading, the post-mortem join of leg rows to results.

## 11. Limits and open points

1. **Python never ran.** Treat `rfq_multiplier_shadow.py` as a reviewed transcription. Run `python3 -I rfq_multiplier_shadow.py selftest` and the unit tests before anything imports it.
2. **One RFQ evening.** Everything in 4.1 is 40 RFQs, one base, one same-game game, three base games in play. The in-play reading in 4.3 adds four tickets from the same evening.
3. **Leg reliability covers NBA, NHL and NCAAB player props and game lines from the tracker.** There are no NFL, NCAAF or MLB legs in that panel, and no `*PROT` quotes. The `*PROT` rule rests on placed-ticket results (4.5) and earlier briefs.
4. **The thresholds for `L1_INEFF` were set in earlier briefs on overlapping dates**, so 4.4's flag table is a replication, not an independent test. The mid-versus-min result has no fitted threshold.
5. **Ticket survival could not be tested with the mid** because the ledger stores asks only (P0).
6. **"Protected Picks".** GB-145 line 9 uses the name for the one-miss collection; the ledger uses it for `*PROT` legs (CLA-207). Stage D prices the standard collection, which is what every placed ticket on file used. If the owner means the one-miss collection, the curve needs its own fit and no quote for that collection exists on disk.
7. **NCAAB.** Stage C marks NCAAB legs `EXCLUDE` for Kalshi parlays under the owner's rule in GB-145 §1 and leaves them usable for Dabble. The data would support using their mids (4.4).
8. **Curve level drifts by day** (4.3). Without at least one same-day fill for the anchor, treat `payout_usd` above 20x as ±30%.

## 12. Files

All under `research/claude_architect/reports/CLA-265_scripts/`.

| File | Content | Ran today |
|---|---|---|
| `stage_a_rfq_replay.jq`, `stage_b_curve_wf.jq`, `stage_c_leg_shadow.jq`, `stage_d_ticket_shadow.jq`, `plan_experiment.jq` | Stage programs | Yes, inline |
| `rfq_multiplier_shadow.py`, `test_rfq_multiplier_shadow.py` | Python port and unit tests | **No** |
| `stage_a_rfq_obs.jsonl` | 40 RFQ observation rows | output |
| `stage_b_curve_wf.json` | Walk-forward summary, per-day fits, frozen parameters | output |
| `pool_2026-12-27_0800.jsonl` | 787 tracker legs, 8:00 AM slot | extract |
| `shadow_rfq_legs_2026-12-27.jsonl` | Today's leg shadow file | output |
| `example_tickets_2026-12-27.jsonl`, `shadow_rfq_tickets_2026-12-27.jsonl` | Three example tickets and their ticket rows | output |
| `rfq_experiment_plan_2026-12-27.json` | Design-only experiment plan | output |
| `res_ticket_leg_wf.json`, `res_leg_reliability.json`, `res_leg_reliability_mid.json`, `res_leg_budget.jsonl` | Backtest results behind sections 4.4–4.7 | output |
| `tests/fixture_legs.jsonl`, `tests/fixture_tickets.jsonl`, `tests/out_stage_c.jsonl`, `tests/out_stage_d.jsonl`, `tests/assertions_result.json` | Fixtures, goldens, assertion result | output |
| `README.md` | Run order, definitions of the analysis passes (run inline, not saved as files), golden values | — |
