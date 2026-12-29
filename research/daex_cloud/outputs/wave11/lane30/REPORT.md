# Lane 30 — NFL Skill Usage Leg-Selection Rules Engine (CLA-318..320)

Standalone research deliverable. **Synthetic / illustrative data only.** No databases, no
network calls, no secrets, no bets placed, no git push, no PR. Core 6 sports only
(`NBA`, `NFL`, `NHL`, `NCAAB`, `NCAAF`, `MLB`); this rules engine evaluates **NFL only**.

## 1. Purpose and scope

This lane translates the three queued NFL skill-player usage topics into an explicit,
executable leg-selection, veto, exposure-cap and independence rules engine:

| Module | Topic | Markets routed here |
|---|---|---|
| **CLA-318** | First-read target share (WR/TE alpha role) | WR/TE `receiving_yards`, `alt_receiving_yards`, `receptions`, `alt_receptions` (with CLA-320 receiving context modifiers) |
| **CLA-319** | Red-zone snap share | RB/WR/TE `anytime_td`, `alt_anytime_td`, `first_td`, `2plus_td` |
| **CLA-320** | 8+ defender box rate | RB `rushing_yards`, `alt_rushing_yards`, `explosive_runs`, `20plus_rush`, `longest_rush` |

Platform rules represented:

- **Kalshi protected combos** (`100x`, `250x`, `500x`, `1000x` ladders): Protected Picks
  enabled, `*PROT` suffix mandatory on YES player props, USD dollar-only stakes, and
  **player substitution on per-player exposure-cap breach at the exact same ladder rung**
  (never moved to a tighter rung; if no same-rung substitute exists, veto).
- **Dabble 16-leg slips**: ALWAYS exactly 16 legs, max-per-game limit, same-team stack
  limit, QB/WR/RB/TE correlated-stack limits, USD dollar-only stakes.
- **Selection priority:** true leg hit probability and calibration (the calibrated model
  probability input plus deterministic usage/context adjustments) over quote EV. Quote EV
  is not an input to accept/veto and `market_prob` is recorded but never used for selection.

Routing notes / assumptions:

- Only skill positions `RB`, `WR`, `TE` are scored by CLA-318..320. `QB` is not scored by
  these usage modules; QB passing props (`passing_yards`, `alt_passing_yards`,
  `passing_tds`, `alt_passing_tds`) are accepted only as calibrated-probability
  pass-through legs for stack accounting (starter status required, rung probability floor
  required). This lets Dabble slips express correlated `QB + WR/TE/RB` stacks.
- RB receptions, QB rushing props, kickers, defenses and any unknown market are rejected
  (`VETO_UNSUPPORTED_MARKET` / `VETO_UNSUPPORTED_POSITION`).
- NO-side player props are out of scope for this YES-oriented usage engine
  (`VETO_SIDE_NOT_SUPPORTED`); `*PROT` is enforced on Kalshi YES props.
- Pre-holdout cutoff: rows must be **strictly before 2026-12-28**. Dates in
  `2026-12-28..2027-02-25` are rejected (`VETO_HOLDOUT_WINDOW`); dates after
  `2027-02-25` are rejected (`VETO_AFTER_HOLDOUT`).

## 2. Global / platform gates

| Gate | Rule | Reject code |
|---|---|---|
| Sport scope | Must be one of Core 6; NFL-only engine | `VETO_NON_CORE_SPORT` (outside Core 6), `VETO_NOT_NFL` (other Core 6) |
| Date | `game_date < 2026-12-28`; holdout `2026-12-28..2027-02-25` rejected | `VETO_HOLDOUT_WINDOW`, `VETO_AFTER_HOLDOUT`, `VETO_INVALID_DATE` |
| Platform | `kalshi` or `dabble` | `VETO_INVALID_PLATFORM` |
| Stake | `{"amount": >0 finite, "currency": "USD"}` only; units/shares/contracts rejected | `VETO_NOT_DOLLAR_STAKE`, `VETO_INVALID_STAKE_AMOUNT` |
| Kalshi Protected Picks | `protected_picks_enabled == true` | `VETO_PROTECTED_PICKS_DISABLED` |
| Kalshi YES player prop suffix | `product_code` must end with `*PROT` | `VETO_MISSING_PROT_SUFFIX` |
| Kalshi ladder tier | one of `100x`, `250x`, `500x`, `1000x` | `VETO_INVALID_LADDER_TIER` |
| Side | YES only in this engine | `VETO_SIDE_NOT_SUPPORTED` |
| Model probability | finite numeric in `[0, 1]` | `VETO_INVALID_MODEL_PROB` |

