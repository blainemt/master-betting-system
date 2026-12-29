"""Stream cached NHL games, frozen xG fit, O2 distinct candidates on real strikes."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
import sys,json,gzip,math,pickle,hashlib
from pathlib import Path
from collections import defaultdict,Counter
from datetime import datetime
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'scripts'),str(ROOT/'models/v2/nhl'),str(ROOT/'models/v2/market')]
from engine.matchup.nhl_O2_features import *
from engine.matchup.nhl_o_pbp import market_quote
from matchup_o_replay import metrics
from engine import tail_runtime
from v3_common import travel,CITIES
import numpy as np
import pandas as pd
OUT=ROOT/'research/loop_runs/matchup_2026-10-30'
CACHE=ROOT/'data/raw/matchup_O2';CACHE.mkdir(exist_ok=True)

def read(p):
    with gzip.open(p,'rt') if p.suffix=='.gz' else open(p) as f:return json.load(f)

def paths(kind):
    roots=([ROOT/'data/raw/nhl_pbp',CACHE/'pbp'] if kind=='pbp' else [ROOT/'data/raw/nhl_box',ROOT/'data/raw/nhl_v2/box'])
    found={}
    for root in roots:
        for p in root.glob('*.json*'):
            gid=p.name.split('.')[0]
            if gid not in found:found[gid]=p
    return list(found.values())

def absolute_travel(a,b):
    km,_,missing=travel(a,b)
    return km,abs(CITIES[b][2]-CITIES[a][2]) if not missing else 0,missing

def bootstrap(z,col,seed=103022):
    if not len(z):return None
    p=np.clip(z.incumbent.to_numpy(float),1e-8,1-1e-8);q=np.clip(z[col].to_numpy(float),1e-8,1-1e-8);y=z.y.to_numpy(float)
    d=np.c_[(p-y)**2-(q-y)**2,-y*np.log(p)-(1-y)*np.log1p(-p)+y*np.log(q)+(1-y)*np.log1p(-q)]
    codes,ids=pd.factorize(z.gid);s=np.zeros((len(ids),2));np.add.at(s,codes,d);n=np.bincount(codes)
    rng=np.random.default_rng(seed);draws=[]
    for _ in range(50):
        ix=rng.integers(0,len(ids),(100,len(ids)));draws.append(s[ix].sum(1)/n[ix].sum(1)[:,None])
    draws=np.concatenate(draws)
    return {k:dict(gain=float(d[:,i].mean()),ci95=np.quantile(draws[:,i],[.025,.975]).tolist()) for i,k in enumerate(('brier','ll'))}

def selector(z,col,n):
    if not len(z):return dict(n=0)
    before=z.sort_values('incumbent',ascending=False,kind='stable').groupby('date').head(n)
    after=z.sort_values(col,ascending=False,kind='stable').groupby('date').head(n)
    ids=sorted(set(before.gid)|set(after.gid));v=np.zeros((len(ids),4))
    for j,g in enumerate(ids):
        a=before[before.gid==g];b=after[after.gid==g];v[j]=[a.y.sum(),len(a),b.y.sum(),len(b)]
    rng=np.random.default_rng(103022);draws=[]
    for _ in range(50):
        ix=rng.integers(0,len(ids),(100,len(ids)));a=v[ix].sum(1);good=(a[:,1]>0)&(a[:,3]>0);draws.extend((a[good,2]/a[good,3]-a[good,0]/a[good,1]).tolist())
    return dict(n_before=len(before),n_after=len(after),before=float(before.y.mean()),after=float(after.y.mean()),delta=float(after.y.mean()-before.y.mean()),ci95=np.quantile(draws,[.025,.975]).tolist(),draws=len(draws))

def main():
    # Explicit protocol digest establishes formulas before outcomes; cache fingerprint
    # makes extraction invalidation deterministic without keeping raw games in memory.
    sources=sorted(paths('pbp'));manifest=[];index=[]
    for p in sources:
        d=read(p)
        if d.get('gameState') not in ('OFF','FINAL'):continue
        day=ptday(d)
        if day>'2026-10-29':continue
        index.append((day,p));manifest.append(dict(path=str(p.relative_to(ROOT)),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),date=day,gid=d['id']))
    xg=XG()
    for day,p in sorted(index):
        if day<'2025-07-01':xg.fit_game(read(p))
    assert xg.max_date<'2025-07-01'
    (OUT/'O2_XG_FIT.json').write_text(json.dumps(xg.serial(),indent=1))
    print('xg fit',xg.max_date,xg.total,flush=True)
    state=State();shotvalid=Counter();boxlookup={};boxes=[]
    for p in paths('box'):
        d=read(p)
        if d.get('gameState') not in ('OFF','FINAL') or not d.get('playerByGameStats'):continue
        day=ptday(d)
        if day>'2026-10-29':continue
        boxes.append((day,p));boxlookup[int(d['id'])]=p
    # Rink history only uses official shots; located-shot missingness never the count.
    for day,p in sorted(boxes):state.add_box(read(p))
    for day,p in sorted(index):
        d=read(p);r=extract(d,xg)
        for side in ('awayTeam','homeTeam'):
            tm=d[side]['abbrev'];r['teams'].setdefault(tm,{})['official_shots']=d[side].get('sog')
        state.add_pbp(r)
        if day>='2025-07-01':
            for s in shots(d):
                pred=xg.predict(s['key']);shotvalid['n']+=1;shotvalid['goals']+=s['goal'];shotvalid['expected']+=pred
                shotvalid['brier']+=(pred-s['goal'])**2;shotvalid['ll']+=-s['goal']*math.log(pred)-(1-s['goal'])*math.log1p(-pred)
    saved=json.load(open(OUT/'O_PREDICTIONS.json'));models={st:pickle.load(open(ROOT/f'models/v2/nhl/artifacts/p0/player_{st}.pkl','rb')) for st in ('points','shots_on_goal')}
    rows=[];excluded=[];receipts=[];f_cache={}
    for r0 in saved:
        r=dict(r0);gid=int(r['gid']);pid=int(r['pid']);cut=r['feature_cut']
        if gid not in boxlookup:excluded.append(dict(gid=gid,pid=pid,reason='no native box'));continue
        d=read(boxlookup[gid]);targetday=ptday(d)
        capture=datetime.fromisoformat(r['capture'].replace('Z','+00:00')).astimezone(PT).date().isoformat()
        assert cut<=min(targetday,capture)
        assert models[r['stat']].train_max_date<cut and xg.max_date<cut
        found=[(side,p) for side in ('awayTeam','homeTeam') for group in ('forwards','defense') for p in d['playerByGameStats'][side].get(group,[]) if p['playerId']==pid]
        if len(found)!=1:excluded.append(dict(gid=gid,pid=pid,reason='ambiguous target membership'));continue
        side,p=found[0];other='awayTeam' if side=='homeTeam' else 'homeTeam'
        if d[side]['abbrev']!=r['team'] or d[other]['abbrev']!=r['opp']:
            excluded.append(dict(gid=gid,pid=pid,reason='target team/opponent mismatch'));continue
        oracle=next((g['playerId'] for g in d['playerByGameStats'][other].get('goalies',[]) if g.get('starter') is True),None)
        key=(pid,gid,cut)
        if key not in f_cache:
            f=state.features(pid,r['position'],r['team'],r['opp'],r['home'],cut,oracle,absolute_travel)
            assert f['asof']<cut and f['pbp_asof']<cut
            f_cache[key]=f;receipts.append(dict(pid=pid,gid=gid,cut=cut,target_pt=targetday,capture_pt=capture,oracle_starter=oracle,**f))
        f=f_cache[key];r['O2_feature_asof']=f['asof'];r['O2_pbp_asof']=f['pbp_asof']
        for name in NAMES:
            stat='shots_on_goal' if name in ('penalty_shots','rink_shots','travel_shots') else 'points'
            applies=r['stat']==stat
            if name.startswith('oracle_') and oracle is None:applies=False
            mul=multiplier(f,name,force=True) if applies else 1.
            if not applies or abs(mul-1)<1e-13:r[name]=r['incumbent'];r[name+'_multiplier']=1.;continue
            mu=r['mu_candidate']*mul;model=models[stat]
            strike=r['line'] if r['side']=='over' else math.ceil(r['line'])-1
            prob=float(model.dist.sf(np.array([strike]),np.array([mu]))[0]);prob=prob if r['side']=='over' else 1-prob
            r[name]=tail_runtime.adjust('nhl','player_'+stat,r['side'],prob,market_quote(r.get('nv')))['prob']
            r[name+'_multiplier']=mul
        rows.append(r)
    df=pd.DataFrame(rows);results={};selectors={}
    for name in NAMES:
        a=df[abs(df[name]-df.incumbent)>1e-10];res={}
        for side,z in [('pooled',a),('over',a[a.side=='over']),('under',a[a.side=='under'])]:
            res[side]=dict(before=metrics(z,'incumbent'),after=metrics(z,name),gain=bootstrap(z,name))
        ga=res['pooled']['gain'];passed=bool(ga and all(ga[k]['ci95'][0]>0 for k in ('brier','ll')))
        res['loss_screen_pass']=passed;res['decision']='UNPROMOTED: '+('oracle target-box identity unavailable pregame' if name.startswith('oracle_') else 'exploratory reused dates, fresh prospective confirmation absent' if passed else 'joint proper-score CI gate failed or no affected data')
        results[name]=res;selectors[name]={side:{str(n):selector(z,name,n) for n in (5,10,20)} for side,z in [('pooled',a),('over',a[a.side=='over']),('under',a[a.side=='under'])]}
        print(name,len(a),res['pooled']['gain'],res['decision'],flush=True)
    report=dict(candidates=results,n_rows=len(df),n_games=int(df.gid.nunique()),n_dates=int(df.date.nunique()),excluded=excluded,source_games=len(index),source_min=min(d for d,_ in index),source_max=max(d for d,_ in index),box_games=len(boxes),draws=5000,seed=103022,xg_train_max=xg.max_date,xg_train_shots=xg.total[1],xg_later_shot_validation=dict(shotvalid),prereg_sha256=hashlib.sha256((OUT/'O2_PREREG.md').read_bytes()).hexdigest(),protocol='exploratory current-recipe real-strike replay; oracle separately labeled; no promotion')
    (OUT/'O2_RESULTS.json').write_text(json.dumps(report,indent=2,default=int,allow_nan=False))
    (OUT/'O2_SELECTOR_RESULTS.json').write_text(json.dumps(selectors,indent=2,default=int,allow_nan=False))
    (OUT/'O2_RECEIPTS.json').write_text(json.dumps(receipts,indent=1,default=int,allow_nan=False))
    (OUT/'O2_SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=1))
    df.to_json(OUT/'O2_PREDICTIONS.json',orient='records',indent=1)
    print('O2 retained',len(df),'rows',df.gid.nunique(),'games',df.date.nunique(),'dates; excluded',len(excluded),flush=True)
if __name__=='__main__':main()
