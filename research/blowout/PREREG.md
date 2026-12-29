# Blowout minutes preregistration

Registered before outcome evaluation on 2026-10-21. Hypothesis: pregame blowout exposure improves NBA prop probability accuracy by reducing starter minutes and increasing bench minutes.

Two fixed variants: starter loss 6 / bench gain 3 minutes, and starter loss 8 / bench gain 4 minutes, each multiplied by P(|margin| >= 15). Normal home margin mean = -home spread, SD = 12 * sqrt(total/225), total bounded 180–280; missing total uses 225. No SD fitting unless earlier-only paired closing-spread/final-margin data are available. Unknown spread or pregame role/minutes receives no adjustment. No role is inferred from realized minutes.

Population: cached real closing-line graded NBA props used by edge_lab and research/accuracy_audit. Require point-in-time pregame home spread, total if known, projected minutes, explicit pregame starter role, served baseline distribution and earlier-only calibration artifact. Never substitute realized minutes, closing prices for projections, or research C1 for served Model %. Exclude pushes; group all legs of a game. Split unique dates chronologically 60/20/20; training only for optional SD fit, validation for diagnostics, last 20% held out. Prior research exposure must be disclosed.

Primary metrics: paired log-loss and Brier changes on the same held-out rows. For each of two variants and two metrics, game-cluster paired bootstrap (10,000 replicates, seed 20261021), one-sided p = (1 + count(gain <= 0))/(10001). Benjamini-Hochberg q=0.10 across all four hypotheses. Ship only a variant with positive held-out gain and BH rejection, at least 100 held-out games and 5 distinct dates, and a reproducible served baseline. If data are missing, report zero evaluable rows and unavailable scores, leave flag OFF; do not manufacture a test or claim a negative effect.

Independent always-on portfolio rule: NBA legs with |spread| >= 10 or P(15+) >= .35 cannot enter Alt 50 parlays. Missing risk is displayed as unknown, never as zero. NHL excluded. Probability promotion does not control this portfolio rule.
