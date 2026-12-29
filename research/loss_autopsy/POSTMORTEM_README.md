# Local post-mortem pipeline

Deterministic Python audit of settled Kalshi tickets and Dabble slips. No LLM calls, no database access, and no writes outside `research/loss_autopsy/`. Existing `autopsy.py`, `context_signals.py`, `daily.py`, and `LESSONS.md` are unchanged.

## Run

One-line command to run automatically after each settled slate:

```sh
cd /workspace/master-betting && python3 research/loss_autopsy/postmortem_pipeline.py --all && python3 research/loss_autopsy/postmortem_pipeline.py --latest
```

To audit a specific slate, replace `--latest` with `--slate YYYY-MM-DD`.

- `--slate YYYY-MM-DD`: one slate.
- `--latest`: latest slate with settled Kalshi tickets or graded Dabble slips (default).
- `--all`: full history.
- `--fetch-odds`: optionally request historical closing odds from The Odds API using `ODDS_API_KEY`. Results are cached in `cache/sharp_odds/`, one file per game. Limits: `--max-odds-games` (20) and `--max-odds-credits` (5000).
- `--enrich-boxes`: fetch free ESPN box scores for all Kalshi games in scope. Single-slate runs already fetch free box scores for placed Kalshi legs.
- `--offline`: disable all network access.

The existing local runner is `research/loss_autopsy/daily.py` (also called through `autopsy.py`). It remains the legacy morning autopsy. No system cron was found on this machine, and no scheduler was changed. The one-line command above can be added to an external scheduler or called after grading.

## Outputs

- `postmortems/postmortem_YYYY-MM-DD.md` and matching JSON: single-slate report.
- `postmortems/postmortem_all.md`, `postmortem_all.json`: full history.
- `postmortems/postmortem_latest.md`: most recent latest-slate or full-history run.
- `counterfactuals_latest.jsonl`, `counterfactuals_all.jsonl`: missed legs and passed winners.
- `clv_execution_audit.json`, `calibration_leakage_ledger.json`, `dabble_audit.json`.
- `feature_improvement_queue.jsonl`: deduplicated research proposals; reruns preserve worker status.

A historical `--slate` run writes only its dated reports and the improvement queue, leaving the canonical latest files unchanged.

## Future board snapshots

Bet Placer and Slate Planner should append one JSON object per candidate leg and decision wave to `research/loss_autopsy/board_snapshots/YYYY-MM-DD.jsonl`, including both placed and passed candidates. Write the decision snapshot before tip-off. Prices and probabilities are decimals from 0 to 1 and always refer to the selected side.

```json
{"schema_version":1,"slate_date":"2026-12-27","captured_at":"2026-12-27T15:00:00-08:00","tip":"2026-12-27T16:00:00-08:00","wave":"D27W1","ticker":"KXNBAPTS-27DEC27... ","player":"Player Name","team":"DEN","side":"yes","side_ask":0.84,"side_bid":0.82,"opposite_ask":0.18,"model_p":0.82,"cal_use":0.83,"has_model":true,"decision":"passed","pass_reason":"filtered_by_model_below_ask","filter_codes":["MODEL_BELOW_ASK"],"rank":42,"injury":null}
```

Required fields: `slate_date`, `captured_at`, `tip`, `ticker`, `side`, `side_ask`, `decision`. Use `null` for unavailable values. Allowed `decision`: `placed` or `passed`. Suggested `pass_reason` values: `filtered_by_model_below_ask`, `filtered_by_rule: <code>`, `lower_rank`, `capacity_cap`, `unmodeled`, `not_priced`.

To record a closing Kalshi midpoint, append another pre-tip row for the same ticker and side with `closing_kalshi_mid` and `closing_kalshi_ts`, captured within 60 minutes before tip. Rows captured at or after tip are ignored.

For execution attribution, save `chosen_quote.creator_id` (or `maker_id`) on every receipt, together with `rfq_id`, `quote_id`, fill price, contracts, and fee. `rfq_creator_id` identifies the requesting account, not the maker.

## Dabble

Dabble slips are graded from final ESPN box scores. Held and paper slips are graded for research while retaining their original placement classification. A player absent from a box score is marked void only when there is evidence that the player did not play. Supplemental sourced evidence is in `dabble_participation_evidence.json`.
