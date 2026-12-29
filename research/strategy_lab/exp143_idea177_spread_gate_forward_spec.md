# Exp 143 addendum (IDEA-2026-12-02-177): ask-bid <= 0.02 gate on .85-.99 legs, frozen exploratory forward look

**Status:** frozen exploratory PAPER look only. Not a formal prereg (registry policy: none opened). It changes no pool, builder, placer, protection or live order. No RFQs, no Kalshi orders, no DB writes. It is a separate addendum file; it edits no earlier frozen file (Exp 131/138 files untouched).

Frozen at 2026-12-02 ~8:35 PM PT (Strategy Lab SL-4). Hash of this file and of the scoring script: `exp143_idea177_SHA256.txt` (a file cannot hold its own hash).

## What the gate is, and what it is not

- Gate: for an NBA/NHL prop leg whose own-side ask `a` is in [0.85, 0.99], compute `spread = ask - bid` on that side (YES: yes_ask - yes_bid; NO: (1 - yes_bid) - (1 - yes_ask), the same number). **TIGHT** = spread <= 0.02 (float tolerance 0.0201). **WIDE** = spread > 0.02.
- It is a **cost cut, not an edge.** Tight NBA props NO .85-.99 is still negative (Exp 140: r -0.60 cents per $1 leg, tight n 6,000; wide -3.80, n 4,414; diff +3.21 [+1.95, +4.50], 21 days, 158 games, Nov 6-27). A pass here would mean "wide legs cost about 3 cents more per leg", never "tight legs have positive EV".
- Weak points already visible: late slice CI touches 0 (+1.89 [-0.08, +3.91]); barred Nov 28-29 -0.94 (2 days, shown only); NBA YES (+0.96 [-0.88, +3.10]) and NHL NO (+0.31 [-0.72, +1.32]) differences include 0 on the primary window. Only NBA props NO is a candidate cell.
- Whether the **combo quote** follows leg spread is untested as a causal claim: on the 16 distinct Dec 2 leg sets the fill percent of posted tracks payout size (Spearman -0.95 vs ln(posted)), and the partial coefficient on mean leg spread is +0.050 per 1c [-0.19, +0.36] on ln(fill pct), i.e. no signal. This forward look does not rescue that; it scores leg r only.

## Population (one look, forward only)

- Source: the standing grid's public S-2h hourly candle universe (`leg_selection_grid.load_u1()`; new day directories under `leg_selection_grid_data/` are auto-loaded; this addendum starts no daemon). Props block only (`blk == props`).
- Window: event date >= **2026-12-03** (everything on or before Dec 2 is in-sample for this idea and excluded). IDEA-56: **n_days < 14 = TOO SHORT**, the script prints running counts and no tests before 14 settled nights.
- Cells (the only three scored): (NBA, NO), (NBA, YES), (NHL, NO), own-side ask in [0.85, 0.99]. NHL YES has almost no .85+ rungs (n=37 in Exp 140) and is not scored.
- Score: r = (y - a - 0.07 a (1-a)) * 100 per leg. y of a NO leg = 1 - YES settlement value. DNP scalar settlements kept as fractional y (same rule as Exp 140).
- Statistic: diff = mean r(tight) - mean r(wide) per cell, game-clustered bootstrap (cluster = game), B = 10000, seed 20261203 (+1 all, +2 first half, +3 second half). Halves = the first and second half of the settled nights in chronological order.

## Frozen success and failure (written before any forward night settles)

- SUCCESS (cost cut is real): at >= 14 settled nights, (NBA, NO) diff > 0 with a 95% CI excluding 0 in **both** halves, and (NBA, NO) all-window diff >= +1.0 cent per leg. Anything weaker = NOT SUPPORTED. The other two cells are descriptive.
- Never a success criterion: any positive r for tight legs. If the tight-leg r is still negative (expected), the verdict line must say so.
- Counted toward the multiple-comparison m: 3 cells x 3 looks (all/halves) = 9 difference tests when run.
- Paper receipt check (descriptive, no RFQ): for every forced ticket built from the date of this freeze, print how many .85-.99 legs were wide and the exp(sum of ln(1+r_tight) - ln(1+r_wide)) EV multiplier the wide legs cost, using only quote-time bid/ask recorded in the receipt. Retro baseline from Dec 2: 76 of 207 legs at .85-.99 were wide (36.7%); NBA/NHL wide legs 40, CBB wide legs 36 (CBB has no Exp 140 r, unpriced).
- Risk to log with the result: a tight-only pool is smaller (Dec 2 16:37 pool: 91 tight vs 66 wide of 157 legs at .85-.99), forced 50-60 leg tickets may not fill, and builders then reach for lower-ask legs that carry their own cost (IDEA-178: a cost-per-log-multiplier solve).

## How to run the one look

`python3 exp143_idea177_forward_look.py` from `research/strategy_lab/` (read-only; writes `exp143_idea177_forward_look_output.json`). Do not edit the script after this freeze. If the data ingest changes, that is a coverage change reported next to the result, not a reason to alter the rule.

Counterargument (strongest, against the gate): tight legs are still -0.60. The gate lowers a cost by ~3 cents per wide NBA NO leg on 36% of legs; it does not make a 30-60 leg forced ticket positive EV (Exp 143: rebuilt grid EV 0.5-0.9 at best), and the late-slice CI includes 0.
