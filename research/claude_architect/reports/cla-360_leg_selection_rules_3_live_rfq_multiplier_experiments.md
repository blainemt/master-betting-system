# CLA-360 — Leg-selection rules: live RFQ multiplier experiments (GB-145 §3)

Worker 2, Dec 27, 2026, 7:52–8:30 PM PT. Reference input: `research/discovery/all_sport_booster_universe.md` §3. Builds on CLA-076, CLA-080, CLA-175–177, CLA-265 and CLA-311.
Scope: NBA, NFL, NHL, NCAAB, NCAAF and MLB only. This is research and spec work. I placed no bet, sent no RFQ, opened no database and edited no production code. Leg outcomes come only from games before Dec 27. Dec 27 tickets contribute **prices only**: posted multiple, fill multiple and leg quotes.

All analysis ran as inline `jq`. `python3` was refused in this session, so the Python in §9 is a reference transcription that has **not been executed**. Programs and extracts are in `CLA-360_scripts/` (see its `README.md`).

---

## 1. Summary

The GB-145 RFQ experiment was one evening, one base ticket and 40 RFQs. Since then the live placer has run **105 priced combo tickets with full leg arrays** (Dec 23–27), mostly as ladders: 50x → 100x → 250x → 500x → 1,000x, built within a few minutes of each other. Each step up a ladder is a natural "add a block of legs" RFQ experiment. Twenty-eight of these tickets are from Dec 27, after every fit in earlier briefs, so they are a clean forward test of the pricing.

| # | Finding | Evidence | Rule it supports |
|---|---|---|---|
| 1 | **Marginal credit falls with ticket size.** An added block of legs returns 90% of its posted log-multiple below 300x, 73% at 300–1,000x, 61% at 1,000–3,000x and 27% above 3,000x. | 61 ladder steps, 4 dates (§4.1) | Leg budget per rung (R7) |
| 2 | **Credit is set by the wave (maker state at that moment), not by leg class.** Leg-class credit coefficients are all 0.88–0.99 and do not survive walk-forward (test error 0.53 against 0.34 for the plain product). On Dec 27 two NBA ladders built 5 minutes apart got very different credit, and a PROT-heavy ladder an hour later got near-full credit. | 86 tickets; Dec 27 waves (§4.2) | No leg-class credit rule; price each rung off the wave's previous fill (R8) |
| 3 | **Price the next rung off the wave's last fill.** Predicting each rung as "previous fill + bucket credit × added log-multiple" cut Dec 27 error to 0.263 log units, against 0.386 for the CLA-265 frozen curve. | 22 Dec 27 ladder steps, forward (§4.3) | Pre-bet payout display, stop rule (R8) |
| 4 | **Ladders hit a quote cap, and capped rungs are strictly dominated.** In the 12:21–12:35 PM wave every ticket posted at 3,000–38,000x filled at 500–625x (best NO bid 0.9980–0.9984). Three 1,000x tickets paid the same as their 500x sibling or less, while adding 8–12 legs that cut survival by a factor of 4 to 12. | §4.4 | `DOMINATED_RUNG` veto (R9) |
| 5 | ***PROT YES floors under 96c under-hit their ask by 5–9 pp; at 96c and above all 93 placed legs hit.*** | 796 unique placed *PROT YES legs, Sep–Dec 26 (§5.1) | `PROT_SUB96` veto for the 90% tier (R3) |
| 6 | **Legs first added at the fourth rung or later hit 1.4 pp below `p_hit` and 3.3 pp below ask. *PROT legs used only to extend a ladder hit 83.6% against an ask of 90.0%.** Core legs are calibrated. | 1,956 graded ladder legs, Dec 23–26 (§5.2) | Extension legs carry the same floor as core legs (R4) |
| 7 | **Rank eligible legs by κ = ln(ask)/ln(p_hit), not by p_hit.** Ranking by hit probability makes each leg likelier to hit but the ticket less likely to cash, because it needs about twice as many legs to reach the rung. At 100x posted, κ-ranked builds averaged 34 legs and 4.15 realised misses (4.68 expected). p_hit-ranked builds averaged 85 legs and 7.4 misses (5.47 expected). Selected legs were calibrated to the mid under both rankings. | Tracker panel, 18 dates, Dec 3–25 (§5.3) | Ranking rule (R6) |
| 8 | **On the Dec 27 11:57 AM pool the strict 90% rules reach only about 28x.** With a floor of 85% they reach 100x (82 legs, survival 0.31%). Reaching 250x–1,000x needs *PROT floors between 89c and 96c, the class finding 5 says is overpriced. | §7 | Owner trade-off (§8) |

**Bottom line for Blaine.** With the current boards, a protected ticket at 250x or more cannot be built only from legs that hit their quoted probability. Something has to give: the probability floor, the *PROT-under-96c veto, or the rung. Under these rules a 100x ticket from the Dec 27 pool would have cashed about 3 times as often as the 100x tickets that were placed (0.35% against 0.10–0.14% survival at `p_hit`). The extra legs on capped 1,000x tickets were pure loss.

None of this is promoted. Every rule is shadow or warn-only until the criteria in §10 are met.

---

## 2. Data

| Source | Rows used | Use |
|---|---|---|
| `data/real_kalshi_combos.jsonl`, rows with `posted_mult` and a leg array | 105 tickets (Dec 23: 17, Dec 25: 25, Dec 26: 35, Dec 27: 28) | Pricing: credit, caps, forward test. **No outcome fields read.** |
| `CLA-175_scripts/tl.jsonl` | 18,202 ticket-leg rows, Sep 23 – Dec 26; unique legs by `ticker:side` | Leg hit rate by class and ask band |
| `CLA-182_scripts/panel.jsonl` | 31,103 tracked legs with bid, ask and result, Dec 3–25 | Ranking backtest |
| `data/prewarm_pool/pool_20261227T1157.json` | 560 quoted legs (NBA, NFL, NHL, NCAAF) | Shadow output and worked examples |

