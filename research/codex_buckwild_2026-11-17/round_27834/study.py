"""One registered, historical-only offensive-lineman snap-share comparison."""
from pathlib import Path
import hashlib
import json
import subprocess

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NFL_R27834_OL_SNAP_RECENCY_LOOK.jsonl'
SCORED = LEDGER / 'NFL_R27834_OL_SNAP_RECENCY_SCORED.jsonl'
FAMILY = 'nfl|offensive_linemen_snap_share_90|half_life4_binary_recency'
SAMPLE = 'NFL-OL-SNAP-PCT-90-2024-2025-PRIOR10'
EXPECTED = ['512e35f17d076eb5d99b933c4a144eb95dcddf40c0320dbb397cae3c35683716','8e4dae054a4749cf2d4919508d9161a6068fd67509979aefa385bfb3803d0ee5','0018a4833fbf0f825286c1c27450c6254391b548d6c55bcde728e93e4816815a','303b61aa5c33ffda863f93a750fc14483f397f9187ad502b1ce71e9b516a64c0','a2aa58efe093f8aa0ad5aadf09f81d8ec690a1183bd2dde68d20e7f109a9c335','3fc2deb0e9ad86d34d4578cb80bb21c95253e088ee22ca028adf46f7485eff1f']
INPUTS = [ROOT / f'data/raw/nfl_v2/snap_counts_{s}.csv' for s in range(2020,2026)]
COLS = ['game_id','season','game_type','week','pfr_player_id','position','team','opponent','offense_snaps','offense_pct']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def custody():
    if SCORED.exists() or (HERE / 'results.json').exists():
        raise RuntimeError('Look already scored')
    for path in (HERE/'PREREG.md', LOOK):
        if subprocess.check_output(['git','show',f'8d800fbbd:{path.relative_to(ROOT)}'],cwd=ROOT) != path.read_bytes():
            raise RuntimeError('Registration changed')
    for path in LEDGER.glob('*SCORED.jsonl'):
        for line in path.read_text().splitlines():
            rec=json.loads(line)
            if rec.get('family_id') == FAMILY or rec.get('sample_id') == SAMPLE:
                raise RuntimeError(f'Prior family/sample score: {path}')
    if [sha(p) for p in INPUTS] != EXPECTED:
        raise RuntimeError('Input hash changed')


def weighted_previous(a):
    a = a[np.isfinite(a)]
    w = np.exp2(-np.arange(len(a)-1,-1,-1)/4.)
    return (1 + np.dot(w,a))/(2+w.sum())


def prepare(frame):
    x=frame[COLS].copy()
    for c in ('season','week','offense_snaps','offense_pct'):
        x[c]=pd.to_numeric(x[c],errors='coerce')
    scope=x.game_type.eq('REG') & x.position.isin(['C','G','T']) & x.season.isin(range(2020,2026)) & x.week.between(1,18)
    x=x.loc[scope].copy()
    counts={'scope_rows':len(x)}
    positive=np.isfinite(x.offense_snaps) & x.offense_snaps.gt(0)
    # Reject undocumented percent scaling instead of silently adapting it.
    if (positive & np.isfinite(x.offense_pct) & ~x.offense_pct.between(0,1)).any():
        raise ValueError('positive-snap share outside fractional [0,1] representation')
    valid=positive & x.offense_snaps.eq(np.floor(x.offense_snaps)) & np.isfinite(x.offense_pct) & x.offense_pct.between(0,1)
    valid &= x.season.eq(np.floor(x.season)) & x.week.eq(np.floor(x.week))
    for c in ('game_id','pfr_player_id','team','opponent'):
        valid &= x[c].notna() & x[c].astype(str).str.strip().ne('')
    valid &= x.team.ne(x.opponent)
    counts['invalid_or_zero_snap_rows']=int((~valid).sum())
    x=x.loc[valid].copy()
    duplicate=x.duplicated(['pfr_player_id','game_id'],keep=False) | x.duplicated(['pfr_player_id','season','week'],keep=False)
    counts['duplicate_player_rows']=int(duplicate.sum())
    x=x.loc[~duplicate].copy()
    # Remove entire team-games whose records disagree on opponent, season or week.
    g=x.groupby(['game_id','team'],dropna=False)
    consistent=(g.opponent.transform('nunique').eq(1) & g.season.transform('nunique').eq(1) & g.week.transform('nunique').eq(1))
    # Also require a team to have only one game in a season-week.
    consistent &= x.groupby(['team','season','week']).game_id.transform('nunique').eq(1)
    counts['inconsistent_team_game_rows']=int((~consistent).sum())
    x=x.loc[consistent].sort_values(['pfr_player_id','season','week','game_id'],kind='stable').copy()
    x['y']=x.offense_pct.ge(.90).astype(int)
    previous=x.groupby('pfr_player_id',sort=False).y
    x['n_prior']=previous.transform(lambda s:s.shift().rolling(10,min_periods=5).count())
    x['k_prior']=previous.transform(lambda s:s.shift().rolling(10,min_periods=5).sum())
    x['candidate']=previous.transform(lambda s:s.shift().rolling(10,min_periods=5).apply(weighted_previous,raw=True))
    x['baseline']=(1+x.k_prior)/(2+x.n_prior)
    target=x.loc[x.season.isin([2024,2025]) & x.n_prior.ge(5) & x.candidate.notna()].copy()
    counts['eligible_appearances']=len(target)
    return target,counts


