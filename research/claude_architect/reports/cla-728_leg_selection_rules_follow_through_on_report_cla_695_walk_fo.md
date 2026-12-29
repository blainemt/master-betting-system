# CLA-728: Leg-selection rules, follow-through on CLA-695 (source-status gate walk-forward), pass 2

Claude Architect. December 28, 2026, 08:26 to about 08:50 AM PT. Research, spec and prototype only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database was opened. No outcome for a game dated December 27 or later was opened. The newest outcome used is from December 26. Pool quotes from Dec 26–28 were used for supply counts only.

Tooling: `python3` needs approval in this shell, so every number comes from inline jq. The programs are summarized in `CLA-728_scripts/README.md`. The prototype `CLA-728_scripts/cla728_leg_rules.py` has **not been executed**.

## Executive summary

1. **The RFQ markup scales with the ticket's multiplier, not with its leg count.** On 189 Kalshi combo fills (fair value 10×–1000× at the ask), log(fair ÷ realized) = −0.109 + 0.0039 × legs + 0.076 × ln(fair). The multiplier term has t ≈ 2.3 and the leg term t ≈ 1.3 (date-clustered SEs). Walk-forward, fitted on November and scored on December: a one-parameter "8.45% of the log multiplier" model has test MSE 0.117. CLA-577's 0.0137-per-leg model has 0.174 (paired t 2.34; better on 66% of tickets).
2. **Expected value per dollar falls with every rung, even when every leg is calibrated.** Realized payout ÷ fair payout averages 0.95 under 10×, 0.75–0.83 at 50–250×, 0.70 at 250–500× and 0.61 at 500–1000×. It drops to **0.43 at 1000–3000× and 0.12 above 3000×**, because realized multipliers flatten out at about 600–1,250× (the highest observed was 2,000×). The placer's top rung takes **every** eligible leg (`fast_parlay_placer.py:484-486`, `574`). Those top-rung legs add risk and almost no payout.
3. **Independence, measured on about 5,100 unique placed legs, Dec 1–26:**
   - Props on *different* players in one game: ρ = 0.003–0.022 in all three folds. They are independent.
   - Line + total and prop + non-prop pairs in one game: ≈ 0.
   - Same player: ρ = 0.14 (NO–NO, SE 0.04) and 0.46 (YES–YES, SE 0.09).
   - Two lines in one game: 0.21 (SE 0.08). Two nested totals: 0.43 (SE 0.18).
   - The binding families are therefore player, line-per-game and total-per-game.
4. **Under the standing rules plus those family caps, the 250×, 500× and 1000× rungs cannot be built from current pools.** Across 88 pool snapshots, at an 80¢ floor:
   - median fair value 14.5×, p90 197×, max 289×;
   - a *realized* 100× was reachable in 7 of 88 snapshots, and never at an 85¢ floor.
   - CLA-705's older cap (two non-prop legs per game) is reproduced at 10.2×.
5. **Leg multiplicity carries no edge.** Kept legs on 4 or more tickets ran −1.1 pp vs the ask (SE 2.5) against +1.3 (SE 0.8) for legs on 1–3 tickets. The shared-leg cap is a variance control, and its model-edge exemption has no support.
6. **Dabble:**
   - The Dabble no-vig price `q` is calibrated (+1.8 and +2.6 pp in two chronological folds). The model price `pf` is no better (Brier 0.2330 vs 0.2316).
   - December slips averaged legs of q ≈ 0.59, which gives P(all 16) ≈ 0.02%. November slips averaged 0.79 (2.5%).
   - Same-game NHL "Less" pairs move together (ρ 0.26, SE 0.12).
7. **Verdict:**
   - **Promote nothing.** The multiplier-based markup model, the family caps, the rung-cap rule and the Dabble q-floor are specified as shadow rules.
   - The vetoes (family caps, no all-legs top rung, the 96¢ `*PROT` floor, no one-sided books) only remove legs. They need Blaine's sign-off before they bind in the placer.

---

## 1. What this pass adds

| Earlier | Established | Open item taken here |
|---|---|---|
| CLA-695 | v2 gate is an outcome-validated filter; PASS legs calibrated to the ask; G5 96¢ holds on 3 OOS slates; sub-ticket counterfactual used a **per-leg** RFQ markup exp(−0.0137 n) | Is the markup really per leg? What does that do to rung efficiency? |
| CLA-705 | v3 gate in jq; PASS-only supply median 10× with ≤ 2 non-prop legs per game; 500× only through nested same-game lines | Which per-game cap does the outcome dependence actually justify? Supply under that cap; realized vs fair |
| CLA-715 | Hard blocks hold ~91% of excess misses; copy inflation trap | Do legs repeated across many tickets do worse (exposure)? |
| CLA-088/111/112 | Dabble graded legs; market price beats model | Dabble rules in time order; same-game dependence inside slips |

New:
- (a) An RFQ markup model with a chronological test.
- (b) Payout saturation and its link to the placer's top rung.
- (c) Within-game residual correlation by pair type, in three folds.
- (d) Compliant supply under dependence-justified family caps, in realized-multiplier terms.
- (e) Leg multiplicity and wave exposure.
- (f) Dabble calibration by fold, slip products and in-slip dependence.
- (g) Explicit rules, worked examples, a prototype and a shadow schema.

