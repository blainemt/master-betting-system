# MR-49 REPORT — gate-subset recheck of MR-47 (Blindspots pass 111)
Model Researcher, Wed Dec 9 2026, ~10:40 PM PT. Paper only; no production code, gate or calibrator touched. PREREG committed first (cd5f16874). Scripts: `reproduce.py` (registered analysis, reads MR-47's committed `F_legs.csv`), `exploratory.py` (**not preregistered**, labelled below). Game-clustered bootstrap, B=2000, seed 20261203; leg-weighted unless noted. Everything is exposed/in-sample, nothing promoted.

## Bottom line
1. **Blindspots' numbers reproduce.** GATE12 = 12 legs / 9 games, the exact 12 legs it lists. Hit .917, ask .902, p_anch .926, ladder .897, anch−ladder **+2.88pp [+2.10, +3.46]** (theirs [+2.08, +3.48]; the endpoint differences are seed-only), 12/12 legs and 9/9 games above the ladder. Same-ask-band rejected legs: 24 / 24 games, −7.47pp [−9.77, −5.21]. All 89 F_legs: −6.44pp [−8.95, −4.23]. MR-47's registered F1 (51 legs / 45 games, game-mean) reproduces at −6.98pp [−9.26, −4.86].
2. **The registered decision rule passes (CI lower bound +2.10 > 0), but the rule cannot discriminate.** The gate admits `ask < p_anch ≤ ask + .05`, so p_anch − ask is forced into (0, .05] and averages **+2.46pp [+1.79, +3.11]** on admitted legs. The gap vs the ladder is that plus the ladder's own offset from the ask (−0.42pp [−0.85, +0.27] here): 2.46 + 0.42 = 2.88. Placebo models that carry no information beyond the ladder produce the same gap under the same gate (exploratory section): mean +2.63 to +3.07pp, with 33–54% of placebo draws at or above the observed +2.88. So "systematic on selected legs" is true as arithmetic and says nothing about model bias.
3. **The ladder is not shown better than p_anch on the 12 legs (n=12 can't).** Hit .917 vs p_anch .926 (−0.96pp [−22.4, +8.1]), vs ladder .897 (+1.92pp [−19.4, +10.9]), vs ask .902 (+1.50pp [−19.7, +10.3]). Brier anch − ladder +.0019 [−.0060, +.0205]; log loss +.0121 [−.0351, +.1238]. One leg (MARQ50) is the entire contrast: without it hit is 11/11.
4. **What the gated subset does show, independent of selection:** the ladder prices these legs at the ask (ladder − ask −0.42pp, mid − ask −1.29pp [−1.63, −0.83]). No edge credit is warranted by the ladder or mid on them; the model's +2.46pp over the ask is inside the gate's construction. Blindspots' practical recommendation (price the admitted legs at the ladder, no edge credit) stands. Its statement that the bias is "systematic" is overstated for the reason in 2.

## Counterarguments first
- **Selection by construction (registered check 1), quantified.** On the 36 in-band legs (ask .85–.95): (a) the mirror rule `ask < p_ladder ≤ ask + .05` admits only **4 legs** (the ladder is fit to mids and rarely sits above the ask), and its ladder − anch gap is +2.67pp [−1.06, +6.38], the same size as the +2.88 on the model side (n=4, CI useless). (b) The registered MID_SEL row is empty by construction (mid ≤ ask always), so it does not exist. (c) Exploratory placebos (not preregistered), 2,000 draws each, restricted to the 36 in-band legs and the same gate:
  | placebo p | legs selected (mean) | mean gap vs ladder | 2.5–97.5% | share ≥ observed 2.88 |
  |---|---|---|---|---|
  | ladder + resampled residuals (population bias −6.44pp kept) | 6.6 | +2.63pp | [+1.38, +3.81] | .334 |
  | ladder + centred residuals | 7.7 | +2.94pp | [+1.56, +4.57] | .499 |
  | p_anch permuted within the band | 7.9 | +3.07pp | [+1.83, +4.78] | .536 |
  Observed +2.88 is at the placebo mean. The registered rule's lower bound (+2.10) lies inside the placebo range, so "CI lower bound > 0" is passed by noise-only models; it was never a valid test. Inference limit: the placebos assume residuals independent of ask/ladder, which they are not exactly.
- **Where the gap comes from (decomposition, registered).** sd part Φ((X−S_fit)/11.1734) − p_ladder = **+2.77pp [+1.95, +3.47]**, remainder (centre, cap vs p_pre) +0.12pp [−0.11, +0.36]; so it is all anchor-sd vs ladder-sd. Population: sd part +0.93pp, remainder −7.37pp. The gap in the population comes from the .957-ceiling reliability map; on admitted legs the p_pre is the .9571 ceiling in 11 of 12 (DUKE45 .8665), so p_anch = Φ at the narrow sd and the gate picks the rows where that Φ happens to land in (ask, ask+.05].
- **F_legs is not the live gate population.** Real gate09 (`research/live_snipe/dec09_hp/gate09.py`) ran once, on Dec 9. 8 of the 12 replica legs come from Dec 3/4/8 pools whose builders used different rules, so they are counterfactual admissions, not placed-leg history. In the Dec 9 pool only 4 of the 12 (MICH22, MARQ50, XAV49, XAV44); the real gate09 admitted MARQ50 and XAV49 only. 9 of the 12 are in MR-47's registered F1 (VCU41 is a fit-line leg; DUKE45 and HP41 have rung − DK spread 13–14 < 15).
- **n.** 9 games, 1 miss. Bootstrap CIs on realized hit−ask run −19.7 to +10.3pp.

## Gate-rule match (gate09.py vs the Blindspots replica)
Numeric conditions match exactly: `0.85 ≤ ask < 0.95`, `pre > ask`, `pre ≤ ask + 0.05` (gate09 uses the pool's `pre`, F_legs uses `p_anch`; on the 5 Dec 9 legs present in both, p is identical to 0.0000, max |Δask| .01). **Differences (mismatches to report):**
1. gate09 also requires `src == 'model'`, drops CBB total YES/overs, keeps **one rung per ladder (highest pre, ties higher ask)** and ≤ 2 legs per game. The replica has none of this. Applying one rung per game to the 12 leaves **9 legs / 9 games**: hit .889, anch − ladder **+2.47pp [+1.82, +3.13]**, ask .913, p_anch .937, ladder .912 (GATE_REAL). Same sign, nearly the same magnitude.
2. Snapshot timing: F_legs uses the 14:13 PT cbbpool ask; gate09 ran on the 14:20 fw_pool. MICH22: F_legs ask .91 → admitted; fw_pool ask .92, pre .9135 ≤ ask → real gate09 **rejected** it. The replica over-admits at least that leg.
3. Real gate09 admitted 7 legs (CSN11, MARQ50, BYU21, GONZ58, UTAH32, XAV49, MURR68). Only MARQ50 and XAV49 are in F_legs because MR-47 required a final in games.parquet at 9:15 PM PT and the other five games were unfinished then. This is a selection-by-completion hole in MR-47's Dec 9 cohort. Exploratory fix: on the real 7 legs with now-final results (ladder fits from MR-48): anch − ladder **+2.36pp [+1.43, +3.29]**, anch − ask +2.18pp [+1.55, +2.91], ladder − ask −0.17pp [−0.67, +0.36], hit 6/7, hit − ask −5.29pp [−33.9, +10.4].
4. Dec 9 completed (all finalized Dec 9 spread-NO legs with DK favorite and rung − DK spread ≥ 15, 36 legs / 27 games; reproduces the 16 shared F_legs rows exactly): replica-gated 11 legs / 7 games: anch − ladder +3.19pp [+1.68, +3.95], hit .909 (10/11), hit − ask −0.55pp [−27.5, +8.9]. Population on that set: −3.79pp [−7.17, −1.30].
5. GATE3 upstream (pp4.py rationale `[ask−0.03, ask+0.05)`, `ask ≥ 0.78`) is looser than gate09 and was not replicated.

## Check 2: which probability is better on the admitted legs (GATE12, n=12 / 9 games)
| quantity | mean | hit − it, pp [CI] |
|---|---|---|
| hit | .9167 | |
| ask | .9017 | +1.50 [−19.7, +10.3] |
| p_anch | .9263 | −0.96 [−22.4, +8.1] |
| ladder | .8974 | +1.92 [−19.4, +10.9] |
| mid | .8887 | +2.79 [−18.6, +11.6] |
Scores (positive = first is worse): Brier anch − ladder +.0019 [−.0060, +.0205]; anch − ask +.0023 [−.0046, +.0181]; ladder − ask +.0003 [−.0020, +.0019]. LL anch − ladder +.0121 [−.0351, +.1238]. The point estimates favour the ladder/ask by a hair, the intervals do not separate them. Without MARQ50 (11 legs, all hit) the sign flips and the CI is degenerate (Brier anch − ladder −.0051 [−.0064, −.0030]), which is the single-leg sensitivity, not evidence. Population (89 legs): hit − p_anch +2.76pp [−7.0, +11.1], hit − ladder −3.68pp [−13.0, +4.2], Brier anch − ladder +.0011 [−.0164, +.0155]: the model is the *less* optimistic one in the population, the ladder the more optimistic.

## Check 3: wider sd (about 12.0–12.5)
- **Regime:** 11 of 12 admitted legs have |S_fit| ≥ 15 (92%) versus 48% of all F_legs; mean ladder sd on admitted legs 12.77 vs 11.65 in the population. So MR-47's history finding (residual sd 11.1 below |S|=15, about 12.3 at 15–25, 12.8 at 30+; far NO rungs overconfident by 1.8–2.4pp at sd 11.2, calibrated at 12–12.5) is about exactly this regime. It applies to the admitted legs.
- **Effect (registered approximation:** p′ = min(p_pre, Φ((X−S_fit)/sd′)); max |p_anch − that at sd 11.1734| = .0091 over all 89 legs and .0080 over the 12, so the approximation is within 1pp):
  | anchor sd | same 12 legs repriced: anch − ladder | gate re-applied: legs / games | gap on re-gated survivors |
  |---|---|---|---|
  | 11.1734 | +2.65pp [+1.94, +3.24] | 12 / 9 | +2.65pp |
  | 12.0 | +1.31pp [+0.47, +2.04] | 9 / 7 (VCU41, DUKE50, DUKE45, HP41, WASH37, DEP47, MARQ50, XAV49, XAV44) | +1.74pp [+0.91, +2.43] |
  | 12.5 | +0.43pp [−0.42, +1.19] | 5 / 4 (DUKE50, WASH37, MARQ50, XAV49, XAV44) | +1.38pp [+0.18, +2.23] |
  (the +2.65 at 11.1734 versus +2.88 is the approximation, 0.2pp.) A wider sd closes 50–85% of the gap on the same legs and the gate then re-selects the next legs that clear `p > ask`, so a positive gap on survivors remains (selection again). Population gap: −6.46 / −6.92 / −7.23pp at 11.17 / 12.0 / 12.5. **MARQ50 survives the gate at 12.0 and 12.5** (see MR-48), so sd 12.0 would not have removed it.
- MR-47's history rule for promoting an sd change failed (2026 alone not significant), so this is a candidate for forward testing only, as MR-47 stated.

## Revised verdict scope for MR-47
- **Population (MR-47's registered question): "not systematic" holds.** Recomputed F1 anchored − ladder −6.98pp [−9.26, −4.86] (game-mean) / −6.33pp [−8.69, −4.21] (leg-weighted); above the ladder in 24% of games. Confidence: high on the sign.
- **Placement-relevant gated subset: the model is above the ladder on every admitted leg (12/12 legs, 9/9 games, +2.88pp [+2.10, +3.46]; 9 legs, +2.47pp [+1.82, +3.13] with the real one-rung rule; 7 real Dec 9 legs +2.36pp [+1.43, +3.29]).** Confidence: high that this is true as a descriptive statement. It is **not evidence of a model bias beyond the selection rule**: placebo models without information reproduce +2.6 to +3.1pp, and the mirror selection gives the same size. Confidence: moderate (the placebo assumes residual independence; the ladder-selected mirror has n=4).
- **What is supported on the admitted legs:** (i) the ladder and mid price them at about the ask (ladder − ask −0.42pp [−0.85, +0.27]), so there is no ladder-based edge; (ii) the entire gap is anchor sd (11.17) vs ladder sd (12.8 mean), and these legs sit in the |S| ≥ 15 regime where history favours sd 12–12.5 (moderate confidence); (iii) realized outcomes, n=12, cannot separate p_anch from the ladder or the ask (low confidence).
- **Edge credit.** Blindspots' proposed rule for Bet Placer (a CBB spread NO leg needs p_anch > max(ask, p_ladder) + fee before it counts as edge) would not have excluded MARQ50 (.929 > .897), so it is a filter on *claimed edge*, not a loss-avoidance rule. I do not recommend changing the gate or the anchor now; the forward test for sd 12.0 on gate-admitted legs (Dec 10–22) should log p_ladder next to p_anch and be scored on log loss/Brier, not on the gap.
- Open limits: F_legs Dec 9 cohort excluded games unfinished at 9:15 PM (fixed in the exploratory supplement only); replica ask snapshot differs from the real gate input; placebos exploratory; 12 legs / 9 games.

## Files
`reproduce.py`, `results.json`, `gate12_legs.csv` (the 12 legs with every field), `exploratory.py`, `exploratory_results.json`.
