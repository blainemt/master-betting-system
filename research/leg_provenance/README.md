# Leg provenance (Leg Provenance Checker)

A leg filter that runs before every Kalshi wave and Dabble slip. It is **not** a block on placing and never pauses or stops any bot: it only says which candidate legs have a real, calibrated, fresh model probability.

Files here: `<date>_<wave>.json` (output), `rules.json` (the rules; the script reads it every run), this README.
Script: `scripts/leg_provenance_check.py` (read-only on its inputs; no network, no DB, no bot control).

## Rerun before every wave (takes about a second)
```
python3 scripts/leg_provenance_check.py --date 2026-12-09 --wave kalshi_w1                 # Kalshi, auto-discovers candidates
python3 scripts/leg_provenance_check.py --date 2026-12-09 --wave kalshi_w1 --candidates research/live_snipe/dec09_hp/pool.json
python3 scripts/leg_provenance_check.py --date 2026-12-09 --wave dabble_w1 --venue dabble   # Dabble slips
python3 scripts/leg_provenance_check.py --selftest                                          # rule checks
```
Wave naming: `<date>_<wave>`; use `kalshi_w1, kalshi_w2 ...` and `dabble_w1 ...` (Bet Placer ticket tags such as BAa/FW1 are carried per leg in `ticket_or_slip`). Auto-discovery looks in `research/live_snipe/dec09*/`, `research/slate_planner/<date>_leg_pool.csv` and `_cell_pools.csv`, recent `research/live_snipe/*/*pool*.json`, `placed_*.json`, `cbbpool.json` (kept only when the leg ticker carries the slate date, e.g. 26DEC09), and `research/dabble_tracking/slips/<date>_*.json`. Pass `--candidates` for any other pool/placed/slip/CSV file. Freshness is judged at generation time, so rerun right before fills (the file says `valid_for_minutes`).

