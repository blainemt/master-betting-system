# CLA-381 — Leg-selection rules from "D. Picks-site features" (betting-command-center.apps.grok.bot)

Claude Architect, worker 6. Written 2026-12-27, 8:48–9:25 PM PT. Research and spec only: no bets, no RFQs, no production edits, no database opened. Every result uses slates up to **Dec 26** (the Dec 27+ holdout stays sealed). Programs, inputs and golden values are in `research/claude_architect/reports/CLA-381_scripts/README.md`. Python was refused in this runner, so every number comes from inline `jq` (P1–P12). `cla381_leg_rules.py` is a reference port that was **not executed**.

Source heading: `research/discovery/external_models_gap_audit_2026-12-23.md:38-43`. It lists five display ideas with no betting hypothesis:

1. A pick card showing model probability, market probability, edge, grade, thesis and risk flags.
2. Fair price plus worst-acceptable price.
3. An L5/L10/L20 hit-rate "traffic light".
4. A deep link to the exact market.
5. A user-selectable devig mode.

Earlier briefs tested these ideas as display features. CLA-193 ran the walk-forward checks and CLA-283 built the prototype. This brief turns each one into a **rule a leg must pass**, re-tests the rules out of sample, and writes the admission, veto, cap and independence spec for the 100x/250x/500x/1000x Protected combos and the Dabble 16-leg slips.

---

## 1. Summary for Blaine

**What the picks-site ideas become as leg rules:**

| Site feature | Rule it becomes | Status | Key evidence (through Dec 26) |
|---|---|---|---|
| Market probability on the card | **The leg probability is the Kalshi mid**, on quotes no wider than 3c | Keep. Already the anchor | Tight-quote mids are calibrated in every band from 85c to 98c+, in both folds (§3.6) |
| Model probability, edge, grade | **No credit.** A model edge never raises the card probability. A gap of 5 pp or more raises a `MODEL_DISAGREE` flag | Display only | Tracked NBA: 98% of legs sit within ±2 pp of the mid. NCAAB totals: min(model, mid) Brier is worse than the mid (0.0987 vs 0.0965). Placed NCAAB legs with model ≥ mid + 5 pp hit 73.3% against an 86.5% anchor (45 legs) |
| Fair and worst-acceptable price | **Price veto by multiplier waste**: reject a leg whose ask carries waste w > 0.20 over the card probability (w > 0.35 allowed for *PROT 96c+ and tail-total NO boosters) | **New hard rule (spec)** | At fair prices, a ticket returns M^−w̄ dollars per $1. A 1,000x ticket at w̄ 0.20 returns $1.26 on $5; at w̄ 0.09 it returns $2.69 (§3.7) |
| Traffic light (L5/L10/L20) | **Display only.** No veto and no ranking weight | Rejected as a rule (third time) | NBA red light: −0.3 pp then +1.3 pp across folds. The top-16 replay changed 0 hits with the red veto. NCAAB red light −4.9 pp on 207 legs (z ≈ −1.5): shadow lead only, and NCAAB is excluded from live tickets anyway |
| Risk flags | **Hard vetoes**: *PROT YES under 96c, quote wider than 5c, 98c+ filler, standard YES prop where *PROT is required, NCAAB on live tickets, player NO ceilings (standing order) | Keep and enforce in the pre-bet audit | Placed legs that pass every rule: 697 legs hit 91.2% against an 89.6% anchor (+1.6 pp). *PROT YES under 96c: 85.7% against 89.9% (449 legs, −4.1 pp) |
| Deep link to the exact market | **Exact-ticker identity check** (twin `*PROT` ticker, duplicate check by exact id) | Audit rule | Dec 26: 30 standard YES prop legs were logged against a `*PROT` placement ticker (§5, example C) |
| Devig selector | **Kalshi legs: mid only.** Book-derived boosters: proportional devig for favourites at 0.90+ | No change | CLA-193: proportional devig is closest on DraftKings favourites. The Kalshi mid beats every devig arm on tight quotes |

**Three takeaways.**

1. **The site's numbers do not pick better legs than the mid.** Lights, grades and model edge failed again as admission or ranking rules. Every comparison came out within its standard error, or flipped sign between folds.
2. **The leg rules that matter are vetoes plus a price rule.** The legs we actually placed that broke a rule (§3.5) hit 2 to 4 pp below their own price, and the waste rule decides how much of the multiple we keep.
3. **One shadow lead is worth forward testing: tail-total NO boosters on the live sports** (game and team totals, NBA/NHL/NFL). 120 placed legs hit 95.0% against an 87.2% anchor: +7.8 pp, date-clustered z 2.1, game-clustered z 2.9, 9 dates. That is below the t ≥ 3 forward bar, and it agrees with CLA-298 and CLA-364.

Nothing here is promoted. No live behaviour changes until Blaine says yes.

