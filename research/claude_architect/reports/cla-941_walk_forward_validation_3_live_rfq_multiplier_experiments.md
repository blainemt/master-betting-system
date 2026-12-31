# CLA-941 — Walk-forward validation of "3. Live RFQ multiplier experiments" (GB-145), pass 4

**Worker:** Claude Architect, Worker 2 · **Written:** 2026-12-30, 6:09–6:30 AM PT · **Mode:** research only
**Source under test:** `research/discovery/all_sport_booster_universe.md` §3 (40 quote requests, Dec 26 2026, none accepted)
**Earlier work on this topic:** CLA-175 (walk-forward, pass 1), CLA-212 (its follow-through), CLA-265 (prototype), CLA-360 (leg rules), CLA-454 / CLA-485 (post-mortems), CLA-546 (cross-sport), CLA-639 / CLA-679 / CLA-725 (live and sharp integration)
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB. Every series in the data used here belongs to those sports (checked against the full series list); no soccer, tennis or UFC leg appears.

---

## 0. Verdict

**Reject as a leg-accuracy or calibration input. Keep one pricing item in shadow as a pre-bet price check. Nothing is promoted.**

This pass asks two questions the earlier passes left open, and both now have an answer from data they did not have.

| Question | Result | Decision |
|---|---|---|
| **New test 1.** Does the maker's price on a real ticket tell us anything about whether its legs hit? If the maker pays less than usual, are the legs safer than their asks say? | No. 4,420 unique placed legs on 208 tickets, Dec 3–26. Hit rate minus ask moves by −0.001 per unit of price residual (SE 0.009), and by −0.011 (SE 0.012) inside the same slate. In walk-forward (12 test dates, 3,568 legs) adding the residual bucket to a class offset changes the Brier score by −0.00004 (SE 0.00013) on all legs and makes it worse by 0.00011 (SE 0.00008) on legs at 90c and above. Ticket miss counts run 15–18% above the ask-implied count in all three residual buckets | **Reject** |
| 90%+ legs | Stingy / normal / generous tickets: −2.3 / −1.9 / +0.2 points against ask. No usable ordering, and the walk-forward score gets worse | No gain |
| Protected floors (`*PROT` YES) | A slope appears (+0.094, SE 0.037, 5 dates) but it is one slate: without Dec 21 it is +0.009 (SE 0.075). `*PROT` YES at 96c and above went 79 of 79 in every bucket | No gain; band preference unchanged |
| NO ceilings | Flat: +0.1 / 0.0 / +0.9 points across buckets (2,254 legs), −0.006 slope at 90c+ (SE 0.007) | No gain |
| Tail-total and spread boosters | A −9.5 point cell on "generous" tickets is NCAAB on two dates (Dec 8 and Dec 17); without them the NCAAB slope is −0.003 (SE 0.026). Outside NCAAB the slope has the opposite sign and tracks ticket length, not maker information | No gain |
| **New test 2.** Do GB-145's pricing claims hold on fills that did not exist when they were written (97 fills, Dec 27–29; prices only, outcomes sealed)? | "Full credit for independent legs" holds only under 25x posted (keep ratio 0.89, 11 fills). At 25–300x the fill keeps 0.65 of posted, at 300–2,000x 0.42, above 2,000x 0.11. The "6% per same-game leg" constant is the worst model tested (RMSE of log price 2.38 against 1.26 for full credit). A size model frozen on Dec 26 has RMSE 0.72 | Same-game constant **rejected again**; size model to **shadow** |
| "A 99–100c leg lowers the quote" | Not seen forward: 20 pregame fills holding a leg at 98.5c or more kept the same share of posted as 51 without one (mean log keep −0.82 against −0.81) | No rule |
| Pre-bet price check | Inside the model's range (25–2,000x posted) a threshold fixed on Dec 3–26 residuals flagged 1 of 56 unseen pregame fills and 11 of 15 fills holding in-play legs. It measures the in-play tax; it does not yet pass its own promotion bar (pregame bias +0.25 against a bar of 0.20) | **Shadow** (`cla941.rfq_price_check.v1`) |
| Dabble 16-leg slips | Dabble has no quote request and no maker price, so this topic gives no feature to test there. CLA-212's result (no rule) stands | Not applicable |

**What to do with it.** Do not read a low or high combo quote as a statement about leg quality. Use the quote only as a price: log the keep ratio and the residual on every ticket (schema in §8), and treat a `LOW_QUOTE` flag as "this ticket is being taxed, usually because it holds in-play legs or is very long". The levers that raise ticket survival remain the ones already on file: `*PROT` YES at 96c and above, fewer legs per ticket, no in-play legs on long tickets, switch player rather than tighter rung.

---

## 1. What this pass adds

### 1.1 What the earlier passes had already settled

- CLA-175: knowing a leg is "independent" does not improve hit rate; the same-game haircut constant is not reproduced on fills; product-of-asks pricing holds on short tickets only.
- CLA-212: the one surviving lead (solo-game legs) was an NHL depth effect and was retired; price warnings were re-based on rolling quantiles.
- CLA-772, CLA-809, CLA-884: fill models through Dec 26, the fee and tick structure, and the in-play tax on Dec 28.

None of them asked whether the **price the maker actually quoted on our ticket** carries information about the legs, and none could score a pricing model on fills after Dec 26.

### 1.2 Two new tests

