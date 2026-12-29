# Ticket-level quote EV on the 18 placed requote-log rows

**Date:** 2026-12-01, America/Los_Angeles (Pacific Time)
**By:** Bet Placer, Blindspots pass 7 part (b)
**Rule:** refuse unless Π(cal_p) × contracts / all-in ≥ 1.05, with cal_p from
  `engine.alt_ladder.cal_prob` (official `data/engine/alt_ladder_v1.json`), not raw
  model p and not a stored `model_joint`. All-in is the recorded stake
  (`stake_allin` / `stake` = contracts × fill yes price + fee).
**Source:** 18 unique `placed=True` / `event=accept_fill` rows in
  `research/bankroll_scaling/safe_leg_requote_log.jsonl`. The second identical
  `A_1800` write (log line 135) is dropped as a duplicate of line 134.
  Fill fields for `v7_+LONG+OKST+RICE` (line 2) are taken from
  `research/live_snipe/nov28_scan/sun_2210/fill.json` because the log row has no
  contracts, price, or stake. Kalshi was not contacted. No bets were placed.

## Conclusion

The RFQ haircut alone makes this combo program −EV: **0 of 18 placed tickets** clear the 1.05 ticket-level gate (0 of 16 with a complete cal_p product; the other two cannot form Π(cal_p)), and on the 16 scorable tickets the median EV is **$0.41 per $1** (min $0.19, max $0.98).

## How many would pass

- Placed rows in the log, unique: **18** (one A_1800 duplicate dropped; 1 skipped).
- Would pass Π(cal_p) × contracts / all-in ≥ 1.05: **0**.
- Complete cal_p product: **16**. Missing at least one cal_p: **2**.
- EV per $1 on the 16 scorable tickets: median **0.406**, min **0.192** (`B_m70_r4`), max **0.977** (`A14`).
- Closest: `A14` at 0.977, still under 1.05. Next is live-500x `F_ne_trim` at 0.946.

`cal_prob` uses the promoted ask-anchored blend in `leg_prob`. For `nfl|prop`,
`nba|game`, `nhl|game`, and `nfl|game`, the weight on the model is 0, so cal_p
equals the ask and ticket EV equals the all-in haircut (contracts / all-in /
posted). For `nba|prop` the weight is 0.13, but a model p ≥ 0.95 is treated as
missing and also returns the ask. That is why several NBA tickets have EV a bit
below the haircut: the blend pulls the joint under the ask product when model p
sits below the ask and under the cap.

## Per-ticket results

| line | ticket | legs | sports | all-in $ | posted | fill share (all-in) | fill share (pre-fee) | EV per $1 | pass 1.05 | notes |
| ---: | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 2 | v7_+LONG+OKST+RICE | 7 | cbb, nba | 0.9982 | 1.68 | 1.083 | 1.118 | — | no | leg 2 KXNCAAMBSPREAD-26NOV29PORTSTAN-STAN34 sport=cbb ask=0.91 (no_alt_ladder_cell); leg 3 KXNCAAMBSPREAD-26NOV29UTSASIUE-UTSA16 sport=cbb ask=0.93 (no_alt_ladder_cell); +3 more |
| 49 | C1_midNO_rr_1800 | 43 | nfl | 1.0311 | 1808.91 | 0.517 | 0.553 | 0.517 | no | ask-cell 43, blend 0 |
| 50 | F_lowerNO_rr_1800 | 29 | nfl | 1.0082 | 2299.03 | 0.508 | 0.544 | 0.508 | no | ask-cell 29, blend 0 |
| 51 | C2_midNO_rr_disjoint_1800 | 37 | nfl | 1.0311 | 2073.87 | 0.451 | 0.482 | 0.451 | no | ask-cell 37, blend 0 |
| 54 | I_NO_rr_disjoint_all3_2100 | 34 | nfl | 1.0311 | 2275.74 | 0.411 | 0.439 | 0.411 | no | ask-cell 34, blend 0 |
| 60 | A_m70 | 27 | nba | 1.0208 | 1799.39 | 0.247 | 0.265 | 0.224 | no | ask-cell 0, blend 27 |
| 61 | C_m70_t1100 | 24 | nba | 1.0249 | 1631.72 | 0.260 | 0.279 | 0.259 | no | ask-cell 0, blend 24 |
| 62 | D_m55 | 14 | nba | 1.0164 | 2205.99 | 0.212 | 0.227 | 0.198 | no | ask-cell 0, blend 14 |
| 65 | E_m70_r4 | 25 | nba | 1.0320 | 1692.62 | 0.230 | 0.246 | 0.206 | no | ask-cell 0, blend 25 |
| 66 | B_m70_r4 | 26 | nba | 1.0286 | 1976.05 | 0.206 | 0.220 | 0.192 | no | ask-cell 0, blend 26 |
| 123 | F_ne_trim | 13 | nfl | 1.0432 | 759.73 | 0.946 | 1.013 | 0.946 | no | ask-cell 13, blend 0 |
| 132 | E2_p80hit | 45 | nba, nfl | 1.0767 | 2460.98 | 0.543 | 0.580 | — | no | leg 35 KXNFLRSHYDS-26NOV29WASARI-ARITALLGEIER22-40 sport=nfl ask=1.0 (ask_placeholder_0_or_1) |
| 133 | B_600 | 73 | nba | 1.0341 | 402.68 | 0.627 | 0.671 | 0.524 | no | ask-cell 12, blend 61 |
| 134 | A_1800 | 80 | nba | 0.9504 | 1102.68 | 0.499 | 0.533 | 0.402 | no | ask-cell 12, blend 68 |
| 146 | B1_s1300 | 49 | nba, nfl | 0.9415 | 756.24 | 0.441 | 0.472 | 0.318 | no | ask-cell 8, blend 41 |
| 149 | B2n_mix380 | 42 | nba, nfl | 1.2801 | 433.66 | 0.372 | 0.398 | 0.281 | no | ask-cell 3, blend 39 |
| 207 | A14 | 14 | nba | 2.4972 | 2.90 | 0.964 | 1.008 | 0.977 | no | ask-cell 7, blend 7 |
| 209 | BIG44 | 44 | nba | 1.2448 | 228.06 | 0.759 | 0.812 | 0.760 | no | ask-cell 9, blend 35 |

