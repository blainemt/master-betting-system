# Game-market legs for Bet Placer's pool (CBB + NBA; NHL blocked)

Built by `build_legs.py` (read-only: forecast files + public Kalshi GET `/markets?series_ticker=...&status=open`; no orders, RFQs, account endpoints or DB writes; writes only the JSON files here). Rerun any time: `cd /workspace/master-betting && python3 research/codex_manager/game_market_legs/build_legs.py` (~11 s). `legs_latest.json` is always the newest build; `legs_2026-12-02.json` is the first build of the day.

**Status Dec 2 2026 4:05 PM PT: 0 eligible legs.** Every leg is listed with `eligible=false` and exact `ineligible_reasons`. Do not place anything from this file unless `eligible=true`.

## Schema
`{meta, legs[]}`. `meta`: built_at_utc, built_pt, gate, calibration_params, counts, eligible_total, nhl_open_markets_no_model, skipped_models, models{cbb,nba: provenance, calibration_status, identity_status}.

Each leg keeps the key names of Bet Placer's `pool.json` legs (`t, ev, lg, game, tip, player(null), ser, mk, k, ask, bid, model_p, cal_p, cal_use, fee, status`) and adds:
- `side` yes|no (the leg is that side of ticker `t`; `ask`/`bid` are that side's live Kalshi dollars), `label` (Kalshi yes_sub_title), `k` = strike (spread/total/team-total) else null.
- `mk`: game_ml | game_spread | game_total | team_total. `lg`: cbb | nba.
- `model_p` = served p for that side (serve_cap: None if saturated), `model_p_raw`, `model_p_saturated` (p<=0.05 or >=0.95 -> NaN -> skip), `cal_p` = `engine.alt_ladder.cal_prob(model_p, ask, lg, 'GAME', params)` (None = no calibrator; nba|game has leg_prob w=0 so cal p = ask).
- `eligible` = cal_p >= ask + fee + 0.01 AND cal_p/(ask+fee) >= 1.0 AND not saturated AND ask in (0.03,0.97) AND forecast <=3 h old (no fallback to older) AND game >=10 min from start. `ineligible_reasons` = stable codes: `no_calibrator`, `beats_ask_gate_fail`, `model_p_saturated`, `ask_missing_or_empty_book_placeholder`.
- DIAGNOSTIC ONLY (never an eligibility signal): `raw_gate_pass_diagnostic` (raw model p would clear ask+fee+1c), `model_minus_ask`, `model_exceeds_ask_by_8pp_plus` (standing rule: drop legs where the model is 8+ pts above the market).
- Provenance: `model_id`, `model_provenance`, `calibration_status`, `identity_status`, `forecast_issued_at`, `forecast_age_min`, `live_price_observed_at`, `ask_size`.

## Sources
- CBB: `research/cbb_track_2026-11-30/shadow/quotes.jsonl` (hourly price-free frozen shadow model `cbb_track_travel_v1_2026-11-30`, newest row per ticker; winner / spread / total series).
- NBA: `research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6/forecasts.jsonl` (forward-watch team-form baseline; moneyline, spread, total, team total).
- NHL: no price-free model (v2 NHL/NBA game forecasts are retired because training included SBR archive data; models/gamelines_certified registry expired Nov 6). Open Kalshi NHL game markets are counted in `meta.nhl_open_markets_no_model` only; no NHL legs are exposed (no unmodeled legs).

## How Bet Placer should read it
Load `legs_latest.json`, keep `eligible == true` (currently none), refresh the ask from Kalshi at placement (the file's ask is a snapshot), then run the usual `place_combo` per-leg gate. Rows with `raw_gate_pass_diagnostic` are not edges: the CBB shadow model is worse than the Kalshi ask on the Dec 1 freeze, and worse than the closing market on 2024-26 holdouts.
