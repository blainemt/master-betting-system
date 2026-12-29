# Nov 5 PT only — all three targets blocked

Selection snapshot: **2026-11-05 5:08:38 PM America/Los_Angeles**. No executable chosen ticket was produced. The required results are `chosen_T100.blocked.json`, `chosen_T250.blocked.json`, and `chosen_T500.blocked.json` in `research/live_snipe/nov5/today_only/`.

| Target | Intended minimum posted multiplier | Suggested MIN_MULT | Result |
|---|---:|---:|---|
| T100 | 142.86x; construction aimed for 150x | 100 | BLOCKED |
| T250 | 360x; construction aimed for 375x | 250 | BLOCKED |
| T500 | 720x; construction aimed for 750x | 500 | BLOCKED |

**The maximum feasible posted multiplier was only 15.85x** under the same-day, model, value, role, and weak dependence rules, even allowing multiple legs per physical game. One leg per game could reach at most 9.52x. These are exhaustive feasibility bounds from the captured candidate pool, not proposed below-target tickets or executable quotes. All nine target/cap solver attempts proved infeasible. No calibrated joint hit probability is available or claimed.

Every candidate's `tip_pt`, `local_start_date`, `start_utc`, and fresh ESPN schedule receipt are in `cands_eligible.json`. There are **no selected legs**. The complete eligible mix at the snapshot was **50 game lines and 3 player props**, across four physical games:

| Physical game | Every candidate's local start date/time | Eligible game lines | Eligible player props | Buffer expires PT |
|---|---|---:|---:|---|
| PENN @ ILL | 2026-11-05 5:30 PM PST | 5 Illinois spread rungs | 0 | 2026-11-05 5:10 PM |
| ORL @ PHX | 2026-11-05 6:00 PM PST | 20 total/team-total rungs | 0 | 2026-11-05 5:40 PM |
| NSH @ COL | 2026-11-05 6:30 PM PST | 0 | 3 points props | 2026-11-05 6:10 PM |
| MIA @ GSW | 2026-11-05 7:00 PM PST | 25 ML/spread/total/team-total rungs | 0 | 2026-11-05 6:40 PM |

PENN @ ILL met the buffer at the snapshot and expires at 5:10 PM PT. Its later expiry only reduces the already inadequate multiplier bound. Candidate eligibility is historical at the stated snapshot, not an ongoing authorization to use a stale pool.

Independent live schedule verification used ESPN scoreboard GETs, repeated immediately before selection: [NBA](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261105&limit=1000), [NHL](https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261105&limit=1000), [CBB](https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates=20261105&limit=1000&groups=50), [CFB](https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?dates=20261105&limit=1000&groups=50), and [NFL](https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=20261105&limit=1000). Only events with local start date exactly November 5, pregame state, and at least 20 minutes remaining were mapped into the market pool. The reused professional scorer additionally retains its stricter 25-minute initial gate; no professional fixture was between 20 and 25 minutes in this run.

BCU @ TTU (2026-11-05 6:00 PM PST) and CP @ ARIZ (2026-11-05 7:30 PM PST) were verified and their available game markets scored, but none passed all existing probability/value/liquidity gates. The full ESPN schedule also contained other later CBB fixtures; none added an eligible model-scored line. JAX @ BAL at 5:15 PM PT and every started/too-close CFB, NHL, or CBB game were excluded before market collection. No sport quotas were imposed.

**NBA player props:** all 493 available supported props across the two remaining games were model-scored (95 points, 112 rebounds, 89 assists, 120 threes, 77 PRA). None passed all gates. The low alt rungs commonly cost more than the existing model-only Platt probability; higher rungs commonly failed the existing 60% model floor. Other failures included unstable minutes, nonstarter depth roles, and model/market gaps over 15 percentage points requiring more evidence. Counts by family and reason are in `exclusion_summary.json`; reasons overlap and must not be summed as unique rejected markets. Current ESPN injury and team depth-chart GETs supplied the availability/role checks. No market price was substituted for `p`.

**NHL player props:** 42 NSH @ COL points props were scored, and these three passed at the snapshot. Each event starts **2026-11-05 6:30 PM PST**:

| Player/team | Prop | Our model p | Live YES ask |
|---|---|---:|---:|
| Roman Josi / NSH | 1+ points | 0.62981 | $0.55 |
| Steven Stamkos / NSH | 1+ points | 0.61691 | $0.55 |
| Filip Forsberg / NSH | 1+ points | 0.61298 | $0.61 |

NHL `p` uses the November 5 daily production exact YES distribution and existing model-only Platt transform. Role evidence reuses today's published power-play roles from the prior capture, with current ESPN injuries checked; it is not an official confirmed starting lineup. Other NHL points rungs failed price range, probability floor, value, role, or displayed-size checks. Three NHL series lacked a supported exact model; unsupported markets were excluded and counted. No remaining supported SOG series was available in the cross-category collection for NSH @ COL. These three teammates were **not stacked**: the available model has no joint player dependence evidence establishing weak correlation.

Game-line probabilities retain existing deflation: NBA/NHL use the lower of raw paired-residual model mass and its historical CDF correction; CBB uses the lower of existing raw, calibrated, and retained round-4 estimates where supported. These are speculative marginal estimates, not certified probabilities. Model/artifact hashes are retained without copying prediction dumps or modifying certificates.

Same-game game-market pairs were screened using paired team-score outcomes, admitting only absolute binary outcome correlation at most 0.20 and excluding duplicate-family rungs. The only passing pairs in this pool involved MIA @ GSW totals with GSW ML/spread; the minimum-price compatible pair had correlation about 0.01482. Other totals/team totals, alternate rungs, and teammate prop stacks could not supply honest weakly correlated additional legs. No joint hit chance was calculated.

The collection filter rejected **1,834 future-day associated events**, including **451 NFL events**, before their market GETs. `same_day_filter` and `future_day_rejected` are **event counts**, not invented counts of unseen markets. The live same-day pool contained 838 supported markets, of which 53 were eligible at the snapshot. Only eligible market rows, exclusion counts, small provenance receipts, and feasibility diagnostics were retained.

The authorization remains three new speculative tickets, **maximum $1.50 all-in each including fees**, **$4.50 extra total**, with the prior seven tickets untouched. Any later executable build must clear the requested **actual fill** multiplier and the all-in fee cap independently; posted multipliers cannot establish either. No placement command or RFQ was run. No portfolio/account endpoint, frozen list, `data/real_bets`, certificate, server, or recorder was modified. Commit locally only; never push.

Validation: `verify.py` checks every retained candidate's same-day date and snapshot buffer, exact model probability recomputation, source hashes, quote/value/role fields, all three blocked files, the feasibility bound, and the GET-only request ledger. See `verification.json`.
