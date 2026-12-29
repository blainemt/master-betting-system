# CLA-444: Failure-mode and post-mortem review, CSW % (catalog MLB-01)

Claude Architect, Worker 3. Written 2026-12-27, about 22:28 to 23:00 PT. Research only: no bets, no RFQs, no production code edits, no SQLite access, no daemon restarts, no commits.

Personas: **Devon** built the counterfactual passes, **Maya** red-teamed each lead (sections 4.3, 7.2 and 11), and **Sora** read the two-sided miss table for structural causes (section 3.3).

---

## 0. Verdict

1. **No placed ticket has lost because of CSW, and none could have.** Our settled history has no placed MLB strikeout leg, no MLB Dabble leg and no MLB leg in `legs_all.jsonl`. The only settled MLB ticket is a 9-leg moneyline combo on 2026-09-23. It hit 6 of 9 legs and lost. Its ledger rows have no entry price and no model probability, so its post-mortem root cause ("model_market_disagreement") is a default label, not a finding. A real-ticket post-mortem of CSW therefore has a sample of zero. This review runs instead on the **counterfactual universe**: 3,359 real 2026 Kalshi strikeout YES floors priced at 85c or more, all graded and joined to strictly-prior CSW (CLA-350 join), plus 4,663 games from 2023 to 2025 with closing totals and both starters' as-of CSW.
2. **Most misses look like "CSW failures", but CSW cannot predict them before the game.** Of 359 missed floors, 43.2% had a same-start CSW collapse (5 points or more under the pitcher's as-of CSW) and 19.5% were short outings. Only 37.3% failed with normal length and normal CSW. The two-sided base rates matter: 12.7% of *winning* legs also had a CSW collapse. The as-of CSW tier does not move the miss rate (high 10.7%, middle 11.7%, low 9.6%). The collapse is same-day variance.
3. **Every pre-game CSW veto would have lowered our hit rate or left it flat.** Thirteen as-of vetoes were tested two-sided. The low-CSW veto removes 98 misses and 927 winners; the legs it removes hit 1.4 points *above* their mid, and the kept set falls from 89.3% to 88.8%. The high-CSW, high-swinging-strike, called-strike and trend vetoes all sit within ±0.6 point of the mid (|z| ≤ 0.7). Do not veto on CSW, and do not tie-break toward high CSW.
4. **Three fixes would have raised hit rates. None of them is a CSW selector.**
   - **Take the safer rung on the same pitcher, or switch pitchers.** Among 494 85c+ floors at rung 3 or higher that had a quoted lower rung, the lower rung hit 92.7% against 84.8%. It rescued 39 of 75 misses and stayed fairly priced (mid 93.3%). A 4-leg ticket goes from about 52% to about 74% hit at roughly the same mid EV.
   - **Haircut or cap strikeout floors from September 1.** In September 2026, 85c+ floors hit 86.2% against an 89.2% mid (487 legs, z −1.48). September-only 4-leg tickets hit 60.9% against a 74.2% product of mids (23 slates). CLA-350 found the mechanism, short outings rising to 11.6–14.2% in September, in all four seasons.
   - **Fix the MLB ledger.** Record the entry price and model probability on every MLB leg so that a post-mortem can attribute a miss.
5. **Two leads, both shadow only, both under the promotion bar.**
   - **Low CSW plus short leash.** As-of CSW under 0.2737 and expected batters under 21.9: these floors hit 92.5% against an 89.1% mid (398 legs, +3.4 points, z 2.41). The effect is positive in both halves and in all seven months, and it holds inside rung 2 (+3.4, 301 legs) and rung 3 (+3.2, 81 legs). It is the same family as CLA-350's low-swinging-strike lead, so it is not an independent confirmation. Walk-forward H1 to H2, it improves Brier by only 0.00014 overall.
   - **Low combined CSW as a warning on NO Over close+7/+8 tail boosters.** Games where both starters have low CSW bust 2.4 points more than the M0 price relative to high-CSW games (2,109 games, z −2.12, same sign in 2024 and 2025). But neither component alone (called-strike or swinging-strike rate) shows the effect, and it disappears inside the middle strikeout-rate tercile (z −0.41). Maya's read: probably noise.
6. **This brief made 101 looks; the largest |z| was 2.64.** Bonferroni across 101 looks needs |z| ≥ 3.48. Nothing is promoted. Every strikeout YES leg also stays shadow-only, because the repo records no MLB Protected strikeout series and *PROT is mandatory on every YES player prop.

---

## 1. Scope and inventory of settled evidence

| Source (read only) | MLB rows | CSW-relevant |
|---|---|---|
| `research/loss_autopsy/legs_all.jsonl` (8,440 ticket-legs) | 0 | none |
| `data/real_kalshi_combos.jsonl` (2,284 rows) | 1 graded combo (2026-09-23, 9 `KXMLBGAME` legs), plus 2 single rows and 1 fill row that only match on the substring "MLB" inside non-MLB multivariate tickers | starters only, indirectly |
| `research/loss_autopsy/counterfactuals_all.jsonl` | 3 missed MLB moneyline legs (all from that ticket) | no price, no model p |
| `research/loss_autopsy/leg_misses.jsonl`, `legs_causal_tags.jsonl`, `legs_context.jsonl`, `dabble_audit.json`, `dabble_entries/` | 0 | none |
| `MISS_PATTERNS.md`, `LESSONS.md`, `CHECKLIST.md` | 0 mentions of MLB, strikeouts or CSW | none |

**Counterfactual universe used instead** (all from earlier briefs, all leak-free by construction):

| Panel | n | Period | Use |
|---|---|---|---|
| `CLA-350_scripts/legs350.jsonl`: Kalshi strikeout quotes with an as-of reading (`m`), YES ask 0.85 to 0.99 | 3,359 legs, 181 slates | 2026-03-25 to 2026-09-27 | floor misses and passed winners |
| same, mid ≤ 0.15, bid > 0 | 6,528 legs | 2026 | right-tail breakouts (NO-ceiling side) |
| `CLA-350_scripts/shadow_mlb01_rules_2026_replay_v2.jsonl`, `pick` rows | 1,182 picks | 2026 | ticket-level replay |
| `CLA-444_scripts/g444.jsonl` (`g352` games joined to both starters in `asof.jsonl`) | 4,663 games | 2023 to 2025 | tail-total boosters and main totals |

Holdout: MLB's 2026 season ended well before December 27, so nothing here touches the sealed Dec 27+ results. Backtest 05 is unaffected.

## 2. Definitions

- **CSW %** = (called strikes + swinging strikes) / pitches. The stored `whiff` column folds in foul tips and missed bunts (CLA-165, CLA-255), so every CSW value here is the foul-tip-inclusive variant. Strict CSW needs a re-pull.
- **As-of features** (from `asof.jsonl`, using only starts before the game date): `csw_s` (season-to-date CSW, shrunk), `sw_s` (swinging strikes per pitch), `cs_s` (called strikes per pitch), `k_s` (strikeouts per batter), `bf_exp` (expected batters faced), `csw_trend`.
- **Frozen cuts.** All cuts come from 2023 to 2025 starters, so they were fixed before any 2026 quote:

  | Feature | Lower cut | Upper cut |
  |---|---|---|
  | `csw_s` | 0.2737 | 0.2900 |
  | `sw_s` | 0.1079 | 0.1256 |
  | `cs_s` | 0.1567 | 0.1702 |
  | `bf_exp` | 21.90 | 23.29 |
  | `csw_trend` | −0.0038 | 0.0024 |
- **`k_gap`** = `k_s − (−0.269345 + 1.739631 · csw_s)`, from an OLS fit on 2023 to 2025 starters (r = 0.80). A positive gap means the pitcher's strikeout rate has outrun his CSW (regression risk). Cuts: −0.0121 and 0.0108.
- **Booked probability** is the Kalshi pre-game mid (house rule). Excess = hit rate − mean mid. Every z is date-clustered: sum(y − mid) / sqrt(Σ_dates (Σ_within date (y − mid))²).
- **H1** = March to June 2026 (1,526 legs). **H2** = July to September 2026 (1,833 legs).

## 3. Two-sided miss taxonomy for 85c+ strikeout floors

### 3.1 Post-game tags (miss and hit base rates)

These tags use same-game outcomes, so they are post-mortem labels, not pre-game signals. A tag can belong to a pre-game rule only if an as-of feature predicts it.

| Tag (first match wins) | Definition | Legs | Misses | Hits | Share of misses | Share of hits | Miss rate |
|---|---|---|---|---|---|---|---|
| SHORT_OUTING | `act_bf ≤ bf_exp − 6` | 160 | 70 | 90 | 19.5% | 3.0% | 43.8% |
| CSW_COLLAPSE | `act_csw ≤ csw_s − 0.05` (normal length) | 535 | 155 | 380 | 43.2% | 12.7% | 29.0% |
| NORMAL (conversion miss) | neither | 2,664 | 134 | 2,530 | 37.3% | 84.3% | 5.0% |
| **All** | | **3,359** | **359** | **3,000** | | | **10.7%** |

Strikeout deficit on the 359 misses: one short in 240 (66.9%), two short in 94, three short in 22, four short in 3.

### 3.2 Is the collapse predictable from as-of CSW?

| As-of CSW tier | Legs | P(collapse) | P(short outing) | Miss rate | Mean mid |
|---|---|---|---|---|---|
| High (> 0.2900) | 1,189 | 20.0% | 4.9% | 10.7% | 89.3% |
| Middle | 1,145 | 17.5% | 4.5% | 11.7% | 89.3% |
| Low (< 0.2737) | 1,025 | 12.7% | 4.9% | 9.6% | 89.1% |

High-CSW pitchers "collapse" more often only because collapse is measured against their own higher bar. Their miss rate is the same, and the market prices them the same. The one-day sample in CLA-165 found the same thing: CSW over the first nine batters predicted later strikeouts at r = −0.02.

### 3.3 Sora's read

About 63% of misses (short outing plus collapse) are bad-day variance that nothing pre-game in the CSW family anticipates. The other 37% are conversion misses at normal length, two-thirds of them one strikeout short. Two levers can actually move a ticket's hit rate here:
- **Lower the rung.** Most misses are one short (section 5).
- **Avoid regimes with more short outings.** September, bullpen-game risk and quick hooks (section 4, V11; CLA-168 found the quick-hook index null).

The CSW number itself is already in the price.

## 4. Pre-game veto counterfactuals (missed legs and passed winners)

### 4.1 Table

The vetoed set is what the rule would have removed. A positive vetoed excess means the rule would have thrown away legs that beat their price, which hurts.

| Rule | Vetoed n | Misses removed | Winners removed | Vetoed hit | Vetoed mid | Vetoed excess (pp) | z | H1 excess / z | H2 excess / z | Kept hit / mid |
|---|---|---|---|---|---|---|---|---|---|---|
| none (all) | 3,359 | — | — | 89.3 | 89.2 | +0.1 | 0.15 | +1.3 / 1.52 | −0.9 / −1.07 | — |
| V1 low CSW | 1,025 | 98 | 927 | 90.4 | 89.1 | +1.4 | 1.30 | +2.1 / 1.39 | +0.9 / 0.59 | 88.8 / 89.3 |
| V2 high CSW | 1,189 | 127 | 1,062 | 89.3 | 89.3 | 0.0 | 0.00 | +1.2 / 0.79 | −1.0 / −0.71 | 89.3 / 89.2 |
| V3 high SwStr | 1,352 | 149 | 1,203 | 89.0 | 89.4 | −0.4 | −0.39 | +2.1 / 1.60 | −2.4 / −1.63 | 89.5 / 89.1 |
| V4 low SwStr | 865 | 97 | 768 | 88.8 | 89.0 | −0.2 | −0.19 | −0.5 / −0.34 | +0.1 / 0.09 | 89.5 / 89.3 |
| V5 low called-strike | 1,205 | 135 | 1,070 | 88.8 | 89.2 | −0.4 | −0.39 | +1.1 / 0.82 | −1.5 / −1.08 | 89.6 / 89.2 |
| V6 high called-strike | 1,071 | 123 | 948 | 88.5 | 89.1 | −0.6 | −0.66 | −0.3 / −0.25 | −1.0 / −0.65 | 89.7 / 89.3 |
| V7 short leash (`bf_exp` < 21.9) | 1,117 | 107 | 1,010 | 90.4 | 89.2 | +1.2 | 1.27 | +2.3 / 1.77 | +0.3 / 0.23 | 88.8 / 89.2 |
| V8 CSW trend down | 1,193 | 119 | 1,074 | 90.0 | 89.2 | +0.8 | 0.92 | +1.8 / 1.53 | 0.0 / −0.02 | 88.9 / 89.2 |
| V9 strikeout rate over CSW (`k_gap` > 0.0108) | 1,332 | 155 | 1,177 | 88.4 | 89.3 | −0.9 | −0.91 | +0.9 / 0.60 | −2.2 / −1.59 | 89.9 / 89.2 |
| V10 strikeout rate under CSW | 819 | 90 | 729 | 89.0 | 89.1 | −0.1 | −0.10 | +1.1 / 0.70 | −1.3 / −0.76 | 89.4 / 89.3 |
| **V11 September** | 487 | 67 | 420 | **86.2** | 89.2 | **−3.0** | −1.48 | — | −3.0 / −1.48 | 89.8 / 89.2 |
| **V12 low CSW and short leash** | 398 | 30 | 368 | **92.5** | 89.1 | **+3.4** | **2.41** | +3.4 / 1.83 | +3.3 / 1.67 | 88.9 / 89.2 |
| V13 V9 and low CSW | 349 | 34 | 315 | 90.3 | 89.1 | +1.2 | 0.70 | +4.7 / 2.14 | −0.9 / −0.38 | 89.2 / 89.2 |

### 4.2 Reading

- **No CSW veto raises the kept hit rate by more than 0.6 point.** The two vetoes that come closest are V9 (89.9% kept) and V6 (89.7%). Both flip sign between halves (V9: +0.9 in H1, −2.2 in H2), and each removes over 900 winners to remove about 125 to 155 misses.
- **The obvious "CSW-weak pitcher" vetoes, V1, V7 and V8, are the wrong way round.** They remove legs that *beat* their price.
- **September (V11) is the one veto in the right direction,** and it is a calendar effect, not a CSW effect.

### 4.3 Maya on V12

- **Rung mix.** V12 is rung-heavy: 301 of its 398 legs are 2+. Within rung it still holds: rung 2 is +3.4 points (301 legs) against +0.2 outside V12 (839 legs), and rung 3 is +3.2 (81) against −0.2 (1,324).
- **Months.** By month the excess is +3.7, +2.4, +3.7, +6.3, +1.5 and +2.8 from April to September (46 to 95 legs each). It is positive every month.
- **Widths.** Quote widths are normal: 174 of the 398 legs are 1c wide.
- **Overlap.** It overlaps CLA-350's low-swinging-strike lead, which ran on the same 2026 quotes. Counting both briefs, it is one family tested at least twice, not two confirmations.
- **Bar.** z = 2.41 is below the forward bar of 3.0 and well below the 3.48 this brief's 101 looks require.
- **Mechanism.** Plausible: the market may price a low-strikeout, short-leash pitcher's 2+ floor off a Poisson-like spread. CLA-350 found that a Poisson floor from strikeout rate times expected batters overstates floors by 1.5 to 6.1 points. The direction disagrees with that, though, so the mechanism is unclear.

Verdict: **lead, shadow tag `LOWCSW_SHORTLEASH_LEAD`, ranking-only, never a veto of anything else.**

## 5. Safer-rung counterfactual (same pitcher, one rung lower)

85c+ YES floors at rung 3 or higher whose pitcher had a quoted rung r − 1 with a bid:

| | n | Hit | Mid | Mean ask |
|---|---|---|---|---|
| Chosen rung | 494 | 84.8% | 85.6% | — |
| One rung lower | 494 | 92.7% | 93.3% | 94.5c |

- **Rescue.** It saves 39 of 75 misses and loses no winners: a lower rung always hits when the higher one does.
- **Price.** The lower rung stays fairly priced (−0.6 point against its mid), so the gain in hit rate is bought with multiplier.
- **Ticket effect.** For a 4-leg ticket, the hit rate goes from 0.848⁴ = 51.7% to 0.927⁴ = 73.8%. The product of mids falls from 53.7% to 75.8%, so the payout ratio is about 0.71×. Mid EV is roughly unchanged, and the hit rate rises 22 points.
- **Fit with the standing orders.** This is the direction they already require: prefer the safer rung, and switch players rather than tighten. It also matches CLA-305 (+14.6 points on the safest booster rung).
- **Coverage.** Only 494 of 2,196 rung 3+ floors had a lower rung quoted; for the rest, the chosen rung was already the lowest listed. CLA-350's rule stage ("lowest listed rung") already captures this fix.

## 6. Ticket-level replay (combo multiplier efficiency)

The legs are CLA-350 rule-stage picks: mid 0.90+, width 3c or less, as-of reading, lowest listed rung. One ticket per slate takes the top k by rank. Ticket hit = all legs hit. ROI at ask = mean of (hit / product of asks) − 1; it ignores fees and the RFQ haircut, so read it only as a relative number.

| k | Variant | Tickets | Hit | Product of mids | ROI at ask |
|---|---|---|---|---|---|
| 3 | BASE | 140 | 77.1% | 80.9% | −7.4% |
| 3 | NO_SEPT | 115 | 78.3% | 81.0% | −6.2% |
| 3 | TILT_V12 | 140 | 79.3% | 80.0% | −3.7% |
| 3 | VETO_V9 | 111 | 82.0% | 79.9% | −0.4% |
| 3 | ONLY_SEPT | 25 | 72.0% | 80.4% | −13.0% |
| 4 | BASE | 123 | 71.5% | 75.0% | −8.1% |
| 4 | NO_SEPT | 100 | 74.0% | 75.1% | −5.2% |
| 4 | TILT_V12 | 123 | 74.0% | 74.2% | −4.0% |
| 4 | VETO_V9 | 88 | 80.7% | 73.6% | +5.5% |
| 4 | ONLY_SEPT | 23 | 60.9% | 74.2% | −20.9% |
| 6 | BASE | 103 | 66.0% | 63.6% | −1.7% |
| 6 | NO_SEPT | 87 | 65.5% | 63.6% | −2.6% |
| 6 | TILT_V12 | 103 | 64.1% | 63.3% | −4.0% |
| 6 | VETO_V9 | 49 | 63.3% | 62.2% | −3.9% |
| 6 | ONLY_SEPT | 16 | 68.8% | 63.6% | +3.0% |

Reading:
- **Ticket samples are tiny.** At 100 tickets near 75%, the binomial SE is about 4.3 points.
- **VETO_V9 at k = 4 (+7.1 points over the product of mids) is noise.** It reverses at k = 6 (+1.1), its leg-level excess is −0.9 (z −0.9), and it flips sign between halves.
- **ONLY_SEPT at k = 3 and 4 agrees with the leg-level September result.** At k = 6 it does not, on 16 tickets.
- **The pooled ticket result is the useful one.** Picks remain independent: top-k tickets hit near the product of mids at every k. This repeats CLA-350's finding that opposing starters' strikeout legs correlate 0.02.

## 7. Game legs: moneyline, tail totals, right tail

### 7.1 The one settled MLB ticket (2026-09-23, 9 moneyline YES legs, lost 6/9)

| Leg | Result | Final |
|---|---|---|
| MIL, NYY, BOS, ATL, AZ, SEA | hit | — |
| CHC | **miss** | MIA 3, CHC 2 |
| LAA | **miss** | LAA 3, ATH 7 |
| LAD | **miss** | SD 5, LAD 1 |

The ledger has `stake` null, every leg price null and no model probability. The counterfactual rows label each miss `model_market_disagreement / unmodeled` because nothing else was recorded. No 2026 game-to-team table is on disk (`games_pp.jsonl` ends in 2025, and `pg_2026` has no team field), so the starters' as-of CSW cannot be attached to these legs without new decoding. Any CSW claim about this ticket would be invented. The real failure is the ledger: a 9-leg moneyline ticket in late September is a long-odds structure whose leg prices were never stored.

### 7.2 Tail-total boosters (NO Over close + k) by combined-starter CSW

`c2` = mean as-of CSW of the two starters. Cuts come from 2024 games (0.2769, 0.2875). The predicted rate is the CLA-121 M0 parity price (`pc`); M0 is a fitted price stand-in, not a Kalshi quote.

**Raw bust rate of NO Over close+7:**

| Season | High `c2` n / bust | Low `c2` n / bust | M0 predicted bust (high, low) |
|---|---|---|---|
| 2023 | 621 / 7.1% | 525 / 9.9% | — (no earlier fit) |
| 2024 | 587 / 6.8% | 587 / 8.5% | 6.8%, 7.5% |
| 2025 | 420 / 4.3% | 515 / 9.1% | 7.1%, 7.7% |

**Residual (bust − M0), high minus low tier:**

| Seasons | k = 6 | k = 7 | k = 8 |
|---|---|---|---|
| 2024 | +0.1 pp (z 0.09) | −1.0 (−0.64) | −1.3 (−1.01) |
| 2025 | −3.0 (−1.63) | −4.2 (−2.64) | −2.9 (−2.13) |
| 2024 and 2025 | −1.3 (−1.04) | **−2.4 (−2.12)** | −2.0 (−2.10) |

**Main total (over rate minus closing over probability):** high-tier contrasts of +2.1 (2023), 0.0 (2024) and −6.1 points (2025, z −2.36). All 2025 tiers ran under, and the high-minus-low contrast flips sign across seasons. The main total market prices combined CSW: the mean close is 0.85 run lower in high-CSW games.

**Maya's controls, k = 7, both seasons:**

| Split | High − low residual | z |
|---|---|---|
| Combined strikeout rate `k2` | −1.1 pp | −0.86 |
| Combined swinging-strike rate `w2` | −0.5 | −0.45 |
| Combined called-strike rate `c2 − w2` | −0.3 | −0.24 |
| Weaker starter's CSW `cmin` | −1.9 | −1.65 |
| `c2` inside the middle `k2` tercile | −0.9 | −0.41 |

Neither CSW component carries the effect, and it dies once strikeout rate is held level. That pattern fits a noise cell picked from 9 tail looks plus a strikeout-rate shadow, not a CSW mechanism.

**Verdict:** a WARN tag only (`TAIL_NO_OVER_LOW_CSW`) on NO Over close+7/+8 boosters when `c2` < 0.2769. It never changes a booster's booked probability. Its first clean test is the **2026 MLB season**, which no tail study has used yet. It needs a 2026 closing-total table (CLA-121's `feat.jsonl` ends in 2025).

