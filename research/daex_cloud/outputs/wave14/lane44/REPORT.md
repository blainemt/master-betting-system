# Lane 44 — MLB third-time-through quick-hook leg-selection rules (CLA-353)

**ALL QUANTITATIVE RESULTS AND WORKED EXAMPLES ARE SYNTHETIC.** This lane translates the synthetic Manager TTO Quick-Hook Index into explicit leg-selection rules for Kalshi Protected Picks ladders and Dabble exact-16 slips. No real data, no holdout-window rows, no database/network/secrets, and no real out-of-sample edge is claimed. Research only; never place bets.

## 1. Scope, common rules, and outputs/lane31 status

- **outputs/lane31:** checked `outputs/` and the worktree; **`outputs/lane31/` is not present on this computer**, so no MLB fatigue/TTO quick-hook prototype could be read. No disputes are raised against it. **What Lane 44 adds:** an independent, explicit synthetic rule engine (`mlb_tto_quick_hook.py`) with a defined Manager TTO Quick-Hook Index, Kalshi ladder thresholds/caps/vetoes, Dabble exact-16 selection, synthetic worked examples, and deterministic tests/results.
- Core six sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB; soccer/tennis/UFC rejected. This rule set is MLB-only for TTO legs (other core sports validated but vetoed as `sport_not_mlb` for this rule family).
- Synthetic dates only `2025-11-01..2026-12-26`; `2026-12-27` and the entire `2026-12-28..2027-02-25` holdout are rejected with `HoldoutError`.
- Kalshi combos: `Protected Picks enabled` enforced, `*PROT` mandatory on every YES player prop, dollar-only stakes (`STAKE_DOLLARS = 10.0` synthetic).
- Dabble slips: exactly 16 legs, distinct event/game/player IDs, explicit `independence_flag=True` on every leg.
- Exposure rule: if a safer qualified ceiling rung is at its player exposure cap, **switch to a different player rather than dropping to a tighter rung**.
- Python 3 stdlib only; LF-only; no `__pycache__`; all files under `outputs/lane44/`.

## 2. Manager TTO Quick-Hook Index (synthetic definition)

Higher index = quicker hook before/during the third time through the order (0 slow/trust; 100 quick hook). Components are clipped to `[0,1]` and combined with fixed weights:

`Q = 100 * (0.35 * tto_penalty + 0.20 * workload + 0.20 * manager_hook + 0.15 * bullpen_freshness + 0.10 * lineup_quality)`

Where:

| Component | Synthetic input | Scale |
|---|---|---:|
| `tto_penalty` | `clip((TTO3 OPS − first-two-trips OPS) / 0.200, 0, 1)` | weight 0.35 |
| `workload` | `clip((projected pitches − 75) / 30, 0, 1)` | weight 0.20 |
| `manager_hook` | historical manager quick-hook rate in `[0,1]` | weight 0.20 |
| `bullpen_freshness` | `clip((freshness − 0.30) / 0.60, 0, 1)` | weight 0.15 |
| `lineup_quality` | `clip((top-3 OPS − 0.720) / 0.180, 0, 1)` | weight 0.10 |

Leg support mapping: an **UNDER** pitcher strikeout/outs YES player prop benefits from a quick hook, so `tto_support = Q`; an **OVER** prop is hurt by a quick hook, so `tto_support = 100 − Q`. A hard support floor of `40` vetoes both sides before ladder thresholds.

## 3. Explicit leg-selection rules

### 3.1 Kalshi Protected Picks ladders (synthetic thresholds, $10 dollar stake)

| Rule | 100x | 250x | 500x | 1000x |
|---|---:|---:|---:|---:|
| Target multiplier label (synthetic) | 100 | 250 | 500 | 1000 |
| Minimum `tto_support` | 52.0 | 58.0 | 64.0 | 72.0 |
| Minimum calibrated YES probability `p` | 0.54 | 0.56 | 0.58 | 0.60 |
| Maximum quote shade (book implied / calibrated p) | 1.03 | 1.01 | 1.00 | 0.98 |
| Max selected legs per run | 12 | 14 | 16 | 20 |
| Per-player per-rung dollar cap | $50 | $30 | $20 | $10 |
| Aggregate ladder dollar cap | $600 | $400 | $250 | $150 |

