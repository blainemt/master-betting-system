# CFB posted-line grading protocol

Paper only. Run from `/workspace/master-betting`:

```bash
python3 -m models.v2.cfb.posted_line_grader \
  --quotes NEW_QUOTES.jsonl \
  --forecasts SAVED_FORECASTS.jsonl \
  --outcomes FINAL_OUTCOMES.jsonl
```

The command reads three JSONL inputs and emits grades, exclusion counts and metrics to stdout. It never writes a DB, list, forecast or bet. If saving stdout, choose a new research artifact. Unit fixtures are executable examples in tests/test_gap_i_grading.py.

## Quote adapter contract

Each row needs `sport: "cfb"`, `source`, `source_receipt`, `event_id`, `player_id`, `market` (Odds API name such as `player_rush_yds`), numeric `line`, timezone-aware `fetched_at`, `start_utc`, and `pregame: true`. Optional `market_p` is a two-sided, same-strike no-vig Over probability in [0,1], never a one-sided DFS feed price. A source receipt must identify the saved raw response and receipt/hash. Retain the original source event/player IDs in the adapter audit.

Use ESPN event/player IDs. K's normalized `receipt_sha256` can supply provenance, but some platform event/player IDs are different namespaces, some rows have only names, and football Kalshi rows have no verified start. They cannot be passed through as ESPN IDs. Build an audited exact identity bridge (ESPN roster/event/date/team + unique normalized name where needed), retain conflicting and unmatched rows, and never choose a match using its outcome. No fuzzy name guess, guessed start, or nearest-line substitution. Validate mapping before outcomes are opened. Do not represent a newly retrieved historical response as a contemporaneously saved receipt.

For prospective grading, `fetched_at` is the actual locally archived receipt time; a website's historical `ts` alone is insufficient. Earliest eligible quote per source/event/player/market/strike is graded. Opposite side views share the same Over contract probability, so More/Less do not double the effective sample size. Deduplicate across source copies for proper-score denominators; report quote coverage separately.

## Saved forecast adapter contract

Each row needs `event_id`, `player_id`, `market`, `generated`, `features_asof` and `train_max_date` (PT dates), `distribution`, `model_incumbent`, and `model_version`. Both distribution fields contain `quantiles` (the actual issued 99 values) or `pmf`; do not rescore a smoother research distribution under the serving label. The selected forecast is the latest saved by quote receipt time. Both feature/training dates must be strictly before target PT game date. Use an immutable issued file/receipt; the pure grader validates the timestamps but cannot cryptographically establish a claimed publication time on its own.

The current CFB daily export nests candidate markets and baseline under `players[...].markets[market].model_incumbent`; an adapter must flatten those with the payload's generated/model_version and player's ESPN identity. Missing timestamps/IDs are abstentions. Preserve `admitted_to_picks: false`.

## Outcome adapter contract

Each row needs exact `event_id`, `player_id`, `market`, numeric `actual` and `completed: true`. `void: true` means DNP/void under the specific venue settlement rule; do not assume every missing box stat is zero or a universal void. Conflicting outcomes for one identity raise an error. Missing/nonfinal outcomes stay unresolved. Equality at the line is recorded as a push before scoring. Other integer-line contracts are excluded until serving push probabilities and venue void/reduction rules are certified. Half-point rushing lines retain negative yards.

## Fixed evaluation and admission

Parameters/selection must be preregistered before new test outcomes. Train and choose only on earlier PT dates. Keep current live incumbent and market no-vig separate, compare exactly the affected contract cohort using 5,000 paired game-cluster draws (seed10302026), and require lower95% gain bounds >0 for BOTH Brier and log loss. Save both-side equal-width decile reliability and ECE, row/game/date counts, exclusions and source/forecast hashes. A new ranking rule additionally needs top-N hit-rate noninferiority with paired game-cluster CI. A favorable pseudo-line or baseline-only result cannot substitute for real posted-line/current-incumbent evidence.

No current CFB live prop incumbent is certified, so a baseline comparison is explicitly research. The found one-week source sample does not resolve prospective publication receipts, lineup/injury availability, exported-distribution calibration, top-N admission, or same-game dependence. Injury gate remains on. After sufficient K captures, archive both forecasts and receipts first, then grade only once those games have finalized. No live promotion is enabled by this grader.