### 7.3 Right-tail breakouts (YES at mid ≤ 15c; the NO-ceiling side)

| Split | n | YES hit | Mid | Excess | z |
|---|---|---|---|---|---|
| All | 6,528 | 9.1% | 8.3% | +0.7 | 1.79 |
| CSW high / middle / low | 2,137 / 2,151 / 2,240 | 9.6 / 8.1 / 9.4 | 8.3 / 8.3 / 8.4 | +1.3 / −0.1 / +1.0 | 1.79 / −0.20 / 1.45 |
| SwStr high / middle / low | 2,369 / 2,263 / 1,896 | 9.3 / 8.5 / 9.4 | 8.3 | +0.9 / +0.2 / +1.2 | 1.39 / 0.20 / 1.48 |
| High CSW, H1 / H2 | 1,224 / 913 | 8.7 / 11.0 | 8.1 / 8.6 | +0.6 / +2.3 | 0.68 / 1.80 |

Right-tail strikeout breakouts happen about 0.7 point more often than the mid says, so the NO ceilings lose about 0.7 point against price. This supports the standing "no player NO ceiling traps" rule. CSW does not select breakouts: the pattern is U-shaped, with the middle tier flat, which is noise.

## 8. Calibration and Brier (85c+ strikeout floors, Kalshi mid as forecast)

