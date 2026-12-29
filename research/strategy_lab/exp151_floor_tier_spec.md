# Exp 151 — Frozen scoring spec: Dec 3+ model-floor tier comparison (70 / 75 / 80 / 85%)

**Status:** frozen exploratory PAPER scoring spec. Not a formal prereg (registry policy: none opened). It changes no pool, builder, placer, protection, or live order. No RFQs, no Kalshi orders, no DB writes, no push. Read-only on live data already on disk (offline). CURRENT 4 stays open. The 80% leg floor remains the placeholder default until a later look, after this scorer has 14+ settled nights, actually picks one. This file does not pick a floor.

Frozen 2026-12-02 ~10:50 PM PT (America/Los_Angeles), after reading `BLAINE_STANDING_ORDERS.md` § "Dec 2 2026 10:41 PM PT" (commit `7b94b6e77`: cash floor $1 unbet; tomorrow Dec 3 test model floors of 70%, 75%, 80% and 85% with multi-leg tickets; 80% is a placeholder until the data picks one).

SHA-256 of this file and of the scoring script: `exp151_floor_tier_SHA256.txt` (a file cannot contain its own hash). Do not edit this spec or `exp151_floor_tier_score.py` after that sidecar is written.

## What is being compared

Blaine's Dec 3 test: build multi-leg tickets under four **construction** floors on **calibrated** model probability — 0.70, 0.75, 0.80, 0.85 — and score how those tickets (and their legs) actually do once they settle. Kalshi's ask may be below the floor (a 75¢ ask is fine if calibrated p meets the floor). A second, pre-specified variant also requires `ask >= 0.80` on every leg (`calibrated AND ask>=.80`, the tightening from Exp 146; literal `max(cal, ask) >= 0.80` is a loosening and is **not** scored).

Target multipliers on the daily $1 ladder: 50x, 100x, 250x, 500x, 750x, 1000x. Any leg count (standing-order rule 7, same 10:41 PM update).

## Population

- Window: tickets whose **slate date** (America/Los_Angeles calendar date of placement, or `slate_date` if logged) is **>= 2026-12-03**. Dec 2 and earlier tickets are out of the primary set (they were not built under this test). They may be printed as a descriptive pre-period only, never used to pick a floor.
- Include **placed** fills and **paper** tickets (paper tagged, never sent). Score them in the same tables with a `placed` / `paper` split, and a pooled line.
- Source (read-only, no network):
  - `data/real_kalshi_combos.jsonl` (fill rows joined to later settlement rows by `order_id`, else `ticker` / `rfq` / `rfq_id`)
  - Receipts already on disk under `research/live_snipe/**/placed_*.json` and `data/real_bets/*` whose slate date is >= Dec 3
  - Paper receipts if they appear in those same families or in a path the script prints under `paper_paths_seen`
- A ticket is in the population only if it has at least two legs (multi-leg). Singles are counted as coverage misses, not scored.
- Tickets whose calibrated p or ask cannot be recovered for every leg are **UNSCOREABLE** and counted, not dropped silently.

## Floor tagging

### Construction floor (primary, exclusive buckets)

The intended experiment is "tickets **built** at 70 vs 75 vs 80 vs 85." That requires Bet Placer to log the floor used at construction. Canonical field, on the **ticket** (jsonl fill row and the receipt):

- `model_floor` — float, one of `0.70`, `0.75`, `0.80`, `0.85`. The minimum calibrated model probability required of every leg when this ticket was assembled. Not inferred from the legs after the fact.

Optional companions (log if used; the scorer reads them when present):

- `floor_rule` — `"cal_ge_floor"` (default) or `"cal_ge_floor_and_ask_ge_080"` if that ticket was built under the AND variant.
- `target_multiple` — integer, one of `50`, `100`, `250`, `500`, `750`, `1000` (the ladder rung aimed at, not the realized fill multiple).
- `slate_date` — `YYYY-MM-DD` in America/Los_Angeles.
- `paper` — boolean (`true` if paper-only; omitted or `false` if placed).

