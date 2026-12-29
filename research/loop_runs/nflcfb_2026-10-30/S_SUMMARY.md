# Wave S — completed weekend football paper slate

Saturday entrypoint fixed; final board covers Oct31 CFB and Nov1/2 NFL. **Zero eligible picks: both model waves explicitly say NO GO.** Successful report generation does not mean football met the requested accuracy standard.

## Root cause

S_ROOT_CAUSE.md records the evidence. No named Saturday command existed before Oct28 (git 900bc9f and W5). The later wrapper only read an existing freeze for today's PT date: it never built Sunday/Monday inputs and returned 3 when Saturday's NFL freeze was missing. The read-only DB has no NFL snapshots for Oct23–27; checked repo logs contain no Oct24 failure trace. Owner memory of exhausted premium usage is a likely contributing external cause, unverifiable from repository logs.

## Fix and routine command

`python3 scripts/weekend_football_slate.py --cfb-date 2026-10-31 --nfl-dates 2026-11-01 2026-11-02 --dry-run`

Default `python3 scripts/weekend_football_slate.py` chooses upcoming Saturday CFB plus Sunday/Monday NFL in America/Los_Angeles, including Nov1 DST. The Saturday wrapper delegates without --date; explicit date/DB/tag behavior remains compatible. Exit 0 means written, including zero eligible legs; 3 means no games/inputs; 5 means invalid. --dry-run refreshes paper inputs, never execution.

Free ESPN schedules/injuries/game odds, city/state Open-Meteo proxies, Dabble NFL/CFB fixtures and targeted Kalshi full-game series are cached immutably under data/raw/weekend_football/ in ten-minute capture slots. Existing cached files are never re-downloaded. Saved DK quotes are read with mode=ro; none matched these dates. The newest fresh dated/versioned daily model export is selected; missing/stale (>20h or older predictor code) invokes the sport predictor. Injury gate, pregame gate, list_guard and shared picks.conflicting are called; at most one eligible leg/event. Explicit model research-only flags override admission. N/C gate files default closed. No shared source/routine edited.

Suggested Saturday 10 AM PT routine prompt (operator installs it):

> Run `python3 scripts/weekend_football_slate.py --dry-run` in `/workspace/master-betting`. Report the generated MD/JSON paths, game/eligible counts by sport and market, and blockers. Zero eligible NFL legs on Saturday is not a job failure. Only explicitly approved N/C market/family contracts with verified fresh prices, pregame status and injury evidence qualify. Everything else is research only. No bets/orders/RFQs, authenticated calls, paid APIs, existing list overwrites, or routine edits.

## Final slate

- data/lists/weekend_football_2026-10-31_v5.md
- data/lists/weekend_football_2026-10-31_v5.json

| Sport / PT dates | Schedule games | Posted prop sides | Posted game sides | Eligible |
|---|---:|---:|---:|---:|
| CFB / 2026-10-31 | 25 | 928 | 150 | 0 |
| NFL / 2026-11-01, 2026-11-02 | 13 | 3847 | 78 | 0 |

| Market | CFB research rows | NFL research rows | Eligible, both sports |
|---|---:|---:|---:|
| Moneyline | 50 | 26 | 0 |
| Spread | 50 | 26 | 0 |
| Total | 50 | 26 | 0 |
| Passing TDs | 100 | 52 | 0 |
| Passing yards | 88 | 282 | 0 |
| Receiving yards | 420 | 1742 | 0 |
| Receptions | 152 | 1005 | 0 |
| Rushing yards | 168 | 766 | 0 |

Total 5,003 research rows, zero eligible. Counts are posted sides, not independent observations; More/Less and venue duplicates are not extra evidence. Supported model probabilities exist for 2,754 NFL and 834 CFB research rows. Sources: Dabble, public Kalshi and ESPN-carried DraftKings game odds. CFB schedule count is the 25-game FBS scoreboard cohort; the separate CFB model export retains its broader 47-game research panel and labels.

Earlier NEW versions remain untouched. The unsuffixed initial smoke has an incorrect zero NFL game count from applying CFB groups=80 to NFL; it is superseded. v2–v4 are intermediate smoke/decoder reports. Use v5.

## Model results and decisions

S fitted no parameter and promoted no model. These are N/C results, not a new S evaluation. N remains an **uncertified current-recipe counterfactual** because Oct25 parity failed: favorable CIs cannot certify it. C uses a prior-mean baseline and pseudo/fixed strikes, with no posted-line history or certified serving-export calibration. Both use 5,000 paired whole-game bootstrap draws. ECE below is More for N, More/Less for C; both directions' full deciles are in N_RELIABILITY.csv and C_RELIABILITY.csv. S did not promote a top-N selector. Full 2025, 2026, fixed-line and feature results are in N_SUMMARY.md/C_SUMMARY.md.

