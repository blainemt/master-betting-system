"""One-shot, pre-registered, historical French league joint-scoring comparison."""
from pathlib import Path
from collections import defaultdict, Counter, deque
from datetime import datetime, timedelta
import csv, hashlib, io, json, subprocess, urllib.request
import numpy as np
from scipy.optimize import minimize_scalar

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'SOCCER_R27856_FGM_LOOK.jsonl'
SCORED = LEDGER / 'SOCCER_R27856_FGM_SCORED.jsonl'
ABORT = LEDGER / 'SOCCER_R27856_FGM_ABORT.jsonl'
FAMILY = 'soccer|both_teams_score_2plus|fitted_fgm_dependence'
SAMPLE = 'FRANCE-LIGUE1-2023-2025-FOOTBALLDATA'
SEASONS = {'2122':380, '2223':380, '2324':306, '2425':306}


def parse(raw, season, expected):
    records = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    if len(records) != expected: raise ValueError(f'{season}: expected {expected} games, got {len(records)}')
    rows=[]; pairs=Counter(); teams=set()
    for r in records:
        home,away=r['HomeTeam'].strip(),r['AwayTeam'].strip()
        if r['Div'] != 'F1' or not home or not away or home == away: raise ValueError('invalid teams/division')
        date=datetime.strptime(r['Date'].strip(),'%d/%m/%Y').date()
        year=2000+int(season[:2])
        if not (datetime(year,7,1).date() <= date < datetime(year+1,7,1).date()): raise ValueError('date outside season')
        try:
            h,a=int(r['FTHG']),int(r['FTAG'])
        except (ValueError,TypeError,KeyError) as exc: raise ValueError('invalid score') from exc
        if min(h,a)<0 or r['FTR'] != ('H' if h>a else 'A' if a>h else 'D'): raise ValueError('score/result mismatch')
        pairs[(home,away)]+=1; teams.update((home,away))
        rows.append((date,season,home,away,h,a))
    if len(teams)*(len(teams)-1)!=expected or any(pairs[(h,a)] != 1 for h in teams for a in teams if h != a):
        raise ValueError('incomplete or duplicated double round robin')
    return rows


def build_observations(rows):
    byday=defaultdict(list)
    for row in rows: byday[row[0]].append(row)
    hist=defaultdict(lambda: deque(maxlen=10)); pending=deque(); out=[]
    for day,games in sorted(byday.items()):
        while pending and pending[0][0] <= day-timedelta(days=2):
            _,mature=pending.popleft()
            for _,_,h,a,hg,ag in mature:
                hist[h].append(hg>=2); hist[a].append(ag>=2)
        for _,season,h,a,hg,ag in games:
            if len(hist[h])>=5 and len(hist[a])>=5:
                p=(1+sum(hist[h]))/(2+len(hist[h])); q=(1+sum(hist[a]))/(2+len(hist[a]))
                out.append((day,season,p,q,int(hg>=2 and ag>=2)))
        pending.append((day,games))
    return out


def estimate_theta(training):
    if len(training)<100 or len({x[4] for x in training})!=2: raise ValueError('insufficient coefficient training')
    p=np.array([x[2] for x in training]); q=np.array([x[3] for x in training]); y=np.array([x[4] for x in training])
    def objective(theta):
        z=p*q*(1+theta*(1-p)*(1-q))
        return float(np.sum(-y*np.log(z)-(1-y)*np.log1p(-z))+20*theta**2)
    fit=minimize_scalar(objective,bounds=(-.9,.9),method='bounded',options={'xatol':1e-10})
    if not fit.success or not np.isfinite(fit.x): raise ValueError('coefficient fit failed')
    return float(fit.x)