Additional Kalshi structure: every selected leg must be a YES player prop with `*PROT` in ticker (or `prot=True`), Protected Picks enabled, stake strictly positive USD dollars (contracts/shares/percent/zero/bool rejected), and legs must have distinct `player_id`, `game_id`, `event_id`.

### 3.2 Dabble exact-16 rules (synthetic)

- Exactly **16** selected legs; complete slip required (fewer than 16 eligible = `complete=false` with `insufficient_eligible_legs`).
- Minimum `tto_support = 50.0`; minimum `p = 0.52`; maximum quote shade `1.05`; stake `$10` per slip; max player exposure `$10` per slate.
- Every leg must carry `independence_flag=True`, distinct `event_id`, `game_id`, and `player_id`; duplicates vetoed as `duplicate_event` / `duplicate_game` / `duplicate_player`.
- All Kalshi structural leg checks still apply to the synthetic player-prop leg materialization (YES player prop, `*PROT` ticker), while Dabble guard is the exact-16 independence validator.

### 3.3 Vetoes

- `non_core_sport` for anything outside the core six; `sport_not_mlb` for core-six non-MLB legs in this MLB TTO rule family.
- `date_out_of_synthetic_span` outside `2025-11-01..2026-12-26`; `holdout_window_date` inside `2026-12-28..2027-02-25`.
- `injury_flag`; `lineup_unconfirmed`; `support_below_threshold` (hard floor 40 or ladder minimum); `prob_below_threshold`; `quote_shade_above_max`.
- `not_yes_player_prop`; `missing_star_prot`; `independence_flag_false`.
- `duplicate_player`; `duplicate_event`; `duplicate_game`.
- `player_rung_exposure_cap_reached`; `ladder_exposure_cap_reached`; `safer_ceiling_rung_capped_switch_player`; `max_legs_reached`; `dabble_player_exposure_cap_reached`; `insufficient_eligible_legs`.

### 3.4 Exposure caps and safer ceiling-rung switch

- Each Kalshi selection copies a dollar exposure ledger keyed by `(player_id, ladder)` plus ladder aggregate.
- A candidate is skipped if target `(player, ladder)` cap or aggregate ladder cap would be exceeded.
- **Ceiling-rung rule:** if any safer rung qualified by that same leg (`100x` is safer than `250x`, etc.) has already reached that player's cap, the candidate is marked `safer_ceiling_rung_capped_switch_player` and skipped; the engine selects a different player rather than placing the same player on a tighter rung.
- Worked synthetic example: `EX-CAP-A` qualifies for both 100x and 250x, but `MLBP-CAP-A|100x` exposure is already at the $50 cap. Requesting 250x skips A and selects `EX-CAP-B`, with veto count `safer_ceiling_rung_capped_switch_player = 1`. This is exactly the required switch-player behavior.

## 4. Worked synthetic examples (from `rules_results.json`)

### 4.1 TTO index and threshold matrix (`EX-*` synthetic legs)

| Leg | Q index | Prop side | Support | p | Shade | 100x | 250x | 500x | 1000x | Veto reason(s) |
|---|---:|---|---:|---:|---:|:---:|:---:|:---:|:---:|---|
| EX-HIGH | 95.08 | UNDER | 95.08 | 0.66 | 0.97 | yes | yes | yes | yes | none |
| EX-MID | 61.17 | UNDER | 61.17 | 0.58 | 1.02 | yes | no | no | no | 250x `quote_shade_above_max` (1.02>1.01); 500x/1000x support < 64/72 and shade too high |
| EX-LOW | 14.75 | UNDER | 14.75 | 0.56 | 1.00 | no | no | no | no | `support_below_threshold` |
| EX-OVER-RISK | 95.08 | OVER | 4.92 | 0.60 | 0.99 | no | no | no | no | `support_below_threshold` (quick hook hurts OVER) |
| EX-INJURED | 95.08 | UNDER | 95.08 | 0.66 | 0.97 | no | no | no | no | `injury_flag` |
| EX-UNCONFIRMED | 95.08 | UNDER | 95.08 | 0.66 | 0.97 | no | no | no | no | `lineup_unconfirmed` |
| EX-BAD-SHADE | 95.08 | UNDER | 95.08 | 0.66 | 1.10 | no | no | no | no | `quote_shade_above_max` |
| EX-LOW-PROB | 95.08 | UNDER | 95.08 | 0.50 | 0.99 | no | no | no | no | `prob_below_threshold` |

