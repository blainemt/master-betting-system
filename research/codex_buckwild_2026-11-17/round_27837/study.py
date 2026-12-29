"""One-shot preregistered historical joint-probability study."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
FAMILY = 'nfl|qb_completions_interceptions_joint|fixed_positive_fgm'
SCORED = LEDGER / 'NFL_R27837_QB_COMP_INT_SCORED.jsonl'


def prepare(d):
    cols = ['season', 'week', 'attempts', 'completions', 'passing_interceptions']
    v = d[cols].apply(pd.to_numeric, errors='coerce')
    ok = d.season_type.eq('REG') & d.position.eq('QB')
    for col in ['player_id', 'game_id', 'team']:
        ok &= d[col].notna() & d[col].astype(str).str.strip().ne('')
    for col in cols:
        ok &= np.isfinite(v[col]) & (v[col] == np.floor(v[col]))
    ok &= v.season.between(2020, 2025) & v.week.between(1, 18)
    ok &= (v[['attempts', 'completions', 'passing_interceptions']] >= 0).all(axis=1)
    ok &= v.completions + v.passing_interceptions <= v.attempts
    x = d.loc[ok, ['player_id', 'game_id', 'team']].copy()
    x[cols] = v.loc[ok, cols].astype(int)
    before = len(x)
    x = x[~x.duplicated(['player_id', 'game_id'], keep=False)]
    dg = before - len(x)
    before = len(x)
    x = x[~x.duplicated(['player_id', 'season', 'week'], keep=False)].copy()
    dw = before - len(x)
    if (x.groupby('game_id')[['season','week']].nunique() > 1).any().any():
        raise ValueError('conflicting game dates')
    x = x.sort_values(['player_id', 'season', 'week'], kind='stable')
    x['a'] = (x.completions >= 20).astype(int)
    x['b'] = (x.passing_interceptions >= 1).astype(int)
    def rolling(series):
        return series.shift().rolling(8, min_periods=5)
    grouped = x.groupby('player_id', sort=False)
    x['mean_att'] = grouped.attempts.transform(lambda s: rolling(s).mean())
    for col, target in [('a','p'), ('b','q')]:
        x[target] = grouped[col].transform(lambda s: (rolling(s).sum()+1)/(rolling(s).count()+2))
    x = x[x.season.isin([2024, 2025]) & (x.mean_att >= 15)].copy()
    x = x.sort_values(['game_id','team','mean_att','player_id'], ascending=[True,True,False,True], kind='stable')
    x = x.drop_duplicates(['game_id','team'], keep='first').copy()
    return x, {'input_rows':len(d), 'invalid_or_other':int((~ok).sum()),
               'duplicate_game_rows_removed':int(dg), 'duplicate_week_rows_removed':int(dw),
               'team_qb_rows':len(x), 'games':int(x.game_id.nunique()),
               'season_counts':{str(k):int(v) for k,v in x.season.value_counts().sort_index().items()}}


def holm(p):
    a = np.asarray(p); out = np.empty(len(a)); prev = 0.
    for rank, i in enumerate(np.argsort(a)):
        prev = max(prev, min(1., (len(a)-rank)*a[i])); out[i] = prev
    return out


def evaluate(x, draws=5000, seed=27837):
    if x.empty or x.game_id.nunique() < 2: raise ValueError('insufficient games')
    p, q = x.p.to_numpy(float), x.q.to_numpy(float)
    base = p*q; candidate = base*(1+.5*(1-p)*(1-q))
    y = (x.a.to_numpy() & x.b.to_numpy()).astype(float)
    codes, games = pd.factorize(x.game_id, sort=True); n = len(games)
    weights = np.random.default_rng(seed).multinomial(n, np.full(n,1/n), size=draws)
    denom = weights @ np.bincount(codes, minlength=n)
    metrics = []; ps = []
    for metric in ('brier','log_loss'):
        if metric == 'brier':
            lb, lc = (base-y)**2, (candidate-y)**2
        else:
            b, c = np.clip(base,.001,.999), np.clip(candidate,.001,.999)
            lb = -(y*np.log(b)+(1-y)*np.log1p(-b))
            lc = -(y*np.log(c)+(1-y)*np.log1p(-c))
        diff = lc-lb; observed=diff.mean()
        boot=(weights @ np.bincount(codes, weights=diff, minlength=n))/denom
        pv=(1+np.count_nonzero(np.abs(boot-observed)>=abs(observed)))/(draws+1)
        ps.append(pv)
        metrics.append({'metric':metric,'baseline':float(lb.mean()),'candidate':float(lc.mean()),
                        'difference':float(observed),'ci_95':list(map(float,np.quantile(boot,[.025,.975])))})
    for row, adj in zip(metrics,holm(ps)): row['holm_p'] = float(adj)
    band=(candidate>=.7)&(candidate<=.9)
    return {'metrics':metrics,'marginal_p':float(p.mean()),'marginal_a_rate':float(x.a.mean()),
            'marginal_q':float(q.mean()),'marginal_b_rate':float(x.b.mean()),
            'joint_baseline_p':float(base.mean()),'joint_candidate_p':float(candidate.mean()),
            'joint_hit_rate':float(y.mean()),'joint_hits':int(y.sum()),
            'band_70_90':{'n':int(band.sum()), 'mean_p':float(candidate[band].mean()) if band.any() else None,
                          'hit_rate':float(y[band].mean()) if band.any() else None}}


def custody():
    if (HERE/'results.json').exists() or SCORED.exists(): raise RuntimeError('already scored')
    for path in [HERE/'PREREG.md', HERE/'inputs.sha256', LEDGER/'NFL_R27837_QB_COMP_INT_LOOK.jsonl']:
        saved=subprocess.check_output(['git','show','0a23d30c0:'+str(path.relative_to(ROOT))],cwd=ROOT)
        if saved != path.read_bytes(): raise RuntimeError('registration changed')
    for path in LEDGER.glob('*_SCORED.jsonl'):
        for line in path.read_text().splitlines():
            if json.loads(line).get('family_id') == FAMILY: raise RuntimeError('family already scored')
    check_hashes()


def check_hashes():
    for line in (HERE/'inputs.sha256').read_text().splitlines():
        expected, name = line.split(None,1)
        with (ROOT/name.strip()).open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
        if actual != expected: raise RuntimeError('input changed: '+name)


def main():
    custody()
    cols=['player_id','game_id','team','season','week','season_type','position','attempts','completions','passing_interceptions']
    data=pd.concat([pd.read_csv(ROOT/f'data/raw/nfl_week_{year}.csv',usecols=cols,low_memory=False) for year in range(2020,2026)],ignore_index=True)
    x,counts=prepare(data); result=evaluate(x); check_hashes()
    result.update(counts=counts,family_id=FAMILY,sample_id='NFL-QB-COMP20-INT1-2024-2025-PRIOR8')
    with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2); f.write('\n')
    print(json.dumps(result,indent=2))

if __name__ == '__main__': main()