### 1.1 Relation to sibling leg-rule briefs written the same morning

These briefs were read from the memory index after the analysis, so the results above are independent replications where they overlap.

| Sibling | Its finding | This pass |
|---|---|---|
| CLA-717 / CLA-721 (κ framework) | P(win at M) = M^−κ with κ = Σ ln mid ÷ Σ ln ask; same-player NO–NO r 0.12, YES–YES 0.20, same stat 0.60; teammates ≈ 0; NHL teammates' points NOs r 0.17. Open question: "does the 100x+ RFQ markup scale with leg width?" | Replicates the dependence (different players 0.013; same player 0.14 / 0.46). **New:** line–line 0.21, nested totals 0.43, line + total ≈ 0, all by fold. **Answers part of the open question:** the RFQ markup scales with ln(fair), on top of κ. The two costs multiply: EV per dollar = M^(1−κ) × exp(−markup) |
| CLA-722 | Legs exempted by the model-edge shared-leg rule ran −2.2 pp vs the ask | Agrees: multiplicity is null on kept legs, so drop the exemption (K-X1) |
| CLA-724 | CAP-1: 500×+ unreachable on a one-sport slate | Extends it: 250×+ is unreachable on all 88 multi-sport snapshots in realized terms, and realized 100× is reachable on 7 |
| CLA-727 | Only the PROT < 96¢ and unprotected-YES vetoes add expected wins; reuse carries 71% of slot misses; Dabble q calibrated, post-Nov 28 q 0.61; the Dec 28 08:26 pool fills ~1.8× fair under strict rules | Agrees on Dabble (q 0.59, P(16/16) ≈ 0.02%). Reuse: kept-leg reuse is null here (−1.1, SE 2.5); CLA-727's −4.2 after prot96 includes other blocked legs. Family caps here are independence and exposure rules, not accuracy vetoes, as CLA-727 recommends |

---

## 2. Data and method

| Panel | Source | n | Dates |
|---|---|---|---|
| Combo fills | `CLA-577_scripts/tickets.jsonl` (`px` = fill cost ÷ contracts; `legs[].a` = ask at placement) | 299 tickets with every ask and 0 < px < 1; 189 with 10× < fair < 1000× | Nov 1–Dec 26 |
| Placed legs | `CLA-695_scripts/pl695.jsonl` (v2 decision `dec`, leg class `lc`, outcome `y`) | 11,490 ticket-legs; ≈ 5,100 unique graded legs (0.5 < ask < 0.995 for the dependence pairs) | Dec 1–26 |
| Pools | `CLA-646_scripts/pool_legs.jsonl` | 24,577 legs, 88 snapshots (min ask 0.80; 17% of rows < 85¢) | Dec 26–28 quotes (no outcomes) |
| Dabble | `CLA-088_scripts/legs_u.jsonl` / `legs_all.jsonl` | 962 graded unique legs (565 with no-vig q); 78 sixteen-leg slips | Oct 21–Dec 25 |

Definitions:
- **fair** = Π(1/ask), the posted multiplier.
- **realized** = 1/px.
- **markup** y = ln(fair) − ln(realized).
- **EV ratio** = realized ÷ fair. This equals the expected payout per dollar when every leg is calibrated to its ask, which CLA-695 showed holds for PASS legs (+0.3 pp). If legs are calibrated to the mid instead (CLA-717/721), multiply by exp(Σ ln(mid/ask)). With 1–2¢ books, that is a further 0.5–1% per leg.

Other conventions:
- Correlation ρ is the ratio estimator Σ r_i r_j ÷ Σ √(v_i v_j), with r = y − ask and v = ask × (1 − ask), over within-game pairs of unique legs.
- SEs are clustered by game (dependence) or by date (markup).
- Folds: F1 Dec 1–9, F2 Dec 10–17, F3 Dec 18–26.
- Sports: NBA, NHL, NFL and NCAAF (placed and pool); NCAAB only where it is a blocked comparison class; no MLB in season. No other sport appears.

---

## 3. Results

### 3.1 RFQ markup scales with the multiplier

Median markup by fair band (all 299 tickets):

| Fair band | Tickets | Median legs | Median markup ÷ ln(fair) | Median markup per leg | Median fair | Median realized |
|---|---|---|---|---|---|---|
| < 10× | 17 | 16 | 0.008 | 0.0014 | 4.4× | 4.4× |
| 10–50× | 34 | 24 | 0.043 | 0.0056 | 25.7× | 18.2× |
| 50–100× | 38 | 33 | 0.064 | 0.0117 | 71.6× | 58.8× |
| 100–250× | 53 | 25 | 0.073 | 0.0116 | 150× | 106× |
| 250–500× | 33 | 45 | 0.060 | 0.0084 | 363× | 250× |
| 500–1000× | 31 | 36 | 0.071 | 0.0082 | 692× | 455× |
| 1000×+ | 93 | 39 | 0.154 | 0.0294 | 2,097× | 649× |

