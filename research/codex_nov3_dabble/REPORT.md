# Blaine — Tuesday November 3, 2026 Dabble

Built 2026-11-03T19:16:24.608299+00:00. Board refreshed 2026-11-03T19:15:40.084056+00:00 (12:15 PM PT). **Five legs with model-estimated edge; zero independently proven profitable legs.** Three goalie saves Less are the strongest cases. This is a selective five-pick Hedge, delivered for Blaine to enter; no bet was placed.

No NBA. No NHL SOG Less. Each player appears once; one leg per game, and only one points prop for Tampa Bay. All 11 NHL games and the two specified CFB games were checked. Games below are in start order, Pacific time.

## 4:00 PM PT — DAL @ WSH

| Player | Team | Stat | Line | Pick | Calibrated/shrunk estimate |
|---|---|---|---:|---|---:|
| Jake Oettinger | DAL | Goalie saves | 23.5 | Less | 63.6% |

## 4:00 PM PT — DET @ TB

| Player | Team | Stat | Line | Pick | Calibrated/shrunk estimate |
|---|---|---|---:|---|---:|
| Nikita Kucherov | TB | Points | 1.5 | Less | 60.5% |

## 4:00 PM PT — OHIO @ AKR

| Player | Team | Stat | Line | Pick | Calibrated/shrunk estimate |
|---|---|---|---:|---|---:|
| Riley Neer | OHIO | Receiving yards | 60.5 | Less | 60.7% |

## 4:00 PM PT — UTA @ TOR

| Player | Team | Stat | Line | Pick | Calibrated/shrunk estimate |
|---|---|---|---:|---|---:|
| Sergei Bobrovsky | TOR | Goalie saves | 28.5 | Less | 64.5% |

## 4:30 PM PT — EDM @ NJ

| Player | Team | Stat | Line | Pick | Calibrated/shrunk estimate |
|---|---|---|---:|---|---:|
| Tristan Jarry | EDM | Goalie saves | 27.5 | Less | 63.6% |

## Edge assessment

Five legs clear a 60% conservative probability floor, a 3 percentage point advantage over the paired Dabble no-vig sanity price, and the repository’s inferred standard-pick price band. Ranking uses our probability; market prices are checks only. McDavid points Less also cleared these checks, but Jarry has the higher probability in that game. I stopped at five rather than add weaker legs. The two 60%-range legs are less secure than the goalie core.

