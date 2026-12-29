# W1 — placeable diagnostics and captured market coverage

Implemented only in `engine/placeable.py`, the placeable rebuild path, and `tests/test_placeable.py`. No UI changes. No commits, pushes, or orders. Existing unrelated work was left untouched.

## Rules and behavior

- Admission still delegates exclusively to `engine.parlay_rules.admit`; Model≥0.89, ask≤0.90, and model−ask≤0.15 remain unchanged, along with lineup, risk, and other rules.
- Rejected scored legs are ranked by `min(model - 0.89, 0.90 - ask)` descending, with disagreement excess and model probability as tie breakers. Top 50 include all admission reasons and individual gate distances. Positive margin means the two numerical gates pass; other rules can still reject.
- Captured PROP NO asks are scored as under at the recorded half-point strike. NO ask is never derived from YES. Game ML/spread/total candidates come from cached Kalshi freezes, explicit quote asks, and supported ladder contracts; their probabilities use the existing game-model adapter through `top_lists.model_prob`. Missing models fail closed.
- Ladder spread sides require an unambiguous captured subtitle/team match. Integer game thresholds are skipped across game sources because equality versus push semantics are not established. ML ladders without explicit selection metadata are not invented; ML uses captured game rows/quotes.
- Latest ladder capture is selected before checking price, so a missing latest NO ask cannot resurrect an older price. Direct quote asks also require captured pregame evidence.
- Full diagnostics persist to `research/cal89/placeable_2026-10-28.json` on placeable rebuild, independently of unchanged snapshot rows. Near misses, model exclusions, and coverage also enter snapshot rules. The report says “not a bet ticket.”

## Cached run

Fixed cutoff: **2026-10-28 19:00 UTC** (12:00 PT), using read-only database connections. Captures and model caches are mutable on the shared workspace, so this is a dated diagnostic, not a live execution claim. Candidate coverage counts can include both quote/freeze and ladder evidence for a game strike.

- Candidates: 8,136; scored: 4,486; model exclusions: 3,650.
- Model≥89: 137; ask≤90: 3,799; intersection: 32; admitted: 0.
- Rejected scored legs: 4,486; top 50 retained. All scored props lack confirmed lineup evidence at the quote cutoff. Game candidates have no cached model in this run.

Model exclusions: {"No cached model": 3616, "player listed Out in projection (prop would void, not win)": 34}.

| Near miss | Side | Model | Ask | Weakest gate margin | Failure reasons |
|---|---|---:|---:|---:|---|
| Leon Draisaitl / PROP:player_points | under (no) | 0.9700 | 0.79 | 0.0800 | Model % exceeds Kalshi ask by > 0.15 (market disagreement; long-shot by price); Prop requires a starter in the confirmed lineup |
| Connor McDavid / PROP:player_points | under (no) | 0.9694 | 0.77 | 0.0794 | Model % exceeds Kalshi ask by > 0.15 (market disagreement; long-shot by price); Prop requires a starter in the confirmed lineup |
| Matvei Michkov / PROP:player_points | under (no) | 0.9417 | 0.84 | 0.0517 | Prop requires a starter in the confirmed lineup |
| Cole Knuble / PROP:player_points | under (no) | 0.9407 | 0.78 | 0.0507 | Model % exceeds Kalshi ask by > 0.15 (market disagreement; long-shot by price); Prop requires a starter in the confirmed lineup |
| Nathan MacKinnon / PROP:player_points | under (no) | 0.9362 | 0.85 | 0.0462 | Prop requires a starter in the confirmed lineup |
| Matvei Gridin / PROP:player_points | under (no) | 0.9485 | 0.86 | 0.0400 | Prop requires a starter in the confirmed lineup |
| Matty Beniers / PROP:player_points | under (no) | 0.9400 | 0.86 | 0.0400 | Prop requires a starter in the confirmed lineup |
| Joel Farabee / PROP:player_points | under (no) | 0.9384 | 0.86 | 0.0400 | Prop requires a starter in the confirmed lineup |
| Bobby McMann / PROP:player_points | under (no) | 0.9334 | 0.86 | 0.0400 | Prop requires a starter in the confirmed lineup |
| Matt Coronato / PROP:player_points | under (no) | 0.9275 | 0.85 | 0.0375 | Prop requires a starter in the confirmed lineup |

Failure counters (overlapping):

```json
{
  "Model probability must be >= 0.89 and <= 1": 4349,
  "Model % exceeds Kalshi ask by > 0.15 (market disagreement; long-shot by price)": 389,
  "Prop requires a starter in the confirmed lineup": 4486,
  "Bench or back-to-back prop excluded": 440,
  "Kalshi yes ask must be > 0 and <= 0.90": 687,
  "Current/projected blowout: minutes-dependent leg excluded": 736
}
```

Candidate coverage by captured market/side:

```json
{
  "PROP:player_points_rebounds_assists:yes": 199,
  "PROP:player_threes:yes": 548,
  "PROP:player_assists:yes": 390,
  "PROP:player_rebounds:yes": 510,
  "PROP:player_points:yes": 665,
  "SPREAD:yes": 1174,
  "TOTAL:yes": 1157,
  "ML:yes": 32,
  "TOTAL:no": 384,
  "SPREAD:no": 408,
  "PROP:player_points_rebounds_assists:no": 186,
  "PROP:player_threes:no": 488,
  "PROP:player_assists:no": 360,
  "PROP:player_rebounds:no": 510,
  "PROP:player_points:no": 664,
  "PROP:player_goals:yes": 252,
  "PROP:player_goals:no": 209
}
```

## Validation

`python3 -m pytest tests/test_placeable.py tests/test_parlay_rules.py tests/test_top_lists.py -q` — **62 passed**. Includes near-miss ordering, missing/nonfinite inputs, captured NO price/side, no synthetic price, integer ladder rejection, explicit quote asks, cached game success/missing-model rejection, and 89/90/15 boundary checks. Python compilation and scoped `git diff --check` also pass.
