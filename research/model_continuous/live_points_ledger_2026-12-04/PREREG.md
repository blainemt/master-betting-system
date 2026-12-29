# PREREG: forward calibration ledger for live graded Kalshi NBA points legs (IDEA-238)

Written Friday, December 4, 2026, 1:15 AM America/Los_Angeles, BEFORE any outcome-based scoring of the official sample. Paper only. Read-only on live code, live daemons, and live DBs. No promotion, no live-code change, no historical re-test of Scout-183 / Exp 182 Part B.

Trigger: Ideas Bot IDEA-238 (low). Context already scored elsewhere and not re-opened here:

- Floor-path rescore (`research/model_continuous/floor_path_rescore_2026-12-04/REPORT.md`): the live floor replica's pooled p≥.80 gap on the Exp 182 alt holdout is about 0 (cancelling errors). At p≥.90 the same replica is still overconfident by +2.14pp.
- Scout #183 (`research/scout/FINDINGS.md` #183; `research/web_scout/scout183*`): on historical `quotes_nba.pkl` / `kalshi_alt`, the points bias is in role players (main line <15, about −3pp), about 0 at main ≥15. That historical holdout is closed for these arms. It is not re-tested historically in this ledger.
- Own Dec 1–3 graded NBA points legs went the other way (hit .892 vs cal_cap .861, n=65, 13 games, TOO SHORT). Those legs are frozen out of the official sample (see inclusion).

This is a single forward look on live tickets, unsealed only when the official sample first reaches n≥500 unique eligible legs.

## 1. Where the live graded legs land (field availability)

Ticket and leg fields come from a join, not from one file:

| Source | What it holds | Relevant fields |
|---|---|---|
| `data/real_kalshi_combos.jsonl` placement rows (`legs` present; 67 such rows as of this writing) | The bought legs at place/build time | `ticker`, `side`, `line` (alt strike, e.g. `"10+"`), `game` / `ev`, `tip`, `market`, `model_p` (live floor-path p), `cal_p`, `cal_use`, `p_adj` (often missing), `live_ask`, `ask`, `side_ask`, `ask_at_place`, `fee` |
| `data/real_kalshi_combos.jsonl` later grade rows (`graded_complete` present; 54 tickets, all joinable to a placement row by `ticker`) | Ticket-level grade flag and settlement fetch time | `graded_complete`, `graded_at`, `leg_results_fetched_at`, `n_legs`, `n_unfinalized`, `missed_legs_final` (do not use as a leg outcome table) |
| `research/strategy_lab/exp180_leg_results.json` (Results & Grading settlement fetch) | Per-contract settlement only | `status`, `result` (`yes`/`no`), `close_time`. No model p, no ask, no main line, no distance. **Do not open this file until the official look.** |
| `data/leg_prob_sidecar.jsonl` | Quote-time logger | `model_p`, `cal_p`, `ask`, `bid`. Currently not a complete NBA points ticket ledger (heavily NCAAB game lines) and has no settlements. Not the primary source. |

`data/real_kalshi_combos.jsonl` is ticket-level: one row does not carry both `legs` and `graded_complete`. Join placement and grade rows by ticket `ticker` / `market_ticker`. Dedup legs by `(leg_ticker, side)` (the same contract is often reused across tickets; Dec 1–3 had 137 raw KXNBAPTS placements, 99 unique pairs).

### Fields that exist

- **Live p:** `model_p` is present on all Dec 1–3 unique NBA points legs. This is the live floor-path probability at place/build time (the quantity the floor-path rescore studied).
- **Calibrated p:** `cal_p` and `cal_use` are present on all of those legs. `cal_use` is what ticket construction used (the n=65 Dec 1–3 cut was `cal_use≥.80`). `p_adj` is only on a subset (~35/99).
- **Ask:** use `side_ask` first (ask of the bought side). Fall back as in `research/strategy_lab/exp157_floor_tier_score_v2.py` `ask_of`: for NO, `1 - bid_at_place` then `ask` / `live_ask`; for YES, `ask_at_place` / `live_ask` / `ask`. Do **not** blindly use `ask_at_place` on NO legs — that field is often the YES ask (e.g. 0.14 when `side_ask` is 0.87).
- **cal_cap:** `min(cal_use, ask)` with `ask` as above (same convention as the Dec 1–3 IDEA-235 descriptive).
- **Alt line:** `line` (e.g. `"10+"`) or the integer suffix of the Kalshi ticker. This is the bought rung, not the main.

### Fields that do not exist (main line and distance)

