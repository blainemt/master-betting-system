# Picks and parlay analytics

`picks.py` uses only Python standard library math, random, statistics, itertools,
and json. It does not place wagers or fetch prices. Inputs and outputs are
JSON-able dictionaries (correlation overrides may optionally use tuple keys).
All payouts include returned stake. EV is net return per dollar; EV% is 100×EV.

```python
from picks import rank_legs, build_parlays, entry_ev, rollover_plan
ranked = rank_legs(legs, 'balanced')
parlays = build_parlays(legs, mode='balanced')
entry = entry_ev(ranked[:3], 'Dabble', 10, mode='hedge')
rollover = rollover_plan(100, parlays['Lock'], target=500)
```

## Input and probability

Each leg accepts `id`, `league`, `event_id`, `game_label`, `team`, `player`
(or None), `market`, `selection`, `line`, `book`, `price_american`, `p_model`,
`p_market`, optional `p_blend`, `model_status`, `start_utc`, `mean`, and `sd`.
Mean/sd and model_status are preserved as metadata; they do not establish
calibration or override supplied probabilities. Use stable event and player IDs.

`true_prob(leg, w_model=None)` returns `(probability, source_label)`.
It pools model and market log odds with model weight .35 for player props and .15
for game lines. First, paired power-method fair market probabilities are shrunk
toward .5 by `MARKET_SHRINK = .85`. A model alone has its log odds multiplied
by .9 and probability capped at .62 (`model-only (testing)`); `p_blend` is a fallback when both are absent. With no estimate,
.5 is returned as `unknown_neutral`. Invalid probabilities raise ValueError.

`rank_legs(legs, mode='balanced')` returns copied legs with `p`, `source`,
`decimal`, `ev`, `kelly`, `confidence`, and `score`. Modes are probability,
value, and balanced. Balanced scores logit(p)+4×EV. Unpriced legs remain in
output: value sorts them last; balanced uses zero EV contribution. Their EV and
Kelly remain None. Confidence labels describe probability alone: High ≥.75,
Medium ≥.60, otherwise Low; these labels do not certify model quality.

Quarter Kelly is .25×k*×max(0,(pD−1)/(D−1)), with
k*=(pD−1)²/((pD−1)²+D²var). Variance is .06² for model-only predictions,
.03² otherwise. These are uncertainty assumptions, not estimated error bars.

## Dependence and simulation

`joint_prob(legs_with_p, corr=None, sims=20000, seed=7)` uses a Gaussian copula,
handwritten Cholesky, inverse normal thresholds, and seeded normal draws.
The result includes `p_joint`, exact `p_independent`, `miss_count_dist` (index k
is the probability of exactly k misses), Monte Carlo `se`, seed and sim count.
SE covers simulation noise only, excluding model and correlation error.

Default latent correlations within the same event:

| Relationship | Correlation |
| --- | ---: |
| Same player, different stats | .45 |
| Points / rebounds | .25 |
| Points / threes | .50 |
| Receptions / receiving yards | .75 |
| Same team, different players, same stat | −.05 |
| Same team passing yards / receiving yards | .35 |
| Player stat / own team ML | .15 |
| Player stat / game total | .20 |
| Same team ML / spread | .75 |
| Different events or unmatched relationship | 0 |

Use markets `PROP:player_points`, `PROP:rebounds`, `PROP:threes`, `receptions`,
`rec_yds`, `pass_yds`, `ML`, `SPREAD`, and `TOTAL`; `player_` prefixes are removed.
Other props such as targets6 use the generic relationships. Total relationships
apply to player props generally because star/role metadata is unavailable.
Under selections reverse signs. For team ML/spread with an explicit team, team
identity anchors direction (an away team's ML and spread remain positively
related). Other away/no selections reverse signs. Custom `(id_a, id_b)` entries
are final signed latent correlations, overriding event and sign inference.
String keys matching `DEFAULT_CORRELATIONS` replace relationship defaults.

Cholesky uses small diagonal jitter for nearly singular matrices. If the matrix
is still indefinite, off-diagonals repeatedly shrink by .8 toward independence;
`correlation_shrinkage` reports the total shrinkage. Factors are normalized to
preserve marginal probabilities. Correlations are assumptions, not measured
facts, and Gaussian dependence may miss extreme joint outcomes.

## Pricing and EV

`parlay_decimal(legs, combo_quote=None)` returns `{decimal, flags}`. American
prices convert to decimal and multiply. Same-event sportsbook combinations get
`sgp_price_unknown`: that product is hypothetical pending an actual SGP quote.
Unpriced combinations return None. Optional leg `decimal` supports supplied
single-leg decimal odds.

