"""Independently check document compatibility, exact probabilities and fresh asks."""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone,timedelta
import sys,json,math,hashlib,gzip
sys.dont_write_bytecode=True
ROOT=Path('/workspace/master-betting');BASE=ROOT/'research/codex_nov4_mega'
sys.path.insert(0,str(ROOT))
from research.codex_nov4_safe.build_safe import dt,exposures_ok,dependence,option
from models.sport_priors.team_scores import score_samples,masses,calibrated_masses

def read(p):return json.loads(Path(p).read_text())
def save(p,d):Path(p).write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
def main():
 now=datetime.now(timezone.utc);selection=read(BASE/'selection.json')
 markets={m['ticker']:m for m in read(BASE/'fresh_markets.json')}
 artifacts=read(BASE/'model_inputs.json')['research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json']
 forecasts=read(BASE/'game_model_forecasts.json');schedule={(g['sport'],g['event_id']):g for g in read(BASE/'schedules.json')}
 cbb={str(r['game_id']):r for r in read(BASE/'cbb_predictions.json')}
 sys.path.insert(0,str(ROOT/'research/cbb'))
 from score_kalshi import contract_probability
 import pandas as pd
 checks={};docs={};evidence={}
 for tag in ('MEGA_A','MEGA_B'):
  path=ROOT/f'research/live_snipe/nov4/chosen_{tag}.json';d=read(path);L=d['legs'];docs[tag]=d
  assert set(d)=={'prod_ask','legs'}
  assert len({r['ticker'] for r in L})==len(L)
  assert math.isclose(d['prod_ask'],math.prod(r['price'] for r in L),rel_tol=1e-12)
  assert max(Counter(r['game'] for r in L).values())<=3
  for event,n in Counter(r['event'] for r in L).items():
   cap=next(markets[r['ticker']]['_combo_rules'].get('size_max') for r in L if r['event']==event)
   assert cap is None or cap==0 or n<=cap
  maxerr=0.
  for r in L:
   assert all(k in r for k in ('ticker','event','player','p','price','ask_now','start_utc','team','game','model_p'))
   assert r['selection']=='yes' and r['event']==markets[r['ticker']]['event_ticker']
   assert dt(r['start_utc'])>=now+timedelta(minutes=20)
   assert r['p']>=(.92 if r['sport']=='cbb' else .90 if tag=='MEGA_A' else .85)
   m=markets[r['ticker']];assert m['status']=='active'
   assert 0<float(m['yes_ask_dollars'])==r['price']==r['ask_now']<=r['p']
   assert float(m.get('yes_ask_size_fp') or 0)>=1
   if r['sport']=='cbb':
    g=pd.Series(cbb[r['event_id']]);p,_=contract_probability(m,g)
   else:
    g=schedule[r['sport'],r['event_id']];assert g['state']=='pre'
    f=forecasts[r['sport']+':'+r['event_id']];sim=score_samples([f['home_mean'],f['away_mean']],artifacts[r['sport']])
    selected='home' if r['team']==g['home'] else 'away'
    kw=dict(selection='over' if r['kind'] in ('TOTAL','TEAM_TOTAL') else selected)
    if r['kind']=='TEAM_TOTAL':kw['team']=selected
    raw=masses(sim,r['kind'],-float(r['line']) if r['kind']=='SPREAD' else float(r['line'] or 0),**kw)
    p=calibrated_masses(raw,artifacts[r['sport']]['calibrators'][r['kind']])['win']
   maxerr=max(maxerr,abs(r['p']-p));assert abs(r['p']-p)<1e-10
   evidence[r['ticker']]=m
  checks[tag]=dict(schema='SAFE50: prod_ask + legs; unchanged refresh_keep/place_ab required fields present',legs=len(L),
    exact_probability_max_error=maxerr,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    buffer_minutes=min((dt(r['start_utc'])-now).total_seconds()/60 for r in L),
    earliest_price_capture=min(r['captured_at'] for r in L),latest_price_capture=max(r['captured_at'] for r in L))
 a={r['ticker'] for r in docs['MEGA_A']['legs']};b={r['ticker'] for r in docs['MEGA_B']['legs']};assert a<b
 # Recompute same-game correlation screens independently of saved selection.
 allrows=docs['MEGA_B']['legs'];nb=[r for r in allrows if r['sport']!='cbb'];vectors,_=dependence(nb,schedule,artifacts,forecasts)
 for game in {r['game'] for r in allrows}:
  rr=[r for r in allrows if r['game']==game]
  if rr[0]['sport']=='cbb':assert len(rr)==1
  else:
   assert exposures_ok(rr)
   assert all(abs(p['rho'])<=.35 for p in option(rr,vectors[game])['pair_correlations'])
 before=read(BASE/'protected_before.json');changed=[]
 for p,sha in before.items():
  if not (ROOT/p).exists() or hashlib.sha256((ROOT/p).read_bytes()).hexdigest()!=sha:changed.append(p)
 save(BASE/'selected_market_evidence.json',evidence)
 save(BASE/'validation.json',dict(validated_at=now.isoformat(),tickets=checks,B_extends_A=True,
    requested_count_met=False,no_real_actions=True,protected_changed_during_concurrent_runs=changed,
    note='This run writes only its own research directory and the two new chosen JSONs; other runs can alter protected paths.'))
 print(json.dumps(dict(validated_at=now.isoformat(),checks=checks,protected_changes=len(changed)),indent=2),flush=True)
if __name__=='__main__':main()