---

## 2. Data and method

| Panel | Source extract (read-only) | Rows used | Dates |
|---|---|---|---|
| Tracked Kalshi legs as cards | `CLA-283_scripts/cards_v2.jsonl` | 14,480 (NBA 14,187, NHL 293) | Dec 3–26 |
| Placed legs as cards | `CLA-283_scripts/cards_ledger.jsonl` | 8,857 ticket-legs → unique legs per test | Dec 1–26 |
| NCAAB tracked totals | `CLA-193_scripts/ncaab_tot_lights.jsonl` | 3,900 at 80–98c with a quote no wider than 2.5c | Dec 3–26 |
| Dabble graded legs | `CLA-283_scripts/in_dabble.jsonl` | 380 with builder `cal_p` (372 in a 16-leg slip) | Oct 21–Dec 25 |

- **Walk-forward.** Fold A covers slates up to Dec 16 and fold B covers Dec 17–26. Every rule was fixed before fold B was read (thresholds come from CLA-193, CLA-283, CLA-296, CLA-363 and CLA-374, all fitted on earlier dates). Dabble splits at its median slate (Nov 29).
- **Metrics.** Hit rate; Δ = hit − card probability, in pp; SE clustered by slate date (game-clustered where stated); Brier score; n. A leg is counted once per test (deduplicated on `leg`).
- **Anchors.** Tracked cards use the tight-quote mid. Every placed-ledger row is ask-only, so its anchor is ask − 1c. That is about 0.5c above a 1c-wide mid, so placed Δ values slightly understate true performance against a mid.
- **Leakage.** Lights use strictly prior games (CLA-193 construction). Model probabilities are the last pre-tip production values. No result from Dec 27 or later was opened.

---

## 3. Results

### 3.1 Traffic light and history (tracked NBA, tight mid 85–97c, width ≤ 5c) — P1, P8

| Light | Fold A n | A hit / mid | A Δ (SE) | Fold B n | B hit / mid | B Δ (SE) |
|---|---|---|---|---|---|---|
| green (5/5, 10/10, L20 ≥ 95%) | 832 | 92.7 / 91.7 | +1.0 (1.0) | 867 | 92.2 / 91.7 | +0.4 (0.7) |
| yellow | 1,507 | 91.6 / 90.1 | +1.5 (1.2) | 1,253 | 90.9 / 90.3 | +0.6 (0.8) |
| red (L10 ≤ 8 or L5 ≤ 3) | 758 | 88.7 / 89.0 | −0.3 (0.8) | 658 | 90.3 / 89.0 | +1.3 (1.2) |
| none (short history) | 102 | 88.2 / 90.3 | −2.1 (2.6) | 68 | 86.8 / 90.8 | −4.0 (2.2) |
| **all** | 3,199 | 91.1 / 90.2 | +0.8 (0.8) | 2,846 | 91.0 / 90.4 | +0.6 (0.5) |

Brier score at the mid: 0.0812 (A) and 0.0807 (B). Red legs are already priced lower (89.0c against 91.7c for green), which is why the raw light looks predictive while the residual does not. **No light veto.**

History depth (P8, 80–98c). For players with a full 10-game window, Δ was −0.0 (4,369) and +0.1 (3,961). Players with 5–9 prior games: −4.7 (134, SE 3.6) and −4.0 (13). Inside that group, standard YES props went 75.6% against 86.9% (45 legs, SE 6.5, **8 players**). Those few players cluster the result, so it becomes a shadow flag (`THIN_HISTORY`), not a veto.

### 3.2 Model edge and grade (no credit) — P1, P3, P4

Tracked NBA: 3,155 of 3,199 (A) and 2,789 of 2,846 (B) legs have |model − mid| < 2 pp, so the production model barely leaves the mid there. The model ≥ mid + 2 pp bucket ("grade B" on the card) went +3.1 (32 legs) in fold A and −7.4 (48 legs, SE 6.2) in fold B, so it flips sign.

Placed legs, 80c+, by model − anchor:

| Group | Bucket | Fold A n, hit / anchor | Fold B n, hit / anchor |
|---|---|---|---|
| NCAAB game lines | model ≥ anchor + 5 pp | 45, 73.3 / 86.5 (Δ −13.1, SE 11.0) | — |
| NCAAB game lines | +2 to +5 pp | 55, 85.5 / 88.5 (−3.1) | — |
| NCAAB game lines | model below anchor by 2+ pp | 107, 89.7 / 89.4 (+0.4) | — |
| *PROT YES | flat (±2 pp) | — | 416, 85.6 / 88.5 (−2.9, SE 2.4) |
| *PROT YES | +2 to +5 pp | — | 19, 78.9 / 86.7 (−7.8) |
| player NO ceiling | +2 to +5 pp | 56, 94.6 / 83.9 | 28, 100 / 86.7 |

