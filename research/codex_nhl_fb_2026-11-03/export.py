"""Compact runnable models, calibration evidence, and daily scorer exports."""
from collections import defaultdict
from datetime import datetime,timezone
import csv
import gzip
import hashlib
import json
import importlib.metadata
import math
from pathlib import Path
import pickle
import numpy as np
from common import HERE,CACHE,VERSION,dump,read_rows


def load_bundle(name):
    local=CACHE/f'{name}.pkl'
    if local.exists():
        with local.open('rb') as f:return pickle.load(f)
    with gzip.open(HERE/f'artifacts/{name}.pkl.gz','rb') as f:return pickle.load(f)


def support_table(sport,kind):
    path=HERE/f'{sport}_{"game_" if kind=="game" else ""}oos.jsonl.gz'
    groups=defaultdict(lambda:defaultdict(lambda:np.zeros(3)));dates={};losses=defaultdict(lambda:np.zeros(8))
    for r in read_rows(path):
        bucket=int(min(r['p'],.999999)*20)
        key='|'.join(map(str,[r['market'],r['side'],r['fold'],float(r['line']),bucket]))
        groups[key][r['gid']]+=[r['y'],r['p'],1]
        dates[key]=max(dates.get(key,'1900-01-01'),r['date'])
        raw=float(np.clip(r['raw_p'],1e-9,1-1e-9));cal=float(np.clip(r['p'],1e-9,1-1e-9));y=r['y']
        losses[(r['market'],r['side'],r['fold'])]+=[1,raw,cal,y,
            -y*math.log(raw)-(1-y)*math.log1p(-raw),-y*math.log(cal)-(1-y)*math.log1p(-cal),(raw-y)**2,(cal-y)**2]
    result={}
    for key,gs in groups.items():
        a=np.array(list(gs.values()));s=a.sum(axis=0);n=int(s[2]);games=len(gs)
        row=dict(n=n,games=games,hit=float(s[0]/s[2]),mean_p=float(s[1]/s[2]),max_outcome_date=dates[key])
        if games>=5:
            rng=np.random.default_rng(173);draws=a[rng.integers(0,games,(600,games))].sum(axis=1)
            row.update(hit_95=np.quantile(draws[:,0]/draws[:,2],[.025,.975]).tolist(),
                       gap_95=np.quantile((draws[:,0]-draws[:,1])/draws[:,2],[.025,.975]).tolist())
        ci=row.get('gap_95',[-1,1])
        row['supported']=bool(n>=100 and games>=30 and ci[0]>=-.05 and ci[1]<=.05)
        result[key]=row
    loss_rows=[dict(sport=sport,kind=kind,market=m,side=side,fold=fold,n=int(a[0]),mean_raw_p=a[1]/a[0],mean_cal_p=a[2]/a[0],
                    hit=a[3]/a[0],raw_ll=a[4]/a[0],calibrated_ll=a[5]/a[0],raw_brier=a[6]/a[0],calibrated_brier=a[7]/a[0])
               for (m,side,fold),a in sorted(losses.items())]
    return result,loss_rows


def export():
    dest=HERE/'artifacts';dest.mkdir(exist_ok=True)
    tables={};manifest={};loss_rows=[]
    for sport in ['nhl','nfl','cfb']:
        for kind in ['player','game'] if sport!='cfb' else ['game']:
            name=sport+('_game_models' if kind=='game' else '_models')
            with (CACHE/f'{name}.pkl').open('rb') as f:models=pickle.load(f)
            # Include both fold models for exact reproducibility and replay.
            with gzip.open(dest/f'{name}.pkl.gz','wb') as f:pickle.dump(models,f)
            tables[sport+'|'+kind],ll=support_table(sport,kind);loss_rows.extend(ll)
            manifest[name]=dict(folds=[dict(market=market,fold=fold,
                                           training_cutoff=a['distribution']['training_cutoff'],
                                           calibration_cutoff=a['distribution']['calibration_cutoff'])
                                      for (market,fold),a in sorted(models.items())])
    with gzip.open(dest/'calibration_support.json.gz','wt') as f:json.dump(tables,f,allow_nan=False)
    dump(HERE/'raw_vs_calibrated.json',loss_rows)
    dump(dest/'manifest.json',dict(version=VERSION,created_at=datetime.now(timezone.utc).isoformat(),models=manifest,
                                  trusted_local_pickle_only=True,feature_file='features.py',
                                  packages={p:importlib.metadata.version(p) for p in ['numpy','scipy','scikit-learn','pandas']},
                                  calibration='Each line and five-point bucket; 600 game-cluster bootstrap draws.'))
    # Full local OOS rows remain reproducible; publish concise per-line buckets.
    with (HERE/'RELIABILITY.csv').open('w') as f:
        writer=csv.writer(f,lineterminator='\n');writer.writerow(['sport','kind','market','side','fold','line','bucket_low','bucket_high','n','games','mean_p','hit','hit_low','hit_high','supported'])
        for label,table in sorted(tables.items()):
            sport,kind=label.split('|')
            for key,s in sorted(table.items()):
                market,side,fold,line,bucket=key.split('|');lo=int(bucket)/20
                writer.writerow([sport,kind,market,side,fold,line,lo,lo+.05,s['n'],s['games'],s['mean_p'],s['hit'],*(s.get('hit_95') or [None,None]),s['supported']])
    public=HERE/'current_sources.json'
    if public.exists():
        with public.open() as f:d=json.load(f)
        with gzip.open(HERE/'current_sources.json.gz','wt') as f:json.dump(d,f)
    hash_artifacts()
    export_scores()


def hash_artifacts():
    hashes={};dest=HERE/'artifacts'
    for folder in [dest,HERE/'sources']:
        for p in sorted(folder.rglob('*')):
            if p.is_file():hashes[str(p.relative_to(HERE))]=dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    for p in sorted(HERE.glob('*.py')):
        hashes[p.name]=dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    recent=HERE/'recent_cfb_summaries.json.gz'
    if recent.exists():hashes[recent.name]=dict(bytes=recent.stat().st_size,sha256=hashlib.sha256(recent.read_bytes()).hexdigest())
    dump(HERE/'artifact_hashes.json',hashes)


def export_scores():
    public=HERE/'current_sources.json'
    if public.exists():
        with gzip.open(HERE/'current_sources.json.gz','wt') as f:json.dump(json.loads(public.read_text()),f)
    for p in HERE.glob('scores_*.json'):
        d=json.loads(p.read_text())
        with gzip.open(p.with_suffix('.json.gz'),'wt') as f:json.dump(d,f)
        with p.with_suffix('.csv').open('w') as f:
            fields=['sport','venue','date','home','away','player','team','market','side','line','ticker','model_p','raw_p','ask',
                    'break_even_after_assumed_cost','edge_after_assumed_cost','calibration_supported','screen_passes','eligible_for_daily_build','captured_at','exclusions']
            w=csv.DictWriter(f,fields,extrasaction='ignore',lineterminator='\n');w.writeheader()
            for r in d['candidates']:w.writerow(r)


if __name__=='__main__':export()
