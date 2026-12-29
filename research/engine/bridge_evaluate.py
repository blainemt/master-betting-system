"""All eligible basketball holdout games; one 100k score table at a time."""
import argparse
from collections import defaultdict
from dataclasses import replace
from itertools import groupby
from pathlib import Path
import gzip
import hashlib
import json
import math
import resource
import numpy as np
import pandas as pd
from .sources import ROOT, PriorState, load_games
from .scorelaw import attach
from .sports import basketball_scores
from .api import wilson

TAILS=(.85,.90,.95,.97,.99,1.000001)
PANEL=ROOT/'research/gamelines_rebuild_2026_11_04'
MODELS=('original','bridge','current')


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):
            h.update(b)
    return h.hexdigest()


class Summary:
    def __init__(self):
        self.groups={}

    def add(self,key,row):
        g=self.groups.setdefault(key,dict(n=0,games={},days={},models={
            m:dict(log_loss=0.,brier=0.,tails={}) for m in MODELS}))
        g['n']+=1
        losses={}
        for model in MODELS:
            p=float(row[model]); y=row['y']; pc=np.clip(p,1e-6,1-1e-6)
            loss=-y*math.log(pc)-(1-y)*math.log1p(-pc)
            losses[model]=loss
            m=g['models'][model];m['log_loss']+=loss;m['brier']+=(p-y)**2
            for low,high in zip(TAILS,TAILS[1:]):
                if low<=p<high:
                    t=m['tails'].setdefault(str(low),{})
                    value=(row['hash'],p,y)
                    if row['gid'] not in t or value[0]<t[row['gid']][0]:
                        t[row['gid']]=value
        v=g['games'].setdefault(row['gid'],[0.,0.,0,row['date']])
        v[0]+=losses['bridge']-losses['original']
        v[1]+=losses['bridge']-losses['current'];v[2]+=1

    def result(self):
        out={};rng=np.random.default_rng(5202)
        for key,g in sorted(self.groups.items()):
            models={}
            for name,m in g['models'].items():
                tails={}
                for low,values in sorted(m['tails'].items()):
                    a=list(values.values());n=len(a);p=np.mean([v[1] for v in a]);wins=sum(v[2] for v in a)
                    tails[low]=dict(games=n,claim=float(p),hit_rate=wins/n,wilson_lower=wilson(wins,n)[0],
                        descriptive_statistical_gate=n>=200 and wilson(wins,n)[0]>=p-.02,certified=False)
                models[name]=dict(log_loss=m['log_loss']/g['n'],brier=m['brier']/g['n'],tails=tails)
            day=defaultdict(list)
            game=[]
            for v in g['games'].values():
                delta=np.array(v[:2])/v[2];game.append(delta);day[v[3]].append(delta)
            game=np.array(game)
            # Resample entire dates, preserving equal game weighting in each draw.
            day_sums=np.array([np.sum(v,axis=0) for v in day.values()])
            day_n=np.array([len(v) for v in day.values()]);boot=[]
            for _ in range(2000):
                idx=rng.integers(0,len(day_n),len(day_n))
                boot.append(day_sums[idx].sum(0)/day_n[idx].sum())
            boot=np.array(boot)
            comparisons={}
            for j,name in enumerate(('original','current')):
                comparisons['bridge_minus_'+name]=dict(game_weighted_delta=float(game[:,j].mean()),
                    date_cluster_ci95=np.quantile(boot[:,j],[.025,.975]).tolist())
            out[key]=dict(contracts=g['n'],games=len(game),dates=len(day),models=models,comparisons=comparisons)
        return out


def probability(scores,contract):
    # Small integer histograms avoid sorting 100k draws for every queried rung.
    h,a=scores.T
    values={'ML':h-a,'SPREAD':h-a,'TOTAL':h+a,'TEAM_TOTAL':h if contract.get('team')=='home' else a}[contract['market']]
    if contract['market'] in ('ML','SPREAD'):
        if contract['selection']=='away': values=-values
        values=values+contract['line']
    else:
        values=values-contract['line']
        if contract['selection']=='under':values=-values
    wins=int((values>0).sum());losses=int((values<0).sum())
    return wins/(wins+losses) if wins+losses else None


def cdf_table(scores):
    h,a=scores.T
    out={}
    for key,value in [('margin',h-a),('total',h+a),('home',h),('away',a)]:
        lo=int(value.min());hist=np.bincount(value-lo);out[key]=(lo,np.r_[0,np.cumsum(hist)],len(value))
    return out


