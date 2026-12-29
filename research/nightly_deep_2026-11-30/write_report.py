import json
from pathlib import Path
O=Path(__file__).resolve().parent
s=json.loads((O/'score_results.json').read_text());a=json.loads((O/'analysis_results.json').read_text());w=json.loads((O/'walkforward_results.json').read_text());t=json.loads((O/'ticket_results.json').read_text());r=json.loads((O/'recorder_results.json').read_text());e=json.loads((O/'experiment_coverage.json').read_text());v=json.loads((O/'verification.json').read_text());f1=json.loads((O/'frozen_refits.json').read_text());f2=json.loads((O/'frozen_refits_v2.json').read_text())
def n(x):return f'{x:+.5f}'
def ci(v):return '—' if v is None else f'[{n(v[0])}, {n(v[1])}]'
def mt(x):return f"{n(x['brier'])} {ci(x['game_ci95'][0] if x['game_ci95'] else None)} / {n(x['logloss'])} {ci(x['game_ci95'][1] if x['game_ci95'] else None)}"
L=[]
L.append('''# Nightly deep pass — November 30, 2026 PT

No promotion or rollback. The November 29 NBA assists replay does not repeat the preceding day's game-cluster warning; the updated reconstructed NBA spread replay remains worse than ask, but its latest-versus-prior interval now spans zero. These are monitoring results, not certified edges. All scores below are loss differences: negative favors the first probability. Asks are recorded prices or ticket estimates, not evidence of fills. Log loss clips probabilities to [0.001, 0.999].

## Grading

We refreshed the exact public market results for all 3,006 tickers in the November 29 paper freeze: 5,262 binary candidate sides (2,348 wins, 2,914 losses) and 112 scalar/void sides; no ticker was missing after retry. The table selects the highest raw-model-p side per ticker, as in the previous calibration study, leaving 2,944 unique tickers. It replays today's `engine.alt_ladder.cal_prob` mapping on saved model p and same-side Kalshi ask; it does not prove those mapped values were issued. Multiple rungs from the same game are dependent. Intervals are 10,000 paired whole-game bootstrap draws (seed 20261130); all games are on one PT date, so a date-cluster interval is not estimable. Some contemporaneous Nov 29 observations qualify for the specific frozen calibrator test below; the broad grading review and its sport-market slices were not preregistered before play and are exposed diagnostics. The original raw NBA/NHL/NFL forecast files were generated on Nov 28, then their p and asks were recorded in the Nov 29 10:59 AM PT freeze. The displayed ask does not establish an executable fill.

| Paper sport / market | Ticker-selected legs / games | Mapping − ask: Brier [95% game CI] / log loss [95% game CI] |
|---|---:|---|''')
for k,x in s['grading_ticker_selected'].items():L.append(f"| {k.replace('|',' / ')} | {x['n']} / {x['games']} | {mt(x)} |")
L.append('''
The recorder extract uses both contract sides at T−60, with multiple strikes, and derives binary outcomes from final game scores after applying contract-rule checks; it is not the same cohort as native settlement receipts or the paper legs. The promoted NBA/NHL game mapping equals the recorded ask, so both losses and their game-cluster intervals are exactly zero by construction:''')
for k,x in r['segments'].items():L.append(f"- {k.replace('|',' / ')}: {x['n']} sides / {x['games']} games; mapping−ask Brier and log loss {n(x['mapping_minus_ask_brier'])}, {n(x['mapping_minus_ask_logloss'])}, both CIs [0, 0].")
L.append('''
A separate exact-side ticket-associated replay uses the committed NBA 750x and NFL NO ticket inventories, identified in the ledger. Its recorded asks may be estimates and its legs overlap the paper cohort; do not add the two cohorts. NFL anytime-TD rows lack a model p and cannot be mapped. See [ticket results](ticket_results.json) for each side and settlement. The two ticket preregistrations explicitly prohibit promotion from this one slate; the NFL prereg requires six slates. Other earlier game-line and college replay preregs were checked in last night's review and do not provide sealed qualifying validation. This is not an exhaustive audit of every historical preregistration in the repository.

| Ticket-associated sport / market | Eligible legs / games | Mapping − ask: Brier [95% game CI] / log loss [95% game CI] |
|---|---:|---|''')
for sport,x in t['cohorts'].items():
 for market,z in x['segments'].items():L.append(f"| {sport} / {market} | {z['n']} / {z['games']} | {mt(z)} |")
