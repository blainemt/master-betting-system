"""Fixed paper-only receiver-under joint study, registered before outcome access."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.special import ndtri
from scipy.stats import poisson

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LOOK = ROOT / 'research/codex_manager/look_ledger/NFL_R27775_RECEIVER_UNDERS_LOOK.jsonl'
PREREG = 'research/codex_buckwild_2026-11-17/round_27775/PREREG.md'


def prepare(d):
    d = d.copy()
    for name in ('receptions', 'targets', 'season', 'week'):
        d[name] = pd.to_numeric(d[name], errors='coerce')
    ok = (d.season_type.eq('REG') & d.position.isin(['WR','TE']) & d.player_id.notna()
          & d.game_id.notna() & d.team.notna())
    for name in ('receptions','targets','season','week'):
        ok &= np.isfinite(d[name]) & (d[name] >= 0) & (d[name] % 1 == 0)
    x = d.loc[ok, ['player_id','game_id','team','season','week','receptions','targets']].copy()
    counts = {'input_rows':len(d), 'invalid_or_other_rows':int((~ok).sum())}
    for keys, name in [(['player_id','game_id'],'duplicate_player_game_rows_removed'),
                       (['player_id','season','week'],'duplicate_player_week_rows_removed')]:
        n = len(x)
        x = x.loc[~x.duplicated(keys,keep=False)].copy()
        counts[name] = n-len(x)
    x = x.sort_values(['player_id','season','week'],kind='stable')
    for col in ('receptions','targets'):
        x['prior_'+col] = x.groupby('player_id',sort=False)[col].transform(
            lambda s: s.shift(1).rolling(8,min_periods=5).mean())
    x = x.loc[x.season.isin([2024,2025]) & x.prior_receptions.notna() & x.prior_targets.notna()].copy()
    g = x.groupby(['game_id','team'])
    bad = g.season.transform('nunique').ne(1) | g.week.transform('nunique').ne(1)
    counts['inconsistent_team_game_rows_removed'] = int(bad.sum())
    x = x.loc[~bad].sort_values(['game_id','team','prior_targets','player_id'],
        ascending=[True,True,False,True],kind='stable')
    x['rank'] = x.groupby(['game_id','team']).cumcount()
    x = x.loc[x['rank'] < 2]
    a=x.loc[x['rank']==0].set_index(['game_id','team'])
    b=x.loc[x['rank']==1].set_index(['game_id','team'])
    cols=['player_id','prior_receptions','prior_targets','receptions']
    pair=a[['season','week']+cols].join(b[cols],how='inner',lsuffix='_1',rsuffix='_2').reset_index()
    counts.update({'pairs':len(pair),'games':int(pair.game_id.nunique()),'selected_player_rows':len(x)})
    return pair, counts


def probabilities(mu1,mu2):
    m1,m2=np.asarray(mu1,float),np.asarray(mu2,float)
    if not (np.isfinite(m1).all() and np.isfinite(m2).all()) or (m1<0).any() or (m2<0).any():
        raise ValueError('invalid means')
    p=np.clip(poisson.cdf(2,m1),1e-9,1-1e-9)
    q=np.clip(poisson.cdf(2,m2),1e-9,1-1e-9)
    a,b=ndtri(p),ndtri(q)
    nodes,weights=np.polynomial.legendre.leggauss(32)
    rho=-0.15
    t=((nodes+1)*rho/2)[:,None]
    density=np.exp(-(a*a-2*t*a*b+b*b)/(2*(1-t*t)))/(2*np.pi*np.sqrt(1-t*t))
    base=p*q
    return p,q,base,base+(rho/2)*(weights[:,None]*density).sum(axis=0)


def calculate(x):
    p,q,base,cand=probabilities(x.prior_receptions_1,x.prior_receptions_2)
    y1=(x.receptions_1.to_numpy()<=2).astype(float)
    y2=(x.receptions_2.to_numpy()<=2).astype(float)
    y=y1*y2
    ids,unique=pd.factorize(x.game_id,sort=True)
    n=len(unique)
    w=np.random.default_rng(27775).multinomial(n,np.full(n,1/n),size=5000)
    denom=w @ np.bincount(ids,minlength=n)
    rows=[]
    for metric in ('brier','log_loss'):
        if metric=='brier':
            a,b=(base-y)**2,(cand-y)**2
        else:
            u,v=np.clip(base,.001,.999),np.clip(cand,.001,.999)
            a=-(y*np.log(u)+(1-y)*np.log1p(-u))
            b=-(y*np.log(v)+(1-y)*np.log1p(-v))
        diff=b-a
        point=float(diff.mean())
        boot=(w @ np.bincount(ids,weights=diff,minlength=n))/denom
        pv=float((1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/5001)
        rows.append({'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),
                     'difference':point,'game_ci_95':np.quantile(boot,[.025,.975]).tolist(),'raw_p':pv})
    order=np.argsort([r['raw_p'] for r in rows]); previous=0.
    for rank,i in enumerate(order):
        previous=max(previous,min(1.,(len(rows)-rank)*rows[i]['raw_p']))
        rows[i]['holm_p']=previous
    band=(cand>=.70)&(cand<=.90)
    return {'metrics':rows,'joint_hit_count':int(y.sum()),'joint_hit_rate':float(y.mean()),
            'baseline_mean_p':float(base.mean()),'candidate_mean_p':float(cand.mean()),
            'first_marginal_mean_p':float(p.mean()),'first_marginal_hit_rate':float(y1.mean()),
            'second_marginal_mean_p':float(q.mean()),'second_marginal_hit_rate':float(y2.mean()),
            'candidate_70_90':{'n':int(band.sum()), 'mean_p':float(cand[band].mean()) if band.any() else None,
                               'hit_rate':float(y[band].mean()) if band.any() else None}}


def main():
    rec=json.loads(LOOK.read_text())
    if rec.get('status')!='PLANNED' or rec.get('round')!=27775: raise RuntimeError('registered look required')
    subprocess.run(['git','cat-file','-e','HEAD:'+PREREG],cwd=ROOT,check=True)
    subprocess.run(['git','diff','--quiet','HEAD','--',PREREG,str(LOOK.relative_to(ROOT))],cwd=ROOT,check=True)
    files=[ROOT/'data/raw'/f'nfl_week_{year}.csv' for year in range(2020,2026)]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    cols=['player_id','game_id','team','season','week','season_type','position','receptions','targets']
    data=pd.concat([pd.read_csv(p,usecols=cols,low_memory=False) for p in files],ignore_index=True)
    x,counts=prepare(data)
    if counts['games']<2: raise RuntimeError('insufficient games')
    out={'registration_commit':'d80f6ce4d','sources_sha256':hashes,'counts':counts,
         'pairs_by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},**calculate(x)}
    (OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__': main()