| Mid band | n | Hit | Mid | Brier |
|---|---|---|---|---|
| 85–88c | 1,176 | 84.9% | 85.7% | 0.1283 |
| 88–91c | 963 | 89.6% | 89.3% | 0.0928 |
| 91–94c | 999 | 92.9% | 92.2% | 0.0663 |
| 94–97c | 219 | 95.4% | 94.5% | 0.0436 |
| 97c+ | 2 | 100% | 97.2% | 0.0008 |
| All | 3,359 | 89.3% | 89.2% | 0.0941 |

The mid is calibrated to within 1 point in every band. 90%+ legs exist (1,220 at mid 0.91 or higher, hitting 93.3%), but 96c+ supply is near zero: 2 legs in the season.

**Walk-forward check of the V12 lead:** add the H1 V12 excess (+3.4 points) to the H2 mids of V12 legs, capped at 0.995.

| H2 set | n | Brier, mid | Brier, tilted |
|---|---|---|---|
| All | 1,833 | 0.10098 | 0.10084 |
| V12 legs | 230 | 0.06822 | 0.06712 |

The direction is right, but the size is negligible.

## 9. Fixes, ranked by impact on winning each leg

| # | Fix | Applies to | Evidence | Status |
|---|---|---|---|---|
| F1 | **Safer-rung-first or switch pitcher.** Never hold a strikeout floor at rung r when rung r − 1 for the same pitcher is quoted and under its exposure cap. If r − 1 is at cap, switch pitcher; never move up a rung. | K floors (shadow), every ladder | +7.9 pp hit, fairly priced, 39/75 misses rescued (section 5) | Already in the rule stage (CLA-350 lowest listed rung); keep it |
| F2 | **September strikeout-floor haircut.** From Sept 1: booked p = mid − 0.03 for YES floors; budget at most 2 per ticket | K floors | −3.0 pp, z −1.48 in 2026; short-outing rise in all of 2023–2026 (CLA-350) | Shadow WARN `K_FLOOR_SEPTEMBER`; promote only per section 11 |
| F3 | **CSW never vetoes or tie-breaks.** Ban CSW, SwStr, called-strike rate and CSW trend as veto or tie-break keys. | K floors, Dabble MLB legs | Section 4: removing low-CSW legs drops 927 winners for 98 misses | Lint INFO `CSW_KEY_FORBIDDEN` |
| F4 | **Post-mortem tags with base rates.** Write SHORT_OUTING / CSW_COLLAPSE / CONVERSION_MISS on every graded MLB pitcher leg and always report the hit-side share next to the miss-side share | post-mortem | Section 3: 63% of misses are bad-day tags that also mark 15.7% of winners | Shadow file in this brief |
| F5 | **MLB ledger completeness.** Store entry ask, mid, model p, starter ids and `game_pk` on every MLB leg; the post-mortem must emit `UNATTRIBUTABLE_NO_PRICE` instead of `model_market_disagreement` when the price is null | ledgers, post-mortem | Section 7.1 | Spec for production owner (not edited here) |
| F6 | Lead: `LOWCSW_SHORTLEASH_LEAD` ranking tag | K floors | +3.4 pp, z 2.41 | Shadow only |
| F7 | Lead: `TAIL_NO_OVER_LOW_CSW` warn tag | NO Over close+7/+8 boosters | −2.4 pp contrast, z −2.12, fails the component controls | Shadow only; test on 2026 games |

