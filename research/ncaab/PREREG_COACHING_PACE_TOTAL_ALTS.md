# PREREG: coaching_pace on NCAAB total alt lines vs real Kalshi asks

Frozen: 2026-12-01, America/Los_Angeles, **before** any new coefficient fit or any new vs-ask score on a sealed sample.

Paper only. No bets. No live-DB or live-recorder changes. Writes only under `research/ncaab/`.

This is a new preregistration. It does not redo Strategy Lab Exp 53 (entry timing: every entry point already lost 2.5 to 4.8 pts to the ask after fees on 2026-11-01..11-27). It also does not promote from the 2026-11-30 alt-coeff study (`research/cbb_alt_coeffs_2026-11-30/`), which already measured coaching_pace versus **retrospective** last-pregame asks and versus DK closes, and labeled that T0 n_ask=0 / NON-EVIDENCE.

## Hypothesis

Let `coaching_pace` be last-5 prior boxed games: home mean tempo + away mean tempo, requiring ≥2 prior boxed games per side (else missing). Same construction as `research/cbb_alt_coeffs_2026-11-30/PREREG.md`. Inputs use strictly earlier starts / earlier finals only.

**Declared sign:** faster combined prior tempo → higher total. So the factor should raise P(over) on total contracts, including alt totals away from the main number.

This vs-actuals association was already seen on exposed windows (2026 slope +0.3506 [0.2705, 0.4278]; 2027 +0.3987 [0.2535, 0.5540]). That is not the test. The test is whether an adjustment that uses only that factor, fit on earlier seasons' actuals, **beats the real Kalshi yes-ask** on priced total (and alt total) contracts whose ask was captured before tip.

## Coefficient and model

Fit, on earlier-season finals only, one isolated regression:

`actual_total = a + b * official_raw_total + c * coaching_pace`

OOS: `adj_mean = a + b * official_raw_total + c * coaching_pace`. Residual SD is the official calibrated `sd_total`, not refit. Contract probabilities use `research/cbb/model.py` `gt_probability` / `eq_probability` at the **Kalshi strike**. Official raw_total is the leak-free ratings mean (no odds in the feature).

Walk-forward for the coefficient (by season ending year):

- Fit on 2024–25 finals to score 2026 (context only; almost no Kalshi last-ask file for 2025, and 2026 last-asks are the thin wide-ask sample already examined).
- Fit on 2024–26 finals to score **2027 (2026–27 season)**.

Primary look is 2026–27 contracts with a real pre-tip ask. Do not use already-exposed Nov 1–28 2026 retrospective last-candles as the promotion sample. Those games were already scored in cbb_alt_coeffs RESULTS (2027 vs-ask CIs were positive: adj worse than the ask). They may be listed as a labeled “already-exposed replay” appendix only.

## Train / test split by date, and n_ask rule

- Coefficient train: completed seasons before the OOS season, by tip date, finals only.
- Promotion test set: 2026–27 games with tip after the official T0 used on this track (2026-11-29 00:25:44 PT) **and** a captured pre-tip official p and Kalshi yes_ask (`n_ask>0` only). A Pacific date counts when at least one such settled total contract exists.
- Do not peek at model-minus-ask on the promotion set until the look trigger below.
- If pre-tip capture is not yet running, this test is **not started**. Status stays BLOCKED, not a silent retrospective rerun.

## Markets

Primary: Kalshi `KXNCAAMBTOTAL` contracts (main and alt strikes actually offered, not the unpriced official synthetic grid). Unit is unique `(ticker, side)` using the last pre-start official (or adj) p and last pre-start quote with 0 < bid <= ask < 1, both strictly before start. Voids excluded.

Secondary (same look, not used to choose the hypothesis): official baseline p vs the same asks (does the *factor* beat the official model, and does either beat the ask?).

Do not score synthetic unpriced alts as if they were offered contracts.

## Metrics

Game-clustered 95% percentile bootstrap, 2,000 draws, seed **20261201**. Sign convention: candidate minus benchmark; **negative means the candidate is better**.

Primary:

- Brier(adj) − Brier(yes_ask)
- log loss(adj) − log loss(yes_ask)

Secondary:

- Brier(adj) − Brier(official baseline p) on the same priced rows
- Vs-actuals slope of (actual_total − official_raw_total) on coaching_pace, for description, not promotion
- Fee-adjusted ROI at the recorded ask (fee = round(0.07 * ask * (1-ask) * 100) / 100), descriptive only

## Pass / fail

Trigger one look when **n_days >= 14** Pacific dates with n_ask>0 settled total contracts, and **unique games >= 200**. If 14 dates arrive with fewer than 200 games, still take the look and label n too small for promotion.

- **PASS (beats the ask, still not auto-promoted into betting):** Brier(adj)−Brier(ask) 95% CI upper bound < 0, and log loss(adj)−log loss(ask) 95% CI upper bound < 0, on the sealed n_ask>0 sample. Promotion into tickets still requires the project's existing claim rules. This prereg does not place bets.
- **FAIL / kill:** Brier(adj)−Brier(ask) 95% CI lower bound > 0 (adj clearly worse than the ask). No second look, no retune on this window.
- **OPEN:** intervals include 0, or mixed Brier/logloss. No second look, no retune.
- **BLOCKED:** capture not running, or T0 n_ask=0 at the would-be look. NON-EVIDENCE.
- **NON-EVIDENCE:** any retrospective last-candle join, DK close, or unpriced synthetic alt scored as if it were a pre-tip Kalshi ask.

## Confidence going in

Moderate that the vs-actuals positive slope will replicate on new 2026–27 games (it already held in 2025, 2026, and the early 2027 window). **Low** that the adjustment will beat the Kalshi ask: the official model and this factor already lost to 2027 last-asks in the exposed replay, and Kalshi totals in Exp 48 lost about 3 pts after fees in every band. This test is still worth running because that replay was not T0 custody of official p.

## Out of scope

Entry-point timing (open vs wait vs last). Strategy Lab Exp 53 already answered it: waiting avoids overpaying, it does not create an edge; every entry lost −2.5 to −4.8 pts after fees. DK close comparisons are context only.