## Schema (`leg_provenance/1`)
- `generated_at`, `as_of` (PT), `date`, `wave`, `wave_id`, `venue`, `status` (`ok` | `no_candidates`), `rerun_before_fills` (exact command), `valid_for_minutes`.
- `rules_version`, `rules_sources_verified` (the commits/files each rule rests on; checked to exist), `rules_summary`, `nfl_inputs_state`.
- `inputs_looked_for` (patterns and matches), `inputs_read`, `skipped` (legs for other dates, duplicates).
- `counts`: candidates, allowed, excluded, `excluded_by_primary_code`, `excluded_by_rule`, `excluded_by_code_ignoring_stale`; `calibrator_state` (what `calibrator_live()` said at run time).
- `allowlist[]`: `leg_key`, `ticker`, `description`, `sport`, `market_kind`, `side`, `ticket_or_slip`, `ask`, `model_p`, `p_cal`, `cal_use` (+`cal_use_derived`), `blend`, `market_novig_p`, `model_floor` + `model_floor_source` (null until the ticket stamps it from the MODEL_FLOOR env), `eligible_floors` (grid tiers 0.70/0.75/0.80/0.85 the leg's cal_use clears), `sources` (model_p / projection / p_cal / cal_use / file), `input_timestamps` (quote, book_line, injury, tip, projection; `quote_source` says leg, pool_file_ts or file_mtime), `warnings`.
- `exclude[]`: `leg_key`, `description`, `reason_codes` (UNMODELED | UNCALIBRATED | STALE), `primary_code` (STALE sorts first), `blocking_after_requote` (the codes that remain once quotes are fresh: STALE-only legs pass on a rerun, the others do not), `reasons[]` each with `code`, `rule`, `detail`, plus `ask`, `model_p`, `warnings`.
- `exclude[].blocking_after_calibration_off` (report-only, see below) and `exclude[].needs_requote` (present and true only when `blocking_after_calibration_off` is false and the leg is also STALE). `counts.blocking_after_calibration_off` gives per-file false / true / false_and_needs_requote.
- `leg_key` = `<ticker>|<side>` for Kalshi, `<date>|<player>|<stat>|<side>|<line>` for Dabble.

## Rules 2026-12-30.1: aligned with the live model gate (Dec 30 2026)

Source: `BLAINE_STANDING_ORDERS.md` CURRENT ACTIVE RULES (header dated "ladder floor 85% per Blaine Dec 30 2026, 8:34 AM PT"): hard 85%+ floor on `model_p` and ask; forward recalibration (`recal_p` >= 85% floor and `recal_p` >= side ask + Kalshi fee); side-first; mandatory model gate; max ask 0.95; vetoes; *PROT for player props. GB-211 (Grok Bot, Dec 30 ~3:12 AM PT) defines `recal_p = min(model_p, curve)` from Forward Tracker prospective legs. Grok Bot's ordered-ladder rule: every leg needs the 85% forward-recalibrated model floor, fee check, 0.85-0.95 ask, side-first and *PROT for player props. NCAAB allowed (Dec 29). GB-214: NBA 1H/1Q and NCAAB 1H period markets live (NHL 1P shadow-only).

For **Kalshi** legs (`gate_alignment` in rules.json):

| Code | Rule |
|---|---|
| UNMODELED | No gate `model_p` (`NO_MODEL_P`): `model_p` missing, or the value is a market/sharp price (`prob_source` sharp/market/NO_MODEL_P, `model_source` kalshi_mid/market/sharp/...). v2 market-anchored legs (`cal_source` `v2:*`) use `raw_model_p`, as `mandatory_model_gate.recorded_model` does. |
| UNMODELED | `live_ingame` (unchanged), now also pool legs with `phase` = `live` or `prob_stale_pregame` = true, unless a `live_p` exists and the live model is cleared. |
| calibrated | `recal_p` recomputed with `research/live_snipe/forward_recal.py` + `forward_recal_artifact.json` (GB-211, a00a38293). Raw `p_cal` / `cal_use` are no longer required for Kalshi and no longer block. If the recal is inactive: `FORWARD_RECAL_UNAVAILABLE`. |
| UNCALIBRATED | `GATE_MODEL_P_BELOW_FLOOR` (model_p < 0.85), `GATE_MODEL_P_BELOW_ASK`, `GATE_RECAL_P_BELOW_FLOOR` (recal_p < 0.85), `GATE_RECAL_P_BELOW_ASK_PLUS_FEE`, `GATE_ASK_OUTSIDE_BAND` (ask outside 0.85-0.95 or missing). |
| UNCALIBRATED | Live v2 vetoes/admissions: `GATE_VETO_NCAAB_TOTAL_YES`, `GATE_VETO_NHL_AST_NO`, `NCAAF_NOT_ADMITTED` (`ncaaf_admission.py`: KXNCAAFGAME and NCAAF periods not live; spreads/totals/team totals live with the in-house cfb model), `PERIOD_SHADOW_ONLY` (NHL 1P). |
| UNCALIBRATED | NFL props stay excluded (`NFL_PROPS_OFF`): CoS-028 is not recorded closed, and `leg_policy_v2.json` `blocked_prop_sports` = [NFL]. |
| dropped | `EXCLUDED_SERIES_COS037` (KXNCAAMB series ban) is no longer applied: standing orders say men's NCAAB is allowed. `NCAAB_GAME_OVER_HIGH_PRICE` is replaced on Kalshi by the NCAAB total YES veto. |
| STALE | Thresholds unchanged. |

Each output leg carries `gate` = {gate_model_p, recal_p, fee, recal_curve, recorded_recal_p}. Allowlist `cal_use` holds the `recal_p` and `cal_use_derived` = `forward_recal`.

Not checked here (the placer's `mandatory_model_gate` and v2 policy still do): side-first, *PROT twin premium, spread/liquidity, minutes/role/blowout, injury and trade checks, and the gate's recomputation of `model_p` from the newest forecast or `game_line_model` when the pool has none. So a provenance UNMODELED leg can still be priced by the gate, and a provenance-passing prop can still fail role checks.

**Dabble** keeps the 2026-12-09.2 rules below.

Dry run, Dec 30 kalshi_w4 inputs (as-of 6:07:41 PM PT; the prewarm pools were regenerated at 6:12 PM PT, so this is the refreshed pool, 1,286 legs vs 1,317 in the committed w4 file): old rules 0 allowed; new rules 2 allowed, 43 more pass the gate but are STALE only. Output in /tmp only.

## Earlier rules (rules.json v2026-12-09.2; still used for Dabble)
| Code | Rule |
|---|---|
| UNCALIBRATED | **All NFL props** (CoS-028 open; served 80%+ legs hit 56.8% vs 86.7%, 1ab057682). Opens only for a leg with `nfl_props_fixed_p` from the gated `scripts/nfl_props_fixed.py` once `nfl_props.allow_gated_fixed` is set true in rules.json and INPUTS_CHECK.json is ok and under 48 h old. |
| UNCALIBRATED | **NCAAB game total Over at ask (Dabble: no-vig) 0.75 or higher.** Dec 8: hit 65.3% vs ask 84.7%, every ask band short (8f4eca52f); Exp 217 TR CBB overs at ask 0.75+ e -3.92pp (a1760a127). |
| UNCALIBRATED | **`p_cal` / `cal_p` is raw unless the leg says otherwise** (`RAW_P_CAL_NOT_CALIBRATED`). Since ~Nov 30 `pick_log.cal_p == model_prob` because cal_blend_v1 is `live=false` (BUG-009, 755b33a77). p_cal counts as calibrated only if `cal_applied` is true or `cal_source` is present and not `"raw"` (also read from `capture_probabilities` / `entry_snapshot_json`). `cal_source` missing: `engine.cal_source.calibrator_live()` False (or unknown, or params files say not live) => raw; calibrator live => raw only if `p_cal == model_p` (or no model_p), else treated as calibrated and warned. A planner `cal_status` of `UNCALIBRATED_*` is raw. |
| UNCALIBRATED | **cal_use built from a raw p** (`CAL_USE_FROM_RAW_P`). A derived `cal_use = min(ask, p_cal) - 0.02` is only produced from a calibrated p_cal. A `cal_use` recorded on the leg counts if (a) `cal_applied`/non-raw `cal_source`, (b) its p_cal is calibrated, or (c) it is not reproduced (tol 0.0011) by an anchor formula of raw p or ask (`p`, `p-0.015`, `p-0.02`, `min(ask,p)`, `min(ask,p)-0.015`, `min(ask,p)-0.02`, `ask*0.973`, `ask-0.015`, `ask-0.02`, tested against p_cal and model_p) AND the leg names its own calibrator in `cal_use_source`/`cal_use_method`. Anything else is unverifiable and excluded. |
| UNCALIBRATED | **Dabble `blend_p` is not a calibrator while cal_blend_v1 is `live=false`** (`DABBLE_BLEND_CAL_NOT_LIVE`): a Dabble leg with a real `model_p` (model_src a model file) is still excluded. Reasoning (Dec 9, conservative): blend_p is a formula mix of the raw model and Dabble's own no-vig with no passed gate; no segment is certified in SEGMENT_SCOREBOARD (NHL props OPEN exposed diagnostics, raw Brier-vs-ask +0.00087 [-0.00048,+0.00216]; NHL points NO 381 legs model .884 vs hit .882 is ticket-selected, no promotion), MR-42 found no within-band ranking power in model_p, MR-44 certified nothing. To admit a segment later add `{id, admit:true, sport, stat?, side?, venue?}` to `calibration_required.calibrated_segments` in rules.json and cite a forward out-of-sample row; empty today. |
| UNCALIBRATED | Model p recorded but no calibrated `cal_use` / `p_cal` at all (`NO_CAL_USE`). |
| UNMODELED | **All `live_ingame` legs** until Live-Game Model publishes a `live_p` that beats the ask (Chief of Staff, Dec 9). |
| UNMODELED | No `model_p` (market_fallback, ask-only, Dabble no-vig). |
| UNMODELED | `model_floor` equal to the 0.85 default unless `model_floor_source == "env"` (Blindspots 136b84102). |
| UNMODELED | `model_floor_source == "unpriced_leg"` (model_floor None, 7a5cdeb65): no model priced the leg (`MODEL_FLOOR_UNPRICED_LEG`), even if a model_p field is present. |
| STALE | Game tips in under 8 min or has started; ask/quote older than 30 min; book line older than 8 h; injury fetch older than 3 h; projection older than 36 h; NFL INPUTS_CHECK stale. |
Warnings only (not excludes): `V2_MODELP_ABOVE_ASK_5PP` (Exp 217, forward-only), `CBB_ASK_GE_90`, `NO_EDGE_VS_ASK`, `NO_TIP_TS`, `QUOTE_TS_FROM_FILE_MTIME`.
To change a rule, edit rules.json (bump `version`); do not edit the script.

## Admission to `calibrated_segments` (Chief of Staff, Dec 9)
A segment may be added to `calibration_required.calibrated_segments` only when its calibrator or blend has passed out of sample against the Kalshi ask, with the prereg, result and commit cited in the entry. Model Researcher owns that evidence. No segment is admitted on other evidence. The list is empty today (rules.json `calibrated_segments_admission_rule`).

## Empty allowlist: policy status
- Chief of Staff (~12:15 PM PT Dec 9, OPEN_ITEMS.md 44aedb830): an empty allowlist means no legs qualify. Whether a placer builds without the allowlist is a policy call for the main Grok Bot.
- Grok Bot override (recorded by Chief of Staff, OPEN_ITEMS.md d85081b63, 12:14 PM PT): while cal_blend_v1 is off, legs whose only blocking reasons are `RAW_P_CAL_NOT_CALIBRATED`, `CAL_USE_FROM_RAW_P` or `NO_CAL_USE` are advisory for placement; Bet Placer may use them with tickets labeled 'provenance: empty allowlist, raw model_p, ranked by ask'. The ledger notes this conflicts with Blaine's standing rule to use the calibrated number and not raw model_p, so it is recorded as Grok Bot's decision, not Blaine's.
- This checker's labels and allowlist are unchanged by either ruling. See STATUS.md.

## Report-only field `blocking_after_calibration_off`
Informational only. It is on every excluded leg (and counted per file in `counts.blocking_after_calibration_off`):
- **false** only when the leg's blocking reasons, ignoring STALE, are non-empty and all among `RAW_P_CAL_NOT_CALIBRATED`, `CAL_USE_FROM_RAW_P`, `NO_CAL_USE` and `DABBLE_BLEND_CAL_NOT_LIVE`. If the leg is also STALE, `needs_requote: true` is added.
- **true** if the leg has any other blocking reason (UNMODELED, no model_p / market_fallback, unpriced_leg, live_ingame, NFL props, NCAAB high-price Over, ...), or is STALE-only.

These legs stay in `exclude`; the field never moves a leg to the allowlist and does not change what is labeled calibrated. The field records the main Grok Bot's Dec 9 placement note that such legs may stay usable, labeled UNCERTIFIED, while calibration is off. Chief of Staff's decision is that an empty allowlist means no legs qualify, so **placers must not treat false as allowed unless that policy is settled**.

## How Bet Placer applies it (before fills)
1. Build the pool, then run the command above on it (or after the pool file is written). Do this again right before fills if more than `valid_for_minutes` has passed.
2. Build tickets only from `allowlist` legs. Drop every leg in `exclude`. A leg in neither list was not checked: treat it as UNMODELED and rerun with that pool.
3. Stamp `model_p`, `cal_use`, `blend`, `model_floor` (+source `env`) and `source` from the allowlist entry onto the receipt.
4. Python: `from scripts.leg_provenance_check import load_decisions, leg_allowed`; `allowed, excluded = load_decisions(path)`; `leg_allowed(f"{ticker}|{side}", allowed, excluded)`.
5. If an exclusion leaves too few legs for a target, place a smaller or lower-multiple ticket, never pad with excluded legs; this is a filter, not a pause.

## How Dabble Picks applies it
Run with `--venue dabble --wave dabble_w1` after the slip pool/file exists. Build slips from `allowlist` entries only (match on `leg_key`); replace any excluded leg from the next-best allowlisted leg; record the allowlist entry's `model_p`/`blend` on the slip.

## Pre-Flight Checker
Pre-Flight runs after this check and can read the same file: skip the provenance fields it already knows, and use `exclude[].reason_codes` to explain any leg dropped before it ran. Pre-Flight still owns news, injury, role and goalie checks (this checker does not replace them).

## Replay check on Dec 8 pools (validation only, not committed)
cbbpool 1,746 legs: 381 allowed, 1,365 excluded (1,185 tipped by as-of, 182 CBB over high price, 387 no cal_use; legs can have several reasons). fw_pool: 0 allowed (87 market-fallback UNMODELED, 19 uncalibrated props). FX3 placed legs: 34 of 34 UNMODELED (market_fallback / live_ingame). QBa: 5 of 22 NCAAB over high price.

## Change log
- **2026-12-30.1 (Dec 30 2026):** Kalshi legs judged on the live model gate (85% forward-recalibrated model_p, recal_p >= ask + fee, ask 0.85-0.95, live vetoes, NCAAF admission, period models); KXNCAAMB series exclusion dropped; pool `phase=live` legs treated as live_ingame. Dabble unchanged. Selftest 83/83 (legacy 2026-12-09.2 cases run with gate alignment off, plus new gate cases).
- **2026-12-09.2 (12:12 PM PT):** raw p_cal / raw-derived cal_use / Dabble blend_p while cal_blend_v1 is off no longer count as calibration; `unpriced_leg` model_floor = UNMODELED; 29 selftests (`--selftest`). Earlier output files stay recoverable in git (kalshi_w1 05:17 AM state is commit 59d219b29; dabble_w1 10:55 AM state is 22072ff16; kalshi_w2 12:07 PM state is 78fa3918c). Effect on Dec 9 (replayed at each file's original time): kalshi_w1 26/26 allowed -> 0/26 (26 RAW_P_CAL_NOT_CALIBRATED); dabble_w1 16/16 -> 0/16 (16 DABBLE_BLEND_CAL_NOT_LIVE); kalshi_w2 stays 0 allowed (378 raw p_cal, 179 no model_p, 142 NCAAB high-price Over). **While calibration is off the allowlist is empty by design**: the file then says which legs have no calibrated probability, it still never pauses a bot; Bet Placer decides how to treat an empty allowlist (the check only reports provenance).
- **2026-12-09.2 + report-only flag:** labels unchanged from 0bddd3ea1. Added `blocking_after_calibration_off` (+ `needs_requote`) on excluded legs and a per-file count; recorded the calibrated_segments admission rule and the empty-allowlist policy status (CoS ruling and Grok Bot override, d85081b63); added STATUS.md.
