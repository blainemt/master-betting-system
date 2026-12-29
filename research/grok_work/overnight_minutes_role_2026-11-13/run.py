"""Overnight 2026-11-13 (Grok Bot, no Codex). Paper/read-only.
Q1 diagnostic: minutes residual (actual - projected) on Nov 11/12 frozen panels; selected-leg hit vs minutes surprise.
Q2 OOS: role-player shrink. Fit logit-shrink k (model p toward market m) on Nov 11 for proj_min<24 vs >=24; test on Nov 12 (frozen, no refit).
Q3 ticket-rule legs (both p,m>=0.75, p-m<0.08): hit vs Kalshi ask by role/starter bucket, pooled Nov 11+12."""
import gzip,json,math,random,sys
ROOT='/workspace/master-betting';P=f'{ROOT}/research/grok_work/daily_panel'
exec(open(f'{ROOT}/research/grok_work/lateout_retro/analyze.py').read().split("Q=('")[0])
def box2(eid):
    o=box(eid);b=json.load(open(f'{ROOT}/data/raw/nba_v2/box/{eid}.json'))
    for t in b['players']:
        for st in t['statistics']:
            k=st.get('keys',[])
            if 'minutes' not in k:continue
            for a in st['athletes']:
                n=a['athlete']['displayName']
                if n in o:
                    try:o[n]['minutes']=float(a['stats'][k.index('minutes')])
                    except Exception:pass
    return o
cl=lambda p:min(1-1e-4,max(1e-4,p));L=lambda p:math.log(p/(1-p));S=lambda x:1/(1+math.exp(-x))
def load(day,f):
    R=[json.loads(l) for l in gzip.open(f,'rt')];B={g:box2(g) for g in {r['g'] for r in R}};out=[]
    for r in R:
        s=B[r['g']].get(r['player'])
        if s is None or r.get('projected_minutes') is None:continue
        r['y']=int(s[r['market'].replace('PROP:','')]>=math.ceil(r['line']));r['p']=cl(r['p']);r['m']=cl(r['m'])
        r['act_min']=s.get('minutes');r['day']=day;out.append(r)
    return out
D={d:load(d,f'{P}/panel_{d}_frozen.jsonl.gz') for d in ('2026-11-11','2026-11-12')}
def LL(p,y):return -(y*math.log(p)+(1-y)*math.log(1-p))
def boot(X,f,seed=13):
    G={};[G.setdefault(r['g'],[]).append(f(r)) for r in X];gs=list(G);random.seed(seed);bs=[]
    for _ in range(2000):
        s=[random.choice(gs) for _ in gs];v=[z for g in s for z in G[g]];bs.append(sum(v)/len(v))
    bs.sort();return round(sum(sum(G[g]) for g in gs)/len(X),4),[round(bs[50],4),round(bs[1949],4)]
out={}
# Q1
for d,R in D.items():
    pm={};[pm.setdefault((r['g'],r['player']),(r['projected_minutes'],r['act_min'])) for r in R if r['act_min'] is not None]
    res=[a-p for p,a in pm.values()];n=len(res)
    out.setdefault('Q1',{})[d]=dict(players=n,mean_resid=round(sum(res)/n,2),rmse=round(math.sqrt(sum(x*x for x in res)/n),2),
        within4=round(sum(abs(x)<=4 for x in res)/n,3))
legs=[]
for d,R in D.items():
    for r in R:
        for ps,ms,ys,a,side in ((r['p'],r['m'],r['y'],r['over_ask'],'over'),(1-r['p'],1-r['m'],1-r['y'],r['under_ask'],'under')):
            legs.append(dict(g=r['g'],day=d,p=ps,m=ms,y=ys,a=a,side=side,pmin=r['projected_minutes'],
                             mres=(r['act_min']-r['projected_minutes']) if r['act_min'] is not None else 0))
sel=[x for x in legs if x['p']>=0.75 and x['m']>=0.75 and x['p']-x['m']<0.08 and x['a'] is not None]
def summ(X):
    n=len(X);return dict(n=n,hit=round(sum(x['y'] for x in X)/n,3),model=round(sum(x['p'] for x in X)/n,3),
        mkt=round(sum(x['m'] for x in X)/n,3),ask=round(sum(x['a'] for x in X)/n,3)) if n else dict(n=0)
out['Q1']['selected_by_minutes_surprise']={k:summ([x for x in sel if f(x['mres'])]) for k,f in
    (('played_<=-6',lambda v:v<=-6),('-6..+6',lambda v:-6<v<6),('played_>=+6',lambda v:v>=6))}
# Q3
out['Q3']={'all_selected':summ(sel),'role_pmin<24':summ([x for x in sel if x['pmin']<24]),'starter_pmin>=24':summ([x for x in sel if x['pmin']>=24]),
  'unders':summ([x for x in sel if x['side']=='under']),'overs':summ([x for x in sel if x['side']=='over'])}
for k,X in (('role',[x for x in sel if x['pmin']<24]),('starter',[x for x in sel if x['pmin']>=24])):
    if X:out['Q3'][k+'_hit_minus_ask_CI']=boot(X,lambda x:x['y']-x['a'])
# Q2: fit on Nov 11 only
def blend(r,k):return S(k*L(r['p'])+(1-k)*L(r['m']))
grid=[i/20 for i in range(21)];fit={}
tr=D['2026-11-11'];te=D['2026-11-12']
for b,f in (('role',lambda r:r['projected_minutes']<24),('starter',lambda r:r['projected_minutes']>=24)):
    X=[r for r in tr if f(r)];fit[b]=min(grid,key=lambda k:sum(LL(blend(r,k),r['y']) for r in X))
kf=lambda r:fit['role'] if r['projected_minutes']<24 else fit['starter']
X=te;out['Q2']=dict(fit_on='2026-11-11',k=fit,test='2026-11-12',n=len(X),
  LL_model=round(sum(LL(r['p'],r['y']) for r in X)/len(X),4),LL_market=round(sum(LL(r['m'],r['y']) for r in X)/len(X),4),
  LL_rolek=round(sum(LL(blend(r,kf(r)),r['y']) for r in X)/len(X),4),
  rolek_minus_market=boot(X,lambda r:LL(blend(r,kf(r)),r['y'])-LL(r['m'],r['y'])),
  rolek_minus_model=boot(X,lambda r:LL(blend(r,kf(r)),r['y'])-LL(r['p'],r['y'])))
out['Q2']['promote']=bool(out['Q2']['rolek_minus_market'][1][1]<0)
json.dump(out,open('result.json','w'),indent=1);print(json.dumps(out,indent=1))