- **p_hit.** Mid; ask − 1c if there is no bid; *PROT YES below 96c is `min(mid, ask − 0.04)` (CLA-265 rule). For *PROT YES at 96c and above I use the mid, because the placed record shows no shortfall there (§5.1).
- **Standard errors** are clustered by date. With 3 to 30 dates per cell they are rough; I say so where it matters.
- **Leakage.** The credit schedule used for rung lengths in §5.3 was fitted on Dec 23–26 fills, which post-date the Dec 3–25 legs it is applied to. It affects only how many legs a build takes, not which legs are chosen or how they are scored, and no leg outcome enters any fitted parameter. The Dec 27 pricing tests use only fits from earlier dates.
- **Not available.** Maker identities on fills (quote ids are mostly random UUIDs; one maker family with ids `e764007c-b306-4d00-8000-…` is visible). Bids for Dec 23 tickets. A phase or start time on the D26LATE legs (CLA-265 established that those were in play, so they are excluded from the credit fits).

---

## 3. Definitions

| Symbol / field | Definition |
|---|---|
| `u_leg` | −ln(ask): the leg's contribution to the posted log-multiple |
| `s_leg` | −ln(p_hit): its survival cost |
| `κ` (kappa) | u_leg / s_leg = ln(ask)/ln(p_hit). The share of the leg's survival cost that comes back as posted multiple. A tight 91/90 leg scores 0.945; a 96/93 *PROT anchor scores 0.72 |
| `u`, `q` | Ticket ln(posted), ln(fill multiple) (gross, 1 / YES price) |
| credit of a block | Δq / Δu between consecutive rungs of one wave |
| wave | Tickets placed together from one tag stem (for example `D27_PROT_A_*`), sorted by posted multiple |
| `S` | Σ s_leg; survival = exp(−S); expected misses = Σ(1 − p_hit) |
| EV per $ | fill × exp(−S) (fee excluded) |
| unit | Player legs: game + player. Game legs: game + market family + team. One leg per unit |

---

## 4. Pricing results (multiplier side)

### 4.1 Marginal credit by ladder step

Sixty-one consecutive rung pairs, excluding the in-play D26LATE wave and the bowl moneyline tickets. Bucket = posted multiple of the upper rung.

| Upper rung posted | Steps | Dates | Legs added | Pooled credit | Survival cost per unit posted (`Σds/Σdu`) | Mean ΔlnEV | Steps with EV down |
|---|---|---|---|---|---|---|---|
| Below 300x | 23 | 4 | 133 | **90%** | 1.22 | −0.24 | 20 of 23 |
| 300–1,000x | 17 | 4 | 230 | **73%** | 1.35 | −0.56 | 16 of 17 |
| 1,000–3,000x | 10 | 4 | 70 | **61%** | 1.33 | −0.71 | 10 of 10 |
| Above 3,000x | 11 | 3 | 141 | **27%** | 1.29 | −1.76 | 11 of 11 |

By date, the 300–1,000x bucket ran 81% (Dec 23), 64% (Dec 25), 81% (Dec 26) and 73% (Dec 27). Above 3,000x: 45%, 40%, 20%.

- Every unit of posted log-multiple added costs 1.2–1.35 units of log-survival at `p_hit` (each leg pays its half-spread, and the *PROT haircut). So climbing the ladder always lowers expected value per dollar. That is expected with no leg edge, and it is the price of the rung Blaine asks for. The rules below make each rung as cheap as possible; they do not make it positive.
- Above 3,000x posted an added leg returns about a quarter of its multiple. A leg that costs 7% survival returns about 2% of payout.

### 4.2 Is credit a property of the leg class?

Fit `q = β_prot·U_prot + β_noP·U_noP + β_noG·U_noG + β_yes·U_yes − γ·max(0, u − ln 300)` on 86 pre-game tickets below 3,000x (no intercept; solved by Gauss–Seidel on the normal equations).

| | β *PROT YES | β player NO | β game NO | β other YES | γ (above 300x) |
|---|---|---|---|---|---|
| All dates (n 86) | 0.927 | 0.946 | 0.994 | 0.883 | 0.231 |
| Dec 23–26 only (n 65) | 0.946 | 0.952 | 0.697 | 0.930 | 0.434 |

Forward on Dec 27 (n 21): mean absolute error 0.528 with the fitted model against 0.335 for the plain product, with a bias of +0.52 (Dec 27 filled higher than the fit predicted). The class coefficients are close to one another and unstable. **There is no leg-class credit rule to write.**

The Dec 27 waves show why. The four NBA ladders below were built from the same slate:

| Wave (time PT) | Leg mix | Rung | Legs | Posted | Fill | Fill ÷ posted |
|---|---|---|---|---|---|---|
| `D27_NBA_NO90` (1:39) | player and game NO only | 100X / 250X / 500X / 1000X | 49 / 59 / 73 / 88 | 119 / 295 / 538 / 2,853 | 128 / 313 / 588 / 2,000 | 1.08 / 1.06 / 1.09 / 0.70 |
| `D27_NBA_YES90` (1:44) | *PROT YES + game YES | same | 77 / 97 / 110 / 129 | 177 / 886 / 1,787 / 6,167 | 143 / 333 / 625 / 1,111 | 0.81 / 0.38 / 0.35 / 0.18 |
| `D27_PM_PROT` (2:42) | *PROT YES 62–79%, NBA/NFL/NHL | 100X / 250X / 500X / 1000X | 58 / 72 / 103 / 114 | 159 / 368 / 695 / 1,587 | 141 / 345 / 667 / 1,250 | 0.89 / 0.94 / 0.96 / 0.79 |
| `D27_PROT_C90` (12:27) | *PROT YES 67–87% | 100X / 250X / 500X / 1000X | 57 / 77 / 116 / 124 | 154 / 651 / 7,385 / 21,195 | 110 / 286 / 500 / 526 | 0.71 / 0.44 / 0.07 / 0.02 |

