# Lane 3 — NBA ceiling risk: CLA-109 (+ YES-alt side-flip rule)

PERSONALITY: The Treasurer — steady and protective; grows the bankroll by never risking ruin.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.

Read COMMON_RULES.md first.

CLA-109 — NBA rebound and assist ceiling risk model after the Vučević 12-rebound NO busts.
Standing rule (Dec 23): do not take NO on low or mid stat rungs for active rotation scorers/shooters; flip those players to lowered YES alt rungs (e.g., 80–90¢) instead, and restrict NO legs strictly to extreme tail thresholds well above normal range. Also: zero-bust leg accuracy, eliminate hidden fat-tail bust legs.

Build:
- A right-tail model for NBA rebounds and assists (negative binomial / Poisson-lognormal with minutes and usage covariates; blowout and foul-trouble adjustments).
- Estimate P(stat >= threshold) for NO legs at low/mid rungs vs extreme tails, and quantify bust risk from minutes spikes, overtime, teammate absence.
- Specify the side-flip decision rule: when a NO leg should be replaced by a lowered YES alt rung, with thresholds.
- Provide a synthetic-data demonstration and a preregistered OOS evaluation plan against real closing prices (to be run by maintainers on exported data).

Deliver: REPORT.md, `nba_ceiling_risk.py`, `side_flip_rule.py`, synthetic demo outputs.