Aliases the scorer will also accept, if Bet Placer uses them instead of the canonical names: `floor_tier` and `leg_floor` for `model_floor`; `target_mult`, `target_mult_band`, `aim_mult` for `target_multiple`; `is_paper` / `mode=="paper"` for `paper`. If both a canonical name and an alias are present and disagree, the ticket is UNSCOREABLE and the conflict is counted.

**As of freeze (2026-12-02 10:50 PM PT):** `data/real_kalshi_combos.jsonl` has **no** `model_floor`, `floor_tier`, or `leg_floor` field on 629 tickets (leg-level `cal_p` / `cal_use` / `ask` exist on some receipt rows, but not a construction floor). Bet Placer must start logging `model_floor` (and, ideally, `target_multiple`, `slate_date`, `paper`) on every Dec 3+ placed or paper ticket. Until that field is present, the primary construction-floor tables print `NO_CONSTRUCTION_FLOOR` and are empty.

### Implied floor (secondary, not a substitute)

For every scoreable ticket, `implied_floor` = the highest F in {0.70, 0.75, 0.80, 0.85} such that every leg has calibrated p >= F, or `"below_0.70"` if the weakest leg is under 0.70. This is descriptive. A ticket built at 0.70 that happens to clear 0.85 is still a 0.70-construction ticket in the primary table. Nested "complies with F or stricter" counts may be printed as a sensitivity; they are not the primary comparison.

### Leg-level tags

Each scoreable leg is tagged with the floors it individually clears (`cal >= 0.70/0.75/0.80/0.85`) and whether `cal >= F AND ask >= 0.80`. Leg-level tables are reported per threshold (a 0.82 leg appears in 0.70, 0.75, and 0.80, not in 0.85). This is not a ticket-level arm.

### Calibrated p and ask used for tags

- Calibrated p: `cal_use` if present and not null, else `cal_p`. Raw `model_p` is **never** treated as calibrated. If both calibrated fields are missing, the ticket is UNSCOREABLE.
- Ask (quote-time, the side bought): `ask_at_place`, else `live_ask`, else `ask`, else `yes_ask` if the side is YES. Missing ask → UNSCOREABLE.
- Side is the side bought (`yes` / `no`).

## Scores (computed, not peeked, every cycle)

All money and dates are America/Los_Angeles. No floor is adopted from these numbers until IDEA-56 says the window is not TOO SHORT.

### Per-leg (within each ticket grouping below)

- n legs, n games, n unique tickers
- hit rate vs mean ask vs mean calibrated p (for scalar legs, "hit" is the fractional settlement y, not rounded)
- fee-adjusted r in cents: `r = (y - a - 0.07*a*(1-a)) * 100`, with `a` the quote-time ask
- mean r and a 95% **game-clustered** bootstrap CI (cluster = `game` if present, else the event code parsed from the leg ticker), B=10000, seed **20261203**
- DNP / scalar legs, per Market Scout **H14** (`research/market_scout/sweep10_H14_findings_2026-12-02.md`): DNP legs finalize `result=scalar` at a fair value; they are **not** void and they are **not** a total loss. Keep fractional `y` (YES: settlement value; NO: `1 - settlement value`). Count `n_scalar_legs` and `n_tickets_with_a_scalar_leg`. Do not drop them from r. Binary-only r may be printed as a sensitivity, labelled as such.

### Per-ticket (same groupings)

- n tickets
- full-yes win rate (combo `result=yes`) vs expected at ask (`mean of prod(asks)`, independence) vs expected at calibrated p (`mean of prod(cal)`)
- scalar combos (H14: combo settlement value = product of leg values, a DNP multiplies in the fair value) are reported separately as `n_scalar_combos` / mean settlement value; they are not counted as full yes
- realized EV per $1, including the **one** combo fee already in all-in stake: `(payout - stake_allin) / stake_allin`. `stake_allin` is `stake_allin` / `est_allin` / `stake` in that order. `payout` is the settled cash (`payout` or `revenue`). If a fee is recorded separately and `stake` is pre-fee, add the fee.
- expected EV per $1 at ask, independence, one combo fee: `(contracts * prod(asks) - stake_allin) / stake_allin` (binary all-hit; scalar expectation is not computed beyond the H14 note)
- the same expected EV at calibrated p: `(contracts * prod(cal) - stake_allin) / stake_allin`
- IDEA-56 line on every table: `date_min`, `date_max`, `n_days`, `n_games`. **`n_days < 14` = TOO SHORT** (always, until 14 settled slate dates exist). A TOO SHORT table is printed; it is not a verdict and it does not pick a floor.

