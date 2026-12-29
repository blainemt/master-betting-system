"""Registered one-shot Portuguese halftime-state research, no betting or DBs."""
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen
import hashlib, json, subprocess
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
LEDGER=ROOT/'research/codex_manager/look_ledger'
FAMILY='soccer|full_time_draw|halftime_tie_group_shrink'
SAMPLE='PORTUGAL-PRIMEIRA-2023-2025-OPENFOOTBALL'
SEASONS=('2021-22','2022-23','2023-24','2024-25')
LOOK=LEDGER/'SOCCER_R27885_HALFTIME_DRAW_LOOK.jsonl'
SCORED=LEDGER/'SOCCER_R27885_HALFTIME_DRAW_SCORED.jsonl'
ABORT=LEDGER/'SOCCER_R27885_HALFTIME_DRAW_ABORT.jsonl'

def validate(payload,season):
    matches=payload['matches']
    if len(matches)!=306: raise ValueError('fixture count')
    year=int(season[:4]); teams=set(); pairs=Counter(); rows=[]; missing_final=missing_half=inferred=0
    def valid(x): return isinstance(x,list) and len(x)==2 and all(type(v) is int and v>=0 for v in x)
    for m in matches:
        home,away=m['team1'],m['team2']; day=date.fromisoformat(m['date'])
        if not isinstance(home,str) or not home or not isinstance(away,str) or not away or home==away or not date(year,7,1)<=day<date(year+1,7,1): raise ValueError('team or date')
        teams.update((home,away)); pairs[home,away]+=1
        scores=m.get('score',{})
        if not isinstance(scores,dict): raise ValueError('score object')
        full=scores.get('ft')
        if full is None: missing_final+=1; continue
        if not valid(full): raise ValueError('final')
        half=scores.get('ht')
        if half is None and full==[0,0]: half=[0,0]; inferred+=1
        if half is None: missing_half+=1; continue
        if not valid(half) or any(h>f for h,f in zip(half,full)): raise ValueError('halftime')
        rows.append((day,season,int(half[0]==half[1]),int(full[0]==full[1])))
    if len(teams)!=18 or any(pairs[h,a]!=1 for h in teams for a in teams if h!=a): raise ValueError('schedule')
    if missing_final>10 or len(rows)<290: raise ValueError('coverage')
    return rows,{'season':season,'fixtures':len(matches),'usable':len(rows),'missing_final':missing_final,'missing_halftime':missing_half,'inferred_halftime_0_0':inferred}

def predict(rows,min_prior=400):
    days=defaultdict(list)
    for row in rows: days[row[0]].append(row)
    n=w=0; gn=Counter(); gw=Counter(); out=[]; skipped=0
    for day in sorted(days):
        for _,season,g,y in days[day]:
            if season in SEASONS[2:]:
                if n<min_prior: skipped+=1; continue
                baseline=(w+10)/(n+40); candidate=(gw[g]+40*baseline)/(gn[g]+40)
                out.append((str(day),season,g,y,baseline,candidate))
        for _,_,g,y in days[day]: n+=1; w+=y; gn[g]+=1; gw[g]+=y
    return out,skipped

