import json, gzip, glob
from pathlib import Path
from collections import defaultdict, Counter
import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri
from numpy.polynomial.hermite_e import hermegauss
from score_priced import losses, bootstrap

BASE=Path('data/paper_trial_2026-11-06_to_2026-12-05/days')
OUT=Path('research/quant_models_2026-11-30/results/joint_copula.json')
result=json.loads(OUT.read_text()); gh,gw=hermegauss(60); gw/=gw.sum()
rho=result['rho_C1']; leagues=result['rho_C2']; rows=[]; counts=Counter()
for day in ['2026-11-22','2026-11-23','2026-11-24','2026-11-25','2026-11-26']:
    root=BASE/day; paths=sorted(glob.glob(str(root/'leg_grades_*.json.gz')))
    paths=[p for p in paths if not any(s in Path(p).name for s in ['20261128','20261129'])]
    if not paths or not (root/'tickets.json').exists(): continue
    with gzip.open(paths[-1],'rt') as f: grades=json.load(f)
    bykey=defaultdict(set)
    for grade in grades:
        if grade.get('grade') in ('win','loss'): bykey[(grade.get('ticker'),grade.get('side'))].add(grade['grade'])
    for t in json.loads((root/'tickets.json').read_text()).get('tickets',[]):
        legs=t.get('legs',[]); counts['tickets_seen']+=1
        if not legs: counts['no_legs']+=1; continue
        groups=defaultdict(list); ys=[]; ok=True
        for leg in legs:
            key=(leg.get('ticker'),leg.get('side')); status=bykey.get(key,set()); game=leg.get('event_id') or leg.get('game'); ask=leg.get('ask')
            if len(status)!=1 or not game or not isinstance(ask,(int,float)) or not 0<ask<1: ok=False; break
            lg=leg.get('league'); m=leg.get('model_p'); market=str(leg.get('market','')); prop=market.startswith('PROP:')
            w=.13 if lg=='nba' and prop else .35 if lg=='nhl' and prop else 0
            q=ask if not isinstance(m,(int,float)) or m>=.95 else w*m+(1-w)*ask
            groups[(str(game),lg)].append((ask,q)); ys.append(int(next(iter(status))=='win'))
        if not ok: counts['missing_or_ambiguous_grade_price_or_game']+=1; continue
        rec={'game':day,'y':int(all(ys)),'n_legs':len(legs),'tag':t.get('tag')}
        for j,label in enumerate(['ask','rprod']):
            val={'I':1.,'C1':1.,'C2':1.,'P':1.}; eligible_pair=True
            for (_,lg),v in groups.items():
                q=np.array([i[j] for i in v]); val['I']*=float(np.prod(q))
                for key,r in [('C1',rho),('C2',leagues.get(lg,{}).get('rho') or 0)]:
                    prob=np.prod(q) if r==0 else gw@np.prod(ndtr((ndtri(q)[:,None]-np.sqrt(r)*gh)/np.sqrt(1-r)),axis=0)
                    val[key]*=float(prob)
                if len(q)>2: eligible_pair=False
                elif len(q)==2:
                    z=q[0]*q[1]+rho*np.sqrt(q[0]*(1-q[0])*q[1]*(1-q[1])); val['P']*=float(np.clip(z,max(0,sum(q)-1),min(q)))
                else: val['P']*=float(q[0])
            for model,p in val.items(): rec[label+'_'+model]=p if model!='P' or eligible_pair else None
        rows.append(rec); counts['complete']+=1
res={'sample':'Paper trial eval ticket days Nov 22-26 with fully joined binary grades, timely recorded leg asks; Nov 27 grade file has Nov 28 timestamp and is not opened. Tickets grouped by ticket day. Illustrative ticket payouts are not executable combo prices.','counts':dict(counts),'n_tickets':len(rows),'status':'non-evidence' if len(rows)<20 else 'secondary','scores':{},'tickets':rows}
if rows:
    df=pd.DataFrame(rows)
    for label in ['ask','rprod']:
        res['scores'][label]={}
        for model in ['I','C1','C2','P']:
            z=df[df[label+'_'+model].notna()]; y=z.y.to_numpy(); p=z[label+'_'+model].to_numpy()
            if not len(z): continue
            loss=losses(p,y).mean(axis=0); ci=bootstrap(z,losses(z[label+'_I'],y)-losses(p,y),20261132)
            res['scores'][label][model]={'n_tickets':len(z),'logloss':float(loss[0]),'brier':float(loss[1]),'mean_predicted':float(p.mean()),'realized':float(y.mean()),'I_minus_model_logloss':ci[0],'I_minus_model_brier':ci[1]}
result['tickets']=res
real=json.loads(Path('research/quant_models_2026-11-30/results/kelly.json').read_text())
rr=[t for t in real['tickets'] if t['part']=='eval']
real_out={'sample':'Real filled tickets, legal settlement and complete leg prices, same as Kelly eval; clustered by primary game.','n_tickets':len(rr),'status':'non-evidence' if len(rr)<20 else 'secondary','scores':{}}
if rr:
    df=pd.DataFrame([{'game':t['primary_game'],'y':t['y'],**t['joint']} for t in rr])
    for label in ['ask','rprod']:
        real_out['scores'][label]={}
        for model in ['I','C1','C2','P']:
            z=df[df[label+'_'+model].notna()]; y=z.y.to_numpy(); p=z[label+'_'+model].to_numpy()
            if not len(z): continue
            loss=losses(p,y).mean(axis=0); ci=bootstrap(z,losses(z[label+'_I'],y)-losses(p,y),20261132)
            real_out['scores'][label][model]={'n_tickets':len(z),'logloss':float(loss[0]),'brier':float(loss[1]),'mean_predicted':float(p.mean()),'realized':float(y.mean()),'I_minus_model_logloss':ci[0],'I_minus_model_brier':ci[1]}
result['real_tickets']=real_out
OUT.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
print(counts)
