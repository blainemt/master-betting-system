"""Registered historical linebacker joint comparison, paper only."""
from pathlib import Path
import hashlib, importlib.util, json, subprocess
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
REG='research/codex_buckwild_2026-11-17/round_27803/PREREG.md'
LOOK='research/codex_manager/look_ledger/NFL_R27803_LB_UNDER_JOINT_LOOK.jsonl'
SCORED=ROOT/'research/codex_manager/look_ledger/NFL_R27803_LB_UNDER_JOINT_SCORED.jsonl'
COMMIT='1cd850e6b'


def prepare(d):
    solo=pd.to_numeric(d.def_tackles_solo,errors='coerce')
    assist=pd.to_numeric(d.def_tackle_assists,errors='coerce')
    season=pd.to_numeric(d.season,errors='coerce'); week=pd.to_numeric(d.week,errors='coerce')
    ok=(d.season_type.eq('REG') & d.position.eq('LB') & d.player_id.notna() & d.game_id.notna()
        & np.isfinite(solo) & np.isfinite(assist) & (solo>=0) & (assist>=0)
        & (solo==np.floor(solo)) & (assist==np.floor(assist)) & np.isfinite(season) & np.isfinite(week))
    x=d.loc[ok,['player_id','game_id','team','season','week']].copy()
    x['season']=season[ok].astype(int); x['week']=week[ok].astype(int)
    x['tackles']=(solo[ok]+assist[ok]).astype(float)
    counts={'input_rows':len(d),'invalid_or_other_rows':int((~ok).sum())}
    for keys,name in [(['player_id','game_id'],'duplicate_game_rows_removed'),(['player_id','season','week'],'duplicate_week_rows_removed')]:
        n=len(x); x=x.loc[~x.duplicated(keys,keep=False)].copy(); counts[name]=n-len(x)
    x=x.sort_values(['player_id','season','week'],kind='stable')
    g=x.groupby('player_id',sort=False).tackles
    x['mu_base']=g.transform(lambda s:s.shift().rolling(8,min_periods=5).mean())
    x['prior_n']=g.transform(lambda s:s.shift().rolling(8,min_periods=5).count())
    x['prior_under']=g.transform(lambda s:s.shift().rolling(8,min_periods=5).apply(lambda a:np.sum(a<6),raw=True))
    x=x.loc[x.season.isin([2024,2025]) & x.mu_base.notna()].copy()
    counts.update({'eligible_player_games':len(x),'games':int(x.game_id.nunique()),'players':int(x.player_id.nunique())})
    return x,counts


def pairs(x):
    n=len(x); x=x.loc[x.team.notna() & x.team.astype(str).str.strip().ne('')].copy()
    missing=n-len(x)
    g=x.groupby(['game_id','team'])
    bad=g.season.transform('nunique').ne(1) | g.week.transform('nunique').ne(1)
    inconsistent=int(bad.sum()); x=x.loc[~bad].copy()
    x['player_key']=x.player_id.astype(str)
    x=x.sort_values(['game_id','team','mu_base','player_key'],ascending=[True,True,False,True],kind='stable')
    x['rank']=x.groupby(['game_id','team']).cumcount()
    a=x[x['rank']==0].set_index(['game_id','team'])
    b=x[x['rank']==1].set_index(['game_id','team'])
    fields=['player_id','season','week','tackles','prior_n','prior_under']
    y=a[fields].join(b[fields],how='inner',lsuffix='_1',rsuffix='_2').reset_index()
    return y,{'missing_team_rows':missing,'inconsistent_team_game_rows':inconsistent,
              'pairs':len(y),'pair_games':int(y.game_id.nunique()),
              'pair_players':int(pd.concat([y.player_id_1,y.player_id_2]).nunique())}


def probabilities(p,q):
    p=np.asarray(p,float); q=np.asarray(q,float)
    if not (np.isfinite(p).all() and np.isfinite(q).all() and ((0<=p)&(p<=1)).all() and ((0<=q)&(q<=1)).all()):
        raise ValueError('invalid marginals')
    return p*q,p*q*(1+.5*(1-p)*(1-q))


def holm(ps):
    out=np.empty(len(ps)); prev=0.
    for rank,i in enumerate(np.argsort(ps)):
        prev=max(prev,min(1.,(len(ps)-rank)*ps[i])); out[i]=prev
    return out


