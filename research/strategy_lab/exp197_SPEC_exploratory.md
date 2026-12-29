# Exp 197 SPEC (Ideas run 91, IDEA-259). Paper only, exploratory (m stays 333 structural). Hash-locked before any Exp 197 analysis; hash time in exp197_SHA256_spec.txt (box clock, PT).
(Exp 196 was the strategy-lab cycle's, f717ad2cb. 197 claimed ~10:2x AM PT Dec 4; recheck at commit, suffix 197b if taken.)

## Question
Do longer tickets pull weaker legs? Leg hit vs leg cal and vs leg ask by ticket length group, with a floor-tier adjustment and a shared-blown-game check. IDEA-258 is MR's and is NOT run.

## Pre-seen (disclosure)
Exp 196 (f717ad2cb) printed Dec 3 floor-tier LEG hit by TIER only (.70: 5 tickets / 121 legs hit .785 vs ask .781 vs cal .776; .75: 15 / 386 .738 vs .795 vs .809; .80: 4 / 103 .874 vs .875 vs .841; .85: 6 / 234 .944 vs .894 vs .875; 844 legs). Not seen: any split by ticket length, any contrast, any leave-one-game-out, any Dec 1-2 leg hit from the regrade rows.

## Data (read-only; no network, no DB)
Tickets = rows of data/real_kalshi_combos.jsonl with event == 'missed_legs_final_regrade', graded_complete True and n_unfinalized 0 (54 rows: Dec 1 x6, Dec 2 x19, Dec 3 x29 at claim time). Receipt = data/real_bets/*.json whose `legs` list belongs to that ticket: join order = order_id, then ticker/mve, then receipt tag (top-level `tag` or `placed.tag`); a ticket enters only if exactly one receipt matches after preferring the receipt that carries model_floor, AND len(legs) == n_legs of the regrade row; every other ticket is counted as unmatched/mismatched and excluded.
Leg outcome y: 0 if (ticker, side) is in missed_legs_final, else 1; legs listed in voided_legs (DNP/scalar) are excluded from y and n. ask = the Exp 157 scorer-of-record rule ask_of(leg) (side_ask; else NO 1 - bid_at_place then ask/live_ask/no_ask; else YES ask_at_place/live_ask/ask/yes_ask); cal = cal_of(leg) = cal_use, else cal_p (as exp157_floor_tier_score_v2.py). Legs lacking ask (or cal) are counted and dropped from that metric only.
Ticket meta: model_floor and slate_date from the receipt, else the research/bankroll_scaling/ticket_meta.jsonl row joined on order_id/ticker. Ticket length = n_legs of the regrade row (legs incl. voided).
Length groups: SHORT = n_legs < 30; MID = 30..59; LONG60 = >= 60; LONGER = MID + LONG60 (the bar's longer group). A group with < 30 legs is reported as 'pending'.
Cluster = leg game date (ticker suffix, e.g. 26DEC03) + game_of(leg) (scorer rule: leg `game`, else `ev`, else ticker part). Legs repeat across tickets (same game, same leg in many tickets): ticket-leg rows are the unit asked for; the unique (ticker, side) count and the share of LONGER-ticket legs that also appear in a SHORT ticket are reported next to every group. IDEA-56 on every verdict: date_min/date_max (leg game dates), n_days (distinct leg game dates), n_games, n_ticket_legs; n_days < 14 = TOO SHORT; CI width > 12pp = TOO THIN.
Bootstrap: game-clustered, B = 2000, seed 20261204, percentile 95% CI.

## Analyses
PRIMARY SET = floor-tier tickets (model_floor not null; slate_date >= 2026-12-03). SECONDARY SET (descriptive; labelled) = every graded ticket Dec 1-3; tier category 'none' for tickets with no model_floor (Dec 1-2 builders: raw model_p and other rules, not a floor test).
1. Per length group (SHORT / MID / LONG60 / LONGER) in each set: n tickets, n days, n games, ticket-legs, unique legs, hit, mean cal, mean ask, gap_cal = hit - cal and gap_ask = hit - ask in pp with clustered CI.
2. Contrast D = gap(longer) - gap(SHORT) for MID vs SHORT, LONG60 vs SHORT (pending if LONG60 < 30 legs) and LONGER vs SHORT, for cal and ask, with clustered CI (both groups resampled together by game).
3. Tier adjustment: tier-stratified contrast D_adj = sum_t w_t (gap_longer,t - gap_short,t) over tiers t with >= 30 legs in both groups (tiers = model_floor values; 'none' in the secondary set), w_t = n_longer,t legs, clustered CI by resampling games. Also the raw tier mix per length group (share of legs per tier).
4. BAR (IDEA-259): LONGER is at least 4pp worse than SHORT: primary metric D_adj(hit - cal, LONGER vs SHORT) <= -4pp with CI upper < 0, AND n_longer legs >= 300 AND >= 3 days. The bar is evaluated on the PRIMARY set; the SECONDARY set is shown with the same checks but never counts as a pass (builder rules differ by day). Verdict labels: PASS / FAIL / PENDING (<3 days) / TOO SHORT / TOO THIN.
5. Shared blown games: (a) leave-one-game-out of D_adj (min, max, game that moves it most); (b) rank games by the number of missed ticket-legs inside LONGER tickets, drop the top 1 and top 3 and recompute D_adj; (c) per-game miss counts for the top 5 blown games (short vs longer miss ticket-legs).
6. Pool rank: report whether the builder logs a pool rank on the receipts (leg fields containing 'rank'); proxy = within-ticket rank of cal (ascending, terciles 1 = lowest cal), gap_cal by tercile x {SHORT, LONGER} (descriptive).
7. Forward ledger (frozen, exp197_ledger_259.py): TEST = floor-tier tickets with slate_date >= 2026-12-04 and graded as above. Appends a state row per run (date list, tickets, legs per group). ONE look at >= 3 distinct test slate dates AND >= 300 LONGER ticket-legs with cal; reports D_adj (cal and ask), LONGER vs SHORT, LONG60 if >= 60 legs, LOGO, and PASS by the bar; writes exp197_LOOK_259.json once and refuses a second look. Not scheduled by anything; advances only when Bet Placer writes floor-tier receipts and the grader writes regrade rows.

## Bookkeeping
EXPERIMENT_LOG.md, LARGE_PARLAY_EDGE.md and EXPERIMENT_CYCLE_NOTE.md (IDEA-258 FYI: MR leads, not run). Scripts hashed in exp197_SHA256_scripts.txt before each run; addenda separate; git add -N then git commit --only; never push; no live change; below the 80% floor never admit (nothing admitted).
