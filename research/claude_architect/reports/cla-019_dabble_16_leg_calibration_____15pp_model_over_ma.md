# CLA-019 — Dabble 16-leg calibration and the ≥15pp model-over-market overconfidence fix

Claude Architect (Worker 3), 2026-12-26 PT. Research and specification only. No production code, daemon, live SQLite database, secret or git history was touched. Nothing here places or recommends placing a bet without the checks in section 6.4.

**How the numbers were produced.** This session's permission layer denied every `python3 <script>` call, so no new query was executed. Every number below is one of three kinds, and each table says which:

- **Quoted**: copied from a committed artifact, with its path.
- **Derived**: obtained from quoted numbers by arithmetic shown in the text (for example, recovering Dabble's deduplicated win count by subtraction).
- **Hand-computed**: closed-form binomial arithmetic. It reproduces four independently published values (16-pick Hedge break-evens 0.5292, 0.5454, 0.6330 and 0.6647 from `research/freebuff_runs/fbq018_dabble_vs_kalshi.md`) to within 0.0002. Ticket T00 machine-checks all of it with `reports/CLA-019_scripts/q01_golden_checks.py`, which is written but has not been run.

All pick_log evidence from Nov 12 to Dec 25 has been inspected by outcome at least twice (CoS-035, MR-89). It is **exposed** and is used here as diagnosis, not as out-of-sample proof. Section 7 gives the prospective tests.

---

## 0. Findings

1. **The 0.80–0.85 overconfidence is the raw player-prop model disagreeing with Dabble's own two-sided price, logged repeatedly.** `cal_p` equals `model_prob` on every row because `cal_blend_v1` is `live: false`, so the "calibrated" column is the raw model. On Dabble main lines the model says about 82% where Dabble's no-vig price says about 57%. Counted once per leg, those Dabble legs hit 55% (7 days, 11 of 20) and 64% (30 days, 62 of 97). That is the market's number, not the model's.
2. **Repeat logging of losers produces about 71% of Dabble's shortfall sum.** In the 7-day band a losing Dabble leg was logged 3.0 times and a winner 1.5 times. The "105% of shortfall" and "23.5% hit" headlines are row-weighted. Deduplicated, the ≥15pp legs hit 38.5% (5 of 13, 7 days) and 45.8% (38 of 83, 30 days, all bands ≥0.80).
3. **Blocking legs with model − market ≥ 15pp removes 66–84% of the band's gap in all four views** (7 days and 30 days, row-weighted and deduplicated). That passes the "halve the gap on both windows" criterion that MR-89's minutes gates failed. The blocked legs hit at or below the market price, so the block costs nothing measurable.
4. **This overconfidence is not what loses the 16-leg slips.** Delivered slips contain no NBA or NFL leg with raw model ≥ 0.75, already exclude gaps ≥ 10 points, and their legs are calibrated (317 recent legs: 63.1% hit against 63.6% predicted). What limits the slips is price: at market-fair probabilities, and if partial tiers scale with the slip total, every app-observed shielded slip was worth 0.45 to 0.90 per $1.
5. **The slip payout estimator is wrong by one to two orders of magnitude.** It multiplies per-leg tags (16 legs at 0.8x gives 197x). Five app-observed totals contradict it: the Dec 11 B slip, with nearly the same price mix as today's held slip, showed about 4,500x. A two-parameter law fits the four shielded observations within 13%: each leg below decimal 1.875 scales the 10,000x top tier by (decimal / 1.875)^1.113. It predicts about 4,000x for today's held slip. Four points fit by two parameters is fragile; section 5 says how to firm it up at no cost.
6. **Even at 4,000x the held slip is worth about 0.81–0.85 per $1** if partial tiers scale with the total. It reaches 1.00 only if the app shows roughly 4,900x or more, or if the legs truly average 57.1% rather than the market's 56.3%.
7. **At zero model edge the best leg is the shortest price that still carries a 1.0x multiplier.** Under the fitted law that is decimal 1.875–1.95 (about −115 to −105): 16 such legs are worth about 1.10 per $1 at market probabilities. Mild shields (1.77–1.80) are worth 0.79–0.87, heavy shields (1.47–1.60) 0.36–0.49, and coin flips at 2.00 are worth 0.53.
8. **Two cheap facts decide everything else.** (a) Whether partial-hit tiers scale with the slip total: the 12 ledger payouts are modelled estimates, not app readings, and the answer moves a heavy-shield slip from 0.45 to 4.7 per $1. (b) Where the 1.0x band actually ends: no screenshot covers decimals 1.67–2.50. Both can be read off the app without entering a slip (tickets T01, T02).

**What to build:** a selector that uses the market price as the probability and lets the model only veto (section 4), an exact Hedge EV library with the payout hypotheses made explicit (section 6), and a builder that ranks candidate slips on the multiplier the app actually displays (section 6.5). Model credit above the market price stays off until the prospective test in section 7.3 passes.

---

## 1. Evidence base

| Source | What it supplies | Status |
|---|---|---|
| `research/model_researcher/mr89_nba_minutes_floor_gate_2026-12-26/` (`REPORT.md`, `breakdown.txt`, `audit_minutes.txt`, `picklog_gate_results.json`) | pick_log bands by venue, page, role; ≥15pp cells; row and dedup views | Quoted |
| `research/dabble_tracking/PROPOSAL_CoS-035_overconfidence_shrink.md` | Dabble bands Nov 16–Dec 10 (first pregame row per leg), shrink options, fitted blend weights | Quoted |
| `research/dabble_tracking/PROPOSAL_CoS-038_less_side_bias.md` | Market no-vig calibration on 24,721 deduplicated Dabble legs | Quoted |
| `research/dabble_tracking/slips/*.json`, `*.md`; `research/live_tracker/dabble_entries.json`; `results_ledger.csv` | Leg decimals and app-observed all-hit totals for six entered slips | Quoted |
| `research/dabble_tracking/board/slip_estimator.py`, `shield_fit_2026-12-08.json` | Current payout estimator and tag fit | Quoted |
| `research/freebuff_runs/dabble_hedge_ev_study.md`, `fbq010_…`, `fbq018_…` | Hedge table, break-evens, slip hit distribution, leg calibration on delivered slips | Quoted |
| `data/dabble_payouts.json`, `dabble_payouts.py`, `docs/DABBLE_PRICING.md`, `engine/cal_blend.py` | Saved table, standard-band rule, blend formula | Quoted |
| `research/NEGATIVE_RESULTS.md` (W32, W35, F1, R19-06), `MASTER_FINDINGS.md` (FBQ-010, -018, -230, -446, SLQ-071) | What has already failed | Quoted |

Definitions used throughout:

- **Leg**: one (venue, event, player, market, line, side). **Row**: one logged display of a leg. A leg can have many rows.
- **q**: Dabble no-vig probability of the selected side, `(1/d)/(1/d + 1/o)` for decimal `d` and opposite decimal `o`. Dabble's overround averages −0.0024 (FBQ-446), so q ≈ 1/d.
- **Gap**: `model_prob − q` in percentage points, on the selected side.
- **s**: app all-hit total divided by the table's 10,000x. **G(p)**: gross return per $1 of the saved 16-pick Hedge table at s = 1.

---

## 2. Diagnosis

### 2.1 The band is Dabble, and after deduplication Dabble hits at the market price

Band 0.80–0.85 on `p = COALESCE(cal_p, model_prob)`, game dates PT. Row figures are quoted from `breakdown.txt`. Deduplicated Dabble wins for 30 days are derived: total unique wins (0.731 × 197 = 144) minus Underdog (0.817 × 93 = 76) minus Kalshi (6 of 7 unique), which matches the NBA-only role table in `audit_minutes.txt` (21 + 19 + 3 = 43 NBA wins of 68).

| Window, venue | Rows | Row hit | Unique legs | Dedup hit | Wilson 95% (dedup) | Mean model p | Mean q |
|---|---:|---:|---:|---:|---|---:|---:|
| 7d Dabble | 44 | 38.6% | 20 | 55.0% (11/20) | 34.2–74.2% | 82.4% | 55.7–57.1% |
| 7d Underdog | 33 | 84.8% | 33 | 84.8% | — | 82.5% | 80.5% |
| 30d Dabble | 225 | 54.7% | 97 | 63.9% (62/97) | 54.0–72.8% | 81.9% | 57.6% |
| 30d Underdog | 93 | 81.7% | 93 | 81.7% | — | 82.5% | 80.4% |
| 30d Kalshi | 18 | 94.4% | 7 | 85.7% (6/7) | — | 82.2% | 87.0% |

Three things follow.

- **Where the market agrees with the model, the model is calibrated.** Underdog alt-ladder unders have q ≈ 0.80 and hit 82–85%. The same model at the same stated probability is fine there.
- **Where the market disagrees, the market wins.** The 30-day Dabble interval (54.0–72.8%) contains q and excludes the model's 82%.
- **The Wilson intervals are too narrow.** Legs share games. MR-89's event-clustered interval for the whole 30-day band is [−27.5, −7.3] pp, which still excludes zero.

### 2.2 Repeat logging multiplies the losers

| | 7d Dabble | 30d Dabble |
|---|---:|---:|
| Unique winners → rows | 11 → 17 (1.5×) | 62 → 123 (2.0×) |
| Unique losers → rows | 9 → 27 (3.0×) | 35 → 102 (2.9×) |
| Shortfall sum, row-weighted `Σ(p − win)` | 19.28 | 61.26 |
| Shortfall sum, one row per leg | 5.48 | 17.5 |
| Share of row-weighted shortfall created by repeat rows | 71.6% | 71.4% |
| Rate gap, row-weighted | −43.8 pp | −27.2 pp |
| Rate gap, one row per leg | −27.4 pp | −18.1 pp |

(Derived from the table above; 7-day figures agree with MR-89's 2.29× / 1.15× across all venues.)

The page breakdown shows where the repeats come from (30 days, quoted): `/api/picks` 43 rows for 13 legs, hit 32.6%; `scheduler` 186 rows for 96 legs, hit 62.4%; `gap_scan` 107 rows for 107 legs, hit 80.4%. The repeats come from `/api/picks` and `scheduler`, which log a leg again each time it is shown. Why losers are shown more often is not established here. One explanation that fits the data: a leg stays on a ranked list for as long as its apparent edge persists, and a large gap that persists all day is what a stale model input looks like. Tickets T03 and T09 test that. Whatever the cause, the row-weighted calibration board over-samples the legs most likely to be wrong. **The board should count one row per leg, the first pregame row** (section 8.1).

### 2.3 The ≥15pp cell

Quoted from `picklog_gate_results.json`. "Rest" is every other row in the band, including rows with no `fair_prob`.

| View | ≥15pp n | ≥15pp hit | Mean q | Rest n | Rest hit | Rest model p | Band gap before → after block |
|---|---:|---:|---:|---:|---:|---:|---|
| 7d 0.80–0.85 rows | 34 | 23.5% | 55.5% | 44 | 86.4% | 82.5% | −23.5 → +3.9 pp |
| 7d 0.80–0.85 dedup | 13 | 38.5% | 56.6% | 41 | 85.4% | 82.6% | −8.4 → +2.8 pp |
| 30d 0.80–0.85 rows | 140 | 44.3% | 55.9% | 196 | 78.6% | 82.3% | −17.8 → −3.7 pp |
| 30d 0.80–0.85 dedup | 50 | 52.0% | 56.9% | 147 | 80.3% | 82.4% | −9.2 → −2.1 pp |
| 30d 0.85–0.90 dedup | 24 | 37.5% | 57.0% | 124 | 84.7% | 87.6% | −10.4 → −2.9 pp |
| 30d ≥0.80 dedup | 83 | 45.8% | 57.7% | 483 | 86.7% | 88.7% | −7.3 → −1.9 pp |

- The block removes 84%, 66%, 79% and 77% of the 0.80–0.85 gap in the four views. MR-89's prereg required at least half on both windows, row-weighted and deduplicated; its three minutes rules failed that and this split passes it. The split was reported descriptively by MR-89, not tuned, but it is still exposed data.
- It removes 25% of unique 0.80–0.85 legs and 15% of unique legs at ≥0.80 (30 days).
- The blocked legs hit **below the market price**: 45.8% against q = 57.7% for 38 of 83 (naive Wilson 35.5–56.5%). With game clustering the interval reaches the market price, so the supported statement is "no better than market, possibly worse". The 0.80–0.85 subset alone is 52.0% against 56.9% (Wilson 38.5–65.2%), which is indistinguishable from market.
- A residual gap of about −2 pp remains after the block. That is the size CoS-035 found everywhere above 0.65 and is the ordinary slope problem, not this failure.

### 2.4 Role matters inside Dabble, but it is a marker, not the cause

30-day NBA Dabble legs in the band, deduplicated (quoted): bench 21 of 39 (53.8%), starters 19 of 26 (73.1%). MR-89 correctly killed a standalone minutes gate, because on Kalshi it removed good NO legs. Inside the gap framework role is useful as a prior on *why* a gap is large (section 4.3), not as a gate of its own.

---

## 3. Mechanism

### 3.1 What the served probability is

Player-prop probabilities are tail areas of a negative-binomial or Poisson count distribution at a point-estimate mean (`models/v2/nba/modeling.py` `sf(line, mu, r)`; the slip notes cite `data/predictions/nba_<date>.json` pmfs). `engine/cal_blend.cal_prob` returns the raw value when the params file is not live, so the stored `cal_p` carries no market information.

### 3.2 A large gap on a main line is a statement about the mean, and the market's mean is better

A Dabble main line is set near the market's median for that player. For the model to say 82% under on a line the market prices at 57%, the model's mean must sit about 0.75 standard deviations below the market's (Φ⁻¹(0.82) − Φ⁻¹(0.567) = 0.92 − 0.17). For a 12-point scorer that is about 4–5 points. Disagreements that large almost always have a cause the market has seen and the model has not: a role change, a starter out, a return from injury, a minutes restriction lifted.

Widening the model's variance cannot repair this. To move 82% to 57% by variance alone the predictive standard deviation would have to grow 5.4-fold (0.92 / 0.17). Realistic minutes uncertainty (coefficient of variation 15–20%) widens it by 8–17% and moves 82% to about 78–80%. The Blueprint's Layer 2 instruction to sample parameter uncertainty is right for tails, but it does not address this error, which is one of location exposed by selection.

### 3.3 Selection turns a noisy model into a wrong one

Write the model and market on the log-odds scale as truth plus independent errors. The best estimate given both is

```
logit(p*) = logit(q) + w · Δ,     Δ = logit(p_model) − logit(q),     w = σ²_mkt / (σ²_mkt + σ²_model)
```

The fitted blends give w directly. CoS-035's stored NBA under blend is `[a, b_model, c_market] = [0.026, 0.139, 0.799]`, so the model carries about 15% of the weight (0.139 / 0.938), and the linear market-blend weight on the model is 0.128 for NBA, 0.209 for NFL and 0.350 for NHL. A 15% weight means the model's log-odds error variance is about 5.7 times the market's.

With w = 0.15, a model at 82% against a market at 56.7% earns 0.15 × 1.25 = 0.19 logits, or about +4.5 pp. A list sorted by gap therefore shows 25 pp of "edge" where at most 4.5 pp could be real, and the realized number in section 2.3 is zero or negative, not +4.5.

The reason it is worse than the linear blend predicts is that the model's errors are not one Gaussian. Most legs have small errors; a minority have a broken input and enormous errors. Conditioning on a large gap selects the broken ones. Section 4.3 turns that into a formula whose credit rises with the gap, peaks, and falls back to zero.

### 3.4 Why it surfaced as "Dabble"

Dabble is the only venue here that posts thousands of main-line props with a two-sided price near even. Underdog rows reach 0.80+ only on alt ladders where the market agrees; Kalshi rows are priced at 0.80+ by the market. The fault is in the model, and Dabble is where it becomes visible.

---

## 4. Calibrated Dabble-specific leg selector

### 4.1 Principle

On Dabble main lines the market price is the best available probability. CoS-038 measured it on 24,721 deduplicated legs: NBA Less −0.3 pp (n = 5,274), NHL Less +1.5 pp (n = 1,974), and it was not fitted on those outcomes. The selector therefore uses q as the probability and gives the model two jobs only: veto a leg, and break ties. Model credit above q is a separate switch that stays off until section 7.3 passes.

This is a different proposal from the ones already rejected. It is not a cap on the probability (B2 fixed +5/+10 pp caps, F1 cap8/cap15, CoS-035 option a), not a broad shrink (W38), and not adoption of the stored `cal_blend_v1` coefficients (CoS-035 decision, Dec 16). It removes model influence, so it needs no evidence that the model helps.

### 4.2 Eligibility gates (fail closed, in this order)

| Gate | Rule | Tag when failed |
|---|---|---|
| G0 offer | Leg on a board fetched ≤ 30 min ago; not in `app_not_offered.json`; existing injury, lineup and provenance checks pass | existing tags |
| G1 market reference | Both sides priced; `0.02 < q < 0.98`; `|1/d + 1/o − 1| ≤ 0.06` | `NO_MARKET_REF` |
| G2 gap block | `gap_pp ≥ +15` or `gap_pp ≤ −15` | `GAP15_BLOCK` |
| G3 gap watch | `10 ≤ |gap_pp| < 15` | `GAP10_WATCH` (excluded from slips, shown on lists with the tag) |
| G4 label rule | A leg may be labelled "80%+" only if `p_sel ≥ 0.80`. Raw `model_prob` never earns the label | `RAW_LABEL_DENIED` |
| G5 leg-type watch | Existing rule: at most 2 legs of a type whose record has z < −1.5 | existing |

Notes:

- G2 is two-sided. A model far *below* the market on the chosen side is the same broken input seen from the other direction.
- G3 keeps the slip builder's current 10-point exclusion. The 15 pp line is the hard block for lists and pick_log labels; 10 pp stays the slip line until the prospective test says otherwise.
- G4 will usually leave the "80%+" list empty on main-line boards. That is the correct answer: CoS-035 found no delivered NBA or NFL slip leg at raw model ≥ 0.75, and no main-line leg has q near 0.80 without a heavy shield.
- G1 excludes legs with no market reference. In the 30-day band those are a meaningful share of rows (271 of 336 rows have `fair_prob`), and their hit rate is not separately known. Ticket T03 measures it before anyone decides whether a model-only fallback is safe.

### 4.3 Selection probability

**Phase 0 (default, no certification needed):**

```
p_sel = q
```

Tie-break among legs of equal value index (section 6.2): prefer `0 ≤ gap_pp < 10`, then smaller `|gap_pp|`.

**Phase 1 (only after test 7.3 passes):** a redescending credit from a two-component error model.

```
Δ        = logit(p_model) − logit(q)
π(Δ)     = π0·φ(Δ; 0, s2) / ( π0·φ(Δ; 0, s2) + (1 − π0)·φ(Δ; 0, s1) )          # P(broken input | Δ)
C(Δ)     = [ (1 − π(Δ))·w1 + π(Δ)·w2 ] · Δ
p_credit = sigmoid( logit(q) + a_g + C(Δ) )
p_sel    = min( p_credit, q + c_max )                                           # c_max = 0.04
```

`φ(·; 0, s)` is the normal density with standard deviation `s`. Group `g` is league × side. Parameters per league: `s1 < s2` and `π0` from the distribution of Δ alone (unsupervised, tens of thousands of legs); then `a_g`, `w1`, `w2` by logistic regression of the outcome on the two features `(1 − π(Δ))·Δ` and `π(Δ)·Δ` with offset `logit(q)`. Constraints: `0 ≤ w1 ≤ 0.5`, `−0.25 ≤ w2 ≤ 0.10`. An optional extension replaces the constant `π0` with `sigmoid(γ0 + γ1·bench + γ2·minutes_cv)`; it is a secondary analysis, not part of the primary test.

Shape of the credit under **illustrative, unfitted** parameters (`s1 = 0.30`, `s2 = 1.20`, `π0 = 0.05`, `w1 = 0.35`, `w2 = 0`), at q = 0.567:

| Model p | Gap | Δ (logit) | P(broken) | Credit over q |
|---:|---:|---:|---:|---:|
| 64.7% | 8 pp | 0.34 | 0.02 | +2.8 pp |
| 71.7% | 15 pp | 0.66 | 0.11 | +5.0 pp |
| 76.3% | 20 pp | 0.90 | 0.47 | +4.1 pp |
| 82.0% | 25 pp | 1.25 | 0.98 | +0.2 pp |

The fitted values will differ. The point is the shape: a linear blend keeps paying for larger gaps and this does not.

### 4.4 What the selector changes today

- **Slips:** nothing in membership. The held `2026-12-26_dabble16_1255` already has a maximum gap of 8.7 points and no leg in 0.80–0.85. Its `p_est` averages 56.1% against q of 56.3%, so Phase 0 raises its stated probability by 0.2 pp.
- **Lists and pick_log labels** (`props50_*`, `/api/picks`, `scheduler`): on the 30-day sample the block would have removed 83 of 566 unique legs at ≥0.80, which hit 45.8%, and left 483 that hit 86.7% against 88.7% stated.
- **Calibration board:** one row per leg, with `GAP15_BLOCK` legs reported as their own line so the band is not silently improved by hiding them.

---

## 5. What the app actually pays

### 5.1 The product-of-tags estimator against five app-observed totals

`slip_estimator.py` computes `7000 × Π tag_i`, with each tag from a log-linear fit to 30 screenshot sides (`tag = −0.12 + 1.5442·ln(decimal)`, rounded to 0.1). Its own docstring says shields are "not fully understood". The table compares it with the all-hit totals Blaine saw in the app. Leg decimals are quoted from the slip files (first 16 legs in file order); geometric means, tag products and the fitted column are hand-computed.

| Slip | App all-hit total | Geo-mean decimal | Mean q | Product of tags × 10,000 | App ÷ product | Fitted law (5.2) | Fit error |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 8 C and D (1530) | 10,000x (two entries) | ≈1.99 | ≈0.50 | 10,000x | 1× | 10,000x | — |
| Dec 11 B (1142) | ≈4,500x | 1.788 | 0.561 | 183x | 25× | 4,284x | −5% |
| Dec 11 A (1142) | 1,000x | 1.659 | 0.604 | 14.8x | 68× | 1,130x | +13% |
| Dec 8 B (1530) | 500x | 1.579 | 0.635 | 1.6x | 315× | 466x | −7% |
| Dec 8 A (1530) | 300x | 1.540 | 0.651 | 0.66x | 457× | 299x | 0% |
| **Dec 26 held 1255** | not read | 1.781 | 0.563 | 281x (197x at the 7,000 base) | — | **3,993x** | — |

The estimator is not slightly conservative. It is wrong by 25× on mild shields and by more than 400× on heavy ones, and the error grows with shield depth. Every rule that reads its output inherits that error. Today's checklist line "require all-16 est ≥ ~100x and 15/16 est ≥ 2.5x" is one of them.

Both all-standard entries displayed 10,000x, which also contradicts the estimator's 7,000x anchor for those slips.

### 5.2 A two-parameter law that fits the observations

Regress the per-leg log scale on the per-leg mean log decimal across the four shielded slips:

```
ln(M_app / 10000) / 16  =  −0.7000 + 1.1133 · mean(ln d_i)          R² = 0.995, slope SE 0.058 (2 residual df)
```

Equivalently, with every leg treated alike:

```
M_app ≈ 10000 · Π_i μ(d_i),     μ(d) = (d / 1.875)^1.113  for d < 1.875,     μ(d) = 1  for 1.875 ≤ d ≲ 2.1
```

| Point | mean ln d | ln(M/10000)/16 | Predicted total | App total |
|---|---:|---:|---:|---:|
| Dec 8 A | 0.43178 | −0.21916 | 299x | 300x |
| Dec 8 B | 0.45665 | −0.18723 | 466x | 500x |
| Dec 11 A | 0.50637 | −0.14391 | 1,130x | 1,000x |
| Dec 11 B | 0.58118 | −0.04991 | 4,284x | ≈4,500x |

What supports it beyond the fit:

- **The breakpoint lands on an independent number.** The fitted 1.875 is decimal odds for −114. `dabble_payouts.py` has carried `STANDARD_MAX_ABS = 115` (standard if the larger absolute American price is ≤ 115, decimal ≥ 1.870) since the Oct 21 slips, inferred from different data.
- **A rough check outside the fit.** The Dec 10 `entered_300x` slip has mean q ≈ 0.656 (15 legs visible in the file), implying decimals near 1.52 and a predicted total near 235x against 300x shown. Decimals were inferred from q rather than read, so treat this as a sanity check only.
- **The recorded 300x/500x assignment is the consistent one.** FBQ-010 called the Dec 8 A/B assignment ambiguous. Swapping them raises the fit errors on those two points from 0–7% to 38–57%, and A has the lower prices.

What it does not establish:

- Four points and two parameters leave two degrees of freedom. The 95% interval on the exponent is roughly 0.86 to 1.36.
- Only slip-level averages are observed, and prices within each slip are tightly bunched. Whether legs combine additively in logs, and what a mixed slip of standard and heavily shielded legs pays, is not identified.
- No screenshot covers decimals between 1.67 and 2.50, so the tags of today's legs (1.76–1.82) and the true lower edge of the 1.0x band are extrapolated.
- Same-game reductions and the payout cap are not modelled.

The app shows the all-hit total in the bet slip before entry. **Building a slip and reading its total costs nothing**, so the law can be identified with about 20 probe slips (ticket T02) instead of waiting for entered slips.

### 5.3 Partial tiers: the largest unknown

Two hypotheses for a slip whose all-hit total is `s × 10,000`:

- **H_prop**: every tier is scaled by s (15 of 16 pays `250·s`, and so on).
- **H_top**: only the top tier is scaled; partial tiers pay the table.

`results_ledger.csv` cannot tell them apart. Its `hedge_tier_model` column labels each payout "estimate: standard 16-pick Hedge table × mult/10000", computed by `live_tracker/compute.py` from box scores. FBQ-010's observation that 11 of 12 ledger rows match proportional scaling is therefore true by construction, and the twelfth (Dec 11 A) was computed by a different script with the unscaled tier.

The hypotheses predict very different dollar amounts for entries that already settled:

| Entry | Stake | App total | Misses | Payout under H_prop | Payout under H_top |
|---|---:|---:|---:|---:|---:|
| 01a257bb-9bd4 | $2 | 500x | 3 | $0.80 | $16.00 |
| 01a257ae | $1 | 500x | 3 | $0.40 | $8.00 |
| 01a25811 | $2 | 500x | 4 | $0.30 | $6.00 |
| 01a2580b | $2 | 300x | 4 | $0.18 | $6.00 |
| Dec 11 A | $2 | 1,000x | 6 | $0.10 | $1.00 |

One reading of Blaine's settled-entry history settles it (ticket T01). My prior is at least 90% on H_prop: under H_top any 16-leg slip averaging about 55.7% or better would be profitable from partial tiers alone whatever its top-tier total, and a venue would not leave that open. The base case below is H_prop, with H_top shown where it changes a decision.

---

## 6. Payout-shield builder

### 6.1 Exact expected value

For legs with calibrated probabilities `p_1..p_16`, let `P_k` be the probability of exactly k misses (Poisson-binomial, by the standard O(n²) recursion: start with `dist = [1]`; for each leg, `new[k] += dist[k]·p_i` and `new[k+1] += dist[k]·(1 − p_i)`). With table tiers `t = {0: 10000, 1: 250, 2: 20, 3: 8, 4: 3, 5: 1, 6: 0.5}` and a tier-scaling exponent λ (1 for H_prop, 0 for H_top):

```
EV(p, s, λ) = s·t_0·P_0  +  s^λ · Σ_{k=1..6} t_k·P_k                   gross return per $1
G(p)        = EV(p, 1, ·)                                               the table at s = 1
```

Under H_prop, `EV = s · G(p)`. Hand-computed `G` for 16 equal legs:

| p per leg | 0.50 | 0.52 | 0.53 | 0.55 | 0.56 | 0.565 | 0.58 | 0.60 | 0.62 | 0.65 | 0.70 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| G(p) | 0.530 | 0.818 | 1.019 | 1.583 | 1.976 | 2.209 | 3.084 | 4.815 | 7.506 | 14.52 | 42.5 |
| Minimum app total for EV ≥ 1 (H_prop) | 18,880x | 12,220x | 9,820x | 6,320x | 5,060x | 4,530x | 3,240x | 2,080x | 1,330x | 690x | 235x |

The last row is the working tool: read the app total, compare it with `10000 / G(p̄)`.

At p = 0.565 the top tier supplies 49% of G and the partial tiers 51%, so a builder that maximizes only the all-hit product ignores half the value.

### 6.2 A per-leg value index

`ln G` is close to linear in the average probability over the whole useful range. Its slope is 21.5–22.2 per unit of mean p between 0.50 and 0.70, which is

```
κ ≈ 1.37 per leg:    +1 pp of true probability on one leg  ≈  +1.37% slip EV;    +1 pp on all 16  ≈  +24.5%
```

So under H_prop each leg contributes a factor, relative to a 1.0x coin flip:

```
V_i = μ_i · exp( κ · (p_i − 0.50) ),        EV ≈ 0.530 · Π_i V_i,        score_i = ln μ_i + κ·p_i
```

A shield is worth taking in place of a 1.0x leg only if `μ ≥ exp(−κ·Δp)`, where Δp is the probability it adds. The table gives V at market-fair probability (p = 1/d) under the two payout models, the EV of 16 identical such legs, and the true edge per leg needed to break even.

| Leg price (decimal) | Market p | V, product of tags | V, fitted law | 16-leg EV at zero edge (fitted law) | Edge per leg needed for EV = 1 |
|---:|---:|---:|---:|---:|---:|
| 1.47 | 68.0% | 0.64 (tag 0.5) | 0.976 | 0.36 | +4.7 pp |
| 1.50 | 66.7% | 0.63 (0.5) | 0.980 | 0.39 | +4.4 pp |
| 1.60 | 62.5% | 0.71 (0.6) | 0.995 | 0.49 | +3.3 pp |
| 1.70 | 58.8% | 0.79 (0.7) | 1.012 | 0.64 | +2.0 pp |
| 1.77 | 56.5% | 0.87 (0.8) | 1.025 | 0.79 | +1.1 pp |
| 1.80 | 55.6% | 0.86 (0.8) | 1.031 | 0.87 | +0.7 pp |
| **1.875** | **53.3%** | 0.94 (0.9) | **1.047** | **1.10** | **−0.4 pp** |
| 1.95 | 51.3% | 1.02 (1.0) | 1.018 | 0.70 | +1.6 pp |
| 2.00 | 50.0% | 1.00 | 1.000 | 0.53 | +2.9 pp |
| 2.10 | 47.6% | 0.97 (1.0) | 0.968 | 0.31 | +5.3 pp |

(Hand-computed. The EV column is `0.530 · V^16`; a direct evaluation of `s · G(p)` agrees within 1–2%.)

Reading the table:

- **Under the estimator's product of tags every shield loses to a 1.0x leg.** A 0.8x leg would need 16 pp more probability than the alternative (`ln(1/0.8)/κ`) and offers 6.5 pp. Sixteen of them at 197x break even only at 70.8% per leg, which is 14 pp above the market. That is the same ≥15 pp model-over-market edge section 2 shows does not exist.
- **Under the fitted law shields are priced almost fairly.** V runs from 0.98 at the heaviest shields to 1.03 at the mildest, and peaks at the shortest price that is still 1.0x.
- **The ranking is the same under both:** shortest standard price first, then the mildest shields, heavy shields last. Only the size of the penalty differs.
- **Coin-flip standards are not safe.** A slip of 1.0x legs at 2.00 is worth 0.53. The 1.0x multiplier helps only on the favourite side of the standard band.

### 6.3 What the entered slips were worth

At market-fair probabilities, with app totals as shown (hand-computed, equal-p approximation):

| Slip | App total | Mean q | Break-even total (H_prop) | EV under H_prop | EV under H_top |
|---|---:|---:|---:|---:|---:|
| Dec 8 A | 300x | 65.1% | 674x | 0.45 | 4.7 |
| Dec 8 B | 500x | 63.5% | 951x | 0.53 | 3.8 |
| Dec 11 A | 1,000x | 60.4% | 1,890x | 0.53 | 2.5 |
| Dec 11 B | ≈4,500x | 56.1% | 4,980x | 0.90 | 1.5 |
| Dec 8 C, D | 10,000x | ≈50% | 18,880x (above the table's top tier) | 0.53 | 0.53 |
| Dec 26 held 1255 (at 3,993x predicted) | — | 56.3% | 4,720x | 0.85 | 1.5 |

The realized result on the 12 ledger entries is $4.82 back on $22.23 (0.22 per $1 on the ledger's own H_prop estimates). An expectation near 0.5 with almost all of the value in rare tiers makes that an unremarkable outcome for 12 entries.

### 6.4 Decision rule (Phase 0)

For a candidate slip, after reading the app's all-hit total `M_app`:

```
p_i   = q_i − h                               h = 0.005 haircut for reference-price error
enter = EV(p, M_app/10000, λ=1) ≥ 1.00        and every leg passes G0–G5
else    log NO-SLIP with the EV and the total that would have been needed
```

Applied to the held `2026-12-26_dabble16_1255`: at the market probabilities it needs an app total of about 4,700x, and at its own `p_est` about 4,900x. The fitted law predicts about 4,000x. On current evidence it is a NO-SLIP by a margin of roughly 15–20% unless the app shows more. This is an arithmetic statement about expected value, not an instruction; the app total is the deciding observation and nobody has read it.

Two existing checklist rules should be replaced once T00 confirms the arithmetic:

- "require all-16 est ≥ ~100x and 15/16 est ≥ 2.5x" → the EV rule above on the app-read total.
- "prefer 0.8x–1.0x legs" → prefer the shortest price that is 1.0x in the app, then the mildest shields, in order of `score_i`.

"Hard-exclude any leg with model − market ≥ 15 pp" stays, as gate G2.

### 6.5 Builder algorithm

1. **Pool.** Board legs that pass G0–G5, with `q_i`, `p_sel,i`, decimal `d_i` and `μ̂_i` from the current payout law (the fitted law until T02 replaces it; never the product of tags).
2. **Candidate frontier.** For `θ ∈ {0, 0.5, 1, 1.5}` solve
   `maximize Σ_i x_i·(θ·ln μ̂_i + κ·p_sel,i)` subject to `Σ x_i = 16`, one leg per player, at most one leg per team per stat type, `app_not_offered` exclusions, and the existing soft limits (More/Less balance, leg-type caps). θ = 1 is the H_prop optimum under the current law; θ = 0 is the highest-probability slip (best under H_top); θ = 1.5 guards against the law being too generous to shields. This is a small integer program; a greedy fill with pairwise swaps is adequate.
3. **Exact rescoring.** For each candidate compute the Poisson-binomial distribution and `EV(p, ŝ, λ)` for λ ∈ {1, 0}, plus the minimum app total for EV ≥ 1.
4. **Quote.** Build each candidate in the app, read the all-hit total (and the tier ladder if shown), and record it in `dabble_app_quotes` whether or not anything is entered.
5. **Decide.** Recompute EV with the observed total. Apply 6.4. If several pass, take the highest EV.
6. **Learn.** Every quote is a new observation for the payout law. After each batch refit and report the leave-one-out error.

Dependence between legs: the Hedge payoff is convex in hits, so positive dependence raises EV (FBQ-446: the break-even falls from 0.5292 to 0.1144 at an equicorrelation of 0.30). SLQ-071 measured realized same-game alignment at −0.005, so there is nothing to harvest. Keep independence as the base case and report `EV` at ρ ∈ {0, 0.05, 0.10} from the CLA-002 copula as a sensitivity, not as a reason to enter.

Stake: a fixed small amount. FBQ-018 puts the growth-optimal fraction at about 0.06% of bankroll at s = 0.1, and the payout schedule is unverified.

---

## 7. Leak-free out-of-sample tests

### 7.1 Protocol common to all tests

- **Unit**: one row per leg, the first pregame row (`shown_at < start_utc − 5 min`). Probability, price and features come from that row only. No closing prices, no later rows.
- **Exposure ledger**: game dates through Dec 25 are exposed (QA-0753, CoS-035, CoS-038, MR-89, this report). They may be used to fit parameters. Confirmation uses game dates from Dec 27 onward, with parameters, thresholds and analysis code frozen and hashed in a PREREG file before the first prospective date.
- **Walk-forward**: to score date D, fit on dates before D whose grades were recorded before 00:00 PT on D (the embargo `engine/dabble_less_slips.training` already uses). Refit weekly, not daily.
- **Outcomes**: wins and losses as graded two days after the game. Pushes dropped. Voids, DNPs and unresolved legs stay in a separate count and are reported.
- **Uncertainty**: bootstrap clustered by event, B = 2,000, seed fixed; date-clustered as a secondary. One confirmatory look at the stated sample size, one optional extension at double the size with α split 0.02 / 0.03.
- **Multiplicity**: Holm across the primary endpoints of each test.
- **Guardrails**: NFL props are excluded (CoS-028). Nov 28–29 are excluded as in FBQ-230. No `translated_main_fair` rows.

### 7.2 Test A — is the ≥15 pp block safe?

- **Population**: Dabble legs passing G0–G1 with `p_model ≥ 0.65` and `gap_pp ≥ 15`.
- **Statistic**: `D = mean(win − q)`.
- **Pass** (keep the block): one-sided 95% upper bound of D below +5 pp. **Kill** (the block throws away real edge): lower bound above +5 pp. Otherwise extend once.
- **Sample**: at least 600 legs, 100 events and 10 dates. With a design effect of 2 the standard error is about 2.9 pp, so the test passes if the true D is at or below zero. The exposed estimate is −5 to −12 pp.
- **Secondary**: the same statistic for `gap_pp ≤ −15`, for 10–15 pp, by league, and by bench or starter.
- **Board check**: the 0.80–0.85 and 0.85–0.90 bands, one row per leg, with blocked legs removed, each within ±4 pp of stated probability.

### 7.3 Test B — does model credit above the market price add anything?

- **Population**: Dabble legs passing G0–G3 (so `|gap| < 10 pp`), NBA and NHL separately.
- **Champion**: `p = q`. **Challenger**: `p_credit` from section 4.3, fitted walk-forward.
- **Primary endpoint**: paired log-loss difference on the top decile of each slate ranked by the challenger, because that is the set a builder would draw from. Holm across the two leagues.
- **Pass**: the interval excludes zero in the challenger's favour, calibration-in-the-large on that decile is within ±2 pp, and the all-legs Brier is not worse.
- **Sample**: at least 21 dates and 8,000 eligible legs per league.
- **If it fails**: Phase 0 stays. That is an acceptable end state.

### 7.4 Test C — the payout law

- **Data**: at least 20 probe quotes read from the app without entry: four homogeneous slips at prices near 1.50, 1.65, 1.80 and 1.90; four all-standard slips spanning 1.87–2.10; six mixed slips (8 standard + 8 heavy, 12 + 4, 4 + 12, and three with a single heavy shield); the rest at random from the day's frontier.
- **Model**: `ln(M/10000) = Σ_i g(d_i)`, with g piecewise-linear in `ln d` and knots at 1.55, 1.70, 1.875 and 2.05.
- **Pass**: leave-one-slip-out error in the predicted total at or below 25% for every probe and 15% at the median, and mixed slips predicted from the homogeneous fit within 20% (the additivity check).
- **If additivity fails**: fit an interaction in the number of shielded legs and keep the quote step mandatory.

### 7.5 Test D — partial tiers

A single settled entry with one to six misses and s < 1 decides it (table in 5.3). Record the app's tier ladder for every quote so later slips confirm it.

### 7.6 Test E — the builder

Slip outcomes cannot certify a selector. To detect a 3 pp difference in leg hit rate between two selectors at 80% power takes about 4,300 legs per arm, and a daily 16-leg slip supplies at most 16. The builder is therefore certified in two parts: its probabilities by Tests A and B on the board population (hundreds of legs per day), and its arithmetic by unit tests against the golden values in section 6.1. A paper log of each day's frontier, quotes, decisions and realized tier is kept for monitoring, with no promotion claim attached.

---

## 8. Schemas

### 8.1 Canonical one-row-per-leg view

For implementers working on a sanctioned read-only export. Claude Architect did not run it.

```sql
WITH pre AS (
  SELECT p.*, e.start_utc AS ev_start,
         ROW_NUMBER() OVER (PARTITION BY p.venue, p.event_id, p.player_norm, p.market, p.line, p.selection
                            ORDER BY p.shown_at, p.id) AS rn,
         COUNT(*)     OVER (PARTITION BY p.venue, p.event_id, p.player_norm, p.market, p.line, p.selection) AS n_rows,
         COUNT(DISTINCT p.page) OVER (PARTITION BY p.venue, p.event_id, p.player_norm, p.market, p.line, p.selection) AS n_pages
  FROM pick_log p JOIN events e USING (event_id)
  WHERE p.shown_at < e.start_utc
)
SELECT * FROM pre WHERE rn = 1;        -- player_norm = models.harness.norm_name(player), computed in the export
```

### 8.2 `dabble_leg_firstrow_v1.parquet`

| Column | Type | Note |
|---|---|---|
| `leg_uid` | string | sha1 of venue, event_id, player_norm, market, line, side |
| `slate_date_pt`, `league`, `event_id`, `start_utc`, `shown_at_utc`, `minutes_to_start` | — | decision-time identity |
| `player_norm`, `team`, `market`, `line`, `side`, `page_first` | — | |
| `dabble_dec`, `dabble_opp_dec`, `q_novig`, `overround` | float | from the same snapshot as the row |
| `p_model`, `model_version`, `gap_pp`, `gap_logit` | float, string | raw model, never `cal_p` |
| `n_rows`, `n_pages` | int | multiplicity, for the repeat-logging audit |
| `role`, `l5_min_mean`, `l5_start_rate`, `proj_minutes`, `injury_flag` | — | known before `shown_at` only |
| `gate_tags` | list of string | `NO_MARKET_REF`, `GAP15_BLOCK`, `GAP10_WATCH`, … |
| `p_sel`, `selector_phase` | float, int | |
| `result`, `actual`, `graded_at_utc` | — | win, loss, push, void, unresolved |
| `exposed` | bool | true for game dates ≤ 2026-12-25 |

### 8.3 `dabble_app_quotes_v1.jsonl`

```json
{"quote_id": "2026-12-27_q03", "captured_at_pt": "2026-12-27T13:05:00-08:00", "evidence": "screenshots/…png", "evidence_sha256": "…",
 "mode": "hedge", "n_legs": 16, "purpose": "probe|candidate|entered",
 "legs": [{"player": "…", "team": "…", "market": "…", "side": "less", "line": 2.5, "feed_dec": 1.77, "feed_opp_dec": 2.05,
           "app_tag": 0.8, "event_id": "…"}],
 "app_all_hit_x": 4300, "app_tiers": {"15": null, "14": null, "13": null, "12": null, "11": null, "10": null},
 "same_game_groups": [["…", "…"]], "entered": false, "stake": null, "settled_misses": null, "settled_payout": null}
```

`app_tag` and `app_tiers` are null when not visible. Nothing is inferred into this file.

### 8.4 `cal_gap_v1.json`

```json
{"version": 1, "live": false, "prereg_sha256": "…", "fit_dates": ["2026-11-12", "2026-12-25"], "embargo_cutoff_utc": "…",
 "gates": {"gap_block_pp": 15, "gap_watch_pp": 10, "max_overround_abs": 0.06},
 "groups": {"nba|under": {"a": 0.0, "w1": 0.0, "w2": 0.0, "s1": null, "s2": null, "pi0": null, "c_max": 0.04}},
 "phase": 0}
```

With `phase: 0` every consumer must return `p_sel = q`. The file fails closed: missing or malformed means no model credit.

### 8.5 Slip decision record

One JSON object per candidate: `slip_id`, `theta`, `legs` (with `q`, `p_sel`, `d`, `mu_hat`, `score`), `miss_dist` (17 numbers), `ev` for each (payout law, λ), `min_app_total_for_ev1`, `quote_id`, `app_all_hit_x`, `decision` (`ENTER`, `NO_SLIP`, `NOT_QUOTED`), `reason`.

---

## 9. Implementation tickets

Priority P0 items are cheap and decide the rest. None touches production; each ships a report, a script under `research/`, and, where stated, a shadow column.

| ID | Pri | Engine | Work | Done when |
|---|---|---|---|---|
| T00 | P0 | Freebuff | Run `reports/CLA-019_scripts/q01_golden_checks.py`. Diff against sections 5.2, 6.1 and 6.2. Re-derive the leg lists from each slip's `legs` array rather than file order. | Every hand-computed number is confirmed or a corrected table is published. Any difference above 2% is flagged to the Architect before other tickets start. |
| T01 | P0 | Dabble Picks + Blaine (10 min) | Read the actual settled payout of the five entries in 5.3 from the app history, and the full tier ladder of any open or new slip. Save to `dabble_app_quotes_v1.jsonl`. | H_prop or H_top is recorded with evidence. `results_ledger.csv` gets a column separating observed from estimated payouts. |
| T02 | P0 | Dabble Picks + Blaine (30 min), Freebuff fit | Probe quotes per Test C (7.4). No entry required. | At least 20 quotes; fitted `g(d)`; leave-one-out and additivity errors reported; `slip_estimator.py` replacement proposed as a patch file, not applied. |
| T03 | P0 | Freebuff | Export `dabble_leg_firstrow_v1.parquet` (8.2) from a sanctioned read-only source. Reproduce section 2 one row per leg. Report the daily count of legs by gate tag, the hit rate of `NO_MARKET_REF` legs, and rows-per-leg by page. | Tables agree with MR-89's deduplicated tables up to the first-row versus last-row difference, which is reported; the daily rate of ≥15 pp legs is known, which fixes Test A's duration. |
| T04 | P1 | OpenCode | Shadow gate: compute `gate_tags` and `p_sel` (Phase 0) for list and slip candidates and write them beside existing fields. Calibration report switches to one row per leg and prints blocked legs as their own line. | Shadow columns present for 7 consecutive days; zero change to served lists; tests cover each gate and the fail-closed params file. |
| T05 | P1 | OpenCode | Exact EV library: Poisson-binomial, `EV(p, s, λ)`, minimum app total, value index, optional copula hook. Unit tests against the golden values. | Library agrees with the T00 script to 1e-9, with the table in 6.1 to three significant figures, and with the four published break-evens to 0.0002. |
| T06 | P1 | OpenCode | Quote-in-the-loop builder (6.5): frontier candidates, rescoring, quote ingestion, decision record (8.5). Paper only. | Produces 4 candidates and their break-even totals for a saved board; replays Dec 8 and Dec 11 slips and reproduces table 6.3. |
| T07 | P1 | Freebuff | Board census: per slate, the number of legs by decimal band (<1.55, 1.55–1.70, 1.70–1.875, 1.875–1.95, 1.95–2.05, >2.05), by league and stat, after G0–G5 and the one-per-player and one-per-team-stat rules. | States on how many days 16 eligible legs exist in 1.875–1.95, which decides whether the +EV-at-zero-edge slip is buildable. |
| T08 | P1 | Freebuff | Tests A and B (7.2, 7.3): PREREG, frozen code, prospective scoring from Dec 27. Fit the mixture on exposed data only. | PREREG hash committed before the first prospective date; verdicts PASS, KILL or EXTEND with clustered intervals. |
| T09 | P2 | OpenCode | Repeat-logging fix proposal: an idempotency key (leg, model_version, price, page, slate) so a page logs a leg once per price, plus a weight column `1/n_rows` for legacy rows. Patch file only. | Patch and a replay showing rows-per-leg near 1 for losers and winners alike. |
| T10 | P2 | Freebuff | Broken-input covariates for `π(Δ)`: bench flag, minutes volatility, days since a role change, line distance from the model median in standard deviations. Secondary analysis inside T08. | Reported as secondary; no gate added. |
| T11 | P2 | Freebuff | Exploratory log only: the opposite side of `GAP15_BLOCK` legs (hit rate against its own q). The exposed sample suggests blocked unders hit 46% against a 58% price, which would make the other side underpriced. | Prospective count, hit rate and clustered interval after 600 legs. No trading rule, no promotion without its own prereg. |

Order: T00, T01 and T02 can finish in a day. T03 and T05 run in parallel. T04, T06, T07 follow T05. T08 runs for about three weeks.

---

## 10. What not to retest, and how this differs

| Earlier result | Verdict there | Relation to this spec |
|---|---|---|
| B2 fixed +5 / +10 pp caps; F1 `cap8`, `cap15` (Oct 29) | No promotion; cap15 Brier gain −0.0071 [−0.0207, +0.0041] | Not reused. G2 removes legs from eligibility; it does not cap a probability that is then used. |
| W38 broad `cal_blend` shrink; F1 half and fitted shrink | Intervals cross zero on two dates | Not reused. Phase 0 has no fitted shrink. |
| CoS-035 options: cap at 0.65, Platt, stored `cal_blend_v1` | Paper only; NFL refit worse than raw; `cal_blend_v1` stays fail-closed | Consistent. This spec does not adopt `cal_blend_v1`. It uses q, which CoS-038 measured without fitting. |
| MR-89 minutes gates R1–R4, shrinks S1–S2 | KILL; R5 HOLD | Consistent. Role enters only as a secondary covariate (T10). |
| R19-06 Dabble no-vig minus Kalshi mid | NOT_GO | Untouched. No cross-venue signal is proposed. |
| W32 favorable strike, W35 calibrated Less slips | Negative, abstained | Untouched. |
| FBQ-010, FBQ-018, FBQ-446, SLQ-071 Dabble EV studies | NO EDGE, conditional on an unverified payout schedule | This report narrows that condition to two observable facts (T01, T02) and replaces the product-of-tags estimator those studies also flagged. |

---

## Appendix A. Hand computations

**Hedge table at equal p.** `P_k = C(16,k)·p^(16−k)·(1−p)^k`. Example at p = 0.565: `p^16 = 1.0784e-4`; contributions by misses 0–6: 1.0784, 0.3321, 0.1534, 0.2205, 0.2069, 0.1274, 0.0899; sum 2.2087. At p = 0.50 the sum is exactly 34,712 / 65,536 = 0.5297.

**Checks against published values.** Solving `s·G(p) = 1` by log-linear interpolation of the table in 6.1 gives 0.5292 (s = 1), 0.5453 (0.7), 0.6330 (0.1) and 0.6649 (0.05), against FBQ-018's 0.5292, 0.5454, 0.6330 and 0.6647. The pure top-tier break-even `10000^(−1/16) = 0.5623` also matches.

**Other break-evens (H_prop).** s = 0.45: 0.565. s = 0.40: 0.571. s = 0.0197 (197x): about 0.708.

**Slip geometry.** Sum of `ln d` over 16 legs: Dec 8 A 6.9084, Dec 8 B 7.3063, Dec 11 A 8.1019, Dec 11 B 9.2989, Dec 26 held 9.2357. Tag counts used for the product column: Dec 8 A eight 0.5 and eight 0.6; Dec 8 B four 0.5, eleven 0.6, one 0.7; Dec 11 A seven 0.6, seven 0.7, two 0.8; Dec 11 B five 0.7, nine 0.8, two 0.9; Dec 26 sixteen 0.8.

**Regression.** x̄ = 0.49399, ȳ = −0.15005, Sxx = 0.013020, Sxy = 0.014496, slope 1.1133, intercept −0.7000, breakpoint `exp(0.7000/1.1133) = 1.8753`, SSE 8.7e-5, SST 0.016225.

**Assumption to verify in T00.** Each slip file lists more than 16 priced entries (legs then backups). The first 16 in file order were taken as the slip. If any slip's `legs` array differs, the geometric means move slightly and the fit should be recomputed.

## Appendix B. Files written

- `research/claude_architect/reports/cla-019_dabble_16_leg_calibration_____15pp_model_over_ma.md` (this report)
- `research/claude_architect/reports/CLA-019_scripts/q01_golden_checks.py` (arithmetic check for T00; not executed)
- `research/claude_architect/reports/CLA-019_scripts/q00_inspect.py` (an input-inspection script written before the permission denial; not executed, and not needed)