The markup per leg swings by a factor of 8 across bands. The markup per unit of log multiplier is stable at 0.06–0.07 from 50× to 1000×.

Regression on 10× < fair < 1000× (N 189, 31 dates, date-clustered SE):

| Term | β | SE | t |
|---|---|---|---|
| intercept | −0.1088 | 0.1713 | −0.6 |
| per leg | 0.0039 | 0.0030 | 1.3 |
| per unit ln(fair) | **0.0757** | 0.0332 | **2.3** |

Within a fair band, tickets with more legs pay somewhat less. At 100–500×, fewer-than-median legs had an EV ratio of 0.878 (44 tickets) against 0.676 for more legs (42 tickets). At 10–100× the figures were 0.818 vs 0.767, and at 500–1000× they were equal (0.616 vs 0.619). So both terms exist, and the multiplier term is the larger.

**Walk-forward** (fit Nov 1–30, 73 tickets; test Dec 1–26, 116 tickets):

| Model | Test MSE | Test mean error |
|---|---|---|
| zero markup | 0.278 | – |
| CLA-577: 0.0137 × legs | 0.174 | −0.097 |
| per leg, fitted (0.0134) | 0.170 | – |
| 3-parameter, fitted on Nov (β = −0.011, 0.0118, 0.0183) | 0.164 | −0.110 |
| **per log multiplier, fitted (0.0845 × ln fair)** | **0.117** | −0.043 |

Paired against the CLA-577 model, the squared-error gain is 0.0566 (date-clustered SE 0.0242, **t 2.34**, 15 test dates), and the new model is better on 66% of tickets. This misses the 3.0 bar, so it is a **shadow pricing rule** for rung targets, not a promotion. It changes no leg probability.

A weak lead: markup also rises with the share of leg pairs that sit in one game. Median markup per log multiplier was 0.054 under 5% same-game pairs (30 tickets), 0.071 at 5–15% (70), 0.051 at 15–35% (13) and 0.109 at 35%+ (8). That fits makers charging for correlation, but n is small (§7).

### 3.2 Payout saturation and the top rung

Realized multiplier by fair band:

| Fair band | Tickets | Realized q10 | Realized median | Realized q90 | Max | Mean EV ratio | Share realizing ≥ the rung |
|---|---|---|---|---|---|---|---|
| < 10× | 17 | – | 4 | – | – | **0.95** | – |
| 10–50× | 35 | – | 18 | – | – | 0.84 | – |
| 50–100× | 37 | – | 59 | – | – | 0.75 | – |
| 100–250× | 53 | – | 106 | – | – | 0.83 (median 0.68) | 64% ≥ 100× |
| 250–500× | 33 | – | 250 | – | – | 0.70 | 52% ≥ 250× |
| 500–1000× | 33 | – | 455 | – | – | 0.61 | 42% ≥ 500× |
| 1000–3000× | 64 | 333 | 625 | 1,250 | 1,582 | **0.43** | 28% ≥ 1000× |
| 3000×+ | 27 | – | 769 | – | 2,000 | **0.12** | 26% ≥ 1000× |

Above about 1,000× fair, the realized multiplier hardly moves: 625× at 1–3k fair, 769× at 3–10k, 833× at 10–100k and 1,250× at 100k+. The observed top payouts are 2,000×, 1,667×, 1,429× and 1,250×, which correspond to prices of 0.0005, 0.0006, 0.0007 and 0.0008 per contract. **Hypothesis (not verified against Kalshi documentation):** RFQ prices move in 0.0001 steps with a practical floor near 0.0005, so 2,000× is a hard ceiling and the 1000× rung is coarse.

Code facts:
- `build_ladder` gives the top rung every eligible leg (`fast_parlay_placer.py:484-486`).
- `build_wave` sets `tgt = None` for the top rung (`:574`), so the top rung never stops.
- `DEFAULT_POSTED_TARGETS = {100: 220, 250: 650, 500: 1600}` (`:60`) has no 1000× entry. The lower targets agree with this pass: §5.4 puts the fair value needed at 154–175 for 100×, 409–462 for 250× and 921–1,047 for 500×, for legs at 85–90¢.

### 3.3 Within-game dependence (independence requirements)

Unique placed legs, Dec 1–26. ρ is computed with game-clustered SE.

| Pair type (same game) | Pairs | Games | ρ (SE) | F1 / F2 / F3 | Rule |
|---|---|---|---|---|---|
| **Different players, props** | 68,038 | 182 | **0.013** (≈ 0.01) | 0.022 / 0.003 / 0.013 | independent; allowed |
| Same player, NO–NO | 1,620 | 122 | 0.137 (0.039) | – | one leg per player |
| Same player, YES–YES | 1,349 | 82 | **0.458** (0.090) | – | one leg per player |
| Same player, all props | 4,784 | 137 | – | −0.002 / 0.101 / **0.182** | one leg per player (rising in F3) |
| Line–line (spread, ML) | 481 | 124 | **0.214** (0.081) | 0.245 / −0.053 / 0.282 | one line per game |
| Game total NO–NO (nested alts) | 99 | 50 | **0.433** (0.179) | – | one total per game |
| Game total + team total, NO | 79 | 11 | 0.087 (0.037) | – | one total per game |
| Line + game total | 1,275 (by fold) | – | ≈ 0 | −0.099 / 0.105 / 0.026 | allowed |
| Prop + non-prop | 15,033 (by fold) | – | ≈ 0 | −0.057 / −0.088 / 0.022 | allowed |
| Line + YES prop | 2,848 | 51 | 0.174 (0.080) | – | allowed, but the team-side YES star floor and its own spread form a script pair; count it toward the game exposure cap |

