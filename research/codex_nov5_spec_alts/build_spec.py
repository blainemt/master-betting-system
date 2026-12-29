"""Construct nested speculative tickets, then refresh via market GETs only.

Never imports or executes place_ab.py. No account access or mutations.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
import hashlib
import json
import math
import os
import sys

sys.dont_write_bytecode = True
ROOT=Path('/workspace/master-betting')
sys.path.insert(0,str(ROOT))
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from engine import leg_floor

BASE=ROOT/'research/codex_nov5_spec_alts'
DEST=ROOT/'research/live_snipe/nov5/spec_alts'
TARGETS=[100,250,500,1000]
FLOORS=[max(140,100/.7),360,720,1500]
# Modest price-movement room above the requested posted floors.
BUILD_FLOORS=[150,370,740,1540]
P_FLOORS=[.65,.64,.635,.625]

def read(p):return json.loads(p.read_text())
def save(p,value):p.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')
def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00'))

def solve(rows, floors=P_FLOORS):
    """Joint four-ticket MILP: strict nesting, one leg per physical game.

    Negative log(model p) is a ranking cost only, not a certified joint
    probability. No joint success probability is computed or published.
    """
    n=len(rows);games=sorted({(r['sport'],r['event_id']) for r in rows})
    constraints=[];lo=[];hi=[]
    def add(v,l,h):constraints.append(v);lo.append(l);hi.append(h)
    for t in range(4):
        v=np.zeros(4*n)
        for i,r in enumerate(rows):v[t*n+i]=-math.log(r['price'])
        add(v,math.log(BUILD_FLOORS[t]),np.inf)
        for game in games:
            v=np.zeros(4*n)
            for i,r in enumerate(rows):
                if (r['sport'],r['event_id'])==game:v[t*n+i]=1
            add(v,0,1)
        if t<3:
            for i in range(n):
                v=np.zeros(4*n);v[t*n+i]=1;v[(t+1)*n+i]=-1
                add(v,-np.inf,0)
    upper=np.array([int(r['p']>=floors[t]) for t in range(4) for r in rows],dtype=float)
    costs=np.array([(1.05-.05*t)*(-math.log(r['p'])+.005)+i*1e-9
                    for t in range(4) for i,r in enumerate(rows)])
    result=milp(costs,integrality=np.ones(4*n),bounds=Bounds(np.zeros(4*n),upper),
        constraints=LinearConstraint(np.array(constraints),np.array(lo),np.array(hi)),
        options=dict(time_limit=25,mip_rel_gap=.002))
    if result.x is None:return None,dict(status=int(result.status),message=result.message,p_floors=floors)
    tickets=[[rows[i] for i in range(n) if result.x[t*n+i]>.5] for t in range(4)]
    return tickets,dict(status=int(result.status),message=result.message,p_floors=floors,
        objective='sum negative log model p + 0.005 per leg, across all four nested tickets; ranking only',
        mip_gap=float(result.mip_gap),max_legs_per_game=1)

def refresh(rows):
    auth={};exec(Path('/tmp/kq.py').read_text().split('import sys')[0],auth)
    by={};receipts=[]
    for start in range(0,len(rows),80):
        tickers=[r['ticker'] for r in rows[start:start+80]]
        path='/trade-api/v2/markets?'+urlencode(dict(tickers=','.join(tickers),limit=1000))
        at=datetime.now(timezone.utc).isoformat()
        status,payload=auth['req']('GET',path)
        receipts.append(dict(method='GET',path=path,status=status,captured_at=at))
        if status!=200:raise RuntimeError(('market GET refresh failed',status))
        for m in payload.get('markets',[]):by[m['ticker']]=(m,at)
    out=[];dropped=[];now=datetime.now(timezone.utc)
    for original in rows:
        r=dict(original);entry=by.get(r['ticker'])
        if not entry:dropped.append(dict(ticker=r['ticker'],reason='missing_live_market'));continue
        m,at=entry;ask=float(m.get('yes_ask_dollars') or 0);reasons=[]
        if m['status']!='active':reasons.append('not_active')
        if m.get('event_ticker')!=r['event']:reasons.append('event_mismatch')
        if m.get('floor_strike')!=r['line']:reasons.append('strike_changed')
        if not .55<=ask<=.97:reasons.append('ask_range')
        if ask>r['p']+1e-12:reasons.append('ask_above_model_p')
        if r['p']-ask>.15+1e-12:reasons.append('model_market_disagreement_over_15pp')
        if float(m.get('yes_ask_size_fp') or 0)<1:reasons.append('no_displayed_size')
        if dt(r['start_utc'])<now+timedelta(minutes=20):reasons.append('less_than_20min_buffer')
        r.update(price=ask,ask_now=ask,status=m['status'],captured_at=at,
                 ask_size=float(m.get('yes_ask_size_fp') or 0),edge=r['p']-ask)
        if reasons:dropped.append(dict(ticker=r['ticker'],reason=reasons))
        else:out.append(r)
    save(BASE/'final_refresh_markets.json',[
        dict(m,_capture_utc=at) for m,at in by.values()])
    return out,receipts,dropped

def main():
    all_rows=read(DEST/'cands.json')
    rows=[r for r in all_rows if r['eligible']]
    # Refresh the entire eligible pool before optimization so final nesting is
    # based on one recent price generation, not the older broad capture.
    rows,receipts,dropped=refresh(rows)
    updated={r['ticker']:r for r in rows}
    drop_map={r['ticker']:r['reason'] for r in dropped}
    for i,r in enumerate(all_rows):
        if r['ticker'] in updated:all_rows[i]=updated[r['ticker']]
        elif r['ticker'] in drop_map:
            r['eligible']=False;r['rejection_reasons'].append('live_refresh_rejected')
            r['refresh_rejection']=drop_map[r['ticker']]
    save(DEST/'cands.json',all_rows)
    save(BASE/'refresh_receipts.json',receipts)
    save(BASE/'refresh_dropped.json',dropped)
    tickets,meta=solve(rows)
    # If the quality-first nested solve is infeasible, try the explicit .60
    # Kalshi floor before declaring targets blocked; no probability substitution.
    if tickets is None:
        tickets,second=solve(rows,[.60]*4);meta=dict(first_attempt=meta,second_attempt=second)
    save(BASE/'construction.json',meta)
    if tickets is None:
        for target,floor in zip(TARGETS,FLOORS):
            save(DEST/f'chosen_X{target}.blocked.json',dict(status='BLOCKED',target=target,
                minimum_posted=floor,reason='No feasible nested one-leg-per-game ticket set from live eligible existing-model soft alts',
                eligible_candidates=len(rows),solver=meta))
        print('BLOCKED: no feasible nested set',flush=True);return
    summaries=[];previous=set();now=datetime.now(timezone.utc)
    for target,floor,legs in zip(TARGETS,FLOORS,tickets):
        legs.sort(key=lambda r:(r['start_utc'],r['game'],r['ticker']))
        tickers={r['ticker'] for r in legs};assert previous<=tickers;previous=tickers
        assert len(tickers)==len(legs)
        assert max(Counter((r['sport'],r['event_id']) for r in legs).values())==1
        assert not leg_floor.check_slip([dict(r,model_prob=r['p']) for r in legs],'kalshi')
        for r in legs:
            assert r['eligible'] and r['status']=='active' and .55<=r['price']<=.97
            assert r['price']<=r['p']+1e-12
            assert dt(r['start_utc'])>=now+timedelta(minutes=20)
            assert now-dt(r['captured_at'])<timedelta(minutes=3)
            assert r['kind']!='PROP' or r['role_evidence']
        prod=math.prod(r['price'] for r in legs);posted=1/prod
        assert posted>=floor
        # Emit only the existing workflow's root shape, via atomic rename.
        path=DEST/f'chosen_X{target}.json';temp=DEST/f'.chosen_X{target}.tmp'
        save(temp,dict(prod_ask=prod,legs=legs));os.replace(temp,path)
        summaries.append(dict(target=target,suggested_MIN_MULT=target,posted_multiplier=posted,
            multiplier_at_70pct_quote=.7*posted,max_stake_dollars=2,legs=len(legs),
            physical_games=len(legs),minimum_leg_model_p=min(r['p'] for r in legs),
            file=str(path.relative_to(ROOT)),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            earliest_start=min(r['start_utc'] for r in legs),
            selection_expires_utc=min((dt(r['start_utc'])-timedelta(minutes=20)).isoformat() for r in legs)))
        print(f'READY X{target}: {posted:.2f}x posted, {len(legs)} legs/games, min model p {min(r["p"] for r in legs):.4f}',flush=True)
    save(BASE/'ticket_summary.json',dict(built_at=now.isoformat(),tickets=summaries,
        probability_status='Model estimates only, NOT certified; no calibrated joint hit chance claimed',
        authorization='Blaine [t834u] and [t835u], four speculative targets, $2 each / $8 total one-time exception',
        operations='Market GETs only. No RFQ, orders, accept, portfolio access, server or recorder operations.'))

if __name__=='__main__':main()