1. **H941-1, maker information.** A combo maker prices the joint outcome. If its price is richer or poorer than the usual price for a ticket of that size, the gap could reflect what the maker believes about the legs. Stated before looking at any outcome: legs on tickets where the maker pays *less* than a size model predicts should out-hit their asks, and legs on tickets where it pays *more* should under-hit.
2. **P941-A, forward pricing.** Freeze every pricing rule on fills through Dec 26 and score it on the 97 fills of Dec 27, 28 and 29. Prices and ticket structure only: no outcome for any game from Dec 27 onward was opened, printed or joined.

### 1.3 Data

| Source | Use | Size |
|---|---|---|
| `CLA-740_scripts/tk740.jsonl` + `CLA-772_scripts/tkj772.jsonl` | Graded tickets with stake, contracts, leg asks, leg outcomes, in-play leg count | 264 tickets, Dec 1–26; 254 with a fill price; 12 dropped for missing asks |
| `CLA-884_scripts/fl.jsonl` | `combo_fill` rows with stake, payout, leg asks, phase | 185 fills, Dec 23–29; 171 after removing 14 rows (top-ups under $0.50, or no payout recorded) |
| `CLA-941_scripts/u941.jsonl` (new) | One row per ticket with structure features and walk-forward and frozen price predictions | 343 tickets: 172 (Dec 1–22), 74 (Dec 23–26), 97 (Dec 27–29) |
| `CLA-941_scripts/l941.jsonl` (new) | One row per unique placed leg per slate with the mean price residual of the tickets it sat on | 4,420 legs, 15 slates (Dec 3–26), 208 tickets |

Class counts in the leg table: 2,254 player NO ceilings, 687 `*PROT` YES floors, 824 total or spread lines, 595 unprotected player YES (pre-rule tickets, shown for completeness only), 60 moneylines. 1,995 legs had an ask of 90c or more.

### 1.4 Method

- **Chronological only.** The price model used for a ticket on date *d* is refitted on tickets dated before *d* (at least 20). Bucket cut-offs are fixed constants. Offsets in the Brier test use only earlier dates and are shrunk: `sum(hit − ask) / (n + 200)`, as in CLA-175.
- **One row per leg per slate.** A leg on several tickets takes the mean residual of those tickets (mean 1.9 tickets per leg).
- **Standard errors are clustered by slate date.** Several cells rest on 3–5 dates; a clustered error on so few clusters is too small, and those cells are read as descriptive.
- **Sealed holdout.** Leg outcomes are used only where the ticker date token is Dec 26 or earlier. The Dec 27–29 section uses stake, payout, asks and phase labels.
- **Tools.** `python3` is refused in this runner, so every number comes from single-line `jq` programs (bodies in `CLA-941_scripts/README.md`). The Python in §8 was written but not executed. No quote request was sent, no order placed, no database opened.

---

## 2. Definitions

| Term | Exact definition |
|---|---|
| Ask | Price of the chosen side when the ticket was placed, dollars per $1 of payout |
| Posted multiple | `1 / Π ask` over the ticket's legs |
| Fill multiple | `payout / stake` (for graded tickets: contracts ÷ stake) |
| Keep ratio | `fill multiple × Π ask`. 1.00 means the ticket paid the product of its asks; 0.50 means half of it |
| `ln keep` | Natural log of the keep ratio; the quantity every pricing model predicts |
| Model A, full credit | `ln keep = 0` (GB-145: independent legs are paid at their standalone odds) |
| Model B, same-game constant | `ln keep = (legs − games) × ln 0.94` (GB-145: a leg from a game already on the ticket gets 92–96% credit) |
| Model C | Mean `ln keep` of earlier tickets |
| Model F, size | `ln keep = a + b·ln posted + c·ln legs` |
| Model G | F plus `ln(max legs from one game)` |
| Model H | G plus the share of legs in play |
| Price residual `e` | `ln keep − Model F prediction`, the model being fitted on earlier dates only. Negative: the maker paid less than usual for that size ("stingy"). Positive: more than usual ("generous") |
| Buckets | LO: `e < −0.25`. MID: `−0.25 ≤ e ≤ 0.25`. HI: `e > 0.25`. Fixed before any outcome was read |
| Classes | `PROT_YES`: series ends in `PROT`, side YES. `NO_CEIL`: player series, side NO. `TAIL_LINE`: series contains TOTAL or SPREAD. `YES_PROP`: unprotected player YES |
| Rung depth | Mean `ln posted` of the tickets a leg sits on |

One ticket (Dec 2, 39 legs, posted about 6 million x) lies outside the fitted range (`ln posted ≥ 12`) and is left out of every fit and score.

---

## 3. Test 2 first: do the pricing claims hold on unseen fills?

The price model is needed before the leg test, so it comes first.

### 3.1 Frozen coefficients (245 tickets, Dec 1–26)

| Model | Fitted rule |
|---|---|
| F | `ln keep = 0.563 − 0.263 ln posted + 0.060 ln legs` |
| G | `ln keep = 0.031 − 0.280 ln posted + 0.460 ln legs − 0.415 ln maxg` |
| H | `ln keep = 0.045 − 0.278 ln posted + 0.443 ln legs − 0.387 ln maxg − 0.235 × in-play share` |

The slope on `ln posted` is stable (−0.26 to −0.28). It is smaller than CLA-772's −0.398 and CLA-809's −0.339 because 74 fills from Dec 23–26 with full leg lists are now in the fit. All three say the same thing: the maker pays roughly `posted^0.7`.

### 3.2 Error of each rule (`ln keep`, actual minus predicted)