Kalshi legs may specify `ask` in dollars per $1 payoff. The assumed per-contract
fee is .07×ask×(1−ask), with decimal 1/(ask+fee). Actual combo contracts have one
quoted price: pass `combo_quote` (or put it on a leg) to use that ask and one fee
instead of multiplying single-leg contracts. No quote yields
`kalshi_combo_quote_unknown`; rounding and other venue fee details are excluded.

The authoritative US standard-pick table is `data/dabble_payouts.json`, with source and rules. All-In supports 2–12, Hedge 3–16. The 16-leg Hedge pays 10000×, 250×, 20×, 8×, 3×, 1× and 0.5× for exactly 0–6 misses. Unlisted miss counts pay zero. Actual Dabble entry multipliers can differ for adjusted or correlated picks; verify in the app. The loader resolves its default path relative to this module, and does not inherit legacy demonstration payouts for unsupported sizes when the authoritative file is present. No legacy placeholder payouts are used.

`entry_ev(legs, kind, stake, mode='all_in', joint=None)` returns joint simulation
fields, expected gross return, `ev`, `ev_pct`, `p_profit` (strictly above stake),
`independent_ev`, flags, and exact-miss `payouts`. Supplied joint data must be
consistent and include p_joint, p_independent, and miss_count_dist. Missing
prices produce None-valued financial metrics. Hedge EV sums the full miss
distribution times payouts. `break_even_probability=1/decimal` applies only to
an all-hit payout; hedge break-even requires the entire payout distribution.
A verify-actual-entry-multiplier flag remains because adjusted picks can differ. A missing hedge table is explicitly flagged.

## Search and rollover

`build_parlays(legs, sizes=(2,3,4,6,8,12,16), mode='balanced',
max_per_game=3, n_candidates=24, allow_correlated_concentration=False,
corr=None, sims=20000, seed=7)` returns lists under Lock (2–3), Core (4–8),
and Moonshot (9–16; default sizes use 12 and 16). “Lock” is a requested display
name, never a guarantee. Small inputs can leave tiers empty.

A beam of eight expands the top ranked candidates, rejects duplicate IDs,
opposite selections on the same market/line, and duplicate player/stat legs.
At most three legs share an event unless explicitly allowed and each added
same-event pair has positive inferred correlation. Search uses at most 512
simulations per candidate, with full requested simulations for returned entries.
Extensions demonstrating P(B|A)×D'/D > 1 rank ahead of non-improving extensions;
EV then joint probability break ties. Lock selects highest joint probability
from the surviving beam. This is a heuristic, not exhaustive optimization.

To keep output available when no improving extension exists, the search also
retains explicitly labeled exploratory fallbacks with
`addition_improves_ev=False`. They are not claimed to improve EV. Each output
includes legs, joint and independent probabilities, multiplier, EV, miss
probabilities, flags, game/team concentration counts and an honest risk note.
Mixed-book entries are flagged hypothetical; a single venue may not offer them.
Large candidate pools increase search cost. At .8 per leg, independence gives
.8^16 ≈ 2.8% for sixteen hits; multiplying many likely outcomes is still risky.

`rollover_plan(bankroll_start, parlays_sequence, sims=20000, seed=7, target=None)`
rolls the entire balance into each entry. It supports exact-miss payout tables
from entry_ev, otherwise all-hit p_joint and decimal/multiplier. Output includes
P(ever reaching target), expected final value/profit, all final bankroll samples,
and quantiles. Default target is the balance after every all-hit payout.
Cross-entry outcomes are assumed independent: overlapping players/events need a
richer strategy model. One complete loss wipes out an all-in rollover.

Run verification with `python3 -m unittest tests.test_picks`.

## Web integration

`app_picks.py` reads stored data without fetching prices. Pasted Dabble lines take
precedence over book lines; different-line consensus uses a location-shifted model
count CDF (linear interpolation between adjacent count thresholds). One-sided
markets have no no-vig probability and remain incomplete. Model confirmation
requires agreement on the selected side, not simply a higher model probability.
No-line projections appear only in a collapsed table and cannot be suggested or
locked. Means below .6, tiny recorded minutes/TOI/usage, and final probabilities
outside [.03, .97] are excluded.

The page compares every All-In size 2–12 and Hedge size 3–16 using feasible legs sorted by relative edge, then final probability, 4,000 joint draws for comparisons and 20,000 for the displayed
ticket. Joint draws are cached in memory by leg inputs, stake and simulation
budget. The recommendation maximizes expected log growth at the entered stake
(default $5) and bankroll (default $500); explicit size selection remains
available. If fewer than 13 legs clear .55, the recommendation uses fewer legs.
No filled entry means an explicit need-lines state with league counts and the
largest feasible size. This is a greedy constrained selection, not a global
optimizer. Rare jackpots make Monte Carlo EV and recommendations noisy.