NCAAB tracked totals (P4, 80–98c). Model ≥ mid + 5 pp was calibrated to the **mid** in both folds: −0.3 (376 legs) and +1.9 (201 legs). min(model, mid) scored a Brier of 0.0987 against 0.0965 for the mid in A, and 0.1047 against 0.1038 in B.

So a high model edge does not mean the leg will hit. The −13 pp on placed NCAAB legs comes from *selecting* on edge, not from the bucket itself. **Rule: card_p = mid. Never move it up for a model edge.** A gap of 5 pp or more raises `MODEL_DISAGREE` for a human look and earns no credit.

### 3.3 NCAAB two-team light (shadow only; NCAAB is excluded from live tickets) — P4

| Light at the total's side and line | Fold A n, Δ (SE) | Fold B n, Δ (SE) |
|---|---|---|
| red (< 70% of last 10 across both teams) | 166, −4.0 (3.9) | 41, −8.8 (5.1) |
| yellow (70–89%) | 1,521, +1.1 (0.7) | 467, −2.1 (2.5) |
| green (≥ 90%) | 1,156, −1.4 (1.0) | 549, +0.9 (1.2) |

Red pooled: 166 of 207 hits, 80.2% against an 85.1% mid. That is −4.9 pp, SE about 3.3, z about −1.5. It is negative in both folds, but small and well short of the promotion bar. It goes in the shadow as `NCAAB_TOTAL_RED`, research use only.

### 3.4 Quote width (the "fair vs worst price" input) — P6, tracked NBA, ask 85–97c

| Width | Fold A n, hit / mid (Δ) | Fold B n, hit / mid (Δ) |
|---|---|---|
| 1c | 1,914, 89.6 / 89.6 (0.0) | 1,481, 90.0 / 89.8 (+0.2) |
| 2c | 1,001, 90.2 / 90.1 (+0.1) | 975, 91.1 / 89.9 (+1.1) |
| 3c | 366, 91.8 / 89.3 (+2.5) | 397, 89.2 / 89.6 (−0.4) |
| 4–5c | 162, 93.8 / 89.6 (+4.3) | 239, 85.8 / 88.5 (−2.7, SE 3.3) |
| 6–10c | 43, 95.3 / 87.5 | 73, 86.3 / 87.9 |
| 11c+ | 48, 52.1 / 58.6 (ask 92.6) | 30, 56.7 / 67.5 (ask 92.5) |

Mids at 3c or narrower are calibrated and stable. At 4–5c the result swings by 7 pp between folds. At 11c and wider, an ask near 92c sits on legs that hit about 54%: the quote-width trap first found in CLA-125. **Rule: admit at 3c or narrower (tier 1); 4–5c is tier 2, used only if no tier-1 leg fills the slot; veto above 5c.**

### 3.5 Placed legs by first failing rule (pre-bet audit replay) — P11

Every placed unique leg was run through the §4 vetoes in order and grouped by the first rule it fails:

| First failing rule | n | Hit | Anchor (ask − 1c) | Δ (SE) | Fold A Δ | Fold B Δ |
|---|---|---|---|---|---|---|
| **PASS (all rules)** | 697 | **91.2** | 89.6 | **+1.6 (1.1)** | +0.6 (352) | +2.8 (345) |
| V1 player NO ceiling (standing order) | 2,442 | 88.5 | 86.9 | +1.6 (0.8) | +1.2 | +2.1 |
| V2 NCAAB on a live ticket | 634 | 82.3 | 84.3 | −2.0 (1.8) | −1.5 | −4.3 |
| V3 under 85c | 677 | 75.6 | 76.6 | −0.9 (1.8) | +2.6 | −2.6 |
| V4 98c+ filler | 22 | 100 | 98.1 | +1.9 (1.3) | — | +1.9 |
| V5 *PROT YES under 96c | 449 | **85.7** | 89.9 | **−4.1 (2.6)** | — | −4.1 |
| V6 standard YES prop on a *PROT-required date (Dec 21+) | 100 | 87.0 | 89.2 | −2.2 (2.1) | — | −2.2 |

What the table says:

- **V5 is the most costly mistake in the ledger.** A *PROT YES leg priced at 90c that hits 86% adds about 0.05 expected misses per leg. In the 96c+ cells, *PROT YES went 42 of 42 and 22 of 22 (P2). The result matches CLA-296 (−6.1 pp, z −1.9) and CLA-359 (forward z −2.8).
- **V1 is a standing order, not an accuracy rule.** Player NO ceilings at 85–96c hit +1.6 pp above their anchor (2,442 legs, both folds positive). The ban keeps those legs out, so it costs pool capacity without improving hit rate. Blaine's order stands. This is reported so the trade-off is visible.
- **V4 is a value veto, not an accuracy veto.** 98c+ legs hit, but they carry about 0.9 waste each (CLA-374): a 99c ask adds ×1.01 to the multiple and still takes on miss risk.