Additional synthetic example: date `2026-12-28` `EX-HOLDOUT` is rejected with veto reason `holdout_window_date` even with high Q/p/shade.

### 4.2 Dabble exact-16 worked example

`DB00..DB15` (18-leg candidate pool) selects **16/16 complete** legs with explicit independence flags, distinct event/game/player IDs, `dabble_guard_valid=true`, and synthetic combo multiplier `1753.214174` (synthetic only). Injecting a duplicate event (`DB-DUP` copying `DB00` event) yields `duplicate_event` veto and still fills 16 from distinct alternatives.

## 5. Synthetic selection stress summary (`rules_results.json`, seed 440353, 1,200 synthetic MLB legs)

All synthetic; dates span `2025-11-01..2026-12-26`, **0 holdout rows**.

| Pool / ladder | Eligible candidates | Selected | Min selected support | Min selected p | Max selected shade | Synthetic combo multiplier | Synthetic joint hit prob | Synthetic exposure | Guards valid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| Kalshi 100x | 250 | 12 | 80.74 | 0.5461 | 1.0279 | 154.98 | 0.006336 | $120 | true |
| Kalshi 250x | 129 | 14 | 76.70 | 0.5722 | 1.0094 | 386.31 | 0.003633 | $140 | true |
| Kalshi 500x | 57 | 16 | 73.97 | 0.5854 | 0.9983 | 987.08 | 0.001717 | $160 | true |
| Kalshi 1000x | 15 | 15 | 72.07 | 0.6008 | 0.9780 | 979.50 | 0.001977 | $150 | true |
| Dabble exact-16 | 384 | 16 | — (>=50 threshold) | >=0.52 | <=1.05 | 1224.30 | 0.000869 | $160 | true |

Observations (synthetic only):

- Threshold tightening reduces eligible universe monotonically: 250 → 129 → 57 → 15 for 100x → 250x → 500x → 1000x.
- Selected legs satisfy all ladder floors/caps and guards; ladder aggregate exposure stays within caps ($120 ≤ $600; $140 ≤ $400; $160 ≤ $250; $150 ≤ $150).
- The 1000x ladder has only 15 eligible legs in the 1,200-leg synthetic pool and selects all 15 up to its 20 max; synthetic combo multiplier is illustrative, not guaranteed to equal the target label. Real deployment needs a larger candidate universe or explicit target-multiplier completion search.
- Dabble exact-16 completes from 384 eligible legs with 16 distinct events/games/players and $160 synthetic exposure, within guards.

## 6. Verified vs. hypothesized

| Claim | Status | Evidence |
|---|---|---|
| Index, thresholds, vetoes, caps, independence and guards behave as specified | **Verified on synthetic/unit tests** | 16 deterministic tests pass |
| Core-six acceptance and non-core rejection | **Verified (unit)** | `test_core_six_accept_and_non_core_reject` |
| Synthetic-date span accepted through 2026-12-26; 2026-12-27 and holdout rejected | **Verified (unit)** | `test_synthetic_date_window_and_holdout_rejection`; 0 holdout rows in generated results |
| TTO quick-hook index is bounded, monotone in four example regimes, and support maps UNDER=Q / OVER=100-Q | **Verified synthetic formula** | `test_quick_hook_index_bounds_components_and_alignment` |
| Ladder thresholds become stricter from 100x to 1000x; caps tighten | **Verified (unit)** | `test_ladder_thresholds_and_caps_are_monotonic` |
| Kalshi Protected Picks, `*PROT` YES player props, dollar-only stakes enforced | **Verified (unit + synthetic selection)** | Guard tests; all selected Kalshi combos `guards_valid=true` |
| Dabble exact-16, distinct events/games/players, independence flags enforced | **Verified (unit + worked example)** | Guard/selection tests; duplicate veto and insufficient pool tested |
| Injury/lineup/shade/prob/support/date/sport vetoes work | **Verified (unit + worked matrix)** | Veto tests and `worked_examples.threshold_matrix` |
| Safer ceiling rung at cap switches to different player instead of tightening | **Verified synthetic rule** | `test_safer_ceiling_rung_cap_blocks_tightening_and_switches_player`; worked `cap switch selected EX-CAP-B` |
| Real manager TTO dynamics, real OPS/pitch/hook estimates, real book quote shades | **Hypothesized only** | All inputs are illustrative synthetic values; no real data or databases accessed |
| Proposed thresholds/caps/weights have real predictive value or positive EV | **Hypothesized only** | No out-of-sample evidence; preregistered real-data scoring required |
| outputs/lane31 prototype comparison | **Not available** | `outputs/lane31/` absent in this worktree; no prototype read or disputed |