Dabble requires two known teams, one leg per player, no QB passing-yard overs
with own-team receiving-yard/reception overs, and at most three legs per game
(`PICKS_MAX_PER_GAME` overrides the latter). Each payout tier is capped at $50,000
at the entered stake; forecast locks preserve stake for capped grading. Identical
lineups share Dabble's cap, which this app cannot aggregate across accounts.
16-pick Hedge stays selectable as a lottery-style entry best kept at <= $5.
Rollover results use a compact table; rolling changes variance, not edge.
Integer-line pushes reduce ticket size; missing box data stays unresolved.

Kalshi quote migrations add nullable `spread` and `volume`. Refreshes store the
raw ask-minus-bid spread and volume; the page flags spreads >= .05 and volume
<100, including unknown values for old snapshots. Stored prices include estimated
taker fees. Prefer resting limit orders on liquid rungs; combo prices remain
hypothetical unless actually quoted.

`poll_news()` runs from `tick()` at most every 15 minutes using the existing
receipt-producing fetcher for ESPN NBA/NHL/NFL injuries. `news_log` records only
new/changed player statuses with first-seen UTC timestamps; the latest 20 appear
in Edges and Model Lab. This measures our first observation, not publication time.
It does not yet capture official NBA PDFs, confirmed NHL goalies, NFL inactive
lists, or correlate news timestamps with subsequent price moves. Exposure fields
are filtered when recorded; otherwise available recent playing time is used as a
proxy. Missing minutes/TOI/usage still cannot be inferred reliably.


## Edge-first workflow

The reference is **standard sportsbook lines** for both player props and game
lines. DFS books (Dabble, PrizePicks, Underdog, DK Pick6) and Kalshi are excluded
from sportsbook consensus. Each row shows its target venue, book line, agreeing
paired books (selected-side no-vig probability >= 50%), evidence quotes, raw and
shrunk power fair probabilities, model filter probability, final log-odds blend,
confidence, venue break-even, absolute edge in percentage points, and relative
edge (`final / implied - 1`). Agreement/evidence at a changed line uses the book
reference line. Confidence describes estimated probability, not proven quality.

Default targets: Dabble props, Kalshi game lines when quoted, otherwise Bovada.
The venue selector requests Kalshi or Bovada for props too. Rows without a real
quote on those venues cannot supply a priced ticket. Default relative-edge floor
is 8%; controls offer 0%, 4%, 8%, 15%, plus optional model agreement. Column headings
sort locally in JavaScript. Tickets select by relative edge then final probability
while retaining the existing conflict, player, team and game concentration rules.
Default Dabble view also immediately displays Kalshi and Bovada two-leg suggestions
when eligible stored quotes exist. No manual line entry is required.

Dabble per-pick break-even is solved from `data/dabble_payouts.json` using the
independent equal-probability miss distribution for the chosen size/mode (13H
about 52.8%, 16H about 52.9%). The prominent 13H/16H comparison shows return/profit
probabilities, EV/$1 and log growth with the stake-dependent $50,000 cap. Kalshi
break-even is stored ask + estimated taker fee, or the already-fee-adjusted rounded
American price for historical rows lacking ask. Bovada uses its American price
including vig. Combination prices multiply real single-leg prices; they are not
confirmed venue combo quotes. Same-game Bovada tickets say **Bovada SGP pricing
differs; joint prob via correlation sim**.

Relative edge >15% is tagged `verify: possible stale line / news`. Before any
such leg can reach a suggested ticket (and again on forecast lock), the latest
normalized player/league record in ESPN-derived `news_log` is checked. Out,
Doubtful, Questionable excludes it with a displayed reason; no record keeps it
with `no injury record`. This does not fetch news on page load. Injury records may
be stale; first-seen time is our observation time.

## Inline lines and DFS ingestion

Each prop row has a small **Dabble line** input: `POST /picks/dabble_line` validates
a finite nonnegative number and upserts `dabble_lines` by date/league/player/market.
The existing fitted-distribution interpolation recomputes probabilities when the
line differs from the book reference. A favorable count move >=0.5 or selected-side
probability improvement >=3 points gets `soft line`. Yardage uses the probability
criterion. Unsupported interpolation remains incomplete.

`PROPS_DFS=1` (default) changes the on-demand prop request to `regions=us,us_dfs`.
The load button estimates twice the US-only cost; `oa_log` still records the real
`x-requests-last` header. `PROPS_DFS=0` requests US only. Bookmaker keys map to
Dabble / PrizePicks / Underdog / DK Pick6; these indicative prices never enter
paired sportsbook consensus. Dabble quotes automatically upsert its line with
`source='odds_api_dfs'`. Manual saves use `source='manual'`; a later DFS load can
replace the saved line. Dabble coverage is not guaranteed. Page renders never
make Odds API calls.

## Observation ledger and iteration