def score(obs):
    allp=[]; coeff={}; train_counts={}
    for season in ('2324','2425'):
        training=[r for r in obs if r[1]<season]; test=[r for r in obs if r[1]==season]
        theta=estimate_theta(training); coeff[season]=theta; train_counts[season]=len(training)
        for date,_,p,q,y in test:
            base=p*q; candidate=base*(1+theta*(1-p)*(1-q)); allp.append((season,date,base,candidate,y))
    if not allp: raise ValueError('no evaluation games')
    a=np.array([r[2] for r in allp]); b=np.array([r[3] for r in allp]); y=np.array([r[4] for r in allp]); n=len(y)
    if not (np.isfinite(a).all() and np.isfinite(b).all() and (a>0).all() and (b>0).all() and (a<1).all() and (b<1).all()): raise ValueError('invalid probabilities')
    rng=np.random.default_rng(27856); boot_idx=rng.integers(0,n,(5000,n)); comparisons=[]; ps=[]
    for metric in ('brier','log_loss'):
        def loss(p):
            if metric=='brier': return (p-y)**2
            p=np.clip(p,.001,.999); return -y*np.log(p)-(1-y)*np.log1p(-p)
        la,lb=loss(a),loss(b); delta=lb-la; mean=float(delta.mean()); boot=delta[boot_idx].mean(axis=1)
        pval=(1+int(np.count_nonzero(np.abs(boot-mean)>=abs(mean))))/5001; ps.append(pval)
        comparisons.append({'metric':metric,'baseline':float(la.mean()),'candidate':float(lb.mean()),'difference':mean,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    order=np.argsort(ps); prev=0.
    for rank,i in enumerate(order):
        prev=max(prev,min(1.,ps[i]*(len(ps)-rank))); comparisons[int(i)]['holm_p']=prev
    band=(b>=.70)&(b<=.90)
    return {'n_games':n,'seasons':dict(Counter(r[0] for r in allp)), 'training_counts':train_counts,'theta':coeff,'baseline_mean':float(a.mean()),'candidate_mean':float(b.mean()),'hit_rate':float(y.mean()),'band_n':int(band.sum()),'band_mean':float(b[band].mean()) if band.any() else None,'band_hit':float(y[band].mean()) if band.any() else None,'comparisons':comparisons}


def main():
    if any(p.exists() for p in (SCORED,ABORT,HERE/'results.json')): raise RuntimeError('already scored or aborted')
    for path in (HERE/'PREREG.md',LOOK):
        committed=subprocess.check_output(['git','show','07e4d6704:'+str(path.relative_to(ROOT))],cwd=ROOT)
        if committed!=path.read_bytes(): raise RuntimeError('registration does not match committed version')
    prior=[]
    for path in LEDGER.glob('*SCORED.jsonl'):
        for line in path.read_text().splitlines():
            try: rec=json.loads(line)
            except json.JSONDecodeError: continue
            if rec.get('family_id')==FAMILY or rec.get('sample_id')==SAMPLE: raise RuntimeError('family or sample already scored')
            if path.name in ('EPL_R27846_SCORED.jsonl','EPL_R27852_JOINT_SCORED.jsonl') and rec.get('status','').upper() in ('SCORED','SCORED_EXPLORATORY'): prior.append(path.name)
    if len(set(prior))!=2: raise RuntimeError('prior broad family looks not confirmed')
    hashes={}; rows=[]
    try:
        for season,expected in SEASONS.items():
            url=f'https://www.football-data.co.uk/mmz4281/{season}/F1.csv'
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0'}),timeout=30) as response:
                raw=response.read(2_000_001)
            if len(raw)>2_000_000: raise ValueError('source too large')
            path=HERE/f'france_{season}.csv'
            with path.open('xb') as f: f.write(raw)
            hashes[path.name]=hashlib.sha256(raw).hexdigest()
            rows.extend(parse(raw,season,expected))
        if any(hashlib.sha256((HERE/name).read_bytes()).hexdigest()!=v for name,v in hashes.items()): raise ValueError('source changed')
        result=score(build_observations(rows)); result['source_sha256']=hashes
        (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
        SCORED.write_text(json.dumps({'status':'SCORED','round':27856,'family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':1,'broad_family':'soccer opposing-score dependence','broad_family_look_index':3,'broad_family_status':'CLOSED','n_games':result['n_games'],'holm_p':[r['holm_p'] for r in result['comparisons']],'prereg_commit':'07e4d6704','results_path':str((HERE/'results.json').relative_to(ROOT))})+'\n')
        print(json.dumps(result,indent=2))
    except Exception as exc:
        ABORT.write_text(json.dumps({'status':'ABORTED','round':27856,'family_id':FAMILY,'sample_id':SAMPLE,'reason':str(exc),'scored_looks':0,'source_sha256':hashes})+'\n')
        raise
if __name__=='__main__': main()
