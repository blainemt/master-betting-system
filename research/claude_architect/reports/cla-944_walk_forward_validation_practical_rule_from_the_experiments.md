# CLA-944 — Walk-Forward Validation, pass 4: "Practical rule from the experiments" (GB-145)

**Worker:** Claude Architect, Worker 7 · **Written:** 2026-12-30, 6:17–6:50 AM PT · **Mode:** research, spec and prototype only
**Source under test:** `research/discovery/all_sport_booster_universe.md`, section 3, "Practical rule from the experiments" (four bullets written after the Dec 26 quote experiments)
**Earlier passes on this topic:** CLA-178 (pass 1), CLA-211 (pass 2), and the prototype, leg-rule, post-mortem, cross-sport and live tracks (CLA-268/299, 363/393, 457/484, 549/578, 642/678). This report does not repeat them.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB. No soccer, tennis or UFC anywhere.
No database, parquet file or protected app was opened. No order or quote request was sent, no production file was edited, no daemon was touched, nothing was committed.

---

## 0. Verdict

**Reject the rule, for the fourth time, as a way to raise leg hit rate or calibration. Keep it as a ticket-construction default, with two corrections from new data. Promote one new shadow record (`cla944.rule_wf_shadow.v1`). Nothing goes live.**

Pass 4 adds two things the earlier passes could not do:

1. **A universe-level outcome test.** Earlier passes scored placed tickets, which the placer had already selected. Here 3,962 synthetic tickets were built from every tracked leg in the band (Dec 3–26), with no placer in the loop: tickets with one leg per game, and tickets with every leg from one game.
2. **A forward price test.** The rule's first three bullets are statements about what the maker pays. Fills from Dec 27–29 (67 pregame tickets, $258.64 staked) are prices set before the games, so they can be scored without opening any sealed result.

| Rule bullet (GB-145) | New evidence in pass 4 | Verdict |
|---|---|---|
| 1. Stack independent 85–99¢ legs from other games; they add close to their full multiplier | **Outcomes:** one-leg-per-game tickets survive as their legs imply: observed ÷ expected 0.95–1.03 in all nine cells (2,296 tickets), none more than 0.4 standard errors from 1. **Price, forward:** nine one-per-game tickets under 1,000x posted filled at 0.95–1.60 of the ask product (median 1.07), against medians of 0.745 and 0.448 for stacked tickets in the same posted bands. All nine came on one slate and eight are mostly NCAAB legs. **Walk-forward:** "full ask product" is the worst fill forecast tested (error 1.07 log units against 0.56). | Keep as a build default. **Reject as an accuracy signal.** The price claim is supported under 1,000x posted on one slate only: shadow |
| 2. Avoid legs from a game already on the ticket (they return 92–96%) | **Outcomes:** tickets with every leg from one game, different players, also survive as their legs imply: NBA 0.95–1.00, NHL 1.02–1.13 (same-game NHL NO legs hit together slightly more often). **Price:** there is no fixed per-leg haircut. As an additive per-leg cost the gap is 1.2–1.5% of price and vanishes (−0.1%) once Dec 29 is left out. As an interaction it shows on every slate: log price cost ≈ 0.07 × ln(posted) × ln(legs per game), 0.055–0.074 with each slate left out. That is about 45% of the payout at 250x posted and five legs per game. A stacked Dec 27 NBA NO-side set (49–73 legs over 11 games) still filled at 0.99–1.02. | **Reject as written.** 92–96% per leg is not reproduced. Stacking does cost payout, in proportion to posted multiple and legs per game (agrees with CLA-943) |
| 3. Re-quote after each addition; watch 99–100¢ legs and the best maker | Fill rows have carried a per-round quote count since Dec 29 (CLA-942) but no maker identity, so maker presence still cannot be tested. What can be measured: above about 250–1,000x posted, fills stop tracking the ask product for every ticket structure. Under the frozen model, doubling the posted multiple in that zone raises the fill by about 1.37x, not 2x. | Re-quote stays a procedure. **New shadow forecast** of the fill multiple replaces "assume the posted product" |
| 4. Keep `*PROT` on every YES player prop | Standing rule, not voted on. Replication on placed legs: `*PROT` YES under 96¢ hit 84.8% at a 90.1¢ ask (492 legs); at 96¢+ it went 47 for 47. | Rule stays. The 96¢ floor for counting a protected leg as a 90%+ leg stays in shadow |

**Headline numbers for the four leg groups in the brief** (full tables in section 5):

| Group | Source | Legs | Hit | Quote | Hit − quote (SE) | Brier |
|---|---|---|---|---|---|---|
| 90%+ legs, tracked universe, NBA props | mid ≥ 90¢ | 803 | 95.1% | 93.2 mid | +2.0 (0.8) | 0.0462 |
| 90%+ legs, tracked universe, NHL NO points | mid ≥ 90¢ | 536 | 93.3% | 92.3 mid | +1.0 (1.3) | 0.0628 |
| 90%+ legs, tracked universe, NCAAB lines | mid ≥ 90¢ | 987 | 94.4% | 93.7 mid | +0.7 (0.7) | 0.0518 |
| 90%+ legs, placed, admitted by the rule | ask 90–97.5¢ | 2,739 | 92.9% | 92.8 ask | +0.1 (0.5) | 0.0659 |
| Protected floors under 96¢, placed | ask 85–96¢ | 492 | 84.8% | 90.1 ask | −5.4 (1.8) | 0.1319 |
| Protected floors 96¢+, placed | ask 96–97.5¢ | 47 | 100% | 96.4 ask | +3.6 | 0.0013 |
| NO ceilings, placed, in band | ask 85–97.5¢ | 2,632 | 91.0% | 90.5 ask | +0.5 (0.6) | 0.0808 |
| Tail-total NO boosters, placed, in band | ask 85–97.5¢ | 195 | 92.3% | 89.6 ask | +2.7 (2.3) | 0.0721 |

None of these moves when a leg is the only one from its game or one of several. The rule changes which ticket gets built and what it pays. It does not change whether a leg hits.

**What to know before relying on this:**

- **Python did not run in this session.** Every number comes from inline `jq`. The prototype `CLA-944_scripts/cla944_rule_shadow.py` is unexecuted; its self-test has not been run.
- **The forward price result is one slate.** One-leg-per-game tickets barely existed before Dec 29 (2 of 64 earlier pregame fills). The walk-forward could not learn their price from earlier slates, so the one-per-game premium is an in-sample residual, not a validated forecast. The stacking interaction in section 4.2 is visible on all six slates, but out of sample it only ties the structure-blind model.
- **NCAAB.** This brief lists NCAAB as a core sport, and the standing order bars NCAAB legs from live tickets. Eight of the nine one-per-game forward fills are 66–100% NCAAB legs; the ninth is a 9-leg NBA ticket. CLA-884 already flagged those Dec 29 fills for Blaine. I report them as price evidence and make no judgment on them.
- **Outcome tests stop at Dec 26.** No result for a game on or after Dec 27 was read. Outcome-side promotion therefore cannot start until Blaine lifts the seal.
- **Thin sports.** The tracked universe holds NBA props, NHL points and NCAAB lines only. NFL, NCAAF and MLB appear only in the placed-leg tables (NFL game lines 16 legs, NCAAF 46, MLB none). For those three the result is "not shown".

