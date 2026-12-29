# Exp 138 (IDEA-2026-12-02-174) exploratory forward spec: NHL points side-swap (NO minus YES)

**Status:** frozen exploratory paper / forced-attempt tagging rule only. NOT a formal prereg (registry policy: none opened). It adopts no exclusion and changes no pool, builder, placer, protection, or live order. No RFQs. CURRENT 4 stays open.

This file is a **separate addendum**. It does **not** edit any frozen Exp 131 file. The Exp 131 one-look FLAG for YES r is unchanged and is still scored exactly as written in `exp131_nhl_points_yes_forward_spec.md`.

Frozen at 2026-12-02 ~6:30 PM PT.

## Frozen Exp 131 files this addendum points at (do not modify)

SHA-256, verified 2026-12-02 against the working tree (matches `exp131_nhl_points_yes_SHA256.txt`):

- `exp131_nhl_points_yes_forward.py`  
  `82648eddba4f870c3fea4af6843e434b53ef8df9b9dc88a730d820b102a1ccb3`
- `exp131_nhl_points_yes_forward_spec.md`  
  `30a6d28cc40e12ba9f9332a6fc2db80a42d6cc1ab630c8838299934fae7dd5ca`
- `exp131_nhl_points_yes_offsets_frozen.json`  
  `1b381b3c7a030de815a314ddff720f8c4455a221d5c0ff0cb6e734f1a62f1cc0`

This spec cannot contain its own hash. The SHA-256 of this file, and of the illustration script, is recorded in `exp138_idea174_SHA256.txt`.

## Why this exists (in-sample evidence; not the forward look)

Exp 134, on the same k_legs NHL points tickets as Exp 131's 0.50-0.65 YES band:

- YES r = y - ask - 0.07·ask·(1-ask) = **-0.0731** (n=769, game-clustered 95% CI **[-0.1127, -0.0317]**)
- NO at 1-bid (price = 1 - yes_bid) r = **+0.0135** (n=767, CI **[-0.0269, +0.053]**)

The swap difference is about +0.087 per such leg in that window. The NO edge itself has a CI that includes 0 (~fair). This is the exposed-sample motivation; it is **not** reused to retune the rule below.

## Population (forward window, one look)

Reuse Exp 131's snapshot and settlement rules, without editing its script:

- Market: KXNHLPTS, ticker date codes 26DEC02..26DEC09.
- Quote: the last public snapshot of that ticker with hours_to_occurrence >= 3.25 (same 15-minutes-before-start rule as Exp 131). Tickers with no such snapshot are out of the population (coverage printed). Voids/postponements dropped and counted.
- **Primary set (the swap rule):** YES side ask in **[0.50, 0.65]** and the rung is **1+** (ticker suffix `-1` / line 1+).
- **Secondary set (descriptive only):** all KXNHLPTS rungs with YES ask in [0.50, 0.65] (the Exp 131/134 band), including 2+ / 3+ etc.
- A row needs a yes_bid so the NO price is defined. If bid is missing, drop and count.

Snapshots already collected for Exp 131 (including the Dec 2 3:24 PM PT manual snap) are the source. This addendum starts no daemon of its own. If Exp 131's snap files are incomplete for a game, that game is a coverage miss, not an invitation to change the snap rule.

## Scores

For each primary (and separately secondary) ticker:

- YES ask `a_yes` = last pre-start YES ask.
- NO ask `a_no` = **1 - yes_bid** (the 1-bid price). Fee on each side: `0.07 * a * (1-a)`.
- `r_YES = y - a_yes - 0.07*a_yes*(1-a_yes)`
- `r_NO  = (1-y) - a_no - 0.07*a_no*(1-a_no)`
- `delta = r_NO - r_YES`

One look prints, with a **game-clustered** bootstrap (cluster = event ticker = one game), seed **20261202**, B=10000 (same seed and B as Exp 131):

- mean(delta) and 95% CI
- mean(r_NO) and 95% CI
- mean(r_YES) and 95% CI (should agree, up to the 1+ filter, with the Exp 131 band print; any material disagreement is a data bug, not a licence to reopen Exp 131)
- n, n_games, IDEA-56 line (date_min, date_max, n_days, n_games)

IDEA-56: this window has at most 8 game days, so **n_days < 14 = TOO SHORT** always.

## Success / reading rule (exploratory; not a live-adoption gate)

Read once, on or after **Dec 10 2026 06:00 PT**, after the last Dec 9 game has settled, in the same sitting as (or immediately after) the Exp 131 `report`. No peeking, no re-run with other parameters, no extension.

- **SWAP SUPPORTS** iff mean(delta) > 0 **and** the 95% CI for delta excludes 0, **and** mean(r_NO) is **not below -0.02**.
- **SWAP LEANS** iff mean(delta) > 0 but the CI includes 0, and mean(r_NO) is not below -0.02.
- **SWAP FAILS** otherwise (including if mean(r_NO) < -0.02, even when delta is positive — that is a move from a bad YES to a still-losing NO).

A SWAP SUPPORTS or SWAP LEANS result is still **TOO SHORT** and is paper-only. It does not change the live builder.

## Paper / forced-attempt tagging rule (not live)

When a **paper or forced-attempt** ticket would include an NHL 1+ point **YES** leg with YES ask in [0.50, 0.65], **tag** (do not place, do not rewrite the ticket, do not send an order) a NO alternative on that same ticker:

- `no_ask = 1 - yes_bid`
- record ticker, game, yes_ask, yes_bid, no_ask, the contribution to posted multiplier of YES vs NO, and the Exp 138 tag `IDEA-174_NO_ALTERNATIVE`.

This is a receipt annotation only. It is not a standing-order change, not a protection, and not a construction-gate input while CURRENT 4 is open.

Optional drop-vs-swap note (descriptive): if the NHL 1+ .50-.65 YES leg is optional on that ticket, also print the ticket's ask-joint and posted multiplier with the leg dropped, next to the swapped version. Dropping may beat swapping (see the idea's counterargument). This note is not a success metric.

## In-sample illustration (not the forward look)

`exp138_idea174_ab_bb_swap_illustration.py` recomputes Dec 2 Ab / Bb quote-only joint asks after swapping every tagged NHL 1+ .50-.65 YES leg to NO at 1-bid. Those two tickets are inside the forward window and **must not** be used to retune this spec. Numbers go in `exp138_idea174_results.json` labelled IN-SAMPLE / QUOTE-ONLY.

## How to score (no cron started here)

From `research/strategy_lab/`, after Exp 131 `report` is legal (on/after Dec 10 06:00 PT), run a **new** scorer that reads Exp 131's existing snap / grade files and writes `exp138_idea174_forward_report.json`. Do not patch `exp131_nhl_points_yes_forward.py`. A scorer may be added later as `exp138_idea174_forward_score.py`; it is not required to freeze this rule.

## Risks (frozen reminders, not escape hatches)

- Forward window is short (8 nights, IDEA-56 TOO SHORT).
- Exp 134's NO r CI includes 0; a swap may only move from -7 pts to about fair, which still loses after combo markup.
- NO 1+ legs on the same team are mildly correlated (Exp 132 NN same-team 1.031 [0.962, 1.104]) and tied to game unders.
- If NHL legs are optional, dropping them may beat swapping.
