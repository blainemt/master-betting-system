# Joint game engine (engine_round_2)

Python 3 with NumPy/SciPy/Pandas; pytest for checks. This package has no exchange
client, order path, RFQ path, server, scheduler or database writer.

```python
from research.engine import Engine, Leg

engine = Engine.from_json(
    "research/engine/artifacts/engine_round_2_completed/nov4_games.json")
result = engine.price("401909923", [
    Leg("team_total", "over", 100.5, team="ATL"),
    Leg("total", "over", 200.5),
])
print(result["marginals"], result["joint_p"])
```

Register a caller-supplied timestamped `Game` (including `Player` inputs), or load
the serialized games with `Engine.from_json`. The module also exposes a default
`engine`: `from research.engine import engine; engine.register(game);
engine.price(game.game_id, legs)`. There is no implicit use of today's news when
pricing a historical game. `sources.with_projection` accepts archived production
means only when issuance, training cutoff, features and slate pass time checks.
Market probabilities and asks never enter the simulator.

Public `engine.price()` uses at least 100,000 shared outcomes for every query.
The default path accumulates counts in chunks of at most 10,000 additional rows
and keeps only the screening table in its cache. Single-leg and multi-leg queries
use the same draws, preserving duplicate/nested-leg identities.
`engine.simulate()` generates 10,000 screening rows by default, cached by the
full input fingerprint, simulation count, seed and uncertainty setting. Reordering legs or querying new rungs never
resimulates a cached game. `engine.simulate(game_id)` provides read-only score,
player-stat, playing-time and latent arrays for downstream portfolio work.
The cache holds one game by default. Direct simulation/market-surface outputs
with fewer than 100,000 draws are marked `screening_only=True`. For full sample
inspection at high precision, explicitly choose `Engine(simulations=100000)`
and process one game at a time.

`engine.market_surface(game_id)` returns all integer thresholds within simulated
support for every modeled statistic, total, team total and home margin. A home
spread of -7.5 means `home_score - away_score - 7.5 > 0`. The surface's margin
threshold 7.5 corresponds to that handicap. For arbitrary half-point or extreme
offered lines, use `price` directly; support is not limited by a fixed rung list.

Supported markets: `moneyline`, `spread`, `total`, `team_total`, `prop`.
For spreads choose `home`/`away`; the signed `line` belongs to the selected team.
For totals/props choose `over`/`under`; `team_total` needs an actual team or
`home`/`away`. Props require `player_id` and canonical `stat`.

* NBA/NCAAB: points, rebounds, assists, threes, PRA (`pra`), points_rebounds,
  points_assists, rebounds_assists, steals, blocks, turnovers, twos, free_throws.
* NHL: sog, goals, assists, points; saves for an explicitly supplied goalie.
* NFL/CFB: pass_yds, reception_yds, rush_yds, receptions, pass_completions,
  pass_tds, reception_tds, rush_tds, touchdowns, pass_attempts, targets,
  rush_attempts. Playing time is in snaps.
* MLB: schema in `mlb.py`; pricing raises `NotImplementedError` until a real PA
  transition model, confirmed starters/lineups, bullpen inputs and OOS tests exist.

Counts use strict inequalities. `Leg("prop", "over", 10, ..., inclusive=True,
binary=True)` means 10+. A binary NO complement uses strict under 10. For a strict
YES `X > 10`, its NO complement uses inclusive under 10. `binary=False` exposes
equality as push. Do not infer exchange settlement from a display title. A DNP
is a void, not an under win. `p`/`p_win` and `joint_p` mean all-win probability;
`p_conditional` excludes pushes and voids; `joint_nonloss_p` allows them. Refund
rules, fees and the payout after removed legs belong to the ticket/venue layer.
Monte Carlo intervals describe simulation sampling error, not model accuracy.

For all three builders:

```python
from research.engine.builders import price_groups

priced = price_groups(engine, [
    {"game_id": "401909923", "leg": Leg("team_total", "over", 100.5, team="ATL")},
    {"game_id": "401909923", "leg": Leg("total", "under", 260.5)},
], require_certified=False)  # research inspection only
```

The adapter uses each game's joint probability, then explicitly assumes
independence across games. Its default admission path rejects uncertified
engines. Rounds 1 and 2 deliberately certify and promote nothing. No existing
builder, frozen list, production selector or running service is changed.

Reproduce the evaluation in a **new** directory (existing outputs are immutable):

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m research.engine.backtest \
  --max-games 160 --simulations 10000 --out research/engine/artifacts/my_new_run
python3 -m pytest -q research/engine/test_engine.py
```

The completion evaluation intentionally uses 10,000 screening draws;
its saved same-game joints and high-tail buckets are diagnostic only.
The separate round-2 bridge evaluation and exact basketball replay use
100,000 draws/game.

The fixed completion sample is evenly spaced through 2025-10-01 to 2026-11-04, with all
November 4 games added. Date-batched history updates prevent same-date leakage.
Synthetic ladders are labeled diagnostics; real archived OOF lines and exact
November 4 tickets are kept distinct. Historical rosters are inferred from
earlier boxes, including stale/absent players, and lack certified availability.
After NHL box pruning, retained OOF SOG/points labels and official PBP identities
remain; TOI is explicitly imputed from the retained prior-only estimate.

The simulator currently uses approximate score allocation, basketball minute
feedback from realized game script, NHL shared shot quality and goalie effects,
and drive outcomes in football. It does not claim event-by-event basketball,
special teams/empty-net hockey, route-by-route football, or validated injury
probabilities. Calibration must happen at the shared distribution/scenario level
to preserve identities; independently calibrating each leg would break them.


The opt-in whole-score-law bridge in `scorelaw.attach` supports NBA and NCAAB.
It accepts an eligible row from the existing chronological game-line panels,
requires exact fixture identity, earlier-date features/mean/variance cutoffs,
source version and SHA256, and embeds only means/covariance/provenance. Outcome
columns and marginal Platt/isotonic probabilities never enter the simulator.
The law samples nonnegative integer final scores and rejects ties before player
allocation, preserving team/player point budgets. It does not add score noise
on top of the earlier OOF error covariance. Missing injury/availability evidence
remains missing. NHL/football require a shot/drive-level bridge and are rejected.

```python
import hashlib
import pandas as pd
from research.engine.scorelaw import attach

path = "research/gamelines_rebuild_2026_11_04/nba_walkforward_games.parquet"
# `game` must already contain its timestamped pregame roster and forecast inputs.
row = pd.read_parquet(path, filters=[("gid", "==", game.game_id)]).iloc[0].to_dict()
bridged_game = attach(game, row, source=path,
    source_sha256=hashlib.sha256(open(path, "rb").read()).hexdigest())
challenger = Engine([bridged_game])
print(challenger.price(game.game_id, legs))  # research only
```

Round-2 evidence and the plain-English decision are in
`research/overnight_nov3/engine_round_2/REPORT.md`. Reproduce in fresh directories:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m research.engine.bridge_evaluate \
  --out research/engine/artifacts/my_new_bridge
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m research.engine.bridge_replay \
  --completion research/engine/artifacts/engine_round_2_completed \
  --out research/engine/artifacts/my_new_replay
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q \
  research/engine/test_engine.py research/engine/test_round2.py
```
