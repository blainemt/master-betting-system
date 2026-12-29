from pathlib import Path
import json
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parent
r=json.loads((P/'results.json').read_text()); d=pd.read_csv(P/'predictions.csv.gz',dtype={'gid':str,'player':str})
z=d.sort_values(['season','gid','team']);z=z[z.groupby(['season','gid']).team.transform('nunique').eq(2)];g=z.groupby(['season','gid']);a=g.nth(0).reset_index();b=g.nth(1).reset_index();x=a.merge(b,on=['season','gid'],suffixes=('1','2'),validate='one_to_one');x=x[x.player1.ne(x.player2)]
items=[('player_appearance',1-d.missing,d.p,d.p_cal),('player_20',(d.target>=20).astype(int),d.base20,d.cal20),('both_appear',(1-x.missing1)*(1-x.missing2),x.p1*x.p2,x.p_cal1*x.p_cal2),('both_20',((x.target1>=20)&(x.target2>=20)).astype(int),x.base201*x.base202,x.cal201*x.cal202)]
def ll(y,p):
 p=np.clip(np.asarray(p),1e-8,1-1e-8); y=np.asarray(y,dtype=int);return -y*np.log(p)-(1-y)*np.log1p(-p)
checks={}
for name,y,b,c in items:
 q=next(v for v in r['outcomes'] if v['name']==name);y=np.asarray(y,dtype=int);b=np.asarray(b);c=np.asarray(c)
 checks[name]=all([len(y)==q['base']['n'],np.isclose(ll(y,b).mean(),q['base']['ll'],atol=1e-12),np.isclose(ll(y,c).mean(),q['challenger']['ll'],atol=1e-12),np.isclose(np.mean((y-b)**2),q['base']['brier'],atol=1e-12),np.isclose(np.mean((y-c)**2),q['challenger']['brier'],atol=1e-12),np.isclose(np.mean(ll(y,b)-ll(y,c)),q['ll_gain'],atol=1e-12)])
pv=np.array([q['p'] for q in r['outcomes']]);m=len(pv);h=sum(1/i for i in range(1,m+1));order=np.argsort(pv);bh=np.ones(m);by=np.ones(m);prev=prevby=1.
for rank in range(m,0,-1):
 i=order[rank-1];prev=min(prev,pv[i]*m/rank);prevby=min(prevby,pv[i]*m*h/rank);bh[i]=prev;by[i]=prevby
checks['multiplicity']=all(np.isclose(bh[i],q['bh_q']) and np.isclose(by[i],q['by_q']) for i,q in enumerate(r['outcomes']))
checks['simulation']=len(r['simulation_checks'])==120 and all(c['pass']==(abs(c['observed']-c['expected'])<=c['tolerance']) for c in r['simulation_checks'])
checks['date_boundaries']=d.date.between('2024-10-01','2026-06-30').all()
checks={key:bool(value) for key,value in checks.items()}
result={'checks':checks,'passed':all(checks.values()),'scope':'Recalculates saved paired scores and BH/BY, checks arithmetic flags and date range. Does not independently rebuild source histories, refit models, recompute bootstrap intervals, or validate true status or execution.'}
(P/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2));assert result['passed']
