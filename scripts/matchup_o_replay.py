"""Frozen NHL candidate replay; writes only Wave O research outputs."""
import os,sys,json,pickle,math
from pathlib import Path
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'models/v2/nhl'),str(ROOT/'models/v2/market')]
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import numpy as np
import pandas as pd
from engine.matchup.nhl_o_features import MatchupState,multiplier,FLAGS
from engine import tail_runtime
import core
OUT=ROOT/'research/loop_runs/matchup_2026-10-30'
PT=ZoneInfo('America/Los_Angeles')
def metrics(z,col):
    if not len(z):return dict(n=0,ece=None,deciles=[],tiers=[])
    p=np.clip(z[col].to_numpy(float),1e-8,1-1e-8);y=z.y.to_numpy(float)
    def cell(lo,hi):
        a=(p>=lo)&(p<hi);return dict(lo=lo,hi=hi,n=int(a.sum()),pred=float(p[a].mean()) if a.any() else None,hit=float(y[a].mean()) if a.any() else None)
    dec=[cell(i/10,(i+1)/10) for i in range(10)]
    return dict(n=len(z),games=z.gid.nunique(),dates=z.date.nunique(),brier=float(np.mean((p-y)**2)),ll=float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))),ece=sum(c['n']*abs(c['pred']-c['hit']) for c in dec if c['n'])/len(z),deciles=dec,tiers=[cell(.6,.7),cell(.7,.85),cell(.85,1.00001)])
def gain(z,col):
    if not len(z):return None
    p=np.clip(z.incumbent.to_numpy(float),1e-8,1-1e-8);q=np.clip(z[col].to_numpy(float),1e-8,1-1e-8);y=z.y.to_numpy(float)
    d=np.c_[(p-y)**2-(q-y)**2,-y*np.log(p)-(1-y)*np.log1p(-p)+y*np.log(q)+(1-y)*np.log1p(-q)]
    codes,ids=pd.factorize(z.gid);s=np.zeros((len(ids),2));np.add.at(s,codes,d);n=np.bincount(codes)
    rng=np.random.default_rng(103015);vals=[]
    for _ in range(50):
        ix=rng.integers(0,len(ids),(100,len(ids)));vals.append(s[ix].sum(1)/n[ix].sum(1)[:,None])
    draws=np.concatenate(vals)
    return {k:dict(gain=float(d[:,i].mean()),ci95=np.quantile(draws[:,i],[.025,.975]).tolist()) for i,k in enumerate(('brier','ll'))}
def main():
    saved=json.load(open(ROOT/'research/loop_runs/form_audit_2026-10-30/E_LIVE_PATH_PREDICTIONS.json'))
    models={st:pickle.load(open(ROOT/f'models/v2/nhl/artifacts/p0/player_{st}.pkl','rb')) for st in ('points','shots_on_goal')}
    games,_,_=core.load();batches=defaultdict(list);queries=defaultdict(list);positions={}
    for d in games:
        if d.get('gameState') not in ('OFF','FINAL'):continue
        day=datetime.fromisoformat(d['startTimeUTC'].replace('Z','+00:00')).astimezone(PT).date().isoformat()
        if day>'2026-10-29':continue
        for side,other in [('awayTeam','homeTeam'),('homeTeam','awayTeam')]:
            for group in ('forwards','defense'):
                for p in d['playerByGameStats'][side].get(group,[]):
                    toi=core.v1.toi_min(p.get('toi','0:00'))
                    if toi<=0:continue
                    r=dict(date=day,pid=p['playerId'],pos='D' if group=='defense' else 'F',opp=d[other]['abbrev'],toi=toi,sog=p.get('sog',0),points=p.get('goals',0)+p.get('assists',0),goals=p.get('goals',0))
                    batches[day].append(r)
    for r in saved:queries[r['feature_cut']].append(r)
    state=MatchupState();rows=[];receipts=[]
    for day in sorted(set(batches)|set(queries)):
        for r in queries.get(day,[]):
            assert models[r['stat']].train_max_date<day
            pid=int(r['pid']);pos=positions.get(pid,'F');f=state.features(pid,pos,r['opp'],day);assert f['asof']<day
            r=dict(r,captured_incumbent=r['incumbent'],incumbent=r['candidate'],feature_asof=f['asof'],position=pos,archetype=f['archetype'])
            for name in FLAGS:
                applies=(r['stat']=='shots_on_goal') if name in ('position_shots','archetype_shots','rate_exposure','last_change') else (r['stat']=='points')
                mul=multiplier(f,name,r['home'],force=True) if applies else 1.
                mu=r['mu_candidate']*mul;m=models[r['stat']]
                strike=r['line'] if r['side']=='over' else math.ceil(r['line'])-1
                p=float(m.dist.sf(np.array([strike]),np.array([mu]))[0]);p=p if r['side']=='over' else 1-p
                r[name]=tail_runtime.adjust('nhl','player_'+r['stat'],r['side'],p,r.get('nv'))['prob'] if applies else r['incumbent']
                r[name+'_multiplier']=mul
            rows.append(r)
        if day in queries:receipts.append(dict(cut=day,asof=max((r['date'] for r in state.league),default=None),n_history=len(state.league)))
        state.update(batches.get(day,[]))
        for r in batches.get(day,[]):positions[r['pid']]=r['pos']
    df=pd.DataFrame(rows);results={}
    for name in FLAGS:
        a=df[abs(df[name]-df.incumbent)>1e-10]
        res={}
        for side,z in [('pooled',a),('over',a[a.side=='over']),('under',a[a.side=='under'])]:
            res[side]=dict(before=metrics(z,'incumbent'),after=metrics(z,name),gain=gain(z,name))
        res['decision']='NOT PROMOTED: exploratory chronological replay; fresh confirmation and comparator certification required'
        results[name]=res
        print(name,len(a),res['pooled']['gain'],flush=True)
    (OUT/'O_RESULTS.json').write_text(json.dumps(dict(candidates=results,receipts=receipts,draws=5000,seed=103015,n_rows=len(df),n_games=df.gid.nunique(),n_dates=df.date.nunique()),indent=2,default=lambda x:int(x)))
    df.to_json(OUT/'O_PREDICTIONS.json',orient='records',indent=1)
if __name__=='__main__':main()
