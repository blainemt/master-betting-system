# CLA-165: Walk-forward validation of CSW % (catalog item MLB-01)

Claude Architect, Worker 5. Written 2026-12-27. Research only: no production code, bets, RFQs, databases or daemons were touched.

## Verdict

**Reject for promotion. Keep as a logged shadow field only.**

CSW % (called strikes plus whiffs per pitch) should not become a selector, a veto, or a probability input for protected strikeout floors, NO ceilings, right-tail breakout legs, tail-total boosters or Dabble legs when MLB resumes in 2027.

One limit comes first, because it shapes everything below. **The single-feature test of CSW alone was not run.** The per-start CSW tables on disk are zstd parquet (`research/freebuff_runs/fbq529_work/sc_agg/pg_2023..2026.parquet`), and this runner refuses both Python and DuckDB. Every multi-season result I could read has CSW inside a bundle of several dozen features. So the evidence is: (a) chronological walk-forwards of bundles that contain CSW, re-scored here on the 90%+ zone season by season; (b) one CSW-only selector tested against real 2026 Kalshi quotes with a price-matched placebo; (c) a within-game test on one day of pitches. The script that would isolate CSW is written and saved but has never been executed (section 11).

What the evidence says:

| Question | Result | Sample |
|---|---|---|
| Does the bundle holding CSW raise protected-floor accuracy (YES 2+ and 3+ strikeouts rated 90%+)? | No. Hit rate went from 94.57% to 94.37%, lower in all three test seasons. The legs the bundle added to the 90%+ zone hit about 88.0%. | 14,960 and 15,409 legs, 2024 to 2026 |
| Does it make NO ceilings safer (NO 7+ to 10+ rated 90%+)? | No. 95.77% before, 95.73% after. | 34,588 and 35,015 legs |
| Does a model with the CSW bundle score better on real Kalshi strikeout legs? | No. Brier 0.1668 without, 0.1680 with (rungs 1+ to 12+); worse at 13 of 14 rungs. The Kalshi mid beats both at 0.1615. | 28,604 quoted legs, 184 dates, 2026 |
| Does a high-CSW flag pick better right-tail YES legs, or mark NO ceilings to avoid? | No. Flagged minus price-matched placebo: +0.23 point on YES (z 0.2), −0.32 point on NO (z −0.3). | 4,193 flagged legs, 1,603 starts |
| Does CSW through the first nine batters predict strikeouts in the rest of the start? | No. Correlation −0.02. | 30 starts, one day |

No test showed a gain at the 90%+ zone, and the direction was slightly negative in most of them. The expected size of a CSW-only effect on a floor leg (a few tenths of a point) is also below what three seasons can detect at leg level (about 1.3 points), so a leg-level "win" for CSW would more likely be noise than signal.

Scope: MLB only. CSW has no counterpart in the other five core sports (NBA, NFL, NHL, NCAAB, NCAAF), and nothing here touches any sport outside the six.

Evidence labels used below: **[M]** computed in this session from files on disk; **[R]** read from an existing result file without recomputation; **[D]** derived by arithmetic from [M] or [R] numbers; **[P]** a prior that no file on disk verifies.

## 1. What was asked and what could be run

The brief asks for a chronological walk-forward of CSW %, scored on hit rate, calibration and Brier for 90%+ legs, protected floors, NO ceilings and tail-total boosters, with bucket tables, sample sizes and a promote or reject verdict.

| Source | Content | Readable here? | Used for |
|---|---|---|---|
| `fbq529_work/sc_agg/pg_2023..2026.parquet` | Per pitcher-game pitch counts: pitches, called, whiff, swing, strikeouts | No (zstd parquet; Python and DuckDB refused) | Nothing. This is the file the decisive test needs |
| MLB specialist walk-forward, flattened in `CLA-070_scripts/wf_buckets.jsonl` | Calibration buckets by rung, season and feature set, 2024 to 2026 | Yes | Section 3 |
| FBQ-833 JSON | Three season folds with and without a CSW bundle; 28,604 real 2026 Kalshi strikeout quotes scored by rung; a high-CSW cell with placebo; an interaction sweep | Yes | Sections 4 to 7 |
| FBQ-529 JSON | Season walk-forward of a model whose base set already holds three CSW terms | Yes | Section 4.2 |
| `CLA-070_scripts/sc_slim.jsonl` | One day of pitch-level Statcast (2025-07-04, 4,424 pitches, 30 starters) | Yes | Section 8 |