### Groupings (each printed for both variants: cal-only, and cal AND ask>=.80)

1. Construction `model_floor` (primary; empty until the field is logged)
2. Implied floor (secondary)
3. By target multiplier (50 / 100 / 250 / 500 / 750 / 1000). If `target_multiple` is missing, an inferred rung from `posted_mult` / `filled_allin_mult` (nearest of those six) is printed as `INFERRED` and is not primary.
4. By leg-count buckets: 2–10, 11–20, 21–40, 41–60, 61+
5. Cross of construction floor × target multiple, and construction floor × leg-count bucket, once n is non-zero
6. placed vs paper split on the headline construction-floor table

## Verdict / picking a floor

This spec **does not pick a floor** and does not change the builder. After `n_days >= 14` the cycle still only **prints** the tables. Adopting 70, 75, 80, or 85 (or keeping 80 as default) is a later human / standing-order decision. Pre-14-night numbers must not be used to retune.

## How to run (strategy-lab cycle)

Owner: the `strategy-lab-experiment-cycle` routine, or Data Guardian. From `research/strategy_lab/`, **every cycle** once Dec 3 settlements may be on disk (suggested: after the daily 06:00 PT grade of other forward looks):

```
python3 exp151_floor_tier_score.py count
python3 exp151_floor_tier_score.py grade
python3 exp151_floor_tier_score.py report
```

`count` prints coverage only (tickets found, settled, missing `model_floor`, UNSCOREABLE). `grade` and `report` are **idempotent**: same files on disk → same `exp151_floor_tier_results.json` and `exp151_floor_tier_SUMMARY.txt` (except the `generated_at_pt` stamp). They start no daemon, open nothing live, and write only under `research/strategy_lab/`. Intermediate joins may go to `exp151_floor_tier_data/` (rebuildable, not required in git).

Public unauthenticated GETs are out of scope for the frozen script (offline). If a later cycle needs a settlement that is not yet on disk, the ticket stays `pending` and is counted, not fetched.

## Field requirement for Bet Placer (to relay)

Log, on every Dec 3+ placed or paper multi-leg ticket, in `data/real_kalshi_combos.jsonl` and the receipt JSON:

1. **`model_floor`** (required): `0.70` | `0.75` | `0.80` | `0.85`
2. **`target_multiple`** (required for the ladder split): `50` | `100` | `250` | `500` | `750` | `1000`
3. **`slate_date`** (required if placement timestamp is missing or UTC-ambiguous): `YYYY-MM-DD` PT
4. **`paper`** (required on paper tickets): `true`
5. **`floor_rule`** (required if the AND variant is used for that ticket): `"cal_ge_floor"` or `"cal_ge_floor_and_ask_ge_080"`
6. Keep existing per-leg `cal_p` or `cal_use`, quote-time ask, ticker, side, and game, and keep joining settlements onto the same `order_id`.

Without (1), the primary construction-floor comparison cannot be scored.

## Risks (frozen reminders)

- Until `model_floor` is logged, only implied-floor and leg-level tables exist; those are not the test Blaine asked for.
- Ticket expected values assume independence; same-game correlation (Exp 132) is not applied.
- Early Dec slates may be sparse; IDEA-56 will say TOO SHORT for at least two weeks.
- Forced-attempt or off-ladder tickets should still carry `model_floor` if they were built under a test floor; if they were not part of the test, omit `model_floor` and they stay out of the primary construction table (they can still appear in implied-floor descriptive rows).
