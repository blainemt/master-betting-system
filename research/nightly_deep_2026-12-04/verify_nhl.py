#!/usr/bin/env python3
"""Independent score, chronology and manifest checks of the NHL analysis."""
import datetime as dt,gzip,hashlib,json,math
from pathlib import Path
import numpy as np
O=Path(__file__).resolve().parent;results=json.loads((O/'experiment_results.json').read_text());prices=json.loads((O/'nhl_predictions.json').read_text());data=json.load(gzip.open(O/'nhl_features.json.gz','rt'));games={g['id']:g for g in data['games']};manifest=json.load(gzip.open(O/'nhl_pbp_manifest.json.gz','rt'))
assert len(manifest)==results['coverage']['cache_files']
assert all(hashlib.sha256((O/'nhl_pbp_cache'/x['file']).read_bytes()).hexdigest()==x['sha256'] for x in manifest)
assert all(g['home_history_through']<g['date'] and g['away_history_through']<g['date'] and g['league_history_through']<g['date'] for g in games.values())
assert len({(r['id'],r['market']) for r in prices})==len(prices)
for r in prices:
 g=games[r['id']];assert g['season']==2026 and r['side']=='yes';parse=lambda x:dt.datetime.fromisoformat(x.replace('Z','+00:00'));assert parse(r['quote_at'])<=parse(r['tip'])-dt.timedelta(minutes=60)
 h=np.array(g['home_vec']);a=np.array(g['away_vec']);m=results['model'][r['market']];names=['strike','pull_time','pull_two','own_EN_against','opp_EN_for','pull_time_x_opp_EN_for'];v=(h+a if r['market']=='total' else (h-a)*(1 if r['selection']=='home' else -1));x=np.r_[r['line'],v];eta=m['coefficients']['intercept']['coefficient']+sum(m['coefficients'][key]['coefficient']*((x[i]-m['scaler_mean'][i])/m['scaler_sd'][i]) for i,key in enumerate(names))
 if r['market']=='spread':eta+=m['coefficients']['selected_home']['coefficient']*int(r['selection']=='home')
 p=1/(1+math.exp(-eta));assert abs(p-r['p'])<1e-9
 y=int((g['home_score']+g['away_score']>r['line']) if r['market']=='total' else ((g['home_score']-g['away_score'] if r['selection']=='home' else g['away_score']-g['home_score'])>r['line']));assert y==r['y']
for market in ('spread','total'):
 rr=[r for r in prices if r['market']==market];v=results['price_comparison_2026'][market]
 if not rr:assert v['vs_ask'] is None;continue
 y=np.array([r['y'] for r in rr]);p=np.clip([r['p'] for r in rr],.001,.999);a=np.clip([r['ask'] for r in rr],.001,.999);assert abs(float(np.mean((p-y)**2-(a-y)**2))-v['vs_ask']['brier'])<1e-12;sel=[r for r in rr if r['p']>=r['ask']+.04];cost=[r['ask']+math.ceil(100*.07*r['ask']*(1-r['ask']))/100 for r in sel];assert len(sel)==v['selection']['n'] and sum(r['y'] for r in sel)==v['selection']['hits'];assert not sel or abs(sum(r['y']-c for r,c in zip(sel,cost))/sum(cost)-v['selection']['roi_after_fees'])<1e-12
out={'checks':'pass','prior_only_features':len(games),'cache_files_verified':len(manifest),'priced_predictions_verified':len(prices),'limits':'Chronology and arithmetic checks cannot certify real-time PBP receipt, continuous goalie states, actual fills, or coach identity.'};(O/'nhl_verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
