# AFL-5 — Why high-probability Kalshi legs bust, and can we avoid the busts before placement?

Research/paper only. No live-model or parlay-builder edits, no git push, no real bets, no protected DBs opened.

## Verdict

**No candidate cleared the full promotion bar (0 promoted).** On real Kalshi asks, high-probability legs (ask ≥ 0.80) bust about as often as the price implies (ALL: bust 11.6%, hit-minus-ask gap −0.65 pts, t_game −1.38). Walk-forward bust models rank worse than the ask itself in every sport. The one correlation that clears |t| ≥ 3 on both game and date clusters is **same-player co-bust** inside a ticket, and it fails Bonferroni (and fails BH on the high-prob subset).

## Batch telemetry

| Batch | Batch ID | Shards | Result | Parallel | Sandbox | Wall | Est. cost | Deleted | cleanup_errors |
|---|---|---|---|---|---|---|---|---|---|
| batch_main (first launch) | `f9b7d078c0924671b33e00efb0fa5ac8` | 43 | 0 ok / 43 failed (missing `pandas` in pip list) | 43 | 2 vCPU / 4 GB | 486 s | $0.04289 | 43/43 | `[]` |
| batch_retry | `c19f0a52dd2a4e3ba19d7a9ce49948d3` | 43 | **43/43 ok** | 43 | 2 vCPU / 4 GB | 728 s | $0.03459 | 43/43 | `[]` |

- Combined estimated cost: **$0.07748**.
- Agent37 balance at check (Dec 27 00:12 PT): **$55.655738**, Tier 2, auto top-up off.
- Shard results copied to `shards/`: 43/43 `status: ok`.
- Two sandboxes were running at check time (`1g0w1mv1bk`, `bg99ph5poh`). They belong to other fleet batches and were not touched. No AFL-5 sandbox remains.

## Data and cutoff

- Real Kalshi combo legs: `data/real_kalshi_combos.jsonl` + `research/loss_autopsy/legs_all.jsonl`, staged as `jobs/afl5_inputs/ticket_legs.parquet`: 18,346 leg rows, 574 tickets, **2026-09-23 → 2026-12-26**.
- Pregame features: NBA box history (rolling, prior games only; max 2026-12-23), NHL box history (max 2026-12-15), closing spreads/totals from historical odds, NFL injuries, Dec 26 counterfactuals and causal tags.
- Historical transfer: `hist_highprob_legs` 426,089 rows through 2026-04-16. These are sportsbook/translated proxy prices, not Kalshi asks.
- Forward transfer: `forward_kalshi_legs` 59,814 rows, 2026-10-13 → 2026-12-16.
- Staging dropped 30 rows dated ≥ 2026-12-27 or undated. Shard outputs contain **0 rows dated ≥ 2026-12-27**. Final holdout (Dec 28 2026 – Feb 25 2027): 0 rows.
- Zero gid overlap: walk-forward trains on dates < d; no (sport, game) spans more than one game_date (0 of 1,273).
- Leakage: model/rule features are pregame only. Postgame minutes and margin classes are diagnostic anatomy only and are excluded from the promotion family. In-game placements are diagnostic only.
- Core 6 sports only. NCAAB is shadow-only and excluded from promotion. MLB has 9 leg rows.

## Multiple-testing ledger

- 814 ledger rows; **230 eligible unique hypotheses** after removing 52 repeats (sport slices repeated in the ALL shard, lowest-ask baseline repeated per model, pair relations repeated across pair tables).
- p-value: two-sided, from the cluster-robust t; conservative p = max(p_game, p_date).
- Bar: ≥ 30 games and ≥ 5 dates, |t| ≥ 3 on both game and date clusters, BH q ≤ 0.05 and Bonferroni ≤ 0.05 across the 230, not degenerate.
- Eligible hypotheses clearing |t| ≥ 3 on both clusters: 5. BH q ≤ 0.05: 2. Bonferroni ≤ 0.05: 0. **Promoted: 0.**