## 3. Kalshi ladder tiering

Higher multiplier = tighter rung: higher probability floor, higher usage-share floor bump
(applied to CLA-318 target-share/first-read floors and CLA-319 RZ snap-share floor), and
lower tolerated target-volume volatility.

| Rung | Rank | Min adjusted calibrated probability | Share floor bump | Max target CV |
|---|---|---|---|---|
| `100x` | 1 | 0.45 | +0.00 | 0.45 |
| `250x` | 2 | 0.50 | +0.01 | 0.42 |
| `500x` | 3 | 0.56 | +0.02 | 0.38 |
| `1000x` | 4 | 0.62 | +0.03 | 0.35 |

## 4. Dabble constants

| Constant | Value |
|---|---|
| Exact legs per slip | **16** (`VETO_DABBLE_NOT_16` otherwise) |
| Max legs per game | 3 (`VETO_DABBLE_MAX_PER_GAME`) |
| Max legs per team | 2 (`VETO_DABBLE_TEAM_STACK`) |
| Max QBs per team | 1 |
| Max correlated QB stacks (team with QB + teammate) | 2 (`VETO_DABBLE_QB_STACK`) |
| Max pairwise correlation allowed | 0.35 (blocks strictly above) |
| Min adjusted probability | 0.40 |
| Anchor eligibility min adjusted probability | 0.55 |
| Anchor WR/TE share floors | base floor + 0.02 target share, base floor + 0.01 first-read share |
| Anchor max target CV | 0.35 (base Dabble max CV 0.40) |
| Duplicate player | `VETO_DABBLE_DUPLICATE_PLAYER` |
| Leg-level ineligibility | `VETO_INELIGIBLE_LEG` |
| Wrong-platform leg | `VETO_WRONG_PLATFORM` |

## 5. Rule tables and exact thresholds

### 5.1 CLA-318 — First-read target share (WR/TE receiving)

**Bayesian shrinkage helper (Beta-Binomial posterior mean):**

```
shrunk_rate = (successes + prior_strength * prior_mean) / (trials + prior_strength)
```

| Item | WR | TE |
|---|---|---|
| Target-share prior mean | 0.16 | 0.11 |
| First-read prior mean | 0.09 | 0.07 |
| Target-share prior strength (team dropbacks) | 25 | 25 |
| First-read prior strength (team dropbacks) | 25 | 25 |
| Base target-share floor (`targets/team_dropbacks`) | 0.22 | 0.18 |
| Base first-read floor (`first_read_targets/team_dropbacks`) | 0.12 | 0.10 |
| Branching threshold for small-sample trap | team dropbacks < 80 | team dropbacks < 80 |
| Min games (`len(targets_by_game)`) | 4 | 4 |
| Min team dropbacks | 30 | 30 |
| Min targets | 10 | 10 |
| Decoy / route-only | `decoy_flag == true` OR (`routes_run >= 20` AND `targets <= 2`) | same |
| Target-volume stability CV (`pstdev(targets_by_game)/mean`) | Kalshi tier cap or Dabble 0.40 (anchor 0.35) | same |

**Shrinkage trap check:** if the shrunk rate is below the effective floor while the raw
rate is at/above the floor, and team dropbacks `< 80`, emit `VETO_SHRINKAGE_TRAP` (for
target share or first-read share). With `>= 80` dropbacks the same below-floor result is
a plain `VETO_BELOW_TARGET_SHARE_FLOOR` / `VETO_BELOW_FIRST_READ_FLOOR` (adequate sample,
no trap label). If both raw and shrunk are below floor, a plain floor veto is emitted.

**Tier bumps:** effective target-share floor = base + rung `share_bump`; effective
first-read floor = base + rung `share_bump`; effective max CV = Kalshi tier
`max_target_cv`. Dabble uses base floors, 0.40 max CV and 0.40 min probability.

**Dabble anchor eligibility:** requires no veto reasons, shrunk target share >= base +
0.02, shrunk first-read >= base + 0.01, target CV <= 0.35, adjusted probability >= 0.55.

### 5.2 CLA-319 — Red-zone snap share (RB/WR/TE TD & alt-scoring)