### 3.6 Calibration of the anchor by band (tight ≤ 3c, all tracked sports) — P10

| Mid band | Fold A n, hit / mid | Fold B n, hit / mid |
|---|---|---|
| 85–89.9 | 1,505, 89.0 / 87.4 | 1,234, 88.5 / 87.5 |
| 90–92.9 | 790, 91.0 / 91.3 | 790, 92.8 / 91.3 |
| 93–95.9 | 583, 94.3 / 94.2 | 582, 94.5 / 94.1 |
| 96–97.9 | 237, 95.4 / 96.6 | 214, 96.7 / 96.6 |
| 98+ | 26, 100 / 98.1 | 12, 100 / 98.1 |

The mid is the leg probability. No band needs a haircut on standard contracts. The 85–89c band runs about 1–1.5 pp above its mid in both folds, consistent with CLA-357's "85–94c band" efficiency finding.

### 3.7 Worst-acceptable price as multiplier waste — P7

Waste of a leg (CLA-374): `w = ln(ask / p) / ln(1 / ask)`. Here p is the card probability. If every leg is fairly priced at p, a ticket at posted multiple M wins with probability M^−(1+w̄) and returns **M^−w̄ dollars per $1**.

Waste when the ask sits 1, 2 or 3 cents above p:

| p | +1c | +2c | +3c | Worst ask at w ≤ 0.10 | w ≤ 0.20 | w ≤ 0.35 |
|---|---|---|---|---|---|---|
| 0.85 | 0.08 | 0.17 | 0.27 | 86 | 87 | 88 |
| 0.88 | 0.10 | 0.21 | 0.36 | 89 | 89 | 90 |
| 0.90 | 0.12 | 0.26 | 0.45 | 90 | 91 | 92 |
| 0.92 | 0.15 | 0.35 | 0.63 | 92 | 93 | 94 |
| 0.94 | 0.21 | 0.52 | 1.03 | 94 | 94 | 95 |
| 0.95 | 0.26 | 0.68 | 1.54 | 95 | 95 | 96 |
| 0.96 | 0.34 | 1.02 | 3.06 | 96 | 96 | 97 |
| 0.97 | 0.51 | 2.03 | — | 97 | 97 | 97 |

Expected dollars back on a **$5** ticket, assuming all legs must hit and posted multiple = product of asks:

| Ladder | ln M (= expected misses at fair) | Legs needed at 88c asks / 92c / 95c | w̄ 0.09 | w̄ 0.20 | w̄ 0.35 | w̄ 0.90 (98c+ fillers) |
|---|---|---|---|---|---|---|
| 100x | 4.61 | 37 / 56 / 90 | $3.30 | $1.99 | $1.00 | $0.08 |
| 250x | 5.52 | 44 / 67 / 108 | $3.04 | $1.66 | $0.72 | $0.03 |
| 500x | 6.21 | 49 / 75 / 122 | $2.86 | $1.44 | $0.57 | $0.02 |
| 1000x | 6.91 | 55 / 83 / 135 | $2.69 | $1.26 | $0.45 | $0.01 |

How to read the two tables:

- **The 85–89c band is where the multiple comes cheapest.** At 1c over the mid it costs w about 0.09. At 94c+, a single cent over fair already costs 0.21–0.51.
- **High-price legs pay only when the ask is the fair cent.** That means a 1c-wide quote with the mid on the half-cent, or a maker fill.
- **P(clean) is 1/M at fair for any mix of prices.** So the levers are waste, calibrated hit rate above the card probability, and independence. Stacking "safer" 96c legs is not one of them.
- Protected Picks insurance terms are not on disk (CLA-296 trap). These are all-hit figures, and the shadow output reports P(at most one miss) next to them.

### 3.8 Top-16 slate replay (the "one-tap add to picks" path) — P9

Tracked NBA, width ≤ 3c, mid 85–97.9c, one leg per player, at most three per game, ranked by mid:

| Variant | Dec 3–16 (11 slates) hits / legs | Dec 17–26 (7 slates) hits / legs |
|---|---|---|
| V0 rank by mid | 117 / 122 (exp 118.0) | 93 / 97 (exp 94.0) |
| V1 + thin-history veto | 118 / 122 | 93 / 97 |
| V2 + red-light veto | 117 / 122 | 93 / 97 |
| V3 both vetoes | 118 / 122 | 93 / 97 |
| V4 cap mids under 96c | 120 / 122 (exp 116.3) | 95 / 97 (exp 92.6) |