---

## 1. What is new in pass 4

| Open item after CLA-178 and CLA-211 | Done here | Section |
|---|---|---|
| Independence was shown on placed tickets only (159 survived against 158.6 expected) | Synthetic one-per-game and same-game tickets from the whole tracked universe, three ticket sizes, three sport groups | 3.1 |
| Dec 26 had no graded tracker legs | Dec 26 is scored as its own fold (NBA and NHL) | 3.1 |
| No walk-forward at the ticket level | Product of mids against product of asks, a learned survival factor and learned leg offsets | 3.2 |
| "Does the rule carry to 16 legs" rested on Dabble slips with one usable pair | Cross-sport one-per-game sets of 16 and 8 from quoted legs | 3.4 |
| "No forward data exists yet" (CLA-211 section 9) | 67 forward pregame fills, Dec 27–29, prices only | 4 |
| CLA-178 edit: "full multiplier holds only under 25x posted" | Re-tested with ticket structure separated from posted multiple | 4.1, 6 |
| Same-game price premise tested on 25 fills under 25x | 131 pregame fills, walk-forward by slate, leave-one-slate-out | 4.2, 4.3 |

Not repeated: pair correlations (CLA-178, 642, 678), the padding rule and the same-stat floor-plus-ceiling guard (CLA-211), the live and news layers (CLA-642, 678), and maker identity (no data).

## 2. Data, seal and method

### 2.1 Sources

All read with inline `jq` from extracts that earlier briefs left on disk. Several inputs used by CLA-178 and CLA-211 (`CLA-175_scripts/tl.jsonl`, `CLA-182_scripts/panel.jsonl`, `CLA-080_scripts/fills.jsonl`, `CLA-111_scripts/wf_slips.jsonl`) are no longer on the box, so their numbers cannot be re-derived here.

| Source | What it is | Size used |
|---|---|---|
| `CLA-781_scripts/g781.jsonl` | Settled tracked legs with the last quote at or before tip − 30 min; NBA props, NHL points, NCAAB lines; game dates Dec 3–26 | 32,100 legs; 14,498 in band with a quote 5¢ wide or less |
| `CLA-789_scripts/x789.jsonl` | Unique placed legs with ask and outcome, game dates to Dec 26 | 8,072 legs |
| `CLA-884_scripts/fx.jsonl` | One row per fill-leg slot, Dec 23–29: ask, bid, game, player, class, phase, stake and potential payout | 9,565 slots, 185 fills |

### 2.2 The seal

- Outcome fields were used only from `g781` and `x789`. Both were filtered to ticker date tokens of `26DEC26` or earlier before any result was joined (their READMEs state this).
- From Dec 27–29 fills only pre-game fields were used: asks, bids, leg lists, stake and the potential payout fixed at the fill. The `y` field in `fx` is empty for those dates by construction, and it was not used in any pass-4 table.

### 2.3 Definitions

- **Band:** decision mid between 85¢ and 97¢, quote width 5¢ or less. These are the frozen CLA-178 and CLA-781 values. Nothing was re-tuned.
- **One leg per player:** for props, one leg per player per game; for lines, one leg per market per game. The leg is chosen by a hash of its id, which uses no price and no outcome. This removes same-player dependence, which CLA-178 and CLA-211 already measured.
- **IND ticket:** K legs, each from a different game on the same date. **SG ticket:** K legs from one game, different players. K is 3, 4 or 8.
- **Expected survival:** the product of leg mids. **Adjusted expectation:** the product of (mid + d), where d is the mean of hit − mid over the legs in that ticket set. The adjusted ratio isolates dependence from leg-level bias.
- **Fill terms:** posted multiple = 1 ÷ product of asks. Fill multiple = potential payout ÷ stake. `eff` = fill multiple × product of asks. Combo price p solves fill multiple = 1 ÷ (p × (1 + 0.07 × (1 − p))), the fee form inferred in CLA-884. Maker ratio = product of asks ÷ p. A maker ratio of 1 means the buyer paid exactly the ask product before the fee; `eff` is about 0.935 × maker ratio on long tickets.
- **Structure counts per ticket:** n legs; G distinct games; SGD = same-game legs from a different player or line series beyond the first in a game; SE = further legs on a player or series already on the ticket. n = G + SGD + SE.
- **Standard errors:** clustered by game for leg tables and by date for ticket tables.

### 2.4 Walk-forward designs

- **Tickets (section 3.2):** expanding window by game date, four burn-in dates per cell. The survival factor for a test date is (earlier wins + 20) ÷ (earlier expected + 20). The leg offset is the earlier sum of (hit − mid) ÷ (earlier legs + 200).
- **Fills (section 4.2):** expanding window by slate date. Dec 23 and Dec 25 are burn-in (29 tickets); test slates are Dec 26, 27, 28 and 29 (102 tickets). Models are least squares with no intercept on the log maker ratio. Tickets holding any in-play leg are excluded (36 of 167), because CLA-884 showed in-play legs are priced differently.

---

## 3. Outcome side: does ticket structure change survival?

### 3.1 Synthetic tickets from the tracked universe (Dec 3–26)

One-leg-per-player legs in band: NBA props 1,504 (117 games, 18 dates), NCAAB lines 1,472 (707 games, 20 dates), NHL NO points 1,085 (109 games, 15 dates).

| Group | Type | K | Tickets | Leg hit | Leg mid | Survived | Expected, mids | Expected, asks | Adjusted expected | Observed ÷ adjusted (SE) |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA props | IND | 3 | 407 | 92.9% | 90.5 | 328 | 301.6 | 310.4 | 326.1 | 1.006 (0.016) |
| NBA props | IND | 4 | 265 | 92.3% | 90.5 | 193 | 177.6 | 184.5 | 192.1 | 1.005 (0.030) |
| NBA props | IND | 8 | 80 | 91.9% | 90.4 | 42 | 35.7 | 38.6 | 40.6 | 1.033 (0.099) |
| NBA props | SG | 3 | 462 | 92.4% | 90.5 | 363 | 342.5 | 352.4 | 363.8 | 0.998 (0.012) |
| NBA props | SG | 4 | 332 | 92.3% | 90.5 | 238 | 222.2 | 230.8 | 241.1 | 0.987 (0.017) |
| NBA props | SG | 8 | 123 | 92.0% | 90.4 | 60 | 54.9 | 59.2 | 62.9 | 0.954 (0.052) |
| NCAAB lines | IND | 3 | 473 | 91.7% | 91.7 | 364 | 364.2 | 379.6 | 364.6 | 0.998 (0.021) |
| NCAAB lines | IND | 4 | 350 | 91.8% | 91.6 | 249 | 246.6 | 260.5 | 248.4 | 1.002 (0.027) |
| NCAAB lines | IND | 8 | 163 | 91.7% | 91.6 | 81 | 80.6 | 90.1 | 81.6 | 0.993 (0.064) |
| NCAAB lines | SG | 3 | 98 | 92.5% | 91.6 | 79 | 75.4 | 77.9 | 77.6 | 1.018 (0.044) |
| NHL NO points | IND | 3 | 296 | 90.1% | 89.9 | 216 | 214.9 | 221.1 | 216.4 | 0.998 (0.044) |
| NHL NO points | IND | 4 | 203 | 90.4% | 89.9 | 135 | 132.3 | 137.5 | 135.5 | 0.996 (0.055) |
| NHL NO points | IND | 8 | 59 | 91.3% | 89.9 | 27 | 25.2 | 27.4 | 28.5 | 0.947 (0.182) |
| NHL NO points | SG | 3 | 328 | 90.2% | 89.8 | 246 | 237.7 | 244.6 | 241.1 | 1.020 (0.035) |
| NHL NO points | SG | 4 | 232 | 90.3% | 89.8 | 159 | 151.1 | 157.0 | 154.3 | 1.031 (0.051) |
| NHL NO points | SG | 8 | 91 | 90.9% | 89.8 | 48 | 38.6 | 41.6 | 42.6 | 1.127 (0.100) |