**Dabble 16-leg note.** No MLB Dabble legs exist (MLB is out of season during every recorded Dabble slate). In 2026 Kalshi pricing, strikeout floors at mid 0.91 to 0.97 hit 93.3% (1,218 legs). Sixteen independent such legs would all hit about 0.933¹⁶ ≈ 33% of the time. CSW adds nothing to Dabble leg choice; rank by mid (CLA-392).

**Protected Picks.** Every Kalshi parlay keeps Protected Picks on. Strikeout YES legs remain shadow-only because no `*PROT` MLB strikeout series exists in the repo. MLB game legs (moneyline, totals) are not player props.

## 10. Shadow-output schema and prototype

### 10.1 Leg row: `cla444.mlb01.csw_postmortem.leg.v1`

The file is `CLA-444_scripts/shadow_cla444_postmortem_2026.jsonl`, with 3,359 rows over 181 slates. It holds 3,000 HIT, 155 CSW_COLLAPSE, 70 SHORT_OUTING and 134 CONVERSION_MISS rows. The pre-game tags appear on 398 rows (`LOWCSW_SHORTLEASH_LEAD`, median 2 per slate, maximum 8), 487 (`SEPTEMBER`) and 1,332 (`K_OVER_CSW`).

| Field | Type | Pre/post | Definition |
|---|---|---|---|
| `schema` | str | — | `cla444.mlb01.csw_postmortem.leg.v1` |
| `slate`, `game_pk`, `pitcher`, `rung`, `side` | str/int | pre | leg key (`side` is "yes" for floors) |
| `yes_bid`, `yes_ask`, `booked_p` | float | pre | last pre-game quote; `booked_p` = mid |
| `width_c` | int | pre | `round((ask − bid) · 100)` (whole cents; avoids the float-width trap) |
| `csw_s`, `sw_s`, `cs_s`, `k_s`, `bf_exp` | float | pre | as-of features from starts strictly before `slate` |
| `k_gap` | float | pre | `k_s − (−0.269345 + 1.739631 · csw_s)` |
| `pre_tags` | [str] | pre | `CSW_T1/T2/T3`; `LOWCSW_SHORTLEASH_LEAD` if `csw_s < 0.273721 and bf_exp < 21.899624`; `K_OVER_CSW` if `k_gap > 0.010761`; `SEPTEMBER` if month is 09 |
| `result_y` | 0/1 | post | settlement |
| `act_k`, `act_bf`, `act_csw` | num | post | same-start strikeouts, batters faced, CSW |
| `k_deficit` | int | post | `rung − act_k` on a miss, else 0 |
| `pm_tag` | str | post | `HIT`; else `SHORT_OUTING` if `act_bf ≤ bf_exp − 6`; else `CSW_COLLAPSE` if `act_csw ≤ csw_s − 0.05`; else `CONVERSION_MISS` |
| `live_ok` | bool | — | always `false` |

