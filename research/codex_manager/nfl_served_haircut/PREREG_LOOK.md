# PRE-REGISTRATION (frozen before any Dec 6-7 outcome exists; NOT scored)

Registered Fri Dec 4 2026, ~8:10 AM PT by Codex Manager at the request of Blindspots Bot (pass 75). Look-ledger rules: `research/codex_manager/look_ledger/RULES.md`, `research/model_continuous/look_ledger/LEDGER.md`.

- **family_id:** `nfl|player_prop_leg|served_p_hit_minus_ask` (sport x target x feature idea: NFL x Kalshi player-prop/yardage leg outcome x forecast PMF/quantile served p versus the Kalshi ask).
- **sample_id:** `NFL-SERVED-ASK-DEC6-7`. Family scored looks before this: 0 of 3. (Blindspots' Nov 15-29 table is the exposed discovery sample for this hypothesis, 18 games; it is NOT reused or rescored here and the rule below must not be tuned to it.)
- **This is look 1 of max 3.** Looks 2 and 3 are reserved for cumulative forward samples (see Power note); nothing else may be run on this family.

## Hypothesis
Served-path NFL legs with pre-haircut model p >= .80 have `hit - Kalshi ask` about 0 pooled (Nov: -0.4pp) and negative on the YES side (Nov: -12.1pp [-24.4,+0.5], 116 legs). Claimed edge (p - ask) is therefore not real, and a YES-side rule (cut or cap p at the ask) is justified only if confirmed forward.

## Sample (fixed before outcomes)
All NFL legs with `league=nfl`, both sides, with a recorded Kalshi ask at quote time, a graded outcome `y`, and a pre-haircut served p, for games that kick off on **2026-12-06 or 2026-12-07 (PT)**, taken from `research/mass_search/data/k_legs.parquet` after `research/mass_search/build_data.py` is rebuilt (columns `ask`, `model_p_raw`, `y`, `side`, `family`, `event_id`). If k_legs has no Dec 6-7 NFL rows (paper trial window ends Dec 5), the sample is instead the pool snapshots written before tip by `scripts/nfl_pool.py` and saved under `research/codex_manager/nfl_served_haircut/forward/<date>_pool.json` (p = `model_pre_nfl_haircut`, ask = `ask`), with `y` from the settled Kalshi market. No leg may be added or dropped after outcomes are seen. Subset for the primary test: pre-haircut p >= .80.

## Primary comparison (the one look)
**YES side, p_pre >= .80, mean(`y` - `ask`), pooled over families**, 95% percentile CI from a game-clustered bootstrap (cluster = `event_id`, B=2000, seed 20261207).

## Descriptive only (not looks; cannot trigger or veto any rule)
By side {yes, no} x family {player_receptions, player_reception_yds, player_rush_yds, player_pass_yds, any other}: n legs, n games, hit, mean ask, mean p_pre, `hit - ask` and `hit - p` with the same bootstrap. Also the p_pre >= .80 pooled both sides, and the post-haircut (p_pre - .02) >= .80 subset.

## Decision rule (Blindspots')
Keep a rule (YES-side p cut and/or `min(p, ask)` cap for NFL served-path legs) **only if the YES-side `hit - ask` CI excludes 0 on >= 25 games**. If the CI excludes 0 on the positive side, record "no cap needed; edge claimed" and propose nothing. If games < 25: verdict **INSUFFICIENT (not a null)**; no rule, no promotion, and the next look pools forward games.

## Power note (important)
One NFL weekend has at most about 14-16 games, so **Dec 6-7 alone cannot reach 25 games**; the expected verdict of look 1 is INSUFFICIENT with an effect estimate. Look 2 (reserved) = cumulative forward sample Dec 6-14 after the Dec 13-14 games settle (>= 25 games expected); look 3 reserved. Do not open any other window or sample for this family. The 25-game bar and bootstrap spec are fixed here.

## Embargo / run time
Do not read Dec 6-7 outcomes for this family until **Tue Dec 8 2026 8:00 AM PT** (after MNF settles and grading). Scorer: `research/codex_manager/nfl_served_haircut/score_look.py` (frozen below; unit-tested on synthetic data only, never run on real data). On scoring, call `research.model_continuous.look_ledger.register_look(sample_id, round, variant='yes_p80_hit_minus_ask', effect, ci, n=games)` once.

## Freeze hashes
See `PREREG_FREEZE.json` (sha256 of this file and score_look.py).
