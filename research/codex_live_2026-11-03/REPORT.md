Blaine: the live rebuild now models how a game can change, including the chance that a starter gets almost no more minutes. It also stops the two old Nov. 2 candidate generators from running their uncalibrated formulas. The replacement is `python3 -m research.live_snipe.rebuild_live`, which produces a review file and cannot place a bet.

The strongest historical result is a narrow rebound rule: **160/165 (97.0%)**, with a 95% lower bound of **93.1%**. That supports a 92% floor within this tested historical slice. It does not establish profitable current-season prices. The win model and threes still need work. Every family remains blocked from live admission in `evidence_policy.json`: the separate rule-validation window is too small and we lack synchronized current-season quote validation. No real bets were placed.

The starting result needs one correction. Exact Kalshi settlements for the four saved tickets give **57/66 = 86.4%**, versus the recorded model average **91.30%**: 4.9 percentage points of overconfidence. The original note said 55/66 and an 8-point gap; that reported baseline is preserved in `capture_audit.json`. LIVE1 went 14/16, LIVE2B 13/15, LIVE3A 12/14, and LIVE4M 18/21. All four still lost. There were only 48 distinct tickers, of which 41 won; repeated legs are not independent evidence.

**What changed and how it was checked.**

I retrieved 1,254 ESPN summaries, with play-by-play, through public read-only endpoints. Four were incomplete or missing adequate PBP and one was unparseable. The usable historical season has 603 training games, 296 calibration/validation games, and **335 untouched test games**. The 15 Nov. 2 games are a separate forensic replay.

The windows use Pacific calendar dates: train through Jan. 14; fit probability calibration Jan. 15–Feb. 7; validate the fixed candidate rules Feb. 8–28; test March 1–April 12, 2026. Player priors are frozen before the entire Pacific-date slate and use at most the preceding 12 games. An overlapping game's final cannot enter a live prediction. Model features use only the PBP prefix at the requested clock, identity/team, pregame starter designation, and earlier-game priors. Final scores, final minutes and final stats are labels only.

The score model learns an empirical distribution of remaining home/away points from score margin, time, possession pace, recent pace, scoring efficiency, period fouls, and starters still on court. Historical home/away futures are sampled together, preserving their dependence. Full-game totals and team totals use that distribution instead of projecting the current scoring pace unchanged. Future overtime is present in final labels; predictions made during overtime itself are unsupported and rejected.

The minutes model uses observed minutes, rotation share, recent minutes, on-court status, time on the bench, fouls, prior role, margin and remaining starters. Remaining stats integrate a shrunk per-minute rate over that minutes distribution, with count uncertainty. In late 20-point blowouts, benched starters actually played **0.16** more minutes; the model predicted **0.22**. About **97.0%** got no more than half a minute. That is the shutdown risk the old model missed.

The replay never treats ESPN's `active` flag as proof a player is on court. It tracks substitutions and checks for five players per team. It also prevents backward source clocks from counting an interval twice. Final-box reconciliation rejected labels for 1,381/26,998 players with material minutes mismatches and 153 with reconstructed counts above their finals. Missing/corrected events can still affect a retrospective replay. This is why fresh prospective snapshots are still necessary.

On the same fixed historical contracts, lower Brier scores mean better probability forecasts:

| Family | Recreated old heuristic | New calibrated model |
|---|---:|---:|
| Game winner | 0.0944 | 0.0958 |
| Game total | 0.0570 | 0.0445 |
| Team total | 0.0705 | 0.0517 |
| Player points | 0.0414 | 0.0362 |
| Player rebounds | 0.0465 | 0.0404 |
| Player assists | 0.0275 | 0.0242 |
| Player threes | 0.0590 | 0.0535 |

Totals, points, rebounds and assists improved. **The calibrated winner model did not improve overall.** The raw winner model was slightly better, but its calibration worsened the score; it is not promoted. The team-total baseline is a simple pace extrapolation, since the old live generator had no team-total model. These scores cover a fixed rung grid, including many unlikely contracts; the separate `old_80_97_same_contracts` comparison is in `model_comparison.csv`.

**Reliability in the requested 80–97% range.** Cells below are observed hit rates for forecasts in each bucket, with each game weighted equally. The CSV includes model means, row/game counts and game-block bootstrap intervals. Tiny buckets cannot establish reliability; a perfect bootstrap interval from a tiny all-win bucket is not a probability guarantee.

