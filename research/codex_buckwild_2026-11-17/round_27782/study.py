"""Preregistered chronological reception calibration. Local historical CSVs only."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import nbinom
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PREREG_COMMIT = '227c3dc0e'
LOOK = ROOT/'research/codex_manager/look_ledger/NFL_R27782_RECEPTIONS_PLATT_LOOK.jsonl'
PREREG = OUT/'PREREG.md'
THRESHOLDS = (1, 3, 5)


def prepare(d):
    count = pd.to_numeric(d.receptions, errors='coerce')
    season = pd.to_numeric(d.season, errors='coerce')
    week = pd.to_numeric(d.week, errors='coerce')
    valid = (d.season_type.eq('REG') & d.position.isin(['WR','TE','RB'])
             & d.player_id.notna() & d.game_id.notna() & count.notna()
             & (count >= 0) & (count % 1 == 0) & season.notna() & week.notna())
    x = d.loc[valid, ['player_id','game_id','season','week','receptions']].copy()
    x['season'] = season[valid].astype(int)
    x['week'] = week[valid].astype(int)
    x['receptions'] = count[valid].astype(int)
    n = len(x)
    x = x.loc[~x.duplicated(['player_id','game_id'], keep=False)].copy()
    dg = n-len(x)
    n = len(x)
    x = x.loc[~x.duplicated(['player_id','season','week'], keep=False)].copy()
    dw = n-len(x)
    x = x.sort_values(['player_id','season','week'], kind='stable')
    x['mu'] = x.groupby('player_id', sort=False).receptions.transform(
        lambda s: s.shift(1).rolling(8, min_periods=5).mean())
    x = x.loc[x.mu.notna()].copy()
    return x, {'input_rows':len(d), 'invalid_or_other':int((~valid).sum()),
               'duplicate_game_rows_removed':dg, 'duplicate_week_rows_removed':dw}


def forecast(x, threshold):
    """Return evaluation forecasts and train counts; a whole season-week is held out."""
    x = x.copy()
    x['raw'] = nbinom.sf(threshold-1, 1/.15, 1/(1+.15*x.mu.to_numpy()))
    x['y'] = (x.receptions >= threshold).astype(int)
    x['logit'] = logit(np.clip(x.raw, .001, .999))
    pieces, omitted = [], []
    eval_x = x.loc[x.season.isin([2024,2025])]
    for (season, week), test in eval_x.groupby(['season','week'], sort=True):
        train = x.loc[(x.season < season) | ((x.season == season) & (x.week < week))]
        if len(train) < 100 or train.y.nunique() != 2:
            omitted.append({'season':int(season),'week':int(week),'rows':len(test),'train_rows':len(train)})
            continue
        model = LogisticRegression(C=1.0, solver='lbfgs', max_iter=1000)
        model.fit(train[['logit']], train.y)
        if model.n_iter_[0] >= 1000:
            raise RuntimeError('logistic fit did not converge')
        test = test.copy()
        test['cal'] = model.predict_proba(test[['logit']])[:,1]
        test['train_rows'] = len(train)
        pieces.append(test)
    if not pieces:
        raise ValueError('no eligible predictions')
    return pd.concat(pieces, ignore_index=True), omitted


def holm(ps):
    a = np.asarray(ps); order = np.argsort(a); out = np.empty(len(a)); prev = 0.
    for rank, i in enumerate(order):
        prev = max(prev, min(1., (len(a)-rank)*a[i])); out[i] = prev
    return out


def calculate(x, draws=5000):
    forecasts = {}; omitted = {}; metrics = []; pvals = []
    for k in THRESHOLDS:
        f, skip = forecast(x, k)
        forecasts[k] = f
        omitted[str(k)] = skip
    # A common seed and game bootstrap for every threshold; refuse mismatched universes.
    f0 = forecasts[THRESHOLDS[0]]
    for f in forecasts.values():
        if not f[['player_id','game_id']].equals(f0[['player_id','game_id']]):
            raise ValueError('threshold-specific eligible universes differ')
    idx, games = pd.factorize(f0.game_id, sort=True)
    ng = len(games)
    if ng < 2: raise ValueError('at least two games required')
    weights = np.random.default_rng(27782).multinomial(ng, np.full(ng, 1/ng), size=draws)
    den = weights @ np.bincount(idx, minlength=ng)
    descriptions = []
    for k, f in forecasts.items():
        y = f.y.to_numpy(dtype=float); raw = f.raw.to_numpy(); cal = f.cal.to_numpy()
        band = (cal >= .70) & (cal <= .90)
        descriptions.append({'threshold':k,'n':len(f),'raw_mean':float(raw.mean()),
                             'cal_mean':float(cal.mean()),'hit_rate':float(y.mean()),
                             'cal_band_70_90':{'n':int(band.sum()),
                                'mean':float(cal[band].mean()) if band.any() else None,
                                'hit_rate':float(y[band].mean()) if band.any() else None},
                             'min_training_rows':int(f.train_rows.min()),
                             'max_training_rows':int(f.train_rows.max())})
        for metric in ('brier','log_loss'):
            if metric == 'brier': a,b = (raw-y)**2,(cal-y)**2
            else:
                p,q = np.clip(raw,.001,.999),np.clip(cal,.001,.999)
                a = -(y*np.log(p)+(1-y)*np.log1p(-p))
                b = -(y*np.log(q)+(1-y)*np.log1p(-q))
            diff = b-a; point = float(diff.mean())
            boot = (weights @ np.bincount(idx, weights=diff, minlength=ng))/den
            pvals.append((1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/(draws+1))
            metrics.append({'threshold':k,'metric':metric,'raw':float(a.mean()),
                            'calibrated':float(b.mean()),'difference':point,
                            'game_ci_95':np.quantile(boot,[.025,.975]).tolist()})
    for row,p in zip(metrics,holm(pvals)): row['holm_p'] = float(p)
    return {'n':len(f0),'games':ng,'by_season':{str(k):int(v) for k,v in f0.groupby('season').size().items()},
            'omitted_weeks':omitted,'descriptive':descriptions,'metrics':metrics}


def main():
    for path in (PREREG, LOOK):
        rel = str(path.relative_to(ROOT))
        subprocess.run(['git','cat-file','-e',PREREG_COMMIT+':'+rel],cwd=ROOT,check=True)
        subprocess.run(['git','diff','--quiet',PREREG_COMMIT,'--',rel],cwd=ROOT,check=True)
    entry = json.loads(LOOK.read_text())
    if entry['look_index'] != 2 or entry['status'] != 'PLANNED': raise RuntimeError('look registration invalid')
    files = [ROOT/'data/raw'/f'nfl_week_{year}.csv' for year in range(2020,2026)]
    hashes = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    cols=['player_id','game_id','season','week','season_type','position','receptions']
    d = pd.concat([pd.read_csv(p,usecols=cols,low_memory=False) for p in files],ignore_index=True)
    x,counts = prepare(d)
    output = {'prereg_commit':PREREG_COMMIT,'source_sha256':hashes,'preparation':counts,**calculate(x)}
    (OUT/'results.json').write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps(output,indent=2))

if __name__=='__main__': main()