The NO ladder got full credit up to 540x; the YES ladder five minutes later got 38% at a similar posted size. An hour later a *PROT-heavy ladder got 94–96%. Legs per game were similar in all three (about 8–9). The NO-vs-YES gap at 1:39–1:44 may be a real class effect for that maker, but the 2:42 wave shows *PROT legs can get full credit too. With only these waves and no maker ids, I treat credit as a property of the moment, measured by the wave's own first fills.

### 4.3 Forward test: pricing the next rung off the last fill (Dec 27)

Credit by bucket was trained on Dec 23–26 ladder steps (90 / 73 / 53 / 42% for the four buckets). Each Dec 27 rung was predicted as `ln fill_lo + credit · Δu`.

| Method | Steps | Mean absolute error (log) | Bias | Within ±20% |
|---|---|---|---|---|
| CLA-265 frozen curve | 22 | 0.386 | +0.07 | 9 |
| **Previous fill in the wave + bucket credit** | 22 | **0.263** | −0.10 | 10 |

By ticket region (all 28 Dec 27 tickets, frozen curve, CLA-265 same-day anchor):

| Region | n | Product rule | Frozen curve | Curve + same-day anchor | Curve bias |
|---|---|---|---|---|---|
| 20–300x | 11 | 0.173 | 0.155 | **0.105** | +0.15 |
| 300–3,000x | 10 | 0.513 | 0.430 | **0.367** | +0.37 |
| Above 3,000x | 7 | 2.911 | 0.491 | **0.384** | −0.40 |

The wave method's largest misses were the capped rungs (`PROT_A_1000X` predicted 1,241x, filled 526x). Once the cap is known (§4.4), those rows are predictable as "same as the previous rung".

### 4.4 The quote cap and dominated rungs

Best NO bid on the capped Dec 27 tickets (from `chosen_quote`): 0.9980–0.9984 between 12:24 and 12:35 PM, i.e. a YES price of $0.0016–0.0020 (500–625x), whatever the posted multiple. Later waves reached 0.9991–0.9995 (1,111–2,000x).

| Step | Legs added | Δ posted | Fill before → after | Survival factor of the added legs |
|---|---|---|---|---|
| `D27_PROT_A_500X` → `_1000X` | +5 (53% overlap) | 5,007 → 38,301 | 526 → 526 | ×0.083 |
| `D27_PROT_B_500X` → `_1000X` | +12 | 3,001 → 33,979 | 625 → **526** | ×0.082 |
| `D27_PROT_C90_500X` → `_1000X` | +8 | 7,385 → 21,195 | 500 → 526 | ×0.243 |
| `D26EVE_PROT_500X` → `_250X` (sorted by posted) | +4 | 1,356 → 1,941 | 550 → 550 | ×0.584 |

In each case the larger ticket paid the same or less and was 4 to 12 times less likely to cash. The placer had `allow_under_target` set on these tickets; the 1,000x target was not available from any maker in that wave.

---

## 5. Leg-outcome results (hit side; games before Dec 27 only)

### 5.1 Hit rate against ask by class and ask band

Unique placed legs from `tl.jsonl`, Sep 23 – Dec 26. SE clustered by date (pp).

| Class | <85c | 85–90c | 90–93c | 93–96c | 96c+ |
|---|---|---|---|---|---|
| ***PROT YES** (n / hit − ask) | 414 / −6.9 (SE 3.7) | (in <90: see next row) | 160 / **−4.8** (3.2) | 129 / **−9.3** (4.9) | 93 / **+2.5** (1.4); 93 of 93 hit |
| Game NO (spread, total, team total) | 315 / −4.9 | 230 / +0.1 (1.6) | 135 / +1.6 (2.3) | 103 / +0.6 (1.5) | 18 / +3.5 |
| Player NO (ceilings) | 946 / −0.2 | 1,058 / +1.1 (1.0) | 751 / +1.3 (1.1) | 639 / −0.1 (0.8) | 265 / −1.6 (0.9) |
| Game YES (moneyline, spread, team total) | 471 / +1.1 | 173 / 0.0 (2.3) | 111 / −3.8 (2.9) | 108 / −2.0 (3.3) | 10 / +3.4 |
| Standard YES props (older tickets) | 811 / 0.0 | 455 / +1.5 | 335 / +0.4 | 254 / +0.2 | 82 / −4.3 (2.7) |

For *PROT YES the first band is all legs below 90c (mean ask 83.2%, hit 76.3%). On the Dec 23–26 ladder legs alone the same split holds: 90–93c hit 83.2% against a mean ask of 91.2%, 93–96c hit 87.6% against 93.9%, and 96c+ hit 109 of 109.

- The *PROT 96c line is the sharpest threshold in the placed record. It replicates the CLA-171/CLA-296 rule ("*PROT YES needs 96c+") on a wider sample.
- Game-level NO legs (the booster class) hit at or above their ask from 85c up. They are the cleanest source of multiplier.
- Game YES legs at 90–96c ran 2–4 pp under ask (about one SE). That is a warn flag, not a veto.