def calculate(x):
    p=(1+x.prior_under_1.to_numpy())/(2+x.prior_n_1.to_numpy())
    q=(1+x.prior_under_2.to_numpy())/(2+x.prior_n_2.to_numpy())
    base,cand=probabilities(p,q)
    y1=(x.tackles_1.to_numpy()<6).astype(float); y2=(x.tackles_2.to_numpy()<6).astype(float); y=y1*y2
    ids,games=pd.factorize(x.game_id,sort=True); n=len(games)
    if n<2: raise ValueError('insufficient games')
    weights=np.random.default_rng(27803).multinomial(n,np.full(n,1/n),size=5000)
    denominator=weights @ np.bincount(ids,minlength=n)
    metrics=[]; ps=[]
    for metric in ('brier','log_loss'):
        if metric=='brier': a,b=(base-y)**2,(cand-y)**2
        else:
            u,v=np.clip(base,.001,.999),np.clip(cand,.001,.999)
            a=-(y*np.log(u)+(1-y)*np.log1p(-u)); b=-(y*np.log(v)+(1-y)*np.log1p(-v))
        delta=b-a; point=float(delta.mean())
        boot=(weights @ np.bincount(ids,weights=delta,minlength=n))/denominator
        ps.append((1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/5001)
        metrics.append({'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),'difference':point,'game_ci_95':np.quantile(boot,[.025,.975]).tolist()})
    for m,pval in zip(metrics,holm(ps)): m['holm_p']=float(pval)
    band=(cand>=.70)&(cand<=.90)
    return {'metrics':metrics,'baseline_mean_p':float(base.mean()),'candidate_mean_p':float(cand.mean()),
      'joint_hit_rate':float(y.mean()),'joint_hits':int(y.sum()),'marginal_1_mean_p':float(p.mean()),
      'marginal_1_hit_rate':float(y1.mean()),'marginal_2_mean_p':float(q.mean()),'marginal_2_hit_rate':float(y2.mean()),
      'candidate_band_70_90':{'n':int(band.sum()),'mean_p':float(cand[band].mean()) if band.any() else None,'hit_rate':float(y[band].mean()) if band.any() else None}}


def main():
    if (HERE/'results.json').exists() or SCORED.exists(): raise RuntimeError('already scored')
    for path in (REG,LOOK):
        if subprocess.check_output(['git','show',COMMIT+':'+path],cwd=ROOT)!=(ROOT/path).read_bytes(): raise RuntimeError('committed registration mismatch')
    look=json.loads((ROOT/LOOK).read_text())
    if look['status']!='PLANNED' or look['sample_look_index']!=3: raise RuntimeError('invalid look')
    paths=[ROOT/'data/raw'/f'nfl_week_{y}.csv' for y in range(2020,2026)]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    old=json.loads((ROOT/'research/codex_buckwild_2026-11-17/round_27792/results.json').read_text())
    if hashes!=old['sources_sha256']: raise RuntimeError('source hash changed')
    cols=['player_id','game_id','team','season','week','season_type','position','def_tackles_solo','def_tackle_assists']
    d=pd.concat([pd.read_csv(p,usecols=cols,low_memory=False) for p in paths],ignore_index=True)
    x,counts=prepare(d)
    spec=importlib.util.spec_from_file_location('oldstudy',ROOT/'research/codex_buckwild_2026-11-17/round_27792/study.py')
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    previous,oldcounts=mod.prepare(d)
    if counts!=oldcounts or counts!=old['counts']: raise RuntimeError('R27792 counts changed')
    k=['player_id','game_id','season','week']
    if not x[k].sort_values(k).reset_index(drop=True).equals(previous[k].sort_values(k).reset_index(drop=True)): raise RuntimeError('R27792 cohort identity changed')
    pair,pair_counts=pairs(x)
    if pair.empty: raise RuntimeError('no pairs')
    out={'prereg_commit':COMMIT,'sources_sha256':hashes,'cohort_counts':counts,'pair_counts':pair_counts,
         'pairs_by_season':{str(k):int(v) for k,v in pair.groupby('season_1').size().items()},**calculate(pair)}
    with (HERE/'results.json').open('x') as f: json.dump(out,f,indent=2);f.write('\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__': main()