### 10.2 Ticket row: `cla444.mlb01.csw_postmortem.ticket.v1` (spec)

`ticket_id`, `slate`, `label`, `stake_usd`, `n_legs`, `n_mlb_k_legs`, `prod_booked_p`, `result`, `missed_legs[]` (leg keys), `miss_tags{SHORT_OUTING, CSW_COLLAPSE, CONVERSION_MISS, UNATTRIBUTABLE_NO_PRICE}`, `safer_rung_available[]` (leg keys where rung r − 1 was quoted at placement), `rescuable_by_safer_rung` (count of misses with `k_deficit = 1` and a quoted lower rung), `lint_codes[]`.

### 10.3 Pre-bet lint codes

These extend CLA-350's `stage_ticket_lint`:

| Code | Level | Condition |
|---|---|---|
| `K_YES_NOT_PROT` | BLOCK | strikeout YES leg not in a `*PROT` series (inherited) |
| `K_FLOOR_SAFER_RUNG_AVAILABLE` | WARN | rung r − 1 for the same pitcher is quoted, under cap, and not used |
| `K_FLOOR_SEPTEMBER` | WARN | strikeout floor with slate month 09; booked p shown as mid − 0.03 |
| `CSW_KEY_FORBIDDEN` | INFO | any selection log shows CSW/SwStr/called-strike rate/CSW trend used as veto or tie-break |
| `TAIL_NO_OVER_LOW_CSW` | WARN | NO Over close+7/+8 game total with both starters' mean as-of CSW < 0.276864 |
| `MLB_LEG_NO_PRICE` | BLOCK (audit) | any MLB leg without a recorded ask and mid at placement |