Two limits on reading this table:
- ρ uses the ask as the price. Miscalibrated (blocked) legs add a small positive bias, about mean residual² ÷ v ≈ 0.007.
- Totals with an open bias give ρ > 1 for YES–YES game totals (1.35, n 256 pairs). Read that as "nested lines co-move completely", not as a coefficient.

**What dependence means for an all-or-nothing ticket.** Positive dependence *raises* P(all legs hit) above the product of the prices. So the reason for the family caps is not that correlated legs make the ticket lose more often. There are three reasons:
- (i) Same-player and nested-line stacks are the legs that fail the price gates: stacked same-player legs ran −3.8 pp (CLA-282), and nested alts sit under G5.
- (ii) Makers appear to charge for same-game concentration (§3.1, weak).
- (iii) They concentrate a wave's dollars on one game outcome.

Different-player props in one game are free of all three.

### 3.4 Compliant supply under the family caps

Filters: pregame; bid ≥ 0.30; width ≤ 8¢; no NCAAB; `*PROT` YES ask ≥ 96¢. Within each family, the safest leg (highest mid) is kept: one per player, one line per game, one total per game.

| Price floor | Snapshots | Median legs | Median `*PROT` legs | Median fair | p90 fair | Max fair | Median realized (model) | Fair ≥ 100× | Realized ≥ 50× | Realized ≥ 100× | Realized ≥ 250× |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 80¢ | 88 | 64 | 11 | 14.5× | 197× | 289× | 10.4× | 23 | 28 | **7** | **0** |
| 85¢ | 88 | 62 | 11 | 13.4× | 77× | 132× | 9.7× | 3 | 4 | 0 | 0 |
| 90¢ | 88 | 56 | 11 | 6.5× | 25× | 40× | 5.1× | 0 | 0 | 0 | 0 |

Under CLA-705's cap (one per player, at most two non-prop legs per game) the 85¢ median reproduces at 10.2× (CLA-705: 10.17×). Allowing one line *and* one total per game, which the dependence data supports, lifts the 85¢ median to 13.4×. A variant with a separate team-total family gives 16.8×, but its team-total/game-total pairs are correlated (ρ 0.09), so it is not recommended.

The eleven `*PROT` YES floors at 96¢ or higher contribute a median of 1.29× (CLA-672/695). The multiplier has to come from lines and totals at 80–92¢.

**Consequence:** in today's pools, the rule set leaves at most one realized 100× ticket per slate, on about 8% of snapshots, and nothing higher. The program's 250×, 500× and 1000× rungs exist only by breaking a family cap, using nested same-game lines, or taking blocked legs. The CLA-695 counterfactual showed that blocked legs are what destroyed realized payout (3% of fair as placed, 96% PASS-only).

### 3.5 Leg multiplicity and wave exposure

Unique legs by the number of distinct tickets carrying them:

| Decision | 1 ticket | 2–3 | 4–7 | 8+ |
|---|---|---|---|---|
| Kept (PASS/U): n, Δ vs ask | 1,596, +1.5 | 750, +1.0 | 228, −0.2 | 54, −6.0 |
| Blocked: n, Δ | 1,635, −2.2 | 597, −4.8 | 243, −4.5 | 67, −8.3 |

Kept legs on 1–3 tickets: +1.3 pp (SE 0.8, 2,382 legs, 170 games). On 4 or more: −1.1 (SE 2.5, 276 legs, 56 games). The difference is about 0.9 SE: **null**.

Wave exposure: on 9 of 20 slates, one leg carried more than 50% of the day's stake. The largest-share leg ranged from 13% to 100% of the day's stake. Those were small slates ($1–$7) except Dec 4 ($7.26, 29 legs on half the stake) and Dec 22 ($3.97, 57 legs).

`SHARED_LEG_CAP = 2` (`fast_parlay_placer.py:81`) exempts any leg with model_p − ask ≥ 0.05 (`:82`, `:564-567`). Model edge is null against the mid (CLA-088, CLA-715 and the CLA-695 PASS offsets), so the exemption re-opens concentration for no measured benefit.

### 3.6 Dabble 16-leg slips

Calibration of the Dabble no-vig price q (565 graded unique legs; SE clustered by event):

| q band | n | Events | Hit % | q % | Δ (SE) |
|---|---|---|---|---|---|
| < 55 | 83 | 30 | 56.6 | 51.4 | +5.2 (4.5) |
| 55–65 | 193 | 90 | 63.2 | 59.8 | +3.4 (3.6) |
| 65–75 | 115 | 91 | 68.7 | 68.3 | +0.4 (4.5) |
| 75–85 | 102 | 72 | 78.4 | 78.8 | −0.4 (4.1) |
| 85+ | 72 | 50 | 93.1 | 90.0 | +3.0 (2.9) |

