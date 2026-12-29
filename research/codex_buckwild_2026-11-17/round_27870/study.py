"""One registered, paper-only spread-total joint historical comparison."""
from collections import defaultdict, deque
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT/'research/codex_manager/look_ledger'
FAMILY = 'soccer|home_margin_2plus_and_total_3plus_joint|direct_joint_vs_independence'
SAMPLE = 'GERMANY-BUNDESLIGA-2023-2025-OPENFOOTBALL'
LOOK = LEDGER/'SOCCER_R27870_SPREAD_TOTAL_LOOK.jsonl'
SCORED = LEDGER/'SOCCER_R27870_SPREAD_TOTAL_SCORED.jsonl'
ABORT = LEDGER/'SOCCER_R27870_SPREAD_TOTAL_ABORT.jsonl'
HASHES = {'2021-22':'f1b9901cffb6b073f389e730213b5f8efe6a9a73b2f86058794f2d0f1dcc54dc','2022-23':'b0c052dc75836dfc6b0d3781d35b828851db7377c9f6ccb39643dbbe1964f3bd','2023-24':'d104edde48a5e254545eac3d3ed379a09801e1ebcef5c6480e28bc36fcfa202d','2024-25':'f473d6595e6c29ebedc08b09177aed6a6b2ff0fa8378b82f51dea469139f44c3'}


def forecasts(games):
    days = defaultdict(list)
    for game in games: days[game[0]].append(game)
    hist = deque(maxlen=300)
    out = []
    for day in sorted(days):
        batch = sorted(days[day], key=lambda z: (z[2],z[3]))
        for _, season, home, away, hg, ag in batch:
            a, b = int(hg-ag >= 2), int(hg+ag >= 3)
            if season in ('2324','2425') and len(hist) >= 100:
                n = len(hist)
                p = (1+sum(x for x,y in hist))/(n+2)
                q = (1+sum(y for x,y in hist))/(n+2)
                joint = (1+sum(x*y for x,y in hist))/(n+2)
                out.append((str(day), season, a, b, p, q, p*q, joint))
        hist.extend((int(g[4]-g[5]>=2), int(g[4]+g[5]>=3)) for g in batch)
    return out


def score(rows):
    if len(rows)<2: raise ValueError('insufficient matches')
    arr=np.array([r[2:] for r in rows],dtype=float)
    a,b,p,q,base,cand=arr.T
    y=a*b
    if len(set(y))<2: raise ValueError('insufficient outcome classes')
    n=len(rows); rng=np.random.default_rng(27870)
    w=rng.multinomial(n,np.full(n,1/n),size=5000)
    results=[]; raw=[]
    for metric in ('brier','log_loss'):
        if metric=='brier': x=(base-y)**2; v=(cand-y)**2
        else:
            aa=np.clip(base,.001,.999); bb=np.clip(cand,.001,.999)
            x=-y*np.log(aa)-(1-y)*np.log1p(-aa); v=-y*np.log(bb)-(1-y)*np.log1p(-bb)
        delta=float(np.mean(v-x)); boot=w@(v-x)/n
        raw.append((1+int(np.count_nonzero(np.abs(boot-delta)>=abs(delta))))/5001)
        results.append({'metric':metric,'baseline':float(x.mean()),'candidate':float(v.mean()),'difference':delta,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    last=0.
    for rank,i in enumerate(np.argsort(raw)):
        last=max(last,min(1.,(2-rank)*raw[i])); results[i]['holm_p']=float(last)
    band=(cand>=.7)&(cand<=.9)
    return {'n':n,'by_season':{s:sum(r[1]==s for r in rows) for s in ('2324','2425')},'a_forecast':float(p.mean()),'a_observed':float(a.mean()),'b_forecast':float(q.mean()),'b_observed':float(b.mean()),'baseline_mean':float(base.mean()),'candidate_mean':float(cand.mean()),'joint_hits':int(y.sum()),'band_n':int(band.sum()),'band_mean':float(cand[band].mean()) if band.any() else None,'band_hits':int(y[band].sum()),'metrics':results}


def verify_committed(path):
    if subprocess.check_output(['git','show','HEAD:'+str(path.relative_to(ROOT))],cwd=ROOT)!=path.read_bytes():
        raise RuntimeError('not committed or changed: '+str(path))


def check():
    if any(p.exists() for p in (SCORED,ABORT,HERE/'results.json')): raise RuntimeError('already resolved')
    for p in (HERE/'PREREG.md',LOOK,HERE/'study.py',HERE/'test_study.py',HERE.parent/'round_27860/study.py',HERE.parent/'round_27856/study.py'):
        verify_committed(p)
    matches=[]
    for path in LEDGER.glob('*SCORED*.jsonl'):
        for line in path.read_text().splitlines():
            try: rec=json.loads(line)
            except json.JSONDecodeError: continue
            if rec.get('family_id')==FAMILY: raise RuntimeError('family previously scored')
            if rec.get('sample_id')==SAMPLE: matches.append(path.name)
    if matches != ['SOCCER_R27869_MARGIN_SCORED.jsonl']: raise RuntimeError('sample ledger changed: '+str(matches))
    old=(ROOT/'research/model_continuous/look_ledger/ledger.json').read_text()
    if FAMILY in old or SAMPLE in old: raise RuntimeError('older ledger family/sample match')


def main():
    check()
    try:
        spec=importlib.util.spec_from_file_location('parser',HERE.parent/'round_27860/study.py')
        parser=importlib.util.module_from_spec(spec); spec.loader.exec_module(parser)
        games=[]
        for season,digest in HASHES.items():
            path=HERE.parent/'round_27869'/f'germany_{season}.json'
            raw=path.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=digest: raise ValueError('source hash mismatch')
            games.extend(parser.parse(raw,season,306))
        check()
        result=score(forecasts(games)); result['source_sha256']=HASHES
        (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
        SCORED.write_text(json.dumps({'record_type':'scored_look','status':'SCORED_EXPLORATORY','round':27870,'family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':2,'max_scored_looks':3,'n_matches':result['n'],'holm_p':[m['holm_p'] for m in result['metrics']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'note':'Exposed historical sample, unpriced, no promotion.'})+'\n')
        print(json.dumps(result,indent=2))
    except Exception as exc:
        ABORT.write_text(json.dumps({'status':'ABORTED_UNSCORED','round':27870,'family_id':FAMILY,'sample_id':SAMPLE,'reason':str(exc)})+'\n')
        raise

if __name__=='__main__': main()