L.append(f"\nTicket inventory exclusions: NBA {t['cohorts']['nba']['counts'].get('missing_or_nonbinary',0)} nonbinary or missing; NFL {t['cohorts']['nfl']['counts'].get('no_model_or_ask',0)} no usable model/ask. [Paper grade receipts](paper_nov29_grades.json.gz), [paper scoring](score_results.json), [recorder results](recorder_results.json), and [verification](verification.json) preserve the inputs and calculations.")
L.append('''
## Health/Rollbacks

The following are seven latest observed game dates versus the preceding seven, where available. Paper cells replay the current mapping on ticker-selected sides; NBA/NHL game lines are retrospective expanding date-batched price-free reconstructions scored against recorder asks; college is the already-exposed 2026 replay. These are not newly authenticated prospective forecasts. Bootstrap intervals use 3,000 date resamples, seed 20261129. Independent date resampling supplies latest-minus-prior intervals; the cells are exploratory and not adjusted for the number inspected. The refreshed game-line extraction includes Nov 29; college's existing price/forecast replay stops Nov 27 and cannot be extended from the stored matched price extract, whose latest scheduled start is Nov 28. A Nov 29 CBB shadow file exists but was not matched to the saved price-and-settlement series. A dash means no previous window.

| Scope | Latest n / dates | Latest model − ask Brier [date CI] / LL [date CI] | Prior n; Brier / LL | Latest − prior relative Brier [date CI] / LL [date CI] |
|---|---:|---|---|---|''')
for k,o in a['health'].items():
 x=o['latest'];p=o['prior'];d=o.get('latest_minus_prior_relative_score');prior=f"{p['n']}; {n(p['brier'])} / {n(p['ll'])}" if p else '—';change=f"{n(d['brier'])} {ci(d['ci95'][0])} / {n(d['ll'])} {ci(d['ci95'][1])}" if d else '—';L.append(f"| {k.replace('|',' / ')} | {x['n']} / {x['dates'][0]}–{x['dates'][-1]} | {n(x['brier'])} {ci(x['ci95'][0] if x['ci95'] else None)} / {n(x['ll'])} {ci(x['ci95'][1] if x['ci95'] else None)} | {prior} | {change} |")
L.append('''
**Flags:** latest reconstructed NBA spread, CBB spread/total/winner, and CFB spread/winner intervals are above zero versus ask on both losses. The updated NBA spread latest-minus-prior intervals span zero, unlike the previous run. The latest NBA assists mapping−ask intervals above also span zero. The latest CFB total, NBA total, NHL spread and NHL total replay intervals do not exclude zero. These flags concern exposed retrospective or paper diagnostics, not a basis for a production reversal.

The independently recomputed expanding-window paper blend is fit only on earlier observed dates (minimum five), but its current-season evaluation has been exposed. Its latest results against ask are:''')
for k,z in w.items():
 x=z['latest']
 if x:L.append(f"- {k.replace('|',' / ')}: {x['n']} sides, {len(x['dates'])} dates, Brier {n(x['brier'])} {ci(x['ci95'][0] if x['ci95'] else None)}, LL {n(x['ll'])} {ci(x['ci95'][1] if x['ci95'] else None)}.")
 else:L.append(f"- {k.replace('|',' / ')}: no eligible paper folds.")
