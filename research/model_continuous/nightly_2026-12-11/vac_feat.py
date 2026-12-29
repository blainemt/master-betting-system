"""Vacated-usage feature builder (prereg c675370b7). Input: appearances A[gid,date,team,pid,min,pts,reb,ast,tpm,fga,fta,tov,season]
(rows only for players with minutes>0) and schedule G[gid,date,team,season]. Output: rows per present player-game with V, baselines m_s, sd_s, n_prior."""
import numpy as np,pandas as pd
STATS=['pts','reb','ast','tpm']
def build(A,G):
    A=A.copy();A['usg']=A.fga+0.44*A.fta+A.tov;A['date']=pd.to_datetime(A.date)
    G=G.copy();G['date']=pd.to_datetime(G.date);G=G.drop_duplicates(['gid','team']).sort_values(['team','date','gid'])
    out=[]
    for (season,team),g in G.groupby(['season','team']):
        a=A[(A.team==team)&(A.season==season)];by=dict(tuple(a.groupby('gid')))
        hist={}  # pid -> list of (date, row) appearances
        games=list(g.itertuples())
        for k,gm in enumerate(games):
            prev=games[max(0,k-5):k]
            # rotation from previous 5 team games
            rot={}
            for pg in prev:
                pa=by.get(pg.gid)
                if pa is None:continue
                for r in pa.itertuples():rot.setdefault(r.pid,[]).append(r.min)
            rot={p:v for p,v in rot.items() if len(v)>=3 and np.mean(v)>=15}
            cur=by.get(gm.gid);present=set() if cur is None else set(cur.pid)
            def U(p):
                h=hist.get(p,[])[-10:];return np.mean([x.usg for x in h]) if h else 0.
            tot=sum(U(p) for p in rot);vac=sum(U(p) for p in rot if p not in present)
            V=vac/tot if tot>0 else 0.;nabs=sum(1 for p in rot if p not in present)
            if cur is not None:
                for r in cur.itertuples():
                    h=hist.get(r.pid,[])
                    if len(h)>=5:
                        h10=h[-10:];row=dict(gid=gm.gid,date=gm.date,team=team,season=season,pid=r.pid,V=V,n_abs=nabs,n_prior=len(h))
                        for s in STATS:
                            v=np.array([getattr(x,s) for x in h10],float);row['m_'+s]=v.mean();row['sd_'+s]=v.std(ddof=1);row['y_'+s]=getattr(r,s)
                        out.append(row)
                for r in cur.itertuples():hist.setdefault(r.pid,[]).append(r)
    return pd.DataFrame(out)
