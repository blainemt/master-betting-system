"""scout-2026-12-11-344: quirky guard rail. NBA player props on or near the player's birthday. Read-only, exploratory.
player_features.pkl (dob, date) merged to projection_cache NBA scored props (modal rows)."""
import pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
f=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','dob','date','min','pts','dnp']]
f=f[f.dob.notna()].copy(); f['gid']=f.gid.astype(str); f['pid']=f.pid.astype(str)
dob=pd.to_datetime(f.dob,errors='coerce'); dt=pd.to_datetime(f.date)
def dd(y):
    try: return pd.Timestamp(year=y.year, month=y.month2, day=y.day2)
    except Exception: return pd.NaT
bd=pd.to_datetime(dict(year=dt.dt.year, month=dob.dt.month, day=dob.dt.day.where(~((dob.dt.month==2)&(dob.dt.day==29)),28)),errors='coerce')
diff=(dt-bd).dt.days
diff=np.where(diff>182,diff-365,np.where(diff<-182,diff+365,diff))
f['bdd']=diff
f['grp']=np.select([f.bdd==0,(f.bdd>=-3)&(f.bdd<0),(f.bdd>0)&(f.bdd<=3)],['birthday','3d_before','3d_after'],'other')
P('A. box score (dnp==0): mean min/pts by group')
g=f[f.dnp==0]
for k in ['birthday','3d_before','3d_after','other']:
    q=g[g.grp==k]; P(f"  {k:10s} n {len(q):6d} min {q['min'].mean():.2f} pts {q.pts.mean():.2f}")
P('B. props (modal rows), over y - no-vig p, event-clustered se; plus mu-actual')
for m in ['points','rebounds','assists','threes','ALL']:
    ms=['points','rebounds','assists','threes'] if m=='ALL' else [m]
    xs=[]
    for mm in ms:
        x=pd.read_pickle(f'data/projection_cache/nba_{mm}_scored.pkl'); x=x[x.modal].copy(); x['mkt']=mm
        x['gid']=x.gid.astype(str); x['pid']=x.pid.astype(str); xs.append(x)
    x=pd.concat(xs).merge(f[['gid','pid','grp']],on=['gid','pid'],how='inner'); x['rm']=x.y-x.market_p
    for k in ['birthday','3d_before','3d_after','other']:
        q=x[x.grp==k]
        if len(q)<20: P(f"  {m:8s} {k}: n {len(q)}"); continue
        gg=q.groupby('event_id').rm.sum(); se=float(np.sqrt(len(gg)*gg.var(ddof=0))/len(q))
        P(f"  {m:8s} {k:10s} n {len(q):6d} y-mkt {q.rm.mean():+.4f} (se {se:.4f}) mu-act {(q.mu-q.actual).mean():+.2f}")
open('research/web_scout/scout344_nba_birthday_props.out.txt','w').write('\n'.join(out)+'\n')