| Nearest misses | effect | t_game | t_date | BH q | Bonf. p | games | dates | fails |
|---|---|---|---|---|---|---|---|---|
| Same player, diff stat, same side co-bust (pregame, all asks) | +0.0437 | 3.76 | 4.33 | 0.040 | 0.059 | 129 | 26 | Bonferroni |
| Same player co-bust (pregame, all asks) | +0.0382 | 3.68 | 4.26 | 0.040 | 0.079 | 131 | 26 | Bonferroni |
| Same player, diff stat, same side co-bust (ask ≥ 0.80) | +0.0361 | 3.28 | 4.40 | 0.116 | 0.349 | 86 | 16 | BH, Bonferroni |
| Same player co-bust (ask ≥ 0.80) | +0.0297 | 3.10 | 3.80 | 0.121 | 0.603 | 88 | 16 | BH, Bonferroni |
| NHL rule veto R_prior_side_lt_0.8 | −0.0889 ROI | −3.06 | −4.18 | 0.121 | 0.595 | 155 | 22 | wrong direction (veto removes winners), BH, Bonferroni |

## Track 1 — Empirical bust anatomy (distinct legs, ask ≥ 0.80)

| Scope | n | bust | mean ask | hit − ask | ROI net | t_game | t_date |
|---|---|---|---|---|---|---|---|
| ALL | 6,560 (708 games, 44 dates) | 11.6% | 0.890 | −0.0065 | −1.52% | −1.38 | −1.58 |
| NBA | 4,346 | 11.2% | 0.893 | −0.0047 | −1.29% | −0.82 | −0.93 |
| NHL | 1,063 | 10.6% | 0.882 | +0.0121 | +0.53% | 1.07 | 1.05 |
| NFL | 578 | 15.2% | 0.883 | −0.0350 | −4.94% | −2.09 | −2.30 |
| NCAAB (shadow) | 522 | 13.0% | 0.894 | −0.0244 | −3.56% | −1.33 | −2.42 |
| NCAAF | 51 (25 games, 4 dates) | 13.7% | 0.901 | −0.0378 | −4.85% | −0.84 | too small |

- **Weakest slices (none clear the bar):** ALL ask 0.80–0.85 bust 20.6%, gap −0.028, t_game −2.20. NFL ask 0.80–0.85 bust 25.3%, gap −0.072, t_game −2.49, t_date −3.55. ALL yes side gap −0.018, t_game −2.22 (no side +0.001). NBA protected (PROT) yes: n 669, 7 dates, gap −0.041, t_game −2.78, t_date −7.46. NBA PTS yes: bust 17.3%, gap −0.054, t_game −2.28.
- **In-game placement (diagnostic):** n 690, bust 14.9%, gap −0.044, ROI −5.8%, t_game −3.01, t_date −3.70. Pregame-timed legs: gap −0.0004. This is the clearest bust pocket, but it is about when the leg was placed, not a pregame leg feature.
- **Bust classes (postgame diagnostic, ALL):** normal-minutes variance 43.3%, other/unknown 24.4%, normal minutes in a blowout 9.6%, no postgame minutes 5.4%, blowout 5.0%, minutes drop 3.5%, near line 2.9%, minutes drop in blowout 1.7%. NBA: 54% normal-minutes variance and 15% normal minutes in a blowout. Most busts are ordinary variance, not DNPs or minute collapses.
- **Pregame factors:** thin cushion (bottom quartile) raises the bust rate +4.4 pts (t_game 3.09, t_date 3.63), but only +1.4 pts after adjusting for the ask (t 1.01). The price already carries most of it. No pregame factor has an ask-adjusted excess with |t| ≥ 3.
- **Reuse:** ticket-occurrence weighting lifts bust to 12.0% (gap −0.012, t_game −1.98). The top 10 reused bust legs are 7.4% of bust occurrences, and most of the top reused bust legs are dated Dec 26.

