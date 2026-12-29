"""Build Wave S's own completion receipts from read-only wave summaries and v5."""
import json
from pathlib import Path
R=Path('research/loop_runs/nflcfb_2026-10-30')
d=json.loads(Path('data/lists/weekend_football_2026-10-31_v5.json').read_text())
n=(R/'N_SUMMARY.md').read_text();c=(R/'C_SUMMARY.md').read_text()
labels={'player_pass_yds':'Passing yards','player_rush_yds':'Rushing yards','player_reception_yds':'Receiving yards','player_receptions':'Receptions','player_pass_tds':'Passing TDs','player_pass_completions':'Passing completions','targets6':'6+ targets','h2h':'Moneyline','spreads':'Spread','totals':'Total','margin':'Spread','total':'Total','ML':'Moneyline','SPREAD':'Spread','TOTAL':'Total'}
metrics=[]
def add(line,sport,kind,decision):
 cells=[s.strip() for s in line.strip('|').split('|')]
 name=cells[0].split(' / ')[0]
 metrics.append('| '+sport+' '+labels.get(name,name)+' ('+kind+') | '+' | '.join(cells[1:5])+' | '+decision+' |')
for line in n.split('## Available full bundle — pseudo lines')[0].splitlines():
 if '/ pooled2025_2026 |' in line: add(line,'NFL','real pooled','NO GO; replay uncertified')
for line in c.split('Game-line results compare')[0].splitlines():
 if '/ 2026 / pseudo |' in line: add(line,'CFB','2026 pseudo','NO GO')
for line in n.splitlines():
 if '/ pooled |' in line: add(line,'NFL','game vs market','NO GO')
for line in c.splitlines():
 if '/ 2026 |' in line: add(line,'CFB','game vs market','Market-only research')
metrics.append('| NFL passing TDs; both sports team totals | 0 / 0 / 0 certified | unavailable | unavailable | unavailable | No approved contract scorer |')
text='''# Wave S — completed weekend football paper slate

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
'''
for lg in ['cfb','nfl']:
 x=d['counts'][lg]
 text+=f"| {lg.upper()} / {', '.join(d['dates'][lg])} | {x['games']} | {x['posted_prop_sides']} | {x['posted_game_sides']} | {x['eligible']} |\n"
text+='\n| Market | CFB research rows | NFL research rows | Eligible, both sports |\n|---|---:|---:|---:|\n'
for m in sorted(set(d['counts']['cfb']['markets'])|set(d['counts']['nfl']['markets'])):
 text+=f"| {labels.get(m,m)} | {d['counts']['cfb']['markets'].get(m,0)} | {d['counts']['nfl']['markets'].get(m,0)} | 0 |\n"
text+='''
Total 5,003 research rows, zero eligible. Counts are posted sides, not independent observations; More/Less and venue duplicates are not extra evidence. Supported model probabilities exist for 2,754 NFL and 834 CFB research rows. Sources: Dabble, public Kalshi and ESPN-carried DraftKings game odds. CFB schedule count is the 25-game FBS scoreboard cohort; the separate CFB model export retains its broader 47-game research panel and labels.

Earlier NEW versions remain untouched. The unsuffixed initial smoke has an incorrect zero NFL game count from applying CFB groups=80 to NFL; it is superseded. v2–v4 are intermediate smoke/decoder reports. Use v5.

## Model results and decisions

S fitted no parameter and promoted no model. These are N/C results, not a new S evaluation. N remains an **uncertified current-recipe counterfactual** because Oct25 parity failed: favorable CIs cannot certify it. C uses a prior-mean baseline and pseudo/fixed strikes, with no posted-line history or certified serving-export calibration. Both use 5,000 paired whole-game bootstrap draws. ECE below is More for N, More/Less for C; both directions' full deciles are in N_RELIABILITY.csv and C_RELIABILITY.csv. S did not promote a top-N selector. Full 2025, 2026, fixed-line and feature results are in N_SUMMARY.md/C_SUMMARY.md.

| Market / evidence | n / games / PT dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before → after | Decision |
|---|---:|---|---|---|---|
'''
text+='\n'.join(metrics)+'\n'
text+='''
NFL retains the incumbent: no certified joint pooled-score pass, incomplete archived parity, only two 2026 real-line games and missing historical publication timing. CFB rushing improves baseline losses but does not clear all selection/ECE/export checks; other CFB families also miss required tests. CFB exports explicitly say admitted_to_picks=false. Game lines fail or have uncertified quote timing. Neither sport has met the requested same-standard permission for weekend picks.

## Remaining limitations

Dabble multipliers are not standalone decimal odds. Without verified entry payout, break-even/gap stay unavailable and no Dabble leg is eligible. Kalshi YES requires exact >= semantics, matching team/ticker/date, supported prediction and positive price gap; approval/injury gates still apply. Saved DK quotes need <=20min freshness and explicit matching event IDs. Integer strikes abstain pending push handling. PMF and quantile decoding follows current serving semantics within exported support; quantile tails abstain. No assumed margin SD, copied market probability or invented -110 quote becomes Model %. Team-total modeling remains unavailable.

Issued form/role/rest/weather/injury inputs and selected columns are retained, distinguishing context from mean drivers. Nine schedule games lack verified weather locations; indoor games get no outdoor adjustment, city forecasts are labeled proxies. Current announced QB, true routes/snaps, complete injury/OL reports, timed historical weather/lines and verified itineraries remain incomplete. Friday/Saturday receipts cannot satisfy Sunday's same-PT-date shared injury gate: re-run with game-day evidence instead of relaxing it. Existing shared/live lists remain unchanged. N_SHARED_HOOK.diff is an unapplied proposal outside S ownership.

The five-minute waiter detected both summaries at 17:41 PT, before the 23:00 cutoff. Final v5 was built after both summaries and before the 23:30 hard stop. No orders, authenticated/paid calls, bets, DB writes, frozen-list rewrites, routine edits, process restarts/kills, commits or pushes.

## Validation

Baseline: 1663 passed, 1 skipped, 58 subtests passed (90.64s). Final full suite: 1708 passed, 1 skipped, 58 subtests passed (83.52s), S_tests_end.log. Own final tests: 22 passed. Coverage includes date/DST scheduling, Saturday routing/legacy compatibility, NFL query isolation, immutable versions, cache reuse, versioned forecast freshness, strike/serving decoder parity, Kalshi identity, positive-gap/closed gates and same-event conflict prevention. Final JSON verified: 25 CFB games, 13 NFL games, both wave summaries, zero eligible, 5,003 research rows. S_FILES_CHANGED.txt enumerates source, receipts, reports and S-invoked predictor outputs.
'''
(R/'S_SUMMARY.md').write_text(text)
print('S_SUMMARY.md complete:',len(metrics),'market evaluation rows.')