**`main_line` and distance below the main are not logged** on placement legs, grade rows, or `exp180_leg_results.json`. `line` / ticker suffix is the alt strike only. `rungs_considered` (present on ~half of points legs) lists the chosen rung, not the book's main. `floor_rule` is a policy tag, not a line. `data/engine/quotes_nba.pkl` (Scout-183's source) ends 2026-04-12 and cannot be joined to Dec 2026 tickets. Live DBs (`snapshots.db`, `master.db`, `game_lines.db`) were not queried (standing order: do not touch live DBs).

Until main line is logged, the main-line and distance arms cannot be assigned. The official look still runs the p-band confirmatory test. Main/distance arms stay in `missing_main` / `distance_unknown` unless a later, pre-declared logging addition backfills them **without peeking at outcomes**. A post-hoc join attempted after seeing hit rates is not allowed.

### Proposed smallest logging addition (NOT implemented)

Do not change live code in this round. The smallest useful addition, when a builder owner picks it up:

1. At the point the book-floor blend is already computed (`engine.book_floor.QuoteIndex` returns `book_nb_anchor` with `line` = the sportsbook main, typically a half-line, and `p_over_nv`), write two keys onto each prop leg dict:
   - `main_line`: `book_nb_anchor['line']` (float), or `null` if no anchor.
   - `dist_below_main`: `main_line - alt_k`, where `alt_k` is the integer contract strike already stored as `line` / `k`.
2. Persist those two keys through the same path that already writes `model_p` / `cal_use` / `line` into the combo `legs` array in `data/real_kalshi_combos.jsonl` (today: the live_snipe builder's leg `U.append` / ticket record, then `research/bankroll_scaling/ticket_meta.jsonl` and the combo jsonl). No new store, no daemon, no DB.

If there is no book main, log `main_line=null` rather than inventing one. That is enough for this ledger's arms.

## 2. Official sample and inclusion

- **Sport/market:** Kalshi NBA points only (`ticker` series `KXNBAPTS`).
- **Unit:** unique `(leg_ticker, side)`. A contract reused on several tickets counts once. If ask or `cal_use` disagrees across tickets, average the logged values (same as item 4 of the floor-path rescore).
- **Inclusion (hard):** a leg enters the official sample only if the parent ticket's **first** `graded_complete=True` timestamp (`leg_results_fetched_at` if present, else `graded_at`) is **after** the later of (a) the author date of the git commit that lands this PREREG and (b) the `cutoff_pt` written by `count_arms.py` in `count_snapshot.json`. Legs whose `(leg_ticker, side)` appears in `precommit_inventory_keys.json` are **permanently excluded**, even if later re-fetched or corrected. This freezes out the Dec 1–3 sample (and any earlier graded points legs).
- **Settlement (opened only at the official look):** `exp180_leg_results.json` (or its then-current Results & Grading successor with the same ticker key) must have `status=="finalized"` and `result` in `{yes, no}`. Voided / unfinalized / other results are dropped and counted. `y = 1` iff `result == bought side`.
- **Eligible universe for n≥500 and for arms:** `model_p >= 0.80` (live p). Legs with missing `model_p` or missing ask are dropped and counted. The `cal_use >= 0.80` cut is a pre-declared robustness subset, not a second look and not a second n trigger.
- **No look-ahead:** only fields logged at place/build time, plus the post-game settlement result at unseal. No refits, no use of later quotes, no peeking at running hit rates. `count_arms.py` may be run to report n per arm without outcomes; it must refuse to load settlement results.

## 3. Arms

All arms are subsets of the eligible official universe (`model_p≥.80`, unique, included). Cross-classifications are reported; the confirmatory family is smaller (section 5).

**P arms (assignable now), on live `model_p`:**

- `p_80_90`: `0.80 <= model_p < 0.90`
- `p_90plus`: `model_p >= 0.90`

**Main-line arms (assignable only when `main_line` is present):**

- `main_lt15`: `main_line < 15`
- `main_ge15`: `main_line >= 15`
- `missing_main`: `main_line` absent (current default for all existing tickets)

**Distance-below-main arms (assignable only when `main_line` is present):**

- `dist_2_4`: `2 <= dist_below_main < 5`
- `dist_5_8`: `5 <= dist_below_main < 9`
- `dist_9plus`: `dist_below_main >= 9`
- `distance_other_or_unknown`: missing main, or `dist_below_main < 2` (including lines at or above the main). These legs stay in the p / main arms when those are defined, but they are not in the Exp-182-shaped distance arms (alts 2+ below the main).

Distance is `main_line - alt_k` regardless of side. The 2–4 / 5–8 / 9+ buckets are the Exp 182 / Scout-183 shape (a high-p alt below the main, typically YES on a lower rung). They are descriptive in this look. Scout-183's historical main<15 vs ≥15 test is not repeated on `quotes_nba.pkl` or the 2025-26 alt holdout.

## 4. Metrics and statistical protocol

Primary gap (confirmatory): **hit minus live p**, in percentage points: `(mean(y) - mean(model_p)) * 100`.

Also computed on every reported cell (descriptive unless listed in section 5):

- hit minus cal_cap, in pp
- hit minus ask, in pp
- fee-adjusted return: `r = y - ask - 0.07 * ask * (1 - ask)` (standing-order fee; mean r, in the same units as the probability, i.e. not multiplied by 100)

CIs: game-clustered bootstrap, 2000 draws, `np.random.default_rng(20261203)`, percentile 95% CI. Cluster id is the Kalshi event token in the ticker (the `26DEC02BKNOKC` segment), falling back to `leg['game']` / `leg['ev']`. Resample games with replacement; each draw's estimate is the size-weighted mean over the resampled games' legs. Report n legs, n games, n dates.

Holm adjustment is within the confirmatory family of this one look only (section 5). Approximate two-sided bootstrap p = `2 * min(P(b≤0), P(b≥0))`, floored at 1/2001. If a Holm-adjusted interval is needed for ledger registration and does not strictly contain the estimate, fall back to the unadjusted bootstrap 95% CI and say so.

## 5. One look, confirmatory family, act/kill

- **One look only**, at **n≥500** eligible official legs in total (pooled, not per arm). No mid-window peek at outcomes, no optional early unseal, no stopping at a favorable running score. `count_arms.py` may print n without outcomes at any time. If an arm is still empty at n≥500 (expected for main/distance until logging exists), that arm is reported as unavailable (`effect=null`) and is not added as a new look later.
- **Do not call `register_look` with scored effects until the official look.** The planned reservation lives in this folder (`LOOK_LEDGER_APPEND.jsonl`) and in `research/model_continuous/look_ledger/2026-12-04_live_points_ledger.json`. It was not appended in place to `research/model_continuous/LOOK_LEDGER.jsonl` because that shared file already had another lane's uncommitted rows at prereg time (standing order: do not sweep others' hunks). Official `sample_id`: `live_kalshi_nba_points_fwd_20261204`. The reservation uses `live_kalshi_nba_points_fwd_20261204_prereg` so a freeze row cannot enter this sample's Holm family.
- At unseal, immediately before opening settlements, register **exactly two** comparisons with `research/model_continuous/look_ledger.py` `register_look`, `round='fwd_n500_look1'`, `sample_id='live_kalshi_nba_points_fwd_20261204'`:
  1. `variant='p90_hit_minus_plive'` — hit−p_live (pp) on `p_90plus`
  2. `variant='main_lt15_hit_minus_plive'` — hit−p_live (pp) on `main_lt15` (unavailable / `effect=null` if `main_line` is still missing for that arm)