The vetoes change at most one hit. V4 did better than its mids (+3.7 and +2.4 hits), but §3.6 shows the 96–97.9c band is calibrated (A −1.2, B +0.1). Read V4 as noise, with one consequence: excluding 96c+ legs costs no accuracy, and it removes the legs whose waste is worst. Most slates did not have 16 tight legs after the caps (9 of 18 slates had fewer).

### 3.9 Game-line boosters and anchors (placed, 80–98c) — P12

| Class | n | Hit / anchor | Δ | SE (date) | SE (game) | Games / dates |
|---|---|---|---|---|---|---|
| **Game or team total NO, NBA/NHL/NFL/NCAAF** | 120 | 95.0 / 87.2 | **+7.8** | 3.7 | 2.7 | 59 / 9 |
| — split at 90c | 79 below / 41 at or above | 93.7 / 84.9 and 97.6 / 91.6 | +8.7 / +6.0 | | | |
| Total NO, NCAAB | 84 | 90.5 / 88.7 | +1.7 | 5.0 | 4.3 | 49 / 5 |
| Total YES (all sports) | 243 | 84.0 / 87.8 | −3.8 | 4.3 | 3.4 | 126 / 11 |
| Spread NO (excluding NCAAB) | 123 | 84.6 / 86.3 | −1.7 | 4.5 | 3.9 | 61 / 10 |
| Moneyline YES (all) | 24 | 83.3 / 86.5 | −3.2 | 9.7 | 7.6 | 24 / 8 |

The tail-total NO booster is the only class with a residual above +5 pp across more than 100 legs. By sport: NBA +7.9 (75 legs), NHL +6.3 (35), NFL 9 of 9. **Shadow lead `TAIL_NO_BOOST`; it earns no live credit until it clears a forward t ≥ 3.** Total YES floors and spread NO show negative point estimates, but none is significant. They earn no credit and stay in the shadow.

### 3.10 Dabble 16-leg slips — P5

| Cut | n | Hit | Builder cal_p | Δ (SE) | Brier |
|---|---|---|---|---|---|
| Legs in a 16-leg slip | 372 | 60.8 | 63.3 | −2.5 (3.5) | 0.2378 |
| Fold A (Oct 21–Nov 28) | 212 | 57.5 | 64.2 | −6.6 (5.5) | 0.2473 |
| Fold B (Nov 29–Dec 25) | 168 | 64.9 | 62.1 | +2.8 (3.9) | 0.2259 |
| Fold B, L10 green (≥ 80%) | 31 | 77.4 | 65.2 | +12.2 (10.4) | 0.1949 |
| Fold B, L10 yellow | 120 | 62.5 | 62.0 | +0.5 (3.0) | 0.2307 |
| Fold B, L10 red | 16 | 62.5 | 56.9 | +5.6 (19.5) | 0.2420 |

Fold A lights are almost all "thin" (182 of 212): the box-score hole from Nov 19 to Dec 1 and the start of the season leave too few prior games. The builder is calibrated within its SE. Lights are not usable as a Dabble rule (CLA-283 showed that blending L10 into the builder raises Brier from 0.2378 to 0.2447). The all-hit probability of a typical slip is 0.633^16 ≈ 0.0007, so Dabble accuracy comes from **picking the 16 highest calibrated probabilities that pass the caps**, nothing else.

---

## 4. The rules (card v3 spec)

### 4.1 Feature definitions

| Field | Definition | Use |
|---|---|---|
| `p_card` | Kalshi mid `(bid + ask)/2` when both sides are quoted and `ask − bid ≤ 0.03`. Tier 2: width 0.04–0.05. Ask-only: `ask − 0.01`, tier 3 (placement only if Blaine overrides) | The only leg probability |
| `width_c` | `round(100 × (ask − bid))` | Veto above 5 |
| `band` | `p_card` cut at 0.85 / 0.90 / 0.93 / 0.96 / 0.98 | Admission and waste |
| `w` | `ln(ask / p_card) / ln(1 / ask)` | Worst-acceptable price |
| `ask_max_c` | Largest whole-cent ask with `w ≤ w_max(class)` (§3.7 table) | Displayed as "worst acceptable" |
| `cls` | `PROT_YES` (series ends `PROT`, side yes), `STD_YES` (player prop yes, standard series), `NO_CEIL` (player prop no), `GAME_YES` / `GAME_NO` (series ends `TOTAL`, `TEAMTOTAL`, `SPREAD`, `GAME`) | Vetoes |
| `prot_twin` | Series + `PROT`, same suffix (CLA-283 check on Dec 26) | Required route for every YES player prop |
| `model_gap` | `model_p − p_card` | `MODEL_DISAGREE` flag at ≥ 0.05 in absolute value; no credit |
| `hist_n` | Player games in the L10 window (`l10[1]`) | `THIN_HISTORY` shadow flag if < 10 |
| `light` | CLA-193 green/yellow/red | Display only |
| `entity` | Player key; for game lines, the game id | Exposure caps |
| `tail_no` | Game or team total, side NO, sport in NBA/NHL/NFL/NCAAF | `TAIL_NO_BOOST` shadow lead |