Reading the table:

- **Legs in different games fail independently.** All nine IND cells sit between 0.95 and 1.03 of the adjusted expectation, and none is more than 0.4 standard errors from 1. This confirms the CLA-178 result on a universe the placer never touched.
- **Legs in the same game from different players also fail almost independently.** NBA same-game tickets run 0.95–1.00. The eight-leg cell (0.954, SE 0.052) is the weakest and is under one standard error from 1.
- **NHL same-game NO legs lean the other way** (1.02, 1.03, 1.13). They hit together a little more often than the product says, which is what the +0.12 same-team correlation in CLA-642 predicts. A ticket of such legs survives slightly more often, and when one misses more tend to miss. That is an exposure fact, not an accuracy edge, and the largest cell is 1.3 standard errors from 1.
- **The rule does not move leg hit rate.** Leg hit is the same in IND and SG tickets within each group (NBA 91.9–92.9% against 92.0–92.4%; NHL 90.1–91.3% against 90.2–90.9%).

**Paired by date** (mean of survival − expected for IND tickets minus the same for SG tickets, per date):

| Group | K | Paired dates | IND − SG (SE) | Dates positive |
|---|---|---|---|---|
| NBA props | 3 | 14 | +2.2 pp (1.2) | 7 |
| NBA props | 4 | 11 | +0.2 pp (2.1) | 5 |
| NHL NO points | 3 | 15 | −1.4 pp (2.3) | 7 |
| NHL NO points | 4 | 13 | −1.1 pp (3.2) | 8 |
| NCAAB lines | 3 | 16 | −1.2 pp (6.4) | 4 |

No cell reaches two standard errors and the signs disagree across sports.

**Dec 26 fold** (the one date neither CLA-178 nor CLA-211 could grade on the tracker):

| Group | Type | K=3 survived / expected (tickets) | K=4 | K=8 |
|---|---|---|---|---|
| NBA props | IND | 18 / 17.6 (24) | 14 / 14.1 (21) | 5 / 4.0 (9) |
| NBA props | SG | 22 / 21.5 (29) | 14 / 14.0 (21) | 2 / 3.5 (8) |
| NHL NO points | IND | 32 / 27.6 (37) | 21 / 17.0 (25) | 8 / 5.5 (12) |
| NHL NO points | SG | 34 / 30.5 (41) | 25 / 20.3 (30) | 7 / 5.0 (11) |

Expected values here are the plain product of mids. NBA is on the product. NHL ran above it for both ticket types alike, because NHL legs at mid 90¢+ hit 98.7% that night (77 legs, 11 games). One date, both structures: it says nothing about the rule.

### 3.2 Walk-forward at the ticket level

Test dates only. A negative difference means the arm had a lower Brier score than the product of mids.

| Group | Type | K | Test tickets / dates | Brier, mid product | Ask product − mid (t) | Learned factor − mid (t) | Learned leg offset − mid (t) |
|---|---|---|---|---|---|---|---|
| NBA props | IND | 3 | 305 / 10 | 0.1612 | −0.0018 (−1.84) | −0.0026 (−1.31) | −0.0029 (−1.76) |
| NBA props | IND | 4 | 180 / 7 | 0.2052 | −0.0009 (−0.48) | −0.0004 (−0.14) | −0.0009 (−0.40) |
| NBA props | IND | 8 | 32 / 3 | 0.2358 | +0.0023 (0.35) | +0.0064 (0.53) | +0.0058 (0.50) |
| NBA props | SG | 3 | 400 / 14 | 0.1677 | −0.0015 (−1.79) | −0.0017 (−1.84) | −0.0017 (−1.85) |
| NBA props | SG | 4 | 290 / 14 | 0.2074 | −0.0020 (−1.91) | −0.0012 (−1.09) | −0.0013 (−1.00) |
| NBA props | SG | 8 | 109 / 14 | 0.2518 | −0.0017 (−0.81) | +0.0001 (0.08) | +0.0002 (0.08) |
| NCAAB lines | IND | 3 | 345 / 16 | 0.1689 | +0.0014 (1.23) | +0.0005 (1.45) | +0.0004 (1.42) |
| NCAAB lines | IND | 4 | 257 / 15 | 0.2021 | +0.0017 (0.91) | +0.0006 (0.86) | +0.0005 (1.47) |
| NCAAB lines | IND | 8 | 118 / 15 | 0.2436 | +0.0081 (1.85) | +0.0021 (1.44) | +0.0010 (1.84) |
| NCAAB lines | SG | 3 | 80 / 12 | 0.1384 | −0.0014 (−0.85) | +0.0013 (0.56) | +0.0007 (0.51) |
| NHL NO points | IND | 3 | 192 / 11 | 0.1742 | −0.0013 (−1.06) | +0.0046 (1.73) | +0.0029 (1.64) |
| NHL NO points | IND | 4 | 132 / 9 | 0.2062 | −0.0024 (−1.15) | +0.0041 (1.26) | +0.0019 (0.97) |
| NHL NO points | IND | 8 | 24 / 3 | 0.2596 | −0.0125 (−1.45) | +0.0075 (1.48) | −0.0028 (−0.65) |
| NHL NO points | SG | 3 | 222 / 11 | 0.1770 | −0.0010 (−0.74) | +0.0004 (0.38) | +0.0026 (1.78) |
| NHL NO points | SG | 4 | 154 / 11 | 0.2113 | −0.0015 (−0.61) | +0.0009 (0.46) | +0.0033 (1.17) |
| NHL NO points | SG | 8 | 59 / 11 | 0.2713 | −0.0053 (−1.34) | −0.0070 (−1.16) | +0.0023 (0.81) |

