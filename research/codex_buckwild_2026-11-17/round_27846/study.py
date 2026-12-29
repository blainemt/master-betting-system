"""One-shot EPL dependence test on previously archived historical matches."""
import collections
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCORED = ROOT/'research/codex_manager/look_ledger/EPL_R27846_SCORED.jsonl'
ABORT = ROOT/'research/codex_manager/look_ledger/EPL_R27846_ABORT.jsonl'
SPEC = importlib.util.spec_from_file_location('prior_study', HERE.parent/'round_27845/study.py')
prior = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prior)


def joint(p, q, outcomes):
    n = len(outcomes)
    h = sum(a for a, _ in outcomes)/n
    a = sum(b for _, b in outcomes)/n
    cov = sum(x*y for x, y in outcomes)/n - h*a
    return min(min(p, q), max(max(0., p+q-1), p*q + cov*n/(n+100)))


def predict(rows):
    histories = collections.defaultdict(lambda: collections.deque(maxlen=10))
    matches = collections.deque(maxlen=200)
    byday = collections.defaultdict(list)
    for row in rows:
        byday[row['date']].append(row)
    out = []
    for day in sorted(byday):
        for row in byday[day]:
            home, away = histories[row['home']], histories[row['away']]
            if row['season'] in (2019, 2020) and len(home)>=5 and len(away)>=5 and len(matches)>=100:
                p=(sum(home)+1)/(len(home)+2)
                q=(sum(away)+1)/(len(away)+2)
                out.append((row['id'],row['season'],p*q,joint(p,q,matches),int(row['hg']>0 and row['ag']>0)))
        for row in byday[day]:
            h, a = int(row['hg']>0), int(row['ag']>0)
            histories[row['home']].append(h)
            histories[row['away']].append(a)
            matches.append((h,a))
    return out


def score(rows):
    y=np.array([r[4] for r in rows],float)
    p=np.array([r[2] for r in rows],float)
    q=np.array([r[3] for r in rows],float)
    n=len(y)
    if n<100 or set(y)!={0.,1.}: raise ValueError('insufficient scoring classes')
    pa=np.clip(p,.001,.999); qa=np.clip(q,.001,.999)
    pairs=[((p-y)**2,(q-y)**2),(-(y*np.log(pa)+(1-y)*np.log1p(-pa)),-(y*np.log(qa)+(1-y)*np.log1p(-qa)))]
    rng=np.random.default_rng(27846); idx=rng.integers(0,n,size=(5000,n)); res={}; ps=[]
    for name,(base,candidate) in zip(('brier','log_loss'),pairs):
        d=candidate-base; est=float(d.mean()); boot=d[idx].mean(axis=1)
        ps.append(float((1+np.count_nonzero(np.abs(boot-est)>=abs(est)))/5001))
        res[name]=dict(baseline=float(base.mean()),candidate=float(candidate.mean()),difference=est,ci95=np.quantile(boot,[.025,.975]).tolist())
    order=np.argsort(ps); adjusted=np.empty(2); running=0.
    for rank,i in enumerate(order):
        running=max(running,min(1.,(2-rank)*ps[i])); adjusted[i]=running
    for i,k in enumerate(('brier','log_loss')): res[k]['holm_p']=float(adjusted[i])
    band=(q>=.7)&(q<=.9)
    return dict(n=n,by_season=dict(collections.Counter(str(r[1]) for r in rows)),baseline_mean=float(p.mean()),candidate_mean=float(q.mean()),hit_rate=float(y.mean()),candidate_70_90=dict(n=int(band.sum()),mean=float(q[band].mean()) if band.any() else None,hit_rate=float(y[band].mean()) if band.any() else None),metrics=res)


def main():
    if SCORED.exists() or ABORT.exists() or (HERE/'results.json').exists(): raise SystemExit('look already closed')
    hashes=(HERE.parent/'round_27843/SHA256SUMS').read_text().splitlines()
    if len(hashes)!=4: raise ValueError('missing hashes')
    rows=[]; excluded=0
    for item in hashes:
        digest,path=item.split(maxsplit=1); data=(ROOT/path.strip()).read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest: raise ValueError('hash mismatch')
        obj=json.loads(gzip.decompress(data))
        if not isinstance(obj.get('events'),list) or len(obj['events'])>=1000: raise ValueError('invalid or capped archive')
        for event in obj['events']:
            row=prior.parse_event(event)
            if row is None: excluded+=1
            else: rows.append(row)
    prior.validate(rows)
    result=score(predict(rows)); result.update(source_eligible_matches=len(rows),excluded_other_seasons=excluded,source_sha256=hashes)
    with (HERE/'results.json').open('x') as f: f.write(json.dumps(result,indent=2,sort_keys=True)+'\n')
    record={'record_type':'scored_look','status':'SCORED','round':27846,'family_id':'soccer_epl|both_teams_score|shrunk_global_covariance','family_look_index':1,'sample_id':'EPL-HOME-GOALS-2019-2021-ESPN','sample_look_index':2,'max_scored_looks':3,'planned_look_path':'research/codex_manager/look_ledger/EPL_R27846_LOOK.jsonl','results_path':'research/codex_buckwild_2026-11-17/round_27846/results.json','prereg_commit':'3d6ee7d2c','holm_p':[result['metrics'][m]['holm_p'] for m in ('brier','log_loss')]}
    with SCORED.open('x') as f: f.write(json.dumps(record)+'\n')
    print(json.dumps(result,indent=2,sort_keys=True))

if __name__=='__main__':
    try: main()
    except (ValueError, OSError, KeyError) as exc:
        if not SCORED.exists() and not (HERE/'results.json').exists():
            record={'record_type':'aborted_look','status':'ABORTED_UNSCORED','round':27846,'family_id':'soccer_epl|both_teams_score|shrunk_global_covariance','sample_id':'EPL-HOME-GOALS-2019-2021-ESPN','reason':str(exc),'scored_look_count_increment':0}
            with ABORT.open('x') as f: f.write(json.dumps(record)+'\n')
        raise