| Sample | n | | A full credit | B same-game 6% | C mean | F size | G +maxg | H +in-play |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| Walk-forward, Dec 3–26 | 224 | bias | −0.649 | +1.165 | −0.059 | −0.024 | +0.013 | +0.017 |
| | | RMSE | 0.968 | 1.728 | 0.734 | **0.550** | **0.495** | 0.510 |
| | | median abs | 0.484 | 0.963 | 0.391 | 0.291 | 0.316 | 0.315 |
| **Unseen, Dec 27–29** (frozen Dec 26) | 97 | bias | −0.822 | +1.507 | −0.145 | −0.118 | −0.326 | −0.291 |
| | | RMSE | 1.259 | 2.376 | 0.973 | **0.721** | 0.760 | 0.729 |
| | | median abs | 0.444 | 1.436 | 0.513 | 0.472 | 0.411 | 0.335 |
| Dec 27 | 28 | RMSE | 1.641 | 3.141 | 1.337 | 0.882 | 0.931 | 0.937 |
| Dec 28 | 30 | RMSE | 1.210 | 2.444 | 0.722 | 0.720 | 0.781 | 0.732 |
| Dec 29 | 39 | RMSE | 0.940 | 1.535 | 0.818 | 0.580 | 0.588 | 0.530 |
| Unseen, pregame only | 71 | bias / RMSE | −0.813 / 1.307 | +1.808 / 2.709 | −0.141 / 1.039 | +0.076 / **0.702** | −0.183 / 0.732 | −0.189 / 0.728 |
| Unseen, holding in-play legs | 26 | bias / RMSE | −0.846 / 1.117 | +0.682 / 1.005 | −0.156 / 0.762 | −0.645 / 0.771 | −0.719 / 0.833 | −0.570 / 0.732 |

Reading:

- **The same-game constant fails forward, by a wide margin.** It predicts a far lower price than makers charge on stacked tickets: bias +1.5 in logs, a factor of 4.5. CLA-175 saw the same on pre-experiment fills. The constant came from one-leg additions to a 4-leg ticket and does not scale to tickets with 30–90 legs.
- **Full credit fails as tickets lengthen.** Mean `ln keep` on unseen fills is −0.82: the average fill pays 44% of the product of its asks.
- **The size model generalises.** Frozen on Dec 26 it cuts the full-credit RMSE by 43% (0.72 against 1.26) and beats the running mean on every date. Adding same-game depth (G) or in-play share (H) helps in walk-forward but not on unseen pregame fills (0.73 against 0.70), so the simplest model is the one to carry.
- **In-play legs carry a tax the frozen model does not know.** Fills holding in-play legs came in 0.65 below the size model (keep ratio lower by about half), matching CLA-884's same-day contrast.

### 3.3 Unseen fills by posted rung (multiplier efficiency)

| Posted multiple | Fills | Median legs | Median fill multiple | Keep ratio (geometric mean) | Middle half of keep | Model A RMSE | Model F bias / RMSE |
|---|---:|---:|---:|---:|---|---:|---|
| under 25x | 11 | 14 | 4x | **0.886** | 0.82 – 0.93 | 0.147 | −0.459 / 0.485 |
| 25–300x | 38 | 49 | 67x | 0.652 | 0.60 – 0.96 | 0.682 | +0.018 / 0.540 |
| 300–2,000x | 33 | 78 | 292x | 0.421 | 0.32 – 0.74 | 1.070 | +0.051 / 0.670 |
| 2,000x and above | 15 | 73 | 1,038x | 0.107 | 0.03 – 0.27 | 2.557 | −0.582 / 1.211 |

Pregame only: 25–300x keeps 0.82 (29 fills, Model A RMSE 0.343, Model G bias −0.002); 300–2,000x keeps 0.50 (27 fills).

