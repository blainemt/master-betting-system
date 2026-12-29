"""Independent artifact checks; read-only except this run's verification receipt."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import math
import sys

sys.dont_write_bytecode=True
ROOT=Path('/workspace/master-betting');sys.path.insert(0,str(ROOT))
from engine import leg_floor
from models.sport_priors.team_scores import score_samples,masses,calibrated_masses
from research.codex_nov4_kalshi.score import calibrate,key

BASE=ROOT/'research/codex_nov5_spec_alts'
DEST=ROOT/'research/live_snipe/nov5/spec_alts'
def read(p):return json.loads(p.read_text())
def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00'))

def main():
    now=datetime.now(timezone.utc);inputs=read(BASE/'model_inputs.json')
    artifacts=inputs['research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json']
    live={m['ticker']:m for m in read(BASE/'final_refresh_markets.json')}
    candidates={r['ticker']:r for r in read(DEST/'cands.json')}
    previous=set();results=[]
    for target,floor in zip([100,250,500,1000],[100/.7,360,720,1500]):
        path=DEST/f'chosen_X{target}.json';d=read(path)
        assert set(d)=={'prod_ask','legs'}
        legs=d['legs'];tickers={r['ticker'] for r in legs}
        assert len(tickers)==len(legs) and previous<=tickers;previous=tickers
        assert max(Counter((r['sport'],r['event_id']) for r in legs).values())==1
        assert not leg_floor.check_slip([dict(r,model_prob=r['p']) for r in legs],'kalshi')
        for r in legs:
            assert set(['ticker','event','price','ask_now','player','team','leg','game','start_utc',
                        'sport','event_id','series','line','p','market','selection'])<=set(r)
            assert r==candidates[r['ticker']] and r['eligible']
            assert .60<=r['p']<=1 and .55<=r['price']<=.97
            assert r['p']>=r['price']-1e-12 and r['selection']=='yes'
            assert r['pregame_state']=='pre' and dt(r['start_utc'])>=now+timedelta(minutes=20)
            assert now-dt(r['captured_at'])<timedelta(minutes=5)
            m=live[r['ticker']]
            assert m['status']==r['status']=='active' and m['event_ticker']==r['event']
            assert m.get('floor_strike')==r['line']
            assert float(m['yes_ask_dollars'])==r['price']==r['ask_now']
            assert float(m.get('yes_ask_size_fp') or 0)>=1
            if r['kind']=='GAME':
                sim=score_samples([r['home_mean'],r['away_mean']],artifacts[r['sport']])
                forecast=next(g for g in read(BASE/'schedules.json') if g['sport']==r['sport'] and g['event_id']==r['event_id'])
                kw=dict(selection='over')
                if r['market']=='TEAM_TOTAL':kw['team']='home' if r['team']==forecast['home'] else 'away'
                elif r['market'] in ('ML','SPREAD'):kw['selection']='home' if r['team']==forecast['home'] else 'away'
                raw=masses(sim,r['market'],-float(r['line']) if r['market']=='SPREAD' else float(r['line'] or 0),**kw)
                mapped=calibrated_masses(raw,artifacts[r['sport']]['calibrators'][r['market']])
                expected=min(raw['win'],mapped['win'])
                assert raw['push']==0
            else:
                pred=inputs[f'data/predictions/{r["sport"]}_2026-11-05.json']
                pl=next(p for p in pred['players'].values() if key(p['display'])==key(r['player']))
                mod=pl['markets'][r['market']]
                if mod.get('pmf'):raw_p=max(0.,min(1.,1-sum(mod['pmf'][:math.floor(r['line'])+1])))
                else:
                    q=mod['quantiles'];raw_p=max(.5/(len(q)+1),min(1-.5/(len(q)+1),1-(sum(v<=r['line'] for v in q)+.5)/(len(q)+1)))
                expected=calibrate(raw_p,inputs['data/iteration/cal_blend_v1.json']['platt']['over|'+r['sport']])
                role=r['role_evidence'];assert role and not role.get('injury_status')
                assert r['injury_status'].lower() in ('not listed','active','probable')
                assert role.get('source_date','2026-11-05')=='2026-11-05'
            assert abs(r['p']-expected)<1e-12
            assert r['certified'] is False
        prod=math.prod(r['ask_now'] for r in legs)
        assert abs(d['prod_ask']-prod)<1e-15 and 1/prod>=floor
        assert .7/prod>=target
        results.append(dict(target=target,passed=True,n_legs=len(legs),posted=1/prod,
            p_min=min(r['p'] for r in legs),sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    result=dict(verified_at=now.isoformat(),passed=True,checks=[
        'exact place_ab root and leg schema','recomputed every YES p from frozen model snapshot',
        'live GET status/strike/price/size match','20-minute pregame buffer and fresh asks',
        'explicit p>=0.60 and shared leg_floor guard','ask<=model p',
        'strict nesting, unique tickers and one leg per game','all requested multiplier floors',
        'prop injury and published role evidence','no certification claims'],tickets=results)
    (BASE/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