### 5.2 Core legs against ladder-extension legs

Each Dec 23–26 ladder leg was tagged by the first rung of its wave that holds it: tier 0 = in the smallest rung, tier 1 = first added at the second rung, and so on. 1,956 graded legs.

| First rung | n | Ask | p_hit | Hit | Hit − p_hit (SE) | Hit − ask | Brier p_hit | Brier ask |
|---|---|---|---|---|---|---|---|---|
| Tier 0 | 949 | 89.7 | 87.9 | 88.6 | +0.7 (1.5) | −1.1 | 0.0981 | 0.0982 |
| Tier 1 | 411 | 88.4 | 86.9 | 90.5 | +3.6 (2.3) | +2.1 | 0.0838 | 0.0835 |
| Tier 2 | 370 | 90.5 | 88.9 | 89.2 | +0.3 (0.5) | −1.3 | 0.0954 | 0.0967 |
| Tier 3+ | 226 | 87.4 | 85.5 | **84.1** | **−1.4 (2.3)** | **−3.3** | 0.1310 | 0.1321 |

By class, core (tier 0) against extension (tier 1+):

| Class | Core n / hit / hit − p_hit | Extension n / hit / hit − p_hit |
|---|---|---|
| *PROT YES | 295 / 90.5% / +1.5 (SE 1.3) | 244 / **83.6%** / **−2.4** (2.1); ask 90.0 |
| Player NO | 494 / 87.2% / −0.6 | 538 / 92.6% / +3.4 |
| Game NO | 30 / 100% | 61 / 82.0% / −3.3 (5.2) |
| Game YES | 130 / 86.9% / +1.1 | 164 / 85.4% / +1.4 |

The ladders on file were built by extending the lower rung with whatever was left. The *PROT legs used for extension were cheaper (90c against 93c) and under-hit their ask by 6.4 pp. The rule that follows is simple: an extension leg must pass the same floor and vetoes as a core leg. A rung that cannot be reached that way is not built (R10).

### 5.3 Ranking rule backtest

On the CLA-182 tracker panel (NBA and NHL props and game lines, Dec 3–25, NCAAB excluded), I built one ticket per date per target from legs with mid ≥ 85%, tight quotes (bid ≥ 30c, width ≤ 5c, ask < 99c), one leg per player and at most six per game, under three orderings. Only dates whose pool could reach the target appear.

| Ordering | Target | Tickets | Mean legs | Expected misses | Realised misses (SE of difference) | Wins (expected) | ≤1 miss |
|---|---|---|---|---|---|---|---|
| **κ descending** | 25x | 16 | 23 | 3.19 | **2.56** (0.40) | 1 (0.52) | 4 |
| **κ descending** | 100x | 13 | 34 | 4.68 | **4.15** (0.62) | 1 (0.08) | 1 |
| κ descending | 250x | 11 | 42 | 5.70 | 5.09 (0.70) | 0 (0.02) | 1 |
| p_hit descending | 25x | 10 | 72 | 3.85 | 5.00 (0.66) | 0 (0.19) | 1 |
| p_hit descending | 100x | 5 | 85 | 5.47 | 7.40 (0.28) | 0 (0.02) | 0 |
| p_hit descending | 250x | 4 | 101 | 6.66 | 8.75 (0.56) | 0 (0.00) | 0 |
| ask ascending | 25x | 16 | 22 | 3.21 | 2.63 (0.43) | 1 (0.50) | 5 |
| ask ascending | 100x | 13 | 33 | 4.69 | 3.46 (0.59) | 1 (0.08) | 2 |
| ask ascending | 250x | 12 | 41 | 5.74 | 5.00 (0.76) | 1 (0.03) | 1 |

Leg-level calibration of the selected legs at 100x (all 18 dates):

| Ordering | Legs | Ask | Mid | Hit | Hit − mid (SE) | Dec 3–14 | Dec 15–25 | Brier mid | Width > 2c |
|---|---|---|---|---|---|---|---|---|---|
| κ | 556 | 87.0 | 86.5 | 87.2 | +0.7 (1.5) | +0.3 | +1.5 | 0.1119 | 16 |
| p_hit | 1,142 | 95.0 | 94.1 | 93.4 | −0.6 (0.6) | −1.6 | +0.7 | 0.0612 | 561 |
| ask ascending | 541 | 86.6 | 85.9 | 88.7 | +2.8 (1.7) | +0.5 | +6.5 | 0.1010 | 139 |

- Legs are calibrated to the mid in every arm, so the mid can be used as the hit probability whatever the band (as CLA-265 found).
- p_hit ranking picks legs that each hit 93% but needs 2.5 times as many of them. Its tickets missed more than expected because half its legs had quotes wider than 2c.
- κ and ask-ascending orderings perform about the same on this panel. κ is preferred because it is the exact quantity being traded (multiple per unit of survival) and it penalises wide quotes: 16 of 556 κ legs were wider than 2c, against 139 of 541 for ask-ascending. Ask-ascending's +6.5 pp in late December is one stretch of dates, not a rule.
- The tracker panel has no *PROT quotes. Its YES props stand in for *PROT floors, whose mid equals the standard mid (CLA-303).

---

## 6. The leg-selection rules

Rules R1–R10 are for Kalshi protected combos (every ticket keeps Protected Picks on). R11–R13 are for Dabble. "Veto" removes the leg; "warn" goes into the pre-bet audit.

### Kalshi: leg eligibility

