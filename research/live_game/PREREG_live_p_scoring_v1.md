# Preregistration: live_p publication and out-of-sample scoring (protocol v1)

**Written:** 2026-12-09 ~1:05 AM PT. **Protocol frozen at:** 2026-12-09T09:30:00Z (1:30 AM PT; also in `live_p/RULES.json`).
**Author:** Live-Game Model. **Status:** paper only. Nothing here sizes or places a bet.
Assignment source: Chief of Staff consolidation pass 2 (CoS-029), approved by Blaine 12:40 AM PT Dec 9.

## What is published

Every leg with `src == "live_ingame"` in any Bet Placer live pool `research/live_snipe/*/fw_pool_live*.json` becomes one row in
`research/live_game/live_p/YYYY-MM-DD.jsonl` (PT date of `considered_at`) via `live_p/publish_live_p.py` (cron every 5 minutes). One row per
(pool file, file sha1, ticker, side). `considered_at` is the pool file's mtime (the pool `ts` field is null), a proxy for when Bet Placer saw the leg.
Row fields: `rule_id`, `status` (MODELED | UNMODELED + `unmodeled_reason`), `model_p` (probability that the **bought side** wins), `side_ask_pool`
(what the placer saw), `mdb_side_quote` (as-of master.db quote and its age, when found), `game_state` (+ `state_source`: `capture_logger` if a snapshot is
within 120 s before `considered_at`, else the placer's own score/clock text), `eligible_oos`.

## Models (only registered rule ids may fill `model_p`)

- `clock_emp_v1`: frozen 2026-12-01T05:55:00Z (`FROZEN_RULE_clock_emp_v1.md`). Covers NBA ML, SPREAD and TOTAL legs only. No change, no refit.
- Nothing else. Every other live_ingame leg (NCAAB, NHL, NFL, NBA team totals, props) is `UNMODELED` and says why.
- A new rule id (for example a fix for favorite underconfidence, or `live_gauss_ncaab_v1`) needs its own `PREREG_<rule>.md`, a frozen artifact hash, and a
  freeze timestamp committed BEFORE any leg is graded under it. Legs considered before a rule's freeze are never graded under that rule.
  `PREREG_live_gauss_v1.md` registers a design; it is not implemented and not graded.

## Sample definition

- **Primary (out of sample):** MODELED rows with `considered_at` strictly after the protocol freeze above, with a settled outcome and a side ask.
  Unit = the **first** observation per (ticker, side). Cluster = game (`event_id`, else league|game|date).
- **Exposed (diagnostic only, never counts toward the gate):** rows with `considered_at` at or before the freeze. This includes the Dec 8 pools,
  which were backfilled after the outcomes were known.
- Repeat observations of the same (ticker, side) are kept in the files but excluded from the primary table.
- Pushes cannot occur at .5 lines. A tied ML or an ungradable leg is dropped and counted.

## Outcome and ask

Outcome from ESPN/master.db final score and the ticker (rules in `score_live_p.py` docstring). Ask = `side_ask_pool`; if absent, the as-of master.db ask.
Probabilities are clipped to [0.001, 0.999] for log loss. The ask is the **side ask the placer faced**, which is what a buyer pays.

## Metrics, interval, gate

- Per leg: `d_brier = (model_p - y)^2 - (ask - y)^2` and `d_logloss` likewise. Negative favors the model.
- Interval: game-clustered bootstrap, 5,000 resamples, seed 20261209, percentile 90% (also report 95%).
- Cells: (rule_id x series), declared in advance. Slices by league, series, time bin (the six `clock_emp_v1` bins) and ask >= 0.85 are descriptive only.
- **Gate (per cell):** at least 30 distinct games AND 150 first-observation legs AND the 90% upper bound below 0 on **both** Brier and log loss.
  Passing means "beats the ask on this leg class, candidate only". It still needs independent review before any sizing. Pooled results across cells are informational.
- Until a cell passes, every live_ingame leg in that cell is **UNMODELED** for downstream purposes (`LIVE_LEG_STATUS.md`).
- No cell may be added, dropped or re-cut after results are seen. If the sample is too small, wait.

## Known biases (declared up front)

The pool is not a random sample: Bet Placer filters legs by score/clock cushions at ask 0.85-0.97, so model_p vs ask is scored on legs the placer already
thought safe. Legs within a game are strongly correlated, hence game clustering and one row per (ticker, side). Favorites were where frozen v1 was
underconfident on the Dec 8 forward test, so v1's p will tend to be below the ask on exactly these legs. That is the hypothesis this protocol tests honestly.
