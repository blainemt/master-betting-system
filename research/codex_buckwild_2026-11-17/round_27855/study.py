"""One-shot WNBA rest-differential comparison; historical, unpriced."""
from collections import defaultdict, deque
from datetime import date
from pathlib import Path
import gzip, hashlib, importlib.util, json, subprocess
import numpy as np
from sklearn.linear_model import LogisticRegression

ROOT=Path(__file__).resolve().parents[3]; HERE=Path(__file__).resolve().parent
LEDGER=ROOT/'research/codex_manager/look_ledger'
LOOK=LEDGER/'WNBA_R27855_REST_SPREAD_LOOK.jsonl'
SCORED=LEDGER/'WNBA_R27855_REST_SPREAD_SCORED.jsonl'
ABORT=LEDGER/'WNBA_R27855_REST_SPREAD_ABORT.jsonl'
PREREG='6471001c2'; FAMILY='wnba|home_minus_3_5|rest_differential'; SAMPLE='WNBA-GAME-2024-2025-ESPN'

def module(path, name):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def custody():
    if SCORED.exists() or ABORT.exists() or (HERE/'results.json').exists(): raise ValueError('look already disposed')
    for p in [HERE/'PREREG.md', HERE/'inputs.sha256', LOOK]:
        if subprocess.check_output(['git','show',f'{PREREG}:{p.relative_to(ROOT)}'],cwd=ROOT)!=p.read_bytes(): raise ValueError('uncommitted registration change')
    entry=json.loads(LOOK.read_text())
    if (entry['family_id'],entry['sample_id'],entry['sample_look_index'])!=(FAMILY,SAMPLE,3): raise ValueError('wrong look')
    prior=LEDGER/'WNBA_R27854_JOINT_SCORED.jsonl'
    if not prior.exists() or not (LEDGER/'WNBA_R27841_TOTAL_RESIDUAL_SCORED.jsonl').exists(): raise ValueError('missing prior looks')
    for p in LEDGER.glob('*SCORED.jsonl'):
        for line in p.read_text().splitlines():
            if not line: continue
            x=json.loads(line)
            if x.get('family_id')==FAMILY or (x.get('sample_id')==SAMPLE and p!=prior): raise ValueError('unexpected prior sample/family score')
    for line in (HERE/'inputs.sha256').read_text().splitlines():
        digest,path=line.split(maxsplit=1)
        if sha(ROOT/path)!=digest: raise ValueError('source changed')

def source_games(payloads):
    # Use the previous study's strict, count-checked standard-game validation.
    prior=module(ROOT/'research/codex_buckwild_2026-11-17/round_27854/study.py','previous_wnba')
    checked,counts=prior.parse(payloads)
    margins={}
    for payload in payloads.values():
        for e in payload['events']:
            gid=str(e['id'])
            cs=e.get('competitions',[])
            if len(cs)!=1: continue
            comp=cs[0].get('competitors',[])
            if len(comp)!=2: continue
            sides={x.get('homeAway'):x for x in comp}
            if set(sides)=={'home','away'}:
                try: margins[gid]=int(sides['home']['score'])-int(sides['away']['score'])
                except (KeyError,ValueError,TypeError): pass
    return [(gid,year,day,h,a,margins[gid]) for gid,year,day,h,a,_,_ in checked],counts

def features(games):
    days=defaultdict(list)
    for game in games: days[game[2]].append(game)
    histories=defaultdict(lambda:deque(maxlen=10)); last={}; rows=[]
    for day in sorted(days):
        d=date.fromisoformat(day)
        for gid,year,_,home,away,margin in days[day]:
            if len(histories[home])>=5 and len(histories[away])>=5:
                rh=min(4,(d-last[home]).days); ra=min(4,(d-last[away]).days)
                if rh<1 or ra<1: raise ValueError('same-date team overlap')
                rows.append((gid,year,day,int(margin>=4),sum(histories[home])/len(histories[home])/10,sum(histories[away])/len(histories[away])/10,rh-ra))
        for gid,year,_,home,away,margin in days[day]:
            histories[home].append(margin); histories[away].append(-margin)
            last[home]=last[away]=d
    return rows

def forecasts(rows):
    days=defaultdict(list)
    for row in rows: days[row[2]].append(row)
    train=[]; out=[]; last_coef=None
    for day in sorted(days):
        today=days[day]
        if today[0][1]>=2024 and len(train)>=100 and len({r[3] for r in train})==2:
            tr=np.array([r[4:] for r in train]); y=np.array([r[3] for r in train]); te=np.array([r[4:] for r in today])
            models=[]
            for k in (2,3):
                mod=LogisticRegression(C=1,solver='lbfgs',max_iter=1000).fit(tr[:,:k],y)
                if max(mod.n_iter_)>=1000: raise ValueError('solver failed to converge')
                models.append(mod)
            p0=models[0].predict_proba(te[:,:2])[:,1]; p1=models[1].predict_proba(te)[:,1]
            out.extend((r[0],r[1],r[2],r[3],float(b),float(c)) for r,b,c in zip(today,p0,p1))
            last_coef=float(models[1].coef_[0,2])
        train.extend(today)
    return out,last_coef

def main():
    custody()
    files={y:ROOT/f'research/codex_buckwild_2026-11-17/round_27841/espn_{y}.json.gz' for y in range(2022,2026)}
    before={str(y):sha(p) for y,p in files.items()}
    payloads={y:json.loads(gzip.decompress(p.read_bytes())) for y,p in files.items()}
    games,counts=source_games(payloads); rows=features(games); forecasts_,coef=forecasts(rows)
    helper=module(ROOT/'research/codex_buckwild_2026-11-17/round_27841/study.py','score_helper')
    result=helper.score(forecasts_,draws=5000,seed=27855)
    if before!={str(y):sha(p) for y,p in files.items()}: raise ValueError('source changed while scoring')
    result.update({'final_rest_coefficient':coef,'source_counts':counts,'source_sha256':before,'prereg_commit':PREREG})
    with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2,allow_nan=False); f.write('\n')
    record={'record_type':'scored_look','status':'SCORED_EXPLORATORY','round':27855,'family_id':FAMILY,'family_look_index':1,'sample_id':SAMPLE,'sample_look_index':3,'sample_status':'CLOSED','max_scored_looks':3,'counts_toward_family_cap':True,'prereg_commit':PREREG,'n_games':result['n_games'],'holm_p':[m['holm_p'] for m in result['metrics']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'note':'Third overlapping broad WNBA 2024–25 match-sample look; closed. Exposed unpriced history, no promotion.'}
    with SCORED.open('x') as f: f.write(json.dumps(record,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
