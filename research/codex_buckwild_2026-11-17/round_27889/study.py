"""One-shot paper-only joint-probability study on archived NFL seasons."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NFL_R27889_OPPOSING_RB_QB_LOOK.jsonl'
SCORED = LEDGER / 'NFL_R27889_OPPOSING_RB_QB_SCORED.jsonl'


def check_hashes():
    for line in (OUT/'inputs.sha256').read_text().splitlines():
        digest, name = line.split(None, 1)
        if hashlib.sha256((ROOT/name.strip()).read_bytes()).hexdigest() != digest:
            raise ValueError('changed input: '+name)


def prepare(data):
    d = data.copy()
    for col in ['season', 'week', 'carries', 'attempts']:
        d[col] = pd.to_numeric(d[col], errors='coerce')
    ids = ['player_id', 'game_id', 'team', 'opponent_team']
    ok = d.season_type.eq('REG') & d.position.isin(['RB','QB'])
    for col in ids:
        ok &= d[col].notna() & d[col].astype('string').str.strip().ne('')
    ok &= d.season.between(2020,2025) & d.week.between(1,18)
    ok &= (d.season % 1 == 0) & (d.week % 1 == 0)
    stat = d.carries.where(d.position.eq('RB'), d.attempts)
    ok &= np.isfinite(stat) & (stat >= 0) & (stat % 1 == 0)
    d = d.loc[ok].copy()
    for key in [['player_id','game_id'], ['player_id','season','week']]:
        d = d.loc[~d.duplicated(key, keep=False)].copy()
    d['stat'] = d.carries.where(d.position.eq('RB'), d.attempts)
    d['event'] = np.where(d.position.eq('RB'), d.stat >= 15, d.stat < 30).astype(int)
    d = d.sort_values(['player_id','season','week'],kind='stable')
    grp = d.groupby('player_id',sort=False)
    d['prior_mean'] = grp.stat.transform(lambda s: s.shift(1).rolling(8,min_periods=5).mean())
    d['prior_n'] = grp.event.transform(lambda s: s.shift(1).rolling(8,min_periods=5).count())
    d['prior_hits'] = grp.event.transform(lambda s: s.shift(1).rolling(8,min_periods=5).sum())
    d['prob'] = (1+d.prior_hits)/(2+d.prior_n)
    # Establish reciprocity and season/week consistency before selecting players.
    mapping = d[['game_id','team','opponent_team','season','week']].drop_duplicates()
    counts = mapping.groupby('game_id').size()
    mapping = mapping[mapping.game_id.map(counts).eq(2)]
    paired = mapping.merge(mapping, left_on=['game_id','opponent_team'],
                           right_on=['game_id','team'], suffixes=('', '_opp'))
    paired = paired[(paired.team == paired.opponent_team_opp) &
                    (paired.season == paired.season_opp) & (paired.week == paired.week_opp)]
    valid = paired[['game_id','team','opponent_team']].drop_duplicates()
    d = d.merge(valid, on=['game_id','team','opponent_team'], how='inner', validate='many_to_one')
    d = d[d.prior_mean.notna()].sort_values(['game_id','team','position','prior_mean','player_id'],
        ascending=[True,True,True,False,True],kind='stable')
    d = d.drop_duplicates(['game_id','team','position'], keep='first')
    rb = d[d.position.eq('RB')].copy()
    qb = d[d.position.eq('QB')].copy()
    x = rb.merge(qb, left_on=['game_id','opponent_team'], right_on=['game_id','team'],
                 suffixes=('_rb','_qb'), validate='one_to_one')
    if not (x.team_rb.eq(x.opponent_team_qb) & x.season_rb.eq(x.season_qb) & x.week_rb.eq(x.week_qb)).all():
        raise ValueError('inconsistent reciprocal game mapping')
    x['p'] = x.prob_rb
    x['q'] = x.prob_qb
    x['baseline'] = x.p*x.q
    x['candidate'] = x.baseline*(1-.5*(1-x.p)*(1-x.q))
    x['y'] = x.event_rb*x.event_qb
    return x


def score(x, draws=5000):
    y = x.y.to_numpy(dtype=float)
    ids, games = pd.factorize(x.game_id, sort=True)
    n = len(games)
    if n < 20 or len(np.unique(y)) != 2:
        raise ValueError('insufficient games or outcome variation')
    weights = np.random.default_rng(27889).multinomial(n,np.full(n,1/n),size=draws)
    denominator = weights@np.bincount(ids,minlength=n)
    rows = []
    for metric in ('brier','log_loss'):
        a,b = x.baseline.to_numpy(),x.candidate.to_numpy()
        if metric == 'brier':
            la,lb=(a-y)**2,(b-y)**2
        else:
            a,b=np.clip(a,.001,.999),np.clip(b,.001,.999)
            la=-(y*np.log(a)+(1-y)*np.log1p(-a))
            lb=-(y*np.log(b)+(1-y)*np.log1p(-b))
        delta=lb-la
        point=float(delta.mean())
        boot=(weights@np.bincount(ids,weights=delta,minlength=n))/denominator
        raw=float((1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/(draws+1))
        rows.append(dict(metric=metric,baseline=float(la.mean()),candidate=float(lb.mean()),
                         difference=point,game_ci_95=np.quantile(boot,[.025,.975]).tolist(),raw_p=raw))
    prev=0.
    for rank,i in enumerate(np.argsort([r['raw_p'] for r in rows])):
        prev=max(prev,min(1.,(len(rows)-rank)*rows[i]['raw_p']))
        rows[i]['holm_p']=prev
    for row in rows: del row['raw_p']
    band=x.candidate.between(.7,.9,inclusive='both')
    return dict(metrics=rows,pairs=len(x),games=n,seasons={str(k):int(v) for k,v in x.groupby('season_rb').size().items()},
       rb_mean=float(x.p.mean()),rb_hit=float(x.event_rb.mean()),qb_mean=float(x.q.mean()),qb_hit=float(x.event_qb.mean()),
       joint_baseline_mean=float(x.baseline.mean()),joint_candidate_mean=float(x.candidate.mean()),joint_hit=float(x.y.mean()),
       joint_hits=int(x.y.sum()),band_n=int(band.sum()),band_mean=float(x.loc[band,'candidate'].mean()) if band.any() else None,
       band_hit=float(x.loc[band,'y'].mean()) if band.any() else None)


def main():
    if (OUT/'results.json').exists() or SCORED.exists():
        raise ValueError('one-shot study already scored')
    look=json.loads(LOOK.read_text())
    if look['status']!='PLANNED' or look['round']!=27889:
        raise ValueError('planned look missing')
    for path in [OUT/'PREREG.md',OUT/'inputs.sha256',OUT/'study.py',OUT/'test_study.py',LOOK]:
        name=str(path.relative_to(ROOT))
        subprocess.run(['git','cat-file','-e','HEAD:'+name],cwd=ROOT,check=True)
        subprocess.run(['git','diff','--quiet','HEAD','--',name],cwd=ROOT,check=True)
    if hashlib.sha256((OUT/'PREREG.md').read_bytes()).hexdigest()!=look['prereg_sha256']:
        raise ValueError('preregistration changed')
    check_hashes()
    cols=['player_id','position','season','week','season_type','game_id','team','opponent_team','carries','attempts']
    data=pd.concat([pd.read_csv(ROOT/'data/raw'/f'nfl_week_{year}.csv',usecols=cols,low_memory=False) for year in range(2020,2026)],ignore_index=True)
    x=prepare(data)
    x=x[x.season_rb.isin([2024,2025])].copy()
    result=score(x)
    check_hashes()
    with (OUT/'results.json').open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