By side: NBA Less +3.4, NBA More +4.3, NHL Less +0.2, NHL More +5.4. q slightly underprices More legs, but every cell is within 2 SE.

Chronological folds, split at Nov 29:

| Fold | n | Events | Hit | q | Brier q | Brier model `pf` | Brier constant |
|---|---|---|---|---|---|---|---|
| Early (to Nov 28) | 192 | 116 | 82.8 | 81.0 | **0.1292** | 0.1297 | 0.1423 |
| Late (Nov 29–Dec 25) | 373 | 121 | 63.3 | 60.7 | **0.2316** | 0.2330 | 0.2324 |

q is calibrated in both folds and is never beaten by the model. In the late fold, legs priced near 60¢ give q no room to discriminate (Brier 0.2316 vs 0.2324 for a constant).

Slip level (78 sixteen-leg slips, 0 won):
- Mean hits per slip: 9.4.
- 46 slips had q on all 16 legs. Their Σ Π q = 1.52 expected wins, against 0 observed (Poisson P(0) ≈ 0.22, so this is not evidence of miscalibration).
- Median mean q: 0.794 in November (P(all 16) ≈ 2.5%) and **0.59 in December (≈ 0.02%)**.

Dabble accuracy is set by leg selection. The December builds were close to unwinnable by construction.

In-slip same-event pairs (ρ with q as the price):

| Pair | Pairs | Events | ρ (SE) |
|---|---|---|---|
| NHL Less–Less | 128 | 69 | **0.263** (0.122) |
| NHL Less–More | 61 | 21 | 0.102 (0.103) |
| NHL More–More | 33 | 14 | 0.076 (0.147) |
| NBA Less–Less | 77 | 39 | −0.040 (0.119) |
| NBA Less–More | 110 | 20 | −0.083 (0.074) |
| NBA More–More | 48 | 11 | 0.067 (0.104) |

---

## 4. Verdicts

| Item | Evidence | Verdict |
|---|---|---|
| Multiplier-based markup model (0.0845 × ln fair, or the 3-term fit) for rung targets | WF t 2.34, MSE −33% vs per-leg | **Shadow**: use it for planning and shadow rows; re-test at ≥ 30 more December–January fills |
| Top rung takes every leg | EV ratio 0.43 at 1–3k fair, 0.12 at 3k+ | **Veto (needs sign-off)**: the top rung gets a target and stops |
| 1000× rung | Unreachable with compliant independent legs; saturates; EV ≤ 0.55 even with calibrated legs | **Drop it or make it opt-in** on Blaine's explicit request |
| 500× and 250× rungs | 0 of 88 snapshots reach realized 250× under the rules | Build only when supply exists; otherwise **skip the rung** (never pad) |
| One leg per player per ticket | ρ 0.14–0.46; same-player stacks priced −3.8 pp (CLA-282) | **Veto (sign-off)**; the placer has none today (`dedupe_conflicts`, `:406-448`, only removes exact duplicates and boosters) |
| One line per game | ρ 0.21–0.30 | **Veto (sign-off)**; the placer allows one spread per *team* plus ML (`:432-447`) |
| One total per game, either side | ρ 0.43 nested; team/game 0.09 | **Veto (sign-off)**; the placer caps NO totals only (`:430`) |
| Different-player props, line + total, prop + non-prop | ρ ≈ 0 in every fold | **Allowed** |
| Shared-leg cap edge exemption | multiplicity null; model edge null | **Remove the exemption** (sign-off) |
| Dabble leg p = no-vig q | calibrated in both folds; model no better | **Confirm** (already the CLA-088 rule) |
| Dabble q floor / mean-q target | December mean q 0.59 → P(16/16) 0.02% | **Rule** (Blaine places Dabble himself; this is a builder check) |
| NHL Less–Less same-game pairing | ρ 0.26, z 2.2 | **Shadow**; allow up to 2 per game, never a probability boost |

Nothing changes a leg probability. PASS leg p = in-force mid (CLA-695). No live code, live ticket or Dabble slip changes until Blaine says yes.

---

## 5. Leg-selection rules

The rules run in this order. "Ticket" means one Kalshi protected combo. "Wave" means all tickets built from one pool snapshot under one label.

### 5.1 Per-leg vetoes (Kalshi): first failing rule wins