- Maximum three scored looks on this official sample. This unseal is look 1 and is the only planned look. Log loss, Brier, fee-adjusted return, hit−cal_cap, hit−ask, the complementary arms (`p_80_90`, `main_ge15`, distance buckets), and the `cal_use≥.80` subset are pre-declared **descriptive supplements** in the same run: report them, do not register them, do not open a second look on them.

**Act / kill (confirmatory arms only):**

- Define the gap as hit minus live p, in pp. Overconfidence is a negative gap.
- **Act** on an arm if the point gap is **< −1.5pp** and the game-clustered 95% CI excludes 0 (and, for a registered arm, Holm-adjusted p < .05; if Holm and the unadjusted CI disagree, Holm governs the act decision and both are reported).
  - If `p90_hit_minus_plive` acts: recommend a **−2pp** haircut on live p for p≥.90 NBA points legs, as a *subsequent* paper forward test (not applied live in this look).
  - If `main_lt15_hit_minus_plive` acts: recommend a **−3pp** haircut on live p for main<15 NBA points legs, as a *subsequent* paper forward test (Scout-183 magnitude; not applied live in this look).
  - If both act: recommend both, stacked only on the intersection, else the matching haircut on each arm.
- **Kill** (do not recommend that haircut) if the CI includes 0, or the gap is not below −1.5pp. A positive gap (underconfident, the Dec 1–3 sign) is a kill for the haircut, and is reported as such. Unavailable main-line arm: no act, no kill; remaining capacity is not used for a substitute test.

## 6. What this is not

Not a green light to bet or to change `engine/floor_cal.py` / the live floor path. Not a re-score of Scout-183, Exp 182 Part B, or the floor-path holdout. Not permission to open Dec 1–3 outcomes again, or to read official-sample settlements before n≥500.

## 7. Official command

From `/workspace/master-betting`, only after `count_arms.py` reports official eligible n≥500:

```
python3 research/model_continuous/live_points_ledger_2026-12-04/count_arms.py
```

must still show n≥500 with no outcomes. Then, and only then, a future `score.py` (not written in this prereg) may open settlements, write `REPORT.md`, and register the two look-ledger rows immediately before writing scored effects. Prefer one operator and one run.