| ID | Rule | Threshold | Evidence |
|---|---|---|---|
| R1 | Scope | Sport ∈ {NBA, NFL, NHL, NCAAF, MLB}; NCAAB vetoed on live tickets (owner rule); everything else vetoed | Standing orders |
| R2 | Pre-game only | Veto if phase ≠ pregame or the start is less than 30 minutes away | CLA-265 §4.3 (in-play legs charged ~6% per same-game leg) |
| R3 | *PROT YES floors | Every YES player prop is a `*PROT` market. **Tier T90: veto *PROT YES with ask below 96c.** Tier T85 (relaxed, owner opt-in only): allowed at p_hit = min(mid, ask − 0.04) ≥ floor, with the warn `PROT_SUB96` | §5.1 |
| R4 | Probability floor | p_hit ≥ F, where F is Blaine's floor (default 0.90). The floor applies to every leg, including legs added only to extend a ladder | §5.2 |
| R5 | Quote quality | Veto if bid < 30c, width > 5c, or ask ≥ 99c. A 99c leg adds 1% of multiple and pays a near-certain-leg markup (CLA-265 §4.1) | CLA-125, CLA-265 |
| R5b | Player NO legs | Only through the existing NO-ceiling lint (no ceiling traps; owner-requested NO slips pass, CLA-348). Never step down to a tighter ceiling rung on the same player; switch players | Standing orders |
| R5c | Warn flags | `GAME_YES_90_96` (game YES at 90–96c, 2–4 pp under ask); `NO_BID` (p_hit falls back to ask − 1c) | §5.1 |

### Kalshi: independence and exposure

| ID | Rule | Threshold |
|---|---|---|
| R6a | One leg per unit | Unit = game + player for props; game + market family + team for game legs. Two rungs of one player never go on one ticket |
| R6b | Per-game caps | At most 4 player legs and at most 2 game-level legs per game (one spread or moneyline family and one total family). NHL: at most 2 legs per game |
| R6c | Tail boosters | Extreme tail-total or spread NO legs only from the vetted booster list (goalies, xG and referees for NHL), at most 1 per game |
| R6d | Cross-ticket exposure | Within a wave the rungs nest, so a leg's dollar exposure is the sum of the stakes of every rung that holds it. Cap any one unit at 60% of the wave's total dollars. For a second wave on the same slate, at least half of its extension legs must be units not used in the first wave. If a unit is capped, **switch to a different player**; never move to a tighter rung on the same player |

### Kalshi: ranking and leg budget

| ID | Rule |
|---|---|
| R6 | **Rank eligible legs by κ = ln(ask)/ln(p_hit), descending; break ties by p_hit.** *PROT anchors at 96c+ that clear R3–R5 go in first, up to the per-game cap, then the remaining legs in κ order. |
| R7 | **Leg budget.** Add legs in rank order until the predicted fill reaches the target. Predicted fill = `qp(u)` with the credit schedule 100% / 90% / 73% / 53% / 42% (README), shifted by the wave anchor (R8) once the wave has a fill. |
| R8 | **Wave anchor.** Place a ladder from the lowest rung up. Predict each higher rung as `ln fill_prev + credit_bucket · Δu`. Show that predicted payout in dollars in the pre-bet audit. |
| R9 | **`DOMINATED_RUNG` veto.** Do not accept a quote for rung k if its fill multiple is below 1.10 × the fill already accepted for rung k − 1 in the same wave, or if the posted multiple exceeds 3 × the quote (cap-bound). Either place nothing for that rung or re-request later; never pay survival for no payout. |
| R10 | **Unreachable rung.** If the eligible list under R1–R6 cannot reach the target, report "rung not reachable at floor F" with the maximum reachable multiple. Do not fill the gap with vetoed legs unless Blaine names the relaxation (lower floor, `PROT_SUB96` allowed, or a smaller rung). |

### Dabble 16-leg slips

| ID | Rule |
|---|---|
| R11 | Exactly 16 legs, core six sports, one leg per player, at most 3 legs per game, no in-play legs. On NHL slates finalise after the 2:30 PM PT goalie and injury reports. |
| R12 | **Rank by p_hit, not κ.** Dabble's payout for a 16-leg slip does not depend on our Kalshi quotes, so the quote-efficiency argument of R6 does not apply. Maximise Π p_hit, where p_hit is the Kalshi mid for the same player, stat and line, or the Dabble line's own calibrated probability when there is no Kalshi match. *PROT does not exist on Dabble; for YES floors at Kalshi asks below 96c, use p_hit = ask − 0.05 when ranking (§5.1). If Dabble pays a product of per-leg decimals, switch to R6 with the Dabble decimal in place of 1/ask. |
| R13 | Report P(0 misses) and P(≤ 1 miss) for the slip, plus expected misses Σ(1 − p_hit). |

### Pre-bet audit and post-mortem (both venues)

- Pre-bet: store each leg's bid, ask, mid, p_hit, κ, tier, flags and unit (`cla360.leg_rule.v1`, §7.3), and the ticket's predicted fill, wave anchor and survival. Warn on `PROT_SUB96`, `GAME_YES_90_96`, `NO_BID` and `DOMINATED_RUNG`.
- Post-mortem: tag every miss with the leg's tier (core or extension), class and flags. Compare the fill with the predicted fill to update the wave credit. Count every rule version tested in the multiple-testing ledger.

### Pseudocode