def score(rows):
    if len(rows)<100 or len({r[3] for r in rows})!=2: raise ValueError('insufficient outcomes')
    y,a,b=np.asarray([r[3:] for r in rows],float).T
    n=len(y); weights=np.random.default_rng(27885).multinomial(n,np.full(n,1/n),size=5000)
    metrics=[]; ps=[]
    for name in ('brier','log_loss'):
        if name=='brier': la=(a-y)**2; lb=(b-y)**2
        else:
            aa=np.clip(a,.001,.999); bb=np.clip(b,.001,.999)
            la=-y*np.log(aa)-(1-y)*np.log1p(-aa); lb=-y*np.log(bb)-(1-y)*np.log1p(-bb)
        diff=lb-la; estimate=float(diff.mean()); boot=weights@diff/n
        ps.append((1+np.count_nonzero(np.abs(boot-estimate)>=abs(estimate)))/5001)
        metrics.append({'metric':name,'baseline':float(la.mean()),'candidate':float(lb.mean()),'difference':estimate,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    previous=0
    for rank,i in enumerate(np.argsort(ps)):
        previous=max(previous,min(1.,float(ps[i])*(2-rank))); metrics[i]['holm_p']=previous
    band=(b>=.7)&(b<=.9)
    return {'n':n,'hits':int(y.sum()),'baseline_mean':float(a.mean()),'candidate_mean':float(b.mean()),'band_n':int(band.sum()),'metrics':metrics,
            'by_season':{s:sum(r[1]==s for r in rows) for s in SEASONS[2:]},
            'by_tied':{str(g):{'n':sum(r[2]==g for r in rows),'hits':sum(r[3] for r in rows if r[2]==g),'candidate_mean':float(np.mean([r[5] for r in rows if r[2]==g])) if any(r[2]==g for r in rows) else None} for g in (0,1)}}

def check():
    if any(p.exists() for p in (SCORED,ABORT,HERE/'attempt.json',HERE/'results.json')): raise ValueError('attempt already made')
    for p,rev in ((HERE/'PREREG.md','8edba9648'),(LOOK,'8edba9648'),(HERE/'study.py','HEAD'),(HERE/'test_study.py','HEAD')):
        if subprocess.check_output(['git','show',f'{rev}:{p.relative_to(ROOT)}'],cwd=ROOT)!=p.read_bytes(): raise ValueError('uncommitted or altered protocol/code')
    for p in LEDGER.glob('*SCORED*.jsonl'):
        for line in p.read_text().splitlines():
            if line.strip():
                record=json.loads(line)
                if record.get('family_id')==FAMILY or record.get('sample_id')==SAMPLE: raise ValueError('unexpected prior score: '+str(p))
    old=(ROOT/'research/model_continuous/look_ledger/ledger.json').read_text()
    if FAMILY in old or SAMPLE in old: raise ValueError('matching old ledger')

def main():
    check(); (HERE/'attempt.json').write_text('{"status":"started"}\n')
    hashes={}; coverage=[]
    try:
        all_rows=[]
        for season in SEASONS:
            url=f'https://raw.githubusercontent.com/openfootball/football.json/master/{season}/pt.1.json'
            with urlopen(Request(url,headers={'User-Agent':'historical-paper-research'}),timeout=30) as response: body=response.read(2_000_001)
            if len(body)>2_000_000: raise ValueError('oversize source')
            path=HERE/f'portugal_{season}.json'; path.write_bytes(body); hashes[season]=hashlib.sha256(body).hexdigest()
            rows,info=validate(json.loads(body),season); all_rows.extend(rows); coverage.append(info)
        predictions,skipped=predict(all_rows); result=score(predictions)
        result.update({'coverage':coverage,'sha256':hashes,'warmup_skipped':skipped,'prereg_commit':'8edba9648','status':'SCORED_EXPLORATORY'})
        with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2,allow_nan=False); f.write('\n')
        rec={'record_type':'scored_look','status':'SCORED_EXPLORATORY','round':27885,'family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':1,'counts_toward_family_cap':True,'n':result['n'],'holm_p':[m['holm_p'] for m in result['metrics']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'note':'Exposed retrospective unpriced research; no promotion.'}
        with SCORED.open('x') as f: f.write(json.dumps(rec,sort_keys=True)+'\n')
        print(json.dumps(result,indent=2))
    except Exception as e:
        with ABORT.open('x') as f: f.write(json.dumps({'record_type':'aborted_look','status':'ABORTED_UNSCORED','round':27885,'family_id':FAMILY,'sample_id':SAMPLE,'reason':str(e),'sha256_fetched':hashes,'coverage_before_abort':coverage,'note':'One attempt; no repair or rerun.'})+'\n')
        raise
if __name__=='__main__': main()