**RZ snap-share shrinkage:** `shrunk_rate` over `(red_zone_snaps, team_red_zone_snaps)`.

| Item | RB | WR | TE |
|---|---|---|---|
| RZ prior mean | 0.45 | 0.20 | 0.28 |
| RZ prior strength | 12 | 12 | 12 |
| Base RZ snap-share floor | 0.50 | 0.45 | 0.50 |
| Effective RZ floor | base + rung `share_bump` | same | same |
| Goal-line share floor (RB only) | 0.45 of team goal-line carries | n/a | n/a |
| Goal-line vulture veto (RB only) | teammate max share >= 0.50 AND player share < 0.40 | n/a | n/a |
| Goal-line split veto (RB only) | player share < 0.45 (when not vulture) | n/a | n/a |

**QB rush-TD cannibalization discount (RB TD markets):**

- `qb_goal_line_share = qb_goal_line_carries / team_goal_line_carries`.
- If `qb_goal_line_share >= 0.20`: `discount = min(0.40, 1.25 * qb_goal_line_share)`;
  otherwise `discount = 0`.
- `adjusted_prob = model_prob * opp_rz_multiplier * (1 - discount)`.

**Opponent RZ defense adjustment (all TD markets):**

```
opp_rz_multiplier = clamp(1 + 0.80 * (opp_red_zone_td_rate - 0.55), 0.80, 1.20)
```

League-average opponent RZ TD rate default = 0.55. Final adjusted probability must meet
the platform/rung probability floor (`VETO_BELOW_PROB_FLOOR`).

### 5.3 CLA-320 — 8+ defender box rate

| Item | Rule |
|---|---|
| Stacked-box threshold | `opp_8plus_box_rate >= 0.35` (after game-script box factor) |
| RB rushing/explosive veto | effective box rate >= 0.35 -> `VETO_STACKED_BOX_RB` |
| Play-action WR/TE boost | if `opp_8plus_box_rate >= 0.35` AND `team_play_action_rate >= 0.25`: `adjusted_prob *= 1.05` |
| Game-script box factor (RB effective box rate) | team spread >= +7: `* 1.10`; team spread <= -7: `* 0.90`; else `* 1.00` |
| Game-script probability multiplier (RB rush) | spread >= +7: `* 0.90`; spread <= -7: `* 1.03`; else `* 1.00` |
| Negative game-script veto (RB rush) | team spread >= +10.0 -> `VETO_NEGATIVE_GAME_SCRIPT_RB` |
| Game-script probability multiplier (WR/TE rec) | spread >= +10: `* 1.06`; spread >= +7: `* 1.04`; spread <= -7: `* 0.97`; else `* 1.00` |
| OL gate, RB rush | `ol_status == "limited"` -> `VETO_OL_LIMITED`; `"out"` -> `VETO_OL_OUT` |
| OL gate, WR/TE rec | `"out"` -> `VETO_OL_OUT`; `"limited"` allowed with `* 0.97` |
| QB gate (all 320 markets) | `qb_status != "starter"` -> `VETO_QB_NOT_STARTER` |

RB rushing adjusted probability = `clamp(model_prob * game_script_prob_multiplier, 0, 1)`.
WR/TE receiving adjusted probability = `model_prob * rec_script_mult * play_action_mult *
ol_limited_mult` (clamped to `[0, 1]`).

### 5.4 Independence / correlation guard

Synthetic structural pairwise correlation estimates (not fitted):

| Situation | Correlation |
|---|---|
| Same player | 1.0 (duplicate blocked) |
| Same team QB + WR | 0.35 |
| Same team QB + TE | 0.30 |
| Same team QB + RB | 0.15 |
| Same team WR + TE | 0.20 |
| Same team WR + WR | 0.15 |
| Same team TE + TE | 0.05 |
| Same team WR/TE + RB | 0.10 |
| Same team RB + RB | -0.10 |
| Same game, opposing teams | -0.05 |
| Different games | 0.00 |

- **Kalshi:** max 1 leg per game (`VETO_KALSHI_SAME_GAME_CORRELATION`), duplicate player
  blocked (`VETO_DUPLICATE_PLAYER`), and pairwise `|rho| <= 0.10`
  (`VETO_CORRELATION_GUARD`). Cross-game combinations therefore pass at rho 0.