Classify `*PROT` with `.market | endswith("PROT")` or the series suffix, never a substring test: `WSHIPROTAS62` (Ilya Protas) matches "PROT" (CLA-193 trap). Exclude TOTAL/SPREAD/GAME series before using `stat != null` to call a leg a prop (CLA-283 trap).

### 4.2 Hard vetoes (pre-bet audit BLOCK, in this order)

| Code | Condition | Evidence |
|---|---|---|
| V0 SPORT | sport not in {NBA, NFL, NHL, NCAAB, NCAAF, MLB} | Standing order |
| V1 NO_CEIL | player prop, side NO | Standing order (accuracy cost: none, §3.5) |
| V2 NCAAB_LIVE | NCAAB leg on a live Kalshi ticket (unless Blaine passes `--include-ncaab` himself) | Standing order; placed −2.0 pp |
| V3 PROT_REQUIRED | YES player prop not on its `*PROT` twin. Re-route; if no twin exists, BLOCK | Standing order; V6 −2.2 pp |
| V4 PROT_UNDER_96 | `PROT_YES` with `p_card < 0.96` | −4.1 pp (449); CLA-296 −6.1; CLA-359 z −2.8 |
| V5 WIDE | `width_c > 5`, or no bid and no override | §3.4; CLA-125, CLA-363 |
| V6 BAND | `p_card < 0.85` for props; `< 0.80` for game-line boosters; `p_card ≥ 0.98` for anything | §3.5, §3.7; CLA-374 |
| V7 PRICE | `w > w_max(cls)`, where `w_max` is 0.35 for `PROT_YES` at 96c+ and for `tail_no`, and 0.20 otherwise | §3.7 |
| V8 STALE_OR_STARTED | start time passed, or quote older than the audit snapshot | CLA-073 (GB-145 snapshot included games in play) |
| V9 NHL_GOALIE | NHL leg before confirmed goalies (about 2:30 PM PT) | Standing order |

### 4.3 Ranking within admitted legs

1. Sort by `w` ascending. Ties go to the higher `p_card`, then to classes with a measured positive residual (PASS-set props +1.6, *PROT 96c+). `TAIL_NO_BOOST` gets **no** ranking credit while it is a shadow lead.
2. Never rank by light, grade or model edge.

### 4.4 Exposure caps and independence (per ticket, then per wave)

| Cap | Value | Evidence |
|---|---|---|
| Legs per player per ticket | 1 (one stat, one rung) | Same-entity double misses 3.8x (CLA-362); stacked same-player legs −3.8 pp (CLA-282) |
| Legs per game per ticket | 3 | Cross-game correlation 0 (CLA-087); keeps one bad game from taking out several legs |
| Game-line legs per game per ticket | 2, never two rungs of the same line, never a team-total YES with a game-total NO on the same game unless their joint hit is checked | Line correlation 0.10–0.17 (CLA-374) |
| Tail-total NO boosters per ticket | ≤ 4, each from a different game | CLA-357 booster count rules |
| Same player-rung across the tickets of one wave | ≤ 2 tickets | CLA-293 wave duplicate exposure |
| Same player across all waves on a slate | ≤ 3 tickets | Diversification across tickets |
| **Safer rung capped** | Switch to a different player. Never drop to the tighter rung of the same player | Standing order; CLA-306 |
| Capacity gate | If the capped, admitted pool cannot reach rung M (product of 1/ask), do not build that rung; report it | CLA-374: the Dec 28 8:29 PM pool reached 3.15x |

### 4.5 Ladder recipes (100x / 250x / 500x / 1000x)

Same rules on every rung. The rung changes only the leg count and the waste budget.

| Rung | Target legs (85–93c mix) | Max mean waste w̄ | Expected misses at fair | Build only if |
|---|---|---|---|---|
| 100x | 35–45 | 0.15 | 4.6 | Pool reaches 100x after caps |
| 250x | 42–55 | 0.13 | 5.5 | Pool reaches 250x after caps and the 100x rung is built |
| 500x | 48–62 | 0.12 | 6.2 | Same, with 500x |
| 1000x | 53–70 | 0.10 | 6.9 | Same, with 1000x |

The w̄ budgets tighten on bigger rungs because each extra 0.01 of w̄ removes `M^−0.01` of value, which bites harder at large M. Build rungs as nested supersets of the smaller rung only if the caps still hold. Otherwise vary the players, per the runbook.

### 4.6 Dabble 16