| Family | 80–85 | 85–90 | 90–92 | 92–95 | 95–97 |
|---|---:|---:|---:|---:|---:|
| Game winner | 87.2% | 94.4% | — | — | 94.3% |
| Game total | 82.4% | 90.0% | 92.4% | 93.6% | — |
| Team total | 81.1% | 88.4% | 91.8% | 94.9% | 97.3% |
| Player points | 83.4% | 83.6% | 83.8% | 89.1% | 92.8% |
| Player rebounds | 80.2% | 86.6% | 90.7% | 94.4% | 98.1% |
| Player assists | 79.4% | 85.5% | 88.0% | 93.5% | 100.0% (n=2) |
| Player threes | 71.9% | 82.1% | 100.0% (n=1) | 82.5% | — |

The full table is [test_reliability.csv](test_reliability.csv). Threes remain badly overconfident and are excluded from any recommendation. Points also remain overconfident in several high-probability buckets.

**The rules that were actually tested.**

The primary rule selects the first qualifying leg per family per game at eight fixed clocks: 12, 24, 30, 36, 40, 44, 46 and 47 elapsed minutes. Probability must be 92–97%. Props require a starter on court, fewer than four fouls, at least five prior games, fewer than 15 points of margin, at least three teammates designated as starters still on court, only one or two stats needed, and at least four minutes remaining. Game winners require the last 12 minutes; total/team-total candidates also exclude blowouts. This does not validate continuous scanning or arbitrary extra rungs.

| Family | Wins/games | Hit rate | 95% Wilson lower bound |
|---|---:|---:|---:|
| Game winner | 57/61 | 93.4% | 84.3% |
| Game total | 123/130 | 94.6% | 89.3% |
| Team total | 206/219 | 94.1% | 90.1% |
| Player points | 211/229 | 92.1% | 87.9% |
| Player rebounds | 160/165 | 97.0% | 93.1% |
| Player assists | 108/116 | 93.1% | 87.0% |
| Player threes | 7/8 | 87.5% | 52.9% |

Rebounds are the only primary rule whose final-test lower bound clears 92%. These are individual-family intervals, without an adjustment for comparing seven families. The earlier independent rule-validation window had only 56 qualifying rebound games, below the frozen 100-game certification minimum. I did not loosen that gate after seeing the final test. The other families' point estimates mostly clear 92%, but their uncertainty does not establish a 92% floor.

One additional pattern deserves prospective testing: a team leading by at least 15 with at most four minutes left won 176/176 test games (95% lower bound 97.9%). It also won 55/55 in the separate validation window. This was examined after the primary test, so it is explicitly exploratory, not a certified new rule. A +13 late-Q3 lead is outside that pattern.

