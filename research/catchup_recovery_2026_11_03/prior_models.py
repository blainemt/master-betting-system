"""Compare fixed minute-weighted NBA priors on chronological player-game cache.

The cache's existing means are the paired incumbent research policy. Only prior
exposure weight changes; no target minutes/starter flags enter a prediction.
"""
from collections import defaultdict
import copy
import gzip
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import expit,logit

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from models.nba_hierarchical import load_games,season,probability,MARKETS
from models.sport_priors.core import fit_cdf
from models.sport_priors.validation import metrics,cluster_interval

HERE=Path(__file__).resolve().parent
OLD=ROOT/'research/codex_fix_newplayers_2026-11-02'


def save(name,value):
    with (HERE/name).open('x') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')


def main():
    save('prior_model_protocol.json',dict(candidate='current-season per-minute rate weight = observed prior minutes / prior-season mean minutes, floor denominator 10; prior strength and attempts model retained',
       fit='Existing earlier dispersion; new 2025 Jan-April CDF only',test='2025-08-01 through 2026-11-01',
       claims='Research hierarchy comparison only. No true-zero-history or draft talent performance inferred from this cache. Promotion requires paired improvement on actual issued contracts.'))
    # Build minute counts before each date. All date batches are predicted
    # before updates, and the target box supplies no role or exposure feature.
    games=load_games(ROOT);byday=defaultdict(list)
    for g in games:byday[g['date']].extend(g['rows'])
    history=defaultdict(list);exposure={}
    for day,batch in sorted(byday.items()):
        for r in batch:
            h=history[r['pid']];year=season(day);cur=[x for x in h if season(x['date'])==year];prev=[x for x in h if season(x['date'])==year-1]
            exposure[(day,r['pid'])]=(sum(x['minutes'] for x in cur),sum(x['minutes'] for x in prev)/len(prev) if prev else None)
        for r in batch:history[r['pid']].append(r)
    with gzip.open(OLD/'player_game_features.jsonl.gz','rt') as f:rows=[json.loads(line) for line in f]
    artifact=json.loads((OLD/'model_artifact.json').read_text());candidate=copy.deepcopy(artifact)
    for r in rows:
        p=r['projection'];q=copy.deepcopy(p);cur_min,prior_min=exposure.get((r['date'],r['pid']),(0.,None))
        weight=cur_min/max(10.,prior_min or p['minutes']);strength=p['prior_equivalent_games']
        rates={k:(weight*p['current_rates'][k]+strength*p['anchor_rates'][k])/(weight+strength) for k in p['current_rates']}
        q['means']={k:max(.01,p['minutes']*rates[k]) for k in ['points','rebounds','assists','three_attempts']}
        q['means']['threes']=q['means']['three_attempts']*p['three_pct'];q['means']['pra']=sum(q['means'][k] for k in ['points','rebounds','assists'])
        r['candidate']=q
    cal=[r for r in rows if '2025-01-01'<=r['date']<'2025-08-01'];test=[r for r in rows if '2025-08-01'<=r['date']<'2026-11-02']
    result={}
    for market,stat in MARKETS.items():
        ps=[probability(r['candidate'],market,r['lines'][stat],'over',candidate,False) for r in cal];ys=[int(r['actual'][stat]>r['lines'][stat]) for r in cal]
        slope,intercept=fit_cdf(ps,ys);candidate['calibration'][stat]=[intercept,slope]
        old=np.array([probability(r['projection'],market,r['lines'][stat],'over',artifact) for r in test])
        new=np.array([probability(r['candidate'],market,r['lines'][stat],'over',candidate) for r in test]);y=np.array([int(r['actual'][stat]>r['lines'][stat]) for r in test])
        def ll(p):p=np.clip(p,1e-6,1-1e-6);return -y*np.log(p)-(1-y)*np.log1p(-p)
        groups={}
        for label,mask in [('all',np.ones(len(test),bool)),('early_season',np.array([r['projection']['current_n']<7 for r in test])),('new_no_prior_nba',np.array([r['projection']['group']=='new_no_prior_nba' for r in test]))]:
            ids=[r['gid'] for r,m in zip(test,mask) if m];days=[r['date'] for r,m in zip(test,mask) if m]
            groups[label]=dict(before=metrics(old[mask],y[mask],ids),after=metrics(new[mask],y[mask],ids),
                logloss_gain_date_95=cluster_interval((ll(old)-ll(new))[mask],days))
        result[market]=groups
        print(market,groups['all']['before']['logloss'],groups['all']['after']['logloss'],flush=True)
    save('prior_model_results.json',dict(markets=result,status='research_only; no automatic serving promotion',
       note='Candidate compared with prior hierarchical research model, which previously lost some incumbent served-model comparisons. Synthetic recent-average lines are not normal market lines.'))
    save('prior_model_artifact.json',candidate)


if __name__=='__main__':main()