1. Exactly 16 legs, core sports only. NHL legs only after goalie reports (about 2:30 PM PT).
2. Rank by builder `cal_p` (calibrated within SE, §3.10). No light gate and no model-edge credit.
3. One leg per player; at most 3 legs per game. No sport-mix rule (cross-game correlation 0).
4. If two candidate rungs of one player compete, keep the safer rung. If that player is capped, switch players.
5. Show P(16/16) = Π cal_p and P(≥ 15/16) on the slip card. Blaine places the slip himself.

---

## 5. Worked examples (Dec 26 placed legs; pre-bet fields only)

**A. Tail-total NO booster, admitted as a leg.** `KXNBATOTAL-26DEC26DETCHI-245` NO, ask 0.94, anchor 0.93 (ask-only, so tier 3 and admission needs a bid in a live build). w = ln(0.94/0.93)/ln(1/0.94) = **0.173**. That is inside both the general 0.20 cap and the 0.35 booster cap, so the leg is admissible. Flags: `TAIL_NO_BOOST` (shadow, no credit).

**B. Same-game game-line pile-up, cap fires.** The same ledger has `KXNBATEAMTOTAL-26DEC26DETCHI-CHI100` YES (0.94) and `…-DET111` YES (0.94). Together with A, that is three game-line legs on DET–CHI, and both team-total floors push toward the game total that A bets against (111 + 100 = 211, which is below 245, so A and the team floors are not contradictory but they are correlated through pace). Rule §4.4 allows at most 2 game-line legs per game. Keep A and the higher-`p_card` team floor, and drop the other.

**C. Standard YES on a protected date, re-route and then veto.** `KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1` YES at 0.94 (standard series), placement ticker `KXNBA3PTPROT-…-ORLTDASILVA23-1`.
- V3 re-routes it to the `*PROT` twin.
- V4 then blocks it, because the twin at about 93c is under 96c.
- The same player's `…-2` rung (0.76) is also in the set. It is the tighter rung, and V6 (band) blocks it anyway. Per the standing order, the fix is **another player**, not the 2+ rung.

**D. *PROT at 99c, value veto.** `KXNBAREBPROT-26DEC26INDUTA-INDKOUBRE10-2` YES, ask 1.00. It adds ×1.00 to the multiple and still carries miss risk. V6 (≥ 0.98) blocks it. Expected cost if kept: zero multiple gained and about 1% added ticket death.

**E. *PROT in the 70s, double veto.** `KXNBAASTPROT-26DEC26MEMLAC-MEMCSPENCER24-8` YES at 0.71. V4 and V6 both block it. In this ledger, *PROT YES below 80c hit 64.9% against a 74.8% anchor (57 legs).

**F. Player NO ceiling, standing order.** `KXNBAPTS-26DEC26DETCHI-DETPREED7-20` NO at 0.94. V1 blocks it. The data would admit it (ceilings +1.6 pp), but the order is Blaine's.

**G. 100x ticket economics, fully worked.** Take 37 admitted legs at a mean mid of 0.87, each with a 0.88 ask. The multiple is 0.88^−37 ≈ 113x. P(clean) at the mids is 0.87^37 ≈ 0.0058, so a $5 ticket returns about 113 × 0.0058 × $5 ≈ **$3.3** (matches M^−w̄ at w̄ 0.089). Now build the same 100x from legs at mid 0.91 with ask 0.93. Each leg has w = ln(0.93/0.91)/ln(1/0.93) = 0.30, which fails V7. Reaching 100x takes 64 legs, and the value per $1 falls to 100^−0.30 ≈ 0.25, or **$1.26** on $5. **The 85–89c 1c-wide legs are the efficient core.**

---

## 6. Shadow output schema

One JSON line per candidate leg, `cla381.leg_card.v3`:

```json
{"schema":"cla381.leg_card.v3","shadow_only":true,"asof_utc":"2026-12-28T22:05:00Z","slate":"2026-12-28",
 "venue":"kalshi","sport":"nba","game":"26DEC28XXXYYY","ticker":"KXNBAREBPROT-...","side":"yes","cls":"PROT_YES",
 "entity":"playerkey","bid":0.96,"ask":0.97,"width_c":1,"quote_tier":1,"p_card":0.965,"p_src":"kalshi_mid",
 "model_p":0.951,"model_gap":-0.014,"light":"green","hist_n":10,"band":"96",
 "w":0.17,"w_max":0.35,"ask_max_c":97,"prot_twin":"KXNBAREBPROT-...","twin_ok":true,
 "vetoes":[],"flags":[],"admit":true,"rank_key":[0.17,-0.965],"result":null}
```

One line per proposed ticket, `cla381.ticket_audit.v1`:

