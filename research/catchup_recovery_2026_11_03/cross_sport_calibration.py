"""Earlier-season CDF repair for NHL/NFL/CFB research coverage models.

2025 becomes calibration data; only 2026 is held out. These fixed-strike panels
are not the served model or proof of a profitable selected market subset.
"""
from collections import defaultdict
import gzip
import json
from pathlib import Path
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from engine.recovery_calibration import fit,predict
from models.sport_priors.validation import metrics,cluster_interval

HERE=Path(__file__).resolve().parent;SOURCE=ROOT/'research/codex_allsports_2026-11-02'


def save(name,value):
    with (HERE/name).open('x') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')


def main():
    save('cross_sport_protocol.json',dict(training='frozen source research distributions; new probability map fitted to 2025 season only',
       test='2026 season through source cache cutoff',estimator='one canonical Over CDF per sport/stat; identity regularization 20, clip 1%',
       evaluation='both complementary sides shown separately; date-cluster paired logloss; thresholds share player/game outcomes',
       promotion='none: research coverage model previously lost incumbent comparisons; no new exact served-model comparison or prices'))
    results={};artifacts={}
    for sport in ['nhl','nfl','cfb']:
        groups=defaultdict(list)
        with gzip.open(SOURCE/f'{sport}_oos.jsonl.gz','rt') as f:
            for line in f:
                r=json.loads(line);groups[r['market']].append(r)
        sport_result={}
        for market,rows in groups.items():
            train=[r for r in rows if r['season']==2025];test=[r for r in rows if r['season']==2026]
            if not test or len(train)<100:continue
            coef=fit(train)
            p=np.array([r['p'] for r in test]);q=np.array([predict(r['p'],coef) for r in test]);y=np.array([r['y'] for r in test]);ids=[r['gid'] for r in test];days=[r['date'] for r in test]
            def ll(x):x=np.clip(x,1e-6,1-1e-6);return -y*np.log(x)-(1-y)*np.log1p(-x)
            gain=ll(p)-ll(q);early=np.array([r['n_current']<7 for r in test])
            rs={}
            for label,mask in [('all',np.ones(len(test),bool)),('early_season',early)]:
                chosen=np.array([x if p0>=.5 else 1-x for x,p0 in zip(q,p)])
                truth=np.array([v if p0>=.5 else 1-v for v,p0 in zip(y,p)])
                rs[label]=dict(before=metrics(p[mask],y[mask]),after=metrics(q[mask],y[mask]),
                  logloss_gain_date_95=cluster_interval(gain[mask],[d for d,m in zip(days,mask) if m]),
                  chosen_direction=metrics(chosen[mask],truth[mask]),
                  more=metrics(q[mask],y[mask]),less=metrics(1-q[mask],1-y[mask]))
            coef.update(sport=sport,market=market,fit_through=max(r['date'] for r in train),test_through=max(r['date'] for r in test),status='research_only')
            artifacts[sport+':'+market]=coef;sport_result[market]=rs
            print(sport,market,rs['all']['before']['logloss'],rs['all']['after']['logloss'],flush=True)
        results[sport]=sport_result
    save('cross_sport_calibration_results.json',results);save('cross_sport_calibration_artifacts.json',artifacts)


if __name__=='__main__':main()
