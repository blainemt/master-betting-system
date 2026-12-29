# scout id 332: first test of SCH-P12 (Kalshi combo markup higher in high-retail-demand windows: weekends, NFL Sunday, evenings). Markup = fill_yes_price / product(leg side_ask) on our real filled combos, by fill weekday and PT hour; OLS with #289 controls (log product, NO share, legs). read-only, exploratory.
import json, math, numpy as np
from datetime import datetime, timezone, timedelta
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def ts(v):
    if v is None: return None
    try:
        if isinstance(v,(int,float)): return float(v)/(1000 if v>1e11 else 1)
        s=str(v).replace('Z','+00:00')
        d=datetime.fromisoformat(s)
        if d.tzinfo is None: d=d.replace(tzinfo=timezone(timedelta(hours=-8)))
        return d.timestamp()
    except Exception: return None
fill={};G={}
for l in open('data/real_kalshi_combos.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('row_type')=='leg_grades':
        if x.get('graded_complete') and x.get('ticket_type')=='combo': G[x['ticker']]=x
    else:
        tk=x.get('ticker'); fp=x.get('fill_yes_price')
        if tk and isinstance(fp,(int,float)) and 0<fp<1:
            ft=next((ts(x.get(k)) for k in ('ts_pt','fill_ts_utc','fill_time_utc','executed_ts','accept_ts_utc') if ts(x.get(k))),None)
            tip=ts(x.get('earliest_tip_pt'))
            fill[tk]=(fp,ft,tip)

R=[]
for tk,x in G.items():
    L=x['legs']
    if tk not in fill or not L or any(not isinstance(g.get('side_ask'),(int,float)) for g in L): continue
    fp,ft,_=fill[tk]
    if ft is None: continue
    A=math.prod(g['side_ask'] for g in L)
    d=datetime.fromtimestamp(ft,timezone(timedelta(hours=-8)))
    sp=[str(g.get('market_ticker','')) for g in L]
    nfl=np.mean(['NFL' in t for t in sp])
    R.append(dict(y=math.log(fp/A),n=len(L),lp=math.log(A),no=float(np.mean([g.get('side')=='no' for g in L])),wd=d.weekday(),hr=d.hour,date=d.date().isoformat(),nfl=nfl))
P('tickets with fill time:',len(R),'dates',min(r['date'] for r in R),'to',max(r['date'] for r in R))
y=np.array([r['y'] for r in R])
def grp(lbl,m):
    m=np.array(m)
    if m.sum()>=3: P(f'  {lbl:28s} n={m.sum():3d} geo-mean markup {math.exp(y[m].mean()):.2f} median legs {np.median([R[i]["n"] for i in np.where(m)[0]]):.0f} median NO {np.median([R[i]["no"] for i in np.where(m)[0]]):.2f}')
    else: P(f'  {lbl:28s} n={m.sum()} too few')
P('== by fill weekday (PT)')
for w,nm in enumerate(['Mon','Tue','Wed','Thu','Fri','Sat','Sun']): grp(nm,[r['wd']==w for r in R])
grp('weekend (Sat/Sun)',[r['wd']>=5 for r in R]); grp('weekday',[r['wd']<5 for r in R])
P('== by fill hour (PT)')
for lo,hi in [(0,12),(12,16),(16,24)]: grp(f'{lo}-{hi}h',[lo<=r['hr']<hi for r in R])
grp('has NFL leg(s)',[r['nfl']>0 for r in R]); grp('Sunday with NFL legs',[r['wd']==6 and r['nfl']>0 for r in R])
X=np.array([[1,float(r['wd']>=5),float(r['hr']>=16),r['n'],r['lp'],r['no']] for r in R])
b,*_=np.linalg.lstsq(X,y,rcond=None); e=y-X@b; s2=e@e/(len(y)-X.shape[1]); se=np.sqrt(np.diag(s2*np.linalg.inv(X.T@X)))
for nm,bb,ss in zip(['const','weekend','evening(>=4pm PT)','n_legs','log_product','no_share'],b,se): P(f'  {nm:20s} coef {bb:+.4f} se {ss:.4f} t {bb/ss:+.2f}')
P('  R2 %.3f'%(1-e@e/((y-y.mean())@(y-y.mean()))))
dates=sorted(set(r['date'] for r in R)); big=[dt for dt in dates if sum(r['date']==dt for r in R)>=5]
X2=np.array([[1,float(r['hr']>=16),r['n'],r['lp'],r['no']]+[float(r['date']==dt) for dt in big[1:]] for r in R])
b2,*_=np.linalg.lstsq(X2,y,rcond=None); e2=y-X2@b2; s22=e2@e2/(len(y)-X2.shape[1]); se2=np.sqrt(np.diag(s22*np.linalg.pinv(X2.T@X2)))
P(f'  with fill-date fixed effects ({len(big)} dates): evening coef {b2[1]:+.4f} se {se2[1]:.4f} t {b2[1]/se2[1]:+.2f}; no_share {b2[4]:+.3f} (t {b2[4]/se2[4]:+.2f})')
for dt in big:
    m=[r['date']==dt for r in R]; ev=[i for i,r in enumerate(R) if r['date']==dt and r['hr']>=16]; dy=[i for i,r in enumerate(R) if r['date']==dt and r['hr']<16]
    if ev and dy: P(f'  {dt}: evening n={len(ev)} geo {math.exp(y[ev].mean()):.2f} vs earlier n={len(dy)} geo {math.exp(y[dy].mean()):.2f}')
P('== by fill date')
for dt in sorted(set(r['date'] for r in R)): grp(dt,[r['date']==dt for r in R])
open('research/web_scout/scout332_combo_markup_by_time.out.txt','w').write('\n'.join(out)+'\n')
