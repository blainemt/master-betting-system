# NBA and NHL prop distributions (`props_round_1`)

This is an opt-in offline challenger and an eligibility gate. Importing it does
not register a model or change an existing list, forecast, ticket, or service.
The complete experiment, fitted monthly artifacts, bucket table and plain-English
report are in `research/overnight_nov3/props_round_1/`.

`State.project(pid, team, day, opponent)` uses only earlier dates. It retains
individual prior-season rates, shrinks sparse histories to earlier positional
and role peers, and can translate ID-matched college rates using earlier NBA
entrants. A known historical draft year establishes rookie status; a short
history does not. College statistics without enough translation examples are
left unused. No summer-league archive is supplied.

NBA threes separate attempts and beta-smoothed accuracy. Each stat, including
joint observed PRA, has its own count dispersion. NHL SOG and points have
separate rates and dispersions. An empirical minutes/TOI mixture is integrated
with negative-binomial counts. Back-to-back, bench, volatility, sparse history,
return, role/team changes and prior-score imbalance enter monthly opportunity
and rate fits. The imbalance feature is a lagged score proxy, not a market
spread. All fits, residual distributions and CDF calibration use earlier data.

`State.injury_adjust` redistributes a newly absent teammate's projected minutes
and production pool from frozen team projections. It requires timestamped news,
does not count an already-embedded absence twice, and respects opportunity caps.
This explicit scenario is experimental: the gate rejects it until separate
timestamped-news evidence supports certification. Availability, restrictions,
current PP/line assignments and market spreads are not invented from final boxes.

```python
from models.props_round_1.runtime import (
    load_snapshot, predict, review_candidates, kalshi_n_plus_line,
)

folder = 'research/overnight_nov3/props_round_1'
states, artifacts, buckets = load_snapshot(folder, asof='2026-11-06T18:00:00Z')
projection = states['nba'].project('PLAYER_ID', 'TEAM_ID', '2026-11-06', 'OPP_ID')
# predict() is a research distribution, conditional on appearing.
research_probability = predict(
    projection, artifacts['nba'], stat='points', line=kalshi_n_plus_line(10), side='over',
)
# In a builder, pass real current event/team/player/news provenance through
# review_candidates(). It returns eligible=False and hit_prob=None for failures.
# Kalshi N+ means X >= N; Dabble More/Less uses strict Over/Under at its actual line.
```

An adapter leg supplies `league`, `venue`, `market`, `selection`, `line`, `pid`,
`team`, `event_id`, `start_utc`, `news_checked_at`, `injury_status`,
`minutes_restriction`, `blowout_risk_checked`, `high_blowout_risk` and `dnp_policy`.
Its matching projection supplies `generated_at` and `event_id`. Generation must
represent a real current computation with current inputs, not a renamed old file.
NBA forecast dates use the scheduled start's UTC calendar date. NHL forecasts
use the official scheduled gameDate; the adapter validates the exact event and
start timestamp separately.
Do not bypass missing provenance by filling invented status values.

The certificate must match sport, stat, venue, side, line source, risk group,
probability bucket and model version. Its evaluation must precede the decision.
Synthetic and historical-book evidence cannot qualify a Dabble or Kalshi leg.
Wilson intervals are reported along with simultaneous bounds and date-cluster
bootstraps. A certificate's conservative rate is used for eligibility, not the
uncorrected model probability. DNPs and integer pushes have explicit semantics;
a conditional certificate cannot qualify a leg whose DNP settles as a loss.
Game totals, team totals, spreads and moneylines have no path through this gate.

Reproduce from frozen extracts without any network or shared cache write:

```sh
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 python3 research/overnight_nov3/props_round_1/run.py
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 python3 -m pytest -q research/overnight_nov3/props_round_1/test_model.py
```

`--acquire` explicitly refreshes this experiment's extracts from local read-only
sources; `--features` rebuilds its features. Use a new experiment folder/version
for a new evaluation rather than treating refreshed outcomes as untouched tests.
