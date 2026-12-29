"""Build history legs (quotes_nba) and 2026-27 Pinnacle anchors with outcomes. No gaps/log-loss computed here, counts only."""
import os, sys, numpy as np, pandas as pd
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from lib import *
from boxlib import box
from models.grade_evidence import matched_rows, explicit_dnp
q=pd.read_pickle(f'{R}/data/engine/quotes_nba.pkl'); q=q[q.modal]
HL=[];HM=[]
for mk in OFFS:
    d=q[q.market==mk].groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy()
    d['half']=(d.line%1==.5); rf=art_r(mk); d['r']=d.line.map(rf); d=d[d.r.notna()].copy()
    d['mu']=mu_of(d.line,d.p,d.r); d['market']=mk
    HM.append(d)
    t=expand(d,mk); t['y']=(t.actual>=t.thr).astype(int); HL.append(t)
HL=pd.concat(HL,ignore_index=True); HM=pd.concat(HM,ignore_index=True)
HL.to_pickle(f'{D}/hist_legs.pkl'); HM.to_pickle(f'{D}/hist_main.pkl')
U=HL[HL.p_tc>=.75]
print('hist legs',len(HL),'U',len(U)); print(U.groupby(['season','market']).size().unstack())
print('tailcal-affected legs in U:',int((U.p_tc!=U.p_nb).sum()),'of',len(U)); print('non-half main rows', int((~HM.half).sum()),'of',len(HM))
# 2026-27 anchors
ev=pd.read_pickle(f'{R}/research/model_continuous/nba_dud_mixture_2026-12-04/anchors_F_snapshot.pkl')[['event_id','start']].drop_duplicates('event_id')
H=pd.read_pickle(f'{R}/research/model_continuous/nba_dud_mixture_2026-12-04/hold_pts.pkl')
A=[H[['event_id','player','line','p_over_nv','lead_h','fetched_at','start','astat','pts']].rename(columns={'pts':'y_val','p_over_nv':'p'}).assign(market='player_points')]
RB=pd.read_pickle(f'{R}/research/model_continuous/scout_haircut_holdout_2026-12-04/anchors_reb.pkl')
A.append(RB[['event_id','player','line','p','lead_h','fetched_at','start','astat','y_val']].assign(market='player_rebounds'))
# assists: Pinnacle two-sided, latest slot lead>=0
P=pd.read_pickle(f'{D}/pin_ast_raw.pkl').merge(ev,on='event_id'); P['start']=pd.to_datetime(P.start,utc=True)
P['ts']=pd.to_datetime(P.fetched_at,utc=True,format='ISO8601'); P['lead_h']=(P.start-P.ts).dt.total_seconds()/3600; P=P[P.lead_h>=0]
P['line']=P.line.astype(float); P['price']=P.price.astype(float)
pb=lambda a: 100/(a+100) if a>0 else -a/(100-a)
rows=[]
for (e,s,pl),g in P.groupby(['event_id','slot','player']):
    if g.line.nunique()!=1: continue
    o=g[g.selection=='over']; u=g[g.selection=='under']
    if len(o)!=1 or len(u)!=1: continue
    a,b=pb(o.price.iloc[0]),pb(u.price.iloc[0]); rows.append(dict(event_id=e,slot=s,player=pl,line=g.line.iloc[0],p=a/(a+b),lead_h=g.lead_h.iloc[0],fetched_at=g.fetched_at.iloc[0],start=g.start.iloc[0]))
X=pd.DataFrame(rows).sort_values('lead_h').groupby(['event_id','player'],as_index=False).head(1)
def ast_stats(b,pl):
    rows=matched_rows(b,'nba',pl)
    if not rows: return 'nomatch',np.nan
    if explicit_dnp(b,'nba',pl): return 'dnp',np.nan
    out=None
    for cat,row in rows:
        lab=cat.get('labels') or cat.get('keys') or []; st=row.get('stats') or []
        if row.get('didNotPlay') or not st or len(st)<len(lab): continue
        v=dict(zip(lab,st))
        try:
            m=str(v.get('MIN','')); mins=(float(m.split(':')[0])+(float(m.split(':')[1])/60 if ':' in m else 0)) if m not in('','--') else np.nan
            out=(mins,float(v['AST']))
        except Exception: continue
    if out is None: return 'nomatch',np.nan
    return ('ok' if out[0]>0 else 'min0'),out[1]
st=[]
for e,pl in zip(X.event_id,X.player):
    b=box(e); st.append(('nobox',np.nan) if b is None else ast_stats(b,pl))
X['astat']=[s[0] for s in st]; X['y_val']=[s[1] for s in st]; X['market']='player_assists'; A.append(X)
A=pd.concat(A,ignore_index=True); A['line']=A.line.astype(float)
A=A[(A.line%1==.5)&A.p.between(.02,.98)].copy(); A['gid']=A.event_id; A['r']=np.nan
for mk in OFFS:
    m=A.market==mk
    if m.any(): A.loc[m,'r']=A[m].line.map(art_r(mk))
A=A[A.r.notna()].copy(); A['mu']=np.nan
for mk in ['player_points','player_rebounds','player_assists']:
    m=A.market==mk; A.loc[m,'mu']=mu_of(A[m].line,A[m].p,A[m].r)
A.to_pickle(f'{D}/anch26.pkl')
print('anchors 2026-27',len(A)); print(A.groupby(['market','astat']).size().unstack(fill_value=0)); print('games',A.gid.nunique())