| Code | Rule | Source |
|---|---|---|
| K-G0 | Sport in {NBA, NFL, NHL, NCAAF, MLB}. No NCAAB on live tickets. No soccer, tennis, UFC or anything else | standing orders |
| K-G0 | YES player prop must be a `*PROT` series designated as protected. Protected Picks stay on for every ticket | standing orders; placer `:364-367` |
| K-G0 | No player NO ceilings (`owner_override` only when Blaine asks for one) | standing orders; CLA-705 D12 |
| K-G1 | Pregame only. Phase uses the Odds API commence time; Kalshi `start_utc` only as a flagged fallback (+3 h trap) | CLA-695 G1 −4.7 pp; CLA-649/705 |
| K-G2 | An ask must exist | – |
| K-G3 | One-sided book (bid missing or < 0.30): BLOCK. Never rank or ladder on its ask | CLA-695: 22% hit at 89.5¢ |
| K-G4 | Width ≤ 8¢ (`--max-spread 0.08`) | price integrity |
| K-G5 | `*PROT` YES ask ≥ 96¢. Never lower without Blaine | 100% at 96¢+ (75 unique), −6.9 under |
| K-G6 | Price band 80¢–99¢. ESPN OUT/DOUBTFUL → block; Q_FRESH → confirm | placer `:1063-1064`; CLA-300/370 |

Leg probability for a passing leg: `p_leg = (ask + bid)/2`. No model, steam, news or source-age adjustment.

### 5.2 Family caps (per ticket)

| Code | Family | Cap | If the safest member is unavailable |
|---|---|---|---|
| K-F1 | `P:<game>:<player>`: all props of one player | 1 leg | **Switch player**. Never drop to a tighter rung on the same player |
| K-F2 | `L:<game>`: spread or moneyline, either team | 1 leg | Skip the line; take the game's total or a different game |
| K-F3 | `T:<game>`: game total or team total, either side, any alt | 1 leg | A vetted extreme tail-total NO (CLA-298/305 booster rules) first, then the safest |
| K-F4 | Different-player props in one game | no correlation cap | Exposure cap K-X3 applies |

Inside a family, choose the **safest** (highest mid) member. The multiplier comes from adding families, not from moving to riskier rungs inside a family.

### 5.3 Wave exposure caps (dollars)

| Code | Cap |
|---|---|
| K-X1 | A leg appears on at most 2 tickets per wave (`SHARED_LEG_CAP`), **with no model-edge exemption** |
| K-X2 | Dollars on tickets carrying one leg ≤ 40% of the wave's dollars (not applied to a single-ticket wave) |
| K-X3 | Dollars on tickets carrying any leg of one game ≤ 60% of the wave's dollars when the wave has 2 or more tickets |
| K-X4 | Before placing, check the open tickets for the same slate. A leg already on 2 open tickets counts toward K-X1 |

### 5.4 Rung construction (100×, 250×, 500×, 1000×)

- **K-R1. Target the realized multiplier.** Add families safest-first until `predicted_realized = fair × exp(−(−0.1088 + 0.0039 n + 0.0757 ln fair)) ≥ rung`, then stop. Planning guide (fair value at the ask needed, legs, EV ratio, P(win) if calibrated):

| Leg price | 100× rung | 250× rung | 500× rung | 1000× rung |
|---|---|---|---|---|
| 80¢ | 23 legs, fair 169, EV 0.69, P 0.59% | 27, 414, 0.64, 0.24% | 31, 1,010, 0.59*, 0.10% | 34, 1,972, 0.55*, 0.05% |
| 85¢ | 31, 154, 0.68, 0.65% | 37, 409, 0.61, 0.25% | 42, 921, 0.57, 0.11% | 47, 2,076, 0.52*, 0.05% |
| 88¢ | 40, 166, 0.65, 0.60% | 48, 462, 0.58, 0.22% | 54, 995, 0.54*, 0.10% | 60, 2,143, 0.49*, 0.05% |
| 90¢ | 49, 175, 0.62, 0.57% | 58, 451, 0.56, 0.22% | 66*, 1,047, 0.51, 0.10% | 73*, 2,189, 0.47, 0.05% |
| 96¢ | 133*, 228, 0.44 | 160*, 686, 0.36 | 181*, 1,618, 0.32 | 201*, 3,660, 0.27 |

  \* = outside the fit range (fair > 1000× or legs > 60). Above 1000× the observed saturation (§3.2) makes these numbers optimistic.

- **K-R2. The top rung stops at its target** like every other rung. The top rung never takes every eligible leg.
- **K-R3. Skip a rung that the compliant supply cannot reach.** Do not pad it with blocked legs, a second leg of a family, or legs under 80¢. Report `SKIP_RUNG_NO_SUPPLY`.
- **K-R4. 1000× is opt-in.** Build it only on Blaine's explicit request, and show its predicted EV ratio (≤ 0.55 with calibrated legs; 0.43 observed at 1–3k fair) in the dry-run summary.
- **K-R5. Multiplier efficiency.** At a fixed target, every calibrated leg costs the same win probability per unit of multiplier. A cheaper leg adds more multiplier per unit of markup:
  - an 85¢ leg adds +15.8% realized multiplier for −1.6% EV;
  - a 97¢ leg adds +2.5% for −0.6% EV, which is about 2.4 times the EV cost per unit of multiplier.

  So `*PROT` floors at 96¢ or higher are included for their observed accuracy (CLA-695: 100% vs 97.3¢). If that holds, each one adds about +2.5% EV; if they are only calibrated, eleven of them cost about −6.6% EV. Do not add extra 96–99¢ legs merely to fill a rung.

