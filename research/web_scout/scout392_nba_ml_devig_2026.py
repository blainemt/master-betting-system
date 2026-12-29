
import json,glob,os,numpy as np
from scipy.optimize import brentq
rows=[]
for f in glob.glob('/workspace/master-betting/data/raw/nba_v2/summary/*.json'):
    try: d=json.load(open(f))
    except Exception: continue
    comp=d.get('header',{}).get('competitions',[{}])[0]
    if not comp.get('status',{}).get('type',{}).get('completed'): continue
    cs={c['homeAway']:c for c in comp.get('competitors',[])}
    if 'home' not in cs: continue
    hs,as_=float(cs['home'].get('score',0)),float(cs['away'].get('score',0))
    pc=(d.get('pickcenter') or [{}])[0]
    hm=pc.get('homeTeamOdds',{}).get('moneyLine'); am=pc.get('awayTeamOdds',{}).get('moneyLine')
    wp=d.get('winprobability') or []
    w0=wp[0].get('homeWinPercentage') if wp else None
    rows.append(dict(date=comp.get('date','')[:10],hs=hs,as_=as_,hm=hm,am=am,ou=pc.get('overUnder'),spread=pc.get('spread'),w0=w0))
print('games',len(rows),'with ML',sum(r['hm'] is not None for r in rows),'with wp',sum(r['w0'] is not None for r in rows))
print('dates',min(r['date'] for r in rows),max(r['date'] for r in rows))
ip=lambda x: -x/(-x+100) if x<0 else 100/(x+100)
out=[]
for r in rows:
    if r['hm'] is None or r['am'] is None: continue
    a,b=ip(r['hm']),ip(r['am']); mult=a/(a+b)
    k=brentq(lambda k:a**k+b**k-1,0.3,3); pw=a**k
    y=1.0 if r['hs']>r['as_'] else 0.0
    out.append((mult,pw,r['w0'],y,a+b-1))
M=np.array([(m,p,w if w is not None else np.nan,y,h) for m,p,w,y,h in out],float)
# favorite orientation
fav=np.where(M[:,1]>=0.5,1,0)
def orient(p): return np.where(fav==1,p,1-p)
pm,pp,pw_,yy=orient(M[:,0]),orient(M[:,1]),orient(M[:,2]),np.where(fav==1,M[:,3],1-M[:,3])
print('mean hold %.3f'%M[:,4].mean())
for lo,hi in [(0.5,0.65),(0.65,0.8),(0.8,1.0)]:
    m=(pp>=lo)&(pp<hi); print(f"fav power p [{lo},{hi}) n={m.sum()} win={yy[m].mean():.3f} power={pp[m].mean():.3f} mult={pm[m].mean():.3f} espn={np.nanmean(pw_[m])/100 if np.nanmax(pw_)>1 else np.nanmean(pw_[m]):.3f}")


ll=lambda p,y: -np.mean(y*np.log(p)+(1-y)*np.log(1-p))
print('logloss all games: power %.4f mult %.4f'%(ll(pp,yy),ll(pm,yy)))
m=pp>=0.8; print('fav>=.80 wins %d of %d'%(yy[m].sum(),m.sum()), 'binomial se vs power %.3f'%np.sqrt(pp[m].mean()*(1-pp[m].mean())/m.sum()))
m=pp>=0.75; print('fav>=.75 n=%d win=%.3f power=%.3f mult=%.3f'%(m.sum(),yy[m].mean(),pp[m].mean(),pm[m].mean()))