def calculate(x,draws=5000):
    if len(x)<2 or x.game_id.nunique()<2 or x.y.nunique()!=2:
        raise ValueError('Insufficient evaluation or outcomes')
    p=x.baseline.to_numpy(float); q=x.candidate.to_numpy(float); y=x.y.to_numpy(int)
    if not (np.isfinite(p).all() and np.isfinite(q).all() and ((p>0)&(p<1)&(q>0)&(q<1)).all()):
        raise ValueError('Invalid probabilities')
    codes,games=pd.factorize(x.game_id,sort=True); n=len(games)
    rng=np.random.default_rng(27834)
    weights=rng.multinomial(n,np.full(n,1/n),size=draws)
    denom=weights@np.bincount(codes,minlength=n)
    metrics=[]; pvals=[]
    for metric in ('brier','log_loss'):
        if metric=='brier':
            a=(p-y)**2; b=(q-y)**2
        else:
            a=-(y*np.log(p)+(1-y)*np.log1p(-p)); b=-(y*np.log(q)+(1-y)*np.log1p(-q))
        d=b-a; point=float(d.mean())
        boot=(weights@np.bincount(codes,weights=d,minlength=n))/denom
        pvals.append((1+int(np.count_nonzero(np.abs(boot-point)>=abs(point))))/(draws+1))
        metrics.append({'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),'difference':point,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    prev=0.
    for rank,i in enumerate(np.argsort(pvals)):
        prev=max(prev,min(1.,(len(pvals)-rank)*pvals[i])); metrics[i]['holm_p']=float(prev)
    band=(q>=.70)&(q<=.90)
    seasons={str(k):{'n':int(len(g)),'games':int(g.game_id.nunique()),'baseline':float(g.baseline.mean()),'candidate':float(g.candidate.mean()),'hit':float(g.y.mean())} for k,g in x.groupby('season')}
    return {'n_appearances':len(x),'n_games':n,'n_players':int(x.pfr_player_id.nunique()),'by_season':seasons,'baseline_mean':float(p.mean()),'candidate_mean':float(q.mean()),'hit_rate':float(y.mean()),'band_n':int(band.sum()),'band_mean':float(q[band].mean()) if band.any() else None,'band_hit':float(y[band].mean()) if band.any() else None,'scores':metrics}


def main():
    custody()
    frames=[pd.read_csv(path,usecols=COLS,low_memory=False) for path in INPUTS]
    for year,df in zip(range(2020,2026),frames):
        if not pd.to_numeric(df.season,errors='coerce').eq(year).all():
            raise ValueError('File/year mismatch')
    x,counts=prepare(pd.concat(frames,ignore_index=True))
    result=calculate(x); result['counts']=counts; result['input_sha256']=EXPECTED
    if [sha(p) for p in INPUTS]!=EXPECTED:
        raise RuntimeError('Input changed during study')
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    record={'record_type':'scored_look','status':'SCORED','round':27834,'family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':1,'max_scored_looks':3,'counts_toward_family_cap':True,'prereg_commit':'8d800fbbd','n_appearances':result['n_appearances'],'n_games':result['n_games'],'holm_tests':2,'report_path':str((HERE/'REPORT.md').relative_to(ROOT)),'results_path':str((HERE/'results.json').relative_to(ROOT)),'note':'Chronological exposed historical OL snap-share, conditional on participation; no matched market prices or promotion.'}
    SCORED.write_text(json.dumps(record,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
