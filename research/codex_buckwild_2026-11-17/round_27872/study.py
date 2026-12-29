"""One registered, unpriced, chronological half-total/full-margin joint study."""
from collections import Counter, defaultdict, deque
from datetime import date
from pathlib import Path
import hashlib
import json
import subprocess
from urllib.request import urlopen
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
FAMILY = 'soccer|first_half_goal_and_home_margin_2plus|empirical_joint_vs_product'
SAMPLE = 'SPAIN-LALIGA-2023-2025-OPENFOOTBALL'
PLAN = LEDGER / 'SOCCER_R27872_HALF_MARGIN_LOOK.jsonl'
SCORED = LEDGER / 'SOCCER_R27872_HALF_MARGIN_SCORED.jsonl'
ABORT = LEDGER / 'SOCCER_R27872_HALF_MARGIN_ABORT.jsonl'
SEASONS = ('2021-22','2022-23','2023-24','2024-25')


def parse(raw, season):
    matches = json.loads(raw)['matches']
    if not isinstance(matches,list) or len(matches)!=380: raise ValueError('invalid match count')
    year=int(season[:4]); teams=set(); pairs=Counter(); rows=[]; inferred=missing=0
    for m in matches:
        home,away=m['team1'],m['team2']
        if not isinstance(home,str) or not home.strip() or not isinstance(away,str) or not away.strip() or home==away: raise ValueError('invalid team')
        day=date.fromisoformat(m['date'])
        if not date(year,7,1)<=day<date(year+1,7,1): raise ValueError('invalid season date')
        def valid(s): return isinstance(s,list) and len(s)==2 and all(type(x) is int and x>=0 for x in s)
        full=m['score']['ft']; half=m['score'].get('ht')
        if not valid(full): raise ValueError('invalid final')
        if half is None and full==[0,0]: half=[0,0]; inferred+=1
        pairs[home,away]+=1; teams.update((home,away))
        if half is None: missing+=1; continue
        if not valid(half) or any(x>y for x,y in zip(half,full)): raise ValueError('invalid halftime')
        rows.append((day,season,int(sum(half)>=1),int(full[0]-full[1]>=2)))
    if len(teams)!=20 or any(pairs[h,a]!=1 for h in teams for a in teams if h!=a): raise ValueError('invalid double round robin')
    if len(rows)<361: raise ValueError('halftime coverage below 95 percent')
    return rows, {'season':season,'games':380,'complete_or_inferred':len(rows),'inferred_zero_zero':inferred,'missing':missing}


def predict(rows):
    days=defaultdict(list)
    for row in rows: days[row[0]].append(row)
    history=deque(maxlen=300); forecasts=[]; excluded=0
    for day in sorted(days):
        batch=days[day]
        for _,season,a,b in batch:
            if season in SEASONS[2:]:
                if len(history)<100: excluded+=1; continue
                n=len(history)
                pa=(1+sum(x for x,_ in history))/(n+2)
                pb=(1+sum(y for _,y in history))/(n+2)
                joint=(1+sum(x*y for x,y in history))/(n+2)
                forecasts.append((str(day),season,a*b,pa*pb,joint))
        history.extend((a,b) for _,_,a,b in batch)
    return forecasts,excluded


def calculate(rows):
    if len(rows)<2 or len({r[2] for r in rows})<2: raise ValueError('insufficient outcomes')
    y,base,cand=np.array([r[2:] for r in rows],dtype=float).T
    n=len(y); rng=np.random.default_rng(27872)
    weights=rng.multinomial(n,np.full(n,1/n),size=5000)
    metrics=[]; ps=[]
    for name in ('brier','log_loss'):
        if name=='brier': first=(base-y)**2; second=(cand-y)**2
        else:
            a=np.clip(base,.001,.999); b=np.clip(cand,.001,.999)
            first=-y*np.log(a)-(1-y)*np.log1p(-a); second=-y*np.log(b)-(1-y)*np.log1p(-b)
        delta=second-first; mean=float(delta.mean()); boot=weights@delta/n
        p=(1+int(np.count_nonzero(np.abs(boot-mean)>=abs(mean))))/5001
        metrics.append({'metric':name,'baseline':float(first.mean()),'candidate':float(second.mean()),'difference':mean,'ci95':np.quantile(boot,[.025,.975]).tolist()}); ps.append(p)
    adj=0.
    for rank,idx in enumerate(np.argsort(ps)):
        adj=max(adj,min(1.,(2-rank)*ps[idx])); metrics[idx]['holm_p']=adj
    band=(cand>=.7)&(cand<=.9)
    return {'n':n,'season_n':{s:sum(r[1]==s for r in rows) for s in SEASONS[2:]},'first_date':min(r[0] for r in rows),'last_date':max(r[0] for r in rows),'hits':int(y.sum()),'baseline_mean':float(base.mean()),'candidate_mean':float(cand.mean()),'band_n':int(band.sum()),'band_hits':int(y[band].sum()),'band_mean':float(cand[band].mean()) if band.any() else None,'metrics':metrics}


def check():
    if any(p.exists() for p in (SCORED,ABORT,HERE/'results.json')): raise RuntimeError('look already resolved')
    for p in (HERE/'PREREG.md',PLAN,HERE/'study.py',HERE/'test_study.py'):
        if subprocess.check_output(['git','show','HEAD:'+str(p.relative_to(ROOT))],cwd=ROOT)!=p.read_bytes(): raise RuntimeError('uncommitted or modified: '+str(p))
    for path in LEDGER.glob('*SCORED*.jsonl'):
        for line in path.read_text().splitlines():
            try: rec=json.loads(line)
            except json.JSONDecodeError: continue
            if rec.get('family_id')==FAMILY or rec.get('sample_id')==SAMPLE: raise RuntimeError('existing family or sample look: '+str(path))
    old=(ROOT/'research/model_continuous/look_ledger/ledger.json').read_text()
    if FAMILY in old or SAMPLE in old: raise RuntimeError('older ledger match')


def main():
    check(); allrows=[]; coverage=[]; hashes={}
    try:
        for season in SEASONS:
            url=f'https://raw.githubusercontent.com/openfootball/football.json/master/{season}/es.1.json'
            with urlopen(url,timeout=25) as response: raw=response.read(2_000_001)
            if len(raw)>2_000_000: raise ValueError('source too large')
            with (HERE/f'spain_{season}.json').open('xb') as f: f.write(raw)
            hashes[season]=hashlib.sha256(raw).hexdigest()
            rows,info=parse(raw,season); allrows.extend(rows); coverage.append(info)
        predictions,excluded=predict(allrows); result=calculate(predictions)
        result.update(coverage=coverage,source_sha256=hashes,history_excluded=excluded)
        check()
        with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2); f.write('\n')
        record={'record_type':'scored_look','status':'SCORED_EXPLORATORY','round':27872,'family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':1,'n_matches':result['n'],'holm_p':[x['holm_p'] for x in result['metrics']],'results_path':str((HERE/'results.json').relative_to(ROOT))}
        with SCORED.open('x') as f: f.write(json.dumps(record)+'\n')
        print(json.dumps(result,indent=2))
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:
        with ABORT.open('x') as f: f.write(json.dumps({'record_type':'aborted_look','status':'ABORTED_UNSCORED','round':27872,'family_id':FAMILY,'sample_id':SAMPLE,'reason':str(exc),'completed_coverage':coverage,'source_sha256':hashes,'counts_as_scored_look':False})+'\n')
        print('ABORT:',exc)


if __name__=='__main__': main()