## 7. Preregistered out-of-sample scoring plan (future authorized lane)

1. **Freeze rules:** lock this commit/hash, the quick-hook component weights/scales, support floor, ladder thresholds/caps/max-legs, Dabble exact-16 rules, and decision code before real-data access. No post-hoc threshold tuning on holdout.
2. **Data boundaries:** real training/dev rows must be dated strictly before `2026-12-28`; never use `2026-12-28..2027-02-25` for fitting, calibration, feature lookback, or selection. Reserve that window for a separate locked scorer after preregistration; any prospective scoring after `2027-02-25` must be frozen before the first scored game. No database/secrets/network from this lane.
3. **Pregame feature construction:** compute each starter's TTO3 penalty, projected pitch count, manager hook rate, bullpen freshness, top-3 lineup OPS, and leg calibrated probability strictly from information available before game start and prior starts only; no same-game future TTO outcomes. Fit calibration on training seasons only; verify reliability on chronological validation blocks.
4. **Primary endpoints:** out-of-sample calibration of calibrated YES player-prop probabilities (Brier, log-loss, ECE; Brier improvement vs a predeclared baseline), survival/hit rate of selected Kalshi ladder legs and exact-16 Dabble slips versus predeclared thresholds, and realized vs model synthetic-EV/breakeven on $10 dollar stakes. Pair/cluster bootstrap by game/player; BH FDR q=0.10 across the four ladders + Dabble and predeclared side strata (UNDER/OVER, quick-hook high/low). Report right-tail 90th/95th calibration explicitly.
5. **Policy scoring:** compare frozen rule output (select/veto/switch-player due to cap) against counterfactual rules (no TTO filter, no cap switch, relaxed thresholds) on held-out chronological blocks; report selected-leg hit rate, combo joint hit calibration, worst-drawdown exposure usage, cap-violation count (must be 0), and guard-violation count (must be 0). Include every killed ladder/rule, not only winners.
6. **Promotion/kill gates:** promote a rule only if it beats baseline on Brier/log-loss with bootstrap CI lower bound >0, BH q ≤ 0.10, survives calibration/tail checks, selection thresholds are met on ≥2 independent time blocks, and every slip passes both guard validators. Otherwise kill/revert. Guard failure blocks slip construction; if a safer ceiling rung is at cap, always switch player rather than tighten same player.
7. **Hard boundaries:** retain core-six validation, reject non-core sports and holdout dates, enforce Kalshi Protected Picks enabled, `*PROT` on every YES player prop, dollar-only stakes, Dabble exact-16 independence flags, and never claim real edge from synthetic metrics.

## 8. Files and reproduction

- `outputs/lane44/mlb_tto_quick_hook.py` — pure-stdlib TTO index, synthetic leg/book generator, guards, veto/cap/independence rule engine, worked examples and `rules_results.json` writer.
- `outputs/lane44/test_mlb_tto_quick_hook.py` — 16 deterministic unit tests.
- `outputs/lane44/rules_results.json` — explicit rules, thresholds, synthetic selection summary, worked synthetic examples; all metrics synthetic.
- `outputs/lane44/REPORT.md` — this report.

Reproduce:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s outputs/lane44 -p 'test_*.py' -v
PYTHONDONTWRITEBYTECODE=1 python3 outputs/lane44/mlb_tto_quick_hook.py
```
