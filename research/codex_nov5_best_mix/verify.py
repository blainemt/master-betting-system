"""Independent selected-artifact verification. Network GETs only."""
import sys
sys.dont_write_bytecode=True
from collections import Counter
from datetime import datetime,timedelta,timezone
import hashlib
import json
import math
from pathlib import Path
from urllib.parse import urlencode
from sources import ROOT,BASE,DEST,Sources,save
sys.path.insert(0,str(ROOT))
from research.codex_nov4_kalshi.score import calibrate,key
from research.codex_nov5_spec_alts.score_spec import dt
from models.sport_priors.team_scores import score_samples,masses,calibrated_masses
from models import gamelines_certified as rebuilt
from engine import leg_floor

def read(p):return json.loads(Path(p).read_text())
def main():
    now=datetime.now(timezone.utc);source=Sources();cal=read(ROOT/'data/iteration/cal_blend_v1.json')
    art=read(ROOT/'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json')
    docs={t:read(DEST/f'chosen_B{t}.json') for t in (100,250,500)}
    alllegs={r['ticker']:r for d in docs.values() for r in d['legs']};live={}
    tickers=list(alllegs)
    for start in range(0,len(tickers),70):
        d,at=source.get('/trade-api/v2/markets?'+urlencode(dict(tickers=','.join(tickers[start:start+70]),limit=1000)))
        for m in d.get('markets',[]):live[m['ticker']]=(m,at)
    schedule=read(BASE/'public_evidence.json');schedules={}
    for sport in ('nba','nfl','nhl'):
        for day,w in schedule[sport].items():
            if day=='injuries':continue
            for e in w['payload']['events']:
                schedules[sport,e['id']]={t['homeAway']:t['team']['abbreviation'] for t in e['competitions'][0]['competitors']}
    for sport,w in read(BASE/'college_live_schedule.json').items():
        for e in w['events']:schedules[sport,e['id']]={t['homeAway']:t['abbreviation'] for t in e['teams']}
    cbb_panels={r['gid']:r for r in read(BASE/'cbb_rebuild_panel_receipt.json')}
    predictions={};support={};results=[];market_receipt=[]
    for ticker,r in alllegs.items():
        assert r['certified'] is False and r['selection']=='yes'
        assert r['eligible'] and not r['rejection_reasons']
        assert .6<=r['p']<=1 and .55<=r['price']<=.97 and r['price']<=r['p']+1e-12
        assert dt(r['start_utc'])>=now+timedelta(minutes=25)
        assert r['pregame_state']=='pre'
        # The source of p is independently recomputed without market inputs.
        if r['kind']=='PROP':
            sport=r['sport'];day=r['model_date'];k=(sport,day)
            if k not in predictions:
                p=BASE/f'forecast_nfl_{day}.json' if sport=='nfl' and day!='2026-11-05' else ROOT/f'data/predictions/{sport}_{day}.json'
                predictions[k]=read(p)
            pl=next(p for p in predictions[k]['players'].values() if key(p['display'])==key(r['player']))
            mod=pl['markets'][r['market']]
            if mod.get('pmf'):raw=max(0.,min(1.,1-sum(mod['pmf'][:math.floor(r['line'])+1])))
            else:
                q=mod['quantiles'];raw=max(.5/(len(q)+1),min(1-.5/(len(q)+1),1-(sum(v<=r['line'] for v in q)+.5)/(len(q)+1)))
            expected=calibrate(raw,cal['platt']['over|'+sport])
            assert r['injury_status'].lower() in ('not listed','active','probable')
            role=r['role_evidence'];assert role and not role.get('injury_status')
            if sport=='nfl':assert role['position'] in ('qb','rb','fb','te','wr1','wr2','wr3')
            support[ticker]=dict(player=r['player'],team=r['team'],market=r['market'],model_date=day,
                model_generated=r['model_generated'],model={k:mod.get(k) for k in ('family','mean','pmf','quantiles','features_asof','training_cutoff','serving_receipt')})
        elif r['sport']=='cbb':
            teams=schedules['cbb',r['event_id']];side='home' if r['team']==teams['home'] else 'away'
            kw=dict(team=side) if r['market']=='TEAM_TOTAL' else {}
            out=rebuilt.forecast('cbb','2026-11-05',dict(panel_row=cbb_panels[r['event_id']]),r['market'],
                'over' if r['market'] in ('TOTAL','TEAM_TOTAL') else side,
                -float(r['line']) if r['market']=='SPREAD' else float(r['line'] or 0),**kw)
            expected=min(out['raw_prob'],out['prob'],r['retained_round4_p'])
            assert out['push']<1e-8
        else:
            sport=r['sport'];teams=schedules[sport,r['event_id']]
            aliases={'GS':'GSW','JAC':'JAX','LA':'LAR','WSH':'WAS'}
            home=aliases.get(teams['home'],teams['home']);side='home' if r['team']==home else 'away'
            kw=dict(selection='over' if r['market'] in ('TOTAL','TEAM_TOTAL') else side)
            if r['market']=='TEAM_TOTAL':kw['team']=side
            sim=score_samples([r['home_mean'],r['away_mean']],art[sport])
            raw=masses(sim,r['market'],-float(r['line']) if r['market']=='SPREAD' else float(r['line'] or 0),**kw)
            mapped=calibrated_masses(raw,art[sport]['calibrators'][r['market']]);expected=min(raw['win'],mapped['win'])
            assert raw['push']==0
        assert abs(expected-r['p'])<1e-12,(ticker,expected,r['p'])
        m,at=live[ticker];ask=float(m.get('yes_ask_dollars') or 0)
        assert m['status']=='active' and m['event_ticker']==r['event'] and m.get('floor_strike')==r['line']
        assert .55<=ask<=.97 and ask<=r['p']+1e-12 and float(m.get('yes_ask_size_fp') or 0)>=1
        market_receipt.append(dict(ticker=ticker,event=m['event_ticker'],status=m['status'],floor_strike=m.get('floor_strike'),
            selected_ask=r['price'],live_yes_ask=ask,yes_ask_size=float(m['yes_ask_size_fp']),captured_at=at))
    for target,d in docs.items():
        assert set(d)=={'prod_ask','legs'}
        legs=d['legs'];assert len({r['ticker'] for r in legs})==len(legs)
        assert max(Counter((r['sport'],r['event_id']) for r in legs).values())==1
        assert not leg_floor.check_slip([dict(r,model_prob=r['p']) for r in legs],'kalshi')
        prod=math.prod(r['price'] for r in legs)
        assert abs(prod-d['prod_ask'])<1e-15
        assert 1/prod>={100:100/.7,250:360,500:720}[target]
        live_prod=math.prod(float(live[r['ticker']][0]['yes_ask_dollars']) for r in legs)
        assert .7/live_prod>=target
        results.append(dict(target=target,passed=True,legs=len(legs),selected_posted=1/prod,
            latest_live_posted=1/live_prod,sha256=hashlib.sha256((DEST/f'chosen_B{target}.json').read_bytes()).hexdigest()))
    assert len(read(ROOT/'research/megaparlay/certified_buckets.json')['buckets'])==0
    save(BASE/'selected_prop_model_receipt.json',dict(calibration=cal['platt'],fitted_at=cal['fitted_at'],props=support))
    save(BASE/'selected_market_receipt.json',market_receipt)
    save(BASE/'verification.json',dict(verified_at=now.isoformat(),passed=True,tickets=results,
        checks=['place_ab root and required leg schema','every selected YES p recomputed from existing model without asks',
            'fresh GET status, exact strike, displayed ask size, ask<=model p','25-minute pregame selection buffer',
            'one leg per physical game','requested multiplier floors including 70% arithmetic scenario',
            'prop role and injury evidence','no certification or joint hit-chance claim'],
        get_only_receipts=source.receipts))
    print(json.dumps(results,indent=2),flush=True)

if __name__=='__main__':main()