## Track 2 — Pregame bust-risk models and veto rules (walk-forward OOS, real Kalshi asks)

| Model | OOS n | AUC model | AUC ask |
|---|---|---|---|
| NBA logit | 3,758 | 0.602 | 0.647 |
| NBA hgb | 3,758 | 0.571 | 0.647 |
| NBA rf | 3,758 | 0.611 | 0.647 |
| NBA logit L1 | 3,758 | 0.621 | 0.647 |
| NHL logit / hgb | 859 | 0.497 / 0.549 | 0.599 |
| NFL logit | 384 | 0.594 | 0.714 |
| NCAAB logit (shadow) | 368 | 0.577 | 0.598 |
| POOLED hgb | 5,713 | 0.580 | 0.645 |

- Every model ranks busts worse than the ask. Ask dominates permutation importance; cushion is second.
- Best model veto: NBA rf veto 20%, ROI −0.78% → −0.02% (t_game 1.61, t_date 1.79). NBA NO-side hgb veto 5%: +10.4 pts on the vetoed-vs-kept ROI difference measure (t_game 1.67, t_date 2.29).
- Best rules: NBA thin-cushion veto +3.7 pts ROI (t_game 1.97, t_date 2.43). Pooled ask 0.80–0.85 veto +3.7 pts (t_game 2.31, t_date 2.13). Lowest-ask 5% baseline veto, pooled: +10.7 pts (t_game 2.75, t_date 2.75). None reach t ≥ 3.
- Harmful: NHL model vetoes remove winners (NHL hgb veto 5–10%: −12.9 / −13.3 pts, t_game −3.04 / −3.24).
- Historical NBA proxy prices show veto gains with t ≈ 10–12, but those prices are not Kalshi asks and the effect does not transfer to real Kalshi asks. Not eligible.
- Forward NBA: legs with model ≤ ask − 0.05 hit 68.5% vs ask 92.0% (n 124, t_game −2.26). The NBA disagreement veto (model ≤ ask − 0.03) flagged 209 legs with ROI −17.0% and bust 23.9%; ROI −2.80% → −2.16% (t_game 2.04, t_date 1.01). The NHL disagreement veto hurt (t_game −5.06).

## Track 3 — Correlated busts across real Kalshi multi-leg tickets

- **Same-player pairs co-bust well above independence.** Pregame all asks: excess +0.038, phi 0.30, conditional lift 2.66, t_game 3.68, t_date 4.26. Ask ≥ 0.80: excess +0.030, t_game 3.10, t_date 3.80. Driven by same player, different stat, same side.
- Same sport, same slate, different game: game-clustered t 7.37 (all asks), but date-clustered t only 1.90. Not significant with dates as clusters.
- High-prob pregame tickets: 368 tickets, 40 dates, realized win 12.8% vs independence-implied 14.1% (ratio 0.91, t_date −0.85). 68% had multiple busts; 18.8% lost by exactly one leg.
- Dec 1–26 tickets: 236 tickets, 16 dates, realized win 0.42% vs implied 3.44% (ratio 0.12, t_date −5.02), mean 37 legs, 92% multi-bust. Ticket size drives most of the loss.
- Caps (ask ≥ 0.80): uncapped win 12.8%, EV after RFQ haircut −0.559. Max 1 leg per game: win ~39–43%, keeps 20–29% of legs, EV after haircut −0.17 to −0.22. Keep highest ask per same-game cluster: win 48.3% vs implied 47.4%, keeps 28.6%, EV after haircut −0.198. Best EV after haircut: max 2 per game and 2 per team, EV posted +0.131, EV after haircut −0.064.
- RFQ haircut: median fill/posted ratio 0.585 (182 RFQ rows). Caps that look acceptable at posted prices are negative after the haircut.
- Worst sport-dates: NFL Dec 26 bust 24.2% vs 11.6% expected; NCAAB Dec 11 18.5% vs 9.9%; NFL Dec 21 16.4% vs 8.9%.