`pick_log` stores shown-at UTC, page/ticket/leg identity, league/event/player,
market/side/line, venue and price/break-even, per-book price/line JSON, book count,
fair/model/final probabilities, absolute/relative edge, confidence, Dabble line,
flags, and later close/result/actual/graded fields. Stable leg keys include line
and side; changes to those create a new identity. For each leg/venue/day a new row
is added only when line, venue price, or final probability rounded to .01 differs
from the last observation. Rendering the same rows or ticket again adds nothing.
`ticket_log` stores suggested venue/mode/size/leg keys, joint probability, EV,
stake and capped payout table, with later result/payout/grade fields. SQLite
triggers reject pick-time updates and deletes on both tables. These logs represent
recommendations seen, not wagers placed.

On `tick()`, logged events that started within 30 minutes get a same-line
multi-book pre-start close using stored quotes only (no added API calls).
Post-start prices are excluded. Missing paired same-line quotes leave close empty;
interpolated closing lines and late catch-up closes are not invented. Supported
box stats/event scores grade legs; missing stats stay pending, pushes drop ticket
legs, and reduced Dabble sizes use the authoritative payout table and cap.

Run exactly:

```sh
python3 models/iterate.py
```

The script is also importable as `models.iterate.run_iteration()` and scheduled
once per Pacific day after 6 a.m. It grades pending pick/ticket/forecast rows,
reports blended/fair/model log loss, Brier and reliability bins, mean CLV
(`close_fair - pick fair`), hit rate versus predicted by market, league, probability
bucket, and relative-edge buckets <4%, 4–8%, 8–15%, >15%, plus realized/expected
ticket payouts. Calibration counts one outcome per leg/day to avoid overweighting
repeated price/venue observations. Pushes are omitted from binary calibration.

A small grid fits shrink toward .5 and model weight by prop/game market type on
the earliest 75% of graded observations; the latest 25% is untouched evaluation,
with equal timestamps kept together. A market type needs >=200 evaluation legs
and lower held-out log loss to change. Promotion requires lower aggregate held-out
log loss too. Registry versions store params, fit/eval window, metrics and UTC
promotion time. Otherwise reports say `insufficient data, kept vX` (or no
improvement). The app reads only the promoted version and falls back to .85 shrink,
.35 prop / .15 game model weight if missing/invalid. Pick-time shrink is recorded
in flags so later fitting can recover the original raw reference.

Outputs: `data/iteration/registry.json`, `CHANGELOG.md`, `latest.json`, `latest.md`.
`MB_ITERATION_DIR` can isolate output for tests. `/lab` includes the Learning loop
summary, four-decimal family metrics/CIs, leakage pass/fail tooltip chips, and a
one-line per-market verdict. Calibration is on selected observed legs and assumed
correlations remain a limitation; even a promoted version does not establish an
executable betting advantage.

Offline verification (no listener, no real Odds API calls):

```sh
cp data/master.db /tmp/mb_edge.db
MB_DB=/tmp/mb_edge.db SCHEDULER=0 python3 -m unittest discover -s tests
```

## P0 confidence and independent model updates

Confidence is a High/Medium/Low heuristic combining predictive PMF/quantile
spread relative to the line, history sample size/cold start, agreeing books and
no-vig dispersion, model-market disagreement, and missing inputs. Its tooltip
shows these components. Missing evidence lowers confidence; a probability-bearing
leg never shows Unknown. This is not a validated estimation interval.
Every recommendation remains paper-only while executable-line proof is missing.
Sport/market promoted iterate weights override pooled weights; sparse fallbacks
are explicitly labeled unvalidated. Integer props with unknown settlement rules
are excluded from priced suggestions. PRA projections use a joint-total family.
See `docs/P0_STATUS.md` for evidence gaps and `research/MODEL_SCOREBOARD.md` for
CV, reused holdout and 2026 live numbers.


### Paper entries and ticket exposure

The Paper leads panel on `/picks` includes all `paper:` tagged pick-log entries,
including entries produced outside `paper_leads.generate`. Filter with
`paper_angle=paper:<angle>` and `paper_status=pending` or `settled`. Filters apply
before the display limit. Existing `pick_settlement` payloads supply outcomes,
probability CLV, line CLV and grading status; absent CLV displays `—`, including
before the settlement table exists. Rendering never runs settlement. The scheduled
`models.pick_tracking.update(a)` job captures pregame closes and grades outcomes;
review its frozen pick scorecard for pending/unresolved outcomes. Captured CLV is
not an official closing quote.

Ticket cards keep shared-risk clusters, weakest legs, all-hit conditions, failure
scenarios, replacement candidates and dependence sensitivity. Header paper EV uses
the selected stake. Cross-ticket exposure sums stakes containing each repeated leg;
builds sharing legs are not independent. Both rankings remain **Most likely to hit**
and **Best value**.
