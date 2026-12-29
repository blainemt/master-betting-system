"""S-DNP sensitivity data: 2025 quoted players with no box row (scratch candidates). odds_hist.db read-only. Outcome label = 0 (never used in fits)."""
import sys,sqlite3,json; sys.path.insert(0,'.'); sys.path.insert(0,'research/model_continuous/nfl_dud_mixture_2026-12-04')
import numpy as np,pandas as pd
from models.harness import norm_name
from nlib import *
c=sqlite3.connect('file:data/odds_hist.db?mode=ro',uri=True)
h=pd.read_sql("select * from prop_lines where sport='americanfootball_nfl' and commence_time>='2025-08-01'",c)
q=pd.read_pickle('data/engine/quotes_nfl.pkl'); q=q[q.season==2025]
def dec(a): return np.where(a>0,1+a/100,1+100/-a)
h=h[h.over_price.notna()&h.under_price.notna()&(h.snapshot_ts<=h.commence_time)&(h.market.isin(MKS))].copy()
po=1/dec(h.over_price.values); pu=1/dec(h.under_price.values); h['pnv']=po/(po+pu)
h=h.sort_values('snapshot_ts').groupby(['event_id','market','player','book']).tail(1)
def agg(z):
    vc=z.line.value_counts(); top=vc[vc==vc.max()].index
    best=None
    for ln in top:
        p=z[z.line==ln].pnv.mean()
        if best is None or abs(p-.5)<abs(best[1]-.5): best=(ln,p)
    return pd.Series(dict(line=best[0],p=best[1],nb=int((z.line==best[0]).sum())))
m=h.groupby(['event_id','market','player']).apply(agg).reset_index()
have=set(zip(q.event_id,q.market,q.player)); m=m[[k not in have for k in zip(m.event_id,m.market,m.player)]]
ev2gid=q.drop_duplicates('event_id').set_index('event_id').gid.to_dict(); m['gid']=m.event_id.map(ev2gid); m=m[m.gid.notna()]
W=weekly(); W=W[W.season==2025].copy(); W['nm']=W.player_display_name.fillna('').map(norm_name)
tm=W.groupby('nm').agg(teams=('team',lambda s:set(al(x) for x in s)),pos=('position','last'))
G=gmap(); rows=[]; stats=dict(candidates=len(m),no_game_team=0,bad_line=0)
for r in m.itertuples():
    nm=norm_name(r.player); t=tm.teams.get(nm) if nm in tm.index else None
    p=r.gid.split('_'); gt={al(p[2]),al(p[3])}
    if not t or not (t&gt): stats['no_game_team']+=1; continue
    if abs(r.line%1-.5)>1e-8 or r.line<=0 or not (0.02<r.p<0.98): stats['bad_line']+=1; continue
    team=list(t&gt)[0]
    rows.append(dict(gid=r.gid,pid='dnp:'+nm,market=r.market,line=r.line,p=r.p,position=tm.pos[nm],team=team,season=2025,actual=0.0,nb=r.nb))
D_=pd.DataFrame(rows)
D_['grp']=[pos_group([pp],mk)[0] for pp,mk in zip(D_.position,D_.market)]
D_['fav']=[fav_flag(g,t,G) for g,t in zip(D_.gid,D_.team)]
stats['kept']=len(D_); stats['by_market']=D_.market.value_counts().to_dict(); stats['games']=int(D_.gid.nunique())
# sanity: share of quoted keys that are dnp relative to played
tot=q.groupby('market').apply(lambda z: z[['event_id','player']].drop_duplicates().shape[0]).to_dict(); stats['played_keys']=tot
D_.to_pickle(D+'dnp2025.pkl'); json.dump(stats,open(D+'dnp2025_stats.json','w'),indent=1,default=str); print(stats)