## Track 4 — Dec 26 expanding-window OOS stress test

- Dec 26 distinct high-prob legs (pooled hgb, trained on earlier dates): 294 legs, 34 busts (NBA 26, NFL 7, NCAAF 1; yes 24, no 10), bust 11.6%, ROI −2.0%, AUC 0.603. Mean risk percentile 0.59 for busts vs 0.49 for hits.
- Model veto on Dec 26: top 5% risk caught 6/34 busts (18%), top 10% caught 7/34 (21%), top 20% caught 13/34 (38%). ROI kept −1.1% to −1.7% vs −2.0% for all. NBA-only top 5% caught 1/26.
- Rule checklist on Dec 26: yes side flagged 24/34 busts but 198 of 294 legs; long rest 26/34 but 251 legs; thin cushion 12/34; ask 0.80–0.85 9/34. High-catch rules flag most of the slate, so they are not selective.
- Dec 26 tickets: 36 tickets, win 8.3% vs implied 10.0%. 41 distinct bust legs caused 177 bust occurrences. 27 tickets lost by multiple legs, 6 by exactly one, 3 won. Model veto 20% saved 2 tickets (win 9.1% → 15.2%).
- Expanding OOS Dec 8–26: 3,247 legs, AUC 0.589 (hgb) / 0.615 (logit) / 0.606 (rf) vs ask 0.629. Veto ROI gains ≤ 0.7 pts.
- Postmortem root causes for Dec 26: variance 28, model-market disagreement 12, ref/goalie/pace 5.

## Recommendation for AFL-6

**AFL-6: same-player exposure caps plus ticket-structure economics on real Kalshi tickets, priced after the RFQ haircut.** Pregame bust models and vetoes did not beat the ask after correction. The only correlation clearing |t| ≥ 3 on both clusters is same-player co-bust, and ticket losses are driven by leg count and repeated player/game exposure.

1. Track A: max 1 leg per player (and keep-highest-ask-per-player) vs no cap, walk-forward by date, ticket-level date-clustered tests, RFQ haircut by multiplier band.
2. Track B: leg-count caps (≤ 5 / 8 / 12) × max 1 per game × max 1 per player; realized vs independence win rate, EV after haircut, legs retained; ≥ 30 tickets and ≥ 5 dates per cell.
3. Track C: pregame vs in-game placement as a pre-placement gate (in-game gap −0.044, t_game −3.01, t_date −3.70).
4. Track D: exclusion rules for ask 0.80–0.85, NBA PROT yes, and NBA PTS yes, walk-forward under the same bar.

NCAAB stays shadow-only; cutoff stays max_date ≤ 2026-12-26 unless Blaine extends it; 4 GB sandboxes; auto-delete. AFL-6 was not launched by this step.

## Files

- `/workspace/master-betting/research/agent37_fleet/outputs/afl5_kalshi_bust_prediction/summary.md`
- `/workspace/master-betting/research/agent37_fleet/outputs/afl5_kalshi_bust_prediction/summary.json`
- `/workspace/master-betting/research/agent37_fleet/outputs/afl5_kalshi_bust_prediction/candidates.json`
- `/workspace/master-betting/research/agent37_fleet/outputs/afl5_kalshi_bust_prediction/multiple_testing_ledger.csv`
- `/workspace/master-betting/research/agent37_fleet/outputs/afl5_kalshi_bust_prediction/multiple_testing_ledger.jsonl`
- Shard outputs: `/workspace/master-betting/research/agent37_fleet/outputs/afl5_kalshi_bust_prediction/shards/` (43 × `result.json`)
- Scripts: `jobs/afl5_build_inputs.py`, `jobs/afl5_worker.py`, `jobs/afl5_pair_date_cluster.py`, `jobs/afl5_aggregate.py`, `jobs/afl5_write_summary.py`
