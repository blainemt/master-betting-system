"""One-shot, paper-only historical long snapper role study."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
FAMILY = 'nfl|long_snapper_special_teams_share_30|half_life4_binary_recency'
SAMPLE = 'NFL-LS-SPECIAL-SNAP-2024-2025-PRIOR10'
FILES = [ROOT / f'data/raw/nfl_v2/snap_counts_{y}.csv' for y in range(2020, 2026)]
HASHES = ['512e35f17d076eb5d99b933c4a144eb95dcddf40c0320dbb397cae3c35683716','8e4dae054a4749cf2d4919508d9161a6068fd67509979aefa385bfb3803d0ee5','0018a4833fbf0f825286c1c27450c6254391b548d6c55bcde728e93e4816815a','303b61aa5c33ffda863f93a750fc14483f397f9187ad502b1ce71e9b516a64c0','a2aa58efe093f8aa0ad5aadf09f81d8ec690a1183bd2dde68d20e7f109a9c335','3fc2deb0e9ad86d34d4578cb80bb21c95253e088ee22ca028adf46f7485eff1f']
COLS = ['game_id','season','game_type','week','pfr_player_id','position','st_snaps','st_pct']


def prepare(d):
    d = d.loc[d.position.eq('LS'), COLS].copy()
    counts = {'ls_input_rows':len(d)}
    for c in ['season','week','st_snaps','st_pct']:
        d[c] = pd.to_numeric(d[c], errors='coerce')
    valid = (d.game_type.eq('REG') & d.season.between(2020,2025) & d.week.between(1,18)
             & d.season.eq(np.floor(d.season)) & d.week.eq(np.floor(d.week))
             & d.st_snaps.gt(0) & d.st_snaps.eq(np.floor(d.st_snaps))
             & d.st_pct.between(0,1) & d.pfr_player_id.notna() & d.game_id.notna()
             & d.pfr_player_id.astype(str).str.strip().ne('') & d.game_id.astype(str).str.strip().ne(''))
    counts['invalid_ls_rows'] = int((~valid).sum())
    d = d.loc[valid].copy()
    duplicate = d.duplicated(['pfr_player_id','game_id'],keep=False) | d.duplicated(['pfr_player_id','season','week'],keep=False)
    counts['duplicate_rows'] = int(duplicate.sum())
    d = d.loc[~duplicate].sort_values(['pfr_player_id','season','week','game_id'],kind='stable')
    d['y'] = d.st_pct.ge(.30).astype(int)
    rows = []
    for _, group in d.groupby('pfr_player_id',sort=False):
        history = []
        for x in group.itertuples(index=False):
            if len(history) >= 5 and x.season in (2024,2025):
                h = np.array(history[-10:][::-1],dtype=float)
                w = np.exp2(-np.arange(len(h))/4.)
                rows.append((x.game_id,x.pfr_player_id,int(x.season),int(x.week),int(x.y),
                             float((1+h.sum())/(2+len(h))),float((1+np.dot(w,h))/(2+w.sum())),len(h)))
            history.append(x.y)
    z = pd.DataFrame(rows,columns=['game_id','player','season','week','y','baseline','candidate','n_prior'])
    counts['valid_ls_rows'] = len(d)
    counts['evaluation_rows'] = len(z)
    return z,counts


def calculate(z, draws=5000, seed=27840):
    if z.empty or z.game_id.nunique()<2 or z.y.nunique()!=2:
        raise ValueError('insufficient games or missing outcome class')
    y=z.y.to_numpy(float); a=z.baseline.to_numpy(float); b=z.candidate.to_numpy(float)
    if not (np.isfinite(a).all() and np.isfinite(b).all() and ((a>0)&(a<1)&(b>0)&(b<1)).all()):
        raise ValueError('invalid forecast')
    ids,games=pd.factorize(z.game_id,sort=True); n=len(games)
    rng=np.random.default_rng(seed)
    weights=rng.multinomial(n,np.full(n,1/n),size=draws)
    denom=weights@np.bincount(ids,minlength=n)
    result={}; pvals=[]
    for metric in ('brier','log_loss'):
        if metric=='brier': sa=(a-y)**2; sb=(b-y)**2
        else:
            aa=np.clip(a,.001,.999); bb=np.clip(b,.001,.999)
            sa=-(y*np.log(aa)+(1-y)*np.log1p(-aa)); sb=-(y*np.log(bb)+(1-y)*np.log1p(-bb))
        d=sb-sa; delta=float(d.mean())
        boot=(weights@np.bincount(ids,weights=d,minlength=n))/denom
        pv=(1+int(np.count_nonzero(np.abs(boot-delta)>=abs(delta))))/(draws+1)
        pvals.append(pv)
        result[metric]={'baseline':float(sa.mean()),'candidate':float(sb.mean()),'difference':delta,'ci95':np.quantile(boot,[.025,.975]).tolist()}
    order=np.argsort(pvals); holm=np.zeros(2); prior=0.
    for rank,i in enumerate(order):
        prior=max(prior,min(1.,pvals[i]*(2-rank))); holm[i]=prior
    for metric,p in zip(('brier','log_loss'),holm):result[metric]['holm_p']=float(p)
    band=(b>=.70)&(b<=.90)
    return {'n':len(z),'games':n,'players':int(z.player.nunique()),'seasons':{str(s):int((z.season==s).sum()) for s in (2024,2025)},'mean_baseline':float(a.mean()),'mean_candidate':float(b.mean()),'observed':float(y.mean()),'band_n':int(band.sum()),'band_mean':float(b[band].mean()) if band.any() else None,'band_observed':float(y[band].mean()) if band.any() else None,'scores':result,'bootstrap_draws':draws,'seed':seed}


def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    look=LEDGER/'NFL_R27840_LS_SNAP_RECENCY_LOOK.jsonl'
    scored=LEDGER/'NFL_R27840_LS_SNAP_RECENCY_SCORED.jsonl'
    if scored.exists() or (HERE/'results.json').exists(): raise RuntimeError('already scored; refuse rerun')
    for p in (HERE/'PREREG.md',look):
        rel=str(p.relative_to(ROOT))
        if subprocess.check_output(['git','show','f481679d4:'+rel],cwd=ROOT)!=p.read_bytes():
            raise RuntimeError('registration differs from committed version')
    for p in LEDGER.glob('*.jsonl'):
        for line in p.read_text().splitlines():
            try: record=json.loads(line)
            except json.JSONDecodeError: continue
            if record.get('status','').lower()=='scored' and (record.get('family_id')==FAMILY or record.get('sample_id')==SAMPLE):
                raise RuntimeError('conflicting scored look')
    hashes=[digest(p) for p in FILES]
    if hashes!=HASHES: raise RuntimeError('input hash mismatch')
    df=pd.concat([pd.read_csv(p,usecols=COLS,low_memory=False) for p in FILES],ignore_index=True)
    z,counts=prepare(df); output=calculate(z); output['counts']=counts; output['input_sha256']=hashes
    if [digest(p) for p in FILES]!=HASHES: raise RuntimeError('input changed during scoring')
    with (HERE/'results.json').open('x') as f: json.dump(output,f,indent=2); f.write('\n')
    print(json.dumps(output,indent=2))

if __name__=='__main__': main()