```
def build_rung(pool, target_x, F, relaxed_prot=False, wave_prev=None):
    legs = [shadow(l) for l in pool]                 # p_hit, kappa, flags, unit, role
    elig = [l for l in legs if passes(l, F, relaxed_prot)]          # R1-R5
    anchors = sorted([l for l in elig if l.role == "PROT_ANCHOR"], key=-kappa)
    rest = sorted([l for l in elig if l.role != "PROT_ANCHOR"], key=(-kappa, -p_hit))
    ticket, u = [], 0.0
    for l in anchors + rest:                          # R6
        if violates_caps(ticket, l): continue         # R6a-R6d
        ticket.append(l); u += -log(l.ask)
        if predicted_fill(u, wave_prev) >= target_x: # R7, R8
            return ticket
    return UNREACHABLE(max_fill=predicted_fill(u, wave_prev))       # R10

def accept_quote(quote_x, posted_x, prev_fill_x):
    if prev_fill_x and quote_x < 1.10 * prev_fill_x: return "DOMINATED_RUNG"   # R9
    if posted_x > 3 * quote_x: return "CAP_BOUND"
    return "OK"
```

---

## 7. Worked examples (Dec 27 11:57 AM pool, quotes only)

### 7.1 Leg rows

| Leg | Ask / bid | p_hit | κ | Role and verdict |
|---|---|---|---|---|
| `KXNFLSPREAD-26DEC27JACDAL-JAC21` NO | 91 / 90 | 0.905 | 0.945 | Game NO, T90, ranks near the top |
| `KXNFLTOTAL-26DEC27TENLV-73` NO | 93 / 92 | 0.925 | 0.931 | Tail booster, T90 |
| `KXNFLTOTAL-26DEC27JACDAL-75` NO | 90 / 89 | 0.895 | 0.950 | Tail booster, T85 only |
| `KXNBAGAME-26DEC27OKCHOU-HOU` YES | 91 / 90 | 0.905 | 0.945 | Game YES, T90, warn `GAME_YES_90_96` |
| `KXNBAASTPROT-…-HOUFVANVLEET5-2` YES | 96 / 94 | 0.950 | 0.796 | *PROT anchor, T90 |
| `KXNBAREBPROT-…-PHIJBROWN7-2` YES | 96 / 93 | 0.945 | 0.722 | *PROT anchor, T90 |
| `KXNBAREBPROT-…-WASADAVIS23-6` YES | 95 / 92 | 0.910 (haircut) | — | `PROT_SUB96`: vetoed at T90; T85 relaxed only |
| `KXNBAREBPROT-…-MIAGANTETOKOUNMPO7-6` YES | 94 / 91 | 0.900 (haircut) | — | `PROT_SUB96` + `P_85_90`. The same player's 2+ assists *PROT at 96c is an anchor, so take that rung or switch players; do not step down to a tighter rung |

Pool totals (560 legs): 108 pass at T90, 15 more at T85, 437 excluded. Flags: `PROT_SUB96` 375, `P_BELOW_85` 205, `P_85_90` 188, `WIDE_QUOTE` 68, `IN_PLAY` 42, `NEAR_CERTAIN_ASK` 18. The pool has no player NO legs.

### 7.2 Rung builds under R1–R10

| Rule set | Eligible (games) | 25x | 50x | 100x | 250x | 500x | 1,000x |
|---|---|---|---|---|---|---|---|
| S90: floor 90, PROT ≥ 96c | 78 (25) | 72 legs, survival 1.61%, 4.0 expected misses, EV $0.41 per $1 | unreachable (maximum about 28x) | — | — | — | — |
| S85: floor 85, PROT ≥ 96c | 86 (29) | 38 legs, 2.90%, 3.4 misses, $0.74 | 57 legs, 1.10%, 4.3, $0.56 | **82 legs, 0.31%, 5.5, $0.31** | unreachable (max about 109x) | — | — |
| R85 relaxed: floor 85, PROT 89–96c at haircut | 112 (29) | 38, 2.90% | 57, 1.10% | 64 legs, 0.35%, 5.4, $0.37 | 73 legs, 0.082%, 6.7, $0.21 | 82 legs, 0.021%, 8.0, $0.11 | 94 legs, 0.003%, 9.7, $0.035 |

Survival here uses p_hit, i.e. the 4c haircut for *PROT 89–96c. §5.1 says those legs fell 5–9 pp short of their ask, so the R85 figures for 250x and above are optimistic.

Placed Dec 27 tickets, scored the same way from their own leg quotes (no outcomes):

| Ticket | Legs | Posted | Fill | Survival at p_hit | EV per $ |
|---|---|---|---|---|---|
| `D27_NBA_NO90_100X` | 49 | 119 | 128 | 0.457% | 0.59 |
| `D27_PROT_A_100X` | 45 | 144 | 108 | 0.138% | 0.15 |
| `D27_PM_PROT_100X` | 58 | 159 | 141 | 0.108% | 0.15 |
| `D27_PROT_C90_100X` | 57 | 154 | 110 | 0.095% | 0.10 |
| `D27_PROT_A_250X` | 59 | 557 | 256 | 0.019% | 0.05 |
| `D27_PM_PROT_500X` | 103 | 695 | 667 | 0.004% | 0.03 |
| `D27_PM_PROT_1000X` | 114 | 1,587 | 1,250 | 0.001% | 0.02 |

At 100x the R85 build survives 2.5–3.7 times as often as the *PROT-heavy tickets placed that day. The owner-requested NO ladder did better than either. Pools differ in time (11:57 AM against 12:21–2:44 PM), so this is an illustration, not a controlled test.

### 7.3 Dollar example

Blaine asks for $2.50 per rung at 100x, floor 90%. S90 cannot reach 100x on this pool, so R10 reports "100x not reachable at 90% (maximum about 28x)" and offers three choices: (a) floor 85 → 82 legs, predicted fill about 101x, survival 0.31%; (b) 25x at floor 90 → survival 1.6%; (c) relaxed *PROT. Contract count follows CLA-080: contracts = $2.50 ÷ (P · (1 + 0.07·(1 − P)), rounded up to $0.0001). At P = 1/101 the all-in cost is $0.0106 per contract, so about 236 contracts and **about $236 paid if it cashes**. At 25x (P = 0.04, cost $0.0427) it is about 58 contracts, so about $58 paid.