### 5.5 Dabble 16-leg slip rules

| Code | Rule |
|---|---|
| D-1 | Exactly 16 legs. If a leg fails, replace it with a **different player**, never a tighter line on the same player |
| D-2 | Leg probability = Dabble no-vig q (or a sharp no-vig where one exists). No model adjustment |
| D-3 | Every leg q ≥ 0.75. Slip target mean q ≥ 0.85, so P(16/16) ≈ 7.4% if independent; report Π q on every slip. Below 0.80 mean q (P < 2.8%), tell Blaine the slip is a long shot |
| D-4 | One leg per player. At most 2 legs per game |
| D-5 | Do not mix Less and More in one game. Two NHL Less legs in one game from different players are allowed (ρ 0.26; shadow) |
| D-6 | Pregame only. On NHL slates, finalize after the goalie and injury reports (~2:30 PM PT). Block OUT/DOUBTFUL |
| D-7 | Core 6 sports only. The Kalshi `*PROT` and NCAAB live-ticket rules do not apply on the Dabble path (CLA-705 D11), but the sport list does |

### 5.6 Pre-bet and post-mortem audit fields

For every leg: `family`, `decision`, `reasons`, `mid_anchor`, `p_leg`.

For every ticket: `n_legs`, `fair_x`, `pred_realized_x`, `pred_payout_over_fair`, `inside_fit`, `families`, `family_violations`, `wave_exposure`.

After settlement, compare:
- `realized_x` from the fill against `pred_realized_x` (markup model drift);
- the hit rate of PASS legs against `p_leg` (calibration drift);
- co-misses by family pair (dependence drift).

---

## 6. Worked examples

**A. The best compliant 100× in a real pool** (`pool_20261227T1250.json`, an 80¢ floor, every family). This snapshot reaches 159× fair only by taking all 101 family-safest legs across 31 games (NBA spreads at 98¢, NFL and NBA team totals, 39 `*PROT` floors, NHL spreads at 83–91¢).
- Markup: −0.109 + 0.0039 × 101 + 0.0757 × 5.07 = 0.669, so realized ≈ **81×** and the EV ratio is 0.51.
- At $2.50: P(win) ≈ 0.63%, payout if it wins ≈ $204, expected return ≈ $1.28.
- It **misses** the 100× rung. Under K-R3 the rung is skipped. Under the current builder it would be posted and filled near 81×.

**B. The same win probability with fewer, cheaper legs** (hypothetical; the 85¢ supply in §3.4 does not reach it). Thirty-one family-distinct legs at 85¢ give fair 154× (P(win) 0.65%).
- Markup 0.394, so realized ≈ **104×** and the EV ratio is 0.675.
- At $2.50: payout ≈ $260, expected return ≈ $1.69.
- Same chance of winning as A, 28% more payout. This is K-R5.

**C. The current top rung.** With `tgt = None` the 1000× rung takes the whole pool. Tickets with fair above 3,000× realized a median of 769× and an EV ratio of 0.12. At $2.50, the expected return is ≈ $0.30, because the extra legs lower P(win) faster than the payout grows. Under K-R2 and K-R4 the top rung stops at its target, or is not built.

**D. A capped safer rung.** Nikola Jokić's protected rebound floor (`KXNBAREBPROT-26DEC27INDDEN-DENNJOKIC15-6`, 97¢) is already on 2 tickets in the wave (K-X1). The builder must not take his tighter rebound rung. It moves to a different player's safest floor, for example `KXNBAREBPROT-26DEC27INDDEN-INDOTOPPIN1-2` at 97¢. Same game is fine: different-player props have ρ ≈ 0.01. The DEN–IND team total and the spread remain one family each.

**E. Same-game composition.** For BKN @ NYK on Dec 27:
- Allowed: Brunson assists floor (`*PROT`, 99¢), Anunoby rebounds floor (`*PROT`, 96¢), Randle points floor (`*PROT`, 96¢), one line (`KXNBASPREAD-…-BKN14` NO, 98¢) and one total (`KXNBATEAMTOTAL-…-BKN121` NO, 97¢).
- Not allowed: a second BKN spread or alt total (K-F2, K-F3), or a second Brunson stat (K-F1).
- If the wave has two or more tickets, check K-X3: no more than 60% of the wave's dollars on BKN @ NYK.

**F. A Dabble slip check.** Sixteen legs with q from 0.78 to 0.93 and mean 0.86, at most 2 per game, no player repeated: P(16/16) ≈ 0.86¹⁶ ≈ 9%. The December pattern (mean q 0.59) gives 0.02%, and the builder flags it `BELOW_TARGET_MEAN_Q`. If a leg's player is ruled out after the goalie report, swap in the next-highest-q leg from a different player and game that keeps D-4 and D-5 satisfied. Stay at 16 legs.

---

## 7. Prototype and shadow schema

The prototype is `CLA-728_scripts/cla728_leg_rules.py` (unexecuted). Pseudocode:

