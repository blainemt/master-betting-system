"""One registered, paper-only historical test; no market or live inputs."""
from collections import Counter
from datetime import date
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
LEDGER=ROOT/'research/codex_manager/look_ledger'
SEASONS=('2021-22','2022-23','2023-24','2024-25')
FAMILY='soccer|halftime_trailing_team_second_half_goal|deficit_size_shrink'
SAMPLE='NETHERLANDS-EREDIVISIE-2023-2025-OPENFOOTBALL'

def parse(raw, season):
    games=json.loads(raw)['matches']; teams=set(); pairs=Counter(); out=[]; missing_final=0
    if len(games)!=306:
        raise ValueError('wrong fixture count')
    year=int(season[:4])
    for m in games:
        h,a=m['team1'],m['team2']; day=date.fromisoformat(m['date'])
        if not isinstance(h,str) or not isinstance(a,str) or not h.strip() or not a.strip() or h==a:
            raise ValueError('invalid teams')
        if not date(year,7,1)<=day<date(year+1,7,1):
            raise ValueError('invalid date')
        teams.update([h,a]); pairs[(h,a)]+=1
        score=m.get('score') or {}; ft=score.get('ft'); ht=score.get('ht')
        if ft is None:
            missing_final+=1; continue
        valid=lambda x: isinstance(x,list) and len(x)==2 and all(type(i) is int and i>=0 for i in x)
        if not valid(ft): raise ValueError('invalid final')
        if ht is None and ft==[0,0]: ht=[0,0]
        if ht is None: continue
        if not valid(ht) or any(ht[i]>ft[i] for i in (0,1)): raise ValueError('invalid halftime')
        out.append((day,season,h,a,ht[0],ht[1],ft[0],ft[1]))
    if len(teams)!=18 or any(pairs[(h,a)]!=1 for h in teams for a in teams if h!=a):
        raise ValueError('incomplete schedule')
    if missing_final>10 or len(out)<290: raise ValueError('insufficient complete games')
    return out, {'fixtures':len(games),'usable':len(out),'missing_final':missing_final,'excluded':len(games)-len(out)}


def forecast(rows):
    rows=sorted(rows); n=w=0; group_n=[0,0]; group_w=[0,0]; output=[]
    dates=sorted({r[0] for r in rows})
    bydate={d:[] for d in dates}
    for row in rows: bydate[row[0]].append(row)
    for d in dates:
        updates=[]
        for _,season,h,a,hh,ha,fh,fa in bydate[d]:
            if hh==ha: continue
            leader=0 if hh>ha else 1
            gap=abs(hh-ha); group=0 if gap==1 else 1
            y=int((fa-ha if leader==0 else fh-hh)>0)
            if season in ('2023-24','2024-25') and n>=100:
                baseline=(w+10)/(n+20)
                candidate=(group_w[group]+30*baseline)/(group_n[group]+30)
                output.append((season,d.isoformat(),group,y,baseline,candidate))
            updates.append((group,y))
        for group,y in updates:
            n+=1; w+=y; group_n[group]+=1; group_w[group]+=y
    return output


def score(rows):
    if len(rows)<100: raise ValueError('too few observations')
    y=np.array([r[3] for r in rows],dtype=float)
    if len(set(y))!=2: raise ValueError('one outcome class')
    a=np.array([r[4] for r in rows]); b=np.array([r[5] for r in rows]); draws=np.random.default_rng(27891).integers(0,len(rows),size=(5000,len(rows)))
    metrics=[]
    for name in ('brier','log_loss'):
        if name=='brier': la=(a-y)**2; lb=(b-y)**2
        else:
            aa=np.clip(a,.001,.999); bb=np.clip(b,.001,.999)
            la=-(y*np.log(aa)+(1-y)*np.log1p(-aa)); lb=-(y*np.log(bb)+(1-y)*np.log1p(-bb))
        diff=lb-la; mean=float(diff.mean()); boot=diff[draws].mean(axis=1)
        p=(1+int(np.count_nonzero(np.abs(boot-mean)>=abs(mean))))/5001
        metrics.append({'metric':name,'baseline':float(la.mean()),'candidate':float(lb.mean()),'difference':mean,'ci95':np.quantile(boot,[.025,.975]).tolist(),'raw':p})
    order=sorted(range(2),key=lambda i:metrics[i]['raw']); previous=0
    for rank,i in enumerate(order):
        previous=max(previous,min(1,(2-rank)*metrics[i].pop('raw'))); metrics[i]['holm_p']=previous
    band=(b>=.7)&(b<=.9)
    return {'n':len(rows),'n_dates':len({r[1] for r in rows}),'season_counts':dict(Counter(r[0] for r in rows)),
            'groups':{str(k+1):{'n':sum(r[2]==k for r in rows),'hits':sum(r[3] for r in rows if r[2]==k)} for k in (0,1)},
            'hits':int(y.sum()),'mean_baseline':float(a.mean()),'mean_candidate':float(b.mean()),
            'band_70_90':{'n':int(band.sum()),'hits':int(y[band].sum()),'mean_p':float(b[band].mean()) if band.any() else None},'metrics':metrics}



def main():
    paths=[HERE/'PREREG.md',HERE/'inputs.sha256',HERE/'study.py',HERE/'test_study.py',LEDGER/'SOCCER_R27891_TRAIL_GOAL_LOOK.jsonl']
    for path in paths:
        committed=subprocess.check_output(['git','show','HEAD:'+str(path.relative_to(ROOT))],cwd=ROOT)
        if committed!=path.read_bytes(): raise ValueError('Uncommitted study dependency: '+str(path))
    if (HERE/'results.json').exists() or (LEDGER/'SOCCER_R27891_TRAIL_GOAL_SCORED.jsonl').exists() or (LEDGER/'SOCCER_R27891_TRAIL_GOAL_ABORT.jsonl').exists():
        raise ValueError('Study has already been attempted or disposed')
    registration=json.loads(paths[-1].read_text())
    if registration['family_id']!=FAMILY or registration['sample_id']!=SAMPLE: raise ValueError('Incorrect registration')
    family_scores=[]; sample_scores=[]
    for path in LEDGER.glob('*SCORED*.jsonl'):
        for line in path.read_text().splitlines():
            try: e=json.loads(line)
            except (ValueError,TypeError): continue
            if e.get('family_id')==FAMILY: family_scores.append(str(path))
            if e.get('sample_id')==SAMPLE: sample_scores.append(e.get('round'))
    if family_scores or sample_scores!=[27890]: raise ValueError('Unexpected family or sample scores: '+str((family_scores,sample_scores)))
    parsed=[]; coverage={}; hashes={}
    for line in (HERE/'inputs.sha256').read_text().splitlines():
        expected, filename=line.split(maxsplit=1); path=ROOT/filename.strip()
        raw=path.read_bytes(); actual=hashlib.sha256(raw).hexdigest()
        if expected!=actual: raise ValueError('Input hash mismatch: '+filename)
        season=path.stem[3:]
        if season not in SEASONS or season in hashes: raise ValueError('Wrong input season')
        data,coverage[season]=parse(raw,season); hashes[season]=actual; parsed.extend(data)
    if set(hashes)!=set(SEASONS): raise ValueError('Missing input')
    result={'source_sha256':hashes,'source_coverage':coverage,**score(forecast(parsed))}
    with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2); f.write('\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