### 7.4 Shadow schema `cla360.leg_rule.v1` (file `shadow_legs_2026-12-27_1157.jsonl`)

`schema`, `shadow_only`, `as_of`, `ticker`, `side`, `sport`, `game`, `leg_type`, `player`, `ask`, `bid`, `mid`, `p_hit`, `kappa`, `unit`, `flags[]` (`OUT_OF_SCOPE_SPORT`, `NCAAB_KALSHI_EXCLUDED`, `IN_PLAY`, `EMPTY_BOOK`, `WIDE_QUOTE`, `NEAR_CERTAIN_ASK`, `PROT_SUB96`, `YES_PROP_NEEDS_PROT`, `PLAYER_NO_LEG`, `P_BELOW_85`, `P_85_90`), `tier` (`T90`, `T85`, `EXCLUDE`), `role` (`PROT_ANCHOR`, `PROT_FLOOR`, `TAIL_BOOSTER`, `GAME_NO`, `GAME_YES`).

Ticket rows `cla360.rung.v1`: `wave`, `rung_target`, `rule_set`, `legs[]` (ticker, side, p_hit, kappa, tier, first_rung), `n_legs`, `n_games`, `posted`, `pred_fill`, `pred_fill_basis` (`schedule` or `wave_anchor`), `p_survive`, `exp_misses`, `ev_per_usd`, `stake_usd`, `pred_payout_usd`, `verdict` (`OK`, `UNREACHABLE`, `DOMINATED_RUNG`, `CAP_BOUND`), `warns[]`. After placement add `fill`, `fill_error_log`, and after grading `misses`, `missed_legs[]` with tier and flags.

`PLAYER_NO_LEG` sends the leg to the existing NO-ceiling lint rather than vetoing it. In the T90/T85 tier logic above it counts as an exclusion, so owner-requested NO slips need the lint's pass flag passed through.

---

## 8. Owner trade-offs (decisions only Blaine can make)

1. **Floor or rung.** At a 90% floor with *PROT under 96c vetoed, Dec 27's 11:57 pool topped out near 28x. 100x needed an 85% floor; 250x+ needed sub-96c *PROT floors as well.
2. **Sub-96c *PROT floors.** They are the only route to 250x+ on these boards, and they are the class with the clearest shortfall (−4.8 pp at 90–93c, −9.3 pp at 93–96c). If Blaine wants those rungs, the audit should show their haircut survival rather than the ask-based figure.
3. **Rung timing.** When a wave is cap-bound (§4.4), the only way to get 1,000x is a later wave with a deeper maker. R9 stops the loss; it does not find the payout.

---

## 9. Reference implementation (Python, not executed)

```python
import math

CREDIT = [(math.log(20), 1.00), (math.log(300), 0.90), (math.log(1000), 0.73),
          (math.log(3000), 0.53), (float("inf"), 0.42)]
CORE = {"NBA", "NFL", "NHL", "NCAAF", "MLB"}          # NCAAB excluded on Kalshi live tickets

def qp(u):
    q, lo = 0.0, 0.0
    for hi, c in CREDIT:
        if u <= hi:
            return q + c * (u - lo)
        q, lo = q + c * (hi - lo), hi
    return q

def p_hit(leg):
    ask, bid = leg["side_ask"], leg.get("side_bid")
    if bid is None:
        return ask - 0.01
    mid = (ask + bid) / 2
    if leg.get("protected") and leg["side"] == "yes" and ask < 0.96:
        return min(mid, ask - 0.04)
    return mid

def shadow(leg):
    p, ask, bid = p_hit(leg), leg["side_ask"], leg.get("side_bid")
    prot_yes = bool(leg.get("protected")) and leg["side"] == "yes"
    f = []
    if leg["sport"] not in CORE | {"NCAAB"}: f.append("OUT_OF_SCOPE_SPORT")
    if leg["sport"] == "NCAAB": f.append("NCAAB_KALSHI_EXCLUDED")
    if leg.get("phase") != "pregame": f.append("IN_PLAY")
    if bid is None or bid < 0.30: f.append("EMPTY_BOOK")
    if bid is not None and ask - bid > 0.05: f.append("WIDE_QUOTE")
    if ask >= 0.99: f.append("NEAR_CERTAIN_ASK")
    if prot_yes and ask < 0.96: f.append("PROT_SUB96")
    if leg["side"] == "yes" and not leg.get("protected") and leg.get("player"): f.append("YES_PROP_NEEDS_PROT")
    if leg["side"] == "no" and leg.get("player"): f.append("PLAYER_NO_LEG")
    if p < 0.85: f.append("P_BELOW_85")
    elif p < 0.90: f.append("P_85_90")
    kappa = math.log(ask) / math.log(p) if 0 < p < 1 and ask < 1 else None
    unit = (f'{leg["game_key"]}:{leg["player"]}' if leg.get("player")
            else f'{leg["game_key"]}:{leg["leg_type"]}:{leg.get("team") or leg["side"]}')
    role = ("PROT_ANCHOR" if prot_yes and ask >= 0.96 else "TAIL_BOOSTER" if "tail_total" in (leg.get("leg_type") or "")
            else "PROT_FLOOR" if prot_yes else "GAME_NO" if leg["side"] == "no" else "GAME_YES")
    return dict(leg, p_hit=p, kappa=kappa, unit=unit, flags=f, role=role)

def eligible(row, floor, relaxed_prot=False):
    allowed = {"P_85_90"} | ({"PROT_SUB96"} if relaxed_prot else set())
    return row["kappa"] is not None and row["p_hit"] >= floor and not (set(row["flags"]) - allowed)

def build_rung(pool, target_x, floor=0.90, relaxed_prot=False, anchor_log=0.0):
    rows = [r for r in map(shadow, pool) if eligible(r, floor, relaxed_prot)]
    rows.sort(key=lambda r: (r["role"] != "PROT_ANCHOR", -r["kappa"], -r["p_hit"]))
    pick, units, players, games = [], set(), {}, {}
    u = s = xm = 0.0
    for r in rows:
        g, is_player = r["game_key"], bool(r.get("player"))
        if r["unit"] in units: continue
        if is_player and players.get(g, 0) >= 4: continue
        if not is_player and games.get(g, 0) >= 2: continue
        pick.append(r); units.add(r["unit"])
        (players if is_player else games)[g] = (players if is_player else games).get(g, 0) + 1
        u += -math.log(r["side_ask"]); s += -math.log(r["p_hit"]); xm += 1 - r["p_hit"]
        fill = math.exp(qp(u) + anchor_log)
        if fill >= target_x:
            return {"verdict": "OK", "legs": pick, "posted": math.exp(u), "pred_fill": fill,
                    "p_survive": math.exp(-s), "exp_misses": xm, "ev_per_usd": fill * math.exp(-s)}
    return {"verdict": "UNREACHABLE", "max_pred_fill": math.exp(qp(u) + anchor_log), "legs": pick}

def accept_quote(quote_x, posted_x, prev_fill_x=None):
    if prev_fill_x is not None and quote_x < 1.10 * prev_fill_x:
        return "DOMINATED_RUNG"
    if posted_x > 3 * quote_x:
        return "CAP_BOUND"
    return "OK"
```