```
for leg in pool:
    reasons = leg_checks(leg)                   # K-G0..K-G6
    write leg row (cla728.leg_rules.v1)
passing = [leg for leg if not reasons]
usage = {}
for rung in sorted(ladder):                     # 100, 250 (500/1000 only on request)
    best = safest member of each family, skipping legs with usage >= 2   # K-F1..K-F3, K-X1
    add families safest-first until fair * exp(-(B0 + BN*n + BL*ln fair)) >= rung
    if not reached: decision = SKIP_RUNG_NO_SUPPLY (no padding)
    else: BUILD, update usage
    write ticket row (cla728.ticket_plan.v1)
check K-X2/K-X3 over the wave; write wave row
```

Leg row:
```json
{"schema":"cla728.leg_rules.v1","as_of_utc":"2026-12-29T18:00:00Z","path":"placer",
 "ticker":"KXNBAREBPROT-26DEC29XXXYYY-PLAYER10-6","side":"yes","sport":"NBA","kind":"prot_prop",
 "family":"P:26DEC29XXXYYY:PLAYER","ask":0.97,"bid":0.94,"mid_anchor":0.955,
 "decision":"PASS","reasons":[],"p_leg":0.955,"outcome":null}
```

Ticket row:
```json
{"schema":"cla728.ticket_plan.v1","as_of_utc":"2026-12-29T18:00:00Z","rung":100,"stake":2.5,
 "target_realized_x":100,"reached":true,"n_legs":31,"fair_x":154.0,"pred_realized_x":104.1,
 "pred_payout_over_fair":0.675,"inside_fit":true,"p_win_if_calibrated":0.0065,
 "decision":"BUILD","legs":["KX..."],"families":["L:...","P:...","T:..."],
 "ev_dollars_if_calibrated":1.69,"family_violations":[],"realized_x":null,"won":null}
```

### Promotion criteria

| Item | To promote |
|---|---|
| K-F1–K-F3 family caps, K-R2 (top rung stops), K-X1 without the edge exemption | These only remove legs or tickets. They need Blaine's sign-off on a placer change. Evidence check: over ≥ 10 forward slates, shadow-built tickets' realized ÷ fair ≥ that of the as-built tickets, and the family-pair co-miss rate stays at or below the §3.3 values |
| The markup model as the rung target | ≥ 30 new fills scored out of sample with paired t ≥ 3.0 against the per-leg model and the posted-target dict; a single-contract paper test is not applicable (it is a pricing rule) |
| K-R4 (1000× opt-in) | Blaine's decision; the evidence is §3.2 |
| D-3 q floor and mean-q target | Builder check only; Blaine places Dabble slips |
| NHL Less–Less pairing (D-5) | ≥ 20 forward NHL slates with ρ > 0 at t ≥ 3.0 before it can rank anything |
| Any probability change | not proposed |

---

## 8. Multiple-testing ledger (this report)

| Family | Looks |
|---|---|
| Markup bands and per-leg/per-L medians | 14 |
| Markup regressions (pooled, by band × leg count) | 8 |
| Markup walk-forward models and paired test | 6 |
| Payout saturation bands | 13 |
| Markup vs. same-game share | 4 |
| Within-game dependence classes (pooled) | 30 |
| Dependence by fold | 21 |
| Multiplicity and exposure cells | 30 |
| Supply runs (3 floors × 2 cap definitions, 2 earlier drafts) | 10 |
| Dabble bands, sides, folds, slip, pairs | 18 |
| **Total** | **154** |

No probability or price rule reaches t ≥ 3.0 in walk-forward. The markup model's paired t is 2.34. The strongest dependence z-scores are same-player YES–YES 5.1, same-player NO–NO 3.5 and line–line 2.6. They support the vetoes above but are descriptive correlations, not edges, and they raise no leg probability.

## 9. Limits and what was not verified

- **Markup sample.** 189 tickets (31 dates) in range; fills are the minimum price per ticket across fill rows (CLA-577 P4). Protected and unprotected tickets are pooled, because the ticket file has no protection flag. A protected-only markup could differ, and this is unverified.
- **The 0.0005 price-floor hypothesis** is inferred from observed prices, not from Kalshi rules.
- **Pool supply** comes from Dec 26–28 snapshots (NBA-heavy, some multi-date pools, an 80¢ pool floor). MLB is out of season, and NCAAF has bowls only. Supply on a full NFL Sunday could be larger.
- **Correlations** are computed against the ask on placed (selected) legs. Tracker legs carry no player id, so unselected same-player pairs could not be separated.
- **Dabble.** The table ends Dec 25 and has no Dabble payout schedule, so slip EV in dollars is not computed. The NFL and college Dabble legs are ungraded (CLA-088).
- **Code reads.** The placer line numbers were read on Dec 28 at about 08:40 PT. The file has 1,116 lines and was last modified Dec 26 at 20:45:09 PT, so the numbers held at the time of writing. Other agents edit production files, so re-check them before acting.
- The prototype was not executed.

## 10. Files

- This report.
- `CLA-728_scripts/README.md`: inputs, the programs (P1–P9) and recorded outputs.
- `CLA-728_scripts/cla728_leg_rules.py`: unexecuted prototype (vetoes, family caps, realized-target rung builder, exposure check, Dabble builder, shadow rows).
