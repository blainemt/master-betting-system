"""Wave N frozen-protocol report. Inputs are immutable replay/cache artifacts."""
from pathlib import Path
import sys,json,glob,csv,hashlib
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from models.v2.nfl.v4_metrics import evaluate,promotion_allowed
RUN=ROOT/'research/loop_runs/nflcfb_2026-10-30';CACHE=ROOT/'data/raw/nfl_v4'
GROUPS=['form','role','shares','defense','pace','rest_home','full']

def save(name,x):(RUN/name).write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
def fmt(x):return 'unavailable' if x is None else f'{x:+.6f}'
def interval(v,ci):return 'unavailable' if v is None else fmt(v)+' ['+(', '.join(fmt(x) for x in ci) if ci else 'unavailable')+']'
def row(label,e,decision='NO PROMOTION'):
 ece='unavailable' if not e.get('before') else f"{e['before']['More']['ece']:.3%} → {e['after']['More']['ece']:.3%}"
 return f"| {label} | {e['n']} / {e['games']} / {e['dates']} | {interval(e.get('brier_gain'),e.get('brier_ci'))} | {interval(e.get('ll_gain'),e.get('ll_ci'))} | {ece} | {decision} |"

def main():
 parity=json.loads((RUN/'N_PARITY.json').read_text());certified=parity['passed'];results={};marketrefs={};coverage={};reliability=[];allframes=[]
 for path in sorted(CACHE.glob('replay_*.pkl.gz')):
  if path.name.startswith(('replay_2026','replay_injury','replay_features')):continue
  market=path.name.removeprefix('replay_').removesuffix('.pkl.gz');d=pd.read_pickle(path)
  extra=CACHE/f'replay_2026_real_{market}.pkl.gz'
  if extra.exists():d=pd.concat([d,pd.read_pickle(extra)],ignore_index=True)
  d=d.drop_duplicates(['game_id','player_id','market','strike','kind']);assert (d.train_max_date<d.date).all();allframes.append(d)
  coverage[market]=d.groupby(['season','kind']).agg(n=('game_id','size'),games=('game_id','nunique'),dates=('date','nunique')).reset_index().to_dict('records')
  injury=CACHE/f'replay_injury_{market}.pkl.gz';inj=pd.read_pickle(injury) if injury.exists() else None
  for group in GROUPS+(['injury_report','full_with_report'] if inj is not None else []):
   source=inj if group in ('injury_report','full_with_report') else d
   for kind in ['real','pseudo']:
    z=source[source.kind.eq(kind)];cohorts={}
    for name,mask in [('2025',z.season.eq(2025)),('2026',z.season.eq(2026)),('pooled2025_2026',z.season.ge(2025))]:
     e=evaluate(z[mask],after=group);cohorts[name]=e
     for phase in ['before','after']:
      if e[phase]:
       for side in ['More','Less']:
        for decile in e[phase][side]['deciles']:reliability.append(dict(market=market,group=group,kind=kind,cohort=name,phase=phase,side=side,**decile))
    verdict=promotion_allowed(cohorts['pooled2025_2026'],cohorts['2026'],certified and group not in ('injury_report','full_with_report'))
    results[f'{market}|{group}|{kind}']=dict(market=market,group=group,kind=kind,cohorts=cohorts,certified_incumbent=certified,promoted=verdict,decision='PROMOTION ELIGIBLE' if verdict else 'NO PROMOTION')
  real=d[(d.kind=='real')&(d.season>=2025)&d.market_p.notna()]
  marketrefs[market]=dict(incumbent_vs_market=evaluate(real,before='market_p',after='incumbent',affected=False),full_vs_market=evaluate(real,before='market_p',after='full',affected=False))
 save('N_RESULTS.json',dict(protocol='N_PREREG.md',bootstrap_draws=5000,seed=10302027,certified_incumbent=certified,markets=results,market_reference=marketrefs,coverage=coverage))
 if reliability:
  with (RUN/'N_RELIABILITY.csv').open('w',newline='') as stream:
   writer=csv.DictWriter(stream,fieldnames=list(reliability[0]));writer.writeheader();writer.writerows(reliability)
 # Capture shared reference files verbatim into a wave-owned snapshot; never rewrite them.
 refs={}
 for name in ['list_model_calibration.json','pick_scorecard.json']:
  p=ROOT/'data/iteration'/name;x=json.loads(p.read_text());refs[name]=dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),generated=x.get('generated',x.get('at')),data=x if name.startswith('list') else x['groups']['sport'])
 save('N_CALIBRATION_REFERENCE.json',refs)
 lines=['# Wave N — NFL v4, 2026-10-30','', '**NO PROMOTION. NFL does not have a certified pass for weekend picks under the requested standard.** Current selected models/artifacts are retained. New daily forecasts are paper/research with cached current context. Shared serving files were not changed; see N_SHARED_HOOK.diff for proposed admission enforcement. CFB belongs to the separate CFB wave; Wave N makes no CFB promotion.','', 'The selected-recipe weekly replay is now reproducible from source, rather than comparing candidates to retained raw OOF probabilities. It refits the actual CURRENT selected family/columns, its distribution and the existing receiving-yards signal recipe on strictly earlier PT dates. It scores exported serving probabilities (99-quantile discretization or exact PMF), not the smoother research CDF. No old Wave D diagnostics were repeated. All interval gains below are incumbent minus candidate: positive improves. 5,000 paired game-clustered draws. More/Less reliability deciles and ECE before/after are in N_RELIABILITY.csv and N_RESULTS.json. Fixed-contract outcomes are unchanged; no ranking/selection improvement is claimed.','', '## Operational parity and certification','']
 rows=parity['rows'];lines+= [f"Parity tolerance 1e-8: {sum(r['passed'] for r in rows)}/{len(rows)} row/distribution checks pass. Two checks per forecast: loaded operational artifact and refit of the identical recipe at the original 2026-10-19 cutoff.",'','| Saved forecast | Mode | Passed / checked | Max export error |','|---|---|---:|---:|']
 for (file,mode),sub in pd.DataFrame(rows).groupby(['file','mode']):
  err=sub.max_error.max();lines.append(f"| {Path(file).name} | {mode} | {int(sub.passed.sum())} / {len(sub)} | {err:.12g} |")
 lines+=['','October22 and29 exports match. October25, issued earlier on October21, does not fully match the current reconstructed path; that failed snapshot is retained, not dropped or relabelled a pass. Current raw-source revisions and the earlier signal/deployment state are not fully archived. Exact historical issued-before-quote publication receipts also remain incomplete. Consequently this is an auditable **selected-recipe counterfactual**, not a fully certified historical current-served replay; N_PREREG blocks promotion on parity failure even for a positive diagnostic CI.','', 'The original saved feature panel stopped October19/week6. A free additive NFLverse stats endpoint now supplies October22–29 (completed week7 plus Thursday of week8); the old URL404 is cached. No Sunday/Monday week8 outcome is knowable on Friday. No missing future results were fabricated. `load_current` preserves the original observations and appends only newer, strictly prior PT dates. Source hashes and cutoffs are in N_REPLAY_MANIFEST.json.','', '## Available full bundle — primary real posted strikes','', '| Market / test season | affected n / games / dates | Brier gain [95% CI] | LL gain [95% CI] | ECE More before → after | Decision |','|---|---:|---|---|---|---|']
 for market in coverage:
  r=results[f'{market}|full|real']
  for c in ['2025','2026','pooled2025_2026']:lines.append(row(f'{market} / {c}',r['cohorts'][c]))
 lines+=['','2026 real strikes come from Wave D’s saved pregame posted-contract inventory, joined uniquely by normalized identity/date/market and checked against nflverse actuals. Their archived probabilities are NOT used. Coverage is only two games/two dates; it cannot stand in for a complete W1–8 quote panel. Historical real contracts are the existing odds-history exact-strike mapping. All contracts/game IDs are retained in the replay pickle files. Pseudo lines below test substantially more player-games but are not observed book strikes.','', '## Available full bundle — pseudo lines','', '| Market / test season | affected n / games / dates | Brier gain [95% CI] | LL gain [95% CI] | ECE More before → after | Decision |','|---|---:|---|---|---|---|']
 for market in coverage:
  r=results[f'{market}|full|pseudo']
  for c in ['2025','2026','pooled2025_2026']:lines.append(row(f'{market} / {c}',r['cohorts'][c]))
 lines+=['','## Every independent feature group, pooled 2025+2026','', '| Market / group / strike source | affected n / games / dates | Brier gain [95% CI] | LL gain [95% CI] | ECE More before → after | Decision |','|---|---:|---|---|---|---|']
 for key,r in results.items():
  if r['group']!='full':lines.append(row(f"{r['market']} / {r['group']} / {r['kind']}",r['cohorts']['pooled2025_2026']))
 lines+=['','Independent groups: form=L3/L5 shrunk contrasts for seven production/volume stats; role=L3–L8 snaps and explicitly labelled routes proxy; shares=target/air-yards-share contrasts; defense=prior position allowed rate shrunk with50 exposures; pace=prior plays/pass fraction; rest_home=rest/short/bye/home. “full” means this available bundle only, not every requested feature. Injury-report/full-with-report are separate designation sensitivities: pregame status fields exist but historical publication timestamps do not. The archive’s final actual starter and box-derived inactive membership never enter.','', 'Missing certified groups: kickoff forecast history issued before the prop capture; historical current/open game-line capture times for prop game script/movement; announced starting-QB changes; true measured routes/neutral-situation pass rate; verified itineraries; new-team paired incumbent forecasts. These have eligible certified n/games/dates=0/0/0 and unavailable CIs/ECE. Movers retain explanatory prior-team form but remain incumbent abstentions until a separately validated admission model exists. None are claimed implemented in the predictive mean. Current venue-city forecast, current lines and movement are cached and disclosed live as context.','', '## Current model vs observed no-vig prop market','', '| Market | n / games / dates | incumbent minus-market LL advantage [95% CI] | full minus-market LL advantage [95% CI] |','|---|---:|---|---|']
 for market,r in marketrefs.items():
  e=r['incumbent_vs_market'];a=r['full_vs_market'];lines.append(f"| {market} | {e['n']} / {e['games']} / {e['dates']} | {interval(e['ll_gain'],e['ll_ci'])} | {interval(a['ll_gain'],a['ll_ci'])} |")
 lines+=['','The sign here is market loss minus model loss (positive favors model); same exact contracts. Missing 2026 paired no-vig prices are excluded, not imputed .5. A candidate gain vs incumbent does not establish superiority to market.','', '## NFL game lines vs observed paired no-vig market','', '| Market / season | n / games / dates | Brier gain [95% CI] | LL gain [95% CI] | ECE before → after | Decision |','|---|---:|---|---|---|---|']
 games=json.loads((RUN/'N_GAME_RESULTS.json').read_text())
 for market in ['h2h','spreads','totals']:
  for cohort in ['2025','2026','pooled']:lines.append(row(f'{market} / {cohort}',games[market]['cohorts'][cohort],'NO GO'))
 lines+=['','Team totals: no native classifier; n0, no metrics, NO GO. Game comparisons exclude pushes/ties and require actual paired prices; synthesized -110 prices do not count as observed. Weekly refits reuse the frozen selected recipe, not final fitted artifacts. Historical closing capture times remain unverified. No NFL game model is authorized into picks by this wave.','', '## Same calibration standard as NBA/NHL','', '| Sport / current reference | n / games | Brier | Log loss | ECE | Market LL |','|---|---:|---:|---:|---:|---:|']
 sport=refs['pick_scorecard.json']['data']
 for lg in ['nba','nhl','nfl']:
  s=sport.get(lg,{});m=s.get('model',{});cal=m.get('calibration',[]);n=sum(b['n'] for b in cal);ece=sum(b['n']*abs(b['predicted']-b['actual']) for b in cal if b['n'])/n if n else None
  lines.append(f"| {lg.upper()} scorecard model | {m.get('n',0)} / {s.get('games',0)} | {m.get('brier',0):.6f} | {m.get('log_loss',0):.6f} | {ece:.3%} | {s.get('market',{}).get('log_loss',0):.6f} |")
 b=json.loads((ROOT/'research/loop_runs/form_audit_2026-10-30/B_results.json').read_text())['features']['combined']['panels']['affected_primary']
 lines.append(f"| NBA B current-recipe affected reference | {b['n']} / {b['games']} | {b['brier_before']:.6f} | {b['logloss_before']:.6f} | {b['reliability_before']['ece']:.3%} | unavailable on that cohort |")
 lines.append('| NHL E repaired live affected reference | 1720 / 18 | 0.227950 | 0.646574 | 3.701% | unavailable on that cohort |')
 lines+=['','Scorecard values are a descriptive captured snapshot, not paired equal-cohort comparisons: model/market counts differ, repeated snapshots and model versions mix, and sports cover different games. Do not subtract these LL columns as a validated market gain. B/E current-recipe references have different cohorts too. NHL E cleared its stated paired current-incumbent gate; NBA B combined did not. NFL has NOT met the requested standard just because it computes similar input names. list_model_calibration.json was observed containing a transient `nba-test` single-row artifact during concurrent testing; N_CALIBRATION_REFERENCE.json preserves exactly what was read, and it is not used as authoritative sport calibration.','', '## Weekend outputs and go/no-go','', '| Market | Nov1 / Nov2 picks | Why |','|---|---|---|']
 for market in list(coverage)+['moneyline','spread','total','team_total']:lines.append(f'| {market} | NO GO under Wave N gate | No certified joint pass; retain incumbent as research reference |')
 lines+=['','Current public schedule/lines and venue-city weather forecasts are cached, with receipt times. Weather is the forecast fetched before kickoff, not observed outcome weather; coordinates are city-center approximations where ESPN omits stadium coordinates. Indoor forecasts are excluded and roof uncertainty remains explicit. Each player and each market has `inputs`: L3/L5/season form, snap%, target/air-yards share, routes proxy, prior opponent rank, current implied total/spread/movement, wind/temp/precip, rest/bye/home, adjustment flags and unknown QB/travel context. `selected_model_columns` states what actually affects the mean; extra context has no unvalidated bump. Existing files are never overwritten; output helper uses exclusive creation and a timestamped suffix when both base and _v4 already exist.','']
 for p in sorted((ROOT/'data/predictions').glob('nfl_2026-11-0*_v4*.json')):
  x=json.loads(p.read_text());lines.append(f"- `{p.relative_to(ROOT)}`: {len(x.get('games',[]))} games, {len(x['players'])} players, {sum(len(v['markets']) for v in x['players'].values())} forecasts; generated {x['generated']}.")
 lines+=['','No predictive promotion means no NFL_V4 kill switch or PROMOTED changelog entry. No existing list, bet file, DB row, shared serving file, routine/cron or process was modified. Full start/end suite results are in N_PYTEST_initial.log / N_PYTEST_final.log; own checks N_PYTEST_own.log. N_FILES_CHANGED.txt is the exact wave-owned manifest.','', 'Incomplete: a full archived-source-certified current-incumbent replay (October25 mismatch remains), future week8 outcomes, a full 2026 real quote panel, historical timed weather/line/QB/injury issuance, verified travel and validated mover admission. No CFB work is claimed by Wave N. Deadline respected; no betting or profitability claim.']
 (RUN/'N_SUMMARY.md').write_text('\n'.join(lines)+'\n')
 print('Wave N: NO PROMOTION; weekly recipe replay and weekend research forecasts written. Archived parity incomplete; NFL props and game lines NO GO under required gate.')
if __name__=='__main__':main()