### 10.4 Prototype (Python, desk-written, **not executed**: `python3` needed approval in this runner)

```python
CUT = dict(csw=(0.273721, 0.289983), bf=(21.899624, 23.285714), gap=(-0.012079, 0.010761), c2=(0.276864, 0.287503))
A, B = -0.269345, 1.739631

def pre_tags(leg):
    t = []
    c = leg["csw_s"]
    t.append("CSW_T1" if c < CUT["csw"][0] else "CSW_T3" if c > CUT["csw"][1] else "CSW_T2")
    if c < CUT["csw"][0] and leg["bf_exp"] < CUT["bf"][0]:
        t.append("LOWCSW_SHORTLEASH_LEAD")
    if leg["k_s"] - (A + B * c) > CUT["gap"][1]:
        t.append("K_OVER_CSW")
    if leg["slate"][5:7] == "09":
        t.append("SEPTEMBER")
    return t

def pm_tag(leg):
    if leg["result_y"] == 1:
        return "HIT"
    if leg.get("yes_ask") is None:
        return "UNATTRIBUTABLE_NO_PRICE"
    if leg["act_bf"] <= leg["bf_exp"] - 6:
        return "SHORT_OUTING"
    if leg["act_csw"] <= leg["csw_s"] - 0.05:
        return "CSW_COLLAPSE"
    return "CONVERSION_MISS"

def lint_ticket(ticket, quotes_by_key, starters_csw):
    codes = []
    for lg in ticket["legs"]:
        if lg["kind"] == "K_FLOOR":
            if not lg["series"].endswith("PROT"):
                codes.append(("BLOCK", "K_YES_NOT_PROT", lg["key"]))
            lower = quotes_by_key.get((lg["slate"], lg["game_pk"], lg["pitcher"], lg["rung"] - 1))
            if lower and lower["bid"] > 0 and not lower.get("at_cap"):
                codes.append(("WARN", "K_FLOOR_SAFER_RUNG_AVAILABLE", lg["key"]))
            if lg["slate"][5:7] == "09":
                codes.append(("WARN", "K_FLOOR_SEPTEMBER", lg["key"]))
        if lg["kind"] == "TOTAL_NO_OVER" and lg["k_over_close"] >= 7:
            c2 = sum(starters_csw[lg["game_pk"]]) / 2
            if c2 < CUT["c2"][0]:
                codes.append(("WARN", "TAIL_NO_OVER_LOW_CSW", lg["key"]))
        if lg["sport"] == "mlb" and (lg.get("ask") is None or lg.get("mid") is None):
            codes.append(("BLOCK", "MLB_LEG_NO_PRICE", lg["key"]))
    return codes
```