```json
{"schema":"cla381.ticket_audit.v1","shadow_only":true,"asof_utc":"...","label":"D28-W1","rung":100,
 "legs":37,"posted_multiple":null,"fair_multiple":113.2,"w_bar":0.089,"p_clean_mid":0.0058,"p_le1_miss_mid":0.036,
 "value_per_usd_mid":0.66,"stake_usd":5.00,"exp_return_usd":3.30,
 "caps":{"max_legs_per_player":1,"max_legs_per_game":3,"max_lines_per_game":2,"max_tail_no":4},
 "cap_breaches":[],"veto_hits":{"V4":0,"V5":0},"dup_exact_ids":[],"shadow_flags":{"TAIL_NO_BOOST":3,"THIN_HISTORY":1,"MODEL_DISAGREE":0},
 "verdict":"PASS"}
```

Dabble, `cla381.dabble16.v1`: the 16 `leg_card` ids with `cal_p`, `p_all16`, `p_ge15`, per-game counts and the cap check. Post-mortem rows add `result` only after the holdout is released. They feed a per-class CUSUM (Δ cumulated by class, alarm at −2 SE) for `PASS`, `PROT_YES_96`, `TAIL_NO`, `GAME_YES`.

---

## 7. Pseudocode (reference port: `CLA-381_scripts/cla381_leg_rules.py`, not executed)

```
admit(card):
  if card.sport not in CORE6:                      veto V0
  if prop(card) and card.side == "no":             veto V1
  if card.sport == "ncaab" and live:               veto V2
  if prop(card) and card.side == "yes" and not prot(card):
      card = twin(card) or veto V3
  p = mid if both sides and width <= 5 else (ask - 0.01 if override else veto V5)
  if prot(card) and p < 0.96:                      veto V4
  if p >= 0.98 or p < (0.80 if game_line else 0.85): veto V6
  w = ln(ask/p) / ln(1/ask)
  if w > (0.35 if (prot96 or tail_no) else 0.20): veto V7
  flags: MODEL_DISAGREE |model-p|>=.05; THIN_HISTORY hist_n<10; TAIL_NO_BOOST; NCAAB_TOTAL_RED
  return admitted, key=(w, -p)

build(rung M, pool):
  legs = []; mult = 1
  for c in sorted(admitted(pool), key):
      if caps_ok(legs + [c]) and mult < M:  legs.append(c); mult *= 1/c.ask
  if mult < M: return CAPACITY_FAIL
  if mean(w) > wbar_max[M]: return WASTE_FAIL
  return ticket(legs), audit row
```

---

## 8. Promotion criteria and multiple-testing ledger

**Tested versions this brief (count them all):** 15. They are: NBA light veto; NBA light ranking (top-16); NBA thin-history veto; red+thin top-16; cap-96 top-16; NBA model-edge veto; placed model-edge veto (7 groups counted as 1 family); min(model, mid) anchor on NCAAB; NCAAB red light; width tier cut at 3c; width veto above 5c; Dabble L10 gate; Dabble band; tail-total NO credit; total YES / spread NO no-credit.

| Item | Status | Promotion bar |
|---|---|---|
| Vetoes V0–V3, V9 | Standing orders: already in force | — |
| V4 *PROT under 96c, V5 width > 5c, V6 98c+ | Backed by several briefs. Ask Blaine to make these audit BLOCKs | Blaine's yes |
| V7 price-waste cap | New spec | Paper: replay ≥ 20 slates of proposed tickets. Value per $1 at the mid must rise against the current build with no fall in P(clean) per dollar; Blaine's yes |
| `TAIL_NO_BOOST` credit | Shadow lead, z 2.1 (date) / 2.9 (game) | Forward single-contract paper test on unopened slates: date-clustered t ≥ 3.0, both halves positive, ≥ 150 legs; Blaine's yes. At the current rate that is roughly 10 more slates |
| `THIN_HISTORY`, `NCAAB_TOTAL_RED`, `MODEL_DISAGREE` | Shadow flags | Same forward bar; until then display only |
| Lights, grades, model edge as rules | Rejected (third brief) | Do not re-test without a new mechanism |

Holdout: Dec 27 and later stays sealed. The first forward look at any lead above happens only when Blaine releases it.

---

## 9. Limitations

- Placed-ledger anchors are ask − 1c (no bids logged), so placed Δ values sit about 0.5c low against a true mid. This affects absolute levels, not the class comparisons.
- *PROT YES exists only from Dec 21, so V4's evidence is all fold B (but it matches the earlier briefs listed in §3.5).
- Tracked cards are almost all NBA. NFL, NCAAF and MLB leg classes rest on small placed samples (MLB is out of season), and the rules carry over by class, not by sport-specific evidence.
- Protected Picks payout terms are not on disk. Ticket value is reported both all-hit and at most one miss.
- The posted Kalshi combo multiple comes from an RFQ and can sit below the product of asks. The waste figures are a ceiling on value, not a promise.

## 10. What changes nothing today

No code, model, pool, ticket or daemon was touched. These rules are a spec for the pre-bet audit and a shadow writer, to be reviewed by Blaine.
