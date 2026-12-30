# GB-198 mandatory model gate — status (Dec 29 2026, ~8:55 PM PT)

## Gate
- `research/live_snipe/mandatory_model_gate.py`: every leg needs a fresh (<=24h) in-house model_p >= floor (0.90 default) and >= its side ask; props also need projected minutes/role (NBA >= 25 projected minutes, no blowout flag; NHL top-3 forward lines / top-2 pairs), a fresh injury snapshot with the player not out/questionable, and no recent trade/waiver (re-signings/extensions no longer count).
- Game lines (spread, total, team total, moneyline; full game only) now get an in-house probability from `research/live_snipe/game_line_model.py` (joint team-score model, ESPN schedules strictly before the slate). Period markets (1H/quarters) abstain and are rejected unless they carry a recorded model.
- Optional extra filters: reads `research/bulletproof/leg_filters_2026-12-30.json`, else `research/bulletproof/leg_filters_2026-12-30.md` (a ```json block, or `key: value` lines). Keys: exclude_series, exclude_tickers, exclude_players, exclude_sports, exclude_teams, allowed_sports, min_model_p, min_side_ask, min_projected_minutes, props_only, game_lines_only, max_model_age_h. A present but unreadable file fails closed. Neither file exists yet; tested with a temporary file and removed it.

## Wiring
- `fast_parlay_placer.py`: legacy pool prep, the v2 `keep_alts` path (was returning before the gate; fixed), and a re-check right before each quote accept.
- Manual RFQ helpers patched earlier (dec29_pm, dec29_nbanhl, dec29_rinser, dec29_retry).
- `research/live_snipe/kq.py`: any PUT to an RFQ quote `/accept` through the shared client resolves the combo's legs and runs `require_all_legs`; refusal raises before the accept is sent. Covers scripts that use `fp.default_req()`. Local copies of kq.py in old folders are not wrapped.

## Dry runs (Dec 30 pool, 8:45 PM PT, zero non-GET calls)
- v2: 50X built with 2 legs, both gate-passed (UTA team total over 92.5 YES model 0.9416; BOS spread 37.5 NO model 0.9617). Higher rungs short of legs.
- legacy: 1 gate-passed leg (Towns rebounds 8+), no ticket.
- NBA/NHL Dec 30 prop forecasts are 20h old; v2 drops those props as stale until `ensure_forecasts.py` refreshes at 3:45 AM PT.
- Unit tests: 26 passed.

## Other fixes
- Live tracker model %: an open leg whose live price differs from its placement-time model by >30pp now uses the live price. Live tickets now show model within ~0.2pp of live.
- fbq925 / fbq889 test windows capped at 2026-12-26 (sealed holdout). fbq345 calibrator fit per sport.