For any future admission, the builder also requires independently timestamped state and ask no more than 15 seconds old, the exact date/matchup, a two-point price edge, and no more than a ten-point model/ask disagreement. It rejects missing evidence, benching/blowouts, availability flags and already-clinched lines. An ask is a price check; it never becomes a model input. A sixth foul is handled as a shutdown risk, consistent with [NBA Rule 3](https://official.nba.com/rule-no-3-players-substitutes-and-coaches/).

**Comparison with the actual saved asks.**

| Ticket | Losing leg | Old selected probability | Saved ask | Rebuilt probability |
|---|---|---:|---:|---:|
| LIVE1 | Jordan Goodwin 10+ PTS | 83.6% | 35.0% | 63.6% |
| LIVE1 | Nikola Jokic 10+ AST | 96.6% | 84.0% | — |
| LIVE2B | Bam Adebayo 10+ REB | 75.7% | 58.0% | 60.1% |
| LIVE2B | Pelle Larsson 4+ REB | 78.8% | 76.0% | 72.8% |
| LIVE3A | Total 256+ | 86.6% | 74.0% | 63.0% |
| LIVE3A | LAC wins | 90.3% | 83.0% | 84.2% |
| LIVE4M | Total 262+ | 73.3% | 51.0% | 46.7% |
| LIVE4M | LAC wins | 81.4% | 72.0% | 82.9% |
| LIVE4M | Pelle Larsson 4+ REB | 68.7% | 62.0% | 69.0% |

All of these rebuilt losing legs are below the 92% gate or have unavailable reconstruction. The two LAC winner estimates are around 83–84%, rather than treating the lead as settled. MIA–LAL finished at 255; the 256+/262+ forecasts now reflect the wider, slower blowout future.

Only game lines archived game time. For props, `rem` meant projected *player minutes*, so the inferred-clock figures above are diagnostics, not exact contemporaneous replays. Jokic's state could not be reconciled sufficiently and receives no replacement probability. None of the archived asks has an independent quote timestamp. Across the 55 reconstructable appearances, new Brier was **0.1125**, old **0.1019**, and saved ask **0.0925**: the new estimates did **not** beat either on this one slate. There is no demonstrated trading edge from that comparison. `nov2_comparison.csv` retains every appearance and its reconstruction quality.

**One leg per game and combo pricing.**

The combo option canonicalizes game identity across winner/total/prop series and permits one admitted leg per game. It reports an explicitly labeled independence estimate, plus the conservative bound `max(0, 1 - sum(1-p))`, and requires positive expected value even under that bound. The bound assumes the marginal probabilities are valid; it is not a confidence guarantee. Maker discounts and a 7% cost allowance are scenarios, not executable quotes. The search supports at most 12 simultaneously considered games.

The same-game table is descriptive rather than a fitted joint-pricing engine. For example, game total and team total had correlated outcomes in the held-out sample; multiplying marginal forecasts overstated their measured joint hit rate. Full pair counts are in `same_game_dependence.json`. No same-game stack is admitted by this builder.

The requested 22% versus 70–90% maker ratios are retained as pricing scenarios. They were not established by these four fills: their ratios against saved posted asks were about 83%, 113%, 100% and 83%, and the asks were not synchronized with every fill. A ratio over 100% is not evidence of arbitrage. No RFQ was sent to collect more quotes.

At 85 cents per leg, even 15 distinct games produce only **11.4x posted**, or **7.5x** under the 70% maker/7% cost scenario. A 250x safe one-leg-per-game ticket is generally infeasible on a single NBA slate. The default result for this evidence is **NO_BET_INFEASIBLE**; it does not pad the ticket or return a small combo as though it met your target. High leg hit rates also do not imply a high chance that a long parlay wins.

**Files, reproduction and remaining limits.**

The model is [state_model.py](../live_snipe/state_model.py), the review-only entrypoint is [rebuild_live.py](../live_snipe/rebuild_live.py), and the trained artifact is `model.joblib`. Both legacy Nov. 2 generators now stop immediately with a pointer to the replacement. Existing historical betting files and execution receipts were not rewritten. This does not activate a new server/UI model or authorize the historical placement scripts.

Team totals work through explicit team/threshold snapshot inputs. No native NBA team-total series or synchronized team-total asks were verified here. Spreads and NO/under-side contracts are not calibrated in this release and are rejected. Current-season role changes, injury news, restrictions and retrospective feed corrections still limit deployment; the Nov. 2 diagnostic priors came from the prior season.

Run from the repository root:

```bash
python3 research/codex_live_2026-11-03/fetch_history.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_live_2026-11-03/evaluate.py --extract
python3 research/codex_live_2026-11-03/audit_captures.py
python3 research/codex_live_2026-11-03/summarize.py
python3 -m research.live_snipe.rebuild_live --help
python3 -m pytest -q tests/test_live_state_model_20261103.py tests/test_live_snipe_dry_run.py
```

The fetch cache is immutable per game. Raw summaries and full prediction CSVs are retained locally; the compact state dataset, trained model, source hashes, reliability tables and audit outputs are committed. `artifact_manifest.json` records package versions and artifact hashes. Public sources are the [ESPN season index](https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/seasons/2026/types/2/events?limit=1000&page=1), [ESPN summary/PBP](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401909921), and [Kalshi exact-market settlement](https://api.elections.kalshi.com/trade-api/v2/markets/KXNBATOTAL-26NOV02MIALAL-256).

Validation: **25 tests passed**, including causal replay, UTC-midnight slate handling, batch-independent sampling, preserved joint score futures, zero-minute mass, market/date matching, settlement thresholds, freshness, blowout benching, legacy-generator retirement and one-game-per-combo limits. The actual trained artifact also passed an offline four-market CLI smoke run: zero admitted, no order capability. Its demo timestamps are explicitly synthetic, not live evidence. No pushes, bets, frozen-list/data-real-bet changes, deletions, server restarts or recorder restarts were performed.
