"""One-shot, preregistered paper study of NFL punter touchback probabilities."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NFL_R27880_TOUCHBACK_LOOK.jsonl'
SCORED = LEDGER / 'NFL_R27880_TOUCHBACK_SCORED.jsonl'
ABORT = LEDGER / 'NFL_R27880_TOUCHBACK_ABORT.jsonl'


def prepare(d):
    s = pd.to_numeric(d.season, errors='coerce')
    w = pd.to_numeric(d.week, errors='coerce')
    att = pd.to_numeric(d.pt_att, errors='coerce')
    tb = pd.to_numeric(d.pt_touchback, errors='coerce')
    ident = d.player_id.notna() & d.game_id.notna() & d.player_id.astype(str).str.strip().ne('') & d.game_id.astype(str).str.strip().ne('')
    good = (d.season_type.eq('REG') & d.position.eq('P') & ident & s.isin(range(2020, 2026)) & w.between(1, 18) & (w == np.floor(w)) & np.isfinite(att) & np.isfinite(tb) & (att >= 0) & (tb >= 0) & (tb <= att) & (att == np.floor(att)) & (tb == np.floor(tb)))
    x = d.loc[good, ['player_id', 'game_id']].copy()
    x['season'], x['week'], x['attempts'], x['touchbacks'] = s[good].astype(int), w[good].astype(int), att[good].astype(int), tb[good].astype(int)
    count = {'input_rows':len(d), 'invalid_or_other_rows':int((~good).sum())}
    for cols, name in [(['player_id','game_id'],'duplicate_game_rows_removed'), (['player_id','season','week'],'duplicate_week_rows_removed')]:
        n = len(x)
        x = x.loc[~x.duplicated(cols, keep=False)].copy()
        count[name] = n-len(x)
    x = x.sort_values(['player_id','season','week'], kind='stable')
    x['any_tb'] = (x.touchbacks > 0).astype(int)
    grouped = x.groupby('player_id', sort=False)
    for col in ('attempts','touchbacks','any_tb'):
        x['prior_'+col] = grouped[col].transform(lambda v: v.shift(1).rolling(8, min_periods=5).sum())
    x['n_prior'] = grouped.any_tb.transform(lambda v: v.shift(1).rolling(8, min_periods=5).count())
    x = x.loc[x.season.isin([2024,2025]) & (x.n_prior >= 5)].copy()
    x['base'] = (1+x.prior_any_tb)/(2+x.n_prior)
    q = (1+x.prior_touchbacks)/(20+x.prior_attempts)
    x['candidate'] = 1-(1-q)**(x.prior_attempts/x.n_prior)
    count.update({'eligible_player_games':len(x),'games':int(x.game_id.nunique()),'players':int(x.player_id.nunique())})
    return x, count


def score(x, draws=5000):
    ids, game_names = pd.factorize(x.game_id, sort=True)
    n = len(game_names)
    y = x.any_tb.to_numpy(float)
    a, b = x.base.to_numpy(float), x.candidate.to_numpy(float)
    if n < 2 or len(np.unique(y)) != 2 or not (np.isfinite(a).all() and np.isfinite(b).all() and np.all((a>=0)&(a<=1)&(b>=0)&(b<=1))):
        raise ValueError('invalid probabilities, outcome classes, or game count')
    weights = np.random.default_rng(27880).multinomial(n, np.full(n,1/n), size=draws)
    denom = weights @ np.bincount(ids, minlength=n)
    metrics=[]
    for name in ('brier','log_loss'):
        if name == 'brier': la, lb = (a-y)**2, (b-y)**2
        else:
            p, q = np.clip(a,.001,.999), np.clip(b,.001,.999)
            la, lb = -y*np.log(p)-(1-y)*np.log1p(-p), -y*np.log(q)-(1-y)*np.log1p(-q)
        d = lb-la
        point = float(d.mean())
        boot = (weights @ np.bincount(ids, weights=d, minlength=n))/denom
        pv = float((1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/(draws+1))
        metrics.append({'metric':name,'baseline':float(la.mean()),'candidate':float(lb.mean()),'difference':point,'game_ci_95':np.quantile(boot,[.025,.975]).tolist(),'p_raw':pv})
    prev=0.
    for rank, i in enumerate(sorted(range(len(metrics)),key=lambda j:metrics[j]['p_raw'])):
        prev = max(prev,min(1.,(len(metrics)-rank)*metrics[i]['p_raw']))
        metrics[i]['holm_p'] = prev
        del metrics[i]['p_raw']
    band=(b>=.7)&(b<=.9)
    return {'mean_base':float(a.mean()),'mean_candidate':float(b.mean()),'event_rate':float(y.mean()),'events':int(y.sum()),'band_70_90':{'n':int(band.sum()),'mean_p':float(b[band].mean()) if band.any() else None,'hit_rate':float(y[band].mean()) if band.any() else None},'metrics':metrics}


def require_committed(path):
    rel=str(path.relative_to(ROOT))
    saved=subprocess.check_output(['git','show','HEAD:'+rel],cwd=ROOT)
    if saved != path.read_bytes(): raise ValueError('working file differs from committed '+rel)


def main():
    if any(p.exists() for p in (SCORED,ABORT,OUT/'attempt.json')): raise RuntimeError('attempt already made')
    for p in (LOOK, OUT/'PREREG.md', OUT/'study.py', OUT/'test_study.py'): require_committed(p)
    rec=json.loads(LOOK.read_text())
    if rec['status']!='PLANNED' or rec['sample_look_index']!=3: raise ValueError('registration mismatch')
    # Recheck ledger capacity without inspecting any sealed outcomes.
    found=[]
    for p in LEDGER.glob('*SCORED.jsonl'):
        for line in p.read_text().splitlines():
            entry=json.loads(line)
            if entry.get('sample_id')==rec['sample_id'] and entry.get('counts_toward_family_cap'): found.append(entry.get('round'))
            if entry.get('family_id')==rec['family_id'] and entry.get('counts_toward_family_cap'): raise ValueError('family already scored')
    if sorted(found)!=[27790,27791]: raise ValueError('unexpected sample history '+str(found))
    with (OUT/'attempt.json').open('x') as f: f.write('{"status":"started"}\n')
    try:
        paths=[ROOT/'data/raw'/f'nfl_week_{y}.csv' for y in range(2020,2026)]
        for year,p in zip(range(2020,2026),paths):
            if hashlib.sha256(p.read_bytes()).hexdigest()!=rec['input_sha256'][str(year)]: raise ValueError('input hash mismatch')
        cols=['player_id','game_id','season','week','season_type','position','pt_att','pt_touchback']
        data=pd.concat([pd.read_csv(p,usecols=cols,low_memory=False) for p in paths],ignore_index=True)
        x, counts=prepare(data)
        if x.empty: raise ValueError('no eligible rows')
        result={'counts':counts,'by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},'input_sha256':rec['input_sha256'],**score(x)}
        (OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
        rec.update({'record_type':'scored_look','status':'SCORED_EXPLORATORY','counts_toward_family_cap':True,'sample_status':'CLOSED','n_games':counts['games'],'n_player_games':len(x),'holm_p':[m['holm_p'] for m in result['metrics']],'results_path':str((OUT/'results.json').relative_to(ROOT))})
        with SCORED.open('x') as f: f.write(json.dumps(rec,sort_keys=True)+'\n')
        (OUT/'attempt.json').write_text('{"status":"completed"}\n')
        print(json.dumps(result,indent=2,sort_keys=True))
    except Exception as exc:
        with ABORT.open('x') as f: f.write(json.dumps({'record_type':'look_disposition','status':'ABORTED_UNSCORED','round':27880,'family_id':rec['family_id'],'sample_id':rec['sample_id'],'counts_toward_family_cap':False,'reason':str(exc)},sort_keys=True)+'\n')
        raise

if __name__ == '__main__': main()
