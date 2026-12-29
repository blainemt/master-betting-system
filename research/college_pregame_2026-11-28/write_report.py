#!/usr/bin/env python3
"""Assemble the requested report and machine-readable results from frozen results."""
from pathlib import Path
import hashlib,json,datetime as dt
H=Path(__file__).resolve().parent;ROOT=H.parents[1]
def load(n):return json.loads((H/n).read_text())
def num(x):return '—' if x is None else f'{x:.5f}'
def pct(x):return '—' if x is None else f'{100*x:+.2f}%'
def ci(d):return f"{num(d['estimate'])} [{num(d['lo95'])}, {num(d['hi95'])}]"
def bintext(x):return '—' if not x['n'] else f"{x['n']}; {x['pred']:.3f} → {x['observed']:.3f}"
def main():
 replay=load('replay_2026_results.json');dev=load('development_cbb_winner.json');prices=load('candle_coverage.json');retrieval=load('retrieval_counts.json');context=load('espn_context_3_seasons.json');context2=load('espn_context.json');cfb=load('cfb_context.json');claim=load('form_age_claim.json');riv=load('rivalry_ablation.json');shuffle=load('binary_shuffle.json');audit=load('price_audit.json');cfbdata=load('cfb_release_coverage.json');cbbchecks=load('leakage_checks.json');cfbchecks=load('cfb_leakage_checks.json');inventory=load('inventory.json');families=load('family_diagnostics.json')
 paths=['data/cbb/oos_predictions.parquet','data/cbb/features.parquet','data/cbb/production_calibration.json','data/cbb/closing_lines.parquet','research/cbb/model.py','models/v2/cfb/games.py','models/v2/cfb/data.py','data/cbb/games.parquet','data/cbb/participation.parquet','data/ref/rivalries_cfb.json','research/college_pregame_2026-11-28/cbb_2026_27_replay_forecasts.parquet','research/college_pregame_2026-11-28/cfb_2026_replay_forecasts.parquet','research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet']
 manifest=[]
 for path in paths:
  p=ROOT/path;manifest.append({'path':path,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
 (H/'input_manifest.json').write_text(json.dumps({'checked_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'files':manifest,'note':'source hashes recorded after processing; data/cbb files changed independently while the run was active; OOS values were checked for equality with model input'},indent=2)+'\n')
 shadow=[]
 for p in sorted((H/'shadow').glob('*.json')):
  x=json.loads(p.read_text());shadow.append({'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'generated_utc':x['generated_utc'],'games':len(x['forecasts']),'diagnostics':x['diagnostics']})
 results={'generated_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'decision':'NOT_GO','holdout_status':'exposed retrospective; no committed R383 prequote custody','inventory':inventory,'cfb_release_coverage':cfbdata,'retrieval_coverage':retrieval,'candle_coverage':prices,'price_audit':audit,'replay_2026':replay,'cbb_winner_development':dev,'espn_context_three_seasons':context,'espn_context_two_seasons':context2,'cfb_line_context_2023_2025':cfb,'rivalry_ablation':riv,'new_claim_discovery':claim,'binary_shuffled_label_checks':shuffle,'cbb_leakage_checks':cbbchecks,'cfb_leakage_checks':cfbchecks,'family_diagnostics':families,'shadow_freezes':shadow,'limitations':['111596 eligible archived markets not retrieved','unmatched markets excluded','archived OHLC quotes lack size and independent start-time receipts','2026–27 has already been exposed and no college R383 custody exists','market blend unavailable for CFB; CFB ROI is nominal and uncalibrated','no travel, altitude, injury, QB-change or verified returning-production features','alternative families were tested only on exposed earlier-season context; none was evaluated or selected on 2026' ]}
 (H/'results.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
 t=[]
 def add(s=''):t.append(s)
 add('# College pregame game lines vs real Kalshi prices — Nov 28, 2026')
 add()
 add('**Decision: do not promote any market.** In the 2026 retrospective replay, both independent models lost to Kalshi midpoint on Brier and log loss in all six cells. The CBB blends failed at least one of those score tests; the CBB spread and total 75%+ pools lost money in the simulation. We wired nothing into the live model or ticket builder. The current season was already exposed in prior work, and no committed college R383 pre-quote ledger exists, so these are **not a sealed holdout or proof of a tradable edge**.')
 add()
 add('The 2026 model specification and price-free forecast files were fixed before this replay. Ratings and fits use only prior days/weeks. That protects chronological testing but cannot undo prior season exposure or replace prospective custody. The comparison uses actual Kalshi hourly closing offers before the retrospectively retrieved ESPN start; offer size and actual fills are unavailable. A NO ask is inferred as 1 minus the YES bid. One game may contribute many correlated strikes; all reported intervals resample games, but score and return averages weight every retained contract.')
 add('\n## Data and coverage\n')
 add(f"The six public Kalshi series returned **237,890 settled listings** across the recent and historical tiers. We fetched {sum(x['retrieved'] for x in retrieval):,} matched, open-before-start market candle histories; {prices['distinct_priced_tickers']:,} have at least one fully pregame candle, producing {prices['price_rows']:,} retained open/T−24h/T−6h/last price rows. There are **{sum(x['not_retrieved'] for x in retrieval):,} additional matched eligible archived markets whose candles were not fetched**, mostly CBB alt rungs. Unmatched and ambiguous events were also excluded. Snapshot paging occurred while settlements continued, so the listings are not an atomic census. [Detailed inventory](INVENTORY.md); [price parquet](kalshi_pregame_prices.parquet); [event map](event_map.parquet).")
 add()
 add('| Series | Tier | Matched and open before start | Candles requested | Not requested |')
 add('|---|---|---:|---:|---:|')
 for x in retrieval:add(f"| {x['series']} | {x['tier']} | {x['eligible_markets']:,} | {x['retrieved']:,} | {x['not_retrieved']:,} |")
 add()
 add('For older CBB winner markets we fetched every matched eligible contract. For older CBB spreads/totals, and older CFB markets, we fetched one rung per event chosen by ticker hash; the CBB sample stopped in chronological order because of the runtime limit. Every matched eligible live-tier contract was requested. This is not every settled contract on Kalshi. Full historical alt coverage requires more time and unmatched-team review.')
 add()
 add('The CFB free releases contain 5,513 schedule rows, 11,026 team-box rows and 10,774 advanced-team rows for 2021–26. Our stored CBB current-season derivative has 1,530 finals / 1,528 valid possession boxes as captured. Existing CBB explicit provider closes cover 5,445 / 5,763 / 5,748 games in the three completed seasons. CFB release lines do not provide verified closing timestamps and both-side odds. No Firecrawl credits or authenticated Kalshi calls were used. Source: [SportsDataverse college football releases](https://github.com/sportsdataverse/cfbfastR-cfb-data), [Kalshi historical-data documentation](https://docs.kalshi.com/getting_started/historical_data).')
 add('\n## What the models use\n')
 add('CBB v2 extends the existing opponent-adjusted offense, defense, tempo and returning-minute priors with last-3/5 scoring surprise, rest, a shrunk team home effect and neutral-site handling. CFB v2 estimates opponent-adjusted points per play, pace, past scoring surprise, rest, a shrunk home effect and a rivalry indicator. Ridge score models refit monthly for CBB and weekly for CFB; variance is separated for early games. The CBB market blend was fit on earlier-season actual Kalshi observations, separately for each market. There was no earlier CFB Kalshi season for fitting a blend, so CFB blend results are unavailable. [Exact features and cutoff rules](FEATURES.md); [protocol](PREREG.md).')
 add()
 add('Travel, time zones, altitude, injuries, missing rotation players, QB changes, measured CFB returning production, explicit conference strength and FBS/FCS flags are not implemented. CFB EPA is cached but excluded until the upstream model vintage is verified. Gaussian tails and retrospective start times remain assumptions. Additional Poisson GLM, XGBoost, LightGBM and ensemble diagnostics were run only on exposed earlier seasons; they did not change the fixed 2026 replay.')
 add('\n## 2026 retrospective probability scores\n')
 add('Lower Brier and log loss are better. Difference = midpoint loss minus candidate loss: positive favors the candidate. Intervals are paired 95% game-cluster bootstrap. The ask column scores the YES ask as a probability benchmark; it is not a no-vig forecast.')
 add()
 add('| Sport / market | Games | Contracts | Brier: model / mid / ask / blend | Log loss: model / mid / ask / blend | Mid − model Brier [95% CI] | Mid − model LL [95% CI] | Mid − blend Brier [95% CI] | Mid − blend LL [95% CI] |')
 add('|---|---:|---:|---|---|---|---|---|---|')
 for sport,markets in replay['markets'].items():
  for market,x in markets.items():
   sc=x.get('scores');diff=x.get('paired_game_bootstrap',{})
   if not sc:add(f'| {sport.upper()} {market} | 0 | 0 | — | — | — | — | — | — |');continue
   def v(metric):return ' / '.join(num(sc[k][metric]) if sc[k] else '—' for k in ('model','mid','ask','blend'))
   b=diff.get('blend');add(f"| {sport.upper()} {market} | {x['games']:,} | {x['rows']:,} | {v('brier')} | {v('logloss')} | {ci(diff['model']['market_minus_candidate_brier'])} | {ci(diff['model']['market_minus_candidate_logloss'])} | {ci(b['market_minus_candidate_brier']) if b else '—'} | {ci(b['market_minus_candidate_logloss']) if b else '—'} |")
 add()
 add('The CBB winner blend’s log loss was slightly lower than midpoint, but its Brier was higher and both paired 90% intervals include zero. CBB spread and total blends were worse on both scores. All CFB model scores were worse than midpoint. The 90% intervals required by the gate are retained alongside the 95% intervals in [results.json](results.json).')
 add('\n## Calibration\n')
 add('ECE is row-weighted. In the bin tables, each cell is `contracts; mean predicted probability → observed YES rate`; bins are [lower, upper), with 1 included in the last bin. A dash means no observations or no CFB blend. These are descriptive on an already exposed season.')
 add()
 add('| Sport / market | Model ECE | Market ECE | Blend ECE |')
 add('|---|---:|---:|---:|')
 for sport,markets in replay['markets'].items():
  for market,x in markets.items():
   if 'scores' not in x:continue
   sc=x['scores'];add(f"| {sport.upper()} {market} | {num(sc['model']['calibration']['ece'])} | {num(sc['mid']['calibration']['ece'])} | {num(sc['blend']['calibration']['ece']) if sc['blend'] else '—'} |")
 for sport,markets in replay['markets'].items():
  for market,x in markets.items():
   if 'scores' not in x:continue
   sc=x['scores'];add(f'\n### {sport.upper()} {market}\n');add('| Probability bin | Model | Market mid | Blend |');add('|---|---|---|---|')
   for i in range(10):
    cells=[bintext(sc[k]['calibration']['bins'][i]) if sc[k] else '—' for k in ('model','mid','blend')];add(f'| {i/10:.1f}–{(i+1)/10:.1f} | '+ ' | '.join(cells)+' |')
 add('\n## Simulated returns\n')
 add('Each selected YES or NO contract must exceed its ask plus the rounded per-contract 7% taker fee by the named edge. Cost is **ask + rounded fee + 1 cent**. We assume the displayed hourly offer could be filled for one contract; there is no depth or fill proof. This is not a ticket or a recommendation. The adjusted p value uses a one-sided game-cluster t test, Bonferroni ×24 for six markets and four thresholds. CFB rows use its **unvalidated nominal independent probability**, not an earlier-season Kalshi-calibrated blend, and cannot satisfy the calibrated-leg gate.')
 add()
 add('| Sport / market | Edge | Bets | Games | Hit rate | ROI | 95% game CI | Bonferroni p |')
 add('|---|---:|---:|---:|---:|---:|---|---:|')
 for sport,markets in replay['markets'].items():
  for market,x in markets.items():
   for threshold,z in x.get('roi_by_edge_cents',{}).items():
    interval='—' if z['ci95'] is None else f"[{pct(z['ci95'][0])}, {pct(z['ci95'][1])}]";hit='—' if z['hit_rate'] is None else f"{z['hit_rate']*100:.2f}%";pp=z.get('p_bonferroni_24');add(f"| {sport.upper()} {market} | {threshold}¢ | {z['bets']:,} | {z['games']:,} | {hit} | {pct(z['roi'])} | {interval} | {num(pp)} |")
 add('\nThe CBB 75%+ pool below selects probability ≥75% and probability above ask + fee; ROI and forecast EV still charge the extra cent. The last column flags the standing-order condition where the selected-side blend exceeds midpoint by at least 8 points. These are correlated contract rows, not independent bets.')
 add()
 add('| CBB pool | Bets / games | Hit rate | ROI [95% game CI] | Model EV on cost | Also clears +1¢ | ≥8-point gaps |')
 add('|---|---:|---:|---|---:|---:|---:|')
 for market,x in replay['markets']['cbb'].items():
  z=x['pool_75pct'];inter='—' if z['ci95'] is None else f"{pct(z['roi'])} [{pct(z['ci95'][0])}, {pct(z['ci95'][1])}]";hit='—' if z['hit_rate'] is None else f"{z['hit_rate']*100:.2f}%";add(f"| {market} | {z['bets']:,} / {z['games']:,} | {hit} | {inter} | {pct(z['mean_model_ev_on_cost'])} | {z['qualify_plus_one_cent']:,} | {z['gap_ge_8_points_flagged']:,} |")
 add('\n## Earlier development and ESPN context\n')
 add(f"On the 2025–26 native CBB winner development replay, {dev['games']:,} games / {dev['rows']:,} contract rows had earlier-month blend training. Model / midpoint / blend Brier = {dev['scores']['model']['brier']:.5f} / {dev['scores']['mid']['brier']:.5f} / {dev['scores']['blend']['brier']:.5f}; log loss = {dev['scores']['model']['logloss']:.5f} / {dev['scores']['mid']['logloss']:.5f} / {dev['scores']['blend']['logloss']:.5f}. At 1¢ the blend selected {dev['roi_by_edge_cents']['1']['bets']} contracts across {dev['roi_by_edge_cents']['1']['games']} games and returned {pct(dev['roi_by_edge_cents']['1']['roi'])} [{pct(dev['roi_by_edge_cents']['1']['ci95'][0])}, {pct(dev['roi_by_edge_cents']['1']['ci95'][1])}]. This was development, not an untouched holdout.")
 add()
 add('The next table uses retrospective provider-labeled ESPN closes, with the book margin removed where both prices exist. It is context only, **not a Kalshi economic test**. The 2023–24 portion starts in December because earlier games warm up the monthly fit. CFB line data lack verified close timestamps and both-side prices, so the separate CFB table compares models at the observed line without pretending to know the market probability.')
 add()
 add('| CBB 2023–26 context | Games | V1 Brier / LL | V2 Brier / LL | ESPN no-vig Brier / LL |')
 add('|---|---:|---|---|---|')
 for market,x in context.items():add(f"| {market} | {x['games']:,} | {num(x['scores']['v1']['brier'])} / {num(x['scores']['v1']['logloss'])} | {num(x['scores']['v2']['brier'])} / {num(x['scores']['v2']['logloss'])} | {num(x['scores']['espn_novig']['brier'])} / {num(x['scores']['espn_novig']['logloss'])} |")
 add('\n| CFB 2023–25 context | Games | V1 Brier / LL | V2 Brier / LL | Market probability |')
 add('|---|---:|---|---|---|')
 for market,x in cfb.items():add(f"| {market} | {x['games']:,} | {num(x['v1']['brier'])} / {num(x['v1']['logloss'])} | {num(x['v2']['brier'])} / {num(x['v2']['logloss'])} | unavailable |")
 add()
 add(f"The fixed CFB rivalry ablation had {riv['winner']['games']} rivalry games; its winner Brier difference (without minus with rivalry) was {ci(riv['winner']['brier']['ablation_minus_full'])}, with Bonferroni-adjusted p = {num(riv['winner']['brier']['p_bonferroni_6'])}. No rivalry market passed the correction. The new CBB form-age discovery used {claim['early_games']} early and {claim['regular_games']} regular games: Brier-gap interaction {num(claim.get('contrast'))}, 95% CI [{num(claim.get('ci95',[None,None])[0])}, {num(claim.get('ci95',[None,None])[1])}], p = {num(claim.get('p_two_sided_welch'))}. It remains OPEN; see [claim and forward falsifier](PLAYBOOK_CLAIM.md).")
 add('\n## Earlier-season model-family diagnostics\n')
 add('The fixed Poisson GLM, Poisson XGBoost, Poisson LightGBM and equal-weight score-mean ensemble were refit on expanding earlier weeks/months. Below is log loss on development games; winner uses all eligible outcomes, while spreads and totals use available ESPN-derived lines. Counts, Brier, calibration, MAE, marginal Poisson count log scores and paired game-bootstrap intervals versus v1 are in [family_diagnostics.json](family_diagnostics.json). These are exposed context, not Kalshi returns, a bivariate count model, or a second 2026 test. Residual variance is estimated on the training fold and may be optimistic for tree models.')
 add()
 add('| Sport / market | Games | V1 | GLM | XGBoost | LightGBM | Ensemble |')
 add('|---|---:|---:|---:|---:|---:|---:|')
 for sport,markets in families['sports'].items():
  for market,x in markets.items():add(f"| {sport.upper()} {market} | {x['games']:,} | "+' | '.join(num(x['families'][f]['logloss']) for f in ('v1','glm','xgboost','lightgbm','ensemble'))+' |')
 add('\nThe simpler GLM had the lowest development log loss in five of six cells; the existing CFB total baseline was lowest in the sixth. None of these post-replay diagnostics changes the fixed v2 choice or the NOT_GO decision.')
 add('\n## Leakage, promotion and next step\n')
 add(f"Feature-date and train-cutoff assertions passed for every emitted development and replay row; CBB updates after the whole day and CFB after the whole week. The independent feature code reads no Kalshi prices or same-game box inputs. Shuffled-label CBB winner log loss was {shuffle['cbb']['shuffled_logloss']:.5f} vs base-rate {shuffle['cbb']['base_rate_logloss']:.5f}; the shuffled CFB ridge score forecast was {shuffle['cfb_actual_ridge']['shuffled_logloss']:.5f} vs {shuffle['cfb_actual_ridge']['base_rate_logloss']:.5f}. A separate shuffled CFB logistic diagnostic was worse at {shuffle['cfb']['shuffled_logloss']:.5f}; it does not show spurious predictive gain but is not particularly close to base rate. The top-feature-drop trigger (>0.03 log-loss gain vs baseline) was not reached in the independent development comparisons. Price audit: {audit['rows']:,} rows before start, zero duplicate ticker/horizon rows, and all T−24h/T−6h rows before their cutoffs. Tests: 32 existing CBB and research tests passed; see [test source](test_research.py).")
 add()
 add('Promotion requires a CONFIRMED preregistered claim with validation and a genuinely sealed, game-clustered holdout; a probability feature must improve both midpoint Brier and log loss with a 90% game-cluster interval excluding zero and at least 20 sealed games. Edge cells additionally need positive ROI at ask + rounded fee + 1¢, Bonferroni p < 0.0083, Brier better than ask and at least 20 games. None passes: the statistical comparisons above fail, CFB has no eligible earlier-season blend, and the required custody/holdout evidence is absent. The user also forbade commits, so no integration commit was made. No production wiring changed. The shared CBB inputs and an existing CFB source file changed independently during this research; the saved outputs and post-run hashes are recorded, and the CBB v1 OOS input values match the recorded feature panel, but a fully version-frozen source checkout was not available.')
 add()
 add('The first local freeze is [Nov 28](shadow/2026-11-28.json); a later separately frozen [v2 addendum](shadow/2026-11-28-v2.json) contains both v2 models. Neither is an R383 commitment. Run `python3 research/college_pregame_2026-11-28/predict_shadow.py --date YYYY-MM-DD` for today or tomorrow; it fetches missing public ESPN inputs into the content-addressed cache, refuses to overwrite an existing daily freeze, skips games already started, and reports omitted sports. The best next step is to commit future price-free forecasts to the R383 custody path before looking at the market, capture synchronized quote sizes, and grade a fresh forward sample. Continue the unfinished archive retrieval without presenting sportsbook prices or selected samples as Kalshi fills.')
 (H/'REPORT.md').write_text('\n'.join(t)+'\n')
 print(json.dumps({'results':'results.json','report':'REPORT.md','replay_games':{s:{m:v['games'] for m,v in ms.items()} for s,ms in replay['markets'].items()},'retained_price_rows':prices['price_rows']},indent=2))
if __name__=='__main__':main()
