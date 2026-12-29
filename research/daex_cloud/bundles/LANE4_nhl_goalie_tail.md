# Lane 4 — NHL goalie & tail risk: CLA-110 & CLA-120
Read COMMON_RULES.md first.

CLA-110 — NHL goalie confirmation and backup-goalie tail risk for totals and skater legs:
- Model how unconfirmed starters / backup starts shift team goals-against and game totals distributions.
- Define confirmation-time rules for totals legs and skater points/SOG legs.

CLA-120 — Evolving-Hockey GSAx and special teams for NHL extreme totals:
- Specify features: goalie GSAx (rolling, shrunk), team xG for/against, PP/PK rates, back-to-back fatigue.
- Extreme totals: model tail probabilities for high-alt overs and low unders with a bivariate Poisson / negative binomial.

Deliver: REPORT.md, `nhl_goalie_tail.py`, `nhl_extreme_totals.py`, synthetic demo, preregistered OOS test plan.
