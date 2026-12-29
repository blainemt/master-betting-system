> **READ FIRST (all bots):** open [`BLAINE_STANDING_ORDERS.md`](BLAINE_STANDING_ORDERS.md) section "Never forget" (top of file), then [`research/memory/READ_FIRST.md`](research/memory/READ_FIRST.md). Blaine's standing orders override anything below.

Operator guide: [Daily loop and operator runbook](docs/RUNBOOK.md#daily-loop) — startup, freezes, grading, evidence pages, and safety boundaries. See [implemented and deferred scope](docs/PRODUCT_BRIEF.md#implemented-vs-deferred-daily-use). [Philosophy completeness checklist](research/loop_runs/product_complete_wave3_2026-10-28/PRODUCT_COMPLETE_CHECKLIST.md) records paper capabilities and remaining evidence gates.

# Master Betting Analytics (MLB · NFL · NBA · NHL)
An analytics and tracking tool only. It does not place bets, trade, or handle payments. It needs only the Python 3 standard library.

## Run
    python3 app.py      # http://localhost:8787
Optional env vars: `PORT`, `ODDS_API_KEY`, `DAILY_EXPOSURE_DOLLARS` (default 50; you can also change it in the UI, which is saved in the DB),
`ODDS_API_TTL_SEC` (1800), `KALSHI_TTL_SEC` (600), `PROPS_TTL_SEC` (1800), `PROPS_DFS` (1; use 0 for US sportsbook-only props), `MB_DB`, `MB_ITERATION_DIR` (defaults to `data/iteration`).

## Sources
- **Kalshi** (shown first): public read-only market data at `api.elections.kalshi.com/trade-api/v2/events?series_ticker=KX{LG}{GAME|TOTAL|SPREAD}`. No auth is used and nothing is traded. YES/NO ask prices are converted to implied probability and American odds (estimated taker fees are included). Markets are matched to ESPN games by the ET date in the ticker and team names.
- **ESPN** public scoreboard: games, scores, and DraftKings lines. Box scores (summary endpoint) are used to grade props.
- **The Odds API** (if a key is set): `/odds` for each league with h2h, spreads, and totals in the US region. It is cached for 30 minutes (persisted in the DB, so restarts don't spend credits). Refresh still enforces a 15-minute minimum. That is about 3 credits per league per fetch. Player props use the per-event endpoint and **only load when you click a button** on a game's Props page (about 6–8 credits per game with default US + DFS regions, cached 30 minutes; `PROPS_DFS=0` halves this estimate). The event-id lookup uses the free `/events` endpoint. The API key is never stored in receipts.
- **Dabble** lines may arrive through The Odds API DFS region (`dabble_us_dfs`); coverage is not guaranteed. DFS prices never enter the sportsbook consensus. Inline Dabble line entry and board paste remain available. You log actual wagers by hand on each game's Props page: player, stat, line, More/Less, $ allocated, optional payout multiplier, and notes.

## Rules kept from MLBBM
- Every fetch is saved as a receipt (URL without the key, UTC time, sha256, size).
- A line is tagged "qualified" only when it has an event id, a book, both sides, a pregame timestamp, and a receipt. Otherwise it is research-only.
- Decisions are idempotent and keep correction lineage. The daily $ exposure check runs before anything is saved, and accepts are blocked once the game starts.
- Game results are auto-graded from final scores. Props are graded from ESPN box scores for NBA PTS/REB/AST/3PT, NHL G/A/points/SOG, NFL pass/rush/rec yds and receptions, and MLB hits/K. You can override any result manually.
- P/L is in dollars. Dabble P/L needs a payout multiplier.
- CLV compares against the same book's last pregame quote. Dabble picks are compared with the sportsbook no-vig probability for the same player, stat, and line.

## UI (v2)
- Server-rendered HTML plus `static/app.css` and `static/app.js` (vanilla JS, no build step, no CDN). It still runs with python3 alone.
- Games use a sportsbook-style grid (Spread / Moneyline / Total) showing the best price with its book (★), a no-vig % chip, and a green edge chip when the best pregame price beats the no-vig consensus. The Kalshi strip is highlighted in purple. Data badges read "Verified line" or "Incomplete data", with a tooltip naming what is missing. Receipts and hashes are hidden behind "More lines → Show technical details".
- Bet slip (slide-over on desktop, bottom sheet on mobile, saved in localStorage) logs singles, parlays, and Dabble multi-pick entries via `POST /slip`. Combined odds are auto-computed and editable. A Dabble payout multiplier field appears for Dabble entries. The slip shows fair probability (product of the no-vig leg probabilities), implied edge, and a same-game correlation warning. Leg prices are always re-read from stored quotes on the server.
- Parlays are graded leg by leg: any loss is a loss, any pending leg leaves it pending, push legs drop out (sportsbook odds are reduced proportionally), and all wins is a win. A parlay counts as one stake toward exposure on the date of its earliest leg.
- Ledger dashboard shows P/L $, win rate, ROI, open picks, a cumulative P/L chart (SVG), and league/source filters.
- Model hook: register `MODELS["nba"] = fn(event, market, selection, line, player) -> prob` in app.py. Model chips and slip probabilities appear automatically, and `model_prob` is stored on decisions and parlay legs.
- Dev helper: `#pick=0,3` in the URL adds the Nth visible price buttons to the slip (used for screenshots).

## Models (testing only — no profitability claims)
- `models/` holds the stdlib runtimes plus offline training scripts (numpy is used only for training). Retrain with: `python3 models/fetch_data.py nhl nba && python3 models/nhl.py && python3 models/nfl.py && python3 models/nba.py`. That writes `*_coefficients.json` and `backtest_*.json`, which the **Model Lab** (`/lab`) reads.
- NHL SOG: Poisson regression (NHL API boxscores), compared against Blaine's shrunk last-10 baseline. NFL: Blaine's fixed WR 6+ targets model, plus ridge models for WR receptions/yards and QB pass yards (nflverse data). NBA: minutes × shrunk per-minute rate, with a negative binomial distribution (ESPN box scores).
- Scheduler (a background thread; `SCHEDULER=0` disables it): ESPN + Kalshi snapshots every 20 min. Odds API game lines: one daily pass per league that has games in the next 30h, plus one pre-start pass if month-to-date spend is under the 330/month pace. Hard caps: `ODDS_API_MONTH_CAP`=380, `ODDS_API_DAY_CAP`=24, and nothing is spent once fewer than 100 credits remain. Page loads never spend credits. Data refreshes daily (NHL boxscores, NBA box scores, nflverse CSVs).
- Forecasts lock automatically 150 min before start (or at the first scheduler tick inside that window), are stored in `forecasts`, and are graded from ESPN box scores after the game. Players with no box-score line are voided (DNP). Blaine's frozen NFL study files in `data/studies/` are imported as locked forecasts and graded from nflverse.
- Data credits: NHL public API, ESPN public endpoints, nflverse (CC-BY), Kalshi public market data. MoneyPuck was not used.

## Top Picks (`/picks`)
- **🎯 Picks**, second in the navigation, ranks stored game and player-prop candidates for today or tomorrow in Pacific time. NFL/NBA/NHL filters use model forecasts; MLB has stored game lines but no model. Nothing on this page fetches The Odds API.
- Props use a pasted Dabble line first, then a captured book line. No-line projections live only in a collapsed, unplayable table; tiny projections/exposure and extreme final probabilities are excluded. Paired power consensus uses promoted shrink and log-odds model weights from the iteration registry, preferring sport/market parameters. Insufficient-data fallback (.85 shrink, .35 props/.15 games) is explicitly labeled unvalidated. Different pasted lines use model-distribution interpolation; unpaired book markets remain incomplete. The sortable table shows sportsbook consensus and evidence, model/final probabilities, confidence, target-venue break-even, absolute edge in points and relative edge (`final / break-even - 1`). Default relative-edge filter is 8%, selectable as 0/4/8/15%; an optional model-agreement filter is available. Default targets are Dabble for props, then Kalshi/Bovada for games. Relative edges above 15% carry a verification flag; latest recorded Out/Doubtful/Questionable injury status excludes the leg with its reason. Missing injury records keep the verification tag. Confidence combines predictive uncertainty, sample size, book agreement/dispersion, model-market disagreement and data completeness; a tooltip explains the heuristic components.
- **Paste Dabble board** accepts `LeBron James, points, 24.5` or `Player | stat | line`, including pts/reb/ast/3pm/sog/rec/rec yds/pass yds/rush yds/targets. Names match normalized model predictions for the selected date/league. Matched lines persist in `dabble_lines`; malformed or unmatched lines are reported.
- **Dabble size recommendation** compares every All-In 2–12 and Hedge 3–16 by expected log growth at stake (default $5) / bankroll (default $500), with a $50,000 payout cap per tier. Feasible legs sort by relative edge, then final probability, and obey two-team, unique-player, max-three-per-game (`PICKS_MAX_PER_GAME`) and no QB/own-receiver overs rules. Joint simulations use 4,000 draws for comparison and 20,000 for the selected ticket, cached in memory. Select 16H explicitly for the <= $5 lottery-style view. With too few strong legs, play fewer rather than pad; missing lines produce an empty state.
- **Kalshi/Bovada LOCK (2–3), CORE (3–6), MOONSHOT (12–16)** use real stored single-leg prices. Their product is a hypothetical combination price; same-game book pricing and actual Kalshi combination quotes may differ. Kalshi single-leg prices already include the estimated taker fee.
- Ticket cards show all-hit probability, full hit distribution and payouts, gross expected payout at the chosen stake, net EV per $1, return/profit probabilities, and independent comparisons. Rare top payouts make Monte Carlo EV noisy. At independent 55% accuracy, the verified 16-pick Hedge returns about **$1.583 gross per $1**, or **+$0.583 net EV**; this accuracy is not established. Independence break-even is about 52.9% per leg.
- **Add ticket to slip** reuses the existing localStorage slip (Dabble legs retain `kind: "dabble"`). **Lock ticket as forecast** recomputes probabilities from stored inputs and saves the legs to `tickets`. Scheduler `tick()` grades completed games and supported box-score stats; missing box data remains pending, integer-line pushes reduce leg count, and adjusted Dabble payouts can need review. Locks are forecasts, not wagers. No-line projections cannot be locked. Stake is preserved for capped forecast grading.
- `/picks?view=edges` sorts model-vs-line discrepancies by absolute magnitude and displays same-book price/line movement, paired no-vig changes, and opening-to-closing CLV at the same line after final. Game cards show a moved chip at two percentage points and prominent Kalshi/Bovada rows.
- Rollover simulations illustrate that rolling LOCK tickets forward changes variance, not edge. They assume independence across tickets and can lose the entire rolling balance.

## v2 Model Lab
`/lab` reads available `models/v2/{nhl,nfl,nba,games}/results.json` with no training dependencies. Each market lists families, CV log loss/Brier, holdout log loss, baseline comparison CIs, chosen family, runtime SHIPPED status, and recorded leakage checks. Game markets include blend analysis and historical betting simulations (bets, ROI, drawdown and CIs). Results are retrospective, not proof of a tradable edge; game prediction model metadata is independent of the prop runtime SHIPPED rule. Existing v1 cards remain in a collapsed details panel.

Verification: `MB_DB=/tmp/mb_edge.db SCHEDULER=0 python3 -m unittest discover -s tests` after `cp data/master.db /tmp/mb_edge.db`. The route tests exercise real HTTP handlers without binding a socket, for restricted CI environments. For sandbox smoke tests, copy `data/master.db` to `/tmp/mb_fix.db`, set `MB_DB=/tmp/mb_fix.db SCHEDULER=0`, and invoke `H.do_GET()` with an in-memory response stream; no socket is needed. Leave port 8787 untouched.

Kalshi refreshes now retain nullable spread/volume and flag wide (>=5¢) or thin
(<100 volume) quotes. Prefer resting limit orders on liquid rungs; prices include
estimated taker fees. News status changes from ESPN NBA/NHL/NFL injuries are
polled at most every 15 minutes by the scheduler and shown in Edges and Model Lab
with first-observed UTC timestamps and fetch receipts.

Limitations: heuristic selection and assumed correlations, noisy rare-jackpot
simulation, uncalibrated models/shrinkage, missing exposure metadata, and ESPN
observation times rather than official publication/goalie/inactive feeds. News-to-
price latency and aggregate caps across identical external lineups are not measured.


## Immutable observations and learning loop
Every rendered leg and suggested ticket is recorded in `pick_log` / `ticket_log`,
with daily refresh deduplication. SQLite triggers protect pick-time fields and
reject deletes; later grading and closing fields can be filled. These are shown
forecasts, not evidence of a wager. The scheduler captures a same-line sportsbook
consensus close for logged events during the first 30 minutes after start using
stored pre-start quotes only. Missing closing quotes remain unresolved.

Run the non-interactive, stdlib learning loop from the project root:

```sh
python3 models/iterate.py
```

It also runs once per day after 6 a.m. Pacific in the scheduler. It grades pending
observations/tickets and existing forecasts, reports log loss, Brier, reliability,
CLV, hit rates by market/league/probability/edge bucket, and ticket payouts versus
expectation. `data/iteration/registry.json` stores promoted prop/game and sport/market shrink and
model weights. Sparse groups retain visibly labeled unvalidated defaults; market-only w=0 remains eligible.
Fit uses the first 75% of graded leg-day observations by time, evaluates the last
25%, and preserves timestamp boundaries. A changed market type needs at least
200 evaluation outcomes and lower out-of-sample log loss before promotion.
Otherwise the report says `insufficient data, kept vX` or no improvement.
`latest.json`, `latest.md`, and `CHANGELOG.md` preserve the report and decisions;
`/lab` shows the summary. v2 family numbers/CIs use four decimals, leakage checks
use tooltip chips, and each market has a plain-English holdout verdict.

Limitations: DFS coverage is intermittent; changed-line probabilities need an
available fitted distribution (otherwise incomplete). Dabble break-even assumes
independent equal-probability picks and the standard uncapped payout table;
ticket EV/growth applies the stake-specific cap and assumed correlations. Kalshi
uses exact stored ask plus estimated fee when available, with a rounded American
price fallback for old quotes; combination prices remain hypothetical. Bovada
same-game combinations require actual SGP pricing. Injury absence is not health
confirmation. Closing capture needs a scheduler tick in its 30-minute window and
same-line paired quotes. Calibration uses observed, selected legs, not a randomized
sample; the time holdout is a promotion guard, not proof of profitability.

## Manual cappers and angle research

`/cappers` (linked from Models) accepts a single pick or pipe-separated bulk lines:
`capper | league | player or team | market | over/under/home/away | line | price | posted time`.
Use timezone-qualified posted times and American prices. Event matching is
conservative; unresolved observations remain pending and can be linked to an
event on the page. `tick()` uses the existing event/box grader. The scoreboard
shows graded n, hit rate, posted-price stake-weighted ROI (including pushes in
settled risk), same-line paired pregame CLV, and selected-side log loss when a
probability is supplied. Missing prices/closes/probabilities remain unavailable.
No scraping or automatic trust designation is implemented.

Offline discovery, frozen holdout guards, empirical dependence estimates and
v4 distribution corrections are documented in `models/angles/README.md`.
`research/MODEL_SCOREBOARD.md` summarizes retained results and data gaps. The
runtime loads `data/correlations.json` per league, falling back per missing pair
to prior defaults. Historical correlation samples use pre-angle chosen models.

## P0 independent-model review (2026-10-20)

The [scoreboard](research/MODEL_SCOREBOARD.md) reports final CV selections, reused
holdout diagnostics and 2026 live results. NBA evaluates half-life-10 EWMA and
minutes × rate, including joint PRA; NHL compares shrunk SOG rate × L5 TOI with
train-fitted NB2 and opponent/rest ablations. NFL independent fits remove DvP and
sportsbook inputs and compare pass-attempt-share opportunity challengers.
Inferred target-game NBA absences and unverified NHL goalie inputs are excluded.

Frozen NFL v4 passes the 2026 live point-loss comparison, but its DvP/market-feature
ancestry is excluded from the selected independent deployment. An `unconfirmed`
flag at market or chosen-family level blocks runtime shipping. All forecasts remain
paper-only: historical publication provenance and executable-line superiority
are unproven. See [P0 status and remaining evidence gates](docs/P0_STATUS.md) and
the [free keyless feed integration plan](docs/FREE_ODDS_PLAN.md).

Offline verification (no sockets):
```sh
cp data/master.db /tmp/mb_p0.db
MB_DB=/tmp/mb_p0.db SCHEDULER=0 python3 -m unittest discover -s tests
```
Daily predictions are regenerated with each league's `predict_daily.py --date`;
P0 selected artifacts are under `models/v2/<league>/artifacts/p0/`. The append-only
forecast snapshot ledger is `data/predictions/p0_ledger.db`; unknown provenance
stays unknown. `models/v2/market/p0_train.py <league>` freezes CV selection before
diagnostic holdout/live evaluation; audits and distribution ablations are separate.

## Free-first game-line policy
Kalshi is the supported primary free exchange feed; existing ESPN dated scoreboards
supply reported-book game lines (currently DraftKings), with receipts and original
book names. ESPN is undocumented and its terms restrict automated extraction: this
is existing prototype collection, not a claim of licensed recurring use. The audit
establishes no permission-cleared free prop feed; Bovada/DK/FD/Pinnacle/Dabble/
Underdog adapters are disabled by default and require explicit DIRECT_FEEDS opt-in subject to applicable terms. Anonymous HTTP
success alone is insufficient. Dabble paste and stored prop quotes remain usable;
Load props is an explicit on-demand Odds API action.

`ODDS_API_AUTO=fallback` (default) skips scheduled paid game-line passes when every
pregame game in the next 30 hours has fresh complementary ML/spread/total quotes
from ESPN/Kalshi. Quotes must share book, receipt and matching thresholds, and be
no older than two scheduler intervals. Missing coverage permits the existing
budget/cadence-guarded league pass (the API request still covers the entire league).
`on` restores the previous automatic policy; `off` disables automatic and manual
game-line passes. Explicit manual refresh bypasses the coverage test, but retains
budgets and cadence. Props remain on-demand and are not governed by this game-line
setting. No free props, broad sportsbook panel, uptime or executable combo-price
coverage is promised. Freshness here means capture time, not publication time.

Live verification on 2026-10-21 UTC: one NBA ESPN scoreboard request for 20261021
with limit=1 and one Kalshi markets request with limit=1 both returned HTTP 200.
No Odds API request was made for this change.

## Optional direct prop feeds
Startup reads `config.env` beside `app.py` as `KEY=VALUE` defaults (blank lines
and full-line `#` comments allowed). Existing process variables win. This tracked
file and `config.env.example` must contain only nonsecret settings; provide all
credentials through the process environment. The approved local config enables
direct feeds with `DIRECT_FEEDS=on`.
`feeds/` contains stdlib urllib adapters for Bovada coupon JSON, DraftKings
sportscontent, FanDuel, Pinnacle guest, Dabble US and Underdog v1. These are
**undocumented sportsbook/DFS endpoints with terms and licensing risk**; anonymous
access does not grant collection or redistribution permission. See
[the endpoint audit](research/FREE_ODDS_SOURCES.md). They are **off by default**.
Enable explicitly with `DIRECT_FEEDS=on`, or a comma-separated host allowlist, e.g.
`DIRECT_FEEDS=api.dabble.com,guest.api.arcadia.pinnacle.com`. Model Lab's data
card has persistent per-feed switches and last-success/error/block status; a
switch cannot override the environment allowlist. `SCHEDULER=0` prevents polling.
Snapshots run only for NBA/NHL/NFL with stored games in the next 30 hours:
every 30 minutes within three hours of start, otherwise every three hours.
Requests use an identifying User-Agent, a persistent response cache, at least
one second between starts per host, exponential retry backoff, and six-hour
host suspension on HTTP 403/429. Endpoint schema/availability can change;
unsupported markets and unmatched events are skipped. Receipts contain public
URLs without keys. Tests use saved samples and mocked transport only.

Dabble displayed thresholds are stored as `Dabble` quotes, excluded from no-vig
consensus, and automatically used on Picks with `Dabble line (auto)` plus the
existing distribution interpolation. Manual per-leg entry/paste takes priority.
Confidence is a High/Medium/Low **heuristic uncertainty** label, with a tooltip
covering predictive spread relative to the line, history sample/cold start,
agreeing books and no-vig dispersion, model-market disagreement and missing
inputs. It is not a calibrated interval or a profitability claim.

## Prospective pregame snapshot recorder

`python3 -m recorder.run --loop` wakes each minute and captures NFL/NBA/NHL at
T−6h, T−2h, T−60m, T−15m and T−3m. Missed slots catch up only before start;
actual capture timestamps, rather than slot names, govern lab eligibility.
A daily injury sweep becomes due at 08:00 America/Los_Angeles (DST aware).
`--once` processes due work; `--force-now` immediately captures today's and
tomorrow's available pregame events. Event discovery uses ESPN and falls back
to read-only cached ESPN identities when discovery fails.

Evidence goes exclusively to `MB_SNAPSHOT_DB` (default `data/snapshots.db`).
Every table rejects UPDATE/DELETE; content-and-slot hashes deduplicate repeated
captures. Runs append terminal per-source statuses rather than updating rows.
Raw payloads are zlib compressed with SHA256 receipts. Keep the DB, WAL and SHM
files together when copying a live database, or use SQLite's backup API.

Public sources: ESPN scoreboard/odds, summary starter flags and injuries;
Kalshi GAME/SPREAD/TOTAL; every direct feed enabled through `DIRECT_FEEDS`
(including Dabble's competition discovery); NBA official injury PDFs and CDN
boxscores; NFL official injury tables; NHL gamecenter; DailyFaceoff's structured
starting-goalie page. Existing direct-feed prop parsers and identity helpers are
reused. Unsupported game contracts or missing starter/confirmation fields are
not inferred. Native Kalshi ids retain unmatched contracts without guessing an
ESPN join or game start. Raw evidence is retained when a parser cannot extract
rows. NBA PDF text extraction uses an existing `pdftotext`, if available; no
packages are installed. A goalie listed without explicit confirmation remains
unknown. Backup evidence uses the most frequent previously confirmed starter
only after five distinct prior games; until then backup is missing.
The recorder never reads `ODDS_API_KEY` or calls The Odds API. HTTP requests
identify the recorder, respect robots rules, space starts ≥2 seconds per host,
use 12-second timeouts and bounded retries/backoff, and cap a run at 160 requests.
Robots access failures are reported as failures, without bypassing restrictions.

The app starts and supervises the recorder child (`RECORDER=0` disables it;
unittest runs skip it). The child holds an exclusive nonblocking fcntl lock at
`<db>.lock` for its lifetime, shared by manual/external launchers. On this box
there is no systemd/cron: invoke `scripts/ensure_running.sh` manually or from the
box's external startup hook. It idempotently starts an app when :8787 is absent
and a recorder when its lock is free, using nohup and `data/logs/{app,recorder}.log`.
It installs no service or packages. The app supervises recorder exits; the shell
script itself is a launcher, not a reboot scheduler. `RECORDER=0` also disables
its recorder launch. Tests and verification need not start the app or bind ports.

`models.lab.snapshots` builds late injury/vacated prior-stat usage share, line
movement (same source/contract), goalie confirmation, backup starter, lineup
changes, and absolute-spread clues from strictly pre-start evidence. Usage needs
an observed roster and ≥80% prior graded roster coverage (minimum five players);
it does not use this game's realized minutes. Missing context stays missing.
Each league/market/clue needs 300 distinct resolved event/player/market outcomes;
below that it reports `insufficient N: x/300`. Eligible prospective clues use
expanding chronological folds and the lab's ridge correction/metrics, enter the
same global BH family, then face a later confirmation period. Their probability
comparison uses the same training-residual Gaussian calibration on both sides;
no snapshot clue automatically changes runtime projections. Daily iteration
prints snapshot readiness. Run `python3 -m unittest discover -s tests` offline.

Operator instructions: [opt-in recurring supervisor](docs/RUNBOOK.md#optional-recurring-supervisor) and [Dabble capture → Props50](docs/RUNBOOK.md#populate-dabble-quotes-for-props50). The example installs no cron or service.
