# College data inventory

All three SQLite databases were opened with `mode=ro`; no index was added and no live table was scanned wholesale. The 29 GB snapshot store has `kalshi_ladder_snapshot` indexed by `(event_id, fetched_at, ticker)`, `kalshi_alt_cache` by `key`, and `kalshi_offer_capture` by `(batch_id, phase)`. `master.db` has `quotes`, with `event_id` leading `quotes_snapshot`; `game_lines.db` has `game_events`, `game_lines`, `game_results`, and `game_context`. Its game-event sports were NBA/NFL/NHL; there were no CFB/CBB event rows. Indexed probes of 200 recent existing CBB and 200 existing CFB ESPN IDs found no rows in the snapshot or master quote tables under the tested exact IDs/books; this is a bounded probe, **not** an estimate of all college history, a proof that those tables have no college prices, or an inventory of unindexed offer captures. See `inventory.json` for the exact probes and fields. No unbounded query of `snapshots.db` was used.

`data/cbb/` contained the existing `cbb_efficiency_v1` input, features, OOS forecasts and explicit provider closes: 5,445 games in 2023–24, 5,763 in 2024–25 and 5,748 in 2025–26, plus 140 opening-week current-season games. Its 2026–27 input initially had 212 finals; the shared `data/cbb/` files were updated independently during this work. The work-dir derivative currently contains 1,530 final 2026–27 games and 1,528 valid possession boxes in the captured input; the partial current game day changes while games finish. The derivation uses the saved ESPN final summaries and `data/cbb` participation. The existing 2025/26 v1 prediction fields match our v2 feature inputs to numerical precision on all 12,592 joined games.

`data/cbb/kalshi/` held 162 JSON receipt snapshots from 2026-11-04 16:25–16:39 UTC: 45 each winner/spread/total and 27 first-half files. They are repeated snapshots, not distinct games; each has a capture timestamp and market objects. Some were captured after an event's metadata occurrence time. Counting a capture before Kalshi's `occurrence_datetime` is only a proxy: ESPN scheduled start must be matched before treating it as pregame.

`models/v2/cfb/` contains the lagged score and props models and a 2023–26 player panel with 711/964/957/566 distinct events. The CFB ESPN raw files were offloaded on Nov 22: the local archive manifest lists 16,453 files / 1.91 GB uncompressed, in two SHA-256-verified Drive chunks. The Drive connector returned an unknown-tool error, so that archive was not restored or modified. Public SportsDataverse files were collected instead: 5,513 schedule rows, 11,026 team-box rows and 10,774 advanced-team rows for 2021–26, plus 5,513 betting-table rows. The latter provide lines/source, not both-side prices or certified close timestamps. The 2026 ESPN FBS/FCS board supplement has 1,747 event occurrences across daily group files; duplicate events are deduplicated for modelling. The release's 2026 rows are a partial season, not all FCS games.

`research/forecast_custody/` contained the Nov 27 R383/R384 NBA/NHL file and manifest, not a college custody ledger. The two new local college shadow files have exclusive creation and companion SHA-256 files but are **not** represented as committed R383 custody.

## Public Kalshi listing inventory

The public API's `/historical/cutoff` returned a market settlement cutoff of 2026-09-29 00:00 UTC. Old markets/candles require the `/historical/` tier; `/markets` alone is incomplete. These are settled market *listings*, not evidence of a pregame bid or ask. Live and historical tier queries were paginated to an empty cursor and cached with URL, UTC retrieval time and SHA-256. They were collected at different instants while settlement was ongoing.

| Series | Historical markets | Live-tier settled markets | Earliest observed game occurrence |
|---|---:|---:|---|
| KXNCAAFGAME | 3,010 | 2,232 | 2026-08-28 |
| KXNCAAFSPREAD | 22,322 | 24,583 | 2026-08-28 |
| KXNCAAFTOTAL | 17,276 | 17,999 | 2026-08-28 |
| KXNCAAMBGAME | 10,566 | 2,512 | historical occurrence field absent; ticker/game matching starts Nov 2025 |
| KXNCAAMBSPREAD | 49,363 | 17,409 | historical occurrence field absent; ticker/game matching starts Nov 2025 |
| KXNCAAMBTOTAL | 48,580 | 22,038 | historical occurrence field absent; ticker/game matching starts Nov 2025 |

The old CBB tier lacks `occurrence_datetime`; its start is matched to ESPN by original event date and exact team names or exact abbreviations. Ambiguous/unmatched events stay out. There are no 2025 listings in the returned CFB series, so no earlier CFB Kalshi fold for fitting a holdout blend. `event_map.parquet`, `market_filter_counts.json`, and `candle_coverage.json` record event matching, open-time exclusions, and the actual retrieved pregame candles, respectively. All market lists and candles are public GETs; no Firecrawl or authenticated Kalshi call was used.