def cdf_probability(table,c):
    market,side,line=c['market'],c['selection'],float(c['line'])
    key='margin' if market in ('ML','SPREAD') else 'total' if market=='TOTAL' else c['team']
    lo,cdf,n=table[key]
    threshold=-line if market in ('ML','SPREAD') else line
    reverse=side in ('away','under')
    if market in ('ML','SPREAD') and side=='away':threshold=line
    def leq(x):
        return int(cdf[min(max(math.floor(x)-lo+1,0),len(cdf)-1)])
    lower=leq(math.ceil(threshold)-1);upper=n-leq(threshold)
    wins,losses=(lower,upper) if reverse else (upper,lower)
    return wins/(wins+losses) if wins+losses else None


def native_cbb_contract(r):
    kind=r['kind']
    if kind not in ('moneyline','spread','total'):
        return None
    a=r['selected_side']=='home_or_over'
    market={'moneyline':'ML','spread':'SPREAD','total':'TOTAL'}[kind]
    side=('home' if a else 'away') if kind!='total' else ('over' if a else 'under')
    line=float(r['line'])*(-1 if kind=='spread' and a else 1)
    return dict(gid=str(r['game_id']),date=r['game_day'],market=market,selection=side,
        team=None,line=line,offered=True,outcome='win' if r['y']==1 else 'loss',p=float(r['p']),
        eligible_oos=True,calibration_cutoff=None,benchmark='native_cbb_selected')