## `fill_pct_of_posted` units

On these 18 log rows the usual stored field is `filled_pct_of_posted`, and it is
the **pre-fee** ratio `(1 / fill_yes_price) / posted_mult`. It is not the all-in
share `(contracts / all-in) / posted_mult` used for EV. Recomputed pre-fee shares
match `filled_pct_of_posted` on every row that stores one.

Issues and recomputes:

- **v7_+LONG+OKST+RICE (line 2)** has no fill fields in the jsonl row. The
  fill receipt gives contracts 1.82, yes price 0.531, stake $0.9982, posted 1.6839,
  `fill_pct_of_posted` 1.1185. Recomputed pre-fee share 1.118, all-in share 1.083.
  A ratio above 1 is not a unit error; the ticket filled better than the posted
  product of the stored asks.
- **`pct_of_posted` disagrees with `filled_pct_of_posted`** on `B1_s1300`
  (0.4132 vs 0.4723) and `A_1800` (0.5038 vs 0.5335). The filled figure matches
  `(1 / fill_yes_price) / posted`; the lower `pct_of_posted` is a quote-time
  figure. Use the recomputed fill values above, not the stale quote field.
- **Pre-fee share > 1** on v7 (1.118), `F_ne_trim` (1.0125), and `A14` (1.0083).
  All-in shares are 1.083, 0.946, and 0.964. Small over-1 pre-fee ratios on
  `F_ne_trim` and `A14` are consistent with a yes price rounded to 4 decimals
  against a posted product of live asks.
- **The 0.001 / 7.59 extremes are not on these 18 log rows.** They are stored
  `fill_pct_of_posted` values on Nov 27 receipts, recomputed here for the record:
  `kalshi_nov27_T800_receipt_2026-11-27.json` stores 0.001 (pre-fee recompute
  0.00054, all-in 0.00050) against a posted multiple of 2,315,593.74 — a
  vanishing haircut, same unit (a share of posted), not a mislabeled yes price;
  `kalshi_nov27_NBA2DPROT_10leg_receipt_2026-11-27.json` stores 7.587 (pre-fee
  recompute 7.587, all-in 7.090). That is also a share, not a 7.59-vs-0.759
  scale typo; the fill yes price 0.0006 implies a much higher multiple than the
  stored posted 219.68, so the *posted* side of that receipt is the suspect
  number. Nearby, T400 stores 0.005 (recompute 0.0046) and the PRA high-alt
  ticket stores 0.006982 (recompute 0.006982).

## Tickets that cannot form Π(cal_p)

- **v7_+LONG+OKST+RICE:** 5 of 7 legs are NCAAB (no `cbb` cell in alt_ladder
  `leg_prob` / blend / market_only), so `cal_prob` returns None. The official
  gate therefore cannot pass this ticket. (An unofficial ask-stand-in on those
  five legs would give EV ≈ the all-in share 1.083, which would clear 1.05, but
  that is not `engine.alt_ladder.cal_prob` and is not counted as a pass.)
- **E2_p80hit:** 1 of 45 legs (`KXNFLRSHYDS-26NOV29WASARI-ARITALLGEIER22-40`)
  has `live_ask` 1.0, an empty-book / locked placeholder that `cal_prob` should
  not treat as a real price. Official result: missing cal_p, no pass. If that
  ask were forced to 1.0, `nfl|prop` has weight 0 so cal_p would be 1 and EV
  would equal the all-in haircut 0.543, still well under 1.05.

## Method notes

- Sport and family come from the Kalshi ticker prefix (KXNFL, KXNBA, …) and
  series token. Game-line series (`GAME`, `SPREAD`, `TOTAL`, `TEAMTOTAL`, `ML`,
  halves) map to the `game` family; everything else is passed to `cal_prob` as
  `PROP:<series>` so player-prop cells are not scored as game lines.
- Model input to `cal_prob` is the first of `model_p`, `paper_model_p`, `p`.
  `cons_p` is not used. Ask is the first usable value in `ask`, `live_ask`,
  `pool_ask`, `ask_now`, `price`.
- Rebuild: `python3 research/live_snipe/build_quote_ev_check_2026-12-01.py`.

