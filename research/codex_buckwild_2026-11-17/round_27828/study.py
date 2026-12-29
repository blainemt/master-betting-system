"""One registered paper-only NHL assist distribution comparison."""
from pathlib import Path
import gzip, hashlib, importlib.util, json, subprocess
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
LEDGER=ROOT/'research/codex_manager/look_ledger'
LOOK=LEDGER/'NHL_R27828_ASSISTS_LOOK.jsonl'
SCORED=LEDGER/'NHL_R27828_ASSISTS_SCORED.jsonl'
FAMILY='nhl|skater_assists_count|fixed_nb2_vs_poisson_prior20'
SAMPLE='NHL-TOP50-202223-NONRINK-ASSISTS-2023-2025'
COMMIT='7ae92b77e'
SOURCES=[ROOT/'research/codex_buckwild_2026-11-17/round_27827/source_audit.json.gz']+[ROOT/f'research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_{n}/{name}' for n,name in [(69,'players.csv.gz'),(73,'players.csv.gz'),(74,'extra_players.csv.gz')]]
spec=importlib.util.spec_from_file_location('prior27827',ROOT/'research/codex_buckwild_2026-11-17/round_27827/study.py')
prior=importlib.util.module_from_spec(spec); spec.loader.exec_module(prior)

def hashes():
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES}

def custody():
    if SCORED.exists() or (HERE/'results.json').exists(): raise RuntimeError('Look already scored')
    for p in [HERE/'PREREG.md',LOOK]:
        if subprocess.check_output(['git','show',f'{COMMIT}:{p.relative_to(ROOT)}'],cwd=ROOT)!=p.read_bytes(): raise RuntimeError('Protocol changed')
    for p,h in hashes().items():
        if f'{h}  {p}' not in (HERE/'PREREG.md').read_text(): raise RuntimeError('Input hash mismatch')
    rec=json.loads(LOOK.read_text())
    if (rec['status'],rec['family_id'],rec['sample_id'])!=('PLANNED',FAMILY,SAMPLE): raise RuntimeError('Registration invalid')
    for path in LEDGER.glob('*.jsonl'):
        for line in path.read_text().splitlines():
            try: obj=json.loads(line)
            except (ValueError,TypeError): continue
            if obj.get('status')=='SCORED' and (obj.get('family_id')==FAMILY or obj.get('sample_id')==SAMPLE): raise RuntimeError('Prior scored look: '+str(path))
    ledger=json.loads((ROOT/'research/model_continuous/look_ledger/ledger.json').read_text())
    for group in ledger.values():
        if not isinstance(group,list): continue
        for obj in group:
            if isinstance(obj,dict) and (obj.get('family_id')==FAMILY or obj.get('sample_id')==SAMPLE) and (obj.get('looks',0)>0 or obj.get('status')=='CLOSED'):
                raise RuntimeError('Prior ledger look or closure')

def prepare(frame, excluded):
    x=frame.sort_values(['player','date','game'],kind='stable').copy()
    if x.duplicated(['player','date']).any(): raise ValueError('Ambiguous same-day history')
    by=x.groupby('player',sort=False).assists
    x['n']=by.transform(lambda s:s.shift().rolling(20,min_periods=10).count())
    x['a']=by.transform(lambda s:s.shift().rolling(20,min_periods=10).sum())
    x=x.loc[x.season.isin([20232024,20242025]) & x.n.ge(10) & ~x.game.isin(excluded)].copy()
    x['mu']=(x.a+1)/(x.n+2)
    return x

def calculate(z,draws=5000,seed=27828):
    if z.empty or z.game.nunique()<2 or not np.isfinite(z.mu).all() or (z.mu<=0).any(): raise ValueError('Invalid sample')
    m=z.mu.to_numpy(float); assists=z.assists.to_numpy(int)
    p0=np.exp(-m); p1=p0*m
    q0=(1+m/2)**-2; q1=q0*m/(1+m/2)
    code,games=pd.factorize(z.game,sort=True); ng=len(games)
    rng=np.random.default_rng(seed)
    weights=rng.multinomial(ng,np.full(ng,1/ng),size=draws)
    denom=weights@np.bincount(code,minlength=ng)
    scores=[]; summaries=[]
    for threshold,p,q in [(1,1-p0,1-q0),(2,1-p0-p1,1-q0-q1)]:
        y=(assists>=threshold).astype(float)
        band=(q>=.7)&(q<=.9)
        summaries.append({'threshold':threshold,'observed':float(y.mean()),'baseline_mean':float(p.mean()),'candidate_mean':float(q.mean()),'band_n':int(band.sum()),'band_mean':float(q[band].mean()) if band.any() else None,'band_hit':float(y[band].mean()) if band.any() else None})
        for metric in ('brier','log_loss'):
            if metric=='brier': a=(p-y)**2; b=(q-y)**2
            else:
                pp=np.clip(p,.001,.999); qq=np.clip(q,.001,.999)
                a=-(y*np.log(pp)+(1-y)*np.log1p(-pp)); b=-(y*np.log(qq)+(1-y)*np.log1p(-qq))
            diff=b-a; d=float(diff.mean())
            boot=(weights@np.bincount(code,weights=diff,minlength=ng))/denom
            pv=min(1.,2*(1+np.count_nonzero(np.abs(boot-d)>=abs(d)))/(draws+1))
            scores.append({'threshold':threshold,'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),'difference':d,'ci_95':np.quantile(boot,[.025,.975]).tolist(),'raw_p':pv})
    order=sorted(range(len(scores)),key=lambda i:scores[i]['raw_p']); last=0.
    for rank,i in enumerate(order):
        last=max(last,min(1.,(len(order)-rank)*scores[i]['raw_p'])); scores[i]['holm_p']=last
        del scores[i]['raw_p']
    return {'n':len(z),'games':ng,'players':int(z.player.nunique()),'by_season':{str(k):int(v) for k,v in z.season.value_counts().sort_index().items()},'summaries':summaries,'scores':scores,'draws':draws,'seed':seed}

def main():
    custody(); before=hashes()
    with gzip.open(SOURCES[0],'rt') as f: archive=json.load(f)
    frame=prior.validate(archive)
    assists=[]
    for rec in archive['logs']:
        if rec['player'] in prior.QUARANTINE: continue
        for g in rec['data']['gameLog']:
            a=g.get('assists')
            if not isinstance(a,int) or isinstance(a,bool) or a<0: raise ValueError('Invalid assists')
            assists.append((rec['player'],g['gameId'],a))
    frame=frame.merge(pd.DataFrame(assists,columns=['player','game','assists']),on=['player','game'],validate='one_to_one',how='left')
    if frame.assists.isna().any(): raise ValueError('Missing assists')
    excluded=set()
    for p in SOURCES[1:]: excluded.update(pd.read_csv(p,usecols=['game_id']).game_id.astype(int))
    z=prepare(frame,excluded); result=calculate(z)
    if before!=hashes(): raise RuntimeError('Source changed')
    result.update({'prereg_commit':COMMIT,'source_sha256':before,'excluded_rink_games':len(excluded),'quarantined_players':sorted(prior.QUARANTINE)})
    (HERE/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    record={'round':27828,'status':'SCORED','family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':1,'prereg_commit':COMMIT,'n':result['n'],'games':result['games'],'comparisons':4,'holm_p':[s['holm_p'] for s in result['scores']],'results':'research/codex_buckwild_2026-11-17/round_27828/results.json','exposure':'source-exposed historical appearances; no market or promotion'}
    SCORED.write_text(json.dumps(record,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