def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    histories,manifest=load_games();summary=Summary();joint_summary=Summary();inventory={};exceptions=[]
    for sport,label in [('nba','nba'),('ncaab','cbb')]:
        path=PANEL/f'{label}_walkforward_games.parquet';sha=digest(path);manifest[str(path.relative_to(ROOT))]=sha
        cols=['sport','gid','date','home','away','home_mean','away_mean','cov_hh','cov_aa','cov_ha',
              'features_asof','mean_fit_cutoff','variance_cutoff','eligible_oos','season']
        laws={str(r['gid']):r for r in pd.read_parquet(path,columns=cols).to_dict('records')
              if '2025-10-01'<=r['date']<'2026-11-05' and r['eligible_oos']}
        cp=PANEL/f'{label}_walkforward_contracts.parquet';manifest[str(cp.relative_to(ROOT))]=digest(cp)
        cols=['gid','date','market','selection','team','line','offered','outcome','p','eligible_oos','calibration_cutoff']
        cs=pd.read_parquet(cp,columns=cols,filters=[('date','>=','2025-10-01'),('date','<','2026-11-05')])
        cs=cs[cs.eligible_oos & cs.outcome.isin(['win','loss'])]
        contracts={str(gid):f.to_dict('records') for gid,f in cs.groupby('gid',sort=False)};del cs
        if sport=='ncaab':
            native_path=ROOT/'data/cbb/oos_contracts.parquet'
            manifest[str(native_path.relative_to(ROOT))]=digest(native_path)
            for value in pd.read_parquet(native_path).to_dict('records'):
                if not ('2025-10-01'<=value['game_day']<'2026-11-05'):continue
                value=native_cbb_contract(value)
                if value: contracts.setdefault(value['gid'],[]).append(value)
        state=PriorState(sport);n=0;new_season=max(r['season'] for r in histories[sport]);available=0
        with gzip.open(out/f'{sport}_contracts.jsonl.gz','xt') as handle, gzip.open(out/f'{sport}_joints.jsonl.gz','xt') as jhandle:
            for day,batch in groupby(histories[sport],key=lambda r:r['date']):
                batch=list(batch)
                for row in batch:
                    gid=row['gid']
                    if not ('2025-10-01'<=day<'2026-11-05') or row['home_score'] is None:continue
                    available+=1
                    if gid not in laws:continue
                    base=state.build(row)
                    try: challenger=attach(base,laws[gid],source=str(path.relative_to(ROOT)),source_sha256=sha)
                    except (ValueError,TypeError) as exc:exceptions.append(f'{sport}/{gid}: {exc}');continue
                    # Shared RNG seed across versions reduces comparison MC noise.
                    seed=5202+int(hashlib.sha256((sport+gid).encode()).hexdigest()[:8],16)
                    original=basketball_scores(base,100000,np.random.default_rng(seed))[0]
                    bridge=basketball_scores(challenger,100000,np.random.default_rng(seed))[0]
                    tables=[cdf_table(v) for v in (original,bridge)]
                    for c in contracts.get(gid,[]):
                        if isinstance(c['calibration_cutoff'],str) and c['calibration_cutoff']>=day:
                            exceptions.append(f'{sport}/{gid}: calibration cutoff not prior');continue
                        if c.get('benchmark')=='native_cbb_selected':
                            from .backtest import truth
                            from .types import Leg
                            leg=Leg({'ML':'moneyline','SPREAD':'spread','TOTAL':'total'}[c['market']],c['selection'],c['line'])
                            if truth(row,leg)!=int(c['outcome']=='win'):
                                exceptions.append(f'{sport}/{gid}: native truth mismatch');continue
                        identity=json.dumps([gid,c['market'],c['selection'],c['team'],c['line']],separators=(',',':'))
                        rr=dict(gid=gid,date=day,market=c['market'],side=c['selection'],line=c['line'],team=c['team'],
                            original=cdf_probability(tables[0],c),bridge=cdf_probability(tables[1],c),current=c['p'],
                            y=int(c['outcome']=='win'),offered=bool(c['offered']),benchmark=c.get('benchmark','repaired_game_line'),
                            hash=hashlib.sha256(identity.encode()).hexdigest())
                        if rr['original'] is None or rr['bridge'] is None:continue
                        kind='offered' if rr['offered'] else 'synthetic'
                        key=f'{sport}:{c["market"]}:{kind}' + (':native' if c.get('benchmark')=='native_cbb_selected' else '')
                        summary.add(key,rr)
                        if row['season']==new_season:summary.add(key+':current-season',rr)
                        handle.write(json.dumps(rr,allow_nan=False)+'\n')
                    sd=base.score_sd;hm,am=base.home_mean,base.away_mean
                    pairs=[('home_win_and_home_over',[dict(market='ML',selection='home',line=0),
                            dict(market='TEAM_TOTAL',selection='over',team='home',line=math.floor(hm-sd)+.5)]),
                           ('total_under_and_home_under',[dict(market='TOTAL',selection='under',line=math.floor(hm+am+1.28*2**.5*sd)+.5),
                            dict(market='TEAM_TOTAL',selection='under',team='home',line=math.floor(hm+1.28*sd)+.5)])]
                    for name,pair in pairs:
                        probabilities=[]
                        for score in (original,bridge):
                            mask=np.ones(len(score),bool)
                            for c in pair:
                                h,a=score.T
                                v=h-a if c['market']=='ML' else h+a-c['line'] if c['market']=='TOTAL' else h-c['line']
                                mask &= v<0 if c['selection']=='under' else v>0
                            probabilities.append(float(mask.mean()))
                        h,a=row['home_score'],row['away_score'];hits=[]
                        for c in pair:
                            v=h-a if c['market']=='ML' else h+a-c['line'] if c['market']=='TOTAL' else h-c['line']
                            hits.append(v<0 if c['selection']=='under' else v>0)
                        jr=dict(gid=gid,date=day,original=probabilities[0],bridge=probabilities[1],
                            current=probabilities[0],y=int(all(hits)),hash=hashlib.sha256((gid+name).encode()).hexdigest())
                        joint_summary.add(sport+':'+name,jr);jhandle.write(json.dumps(dict(jr,legs=pair))+'\n')
                    n+=1
                    if n%500==0:print(sport,n,'100k-score comparisons',flush=True)
                for row in batch:state.update(row,[])
        inventory[sport]=dict(eligible_holdout_games=available,scored_games=n,score_law_rows=len(laws))
        del contracts,laws
        print(sport,'done',n,'RSS peak KiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
    joint_results=joint_summary.result()
    for v in joint_results.values():
        v['models'].pop('current',None)
        v['comparisons'].pop('bridge_minus_current',None)
    result=dict(marker='engine_round_2',simulations_per_game=100000,inventory=inventory,
        marginal=summary.result(),joint_diagnostics=joint_results,exceptions=exceptions,
        decision='RESEARCH_ONLY',promoted=[],certified_buckets=[],
        caveats=['retrospective design; not untouched future confirmation','synthetic thresholds do not certify offered tails',
                 'current is archived repaired game-line marginal model; joint current column aliases original and is not a current joint benchmark',
                 'bridge uses raw score law, not marginal Platt transform','no offered execution, CLV or ROI measured'])
    (out/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    (out/'input_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('saved',out,'peak_rss_kib',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);run(p.parse_args().out)
