"""One-shot historical halftime comeback study; no live sources or prices."""
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import gzip
import hashlib
import json
import subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT/'research/codex_manager/look_ledger'
LOOK = LEDGER/'SOCCER_R27884_VENUE_LOOK.jsonl'
SCORED = LEDGER/'SOCCER_R27884_VENUE_SCORED.jsonl'
ABORT = LEDGER/'SOCCER_R27884_VENUE_ABORT.jsonl'
FAMILY = 'soccer|trailing_halftime_draw_or_win|venue_given_deficit'
SAMPLE = 'ITALY-SERIEA-2023-2025-OPENFOOTBALL'
SEASONS = ('2021-22','2022-23','2023-24','2024-25')
REGISTER = '49c053713'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check():
    if any(p.exists() for p in (SCORED,ABORT,HERE/'attempt.json',HERE/'results.json')):
        raise ValueError('attempt already started or resolved')
    for p in (HERE/'PREREG.md', HERE/'inputs.sha256', LOOK):
        if subprocess.check_output(['git','show',f'{REGISTER}:{p.relative_to(ROOT)}'],cwd=ROOT) != p.read_bytes():
            raise ValueError('registered file changed')
    for p in (HERE/'study.py', HERE/'test_study.py'):
        if subprocess.check_output(['git','show',f'HEAD:{p.relative_to(ROOT)}'],cwd=ROOT) != p.read_bytes():
            raise ValueError('scorer not committed')
    for p in LEDGER.glob('*SCORED*.jsonl'):
        for line in p.read_text().splitlines():
            if not line.strip(): continue
            rec=json.loads(line)
            if rec.get('family_id') == FAMILY:
                raise ValueError('family already scored: '+str(p))
            if rec.get('sample_id') == SAMPLE and rec.get('round') not in (27882, 27883):
                raise ValueError('unexpected sample score: '+str(p))
    old=(ROOT/'research/model_continuous/look_ledger/ledger.json').read_text()
    if FAMILY in old or SAMPLE in old: raise ValueError('matching old ledger')
    lines=(HERE/'inputs.sha256').read_text().splitlines()
    if len(lines)!=4: raise ValueError('wrong manifest length')
    for line in lines:
        expected, path=line.split(maxsplit=1)
        if digest(ROOT/path) != expected: raise ValueError('source hash mismatch: '+path)


def parse(payload, season):
    matches=payload['matches']
    if not isinstance(matches,list) or len(matches)!=380: raise ValueError('fixture count')
    year=int(season[:4]); teams=set(); pairs=Counter(); rows=[]; missing_final=missing_half=inferred=0
    def valid(x): return isinstance(x,list) and len(x)==2 and all(type(v) is int and v>=0 for v in x)
    for m in matches:
        h,a=m['team1'],m['team2']; d=date.fromisoformat(m['date'])
        if not isinstance(h,str) or not h.strip() or not isinstance(a,str) or not a.strip() or h==a: raise ValueError('teams')
        if not date(year,7,1)<=d<date(year+1,7,1): raise ValueError('date')
        teams.update((h,a)); pairs[h,a]+=1
        scores=m.get('score',{})
        if not isinstance(scores,dict): raise ValueError('bad score')
        full=scores.get('ft')
        if full is None: missing_final+=1; continue
        if not valid(full): raise ValueError('invalid final')
        half=scores.get('ht')
        if half is None and full==[0,0]: half=[0,0]; inferred+=1
        if half is None: missing_half+=1; continue
        if not valid(half) or any(x>y for x,y in zip(half,full)): raise ValueError('invalid half')
        if half[0] != half[1]:
            trailing = h if half[0]<half[1] else a
            recover = int(full[0]>=full[1]) if trailing==h else int(full[1]>=full[0])
            rows.append((d,season,(1 if abs(half[0]-half[1]) == 1 else 2, 'home' if trailing == h else 'away'),recover))
    if len(teams)!=20 or any(pairs[h,a]!=1 for h in teams for a in teams if h!=a): raise ValueError('schedule')
    if missing_final>10 or 380-missing_final-missing_half<361: raise ValueError('coverage')
    return rows,{'season':season,'fixtures':380,'missing_final':missing_final,'missing_half':missing_half,'inferred_zero_zero':inferred,'trailing_games':len(rows)}