L.append('''
The fitted NFL prop challenger remains a warning: its date intervals exclude zero above ask, but its three dates are highly concentrated and it is not the deployed NFL rule. NFL production mapping equals ask, so its zeros are arithmetic. No provably post-promotion production mapping has shown the required independent deterioration; the November 29 NBA assists mapping intervals span zero. No rollback. NBA/NHL game-line mapping is ask-only. The active calibration registry has zero operational certificates. Details, date lists, input hashes and prior-window resamples are in [health results](analysis_results.json), [walk-forward results](walkforward_results.json), and [recorder reconstruction](join_manifest.json).

## Calibration refits/preregs

Last night's `CALIBRATION_PREREG.md` was committed Nov 29 01:00:08 PT and its v2 at 01:03:14 PT. We scored each fixed rule on exact ticker-sides whose captured p/ask were observed after the respective commit and before start, and whose games started and settled after commit. The candidate freeze observed the p after the commit, but the underlying model forecast was generated earlier. On the high-prop cells current production equals ask, so candidate−production and candidate−ask are identical. One date cannot provide the preregistered date-cluster CI or primary date-based p-values; game CIs are sensitivity only. Missing tests count as p=1 in the preregistered 12-test Holm family. No claim of corrected significance is possible, and every cell fails the minimum 30 dates / 100 games. The v2 rule set also requires correction for comparing sets. Four NBA/NHL spread/total candidate cells in **each** set have zero eligible independently recorded paper model-probability pairs: the paper builder excluded those game lines. The recorder replay is postgame reconstruction and cannot be substituted.

| Prior frozen set / prop cell | Sides / games / dates | Candidate − production = candidate − ask: Brier [game CI] / LL [game CI] |
|---|---:|---|''')
for ver,z in s['postprereg_all_sides'].items():
 for k in ('nba|high_prop','nfl|high_prop'):
  x=z['cells'][k]['candidate_minus_production'];L.append(f"| {ver} / {k.replace('|',' ')} | {x['n']} / {x['games']} / {x['dates']} | {mt(x)} |")
L.append('''
Last night's road-trip × early-tip experiment has no eligible scored forward cases in the checked sources: the refreshed extract contains 10 quoted Nov 29 NBA total games, but none has an own-game record with an update timestamp before the selected quote, and no later away-team schedule event is in the extract. An update timestamp would not by itself prove prequote receipt. No forward feature/prediction custody was identified; no feature is imputed. See [coverage audit](experiment_coverage.json). This is a coverage limit, not a measured null result.

Two new calibration sets were separately committed before Nov 30 games: [first freeze](CALIBRATION_PREREG.md) at 01:08:58 PT and [updated freeze](CALIBRATION_PREREG_V2.md) after the refreshed recorder replay. The first has no new Nov 29 game-line data; the second includes it. Both include November 29 paper prop outcomes. The second set's exact in-sample parameters are:
''')
for k,x in f2['fits'].items():
 if 'w' in x:L.append(f"- {k}: w={x['w']:.2f}, {x['n']} sides / {x['games']} games.")
 else:L.append(f"- {k}: intercept={x['intercept']:.8f}, slope={x['slope']:.8f}, {x['n']} sides / {x['games']} games.")
L.append('''
The two NBA game weights equal production's ask-only rule. The NHL and high-prop candidates are not promoted. The newer prereg accounts for all four sets by an additional factor of four across set-level Holm results; all fit inputs, coefficients, timing requirements and independent forward thresholds are frozen in the linked artifacts.

## Experiment

The separate new preregistration [goalie rebound allowance × opposing skater rebound-shot share](EXPERIMENT_PREREG.md) was committed at 01:05:51 PT. It tests the sign in both directions, controls for the main effects and actual pregame ask, requires strictly earlier training dates, and corrects four predeclared paired endpoints against both additive baseline and ask. It is distinct from last night's road-trip experiment and the recent live-clock rounds. The checked Nov 29 paper pool contains zero NHL SOG candidates, and an authenticated prequote goalie-confirmation / prior shot-sequence / exact-side quote cohort was not established. No games starting and settling after this morning's freeze have yet been enrolled. Therefore no chronological native-price test or corrected p-value can honestly be computed here; this is an open forward prereg, not evidence of a winner or a negative result. The source search was limited and does not prove no other archive exists.

Verification recalculated candidate hashes, all binary grades, and frozen-fit source hashes, and checked opposite-side recorder labels. All checks passed. Scripts use single-threaded numerical libraries and low CPU priority. No orders, spending, Firecrawl, pushes, daemon changes, or live database writes were made. The recorder/model scripts opened their own databases read-only.
''')
L.append('NIGHTLY_SUMMARY: promoted=none; rolled_back=none; flagged=NBA reconstructed spread, CBB spread total winner replay, CFB spread winner replay, NFL fitted prop blend; key_learning=NBA reconstructed spreads scored +0.02132 Brier and +0.04945 log loss versus ask in the latest seven observed dates, while latest-minus-prior intervals include zero; confidence=moderate')
(O/'REPORT.md').write_text('\n'.join(L)+'\n')
