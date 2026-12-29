"""LIVE-arm input (main<10 only): prior-only mu per holdout anchor, replicating models.nba.feats / floor_path_rescore. No outcomes of the scored game are used (history = games with strictly earlier UTC date).
History = player_features.pkl (to 2026-10-20) + holdout-event ESPN boxes. Output live_mu.pkl keyed by (event_id, player)."""
import json, numpy as np, pandas as pd, os, sys
from boxlib import *
PF=pd.read_pickle(f'{R}/data/nba_factors/player_features.pkl')[['pid','gid','date','min','pts','reb','ast','tpm','dnp']]
PF=PF[(PF.dnp==0)&(PF['min']>0)&PF.pts.notna()].copy(); PF['pid']=PF.pid.astype(str); PF['date']=PF.date.astype(str)
H=pd.read_pickle(f'{D}/hold_pts.pkl'); events=sorted(H.event_id.unique()); rows=[]; edate={}
for e in events:
    b=box(e)
    if b is None: continue
    date=b['header']['competitions'][0]['date'][:10]; edate[e]=date
    for team in b['boxscore']['players']:
        for cat in team['statistics']:
            lab=cat.get('labels') or []
            for a in cat['athletes']:
                st=a.get('stats') or []
                if a.get('didNotPlay') or len(st)<len(lab) or not st: continue
                v=dict(zip(lab,st))
                try: m=float(str(v['MIN']).split(':')[0]); rows.append(dict(pid=str(a['athlete']['id']),gid=e,date=date,min=m,pts=float(v['PTS']),reb=float(v['REB']),ast=float(v['AST']),tpm=float(str(v['3PT']).split('-')[0]),dnp=0))
                except Exception: pass
NEW=pd.DataFrame(rows); NEW=NEW[NEW['min']>0]
print('history: PF',len(PF),'new-season box rows',len(NEW),'games',NEW.gid.nunique(),'date range',NEW.date.min(),NEW.date.max())
ALL=pd.concat([PF,NEW],ignore_index=True).sort_values(['date','gid']).reset_index(drop=True)
KS=('pts','reb','ast','tpm'); ud=np.array(sorted(ALL.date.unique()))
cum={k:np.concatenate([[0.],np.cumsum(ALL.groupby('date')[k].sum().reindex(ud).values)]) for k in KS+('min',)}
LG={}
def lg(Dt):
    if Dt not in LG:
        i=np.searchsorted(ud,Dt,'left'); tm=cum['min'][i]; LG[Dt]={k:(cum[k][i]/tm if tm else dict(pts=.46,reb=.18,ast=.11,tpm=.05)[k]) for k in KS}
    return LG[Dt]
by={}
for pid,g in ALL.groupby('pid'):
    by[pid]=dict(D=g.date.values.astype(str),**{k:np.concatenate([[0.],np.cumsum(g[k].values.astype(float))]) for k in KS+('min',)})
def feats(pid,Dt):
    h=by.get(pid)
    if h is None: return None
    c=int(np.searchsorted(h['D'],Dt,'left'))
    if c<3: return None
    a10=max(0,c-10); a25=max(0,c-25); l=lg(Dt); emin=(h['min'][c]-h['min'][a10])/(c-a10); m25=h['min'][c]-h['min'][a25]
    rate=((h['pts'][c]-h['pts'][a25])+150.0*l['pts'])/(m25+150.0); return dict(mu=emin*rate,n=c)
out=[]
for e,pl in H[['event_id','player']].itertuples(index=False):
    b=box(e); pid=None
    if b is not None:
        rr=matched_rows(b,'nba',pl)
        if rr: pid=str(rr[0][1]['athlete']['id'])
    f=feats(pid,edate[e]) if pid and e in edate else None
    out.append(dict(event_id=e,player=player if False else pl,pid=pid,mu_live=f['mu'] if f else np.nan,n_prior=f['n'] if f else 0))
o=pd.DataFrame(out); o.to_pickle(f'{D}/live_mu.pkl'); print(len(o),'mu available',o.mu_live.notna().mean().round(3),'pid found',o.pid.notna().mean().round(3))