- **No learned correction beats the product of mids.** Across 32 learned-arm cells the best t is −1.85, with no correction for the number of looks. The learned arms make NHL and NCAAB worse in 18 of 20 cells.
- **Mid product against ask product is a split decision.** For NCAAB lines the mid product is the calibrated one and the ask product over-forecasts by 4–10%. For NBA props in this window the legs hit 2.0 points above the mid (SE 0.65 by game; 15 of 18 dates), so the mid product under-forecast NBA tickets by 6–9% at three and four legs and the ask product was closer. Against the ask those NBA legs ran +1.1 points (1.7 standard errors), which is not an edge: the ask is the price paid. CLA-781 and CLA-806 saw the same December NBA lean.
- **Same-game tickets need no separate factor.** A learned survival factor for SG tickets is indistinguishable from none in NBA and NHL alike.

### 3.3 What this means for the rule

On outcomes the rule is a statement about independence, and independence holds for different games and, within noise, for different players in the same game. So bullet 2 cannot be defended on outcomes: a same-game leg from a different player is not more likely to sink the ticket than a new-game leg at the same mid. If the maker charges for it, that is a price matter (section 4).

### 3.4 Sixteen independent legs (the Dabble-shaped question)

These are Kalshi-quoted legs, not Dabble lines. The test answers one question: does one-leg-per-game independence still hold at 16 legs across sports?

| Pick rule | K | Tickets / dates | Leg hit | Leg mid | Survived | Expected, mids | Expected, asks | Observed ÷ expected, mids (SE) | Misses 0 / 1 / 2 / 3+ |
|---|---|---|---|---|---|---|---|---|---|
| Any in-band leg per game | 16 | 49 / 19 | 91.6% | 91.2 | 10 | 11.2 | 13.9 | 0.89 (0.28) | 10 / 20 / 13 / 6 |
| Safest in-band leg per game | 16 | 49 / 19 | 94.8% | 94.0 | 20 | 18.3 | 22.7 | 1.09 (0.20) | 20 / 19 / 8 / 2 |
| Safest leg, NBA and NHL only | 16 | 4 / 4 | 96.9% | 95.0 | 3 | 1.8 | 2.1 | 1.70 (0.62) | 3 / 0 / 1 / 0 |
| Any in-band leg per game | 8 | 108 / 20 | 91.2% | 91.2 | 49 | 51.8 | 57.7 | 0.95 (0.09) | 49 / 47 / 8 / 4 |
| Safest in-band leg per game | 8 | 108 / 20 | 94.7% | 94.1 | 72 | 66.2 | 73.6 | 1.09 (0.09) | 72 / 27 / 8 / 1 |
| Safest leg, NBA and NHL only | 8 | 18 / 13 | 95.8% | 94.9 | 13 | 11.8 | 12.9 | 1.10 (0.18) | 13 / 4 / 1 / 0 |

- Sixteen-leg one-per-game sets survive at the product of their mids. There is no hidden cross-sport or slate factor at this length.
- The arithmetic is the whole story. Sixteen legs at a 94.0¢ mean mid survive 37% of the time; at 91.2¢, 23%. Dabble slips after Nov 28 averaged a no-vig leg probability of 0.61 (CLA-727), which puts 16 of 16 at roughly 0.04–0.1%. Independence cannot rescue a slip whose legs are that soft.
- Core non-NCAAB slates rarely have 16 games, so the NBA-and-NHL row has four tickets and proves nothing.

---

## 4. Price side: forward fills, Dec 27–29

167 fills carry a complete ask list and are not top-ups. 131 are fully pregame: 64 from Dec 23–26 ($213.04 staked) and 67 from Dec 27–29 ($258.64 staked).

### 4.1 Fill efficiency by structure and posted multiple (pregame tickets)

"One-per-game" means under 20% of legs are same-game extras; "stacked" is everything else.

| Period | Posted multiple | Structure | Fills | Median legs | Median games | Median `eff` | `eff` range | NCAAB share of legs |
|---|---|---|---|---|---|---|---|---|
| Dec 23–26 | under 25x | stacked | 15 | 15 | 5 | 0.975 | 0.57–1.08 | 0% |
| Dec 23–26 | 25–250x | stacked | 24 | 34.5 | 6 | 0.799 | 0.34–0.98 | 0% |
| Dec 23–26 | 250–1,000x | stacked | 12 | 45 | 7.5 | 0.640 | 0.18–0.86 | 0% |
| Dec 23–26 | 1,000x+ | stacked | 11 | 46 | 5 | 0.283 | 0.12–0.56 | 0% |
| Dec 23–26 | 25–250x | one-per-game | 1 | 20 | 20 | 1.148 | — | 0% (NCAAF bowls) |
| Dec 23–26 | 1,000x+ | one-per-game | 1 | 20 | 20 | 0.389 | — | 0% (NCAAF bowls) |
| **Dec 27–29** | 25–250x | **one-per-game** | 6 | 45 | 45 | **1.104** | 0.96–1.60 | 87% |
| **Dec 27–29** | 25–250x | stacked | 21 | 49 | 12 | **0.745** | 0.37–1.03 | 0% |
| **Dec 27–29** | 250–1,000x | **one-per-game** | 3 | 70 | 59 | **0.984** | 0.95–1.07 | 71% |
| **Dec 27–29** | 250–1,000x | stacked | 16 | 71.5 | 12 | **0.448** | 0.32–1.02 | 0% |
| **Dec 27–29** | 1,000x+ | one-per-game | 4 | 53 | 53 | 0.303 | 0.03–0.77 | 92% |
| **Dec 27–29** | 1,000x+ | stacked | 17 | 88 | 15 | 0.260 | 0.01–0.74 | 4% |

