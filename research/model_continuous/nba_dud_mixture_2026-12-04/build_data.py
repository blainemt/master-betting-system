"""Data build (features + actuals for the frozen design in PREREG.md). Read-only on repo data.
Outputs train_{pts,reb,tpm}.pkl (2023-25 quote consensus + actual + minutes flag) and hold_pts.pkl (2026-27 Pinnacle latest pre-tip anchor + box actuals)."""
import json, os, sys, numpy as np, pandas as pd
R='/workspace/master-betting'; D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,R)
from models.grade_evidence import matched_rows, explicit_dnp
MK={'player_points':('pts','PTS'),'player_rebounds':('reb','REB'),'player_threes':('tpm','3PT')}
# ---- training: stored multi-book consensus on modal line (scout #196 construction), plus minutes from player_features.pkl
q=pd.read_pickle(f'{R}/data/engine/quotes_nba.pkl'); q=q[q.modal]
PF=pd.read_pickle(f'{R}/data/nba_factors/player_features.pkl')[['gid','pid','min','dnp']]
PF['gid']=PF.gid.astype(str); PF['pid']=PF.pid.astype(str)
for mk,(k,_) in MK.items():
    x=q[q.market==mk].groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean'),nbk=('book','nunique')).reset_index()
    x['gid']=x.gid.astype(str); x['pid']=x.pid.astype(str)
    x=x.merge(PF,on=['gid','pid'],how='left')
    x['mins']=np.where(x['min'].notna(),x['min'],np.nan); x['pf_match']=x['min'].notna()
    x.to_pickle(f'{D}/train_{k}.pkl'); print(mk,len(x),'pf_match',x.pf_match.mean().round(4),x.groupby('season').size().to_dict())
# ---- holdout actuals from ESPN boxes (grading/ + lead_time box_cache/), same extraction as lead_time_calib
F=pd.read_pickle(f'{D}/anchors_F_snapshot.pkl'); F=F[F.lead_h>=0].copy()
F=F.sort_values('lead_h').groupby(['event_id','player'],as_index=False).head(1).copy()   # latest pre-tip slot per player
def box(e):
    for f in (f'{R}/data/raw/grading/espn_nba_{e}.json',f'{D}/../lead_time_calib_2026-12-04/box_cache/espn_nba_{e}.json'):
        if os.path.exists(f):
            b=json.load(open(f)); c=b.get('header',{}).get('competitions',[{}])[0].get('status',{}).get('type',{}).get('completed')
            return b if c else None
    return None
def stats(b,pl):
    rows=matched_rows(b,'nba',pl)
    if not rows: return 'nomatch',{}
    if explicit_dnp(b,'nba',pl): return 'dnp',{}
    out={}; seen=set()
    for cat,row in rows:
        lab=cat.get('labels') or cat.get('keys') or []; st=row.get('stats') or []
        if row.get('didNotPlay') or not st or len(st)<len(lab): continue
        v=dict(zip(lab,st))
        try:
            m=str(v.get('MIN','')); mins=float(m.split(':')[0])+(float(m.split(':')[1])/60 if ':' in m else 0) if m not in('','--') else np.nan
            out=dict(mins=mins,pts=float(v['PTS']),reb=float(v['REB']),tpm=float(str(v['3PT']).split('-')[0]))
        except Exception: continue
    return ('ok' if out else 'nomatch'),out
cache={}; recs=[]
for e,pl in F[['event_id','player']].itertuples(index=False):
    if e not in cache: cache[e]=box(e)
    b=cache[e]
    if b is None: recs.append(('nobox',{})); continue
    recs.append(stats(b,pl))
F['astat']=[r[0] for r in recs]
for k in ['mins','pts','reb','tpm']: F[k]=[r[1].get(k,np.nan) for r in recs]
F.loc[(F.astat=='ok')&(F.mins.fillna(0)<=0),'astat']='min0'
F['gid']='F'+F.event_id
print('holdout anchors',len(F),'games',F.event_id.nunique(),F.astat.value_counts().to_dict(),F.slot.value_counts().to_dict())
F.to_pickle(f'{D}/hold_pts.pkl')
