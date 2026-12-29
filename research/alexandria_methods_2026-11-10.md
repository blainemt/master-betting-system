# Alexandria methods review — 2026-11-10

New methods for the three live weaknesses: selected-leg overconfidence, minutes uncertainty, and same-game residual dependence. This extends [PAPERS_REVIEW.md](PAPERS_REVIEW.md), [jane_street_deep_dive_2026-11-10.md](jane_street_deep_dive_2026-11-10.md), [methods_literature_2026-11-10.md](methods_literature_2026-11-10.md), and [outside_models_review_2026-11-10.md](outside_models_review_2026-11-10.md). Sources already in those write-ups are not repeated as if they were new.

Papers were found with Firecrawl `research search-papers` (free Alexandria Research Index). No paid third-party providers, no terms accepted, no credits bought. `search` / `scrape` were not used. arXiv PDFs were pulled with curl. Credits used: **0** (100,584 remaining before and after). promotion=false; no bets.

Local tests used only saved Nov 5 / Nov 9 NBA prop panels. **Everything that needed a fit was fit on Nov 5 only and scored on Nov 9.** Numbers and scripts: [alexandria_methods_2026-11-10/](alexandria_methods_2026-11-10/).

---

## 1. Winner's curse of probabilities — ECAP (use this)

**James, Radchenko & Rava (2020), "Irrational Exuberance: Correcting Bias in Probability Estimates."** [arXiv:1910.13570](https://arxiv.org/abs/1910.13570)

This is the paper that matches our selected-leg problem most closely. Even unbiased probability estimates become too sure of themselves once you keep only the most extreme ones — exactly "pick the top-k by model edge, then report those p's as if they were unselected." They call the relative error *excess certainty*: `(true p − reported p) / min(reported p, 1 − reported p)`.

The method, Excess Certainty Adjusted Probabilities (ECAP), is a Tweedie-style empirical Bayes correction built for numbers that live in (0, 1), not for unbounded Gaussians:

1. Model the raw forecast `p̃` as Beta around the truth, with one accuracy parameter `γ` (`γ` near 0 means the raw p is already precise).
2. Estimate the *score of the marginal density of all raw p's on the menu* — this step does not need outcomes. They use a smooth spline / risk criterion so they do not have to divide by a density at the boundary, which is where selected legs live.
3. That gives `E(true p | p̃)` and `Var(true p | p̃)`.
4. The oracle then starts at the posterior mean and **pushes a little further toward 0.5** by `Var / E` (or `Var / (1−E)` if p > 0.5), and stops at 0.5. That extra shove is because they penalize relative error, not just Brier.
5. `γ` can be matched to known standard errors, or fit by Bernoulli log-likelihood on *earlier* outcomes (their NCAA example: fit on 2016, check 2017). There is also a biased-data extension if the raw p's are systematically off, not just selected.

**Why it fits us.** Our Nov 9 selected legs went 86/102 (84.3%) against a 91.4% mean forecast. Shrinkage that was *fit on the already-inspected Nov 9 slate* has failed to transfer; ECAP is supposed to be fit on a previous menu's marginal of p plus that date's outcomes, then frozen.

**Which stream.** `calibaudit` should own the frozen correction and the proper scores. `props` supplies the menu. `coach` should not promote it from one confirmation date.

**What we actually saw tonight (honest null / weak).** On Nov 5 the *full offered menu* was already calibrated: 474/951 hits (49.8%) vs mean forecast 49.8%, 2 games. ECAP therefore estimated `γ ≈ 0` and moved Nov 9 selected probabilities by about 10⁻⁵ — a no-op, and the right no-op given that training slate. A simpler logit James-Stein shrink toward the Nov 5 menu-mean logit, with shrinkage 0.05 chosen by Nov 5 log-likelihood, did move Nov 9 selected p's down by 0.9 pt (91.4% → 90.5%), cut log loss from 0.4535 to 0.4454, and cut overconfidence from +7.05 pt to +6.14 pt on n=102 selected legs, 8 games, 10 unresolved excluded. That is a real but small improvement, and it **still lost** to the already-frozen form-C haircut (c=0.10, log loss 0.3886, +0.15 pt) and to the market midpoint (0.3936, −1.20 pt) and to the 50/50 blend (0.4066, +2.93 pt). Unders still carried the miss: 55/69 (79.7%) vs 90.9% mean after the 0.05 shrink. Overs were already slightly conservative and got a bit more so.

The moment-estimator version of logit James-Stein collapsed to shrink=1 (a bad delta-method conversion of a tiny residual variance). That is a failed implementation, not a result.

**Next, not a promotion.** Re-estimate ECAP `γ` and the marginal score on a *pooled* train of all dates ≤ Nov 6 (or a walk-forward), then freeze and score Nov 9/10. Two games of already-calibrated menus cannot tell ECAP how much selected-leg excess certainty to take off a later, more overconfident night.

Related, not a substitute:

- **Zrnic & Fithian (2024), "A Flexible Defense Against the Winner's Curse"** ([arXiv:2411.18569](https://arxiv.org/abs/2411.18569)) — *zoom correction*: form a simultaneous confidence region for all candidates, then project it onto the winner. Adjusts less when the winner's gap is large. Better for a confidence interval on "the selected-leg expected hit rate" than for rewriting every contract's p. Stream: `calibaudit`.
- **Bakshi, Gao, Gao & Panigrahi (2026)** ([arXiv:2607.18545](https://arxiv.org/abs/2607.18545)) — conditional inference for top-k winners via an adaptive exponential randomization, with intervals that stay valid given the selection event. Stream: `calibaudit`, once we want intervals around selected p rather than a point haircut.
- **Efron (2011), Tweedie's formula** (pmid:22505788) and **Reid, Taylor & Tibshirani (2015)** ([arXiv:1405.3340](https://arxiv.org/abs/1405.3340)) — the Gaussian ancestors. Use ECAP instead when the object is a probability.
- **Bayesian hybrid shrinkage** ([arXiv:2511.06318](https://arxiv.org/abs/2511.06318)) — hierarchical post-hoc shrink of A/B-test winners. Same idea, different application.

---

## 2. Why market blends can beat shrink-to-0.5 — Satopää et al.

**Satopää, Salikhov, Tetlock & Mellers (2017), "Bayesian Ensembles of Binary-Event Forecasts: When Is It Appropriate to Extremize or Anti-Extremize?"** [arXiv:1705.02391](https://arxiv.org/abs/1705.02391)

If you average several probability forecasts, the usual advice is to *extremize* (push the average away from 0.5) to undo double-counting of independent information. Their Bayesian ensembles show the opposite can be right: when forecasters share a lot of information, the aggregate should **anti-extremize**, i.e. pull back toward 0.5 or toward the shared prior. A sportsbook midpoint and our model share the same box scores, injuries, and minutes narratives. So a 50/50 blend or a gap-scaled pull toward the market (form C) is not a hack — it is what a shared-information ensemble is supposed to do. Shrink-toward-0.5 (ECAP's second step) ignores that the market is a second forecast with overlapping information.

**Which stream.** `coach` / `calibaudit`. Do not refit the 50/50 or form-C weights on Nov 9 or Nov 10. The already-planned prospective Nov 10 grade remains the next real check. Tonight's Nov 9 retrospective still has form C in front, which is consistent with this paper but is not new confirmation.

---

## 3. Minutes as a process, then a distribution to push through the count model

Academic pregame NBA minutes *forecasting* papers are thin. The useful transferable pieces are about **playing-time as a stochastic process** and about **not treating minutes as a known number**.

**Thomas et al. (2013), "Competing Process Hazard Function Models for Player Ratings in Ice Hockey."** [arXiv:1208.0799](https://arxiv.org/abs/1208.0799)

Ice time is modeled with competing hazards (the processes that put a player on or off the ice). The same skeleton works for NBA minutes: substitutions, foul trouble, blowout pull, injury replacement are competing risks, not a single regression of "minutes ~ season average." A practical challenger is a mixture or hazard for "starter stays / pulled early / unexpected run" with pregame covariates (spread, rest, listed-status, recent minutes variance), then the count prop is the rate model averaged over that minutes distribution.

**"Beyond minutes played: Rotation architecture as a persistent club-level signature in elite basketball"** (PLOS One, 2026; [doi:10.1371/journal.pone.0360790](https://doi.org/10.1371/journal.pone.0360790), pmid:42945165)

Substitution sequences are a *team* habit, not only a player habit. That supports a team-level rotation/blowout factor rather than shrinking every player's minutes the same way. Stream: `props`, with `coach` keeping `MINUTES_ADJUSTMENT_ENABLED` false until a frozen, pregame-only version beats the incumbent and the market on later dates.

We already have practitioner minutes advice (Rotogrinders 75/25, Unabated conditionals, Engelmann rate priors) in the earlier methods note. The new work is to treat the residual of projected vs actual minutes as a distribution and propagate it.

**What we measured tonight.** Unique player-games with a pregame projected opportunity and a realized minute total:

| slate | player-games | games | RMSE | MAE | mean error (actual − proj.) |
|---|---:|---:|---:|---:|---:|
| Nov 5 (fit) | 27 | 2 | 4.21 | 3.09 | +1.01 |
| Nov 9 (test, frozen) | 95 | 8 | 5.24 | 4.12 | +0.05 |

A Gaussian minutes band using the frozen Nov 5 uncentered SD of 4.29 min under-covered Nov 9: empirical coverage 46.3% / 72.6% / 89.5% at nominal 50/80/95%. The two-game training SD is too tight for a later night. Among Nov 9 selected legs, the 16 misses had minutes MAE **7.19** and played **+4.38** minutes vs projection; the 86 hits had MAE 3.47 and +0.22. That matches the CLE–CHA story (players who ran long broke unders) without using Nov 9 to fit anything. We could not recompute over/under probabilities under an inflated predictive SD on Nov 9 because `original_mean` / `original_predictive_sd` are missing from that grade file.

**Next.** Refit the minutes residual SD (and, if possible, a spread- or rotation-stratified mixture) on all dates ≤ Nov 6 or a longer archive. Join means and SDs onto the eval slate *before* tip. Propagate minutes noise into the count predictive distribution, freeze, and grade later dates. Do not turn the adjustment on from this diagnostic.

---

## 4. Same-game parlays — a player-level Gaussian copula, and a team factor

**Watts (2026), "Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula Approach."** [arXiv:2611.10152](https://arxiv.org/abs/2611.10152)

This paper is aimed at the exact product question ("probability that a player has 27/7/7 tonight"). For each player, empirical marginals of points, rebounds, and assists are combined with a Gaussian copula whose correlation is the rank-correlation of that player's own past games, re-estimated before every game (train on the previous n ≥ 20). Joint exceedance probabilities are Monte Carlo (B = 5,000). Against independence, log-loss improved most at high thresholds (about 2–8% relative at combinations with several Q75s). On ~22,000 player-games the Q75/Q75/Q75 log loss was 0.245 (copula) vs 0.264 (independence) vs 0.266 (raw empirical joint, which hits zero on rare triples). The paper does *not* use opponent, minutes, or pace, and says so; it is a dependence layer, not a full projection system.

**Implementation for us.** For same-player parlays (PTS+REB+AST, PRA pieces): copy this exactly, walk-forward, clip probabilities. For same-*team* menus and NHL joints: one shared game (or team-game) factor, or a Gaussian copula on contract residuals, is the same idea at a coarser grain. **van der Wurp et al. (2019), GJRM** ([arXiv:1908.00823](https://arxiv.org/abs/1908.00823)) is the count-margin + copula regression version, already in R, used on football scores; that is the right tool if we want covariates in both the margins and the dependence, including an NHL home/away goal pair.

**Which stream.** `megaparlay` (and dabble combos). Do not multiply marginals into a ticket probability.

**What we measured tonight.** Yes/over sides only, one row per ticker, same definition as the earlier methods note. Same-team residual correlation was **+0.0165** on Nov 5 (28,270 pairs, only 2 games) versus **+0.0819** on Nov 9 (81,294 pairs, 8 games; diagnostic only, not used to fit). A Gaussian copula with the *frozen Nov 5* ρ, scored on the 81,294 Nov 9 same-team pairs, beat independence by only **0.00042** log loss (0.40572 vs 0.40615). Mean joint probability went from 0.178 (independence) to 0.179 against an actual both-hit rate of 0.196 — still too low. A leaky oracle that uses the Nov 9 ρ (not a valid test) got a 0.00181 log-loss gain and a mean p of 0.184, still short of 0.196. So: the copula is the right patch, but a ρ estimated on two games does not transfer, and a Gaussian copula with a small ρ cannot close the whole joint gap.

**Next.** Estimate a same-team (and, separately, same-player PTS/REB/AST) copula or a single shared game-team factor on all dates ≤ Nov 6, freeze, and score later menus. Keep opponent-team ρ (Nov 5 ≈ 0, Nov 9 diagnostic −0.054) as a check that the factor is not just "everything in the game moves together."

---

## 5. Count tails and over/under asymmetry

We already have bivariate COM-Poisson (arXiv:2409.17129) and NGBoost-NB in PAPERS_REVIEW. Two additions that are actually implementable:

**Sellers & Shmueli (2010), COM-Poisson regression.** [arXiv:1011.2077](https://arxiv.org/abs/1011.2077)

A GLM for counts that handles both over- and under-dispersion, with a test of Poisson vs COM-Poisson. Use this (or a per-stat-type switch) instead of defaulting to negative binomial everywhere. Low-count props (blocks, steals, NHL goals, made threes at short lines) are the underdispersed suspects; points and PRA are usually overdispersed. Zero-inflation or a hurdle matters when a DNP / tiny-run player is still on the menu: COM-negative binomial ([arXiv:1704.05050](https://arxiv.org/abs/1704.05050)) and GAITD regression ([arXiv:2208.12972](https://arxiv.org/abs/2208.12972)) cover "too many zeros, or heaped values."

**Zhang, Rastelli & Friel (2026), Bayesian COM-Poisson with spike-and-slab dispersion, football scores.** [arXiv:2607.18009](https://arxiv.org/abs/2607.18009)

Treats equidispersion as the baseline and lets the data decide, player- or team-specifically, whether a CMP dispersion term is needed. That is a good pattern for our stat types: most can stay Poisson/NB, and the slab turns on only where the tail is systematically wrong. Stream: `props`. Fit on earlier dates; check whether selected *unders* are the side that was using too-thin tails (tonight: unders 55/69 vs 91.8% mean p; overs 31/33 vs 90.5%). We did not fit a new count family tonight — that would need the original predictive distributions, which Nov 9 grades do not carry.

---

## 6. Calibration intervals under small samples and shift

The earlier note already pointed at van der Laan & Alaa (2025) generalized Venn-Abers ([arXiv:2502.05676](https://arxiv.org/abs/2502.05676)). Same authors, earlier paper: **Self-Calibrating Conformal Prediction** ([arXiv:2402.07307](https://arxiv.org/abs/2402.07307)) — Venn-Abers point calibration plus a conformal interval that is valid *conditional on the calibrated p*. Useful as a no-bet gate: if the interval around selected p still overlaps the ask, do not take the leg. Not a new family.

What was *not* in the earlier write-ups, and what we actually need once the calendar shifts (early season, one ugly blowout, a new injury regime):

- **Boström (2024), Conformal Predictive Systems under covariate shift.** [arXiv:2404.15018](https://arxiv.org/abs/2404.15018) — weighted conformal *distributions*, not just sets, when the next slate's covariates (spread, rest, minutes projection) do not match the calibration window.
- **Audited Conformal Prediction under unknown distribution shift** (2026). [arXiv:2606.14909](https://arxiv.org/abs/2606.14909) — uses a small labeled probe from the new regime to audit a pretrained model when you do not know the likelihood ratio. That matches "we have one or two new nights, not a year."
- Also on the shelf if we need a named shift method: pseudo-calibrated CP ([arXiv:2602.14913](https://arxiv.org/abs/2602.14913)), KMM-CP, sketched / weight-clipped weighted CP.

**Which stream.** `calibaudit`. Do not fit these on the slate you are scoring. With only 51 Nov 5 selected legs, a Venn-Abers or conformal fit would be theatre; wait until several dates can be pooled for calibration and a later date held out.

---

## Paper tests tonight

Train: Nov 5 offered NBA props, resolved, 2 games. Test: Nov 9 resolved, 8 games. Fit never saw Nov 9.

| set | n | games | notes |
|---|---:|---:|---|
| Nov 5 offered | 951 | 2 | also 51 selected; all had a market midpoint |
| Nov 9 offered | 3,112 | 8 | 3,364 grade rows minus unresolved |
| Nov 9 selected | 102 | 8 | 112 incumbent-selected minus 10 unresolved |
| Nov 9 selected unders / overs | 69 / 33 | 7 / 7 | |

**Test 1 — ECAP and logit shrink (Nov 5 fit, Nov 9 score).** ECAP `γ ≈ 0` (null, see §1). Logit shrink 0.05: selected log loss 0.4454 vs model 0.4535 vs form C 0.3886 vs market 0.3936 vs 50/50 0.4066. Overconfidence +7.05 → +6.14 pt. Not promoted.

**Test 2 — Gaussian copula with Nov 5 same-team ρ, scored on Nov 9 yes-side same-team pairs.** Frozen ρ = +0.0165 (28,270 Nov 5 pairs). Test: 81,294 pairs, actual both-hit 19.61%, independence 17.77%, copula 17.91%, Δlogloss −0.00042. Diagnostic Nov 9 ρ = +0.0819 was not used to fit. Not promoted. Two training games are not enough for a stable team factor.

**Test 3 — minutes residual SD, fit Nov 5, coverage on Nov 9.** 27 → 95 unique player-games. Frozen SD under-covers (see §3). Selected misses ran long. Could not push the SD into Nov 9 over/under p's (no saved mean/sd). Not promoted.

Nothing here beats the already-frozen form-C or 50/50 candidates on Nov 9 selected log loss. Those two still wait on the prospective Nov 10 grade.

---

## Ranked ideas for the streams

1. **Minutes as a distribution, residual SD from a longer pre-Nov 7 archive, propagated into count p's** — `props`. Highest chance of actually moving the under-heavy selected misses. Need means/SDs saved at freeze time.
2. **Same-player Gaussian copula (Watts) plus a same-team factor estimated on more than two games** — `megaparlay`.
3. **ECAP (or a market-aware ECAP / Satopää anti-extremize) refit on a pooled ≤ Nov 6 window, compared with frozen form C and 50/50, never refit on the scored night** — `calibaudit` / `coach`.
4. **COM-Poisson / hurdle by stat type, with an over vs under reliability split** — `props`.
5. **Shift-aware conformal / Venn-Abers interval as a no-bet gate, once several dates exist** — `calibaudit`.

---

## Files

- This note: `research/alexandria_methods_2026-11-10.md`
- Tests: `research/alexandria_methods_2026-11-10/paper_tests.py`, `paper_tests.json`
- Source list: `research/alexandria_methods_2026-11-10/SOURCES.md`
- Local PDF/text cache (not committed): `research/alexandria_methods_2026-11-10/pdfs/`, `txt/`
