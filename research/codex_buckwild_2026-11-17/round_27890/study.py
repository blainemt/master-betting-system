"""Single preregistered Dutch historical study. No live databases or trading."""
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.request import urlopen
import hashlib
import json
import subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
SEASONS = ('2021-22','2022-23','2023-24','2024-25')
ROOT=HERE.parents[2]
LEDGER=ROOT/'research/codex_manager/look_ledger'
FAMILY='soccer|halftime_leader_second_half_goal|lead_size_shrink'
SAMPLE='NETHERLANDS-EREDIVISIE-2023-2025-OPENFOOTBALL'


def custody():
    tracked=[HERE/'PREREG.md', HERE/'study.py', HERE/'test_study.py', LEDGER/'SOCCER_R27890_LEAD_GOAL_LOOK.jsonl']
    for p in tracked:
        saved=subprocess.check_output(['git','show','HEAD:'+str(p.relative_to(ROOT))],cwd=ROOT)
        if saved!=p.read_bytes(): raise ValueError('uncommitted protocol or implementation')
    planned=json.loads(tracked[-1].read_text())
    if planned['family_id']!=FAMILY or planned['sample_id']!=SAMPLE: raise ValueError('wrong registration')
    if (LEDGER/'SOCCER_R27890_LEAD_GOAL_ABORT.jsonl').exists() or (LEDGER/'SOCCER_R27890_LEAD_GOAL_SCORED.jsonl').exists():
        raise ValueError('look already disposed')
    for p in LEDGER.glob('*SCORED*.jsonl'):
        for line in p.read_text().splitlines():
            try: entry=json.loads(line)
            except (ValueError,TypeError): continue
            if entry.get('family_id')==FAMILY or entry.get('sample_id')==SAMPLE:
                raise ValueError('existing family or sample score: '+str(p))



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
            y=int((fh-hh if leader==0 else fa-ha)>0)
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
    a=np.array([r[4] for r in rows]); b=np.array([r[5] for r in rows]); draws=np.random.default_rng(27890).integers(0,len(rows),size=(5000,len(rows)))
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
    custody()
    if (HERE/'results.json').exists() or any((HERE/f'nl_{s}.json').exists() for s in SEASONS):
        raise RuntimeError('attempt already exists')
    parsed=[]; stats={}; hashes={}
    for season in SEASONS:
        url=f'https://raw.githubusercontent.com/openfootball/football.json/master/{season}/nl.1.json'
        with urlopen(url,timeout=30) as response: raw=response.read()
        path=HERE/f'nl_{season}.json'
        with path.open('xb') as f: f.write(raw)
        hashes[season]=hashlib.sha256(raw).hexdigest()
        data, stats[season]=parse(raw,season); parsed.extend(data)
    result={'source_sha256':hashes,'source_coverage':stats,**score(forecast(parsed))}
    with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2); f.write('\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
