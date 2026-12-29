# SENT to Strategy Lab (82-85) and Model Researcher (86-93) 2026-11-30 9:25 PM PT by parent (reworded, shortened; TEST cell recomputed). Priority true.
# OUTBOX 2026-11-30 Run 28 — coaching / fatigue alt-game-lines batch

**NOT SENT.** Parent verifies and sends. Do not place bets, do not hit Kalshi order endpoints, do not start daemons, do not run `research/cbb/prepare.py`, do not rewrite `data/cbb/*`, do not edit the builder or standing orders, do not use Nov 28-29 PT settlements to fit or choose a rule.

Paper / research only. Ideas: IDEA-2026-11-30-82 through IDEA-2026-11-30-93, logged under `## Run 28 coaching/fatigue alt-lines batch`. This is a different topic from "NCAAB alts are thin" (leave 69/71/79 as they are).

---

## Message 1 — Strategy Lab  (NOT SENT)

Subject: Run 28 — start with whether Kalshi NBA alt tails are even mis-shaped (IDEA-82, 83, then 84/85)

Strategy Lab —

Please take IDEA-2026-11-30-82, then 83, then 84 and 85, in that order. These are paper tests on NBA alt **game** lines (spread and total rungs), not props and not a new "NCAAB alts are thin" idea.

The counterargument to lead with: Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). If that shape is already right, coaching and fatigue that only shift the mean are already in the main number and will not show up as an alt-rung edge. The real question is whether the tail/shape assumption is wrong.

IDEA-82 is the cheapest, most decisive test: compare the scored NBA SPREAD/TOTAL ladder to a Gaussian (or frozen residual SD) around the main number, and print fee-adjusted hit-minus-ask by signed distance from that number. One look, 2026-10-21 through 2026-11-27 PT, exclude Nov 28-29 from the call, print date_min / date_max / n_days / n_games (n_days<14 is TOO SHORT). Use pick_log + game_results so you are not stuck on the 9-day rungs_scored TEST slice.

Do not treat the already-published TEST ask≥0.75 cell as this look. I recomputed it from rungs_scored.parquet: n=559 rungs, 27 games, PT 2026-11-09..11-22, n_days=9 (TOO SHORT), hit=0.806798 vs mean ask=0.868912. That is a high-price overprice, not a shape test.

IDEA-83 is the follow-up on that 75%+ overprice: is it just juice (ask + rounded 7% taker fee + 1¢), or is the fee-adjusted miss worse on far tails than on near-main rungs? Pre-declare the distance cuts. Same window. IDEA-59 already showed a fee-adjusted high-price loss on k_legs, but k_legs SPREAD/TOTAL are NFL-only and the NBA rows are props — do not use k_legs as the NBA alt-game set.

IDEA-84 / 85 are the first mechanism cuts, and only after 82/83: blowout-rest (trailing t_pull_when_leading × pregame P(|margin|≥15) from a frozen main-line / B0, not same-game margin) should overprice far favorite-cover alt spreads, and (pre-declared) overprice far Overs if garbage minutes play slower than a constant-effort total. If the Over sign flips, that is a loss for 85, not a new story. Same-game pull / garbage_secs / pace / margin are not features. The factor store ends 2026-10-20 and nba_box is missing 2026-10-21..11-10 — if the 2026-27 roll-forward is not leak-free, print the hole and restrict the look.

Do not re-run research/alt_factors_2026-11-30 F1-F4 as a bundle; use their feature definitions and score these cuts. Production R_prod for nba|game is still the ask (w=0.0). Paper only. One look each. No builder change.

Inventory, exact counts, and the other eight ideas are in research/ideas/IDEAS.md under Run 28 and in ideas.jsonl.

---

## Message 2 — Model Researcher  (NOT SENT)

Subject: Run 28 — coaching/fatigue features for alt game lines (start with blocked fouling, then 3-in-4 / minutes; do not rerun CBB travel on Nov 1-28)

Model Researcher —

Please take the feature and blocked-data side of Run 28 (IDEA-2026-11-30-91, 88, 89, 86, 90, 87, then NCAAB 92 and 93). Strategy Lab is on 82-85 (shape of the Kalshi NBA ladder first). Paper only.

Lead with the same counterargument: Kalshi alts are probably a main line plus a distribution assumption. Q-A (is it in the scores?) is not Q-B (is the alt rung mispriced after you condition on the main number?). Success is fee-adjusted hit-minus-ask on a single declared look, with IDEA-56 labels. Do not use Nov 28-29 PT settlements to fit or choose a rule. Do not re-run your F1-F4 bundle as a first look; these are sharper cuts against that store.

Start with IDEA-91 so nobody spends a week inventing late-game fouling: it is BLOCKED. There is no event-level clock/foul PBP on disk. t_fta_drawn, quirky half-FTA, and Q4 score jumps are not that mechanism. A documented blocked result is the right output. IDEA-87 (pace by lead/trail state) is the same hole; a lagged pbp_team secs_lead10 / secs_trail10 proxy may be run only if labeled PROXY and not promoted as the mechanism.

Then IDEA-88: NBA 3-in-4 versus alt-total tails, not a raw B2B or travel re-slice. three_in_four is in team_games.pkl (1,937 of 7,390 team-rows, 26.2%, dates 2023-10-24..2026-10-20). Build 2026-27 flags from the schedule (game_results has 284 NBA games 2026-10-21..11-29). Pre-declared direction: far Overs overpriced. Opposite sign is a loss.

IDEA-89: leak-free min_last7 of likely starters (column exists in player_features.pkl through 2026-10-20). Do not impute the nba_box gap 2026-10-21..11-10. If the joinable 2026-27 set has n_days<14, label TOO SHORT and stop. This is not IDEA-51 and not the NS1 0/38 prop tests.

IDEA-86: trailing t_pace residual versus the Kalshi main total, then alt-total rungs. A raw pace-scoring correlation is not an edge.

IDEA-90: injury-return restrictions. Historical Q-A only, using player_days_since in player_features (through 2026-10-20; share ≥7 among played rows is 7.90%). 2026-27 Q-B is blocked: data/raw/nba_injury_pdf has only ARCHIVED_TO_DRIVE.md. Do not treat k_legs.injury or proj_min as a game-line return feed.

NCAAB, second, and only the new rest/coaching pieces:
- IDEA-92: 3-in-X versus Kalshi alt totals/spreads on the already-preregistered sealed T0 / R383-custody window. Do not rerun travel or B2B on Nov 1-28 — that residual already lost (margin RMSE 15.13→15.04, total 18.01→18.03 slightly worse; model-minus-ask Brier worse than frozen v2). Nov 1-28 is at most a labeled descriptive table. T0 n_ask=0 is NON-EVIDENCE. Do not run prepare.py or rewrite data/cbb.
- IDEA-93: try to build a leak-free trailing CBB pull-when-leading / bench-in-blowout rate from historical player boxes. If the files are not there without running prepare.py, report blocked/missing. There is no CBB equivalent of t_pull_when_leading in the NBA factor store. Shared data/cbb/games.parquet is still stale (212 2027 post rows). This is not a thin-alts idea.

k_legs is not the NBA alt-game set (its SPREAD/TOTAL legs are NFL only). Production nba|game R_prod is still the ask (w=0.0). One look each. No production change.

Full inventory and idea text: research/ideas/IDEAS.md Run 28, and ideas.jsonl starting at IDEA-2026-11-30-82.
