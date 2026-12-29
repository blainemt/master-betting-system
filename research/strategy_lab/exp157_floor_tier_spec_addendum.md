# Exp 157 — Spec addendum: side-correct floor-tier scorer of record

**Status:** frozen addendum to `exp151_floor_tier_spec.md`. The Exp 151 spec and `exp151_floor_tier_score.py` are hash-locked and were **not** edited. This file plus `exp157_floor_tier_score_v2.py` are the scorer of record for the Dec 3+ 70/75/80/85 model-floor test (Blindspots pass 44, `research/blindspots/2026-12-03_dec03-floor-test-unscoreable.md`, commit 11ee864be; IDEA-212 audit Exp 156).

Frozen Dec 3 2026 ~12:40 AM PT (America/Los_Angeles). SHA-256 of this file and of the v2 script: `exp157_floor_tier_SHA256.txt`.

## What changes (ask rule only, plus field join)

All tier definitions, floors (0.70 / 0.75 / 0.80 / 0.85), ladder (50x–1000x), implied-floor and implied-floor-AND rules, fee-adjusted r, game-clustered bootstrap (B=10000, seed 20261203), IDEA-56 line, H14 scalar treatment, tables, and the idempotent `count|grade|report` interface are **unchanged** from Exp 151.

The Exp 151 `ask_of` read `ask_at_place` first for every leg. On older receipts that field is the YES quote even on NO legs (mean error 0.6276 on 131 of 131 Dec 2 NO legs; 2 of 18 tickets flip the min-ask >= .80 class). Every Dec 3 ticket with a NO leg would have been scored on the wrong ask and could have been marked unscoreable or put in the wrong implied-AND bucket.

### Ask of the bought side (v2)

1. `side_ask` if present and numeric — Bet Placer's quote-time ask of the bought side (commit `f25cadb8d`; also logs `side_bid` and `side_spread`).
2. Else, if the bought side is NO: `1 - bid_at_place` when `bid_at_place` is present (place-time NO ask; within 1c of live NO ask on 127 of 131 Dec 2 legs), else the side-correct field `ask`, then `live_ask`, then `no_ask`.
3. Else (YES): `ask_at_place`, then `live_ask`, then `ask`, then `yes_ask`.

Missing ask on any leg still makes the ticket UNSCOREABLE, as in Exp 151.

### Ticket fields, as Bet Placer writes them

Read on the ticket (jsonl fill row or `placed_*.json` receipt), exact names:

- `model_floor` — float in {0.70, 0.75, 0.80, 0.85}
- `target_multiple` — int in {50, 100, 250, 500, 750, 1000}
- `slate_date` — `YYYY-MM-DD` America/Los_Angeles
- `paper` — boolean (`true` on a paper/dry ticket)
- `floor_rule` — `"cal_ge_floor"` (default) or `"cal_ge_floor_and_ask_ge_080"`

The Exp 151 aliases (`floor_tier`, `leg_floor`, `target_mult`, `aim_mult`, `target_mult_band`) still work. If those fields are missing on the receipt, the scorer joins `research/bankroll_scaling/ticket_meta.jsonl` on `order_id` or `ticker`/`mve` and fills only the missing fields (append-only rows written at placement; a later row wins). It never overwrites a value already on the receipt.

Paper tickets (`paper=true`) are in the population and are split from placed tickets in the same tables as Exp 151.

### Extra receipt paths

In addition to `research/live_snipe/**/placed_*.json` and `data/real_bets/*receipt*.json`:

- `research/live_snipe/**/*dry_receipt*.json`, `dry_placed_*.json`, `paper_placed_*.json`
- `--receipt PATH` on the command line (for a dry receipt that lives somewhere else under research/)

Do not recurse `data/` or `*.db`.

## What this file is not

- Not a change to the placer, builder, engine, or any hash-locked file.
- Not a new floor rule. 80% remains the placeholder until n_days >= 14 and a later decision uses the tables.
- The IDEA-208 scorer (`exp154_idea208_scorer.py`, frozen) does **not** read receipt leg asks (it uses ticket-level `posted_mult` / `filled_pct_of_posted` and the Exp 147 book). It was not forked and its hash is unchanged.
- The V-147a rise tagger now uses `exp157_floor_tier_score_v2.ask_of` (same rule). The tagger is `exp157_v147a_tagger.py`; `exp154_exp151_addendum.py` also imports that ask function so an old hook stays side-correct. Neither overwrites Exp 151 results.

## Commands

From `research/strategy_lab/`:

```
python3 exp157_floor_tier_score_v2.py count
python3 exp157_floor_tier_score_v2.py grade
python3 exp157_floor_tier_score_v2.py report
python3 exp157_floor_tier_score_v2.py count --receipt PATH [--start YYYY-MM-DD]
```

Results go to `exp157_floor_tier_results.json` and `exp157_floor_tier_SUMMARY.txt` (the Exp 151 result files are not touched).