| Market / evidence | n / games / PT dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before → after | Decision |
|---|---:|---|---|---|---|
| NFL Passing yards (real pooled) | 6 / 2 / 2 | +0.002500 [+0.001650, +0.004200] | +0.007350 [+0.006781, +0.008489] | 25.833% → 24.333% | NO GO; replay uncertified |
| NFL Receiving yards (real pooled) | 4679 / 197 / 50 | -0.000690 [-0.002599, +0.001236] | -0.001947 [-0.006087, +0.002280] | 6.825% → 7.049% | NO GO; replay uncertified |
| NFL Receptions (real pooled) | 2076 / 197 / 50 | -0.000182 [-0.000787, +0.000404] | -0.000451 [-0.001839, +0.000883] | 7.190% → 6.983% | NO GO; replay uncertified |
| NFL Rushing yards (real pooled) | 1799 / 195 / 50 | +0.000779 [-0.001215, +0.002770] | +0.002078 [-0.002407, +0.006651] | 10.392% → 10.468% | NO GO; replay uncertified |
| NFL 6+ targets (real pooled) | 14 / 2 / 2 | +0.000659 [-0.002251, +0.002842] | +0.001317 [-0.004624, +0.005772] | 14.182% → 13.798% | NO GO; replay uncertified |
| CFB Passing yards (2026 pseudo) | 1288 / 557 / 33 | +0.007464 [+0.000771, +0.013939] | +0.016262 [-0.000519, +0.032179] | 10.4320% → 7.6848%; 10.4320% → 7.6848% | NO GO |
| CFB Rushing yards (2026 pseudo) | 4820 / 566 / 33 | +0.009214 [+0.006322, +0.012232] | +0.019463 [+0.013145, +0.026038] | 5.1813% → 3.2777%; 5.1813% → 3.2777% | NO GO |
| CFB Receiving yards (2026 pseudo) | 6003 / 565 / 33 | +0.000958 [-0.000761, +0.002657] | +0.001979 [-0.001584, +0.005533] | 2.1206% → 1.7541%; 2.1206% → 1.7541% | NO GO |
| CFB Receptions (2026 pseudo) | 6003 / 565 / 33 | +0.002058 [+0.000124, +0.003937] | +0.004405 [+0.000377, +0.008339] | 2.7290% → 4.2714%; 2.7290% → 4.2714% | NO GO |
| CFB Passing TDs (2026 pseudo) | 1288 / 557 / 33 | +0.004081 [-0.000782, +0.008899] | +0.007879 [-0.002957, +0.018638] | 3.7606% → 3.7919%; 3.7606% → 3.7919% | NO GO |
| CFB Completions (2026 pseudo) | 1288 / 557 / 33 | +0.000000 [+0.000000, +0.000000] | +0.000000 [+0.000000, +0.000000] | 14.5693% → 14.5693%; 14.5693% → 14.5693% | NO GO |
| NFL Moneyline (game vs market) | 391 / 391 / 87 | -0.010593 [-0.019521, -0.001679] | -0.024349 [-0.044500, -0.004729] | 3.317% → 5.572% | NO GO |
| NFL Spread (game vs market) | 386 / 386 / 86 | -0.000778 [-0.002771, +0.001248] | -0.001559 [-0.005547, +0.002496] | 1.606% → 2.959% | NO GO |
| NFL Total (game vs market) | 393 / 393 / 87 | -0.001754 [-0.003948, +0.000478] | -0.003515 [-0.007909, +0.000955] | 1.921% → 6.264% | NO GO |
| CFB Spread (game vs market) | 559 / 559 / 32 | -0.013027 [-0.021251, -0.004975] | -0.027530 [-0.044549, -0.010822] | 4.8477% → 8.5844% | Market-only research |
| CFB Total (game vs market) | 566 / 566 / 33 | -0.005016 [-0.009011, -0.001028] | -0.010109 [-0.018168, -0.002048] | 2.3420% → 6.2003% | Market-only research |
| NFL passing TDs; both sports team totals | 0 / 0 / 0 certified | unavailable | unavailable | unavailable | No approved contract scorer |

NFL retains the incumbent: no certified joint pooled-score pass, incomplete archived parity, only two 2026 real-line games and missing historical publication timing. CFB rushing improves baseline losses but does not clear all selection/ECE/export checks; other CFB families also miss required tests. CFB exports explicitly say admitted_to_picks=false. Game lines fail or have uncertified quote timing. Neither sport has met the requested same-standard permission for weekend picks.

## Remaining limitations

Dabble multipliers are not standalone decimal odds. Without verified entry payout, break-even/gap stay unavailable and no Dabble leg is eligible. Kalshi YES requires exact >= semantics, matching team/ticker/date, supported prediction and positive price gap; approval/injury gates still apply. Saved DK quotes need <=20min freshness and explicit matching event IDs. Integer strikes abstain pending push handling. PMF and quantile decoding follows current serving semantics within exported support; quantile tails abstain. No assumed margin SD, copied market probability or invented -110 quote becomes Model %. Team-total modeling remains unavailable.

Issued form/role/rest/weather/injury inputs and selected columns are retained, distinguishing context from mean drivers. Nine schedule games lack verified weather locations; indoor games get no outdoor adjustment, city forecasts are labeled proxies. Current announced QB, true routes/snaps, complete injury/OL reports, timed historical weather/lines and verified itineraries remain incomplete. Friday/Saturday receipts cannot satisfy Sunday's same-PT-date shared injury gate: re-run with game-day evidence instead of relaxing it. Existing shared/live lists remain unchanged. N_SHARED_HOOK.diff is an unapplied proposal outside S ownership.

The five-minute waiter detected both summaries at 17:41 PT, before the 23:00 cutoff. Final v5 was built after both summaries and before the 23:30 hard stop. No orders, authenticated/paid calls, bets, DB writes, frozen-list rewrites, routine edits, process restarts/kills, commits or pushes.

## Validation

Baseline: 1663 passed, 1 skipped, 58 subtests passed (90.64s). Final full suite: 1708 passed, 1 skipped, 58 subtests passed (83.52s), S_tests_end.log. Own final tests: 22 passed. Coverage includes date/DST scheduling, Saturday routing/legacy compatibility, NFL query isolation, immutable versions, cache reuse, versioned forecast freshness, strike/serving decoder parity, Kalshi identity, positive-gap/closed gates and same-event conflict prevention. Final JSON verified: 25 CFB games, 13 NFL games, both wave summaries, zero eligible, 5,003 research rows. S_FILES_CHANGED.txt enumerates source, receipts, reports and S-invoked predictor outputs.