def predict(rows,min_prior=100):
    days=defaultdict(list)
    for row in rows: days[row[0]].append(row)
    n=win=0; group_n=Counter(); group_win=Counter(); cell_n=Counter(); cell_win=Counter(); out=[]; skipped=0
    for day in sorted(days):
        for _,season,cell,y in days[day]:
            group,venue=cell
            if season in SEASONS[2:]:
                if n<min_prior: skipped+=1; continue
                pooled=(win+5)/(n+20)
                baseline=(group_win[group]+20*pooled)/(group_n[group]+20)
                candidate=(cell_win[cell]+20*baseline)/(cell_n[cell]+20)
                out.append((str(day),season,cell,y,baseline,candidate))
        for _,_,cell,y in days[day]:
            group,venue=cell
            n+=1; win+=y; group_n[group]+=1; group_win[group]+=y; cell_n[cell]+=1; cell_win[cell]+=y
    return out,skipped


def score(rows,draws=5000):
    if len(rows)<100 or len({r[3] for r in rows})!=2: raise ValueError('insufficient evaluation')
    y,a,b=np.asarray([r[3:] for r in rows],dtype=float).T
    n=len(y); weights=np.random.default_rng(27884).multinomial(n,np.full(n,1/n),size=draws)
    metrics=[]; pvals=[]
    for name in ('brier','log_loss'):
        if name=='brier': sa=(a-y)**2; sb=(b-y)**2
        else:
            aa=np.clip(a,.001,.999); bb=np.clip(b,.001,.999)
            sa=-y*np.log(aa)-(1-y)*np.log1p(-aa); sb=-y*np.log(bb)-(1-y)*np.log1p(-bb)
        d=sb-sa; point=float(d.mean()); boot=weights@d/n
        p=(1+int(np.count_nonzero(np.abs(boot-point)>=abs(point))))/(draws+1)
        pvals.append(p); metrics.append({'metric':name,'baseline':float(sa.mean()),'candidate':float(sb.mean()),'difference':point,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    prev=0.
    for rank,i in enumerate(np.argsort(pvals)):
        prev=max(prev,min(1.,pvals[i]*(2-rank))); metrics[i]['holm_p']=float(prev)
    band=(b>=.7)&(b<=.9)
    return {'n':n,'by_season':{s:sum(r[1]==s for r in rows) for s in SEASONS[2:]},'hits':int(y.sum()),'baseline_mean':float(a.mean()),'candidate_mean':float(b.mean()),'band_n':int(band.sum()),'band_hits':int(y[band].sum()),'band_mean':float(b[band].mean()) if band.any() else None,'metrics':metrics}


def main():
    check()
    (HERE/'attempt.json').write_text('{"status":"started"}\n')
    try:
        lines=(HERE/'inputs.sha256').read_text().splitlines(); rows=[]; coverage=[]
        for season,line in zip(SEASONS,lines):
            expected,path=line.split(maxsplit=1)
            if not path.endswith('italy_'+season+'.json.gz'): raise ValueError('manifest season order')
            data=json.loads(gzip.decompress((ROOT/path).read_bytes()))
            r,c=parse(data,season); rows.extend(r); coverage.append(c)
        preds,skipped=predict(rows); result=score(preds)
        for line in lines:
            expected,path=line.split(maxsplit=1)
            if digest(ROOT/path)!=expected: raise ValueError('source changed during scoring')
        result['venues']={v:{'n':sum(r[2][1]==v for r in preds),'hits':sum(r[3] for r in preds if r[2][1]==v)} for v in ('home','away')}
        result.update({'coverage':coverage,'warmup_skipped':skipped,'prereg_commit':REGISTER,'status':'SCORED_EXPLORATORY'})
        with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2,allow_nan=False); f.write('\n')
        rec={'record_type':'scored_look','status':'SCORED_EXPLORATORY','round':27884,'family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'broad_family':'soccer|trailing_halftime_draw_or_win|comeback_model','broad_family_look_index':3,'sample_look_index':3,'max_scored_looks':3,'counts_toward_family_cap':True,'prereg_commit':REGISTER,'n':result['n'],'holm_p':[x['holm_p'] for x in result['metrics']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'note':'Exposed historical venue given deficit; unpriced, no promotion. Third and final broad family and sample look.'}
        with SCORED.open('x') as f: f.write(json.dumps(rec,sort_keys=True)+'\n')
        print(json.dumps(result,indent=2))
    except Exception as e:
        with ABORT.open('x') as f: f.write(json.dumps({'record_type':'aborted_look','status':'ABORTED_UNSCORED','round':27884,'family_id':FAMILY,'sample_id':SAMPLE,'reason':str(e),'note':'One attempt; no repair or rerun.'})+'\n')
        raise

if __name__=='__main__': main()
