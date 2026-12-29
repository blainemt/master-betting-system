"""Recent-form feature builder (prereg c84b07572). A: appearances (min>0) with gid,date,team,pid,min,pts,reb,ast,tpm,season."""
import numpy as np,pandas as pd
STATS=['pts','reb','ast','tpm'];HL=[2,4,8]
def build(A):
    A=A.copy();A['date']=pd.to_datetime(A.date,utc=True);A=A.sort_values(['season','pid','date','gid'])
    out=[]
    for (season,pid),g in A.groupby(['season','pid'],sort=False):
        mn=g['min'].to_numpy(float);V={s:g[s].to_numpy(float) for s in STATS};gids=g.gid.to_numpy();dates=g.date.to_numpy();teams=g.team.to_numpy()
        for i in range(10,len(g)):
            pm=mn[:i];row=dict(gid=gids[i],date=dates[i],team=teams[i],pid=pid,season=season,n_prior=i,min=mn[i])
            k=np.arange(i)[::-1]  # k=0 most recent
            Mbar=pm.mean()
            for s in STATS:
                ps=V[s][:i];S=ps.mean();r=ps.sum()/pm.sum() if pm.sum()>0 else 0.
                row['y_'+s]=V[s][i]-S;row['S_'+s]=S;row['sd_'+s]=ps[-10:].std(ddof=1)
                for h in HL:
                    w=0.5**(k/h);EM=(w*pm).sum()/w.sum();ER=(w*ps).sum()/(w*pm).sum() if (w*pm).sum()>0 else r
                    row[f'MF{h}_{s}']=(EM-Mbar)*r;row[f'RF{h}_{s}']=(ER-r)*EM
            out.append(row)
    return pd.DataFrame(out)