- **Dabble:** max 3 per game, max 2 per team, max 1 QB per team, max 2 QB stacks, no
  duplicate player, and pairwise `rho <= 0.35` (QB + WR teammate exactly 0.35 allowed).

### 5.5 Exposure cap and substitution router

| Item | Rule |
|---|---|
| Per-player exposure cap | USD 100.00 default (`EXPOSURE_CAP_USD_PER_PLAYER`) |
| Primary fits cap | Accept primary, add stake to player exposure |
| Primary breaches cap | Search substitutes at **exact same ladder tier**, same market, same position, same USD stake, YES side, different player, passing all leg rules, fitting candidate's own cap, and passing independence with existing legs |
| Substitute selection | Highest adjusted calibrated probability; tie-break `player_id`, then `leg_id` |
| Rung change | Never; `ladder_tier` == `ladder_tier_after`, `rung_changed == false` |
| No same-tier substitute | `VETO_EXPOSURE_CAP_NO_SUBSTITUTE`; book unchanged (candidates on tighter or looser rungs are ignored) |
| Rule veto on primary | No substitution attempted; primary veto returned |

## 6. Shadow-output JSON schema

`SHADOW_OUTPUT_SCHEMA` in `skill_leg_rules.py` (`lane30.shadow.v1`). Each shadow payload
is deterministic and JSON-serializable with `allow_nan=False`:

```
{
  "schema_version": "lane30.shadow.v1",
  "mode": "shadow",
  "run_id": "...",
  "generated_at": "...",
  "engine": {
    "name": "nfl-skill-usage-leg-rules",
    "ruleset_version": "lane30-nfl-skill-usage-v1",
    "core_sports": ["NBA","NFL","NHL","NCAAB","NCAAF","MLB"],
    "holdout_start": "2026-12-28",
    "holdout_end": "2027-02-25"
  },
  "decisions": [
    {
      "leg_id", "player_id", "game_id", "game_date", "platform", "ladder_tier",
      "position", "market", "side", "stake_usd",
      "primary_module", "modules_applied",
      "decision": "ACCEPT | VETO | SUBSTITUTE",
      "reason_codes": [...],
      "selected_leg_id", "selected_player_id", "rung_changed",
      "substitute_for", "replacement",
      "model_prob", "adjusted_prob", "min_prob_floor",
      "raw_features": {...}, "adjustments": {...},
      "dabble_anchor_eligible": false
    }
  ],
  "summary": {"total": 0, "accepted": 0, "vetoed": 0, "substituted": 0,
              "veto_reason_counts": {}},
  "metadata": {}
}
```

`validate_shadow_output(payload)` returns a list of schema-conformance errors (empty when
valid) and was exercised in unit tests, including tampered payloads.

## 7. Worked examples summary (`worked_examples.json`)

Synthetic examples are generated deterministically by `build_worked_examples()` and
verified byte-for-byte against the checked-in JSON by unit tests.

Quantitative summary:

- **30** Kalshi module examples: **10 ACCEPT / 20 VETO**; tier distribution: 100x=14,
  250x=6, 500x=4, 1000x=6. Every rung has both an ACCEPT and a VETO example.
- **11** global/platform gate examples: **2 ACCEPT / 9 VETO** (holdout dates, non-core-6,
  non-NFL Core 6, missing `*PROT`, Protected Picks disabled, units stake, invalid tier,
  QB pass-through accept, unsupported RB receptions).
- **3** exposure-router examples: under-cap ACCEPT; same-tier SUBSTITUTE (500x -> 500x);
  no same-tier substitute VETO (only 1000x/250x available).
- **Dabble examples:** valid 16-leg slip (16 ACCEPT legs, 7 games, max 3 per game,
  14 teams, max 2 per team, 2 QB stacks, positions QB=2/RB=4/TE=2/WR=8, 10 anchor-eligible
  legs, adjusted probabilities 0.5568..0.72); invalid 15-leg slip (NOT_16); 3-QB-stack
  slip; 3-same-team-leg slip; 4-legs-in-one-game slip; anchor-eligibility checks
  (WR_ANCHOR_A anchor true, WR_BOUNDARY_B base-pass but anchor false, WR_BELOW_FLOOR veto).

Key concrete worked-example numbers:

| Example | Key inputs | Outcome |
|---|---|---|
| CLA-318 WR alpha (78 targets / 300 dropbacks, first-read 48) | shrunk target 0.252308; shrunk first-read 0.154615; CV 0.09245; prob 0.70 | ACCEPT 100x and 1000x |
| CLA-318 WR boundary (45 / 180, first-read 28) | shrunk target 0.239024; shrunk first-read 0.147561; CV 0.073703; prob 0.64 | ACCEPT 100x, 250x; VETO 500x, 1000x |
| CLA-318 small-sample trap (12 / 50) | raw 0.24; shrunk 0.213333; 50 < 80 dropbacks | VETO_SHRINKAGE_TRAP at 100x |
| CLA-318 volatile (targets `[10,45,8,42]`) | total 105; CV 0.659 | VETO_TARGET_VOLATILITY |
| CLA-319 RB TD (24/40 RZ snaps; 14/20 goal-line; opp RZ TD 0.50) | RZ shrunk 0.565385; 0.58 * 0.96 = 0.5568 | ACCEPT 100x, 250x alt TD; VETO 500x (0.5568 < 0.56), 1000x |
| CLA-319 opponent boost (opp RZ TD 0.70) | 0.55 * 1.12 = 0.616 | ACCEPT 500x; VETO 1000x (0.616 < 0.62) |
| CLA-319 goal-line vulture (5/20 vs teammate 12/20) | player 0.25 < 0.40, teammate 0.60 >= 0.50 | VETO_GOAL_LINE_VULTURE |
| CLA-319 QB cannibal (QB 7/20 = 0.35) | discount min(0.40, 0.4375) = 0.40; 0.70 * 0.60 = 0.42 | VETO_BELOW_PROB_FLOOR at 100x |
| CLA-320 stacked box RB (opp box 0.36, spread -1) | effective box 0.36 >= 0.35; prob 0.70 | VETO_STACKED_BOX_RB |
| CLA-320 play-action WR (opp box 0.36, PA 0.30, spread -1) | 0.60 * 1.05 = 0.63 | ACCEPT 1000x (control 0.60 veto) |
| CLA-320 underdog RB (+8, box 0.34) | effective box 0.34 * 1.10 = 0.374 | VETO_STACKED_BOX_RB |
| CLA-320 favorite RB (-7, box 0.34) | effective box 0.34 * 0.90 = 0.306; 0.54 * 1.03 = 0.5562 | ACCEPT 250x |
| CLA-320 big underdog RB (+10, box 0.22) | 0.70 * 0.90 = 0.63 >= floor | VETO_NEGATIVE_GAME_SCRIPT_RB |
| Exposure cap (player at $80/$100, $25 stake) | 500x primary; substitutes at 500x 0.72 / 500x 0.66 / 1000x 0.80 | SUBSTITUTE to same-500x 0.72 player; rung unchanged |
| Exposure cap no same-rung sub | only 1000x and 250x candidates | VETO_EXPOSURE_CAP_NO_SUBSTITUTE; book unchanged |

## 8. Verified vs hypothesized

**Verified (deterministic, unit-tested behavior):**

- Scope gates: Core 6 only, NFL-only engine, exact holdout cutoffs (`2026-12-27` accepted;
  `2026-12-28`..`2027-02-25` rejected; after holdout rejected; invalid dates rejected).
- Kalshi product gates: `*PROT` mandatory on YES player props, Protected Picks required,
  USD-only stakes, valid ladder tier, NO-side rejection.
- CLA-318 shrinkage formula, tier floors (100x/250x/500x/1000x), small-sample trap,
  decoy/route-only veto, target-CV veto, TE role floors, sample minimums, Dabble anchor
  eligibility differences.
- CLA-319 RZ shrinkage floors with tier bumps, goal-line vulture and split vetoes, RB
  goal-line boundary, QB rush-TD cannibalization discount, opponent RZ multiplier, TD
  ladder boundaries and alt-scoring routing.
- CLA-320 stacked-box RB veto, play-action WR boost flip, game-script box factor and
  probability multipliers, big-underdog veto, OL/QB availability gates.
- Dabble exact-16 enforcement, max-per-game, team stack, QB stack, duplicate-player and
  ineligible-leg rules; valid 16-leg slip counts.
- Kalshi exposure-cap accept, same-tier player substitute selection, never-change-rung
  veto, and no substitution for rule vetoes.
- Shadow-output JSON schema build/validation and JSON serializability.

**Hypothesized / illustrative (NOT empirically validated here):**