Fixture check (by hand on the saved shadow file): the first September 85c+ floor row carries `SEPTEMBER`, and every row with `result_y = 1` has `pm_tag = HIT`. The jq pass S that wrote the file is the reference implementation (README, pass S).

## 11. Promotion criteria (none met today)

Every gate needs forward data from the 2027 MLB season, Blaine's sign-off and an entry in the multiple-testing ledger. 2026 is now in-sample for every leg-level lead in this brief.

| Gate | Candidate | Forward requirement |
|---|---|---|
| P1 | F2 September haircut | 2027 September 85c+ YES floors: excess ≤ −2.0 pp with date-clustered t ≤ −3.0 on n ≥ 400 legs, **or** a pooled 2026+2027 t ≤ −3.0 where 2027 alone has the same sign. Keep September 15 to 30, 2027 as an untouched holdout until P1 is judged. |
| P2 | F6 `LOWCSW_SHORTLEASH_LEAD` tilt | 2027 April to July forward: tagged 85c+ floors excess ≥ +2.0 pp, t ≥ 3.0, n ≥ 350, and positive inside rung 2 alone. Paper-test on single contracts first. Booked probability stays at the mid until promotion. |
| P3 | F7 `TAIL_NO_OVER_LOW_CSW` | First on 2026 games (never used for tails): high-minus-low M0 residual at k = 7 ≤ −2.0 pp with z ≤ −2.0 **and** the same sign within the middle strikeout-rate tercile. Then 2027 forward with t ≥ 3.0. If either control fails, retire the family. |
| P4 | F5 ledger fields | Engineering, not a model: Blaine approves; then any MLB ticket missing a price is BLOCKed by the audit. |