- **Under 1,000x posted, one-per-game tickets were paid the ask product and stacked tickets were not.** Nine forward one-per-game fills ran 0.95–1.60, median 1.07, with up to 81 legs. Stacked tickets in the same bands had medians of 0.745 and 0.448. An `eff` above 1 means the asks were wide, not that the fill was a bargain.
- **Above 1,000x posted, structure stops mattering:** 0.30 against 0.26. Nobody is paid the posted product there.
- **This qualifies CLA-178.** Its edit said full credit holds only under 25x posted. On the Dec 23–26 fills still on disk, 47 of the 49 pregame tickets above 25x were stacked, so posted multiple and stacking could not be told apart. (CLA-178's own fill file is gone, so its mix cannot be checked directly.) With structure separated, full credit reached roughly 1,000x posted for one-per-game tickets.
- **The caveats are heavy.** All nine supporting fills are from Dec 29. Eight are 66–100% NCAAB legs, which the standing order keeps off live tickets. The one clean ticket is 9 NBA game-line legs (`eff` 0.958 at 51x). The only earlier one-per-game ticket under 1,000x was 20 NCAAF bowl legs on Dec 26 (1.148 at 58x).
- **A stacked counterexample exists.** Four Dec 27 tickets built from NBA NO-side legs at 90¢+ (player NO ceilings plus game lines; 49–88 legs over 11 games, so 38–77 same-game extras) filled at 1.009, 0.989 and 1.023 at 119x–538x posted, and 0.655 at 2,853x. Stacking alone cost them nothing.
- **Leg type does not sort the stacked tickets either.** Among tickets where half or more of the legs are same-game extras, those with a quarter or more protected YES legs under 96¢ had median `eff` 0.567 before Dec 27 and 0.629 after. The rest had 0.845 and 0.369. The order flips between periods.

### 4.2 Walk-forward forecast of the maker price

Target: log maker ratio per ticket. Error is the root mean square over the test slates, in log units; 0.10 is roughly a 10% miss on the fill multiple.

| Model (features, no intercept) | Dec 26 (35) | Dec 27 (28) | Dec 28 (15) | Dec 29 (24) | Pooled (102) |
|---|---|---|---|---|---|
| M0: full ask product (the rule as written) | 0.652 | 1.599 | 0.832 | 0.914 | **1.070** |
| M1: legs | 0.462 | 1.220 | 0.556 | 0.796 | 0.823 |
| M2: games, same-game extras | 0.527 | 1.250 | 0.553 | 0.883 | 0.868 |
| M3: leg-class counts (6 classes) | 0.630 | 1.053 | 0.736 | 0.828 | 0.825 |
| M4: classes + same-game extras | 0.606 | 1.112 | 0.877 | 0.810 | 0.856 |
| D: games, SGD, SE | 0.658 | 1.350 | 0.561 | 0.845 | 0.929 |
| **A: legs + long-shot hinge at 250x** | 0.444 | 0.685 | 0.454 | 0.616 | **0.562** |
| B: games, extras, hinge | 0.482 | 0.729 | 0.458 | 0.778 | 0.631 |
| C: games, SGD, SE, hinge | 0.566 | 0.745 | 0.526 | 0.672 | 0.640 |
| E: C with SE split three ways | 0.591 | 0.714 | 0.585 | 0.617 | 0.632 |
| C with the hinge at 25x / at 1,000x | 0.419 / 0.648 | 1.008 / 0.649 | 0.522 / 0.552 | 0.384 / 0.622 | 0.644 / 0.629 |
| F: ln(posted) × ln(legs per game) alone | 0.400 | 1.195 | 0.480 | 0.793 | 0.793 |
| **H: F + hinge** | 0.385 | 0.820 | 0.431 | 0.528 | **0.573** |

The hinge is max(0, ln(posted ÷ 250)). Rows F and H use a lighter ridge (0.01) than the rest (0.5); under it model A scores 0.563.

- **The rule as written is the worst forecast.** Assuming the posted product misses by 1.07 log units; on Dec 27 by 1.6.
- **Two terms do most of the work:** leg count and the long-shot hinge. Model A halves the error.
- **Additive structure counts never help out of sample.** Every model that separates new-game legs from same-game legs as per-leg counts (M2, B, C, D, E) forecasts worse than its counterpart without the split. The reason is in section 4.1: one-per-game tickets appear on the last slate only, so no earlier slate could teach the model their price.
- **The interaction form does better.** CLA-943, written the same morning, enters stacking as ln(posted) × ln(legs per game). On this sample that term plus the hinge (model H) scores 0.573, level with model A, and beats A on three of the four test slates. It loses Dec 27, the slate with tickets posted at 5,000x–38,000x. Alone (model F) it scores 0.793.
- **The hinge was chosen after seeing all six slates.** Its coefficient is refit on earlier slates at each step, but the form and the 250x knot are post hoc. The knot is not pinned down: 25x, 250x and 1,000x give pooled errors of 0.644, 0.640 and 0.629 in model C. CLA-178 had documented the zone effect before the forward slates existed (67–85% at 25–1,000x, 25–47% above), so the idea predates this data; the number does not.
- **The hinge is partly the placer's own doing.** The placer adds legs until the quote reaches its target. Tickets the maker would not credit therefore end with large posted multiples. The hinge describes that outcome; it is not proof of a maker formula.

### 4.3 Coefficients and their stability

Model C on pregame fills (log maker ratio per leg of each kind):

| Fit sample | Fills | New-game leg (G) | Same-game, different player (SGD) | Same player or series (SE) | Hinge |
|---|---|---|---|---|---|
| All, Dec 23–29 | 131 | +0.0083 | −0.0057 | +0.0043 | −0.572 |
| Dec 23–26 | 64 | +0.0086 | −0.0040 | −0.0063 | −0.429 |
| Dec 27–29 | 67 | +0.0089 | −0.0062 | +0.0066 | −0.602 |

Leave one slate out (all-sample fit otherwise):

| Slate left out | Fills removed | G | SGD | G − SGD |
|---|---|---|---|---|
| Dec 23 | 7 | +0.0083 | −0.0069 | +0.0152 |
| Dec 25 | 22 | +0.0082 | −0.0051 | +0.0134 |
| Dec 26 | 35 | +0.0090 | −0.0054 | +0.0144 |
| Dec 27 | 28 | +0.0062 | −0.0055 | +0.0117 |
| Dec 28 | 15 | +0.0091 | −0.0059 | +0.0150 |
| **Dec 29** | 24 | **−0.0028** | −0.0015 | **−0.0013** |

- **Measured same-game cost: about 1.4% of price per leg, not 4–8%.** A new-game leg was priced about 0.8% inside its ask and a same-game different-player leg about 0.6% outside it. The Dec 26 experiment's 92–96% credit is not reproduced on real fills. CLA-178 measured 0.3 points on 25 small fills; this is the same sign on five times the sample.
- **In additive form the whole difference is Dec 29.** Without that slate the gap is −0.1%. Five agreeing rows in the table are not five confirmations; they are the same Dec 29 tickets counted five times.
- **The interaction coefficient does not depend on Dec 29.** Model F's coefficient is −0.068 on all fills, −0.053 on Dec 23–26 and −0.083 on Dec 27–29. Leaving each slate out in turn gives −0.070, −0.068, −0.074, −0.055, −0.070 and −0.067 (the last without Dec 29). At 250x posted and five legs per game that is a log cost of 0.60, or 45% of the payout; at one leg per game it is zero. The Dec 27 NO-side tickets in section 4.1 are the exception this form does not explain.
- **Nested rungs are already absent.** Fills average 0.03 same-player-same-stat extras per ticket. They average 5.7 same-player cross-stat legs, whose coefficient changes sign between periods.
- **Model A, frozen for the shadow record:** log maker ratio = −0.0014 × legs − 0.5474 × hinge (131 fills; in-sample error 0.47 against a spread of 0.82). Fit on Dec 23–26 alone it was −0.0027 and −0.4385; on Dec 27–29 alone, −0.0008 and −0.5889. Its in-sample residual by structure is +0.51 for tickets with no same-game extras (13 fills), +0.18 for light stacking (7) and −0.12 for stacked (111). That +0.51 is the structure effect waiting for a forward test.
- **Model H, logged beside it:** log maker ratio = −0.0219 × ln(posted) × ln(legs per game) − 0.4847 × hinge (all 131 fills; on Dec 23–26 alone −0.0309 and −0.2985).

### 4.4 Cross-check against three sibling passes written the same morning

| Pass | Its finding | How this report lines up |
|---|---|---|
| CLA-943 (GB-145 "Findings") | Twelve one-leg-per-game tickets on Dec 29 filled at the ask product to about 1,700x posted. A stack model fit on Dec 23–26 scores 0.36 forward against 0.49 for the zone curve (71 fills) | Same tickets, same reading, same NCAAB caveat. Its interaction form is stable on every slate here too. On this wider sample (102 fills, no posted cap) it ties model A instead of beating it, because of the Dec 27 long shots |
| CLA-941 (RFQ multiplier experiments) | A frozen size model scores 0.72 on unseen Dec 27–29 fills against 1.26 for full credit. The maker's price carries no information about leg outcomes | Same order here: full credit is the worst forecast (1.07 against 0.56). Its null on leg outcomes matches section 3 |
| CLA-942 (marginal effect of one leg) | Marginal credit for an added leg inside a wave is about 0.60 above 20x posted. Fill rows log re-quote rounds from Dec 29 | Same direction as the hinge here (fill grows with roughly the 0.45 power of posted above 250x; the two use different knots). Its round logs are the first quote data since the experiment, without maker ids |

Three independent passes agree on the price side. For the shadow record, CLA-943's S943-1 should be the candidate fill model and model A the structure-blind baseline it has to beat.

---

## 5. Bucket tables

### 5.1 Tracked universe, one leg per player, Dec 3–26 (quote at tip − 30 min)

| Group | Class | Mid band | Legs | Games | Hit | Mid | Ask | Hit − mid (SE) | Brier, mid | Brier, ask |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA props | NO ceiling | 85–90 | 464 | 117 | 89.0% | 87.3 | 88.2 | +1.7 (1.5) | 0.0981 | 0.0979 |
| NBA props | NO ceiling | 90–95 | 426 | 117 | 94.4% | 92.3 | 93.2 | +2.1 (1.1) | 0.0533 | 0.0530 |
| NBA props | NO ceiling | 95–97 | 184 | 94 | 97.3% | 95.9 | 96.9 | +1.4 (1.2) | 0.0265 | 0.0264 |
| NBA props | YES floor (unprotected series) | 85–90 | 237 | 105 | 89.9% | 87.4 | 88.2 | +2.5 (1.9) | 0.0918 | 0.0914 |
| NBA props | YES floor (unprotected series) | 90–95 | 169 | 92 | 94.7% | 92.1 | 92.9 | +2.6 (1.9) | 0.0506 | 0.0504 |
| NBA props | YES floor (unprotected series) | 95–97 | 24 | 20 | 95.8% | 96.0 | 97.0 | −0.2 (4.1) | 0.0396 | 0.0393 |
| NHL | NO points ceiling | 85–90 | 548 | 109 | 87.4% | 87.5 | 88.3 | −0.1 (1.7) | 0.1099 | 0.1102 |
| NHL | NO points ceiling | 90–95 | 503 | 107 | 92.8% | 92.0 | 92.9 | +0.8 (1.3) | 0.0668 | 0.0667 |
| NHL | NO points ceiling | 95–97 | 33 | 26 | 100% | 95.7 | 97.0 | +4.3 | 0.0019 | 0.0010 |
| NCAAB lines | Total NO (tail) | 85–90 | 137 | 137 | 89.1% | 87.5 | 89.0 | +1.5 (2.7) | 0.0973 | 0.0971 |
| NCAAB lines | Total NO (tail) | 90–95 | 148 | 148 | 93.2% | 91.8 | 93.2 | +1.5 (2.1) | 0.0630 | 0.0629 |
| NCAAB lines | Total NO (tail) | 95–97 | 34 | 34 | 97.1% | 95.8 | 97.5 | +1.3 (2.9) | 0.0286 | 0.0283 |
| NCAAB lines | Total YES (floor) | 85–90 | 143 | 143 | 83.2% | 87.3 | 88.7 | −4.1 (3.1) | 0.1409 | 0.1424 |
| NCAAB lines | Total YES (floor) | 90–95 | 180 | 180 | 92.2% | 91.8 | 93.2 | +0.4 (2.0) | 0.0714 | 0.0714 |
| NCAAB lines | Total YES (floor) | 95–97 | 25 | 25 | 100% | 95.9 | 97.5 | +4.1 | 0.0017 | 0.0007 |
| NCAAB lines | Spread NO (tail) | 85–90 | 144 | 144 | 85.4% | 87.3 | 88.2 | −1.9 (2.9) | 0.1238 | 0.1244 |
| NCAAB lines | Spread NO (tail) | 90–95 | 205 | 205 | 91.2% | 92.7 | 93.9 | −1.5 (2.0) | 0.0805 | 0.0808 |
| NCAAB lines | Spread NO (tail) | 95–97 | 272 | 272 | 98.2% | 96.2 | 97.5 | +2.0 (0.8) | 0.0185 | 0.0183 |

NCAAB moneyline and spread-YES cells hold 20–42 legs each and are in `t3_leg_buckets.jsonl`. The tracker does not follow protected series, so protected floors appear only in section 5.3.

Pooled by group: NBA +1.96 points against the mid (SE 0.65) and +1.10 against the ask (0.65); NCAAB +0.02 (0.75) and −1.24; NHL +0.49 (1.14) and −0.38. The mid and the ask have the same Brier score to the third decimal in every group.

### 5.2 Legs at mid 90¢+ by date fold (tracked universe)

| Group | Dec 3–10 | Dec 11–17 | Dec 18–25 | Dec 26 |
|---|---|---|---|---|
| NBA props: legs, hit, mid, hit − mid (SE) | 225, 94.7%, 93.4, +1.3 (1.3) | 206, 94.7%, 93.2, +1.4 (1.4) | 318, 96.5%, 93.1, +3.5 (1.2) | 54, 90.7%, 92.9, −2.1 (3.7) |
| NHL NO points | 299, 90.6%, 92.1, −1.5 (1.8) | 127, 95.3%, 92.1, +3.2 (2.6) | 33, 97.0%, 92.9, +4.1 (2.7) | 77, 98.7%, 93.0, +5.7 (1.3) |
| NCAAB lines | 420, 94.3%, 93.5, +0.8 (1.1) | 283, 95.8%, 94.0, +1.8 (1.3) | 284, 93.3%, 93.8, −0.5 (1.5) | none |

The folds swing by several points in both directions. Nothing here is a trend.

### 5.3 Placed legs by frozen rule status (unique legs, game dates to Dec 26)

This replicates CLA-211 and CLA-789 on the one placed-leg extract still on disk. It is here for the brief's bucket requirement, not as a new finding.

| Bucket | Rule status | Legs | Games | Hit | Ask | Hit − ask (SE) | Brier |
|---|---|---|---|---|---|---|---|
| Protected floor | `*PROT` YES 96¢+ | 47 | 24 | 100% | 96.4 | +3.6 | 0.0013 |
| Protected floor | `*PROT` YES under 96¢ | 492 | 45 | 84.8% | 90.1 | −5.4 (1.8) | 0.1319 |
| Protected floor | below band (under 85¢) | 208 | 40 | 68.8% | 79.5 | −10.8 (3.9) | 0.2158 |
| Protected floor | 97.5¢+ | 49 | 22 | 100% | 98.6 | +1.5 | 0.0002 |
| NO ceiling | in band | 2,632 | 279 | 91.0% | 90.5 | +0.5 (0.6) | 0.0808 |
| NO ceiling | below band | 954 | 210 | 77.0% | 77.1 | 0.0 (1.6) | 0.1695 |
| NO ceiling | 97.5¢+ | 79 | 24 | 100% | 98.4 | +1.6 | 0.0003 |
| Tail-total NO | in band | 195 | 128 | 92.3% | 89.6 | +2.7 (2.3) | 0.0721 |
| Tail-total NO | below band | 108 | 84 | 74.1% | 79.0 | −5.0 (4.7) | 0.1787 |
| Game line | in band | 696 | 338 | 89.2% | 90.3 | −1.1 (1.5) | 0.0949 |
| Unprotected YES prop | in band | 1,091 | 212 | 90.8% | 90.4 | +0.4 (0.9) | 0.0826 |
| Unprotected YES prop | 97.5¢+ | 24 | 17 | 91.7% | 98.4 | −6.7 (5.6) | 0.0820 |

Tail and line boosters in band, by sport:

| Bucket | Sport | Legs | Games | Hit | Ask | Hit − ask (SE) |
|---|---|---|---|---|---|---|
| Tail-total NO | NBA | 71 | 34 | 95.8% | 89.0 | +6.8 (2.5) |
| Tail-total NO | NHL | 34 | 30 | 91.2% | 90.3 | +0.8 (6.0) |
| Tail-total NO | NCAAB | 84 | 60 | 89.3% | 89.8 | −0.5 (4.1) |
| Tail-total NO | NFL / NCAAF | 5 / 1 | 3 / 1 | 100% | 88.8 / 92.0 | not shown |
| Game line | NBA | 196 | 69 | 90.3% | 89.7 | +0.6 (3.0) |
| Game line | NHL | 68 | 50 | 91.2% | 89.4 | +1.8 (3.7) |
| Game line | NCAAB | 370 | 188 | 88.9% | 90.6 | −1.7 (2.0) |
| Game line | NCAAF | 46 | 22 | 87.0% | 90.8 | −3.8 (4.5) |
| Game line | NFL | 16 | 9 | 81.3% | 91.3 | not shown |

The NBA tail-total row (+6.8, 34 games) is the inner-strike effect CLA-789 already described. It is 71 legs and stays a lead.

Placed legs asked 90–97.5¢, by period:

| Set | To Nov 30 | Dec 1–20 | Dec 21–26 |
|---|---|---|---|
| Admitted by the rule: legs, hit, ask, hit − ask (SE) | 940, 94.3%, 93.2, +1.0 (0.8) | 1,135, 91.5%, 92.3, −0.8 (0.9) | 664, 93.2%, 92.9, +0.3 (1.0) |
| Dropped by the rule (`*PROT` YES under 96¢) | 1 | none | 281, 85.8%, 92.3, −6.6 (2.3) |

Dropping soft protected floors lifts the Dec 21–26 "90%+ set" from 91.0% to 93.2%. That is the only part of the rule family that changes realized accuracy, it was already known, and it rests on six dates.

---

## 6. Corrections to earlier passes

| Earlier statement | Pass-4 finding | Status |
|---|---|---|
| CLA-178: "full multiplier holds only under 25x posted" | Likely confounded with stacking: 47 of the 49 Dec 23–26 pregame tickets above 25x were stacked. One-per-game forward tickets were paid in full to about 1,000x posted | Qualified, tentatively (one slate, NCAAB-heavy) |
| GB-145: same-game legs return 92–96% | No fixed per-leg haircut. The cost scales with posted multiple × ln(legs per game), stable on all six slates. A stacked NBA NO-side ticket set still filled at 0.99–1.02 | Form rejected, direction kept |
| CLA-178 / CLA-211: different-player legs in one game fail independently | Confirmed on the unselected universe: NBA 0.95–1.00, NHL 1.02–1.13 of the adjusted product | Confirmed |
| CLA-642: NHL same-team NO points legs correlate at +0.12 | Same direction at ticket level (1.13 at eight legs, SE 0.10) | Consistent, not significant here |
| "The mid is the leg probability" (many briefs) | Holds for NCAAB lines and NHL. NBA props ran 2.0 points above the mid in Dec 3–26, 1.1 above the ask | Holds, with a December NBA lean that is not tradeable |
| CLA-211: no forward data | Forward price data now exist and were used. Forward outcome data stay sealed | Half closed |

---

## 7. Revised rule (R944)

Labels and forecasts only. No rule below shifts a leg probability.

| Id | Rule | Basis | Kind |
|---|---|---|---|
| K1 | Forecast ticket survival as the product of leg mids at the decision quote. Log the product of asks beside it. Never apply a learned factor or offset | 3.1, 3.2 | Forecast |
| K2 | Treat legs on different players in one game as independent for survival. Keep the NHL cap of two NO points legs per team per ticket as an exposure rule | 3.1; CLA-642 | Exposure |
| K3 | Default to one leg per game when the slate offers enough games. This is a price default, not an accuracy rule | 4.1 | Build default |
| K4 | Forecast the fill before requesting quotes: model A as the structure-blind baseline, model H and CLA-943's S943-1 as candidates. Above 1,000x posted, adding legs buys little payout under any structure | 4.1–4.4 | Forecast |
| K5 | `*PROT` on every YES player prop (standing). A protected YES leg under 96¢ is not counted as a 90%+ leg | 5.3 | Standing + shadow |
| K6 | No second leg on a player or line series already on the ticket | CLA-211; 4.3 | Guard |
| K7 | Band 85–97¢ on the mid, width 5¢ or less | Frozen from CLA-178, CLA-781 | Filter |
| K8 | If a safer ceiling rung is at its exposure cap, switch player. Never take a tighter rung on the same player | Standing | Standing |

Unchanged standing rules: Protected Picks on every Kalshi parlay; no NCAAB legs on live tickets; Dabble slips exactly 16 legs; stakes in dollars.

### 7.1 Feature definitions

```
game(leg)    = second dash-separated field of the ticker (date token + teams)
series(leg)  = first field of the ticker
entity(leg)  = player name if the leg is a player prop, else series(leg)
mid(leg)     = (ask + bid) / 2, defined only when bid > 0
n            = legs on the ticket
G            = distinct game(leg)
E            = distinct (game, entity)
SGD          = E − G            same-game extras on a different player or series
SE           = n − E            extras on a player or series already present
posted       = 1 / product(ask)
hinge        = max(0, ln(posted / 250))
lmk_hat      = −0.0014 × n − 0.5474 × hinge          (model A, frozen 2026-12-30)
lmk_hat_stack = −0.0219 × ln(posted) × ln(n / G) − 0.4847 × hinge   (model H, frozen 2026-12-30)
p_hat        = min(0.9999, product(ask) / exp(lmk_hat))
fill_hat     = 1 / (p_hat × (1 + 0.07 × (1 − p_hat)))
survive_hat  = product(mid)
```

### 7.2 Pseudocode

```
for each candidate ticket, before any quote request:
    hard_block = any YES player prop not in a *PROT series, or any NCAAB leg
    labels     = per-leg {BELOW_BAND, PADDING, WIDE, NO_MID, PROT_YES_UNDER_96}
                 + SAME_ENTITY_EXTRAS if SE > 0
                 + LONGSHOT_ZONE if posted > 1000
    write shadow row (section 8) with G, SGD, SE, posted, survive_hat, fill_hat
after the fill:
    lmk       = ln(product(ask) / price_from(payout / stake))
    lmk_resid = lmk − lmk_hat
after settlement (only for dates Blaine has unsealed):
    survived  = 1 if every leg hit else 0
```

The Python port is `CLA-944_scripts/cla944_rule_shadow.py` (unexecuted; `_self_test` holds nine assertions, including the fee round trip and one Dec 29 fill).

## 8. Shadow record `cla944.rule_wf_shadow.v1`

One JSON line per candidate ticket.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `ticket_id`, `slate_date`, `ts` | string | Identity and build time |
| `n`, `G`, `SGD`, `SE`, `X` | int | Structure counts; `X` = n − G |
| `one_per_game` | bool | `X` = 0 |
| `posted`, `ask_prod`, `mid_prod` | number | Posted multiple, product of asks, product of mids (null if any mid is missing) |
| `lmk_hat`, `fill_mult_hat`, `eff_hat` | number | Frozen model A forecast |
| `lmk_hat_stack` | number | Frozen model H forecast (stacking interaction) |
| `labels` | list | Leg and ticket labels from 7.2 |
| `hard_block` | list | Standing-rule violations; empty on a valid ticket |
| `fill_mult`, `lmk`, `lmk_resid` | number or null | Filled in after the fill |
| `survived` | 0, 1 or null | Filled in after settlement, unsealed dates only |

## 9. Promotion criteria and where each stands

| Id | Test | Pass mark | Standing today |
|---|---|---|---|
| P1 | Structure premium on price: `lmk_resid` of one-per-game tickets minus stacked tickets, core non-NCAAB legs, posted under 1,000x | Positive with slate-clustered t ≥ 3.0 on at least 30 one-per-game fills from at least 5 slates | 2 qualifying fills on 2 slates (20 NCAAF legs on Dec 26, 9 NBA legs on Dec 29). Not met |
| P2 | Forward error of models A and H on new pregame fills, coefficients frozen | Error ≤ 0.60 on at least 100 fills, and lower than M0 and M1 on at least 4 of 5 slates. H or S943-1 replaces A only by beating it on 4 of 5 slates | Zero fills after the freeze. Not started |
| P3 | Survival calibration of rule-compliant placed tickets (K3, K5, K6, K7) against the product of mids | Observed ÷ expected inside 0.90–1.10 on at least 60 tickets and 10 slates | Needs unsealed forward results. Not started |
| P4 | Any accuracy claim for the rule: hit − mid of kept legs minus dropped legs | Forward t ≥ 3.0, counted in the multiple-testing ledger | Four passes, no cell near it. Do not expect this to pass |
| P5 | Maker presence after adding a 99–100¢ leg | Needs a quote collector that stores every maker's quote | Round logs since Dec 29 hold quote counts only (CLA-942); no maker ids. Blocked |

**Kill rules.** Retire K3 as a price default if P1's premium is under +0.05 log units after 30 fills. Retire model A if its forward error exceeds M1's on 3 of 5 slates. Nothing in R944 goes into live tickets, Dabble slips or live code without Blaine's say-so.

**Multiple testing.** This pass took about 195 looks in 11 families (`CLA-944_scripts/multiple_testing_ledger.jsonl`). Nothing was promoted on any of them. The largest uncorrected statistics are NBA legs against the mid (z 3.0, not tradeable; 1.7 against the ask) and the Dec 26 NHL fold (one date).

## 10. Limits

- **One slate carries the forward price result** (sections 4.1, 4.3).
- **Selection in the fills.** Tickets were built by the placer toward payout targets, so posted multiple and leg count are outcomes of the quotes as well as inputs. The fill models describe; they do not identify cause.
- **Fee form.** The 7% fee formula is inferred from fills (CLA-884), not checked against Kalshi's terms. It moves `eff` by a near-constant factor and does not affect comparisons.
- **Hash pick.** Synthetic tickets use one hash-chosen leg per player. A different seed gives different tickets; the 16 cells and three sizes are the robustness check available without Python.
- **No protected legs in the tracked universe.** Section 3 says nothing about protected floors; section 5.3 covers them on placed legs only.
- **Not shown:** NFL, NCAAF and MLB on the outcome side; maker identity; Dabble slips themselves; any result from Dec 27 on.
- **Standard errors** are cluster sums of squares without small-sample correction; with 7–20 date clusters they are somewhat optimistic.

## 11. Files

All under `research/claude_architect/reports/CLA-944_scripts/`.

| File | Rows | What |
|---|---|---|
| `u944.jsonl` | 4,061 | In-band tracked legs, one per player or market per game |
| `tix944.jsonl` | 3,962 | Synthetic IND and SG tickets with leg mids, asks and outcomes |
| `t1_ticket_survival.jsonl` | 16 | Section 3.1, with folds |
| `t2_ticket_wf.jsonl` | 16 | Section 3.2 |
| `t3_leg_buckets.jsonl` | 36 | Sections 5.1, 5.2 |
| `t4_placed_buckets.jsonl` | 20 | Section 5.3 |
| `t5_cross_sport_16.jsonl` | 6 | Section 3.4 |
| `t6_paired_ind_vs_sg.jsonl` | 5 | Section 3.1 paired table |
| `fk944.jsonl`, `fk944b.jsonl` | 167 each | Fill tables: class counts; game, SGD and SE counts |
| `a1_eff_by_structure.jsonl`, `a4_eff_posted_structure.jsonl` | 22, 12 | Section 4.1 |
| `a2_maker_price_wf.jsonl`, `a3_maker_price_entity_wf.jsonl` | 8, 7 | Sections 4.2, 4.3 |
| `a5_leave_one_slate_out.jsonl` | 6 | Section 4.3 |
| `a6_interaction_wf.jsonl` | 7 | Models F and H, sections 4.2–4.3 |
| `cla944_rule_shadow.py` | — | Shadow prototype, unexecuted |
| `multiple_testing_ledger.jsonl` | 11 | Looks taken this pass |
| `README.md` | — | Build notes and jq recipes |