The three goalies are listed as confirmed starters on the [current RotoWire lineup page](https://www.rotowire.com/hockey/nhl-lineups.php). Oettinger has 176 career observations in the saved model, Jarry 119, and Bobrovsky 173; these are not six-game-only forecasts. Their saved expected saves are 19.67, 23.18 and 23.67 respectively. These forecasts remain research coverage models, not promoted production models. Neer has eight current-season observations and no saved prior-season history, so his uncertainty remains material. [Ohio’s dated official preview](https://ohiobobcats.com/news/2026/10/31/ohio-football-begins-midweek-maction-at-akron) supports his continuing receiving role, but does not establish a final active list. Kucherov appears on Tampa Bay’s first power-play unit; no injury listing was found in the captured page.

There is no verified entry-specific payout or forward positive-ROI certificate for these five picks. “Five estimated edges” does not mean five established betting advantages. Decimal feed prices establish the offered line/side, not the US entry payout; tap=null records that no app badge was verified. No payout multiplier was invented. All five games differ, reducing same-game dependence; cross-game independence is still an assumption.

## Calibration and reproducibility

NHL points use the saved production count PMF at the exact strike, then the saved model-only NHL Less Platt transformation, then 50% shrink toward the request’s 12/20=60% Dabble points Less prior. The result is capped at the raw selected-side probability. Other production skater sides shrink toward 50%. The supplied 80–90% overconfidence warning is therefore not ignored; no 80–90% claim survives into the slip.

Goalies and CFB use the existing sport-priors-v1 count/residual distributions at the exact captured line, including their frozen 2024 CDF calibration, followed by 50% shrink toward 50%. This final uncertainty discount is a conservative heuristic, not a newly validated calibrator. The displayed percentages are estimates, not confidence bounds. There is no fresh fit, backtest-driven uplift, market blend, or production promotion. Saved feature dates precede November 3. Exact offered strikes need forward validation; pooled historical calibration at other strikes is not proof at these lines.

The request’s graded history remains the selection prior: points Less 12/20; SOG Less 20/40 excluded; More 16/23 is not transferred indiscriminately to NHL/CFB; NFL TD Less 11/13 does not override the TD More-only rule. The operational tracker changed schema concurrently during this run, so the explicitly supplied 12/20 prior was held fixed.

## Why the attractive alternatives were cut

- Low-usage points Less: Ekman-Larsson, Helleson and Hoglander have high raw win probabilities but lopsided adjusted/shield prices. Their shrunk probability and unverified payout do not support padding the slip. Pettersson’s 0.224-point forecast sharply conflicts with the market and was excluded as unresolved input/role risk.
- Heavner passing Less: the official [Miami preview](https://miamiredhawks.com/news/2026/10/29/football-redhawks-put-win-streak-on-the-line-versus-buffalo-on-tuesday) expects his fifth start; the saved model includes three earlier backup appearances and misses relevant prior college history. The apparent 87.5% under is not reliable.
- Burch rushing Less, Gant rushing Less, Roggow passing Less and Burris receiving Less: recent production/role is materially above the saved mean. Burch’s last three rushing totals were 137/172/184; Roggow’s last three passing totals were 229/234/275. No low projection was accepted merely because it created a large apparent edge.
- Preston Bowman receiving Less also fails the recent-production check and has limited history. Other goalies, More props, assists and scoring props did not provide a better qualifying independent game. TD Less is excluded; unsupported TD models are recorded as unsupported.
- No moneyline, spread or game-total pick was fabricated: the captured Dabble fixtures supply player DFS props, and the tracker format grades player statistics.

## Payout sensitivity

Using only the saved five-pick standard Hedge table (10x all hit, 1.5x one miss, 0.4x two misses), conditional on all players participating:

| Further probability haircut | Independent all-hit chance | Illustrative net EV per $1 |
|---|---:|---:|
| 0% | 9.59% | +0.527 |
| 5% | 6.32% | +0.119 |
| 10% | 4.01% | -0.196 |

Actual entry EV is unknown. The saved table is an illustration, not a live quote. Five hits are only about a 9.6% independence estimate, even at the displayed probabilities; this is not a high-certainty parlay.

## Saved artifacts and checks

[Tracker manifest](../dabble_tracking/slips/2026-11-03_dabble.json), [candidate audit](candidates.json), [summary](summary.json), [price sanity capture](quote_sanity.json), [input hashes](input_hashes.json), [builder](build_slip.py). Public GET receipts and raw responses are in the timestamped capture directory named in the manifest. Existing data/dabble_board snapshots were stale; the refresh reused the repository GET/parser and wrote new evidence here, leaving existing data files alone. CFB competition/TD parsing extensions exist only inside this process.

The manifest follows grade_dabble_exec.py add’s schema. The CLI add command was not run because it can grade/write historical outputs. The legacy stat helper lacks CFB receiving mapping; [grade_slip.py](grade_slip.py) supplies that mapping only in memory and grades this slip into a new directory under this research run. Example after finals: `python3 research/codex_nov3_dabble/grade_slip.py --output-dir research/codex_nov3_dabble/graded_after_finals`. It never writes real_bets.

Validation checked exact fixture, market, side and strike against the fresh capture; ESPN event IDs, current date, PT ordering, player/team uniqueness, points-per-team, banned markets, finite probabilities, and saved forecast provenance. No service was restarted, no recorder was touched, nothing was deleted, and no push or bet placement was performed.