- Under 25x the product of asks is right to within about 12%, even though all 11 of these fills held in-play legs. GB-145's "full credit" is a short-ticket fact. Model F is wrong there (it predicts a keep above 1), so it is used only from 25x up.
- Above 2,000x posted the fill multiple stops near 1,000x whatever is posted (CLA-772's maker ceiling near 1,250x). No log-linear model follows that; the gate treats 2,000x and above as out of range.

### 3.4 Same-game depth and near-certain legs on unseen pregame fills

| Group | Fills | Mean `ln keep` | Model A RMSE | Model F bias |
|---|---:|---:|---:|---:|
| Every leg from a different game | 15 | −0.724 | 1.351 | +0.372 |
| 2–3 legs from one game at most | 3 | −0.095 | 0.178 | +0.770 |
| 4 or more legs from one game (95% of legs share a game) | 53 | −0.879 | 1.331 | −0.048 |
| Holds a leg at 98.5c or more | 20 | −0.82 | 1.033 | +0.227 |
| Holds none | 51 | −0.81 | 1.400 | +0.016 |

- Tickets with no shared game still kept only 48% of posted (17 such fills over all phases: geometric-mean posted about 640x, keep 0.53; the 2 short ones kept 0.985). Independence does not protect a long ticket from the size discount.
- For the same size, all-independent tickets were paid about 1.45 times better than the size model expects (+0.37 in logs, 15 fills). That is the same-game charge seen from the other side. It is a payout fact, and CLA-175 §5 already showed it does not correspond to a difference in leg hit rates.
- A leg at 98.5c or more did not lower the price. GB-145's third claim is not supported on fills, for the third time.

---

## 4. Test 1: is the maker's price a signal about the legs?

### 4.1 Bucket table: hit rate against ask by price residual

Columns: legs, slates, mean ask, hit rate, difference in points, clustered SE in points.

| Class | Bucket | Legs | Slates | Ask | Hit | Diff | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| All legs | LO (stingy) | 969 | 11 | 87.3 | 85.9 | −1.5 | 1.2 |
| | MID | 1,747 | 14 | 87.7 | 87.4 | −0.3 | 0.9 |
| | HI (generous) | 1,704 | 11 | 87.6 | 86.4 | −1.2 | 1.3 |
| **Legs at 90c+** | LO | 431 | 10 | 92.8 | 90.5 | −2.3 | 1.1 |
| | MID | 790 | 12 | 92.6 | 90.6 | −1.9 | 0.8 |
| | HI | 774 | 9 | 93.2 | 93.4 | +0.2 | 0.9 |
| **`*PROT` YES, all** | LO | 141 | 5 | 87.1 | 76.6 | −10.5 | 5.5 |
| | MID | 339 | 5 | 89.5 | 85.0 | −4.5 | 1.2 |
| | HI | 207 | 3 | 88.6 | 87.4 | −1.2 | 1.3 |
| `*PROT` YES at 90c+ | LO | 70 | 4 | 93.0 | 78.6 | −14.5 | 2.9 |
| | MID | 191 | 4 | 93.0 | 90.1 | −2.9 | 1.9 |
| | HI | 83 | 3 | 95.2 | 94.0 | −1.2 | 0.5 |
| `*PROT` YES at 96c+ | LO / MID / HI | 8 / 28 / 43 | 3 | 97.0–97.9 | 100 | +2.1 to +3.0 | — |
| **NO ceilings, all** | LO | 582 | 10 | 88.2 | 88.3 | +0.1 | 1.2 |
| | MID | 721 | 13 | 87.5 | 87.5 | 0.0 | 1.1 |
| | HI | 951 | 10 | 88.7 | 89.6 | +0.9 | 1.0 |
| NO ceilings at 90c+ | LO | 276 | 9 | 92.8 | 93.5 | +0.7 | 1.1 |
| | MID | 341 | 10 | 92.5 | 90.0 | −2.5 | 1.7 |
| | HI | 483 | 7 | 93.3 | 94.8 | +1.5 | 1.1 |
| **Total and spread lines, all** | LO | 182 | 9 | 85.9 | 87.9 | +2.0 | 2.1 |
| | MID | 401 | 12 | 86.8 | 89.3 | +2.4 | 1.1 |
| | HI | 241 | 7 | 82.9 | 73.4 | −9.5 | 1.6 |
| Total and spread lines at 90c+ | LO | 67 | 8 | 92.3 | 92.5 | +0.3 | 2.6 |
| | MID | 129 | 11 | 92.3 | 93.0 | +0.7 | 1.5 |
| | HI | 82 | 2 | 92.6 | 87.8 | −4.8 | 0.5 |

The hypothesis predicts LO above ask and HI below it. On all legs there is no ordering. On 90c+ legs the ordering is the reverse of the prediction. Two cells stand out, and §4.3 shows both are date effects.

### 4.2 Slope of (hit − ask) on the residual

| Leg set | Legs / slates | Pooled slope (SE) | Within-slate slope (SE) |
|---|---|---:|---:|
| All legs | 4,420 / 15 | −0.001 (0.009) | −0.011 (0.012) |
| All legs, pregame tickets only | 3,049 / 13 | −0.003 (0.010) | −0.013 (0.011) |
| Legs at 90c+ | 1,995 / 15 | +0.003 (0.006) | −0.010 (0.008) |
| Legs at 90c+, pregame tickets only | 1,382 / 12 | −0.000 (0.006) | −0.019 (0.006) |
| `*PROT` YES | 687 / 5 | +0.094 (0.037) | +0.095 (0.039) |
| `*PROT` YES at 90c+ | 344 / 5 | +0.128 (0.024) | +0.148 (0.040) |
| NO ceilings | 2,254 / 14 | −0.002 (0.010) | −0.004 (0.022) |
| NO ceilings at 90c+ | 1,100 / 13 | −0.006 (0.007) | −0.006 (0.012) |
| Total and spread lines | 824 / 14 | −0.052 (0.034) | −0.032 (0.048) |
| — outside NCAAB | 313 / 10 | +0.017 (0.018) | +0.028 (0.013) |
| — NCAAB | 511 / 9 | −0.094 (0.032) | −0.084 (0.047) |
| Total and spread lines at 90c+ | 278 / 12 | −0.017 (0.023) | −0.017 (0.031) |

A slope of −0.010 means that going from a stingy ticket (`e = −0.5`) to a generous one (`e = +0.5`) costs one point of hit rate. The only cell with the predicted sign and a ratio near 3 is 90c+ legs on pregame tickets, within slate (−0.019, ratio 2.9, 12 slates). It is one of about 150 looks taken in this pass (§9), it is not present pooled (−0.000), and it does not survive the walk-forward score in §4.4.

### 4.3 Where the two large cells come from

**Protected floors.** Hit minus ask in points, by slate (legs : difference):

| Slate | LO | MID | HI |
|---|---|---|---|
| Dec 21 | 86 : −18 | 119 : −4 | 87 : −1 |
| Dec 22 | 15 : +6 | 3 : −14 | — |
| Dec 23 | 1 : +15 | 79 : −9 | 47 : +2 |
| Dec 25 | 14 : −7 | 37 : −3 | — |
| Dec 26 | 25 : +3 | 101 : −3 | 73 : −4 |

Dec 21 carries the result. Without it the slope is +0.009 (SE 0.075; 395 legs, 4 slates) on all protected floors and +0.086 (SE 0.048) at 90c+. Dec 21 is the slate of 63–150-leg tickets whose low-priced protected floors failed (CLA-277, CLA-798). Those tickets also have the most negative residuals because the size model under-predicts the discount at extreme length. The sign is also opposite to the hypothesis: the maker paid *least* on the tickets whose floors did *worst*. This is ticket length, not maker foresight.

**Total and spread lines.** The −9.5 point HI cell is 208 NCAAB legs out of 241 (73.6% hit at an 83.8c ask), of which 142 are from Dec 8 (−10) and 47 from Dec 17 (−16). Dropping those two slates leaves an NCAAB slope of −0.003 (SE 0.026; 292 legs, 7 slates). NCAAB legs are excluded from live tickets by standing order in any case. Outside NCAAB the slope is positive, and §5 shows it follows ticket length (slope on `ln posted` −0.020, SE 0.004) and vanishes once length is held roughly fixed (−0.134, SE 0.201 on shorter tickets; +0.004, SE 0.009 on longer ones).

**Other residual definitions.** Using Model G's residual or the raw `ln keep` gives the same picture within slate: 90c+ legs −0.012 (SE 0.010) and −0.005 (SE 0.006); NO ceilings at 90c+ −0.015 (0.010) and −0.006 (0.007). The protected and non-NCAAB line cells stay positive under both, for the reasons above.

### 4.4 Walk-forward Brier score

Test slates Dec 9–26 (12 slates). Four forecasts per leg: the ask; the ask plus a residual-bucket offset; the ask plus a class offset (the control); the ask plus a class-by-bucket offset. All offsets come from earlier slates. A negative difference is an improvement. SE clustered by slate.

| Leg set | Legs | Brier at ask | Bucket − ask | Class − ask | **Class×bucket − class** | Hit / ask / forecast |
|---|---:|---:|---:|---:|---:|---|
| All legs | 3,568 | 0.10544 | +0.00044 (0.00024) | −0.00001 (0.00010) | −0.00004 (0.00013) | 87.5 / 88.2 / 87.8 |
| Legs at 90c+ | 1,736 | 0.07550 | +0.00068 (0.00029) | −0.00014 (0.00016) | +0.00011 (0.00008) | 91.7 / 92.9 / 92.4 |
| Legs at 90c+, pregame tickets | 1,193 | 0.06757 | +0.00080 (0.00038) | +0.00007 (0.00009) | −0.00002 (0.00009) | 92.6 / 93.1 / 92.6 |
| `*PROT` YES | 687 | 0.13148 | +0.00027 (0.00019) | −0.00045 (0.00036) | +0.00037 (0.00021) | 84.0 / 88.7 / 87.6 |
| `*PROT` YES at 90c+ | 344 | 0.10063 | −0.00004 (0.00014) | −0.00102 (0.00078) | +0.00024 (0.00039) | 88.7 / 93.5 / 92.3 |
| NO ceilings | 1,868 | 0.08929 | +0.00077 (0.00034) | +0.00009 (0.00006) | +0.00014 (0.00007) | 89.8 / 89.0 / 88.6 |
| NO ceilings at 90c+ | 1,027 | 0.06629 | +0.00085 (0.00031) | +0.00005 (0.00004) | +0.00009 (0.00005) | 92.8 / 92.9 / 92.6 |
| Total and spread lines | 451 | 0.12060 | −0.00031 (0.00041) | +0.00016 (0.00035) | −0.00136 (0.00111) | 84.7 / 85.2 / 85.8 |
| — outside NCAAB | 290 | 0.10783 | −0.00022 (0.00025) | +0.00070 (0.00040) | −0.00134 (0.00100) | 86.9 / 85.0 / 85.7 |
| Total and spread lines at 90c+ | 124 | 0.07391 | +0.00021 (0.00011) | +0.00016 (0.00025) | +0.00021 (0.00053) | 91.9 / 91.9 / 93.3 |
| Dec 26 alone | 347 | 0.11405 | +0.00001 | −0.00024 | +0.00035 | 86.2 / 87.8 / 86.8 |

The column that matters is class×bucket minus class: what the maker's price adds once the known class bias is in. It is worse or within one standard error of zero in every 90c+ set, and worse on the last slate before the holdout. The largest improvement (lines, −0.00136) is 1.2 standard errors on 451 legs and disappears at 90c+. The residual bucket on its own makes the forecast *worse* than the plain ask on 90c+ legs by more than two standard errors.

Calibration is unchanged by the feature: 90c+ legs hit 91.7% against a 92.9c ask (the known shortfall, carried by protected floors under 96c: 88.7% at 93.5c), NO ceilings at 90c+ hit 92.8% at 92.9c, lines at 90c+ hit 91.9% at 91.9c.

### 4.5 Ticket level

Misses among graded legs against the count the asks imply (`Σ (1 − ask)`), 208 tickets:

| Bucket | Tickets | Slates | Legs | Expected misses | Actual misses | Ratio | Excess per ticket (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| LO (stingy) | 51 | 11 | 2,211 | 271.3 | 312 | 1.150 | +0.80 (0.60) |
| MID | 98 | 14 | 3,560 | 438.6 | 516 | 1.177 | +0.79 (0.27) |
| HI (generous) | 59 | 11 | 2,697 | 319.7 | 373 | 1.167 | +0.90 (0.40) |

Pregame tickets only: 1.167 / 1.144 / 1.168. The maker's price does not sort tickets by how many legs they lose. No ticket in the panel was clean (0 of 208; the ask products implied 5.4).

By posted rung: under 25x, 75 misses against 58.8 expected (ratio 1.28, +0.58 per ticket, SE 0.21, 28 tickets); 25–300x, 406 against 363.1 (1.12, +0.50, SE 0.22, 86 tickets); 300x and above, 720 against 607.8 (1.19, +1.19, SE 0.33, 94 tickets). Every rung loses more legs than its asks imply, and the longest tickets lose the most in absolute terms, on top of keeping the smallest share of posted (§3.3).

---

## 5. Cross-check: rung depth

If the residual is partly a proxy for ticket length, length itself should show the pattern. Legs are grouped by the mean posted multiple of the tickets they sat on. Columns as in §4.1.

| Class | Depth | Legs | Slates | Ask | Hit | Diff | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| Legs at 90c+ | under 100x | 436 | 11 | 92.6 | 91.3 | −1.3 | 1.5 |
| | 100–1,000x | 1,093 | 13 | 93.0 | 93.0 | 0.0 | 0.6 |
| | 1,000x and above | 466 | 12 | 92.7 | 89.1 | −3.7 | 1.2 |
| `*PROT` YES at 90c+ | under 100x | 31 | 4 | 94.8 | 90.3 | −4.5 | 3.2 |
| | 100–1,000x | 186 | 5 | 93.4 | 90.9 | −2.6 | 0.8 |
| | 1,000x and above | 127 | 3 | 93.4 | 85.0 | −8.3 | 4.6 |
| `*PROT` YES at 96c+ | all three | 15 / 38 / 26 | — | 97.0–97.8 | 100 | — | — |
| NO ceilings at 90c+ | under 100x | 191 | 9 | 92.5 | 91.1 | −1.4 | 2.2 |
| | 100–1,000x | 649 | 12 | 93.2 | 94.0 | +0.8 | 1.0 |
| | 1,000x and above | 260 | 9 | 92.7 | 91.9 | −0.8 | 1.7 |
| Lines outside NCAAB | under 100x | 120 | 7 | 85.7 | 92.5 | +6.8 | 2.2 |
| | 100–1,000x | 107 | 10 | 86.3 | 84.1 | −2.2 | 3.6 |
| | 1,000x and above | 86 | 6 | 83.8 | 84.9 | +1.1 | 4.5 |

- 90c+ legs that sat on 1,000x-and-above tickets ran 3.7 points under ask (ratio 3.1, 12 slates). The shortfall is in protected floors under 96c (−8.3 at depth, 3 slates). NO ceilings are flat at every depth and 96c+ protected floors are perfect at every depth. This is the known under-96c protected haircut concentrating where the builder reaches for more legs. It adds no new feature.
- Legs reused across tickets ran slightly worse: within slate, each extra ticket a 90c+ leg sat on costs 1.1 points (SE 0.5); single-ticket legs −0.6 points (1,198), multi-ticket legs −2.1 (797). This agrees with CLA-772's reuse finding and is logged, not acted on.
- The line pattern outside NCAAB is not monotone (+6.8, −2.2, +1.1), so no depth rule is offered for boosters.

---

## 6. Reading by leg type

| Priority in the brief | What this pass measured | Verdict |
|---|---|---|
| Protected star floors | The maker's price says nothing reliable about them; the only pattern is one slate. 96c+ floors: 79 of 79 regardless of price residual or depth | Keep the 96c+ band; no new input |
| Right-tail breakouts (NO ceilings) | 2,254 legs, flat across residual buckets and depths; calibrated at 90c+ (92.8% at 92.9c in walk-forward) | No change. Standing rule on player NO ceilings is unaffected by this report |
| Independent tail-total and spread boosters | No residual effect outside two NCAAB slates. All-independent tickets are paid about 1.45 times better than same-size stacked tickets, but still lose half of posted when long | Independence is a payout argument on short tickets only |
| Dabble 16-leg accuracy | No maker price exists on Dabble. With a fixed leg count the ranking rule on file (rank by mid, CLA-716 / CLA-809) is not touched by anything here | Not applicable |
| Combo multiplier efficiency | Unseen fills keep 0.89 / 0.65 / 0.42 / 0.11 of posted at under 25x / 25–300x / 300–2,000x / 2,000x+. Fills stop near 1,000x | Do not post above 2,000x; expect about `posted^0.7` |
| Pre-bet and post-mortem auditing | In range, a frozen price check flags 1 of 56 pregame fills and 11 of 15 fills with in-play legs; 15 fills posted at 2,000x and above are out of range | Shadow schema in §8 |

---

## 7. Why the maker's price carries no leg information

Three observations fit together.

1. The price is explained by size. On unseen fills, `ln posted` and `ln legs` alone remove 43% of the full-credit error, and what is left tracks phase (in-play legs) and the ceiling near 1,000x.
2. What is left over does not line up with outcomes at the leg level, the ticket level, or in walk-forward.
3. Where a pattern shows, its sign is the opposite of an informed-maker story: the maker paid least on Dec 21 tickets whose legs then failed.

So the combo maker in these fills behaves like a size-and-phase schedule, not like a forecaster of our particular legs. That matches CLA-733 (markup depends on same-game depth, class null) and CLA-777 (markup null on lead, steam and news).

---

## 8. Implementable output

### 8.1 Feature definitions and thresholds

| Field | Definition |
|---|---|
| `posted_mult` | `1 / Π ask` at quote time |
| `fill_mult` | `payout / stake` of the best quote (before accepting) or of the fill (after) |
| `keep` | `fill_mult / posted_mult` |
| `pred_keep` | `exp(0.563 − 0.263 ln posted_mult + 0.060 ln n_legs)` for `25 ≤ posted_mult < 2,000`; `1.0` below 25x; none at 2,000x and above |
| `resid_ln` | `ln keep − ln pred_keep` |
| `flag` | `LOW_QUOTE` if `resid_ln < −0.621` (10th percentile of the 224 walk-forward residuals), or below 25x if `keep < 0.75`. `HIGH_QUOTE` if `resid_ln > +0.558` (90th percentile). `OUT_OF_RANGE` at 2,000x and above. Otherwise `OK` |

Walk-forward residual quantiles (Dec 3–26): 5% −1.063, 10% −0.621, 25% −0.241, 50% +0.012, 75% +0.322, 90% +0.558.

On unseen fills the frozen rule, exactly as written above, gave:

| Slate | Fills | `OUT_OF_RANGE` | `OK` | `HIGH_QUOTE` | `LOW_QUOTE` | of which pregame | of which holding in-play legs |
|---|---:|---:|---:|---:|---:|---|---|
| Dec 27 | 28 | 8 | 15 | 5 | 0 | 0 of 28 | — |
| Dec 28 | 30 | 1 | 17 | 0 | 12 | 1 of 15 | 11 of 15 |
| Dec 29 | 39 | 6 | 24 | 9 | 0 | 0 of 28 | 0 of 11 |
| All | 97 | 15 | 56 | 14 | 12 | 1 of 71 | 11 of 26 |

By rung and phase:

| Rung | Phase | Fills | `LOW_QUOTE` | `HIGH_QUOTE` |
|---|---|---:|---:|---:|
| under 25x | in-play | 11 | 0 (lowest keep 0.757) | — |
| 25–300x | pregame | 29 | 0 | 5 |
| 25–300x | in-play | 9 | 6 | 0 |
| 300–2,000x | pregame | 27 | 1 | 9 |
| 300–2,000x | in-play | 6 | 5 | 0 |
| 2,000x and above | pregame | 15 | out of range | out of range |

- In range, pregame fills were paid better than the frozen model expects: bias +0.25 in logs, RMSE 0.48 (56 fills). The model was fitted on tickets that include in-play ones, so it is pessimistic for pregame tickets. The next refit should use pregame tickets only.
- In range, fills holding in-play legs came in 0.78 below the model and 11 of 15 were flagged. Short in-play tickets (under 25x) were not taxed.
- If the flag had been run at every rung, 7 of the 15 fills posted at 2,000x and above would also have been `LOW_QUOTE`; they are marked out of range because no fitted rule follows the ceiling near 1,000x.

Neither flag is evidence about leg quality (§4). `LOW_QUOTE` means the ticket is paying materially less than tickets of its size usually do; the audit note should say why (in-play legs, extreme length, thin maker depth).

### 8.2 Prototype (not executed in this runner)

Saved as `CLA-941_scripts/rfq_price_check_shadow.py` with unrounded coefficients (0.5629162, −0.2632843, 0.0597052) and a `_self_test` that checks one real shadow row; the listing below shows them rounded.

```python
import math

F_FROZEN = {"a": 0.563, "b_ln_posted": -0.263, "c_ln_legs": 0.060, "fit_through": "2026-12-26", "n_fit": 245}
Q10, Q90 = -0.621, 0.558
SHORT_MAX, RANGE_MAX, SHORT_KEEP_FLOOR = 25.0, 2000.0, 0.75

def price_check(asks, stake, payout, n_inplay=0):
    """asks: ask of the chosen side for every leg, at quote time. Research shadow only."""
    if not asks or any(a is None or not 0.0 < a < 1.0 for a in asks) or stake <= 0 or payout <= 0:
        return {"flag": "NO_PRICE"}
    ln_posted = -sum(math.log(a) for a in asks)
    posted, fill = math.exp(ln_posted), payout / stake
    keep = fill / posted
    row = {"n_legs": len(asks), "posted_mult": posted, "fill_mult": fill, "keep": keep,
           "phase": "pregame" if n_inplay == 0 else ("all_live" if n_inplay == len(asks) else "mixed")}
    if posted >= RANGE_MAX:
        return {**row, "pred_keep": None, "resid_ln": None, "flag": "OUT_OF_RANGE"}
    if posted < SHORT_MAX:
        return {**row, "pred_keep": 1.0, "resid_ln": math.log(keep),
                "flag": "LOW_QUOTE" if keep < SHORT_KEEP_FLOOR else "OK"}
    pred_ln = F_FROZEN["a"] + F_FROZEN["b_ln_posted"] * ln_posted + F_FROZEN["c_ln_legs"] * math.log(len(asks))
    resid = math.log(keep) - pred_ln
    flag = "LOW_QUOTE" if resid < Q10 else ("HIGH_QUOTE" if resid > Q90 else "OK")
    return {**row, "pred_keep": math.exp(pred_ln), "resid_ln": resid, "flag": flag}
```

The flag never changes a leg probability and never selects or removes a leg. It reads prices that already exist on the receipt; it sends no quote request.

### 8.3 Shadow output schema (`cla941.rfq_price_check.v1`)

One JSON row per ticket. `CLA-941_scripts/shadow_rfq_price_check_d27_29.jsonl` holds the 97 unseen fills in this layout (`jq` build, same rule as the prototype, unrounded coefficients).

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla941.rfq_price_check.v1` |
| `slate_date`, `ticket` | string | Slate and ticket tag |
| `n_legs`, `n_games`, `max_legs_one_game`, `n_legs_985_up`, `n_inplay_legs` | int | Structure at fill time |
| `phase` | string | `pregame`, `mixed`, `all_live` |
| `ln_posted`, `posted_mult`, `fill_mult`, `keep` | number | Prices |
| `model`, `pred_keep`, `resid_ln`, `rung` | mixed | Frozen model output (`pred_keep` 1 under 25x, null at 2,000x and above) |
| `flag` | string | `LOW_QUOTE`, `OK`, `HIGH_QUOTE`, `OUT_OF_RANGE` |
| `outcome`, `outcome_status` | null, string | Left null; `sealed_dec27_holdout` until Blaine opens the holdout |

For the post-mortem, add after settlement: `misses`, `expected_misses = Σ(1 − ask)`, and `resid_bucket` (LO / MID / HI at ±0.25), so the §4.5 table extends itself.

### 8.4 Promotion criteria

**Price check (P941-A), shadow to advisory.** Not an accuracy feature, so the bar is on prices: (1) on the next 100 pregame fills with posted 25–2,000x, frozen-model RMSE of `ln keep` at or under 0.75 and absolute bias at or under 0.20; (2) `LOW_QUOTE` rate on pregame fills between 5% and 20%; (3) coefficients refitted weekly on settled-before data and the refit logged; (4) Blaine has seen it and said yes. Until then it is a logged field only.

Status against that bar on the 56 unseen in-range pregame fills: RMSE 0.48 (passes), bias +0.25 (fails), `LOW_QUOTE` rate 1.8% (fails, too few). The check would not be promoted today. Its useful content so far is the size of the in-play tax, which the phase label already identifies, so the practical gain over "no in-play legs on tickets above 25x" is small.

**Maker price as a leg input (H941-1), rejected.** It reopens only if, on the sealed Dec 27+ slates and later ones, all of these hold: within-slate slope of (hit − ask) on `resid_ln` for 90c+ legs on pregame tickets is negative with a slate-clustered ratio of 3.0 or more over at least 10 new slates and 1,500 new legs; walk-forward class×bucket Brier beats the class offset by more than two standard errors; the result survives dropping any single slate. The pre-registered expectation is that it will not. The 97 shadow rows are already written with prices frozen, so this test costs one join when the holdout opens.

**No live change.** Nothing here alters live parlays, Dabble slips or model code.

---

## 9. Looks taken and caveats

**Multiple-testing ledger** (`CLA-941_scripts/multiple_testing_ledger.jsonl`): about 150 outcome cells were examined (30 bucket cells, 28 slopes, 33 walk-forward comparisons, 18 leave-out and alternative-residual checks, 20 stratified slopes, 9 ticket cells, 18 depth cells). At that count several ratios near 2–3 are expected by chance. None reaches 3.0 on more than 5 slates except the depth cell for 90c+ legs at 1,000x and above (3.1, 12 slates), which restates the known under-96c protected haircut. Pricing models: six rules scored; the choice of Model F for the gate was made on walk-forward RMSE before the unseen fills were scored.

**Caveats.**

1. **Graded tickets before Dec 23 can be missing legs.** Where both sources exist (58 tickets, Dec 23–26), 17 graded tickets lacked 1–2 legs (ungraded or sealed), which overstates their keep ratio by up to 0.23 in logs. Dec 23–26 uses the full leg lists; Dec 1–22 cannot be corrected and adds noise, not direction, to the residual.
2. **Few slates.** Protected floors appear on 5 slates and three cells on 2–3. Clustered errors there are understated.
3. **Placed legs only.** The panel is what the builder chose; it says nothing about unselected legs.
4. **Residuals mix maker and builder.** A long ticket is both priced lower and built from weaker marginal legs. §5 separates the two only roughly.
5. **Fills, not quote books.** Only 15 Dec 26 receipts carry every maker's quote (CLA-772), so maker identity and second-best quotes could not be extended.
6. **The Dec 27–29 fills include NCAAB legs and player NO legs** (flagged for Blaine in CLA-884). They are used here for prices only and are not judged.
7. **Fee.** Keep ratios are gross of the fee structure CLA-884 inferred (about 6.5% on long tickets); the size model absorbs it.
8. **The 0.94 constant** is the midpoint of GB-145's 92–96% range. At 0.96 the same-game rule would still predict far too low a price on tickets with 30 or more shared-game legs.

---

## 10. Files

All under `research/claude_architect/reports/CLA-941_scripts/`.

| File | Rows | Content |
|---|---:|---|
| `t941_a.jsonl` | 254 | Graded tickets Dec 1–26 with structure features and legs |
| `t941_b.jsonl` | 171 | Fills Dec 23–29 with structure features (prices only) |
| `u941.jsonl` | 343 | Unified ticket panel with walk-forward and frozen predictions for Models B, C, F, G, H |
| `l941.jsonl` | 4,420 | Unique placed legs per slate with ticket price residuals (outcomes Dec 26 and earlier) |
| `shadow_rfq_price_check_d27_29.jsonl` | 97 | Shadow rows for unseen fills, outcome fields null |
| `rfq_price_check_shadow.py` | — | Prototype in §8.2 with self-checks; not executed |
| `multiple_testing_ledger.jsonl` | 8 | Looks taken |
| `README.md` | — | Stage programs and the analysis definitions |