There is no placed strikeout leg to audit. The loss-autopsy ledger and the graded Dabble leg file contain no MLB legs, the December forward tracker has no MLB rows (off-season), and the one ticket in `data/real_kalshi_combos.jsonl` that mentions MLB carries moneyline legs on games of September 23, 2026 [M]. All leg evidence is therefore from backtests and from archived 2026 Kalshi strikeout quotes.

## 2. Definitions

- **CSW, strict**: (called strikes + swinging strikes + blocked swinging strikes) / pitches. This is the catalog definition.
- **CSW, as stored on disk**: (called + `whiff`) / pitches, where `whiff` also counts foul tips and missed bunts (`fetch_statcast_agg.py` line 14; the specialist's `starter_features_v2.py` line 12 does the same). On the one-day sample the stored version reads 28.10% against 27.03% strict, and the gap per starter runs from 0 to 3.06 points [R, CLA-070]. Strict CSW cannot be rebuilt from the stored aggregates. Every multi-season number in this report uses the stored version.
- **Protected floor**: a YES leg on "at least 2" or "at least 3" strikeouts that the model rates 90% or higher. Under the standing rules any such Kalshi leg would carry *PROT and the ticket would keep Protected Picks enabled.
- **NO ceiling**: a NO leg on "at least 7" through "at least 10" strikeouts rated 90% or higher on the NO side. A miss is a blow-up start.
- **Right-tail breakout**: a YES leg on a high alternate strikeout rung (mean ask about 13c).

## 3. Three-season walk-forward at the 90%+ zone [M]

Source: the MLB specialist's model, which for each test season T trains on earlier seasons and builds every feature from games dated before the game being predicted [R, CLA-070]. Two feature sets are compared:

- **v1**: strikeouts per batter faced, recent starts, rest, opponent strikeout rate, umpire, park, temperature. No CSW.
- **v1 + pitch bundle** (`v2nolu`): adds the pitch-level part of the specialist's 52-feature second version (its confirmed-lineup features are left out). Five of the added features are CSW (career, season, last three starts, last five starts, five-start trend); the rest are whiff, zone and chase rates, pitch-group mix, velocity and pitch-count leash.

### 3.1 Protected floors: YES 2+ and 3+ strikeouts rated 90% or higher

| Test season | v1 legs | v1 predicted | v1 hit | Bundle legs | Bundle predicted | Bundle hit | Change in hit (points) | Legs added | Misses added | Hit rate of added legs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024 | 5,107 | 94.83% | 94.71% | 5,246 | 94.79% | 94.42% | −0.29 | +139 | +23 | 83.5% |
| 2025 | 4,881 | 94.74% | 94.57% | 5,023 | 94.71% | 94.39% | −0.18 | +142 | +17 | 88.0% |
| 2026 | 4,972 | 94.67% | 94.41% | 5,140 | 94.73% | 94.32% | −0.09 | +168 | +14 | 91.7% |
| All | 14,960 | | 94.57% | 15,409 | | 94.37% | −0.19 | +449 | +54 | 88.0% |

"Legs added" is the net change in the size of the 90%+ zone; the added-leg hit rate is 1 − (misses added / legs added) [D]. It is a net figure, since some legs also leave the zone.

Reading:

- The bundle rated 3% more legs at 90%+ and the zone got slightly worse in every season. The legs it promoted hit about 88%, below the 90% line they were promoted across.
- The pooled change of −0.19 point has a standard error near 0.26 point if the two zones were independent samples [D]. They are not (the same starts are scored twice), so that figure overstates the noise, but the buckets do not allow a paired error. Three seasons with the same sign cannot reach significance by themselves (sign test p 0.25).
- Both feature sets are over-confident on floors. Hit minus predicted is −0.12, −0.17, −0.26 point for v1 and −0.37, −0.32, −0.41 for the bundle. The bundle widened the gap each season.

### 3.2 NO ceilings: NO 7+ to 10+ strikeouts rated 90% or higher

| Test season | v1 legs | v1 predicted | v1 hit | Bundle legs | Bundle predicted | Bundle hit | Change in hit (points) | Legs added | Blow-ups added |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024 | 11,571 | 96.12% | 95.65% | 11,806 | 96.19% | 95.50% | −0.15 | +235 | +28 |
| 2025 | 11,611 | 96.15% | 95.63% | 11,782 | 96.13% | 95.60% | −0.03 | +171 | +11 |
| 2026 | 11,406 | 96.15% | 96.04% | 11,427 | 96.18% | 96.10% | +0.06 | +21 | −6 |
| All | 34,588 | | 95.77% | 35,015 | | 95.73% | −0.04 | +427 | +33 |

The added ceiling legs hit 92.3% overall (88.1% in 2024, 93.6% in 2025) [D], below the zone average of 95.8%. No season shows a gain large enough to matter.

### 3.3 Cell-level consistency

Splitting the lock zone into 36 cells (three seasons × six rungs × two probability bands), the bundle raised the hit rate in 15 cells and lowered it in 21, and shrank the calibration gap in 18 of 36 [M]. Among the 12 floor cells it raised the hit rate in 4 and lowered it in 8. That is what no effect looks like.

### 3.4 All rungs

Over the whole ladder the bundle did improve average scores a little: Brier 0.1326 → 0.1320 (2024), 0.1323 → 0.1320 (2025), 0.1286 → 0.1279 (2026); log loss down 0.0014 on average [R, CLA-070 from the specialist's run logs]. The gain sits in the middle of the ladder (4+ to 6+), where no protected floor or NO ceiling is placed.

## 4. A second model family, with and without the CSW bundle [M]

### 4.1 FBQ-833 season folds

FBQ-833 fits a negative-binomial strikeout model three ways. `K_BASE` (24 features) has strikeout rate, whiff per swing, contact quality, velocity, opponent and park, and no CSW. `K_CEILING` adds 43 features, six of them CSW (career, previous season, season, last five, last three, trend). Scores are for rungs 5+ to 10+, all starts.

| Fold | Train | Test | Starts | Mean Brier, K_BASE | Mean Brier, K_CEILING | Change | Rungs worse with bundle | Mean log loss, base → bundle |
|---|---|---|---:|---:|---:|---:|---:|---|
| F1 | 2023 | 2024 | 4,789 | 0.13698 | 0.25947 | +0.12249 | 6 of 6 | 0.4220 → 1.1886 |
| F2 | 2023–2024 | 2025 | 4,799 | 0.13306 | 0.13602 | +0.00295 | 6 of 6 | 0.4126 → 0.4221 |
| F3 | 2023–2025 | 2026 | 4,801 | 0.12918 | 0.12955 | +0.00037 | 6 of 6 | 0.4015 → 0.4020 |

- F1 is a fit failure, not a finding about CSW: with one training season the 67-feature model predicts a 10+ strikeout start 23% of the time against 3.8% realized. I exclude it from conclusions.
- In F2 and F3 the bundle is worse at every rung. It over-predicts strikeouts across the board: predicted minus realized is +1.4 to +2.7 points at every rung, where `K_BASE` is within 0.7 point in F3.
- The damage shrinks as training data grows (+0.0030, then +0.0004), which is the signature of extra parameters fitting noise, not of a feature carrying signal.

### 4.2 FBQ-529: when CSW is already in the base

FBQ-529's base set (30 features) already contains three CSW terms (previous season, season, last five). Its extended set adds 46 more, including career CSW and CSW trend. Pooled Brier over rungs 1+ to 12+: 0.10477 → 0.10400 on 2025 and 0.10268 → 0.10086 on 2026 [M]. The 2024 fold is broken in the same way as F1 above (base Brier 0.176 against 0.116 for a constant league rate) and is excluded.

So two model families disagree on the sign of "more pitch-level features": better in FBQ-529, worse in FBQ-833. Bundle-level results depend on what else is in the base, and none of them isolates CSW. At the floor rung, both FBQ-529 sets over-predicted 2+ strikeouts in 2026 (92.8% and 92.3% predicted against 90.7% realized on all 4,801 starts) [M].

## 5. Real 2026 Kalshi strikeout legs [M]

FBQ-833 scored its 2026 fold (trained on 2023 to 2025) against archived pre-game Kalshi quotes: 28,604 legs in its per-rung table, on up to 184 dates. The companion study on the same archive (FBQ-529) reports a median quote time 15 minutes before first pitch [R]. This is the only place where a CSW-bearing model meets real prices.

### 5.1 By rung group

| Rung group | Legs | Realized YES | Kalshi mid | Kalshi ask | K_BASE predicted | K_CEILING predicted | Brier, mid | Brier, K_BASE | Brier, K_CEILING |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Floors, 1+ to 3+ | 4,684 | 84.07% | 83.91% | 85.00% | 84.14% | 85.77% | 0.1244 | 0.1286 | 0.1294 |
| Middle, 4+ to 7+ | 16,102 | 45.57% | 45.57% | 46.42% | 44.62% | 47.48% | 0.1966 | 0.2043 | 0.2057 |
| Upper, 8+ to 12+ | 7,765 | 13.96% | 12.97% | 13.91% | 13.60% | 15.66% | 0.1108 | 0.1121 | 0.1131 |
| All, 1+ to 12+ | 28,551 | 43.29% | 42.99% | 43.91% | 42.66% | 45.11% | 0.1615 | 0.1668 | 0.1680 |

Log loss, all rungs: mid 0.4926, `K_BASE` 0.5074, `K_CEILING` 0.5106.

### 5.2 The rungs that matter for locks

| Leg | Legs | Realized on that side | Ask on that side | Realized minus ask (points) | K_BASE on that side | K_CEILING on that side | Brier mid / K_BASE / K_CEILING |
|---|---:|---:|---:|---:|---:|---:|---|
| YES 2+ | 1,504 | 89.10% | 90.02% | −0.93 | 90.14% | 91.25% | 0.0931 / 0.0965 / 0.0970 |
| YES 3+ | 3,132 | 81.58% | 82.50% | −0.92 | 81.09% | 82.98% | 0.1399 / 0.1445 / 0.1454 |
| NO 8+ | 3,422 | 83.05% | 84.53% | −1.48 | 83.26% | 81.04% | 0.1279 / 0.1300 / 0.1311 |
| NO 9+ | 2,308 | 85.96% | 89.10% | −3.13 | 87.53% | 85.53% | 0.1145 / 0.1153 / 0.1158 |
| NO 10+ | 1,304 | 90.18% | 91.78% | −1.60 | 90.02% | 88.19% | 0.0850 / 0.0856 / 0.0862 |
| NO 11+ | 538 | 92.38% | 93.30% | −0.92 | 90.86% | 88.80% | 0.0697 / 0.0699 / 0.0720 |
| NO 12+ | 193 | 94.30% | 94.50% | −0.20 | 91.76% | 90.19% | 0.0538 / 0.0532 / 0.0560 |

The NO ask is derived as 1 − YES bid, with YES bid = 2 × mid − ask [D].

Reading:

- Adding the CSW bundle made the model worse at 13 of 14 quoted rungs (the exception is 14+, five legs). On the 2+ floor it moved the calibration gap from −1.0 point to −2.2 points.
- The Kalshi mid beats both models in every group. The mid is within 0.2 point of the realized rate on floors; the ask sits about 0.9 point above it. Whatever CSW knows about a starter, the market price already carries more.
- Every lock-relevant leg in this table hit below its ask. That is a pricing fact about the 2026 strikeout market, independent of CSW, and it argues against treating strikeout floors or ceilings as free multiplier in 2027 without a per-rung check.

## 6. CSW as a selector on real quotes, with a price-matched placebo [M]

FBQ-833 also tested CSW by itself as a flag. The feature is last-five-start CSW (stored definition, shrunk toward the season value with a constant of 60 pitches). Cut-offs were fixed on 2023 to 2025: flagged if at or above the 60th percentile (28.71%), placebo pool if at or below the 40th (27.39%), then matched on price. Legs are the high alternate rungs.

| Cell | Legs | Starts | Dates | YES hit | YES ask | YES hit − ask | NO hit | NO ask (derived) | NO hit − ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| High CSW | 4,193 | 1,603 | 183 | 13.21% | 13.09% | +0.12 | 86.79% | 88.81% | −2.02 |
| Low-CSW placebo, price-matched | 3,998 | 1,821 | 181 | 12.33% | 12.44% | −0.11 | 87.67% | 89.37% | −1.70 |
| All high alternate rungs | 10,422 | 4,251 | 184 | 12.48% | 12.71% | −0.23 | 87.52% | 89.14% | −1.62 |

- **Right-tail YES**: flagged minus placebo is +0.23 point. With rungs nested inside a start, the conservative error treats each start as one observation: 0.85 and 0.77 point per cell, 1.15 for the difference [D]. z = 0.2. A high-CSW pitcher's breakout legs are priced as breakout legs.
- **NO ceiling**: flagged minus placebo is −0.32 point (z −0.3). High CSW does not mark ceilings to avoid any more than price already does. Both groups sit about 2 points under the NO ask.
- The study's "stuff" proxy, tested the same way, reads +0.14 point against the ask on 4,995 flagged legs and −0.86 on its placebo: a difference of 1.0 point at z about 0.9. Neither pitch-quality flag clears noise.

One caution on the feature itself: the constant of 60 pitches puts 88% of the weight on five starts of data [D]. Sampling noise in five starts of CSW is about 2.1 points, the same size as the plausible spread of true talent (section 9). Part of this cell's flag is therefore noise, which would bias the test toward zero. The fix is a properly shrunk season CSW, which the prototype in section 11 uses.

## 7. CSW interactions in the candidate sweep [R]

FBQ-833 swept ten interaction terms, two with CSW (CSW × umpire zone, CSW × opponent whiff). Its reported "gain" is measured against the training base rate, not against the model without the term, so every candidate passes with nearly the same number. The spread between candidates is what carries information:

| Fold | Range of gain across all ten | CSW × umpire zone (rank) | CSW × opponent whiff (rank) |
|---|---|---|---|
| F1 (2024) | 0.0050 to 0.0085 | 0.0085 (1st) | 0.0076 (5th) |
| F2 (2025) | 0.00972 to 0.00989 | 0.00989 (1st) | 0.00984 (5th) |
| F3 (2026) | 0.01028 to 0.01058 | 0.01030 (8th) | 0.01042 (5th) |

Each candidate's 95% interval is about ±0.002, six to ten times the spread between candidates in F2 and F3. The direct comparison (model with all ten interactions against the model without) moves mean Brier by +0.00015 in F2 and −0.00009 in F3 [M]. Nothing here separates a CSW interaction from "pitch count × rest days".

## 8. Within-game test: first pass through the order [M]

For a live leg the useful question is whether CSW seen early in a start predicts strikeouts later in it. On the one-day sample I split each of the 30 starts at the end of the first time through the order (the first nine batters), which is information available before any later pitch.

| Quantity | First nine batters | Rest of the start |
|---|---:|---:|
| Pitches | 1,027 | 1,603 |
| CSW (strict) | 27.3% | 26.3% |
| Strikeouts per batter | 20.4% (55 of 270) | 20.2% (86 of 426) |

| Correlation across 30 starters | r |
|---|---:|
| Early CSW with later strikeouts per batter | −0.02 |
| Early strikeout rate with later strikeout rate | −0.21 |
| Early CSW with later CSW | +0.12 |
| Early CSW with early strikeout rate (same pitches) | +0.52 |

The standard error of each correlation is about 0.19 [D], so the first three are indistinguishable from zero and the interval on the first runs from about −0.39 to +0.36. CSW describes the strikeouts that happened on the same pitches (0.52); thirty-odd pitches of it say nothing measurable about the next sixty. One day cannot rule out a modest effect, but it gives no support for a live "CSW pace" trigger.

## 9. Why a null is the expected result

- **A start's CSW is mostly sampling noise.** At 88 pitches and a 27% rate the binomial standard deviation is 4.73 points [D]; the observed spread across the 30 starters is 4.80 [R, CLA-070]. The leftover variance implies a between-starter spread under one point on this day, not distinguishable from zero.
- **It stabilises no faster than strikeout rate.** The outside sources in `research/library/FACTORS_MLB.md` put CSW's contemporaneous R² with strikeout rate at 0.67 and its stabilisation near ten starts, and say plainly that no source shows next-game lift beyond the posted strikeout line [R]. A baseline that already has strikeouts per batter and whiffs per swing holds most of what CSW measures.
- **The rolling CSW terms in the existing code are under-shrunk.** FBQ-529 and FBQ-833 shrink last-five and last-three CSW with constants of 60 and 40 pitches, giving 88% and 87% weight to the recent window [D]. If true CSW talent spreads by 2 points across starters [P], the variance-matching constant is about 490 pitches (320 at 2.5 points, 880 at 1.5) [D]. The specialist's 400 and 600 are in range; the FBQ constants are roughly eight times too small and pass noise through as "form".
- **The possible effect on a floor is small.** One point of strikeouts per batter moves P(2+ strikeouts) by about 0.9 point for an average starter (95.4% → 94.5% at 22 batters) and by about 0.35 point for a strong one (98.3% → 97.9%), on a Poisson approximation [D, P]. The part of a CSW reading that is not already in strikeout rate and whiff rate is a fraction of a point of strikeout rate. So the plausible CSW-only shift in a protected floor is a few tenths of a point.
- **Leg-level tests cannot see that.** A top-against-bottom tercile contrast inside the floor zone over three seasons (about 5,000 legs per tercile, 5.4% misses) detects 1.3 points with 80% power, before allowing for two rungs per start; inside the 95–100% band at 2+ it is 1.5 points; on one season of real Kalshi 2+ quotes it is 5.5 points [D]. CSW has to be judged on full-ladder Brier and log loss and on the mechanism, not on floor hit rates.

## 10. Impact by use

| Use | Finding | Action |
|---|---|---|
| Protected star floors (YES 2+ / 3+ strikeouts, *PROT) | Bundle with CSW lowered 90%+ hit rate in all three seasons (94.57% → 94.37%) and widened the over-confidence gap. On real 2026 quotes the 2+ floor hit 89.1% against a 90.0c ask | Do not use CSW to admit a floor. Anchor on the Kalshi mid; require the model to agree, not to override |
| Right-tail breakouts (YES high rung) | High-CSW flag: +0.23 point against placebo, z 0.2 | No tilt |
| NO ceilings | Bundle: 95.77% → 95.73%. High-CSW NO legs: −0.32 point against placebo, z −0.3 | No veto. If a ceiling rung is at its exposure cap, move to a different pitcher at the same rung; CSW gives no reason to drop to a tighter rung |
| Independent tail-total and spread boosters | Not testable here (no per-start CSW readable). Bound: a starter one spread above average in CSW (+2 points [P]) is worth perhaps 0.10 to 0.15 run over his outing [P]; with CLA-121's tail slope of 0.355 logit per run that moves a NO Over tail by about 0.2 point [D], before the closing total's own pricing of the starter. CLA-121 found starter features add nothing beyond the close | Reject. Do not add to the booster builder |
| Dabble 16-leg accuracy | No MLB Dabble legs on disk. If all 16 legs came from the floor zone, 94.57% per leg gives a 40.9% slip and 94.37% gives 39.6% [D]; the bundle's direction costs 1.3 points, and it is not distinguishable from zero | No change to the 16-leg builder |
| Combo multiplier efficiency | Realized ÷ ask per leg in 2026: YES 2+ 0.990, NO 9+ 0.965, NO 10+ 0.983, NO 11+ 0.990; high-CSW NO cell 0.977 against placebo 0.981 [D]. Per $100 at the 2+ ask the expected return was $98.98 | A CSW flag does not raise multiplier efficiency. Strikeout legs as a class paid slightly under their price in 2026 |
| Pre-bet audit | No gate value | Log the fields in section 12 beside each strikeout leg; show them, do not block on them |
| Post-mortem | Same-start CSW correlates 0.52 to 0.56 with same-start strikeouts, so it describes a miss well | Use realized CSW as a descriptive tag ("stuff was missing" against "early hook") in loss write-ups only. It is known after the game, so it can never feed a pre-game number |

## 11. The decisive test, specified and prototyped (not run)

File: `research/claude_architect/reports/CLA-165_scripts/cla165_csw_walkforward_proto.py`. **Never executed**; the runner refuses Python. Column names come from the parquet footers; values were not seen.

**Data.** `sc_agg/pg_{season}.parquet` (pitch counts per pitcher-game), `box_starters_{season}.parquet` (starter flag, strikeouts, batters faced), `games_{season}.parquet` (date, start time), seasons 2023 to 2026.

**Feature definitions.** All sums run over the pitcher's starts dated before the start being predicted. `shr(x, n, prior, m) = (x + m·prior) / (n + m)`.

```
csw_c     = shr(called + whiff, pitches; prior = previous-season league rate, m = 500 pitches)     career to date
csw_s     = shr(called + whiff, pitches over this season; prior = csw_c, m = 500)                  primary feature
csw_l5    = shr(called + whiff, pitches over last 5 starts; prior = csw_s, m = 500)
csw_trend = csw_l5 − csw_s
cs_s      = called / pitches, same shrinkage (m = 500)                                             called-strike part
sw_s      = whiff / pitches, same shrinkage (m = 400)                                              swinging part
whiff_s   = whiff / swings (m = 150)                                                               control
k_c, k_s, k_l5 = strikeouts / plate appearances (m = 110)                                          baseline
bf_exp    = mean batters faced over last 5 starts (previous-season league mean if none)            baseline
```

League priors come from the previous season only (fixed constants for 2023). The constants 500, 400, 150 and 110 are starting values; the first run should re-estimate them from the between-pitcher variance in the training seasons.

**Arms.** Each adds one thing to the baseline `B0 = {k_c, k_s, k_l5, bf_exp, log(1 + prior starts)}`:

| Arm | Adds | Question |
|---|---|---|
| A1 | `csw_s` | Does CSW add to strikeout rate? |
| A2 | `cs_s`, `sw_s` | Does the two-part split beat the sum? |
| A3 | `csw_s`, `csw_trend` | Does recent form add? |
| A4 | `whiff_s` | Control: whiff per swing only |
| A5 | `whiff_s`, `csw_s` | Does CSW add beyond whiff? |
| A6 | `whiff_s`, `cs_s` | Is the called-strike part the new information? |

**Model and folds.** One ridge logistic per rung (2+ to 10+), features standardised on the training seasons. Test 2024 on 2023; test 2025 on 2023–2024; test 2026 on 2023–2025.

**Scores per arm, season and region** (floors: YES 2+, 3+ at 90%+; ceilings: NO 7+ to 10+ at 90%+): legs, predicted, hit, Brier; paired Brier difference against `B0` on legs either arm rates 90%+, with a 95% interval from resampling whole dates (2,000 draws); legs added to and dropped from the zone with their hit rates; 90–95 and 95–100 band tables. A tercile test reports hit minus baseline probability inside the baseline's lock zone by `csw_s` tercile, with cuts taken from the training seasons.

**Checks before trusting any output.** Starts per test season near 4,789 / 4,799 / 4,801 and realized 2+ rates near 91.8% / 92.3% / 90.7% (the values in FBQ-833 and FBQ-529).

**Real-quote extension.** Join `kalshi_k_quotes.parquet` (pre-game `yes_bid_pre`, `yes_ask_pre`, `floor_strike`, `result`) through `kalshi_k_meta_mapped.parquet`, keep quotes under 5c wide (wide quotes overstate hit rate, CLA-125), and repeat the tercile test against the mid. The pitcher key in the mapped file was not read, so this join is not in the prototype.

## 12. Shadow-output schema

One row per starter per rung per capture, appended to a new file (suggested `research/shadow/mlb_csw_shadow.jsonl`; nothing was created). No stake is attached and no gate reads it.

| Field | Type | Meaning |
|---|---|---|
| `capture_ts` | ISO-8601 UTC | When the row was written; must precede `first_pitch_ts` |
| `first_pitch_ts`, `game_pk`, `pitcher_id`, `pitcher_name`, `team`, `opp` | | Game identity |
| `sport` | string | Always `MLB` |
| `rung`, `side` | int, `yes`/`no` | Strikeout rung and the side considered |
| `leg_class` | string | `floor`, `ceiling`, `right_tail`, `other` |
| `prot` | bool | True for every YES player prop (standing rule) |
| `kalshi_bid`, `kalshi_ask`, `kalshi_mid`, `quote_width` | float | Pre-game quote; rows 5c or wider are kept but flagged |
| `p_b0`, `p_a1_csw`, `p_a2_split` | float | Baseline and arm probabilities on `side` |
| `csw_s`, `cs_s`, `sw_s`, `csw_trend` | float | Features from section 11 |
| `csw_num`, `cs_num`, `sw_num`, `pitches_den` | int | Season-to-date counts behind them |
| `csw_def` | string | `strict` or `foul_tip_incl` |
| `csw_z` | float | (`csw_s` − league mean) / league spread, both from the previous season |
| `csw_tercile` | `low`/`mid`/`high` | Cuts from the previous season (33rd and 67th percentile). For reference, the stored-definition last-five cuts for 2023–2025 were 27.39% (40th) and 28.71% (60th) |
| `n_prior_starts` | int | Starts behind the features |
| `source`, `source_capture_ts` | | Where the counts came from and when |
| `stake_usd` | float | Always 0 in shadow |
| `result`, `actual_k`, `graded_ts` | | Filled after the game |
| `csw_game` | float | Realized same-start CSW, post-mortem only |

## 13. Promotion criteria

CSW moves out of shadow only if every line holds. Failing P1 on the backtest ends the work: keep logging the raw counts and run no further CSW tests in 2027.

| # | Criterion | Threshold |
|---|---|---|
| P1 | Full-ladder gain of a single-feature arm (A1, A2 or A5) over `B0`, rungs 2+ to 10+, pooled 2024–2026 | Log loss better by at least 0.0005, date-resampled 95% interval excluding zero, same sign in each season. (The whole pitch-level bundle gave 0.0014) |
| P2 | Lock zone, floors and ceilings separately | Upper bound of the paired Brier difference at or below zero; legs the arm adds to the 90%+ zone hit at least 92% on at least 300 legs. (The existing bundle's added floor legs hit 88.0%) |
| P3 | Calibration per season and region | Hit minus predicted within 0.5 point in the 95–100 band and within 1.0 point in 90–95 |
| P4 | Real 2026 quotes under 5c wide | Arm Brier no worse than `B0` on floors (1+ to 3+) and upper rungs (8+ to 12+). The arm replaces the mid as anchor only if its Brier is at or below the mid's (0.1244 floors, 0.1108 upper) |
| P5 | Forward shadow, 2027 season | At least 60 dates and 1,500 starts captured before first pitch. A flag becomes a tie-breaker between otherwise equal legs at flagged-minus-unflagged residual (hit − mid) of +1.0 point with date-clustered z of 2 or more; it becomes a veto at 2.0 points and z of 3 or more |
| P6 | Multiplicity | Holm correction over 6 arms × 2 regions |

Promotion would change which legs are eligible, never the stake rule; dollar sizing stays with the existing sizing logic.

## 14. Limits

- The CSW-only ablation is unrun. The verdict rests on bundles that contain CSW, one real-quote flag test, and one day of pitches. A bundle null does not prove a single-feature null: other terms can add enough noise to hide it. Section 9 explains why I still expect a null, and section 11 is the test that would settle it.
- The lock-zone tables come from calibration buckets, so the before-and-after comparison is unpaired and miss counts are rebuilt from rounded rates (within about one leg per bucket). Lock-zone Brier needs the per-leg predictions, which are in parquet.
- Buckets are folded onto the favoured side. For strikeout floors this is harmless; CLA-070 documents the effect on outs floors, which this report does not use.
- All multi-season CSW values use the stored definition with foul tips. The strict definition might behave differently; the per-starter offset of 0 to 3 points adds noise to every stored value.
- The real-quote evidence is one season (2026) of one market. The standard errors quoted for the flag test treat each start as one observation; date clustering would widen them slightly.
- The within-game test has 30 starts from one date.
- The 2026 season used the challenge system for balls and strikes [R, CLA-070]; called-strike rates before and after may not be comparable, which is one more reason to carry `cs_s` and `sw_s` separately.
- Priors marked [P] (the spread of true CSW talent, runs per point of CSW) are not verified by any file on disk.

## Appendix: reproduction

Programs and input paths are in `research/claude_architect/reports/CLA-165_scripts/README.md`. All were single-line `jq` runs over the files listed in section 1. No database, production module or network source was opened.