Retire the CSW family as a selector (`hypothesis_families.jsonl`) if P2 and P3 both fail. It would then be the fifth consecutive null across CLA-165, 255, 350 and 444.

## 12. Multiple-testing ledger (this brief)

| Pass | Looks |
|---|---|
| A veto table (13 rules × all/H1/H2) | 39 |
| B tier collapse and V12 within rung | 9 |
| K ticket replay (5 variants × 3 k) | 15 |
| T1 main-total tiers | 9 |
| T2 tail contrasts (3 k × 3 season sets) | 9 |
| T3 and T4 controls | 10 |
| R right tail | 8 |
| U safer rung, W walk-forward Brier | 2 |
| **Total** | **101** |

The largest |z| is 2.64 (2025, k = 7 tail contrast). A Bonferroni 5% two-sided bar across 101 looks needs |z| ≥ 3.48. Prior CSW-family looks are in CLA-165, CLA-255 (6 arms × 3 folds) and CLA-350 (about 210 cells).

## 13. Defects and traps found

- **Unattributable misses.** `counterfactuals_all.jsonl` gives every MLB miss on the Sep 23 ticket a `model_market_disagreement` root cause although no price or model p exists. It should be `UNATTRIBUTABLE_NO_PRICE` (F5).
- **False MLB matches.** A substring match on "mlb" matches non-MLB multivariate tickers (`KXMVECROSSCATEGORY-S20262MLBAZK…`), and `postmortem_all.json`'s single "mlb" hit is one of these. Match `KXMLB` or `"sport":"mlb"`.
- **No 2026 game-to-team table.** None is readable in the runner, so no 2026 game leg can be joined to starters. This blocks P3's 2026 test until `games_*.parquet` is decoded with the CLA-255 decoder.
- **jq precedence bug in my own pass B.** `map(select(f))|length/(length)` returns 1. It was caught and re-run; the corrected numbers are in the report.

## 14. Reproducibility

Inputs, frozen constants, program bodies and outputs are listed in `research/claude_architect/reports/CLA-444_scripts/README.md`. Files written by this brief:
- `CLA-444_scripts/res_a_veto_counterfactuals.jsonl`
- `CLA-444_scripts/g444.jsonl`
- `CLA-444_scripts/shadow_cla444_postmortem_2026.jsonl`
- `CLA-444_scripts/README.md`
- this report

No production file, database, daemon, ledger or queue was modified.
