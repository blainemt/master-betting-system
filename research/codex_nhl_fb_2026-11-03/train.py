"""Two predeclared chronological folds and export of the current challenger."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
import argparse
import gzip
import json
import pickle
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import numpy as np
from common import HERE, CACHE, VERSION, dump, read_rows, write_rows, summarize
from features import KEYS, build_players,exposure_cv
from distributions import estimator, predict, matrix, fit_distribution, calibrate, masses
from models.sport_priors.data import MARKETS


def train_players(sport, rebuild=False):
    path = CACHE/f'{sport}_features.jsonl.gz'
    if rebuild or not path.exists():
        build_players(sport)
    all_rows = list(read_rows(path))
    outputs, artifacts, folds = [], {}, []
    for market, lines in MARKETS[sport].items():
        rows = [r for r in all_rows if r['market']==market]
        for year in (2025,2026):
            train = [r for r in rows if r['season']<=year-2]
            cal = [r for r in rows if r['season']==year-1]
            test = [r for r in rows if r['season']==year]
            if min(len(train),len(cal),len(test))<100:
                folds.append(dict(sport=sport,market=market,fold=year,status='insufficient data',
                                  n_train=len(train),n_cal=len(cal),n_test=len(test)))
                continue
            assert max(r['date'] for r in train)<min(r['date'] for r in cal)
            assert max(r['date'] for r in cal)<min(r['date'] for r in test)
            model = estimator(market).fit(matrix([r['x'] for r in train]),[r['y'] for r in train])
            tmu = predict(model,[r['x'] for r in train],market)
            cmu = predict(model,[r['x'] for r in cal],market)
            pmu = predict(model,[r['x'] for r in test],market)
            cut_train=max(r['date'] for r in train);cut_cal=max(r['date'] for r in cal)
            tcv=[exposure_cv(r['x']) for r in train] if sport=='nhl' else None
            ccv=[exposure_cv(r['x']) for r in cal] if sport=='nhl' else None
            pcv=np.array([exposure_cv(r['x']) for r in test]) if sport=='nhl' else None
            art = calibrate(fit_distribution([r['y'] for r in train],tmu,market,cut_train,tcv),
                            [r['y'] for r in cal],cmu,lines,cut_cal,ccv)
            base = calibrate(fit_distribution([r['y'] for r in train],[r['mean'] for r in train],market,cut_train),
                             [r['y'] for r in cal],[r['mean'] for r in cal],lines,cut_cal)
            # Retain means once per player/game for exact-offer replay, avoiding
            # dependence on rounded fixed-grid probabilities.
            pred_rows=[]
            for r,mu in zip(test,pmu):
                pred_rows.append({k:r[k] for k in ['pid','name','team','opp','pos','date','season','gid','market','y','mean','features_asof']} |
                                 dict(predicted_mean=float(mu),fold=year,sport=sport,exposure_cv=exposure_cv(r['x']) if sport=='nhl' else None))
            write_rows(CACHE/f'{sport}_{market}_{year}_means.jsonl.gz',pred_rows)
            for line in lines:
                p,u,push = masses(pmu,line,art,exposure_cv=pcv); raw = masses(pmu,line,art,False,pcv)[0]
                bp = masses(np.array([r['mean'] for r in test]),line,base)[0]
                for j,r in enumerate(test):
                    if r['y']==line:
                        continue
                    sides = [('More',p[j],raw[j],bp[j],r['y']>line)]
                    if market!='player_anytime_td':
                        sides += [('Less',u[j],1-raw[j],1-bp[j],r['y']<line)]
                    for side,pi,pr,pb,truth in sides:
                        outputs.append(dict(sport=sport,market=market,fold=year,date=r['date'],gid=r['gid'],pid=r['pid'],
                                            line=line,side=side,p=float(pi),raw_p=float(pr),baseline_p=float(pb),y=int(truth)))
            folds.append(dict(sport=sport,market=market,fold=year,n_train=len(train),n_cal=len(cal),n_test=len(test),
                              training_cutoff=cut_train,calibration_cutoff=cut_cal,
                              first_test_date=min(r['date'] for r in test),last_test_date=max(r['date'] for r in test),
                              calibration=art['calibration'],alpha=art['alpha']))
            artifacts[(market,year)]=dict(model=model,distribution=art,baseline=base,lines=lines,feature_keys=KEYS)
            print(sport,market,year,'train/cal/test',len(train),len(cal),len(test),flush=True)
    CACHE.mkdir(exist_ok=True)
    with (CACHE/f'{sport}_models.pkl').open('wb') as f:
        pickle.dump(artifacts,f)
    write_rows(HERE/f'{sport}_oos.jsonl.gz',outputs)
    summary = summarize(outputs)
    base_summary = summarize([dict(r,p=r['baseline_p']) for r in outputs])
    dump(HERE/f'{sport}_metrics.json',dict(version=VERSION,folds=folds,challenger=summary,baseline=base_summary))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--sport',choices=['nhl','nfl'],required=True)
    p.add_argument('--rebuild-features',action='store_true');a=p.parse_args()
    train_players(a.sport,a.rebuild_features)