Unit checks to run before anything imports it (values from the `jq` runs): on `pool_20261227T1157.json`, `shadow` must give 108 T90 rows and 15 T85 rows; `build_rung(target 100, floor 0.85)` must return 82 legs with survival 0.308%; at floor 0.90 it must return `UNREACHABLE`; `accept_quote(526, 38301, 526)` must return `DOMINATED_RUNG`. The per-game caps in this port follow §7.2 (player ≤ 4, game-level ≤ 2), not the six-per-game cap used in the §5.3 panel backtest. NHL's tighter cap (R6b) is not in the port.

---

## 10. Promotion criteria (multiple-testing ledger: 9 ranking arms, 3 rule sets, 2 pricing methods, 1 class-credit model counted for this brief)

| ID | Rule | Promote to warn-only when | Promote to blocking when | Kill when |
|---|---|---|---|---|
| P1 | R3 `PROT_SUB96` veto at T90 | Now (replicated: CLA-171, CLA-296, §5.1) | 300 more *PROT YES legs at 90–96c on 8+ new dates still 3+ pp under ask, forward t ≥ 3.0 | Shortfall within 1 pp on 300 legs |
| P2 | R6 κ ranking | After 10 more slates with shadow builds scored against outcomes | κ builds beat p_hit builds on realised misses per ticket on 20+ slates, t ≥ 3.0 | κ arm misses more than the p_hit arm over 20 slates |
| P3 | R8 wave anchor for payout display | 30 more ladder steps with MAE ≤ 0.30 | Display only; never blocks | MAE above 0.40 on 30 steps |
| P4 | R9 `DOMINATED_RUNG` | Now, as a warning (arithmetic: same payout, lower survival) | After the placer logs every quote seen per rung for 10 waves | — |
| P5 | Extension legs under-hit (§5.2) | Monitor only | 500 tier-3+ legs at 6+ dates still 2+ pp under p_hit, t ≥ 3.0 | Within 1 pp on 500 legs |
| P6 | R12 Dabble p_hit ranking | Already the Dabble convention | — | — |

Keep Dec 27 onward untouched as the holdout for P1, P2 and P5. Research workers cannot collect the data P4 needs. It requires the order-authorised placer to save `quotes_seen` for every rung; among the Dec 27 ledger rows that field appears on only one.

---

## 11. Limits

1. **Four ladder dates.** Credit buckets rest on 61 steps from Dec 23–27, and maker state moves by the hour. Treat 90/73/53/42% as a starting prior for the wave anchor, not as a constant.
2. **No maker ids.** The 1:39 PM NO-only ladder against the 1:44 PM YES ladder may be a maker class effect. I cannot separate it from timing.
3. **Outcome tables are placed legs**, chosen by earlier rules. The *PROT 96c line is the sharpest result, but its 96c+ band has 93 unique legs on 5 dates.
4. **The ranking backtest uses tracker legs** (no *PROT quotes, NBA and NHL only) and nested builds, so its 18 dates are not 18 independent tickets per arm.
5. **Python did not run.** §9 is a transcription checked by reading against the `jq` stages.
6. **"Protected Picks"** here means the `*PROT` series plus the Protected Picks toggle, as the placer uses them. No quote for a one-miss collection is on disk.

## 12. Files

All under `research/claude_architect/reports/CLA-360_scripts/`: `README.md` (programs), `tix_raw.jsonl`, `tix_feat.jsonl`, `marginal_blocks.jsonl`, `ticket_ev.jsonl`, `ladder_legs.jsonl`, `ladder_legs_graded.jsonl`, `tl_outcomes.jsonl`, `bt_ranking.json`, `shadow_legs_2026-12-27_1157.jsonl`.