- All numeric thresholds (role floors, priors, prior strengths, CV caps, RZ floors,
  goal-line/vulture cutoffs, QB discount slope/cap, opponent RZ adjustment, 0.35 box-rate
  threshold, 1.05 play-action boost, game-script multipliers, tier probability floors,
  USD 100 exposure cap, correlation matrix and Dabble limits) are synthetic rule
  parameters chosen for a transparent executable spec. They are not fitted to historical
  NFL data and should be treated as preregistered hypotheses to test out of sample.
- The pairwise correlation values are assumed structural estimates; no historical
  covariance estimation was possible in this bundle.
- The calibrated `model_prob` input is assumed calibrated; the engine checks probability
  floors but does not itself fit a base model.

## 9. Preregistered chronological walk-forward validation plan

**Design (strictly out of sample, chronological, no leakage):**

1. **Data freeze:** only NFL skill-usage rows dated strictly before `2026-12-28`.
   Holdout window `2026-12-28..2027-02-25` is locked and evaluated at most once at the
   very end, never used for threshold selection or calibration fitting.
2. **Walk-forward folds:** sort rows by `game_date`. Use an expanding training window:
   for each validation week/block `t` (e.g., one NFL slate), fit/calibrate only on all
   rows strictly earlier than `t`; evaluate on rows in `t`; roll forward. No row from
   `t` or later may inform thresholds, priors, feature selection, or calibration.
3. **Frozen rules:** the exact thresholds in sections 2-5 are frozen before any OOS
   scoring. Any threshold revision creates a new ruleset version and is scored on the
   subsequent untouched chronological segment only.
4. **Shadow mode first:** run the engine on all eligible legs in shadow mode; log a
   `lane30.shadow.v1` payload per slate (including vetoed legs). Compare accepted vs
   vetoed legs so selection itself is auditable.
5. **Scoring:** for every accepted leg compare adjusted probability against the settled
   binary market outcome (YES hit = 1). Report, with sample sizes `n`:
   - **Leg hit rate** (overall, and by module CLA-318/319/320, position, market, platform,
     ladder tier, reason/accept status). Include Wilson 95% intervals.
   - **Calibration curve** (mean predicted probability vs observed hit rate by decile).
   - **Brier score** (`brier_score` helper) and **ECE** (`expected_calibration_error`,
     10 equal-width bins). Baselines: raw `model_prob`, and (as a diagnostic only, not a
     selection signal) market-implied probability if available.
   - **Discrimination/separation:** hit rate and Brier of ACCEPT vs VETO legs; per-veto-
     reason hit rates (e.g., shrinkage-trap legs vs accepted legs; stacked-box RB legs vs
     play-action boosted WR legs).
   - **Slip/combo diagnostics:** for Dabble, distribution of 16-leg slip hit rates vs
     product of leg probabilities (independence gap); for Kalshi, leg survival by rung
     and exposure-cap substitution outcomes.
   - **Sample sizes:** count of raw rows, scoped rows, accepted/vetoed/substituted legs,
     each by module/tier/reason, plus number of slates and weeks.
6. **Preregistered decision endpoints (synthetic/hypothesis-testing):**
   - Accepted-leg ECE <= 0.05 and Brier no worse than baseline in each fold with adequate
     sample (target minimum 200 accepted legs per evaluation block; otherwise report
     exploratory only).
   - Accepted-leg hit rate above the applicable rung probability floor.
   - Vetoed legs (at least for shrinkage-trap, decoy, goal-line vulture, stacked-box RB)
     show lower hit rate than accepted legs.
   - Dabble valid 16-leg slip hit rate consistent with correlation-adjusted expectation.
   - No post-hoc threshold changes reported as OOS results; all fold boundaries,
     sample counts, and exclusions must be fixed in advance.

## 10. Deliverables

- `outputs/lane30/skill_leg_rules.py` — stdlib Python rule engine, shrinkage helper,
  probability adjustments, correlation/independence guard, exposure router, shadow schema,
  worked-example generator.
- `outputs/lane30/test_skill_leg_rules.py` — deterministic unit tests.
- `outputs/lane30/worked_examples.json` — synthetic pass/veto/substitute examples across
  all four Kalshi ladder rungs and a valid 16-leg Dabble slip plus invalid slips.
- `outputs/lane30/REPORT.md` — this report.

Verification command:

```
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s outputs/lane30 -p 'test_*.py' -v
```
