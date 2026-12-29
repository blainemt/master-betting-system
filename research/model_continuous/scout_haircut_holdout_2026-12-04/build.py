"""Build anchors (features) + join box outcomes. Prints only status counts, no gaps. Outputs anchors_reb.pkl, anchors_nhl.pkl."""
import sys, os, json, numpy as np, pandas as pd
D=os.path.dirname(os.path.abspath(__file__)); R='/workspace/master-betting'
sys.path.insert(0,f'{R}/research/model_continuous/nba_dud_mixture_2026-12-04'); sys.path.insert(0,R)
from boxlib import box as nba_box, stats as nba_stats
from models.grade_evidence import matched_rows, explicit_dnp
from models.harness import norm_name
P=pd.read_pickle(f'{D}/lines_raw.pkl'); P=P[P.source=='Pinnacle'].copy(); ev=pd.read_pickle(f'{D}/events.pkl')[['event_id','league','start','home','away']]
P=P.merge(ev[['event_id','start']],on='event_id'); P['ts']=pd.to_datetime(P.fetched_at,utc=True,format='ISO8601'); P['lead_h']=(P.start-P.ts).dt.total_seconds()/3600; P=P[P.lead_h>=0]
pb=lambda a: 100/(a+100) if a>0 else -a/(100-a)
def anchors(Pl):
    rows=[]
    for (e,s,pl),g in Pl.groupby(['event_id','slot','player']):
        if g.line.nunique()!=1: continue
        o=g[g.selection=='over']; u=g[g.selection=='under']
        if len(o)!=1 or len(u)!=1: continue
        a,b=pb(o.price.iloc[0]),pb(u.price.iloc[0]); rows.append(dict(event_id=e,slot=s,player=pl,line=g.line.iloc[0],p=a/(a+b),lead_h=g.lead_h.iloc[0],fetched_at=g.fetched_at.iloc[0],start=g.start.iloc[0]))
    A=pd.DataFrame(rows).sort_values('lead_h').groupby(['event_id','player'],as_index=False).head(1)
    A=A[(A.line%1==.5)&A.p.between(.02,.98)].copy(); A['gid']=A.event_id; return A.reset_index(drop=True)
# NBA rebounds
A=anchors(P[P.league=='nba']); st=[]
for e,pl in zip(A.event_id,A.player):
    b=nba_box(e); st.append(('nobox',{}) if b is None else nba_stats(b,pl))
A['astat']=[s[0] for s in st]; A['y_val']=[s[1].get('reb',np.nan) for s in st]; A['mins']=[s[1].get('mins',np.nan) for s in st]
print('NBA reb anchors',len(A),'games',A.gid.nunique(),A.astat.value_counts().to_dict(),'slots',A.slot.value_counts().to_dict()); A.to_pickle(f'{D}/anchors_reb.pkl')
# NHL points
_c={}
def nhl_box(e):
    if e in _c: return _c[e]
    f=f'{R}/data/raw/grading/espn_nhl_{e}.json'; _c[e]=None
    if os.path.exists(f):
        b=json.load(open(f)); c=b.get('header',{}).get('competitions',[{}])[0].get('status',{}).get('type',{}).get('completed'); _c[e]=b if c else None
    return _c[e]
def allnames(b): return [a['athlete'].get('displayName','') for t in b.get('boxscore',{}).get('players',[]) for c in t.get('statistics',[]) for a in c.get('athletes',[])]
def nhl_stats(b,pl):
    rows=matched_rows(b,'nhl',pl)
    if not rows:
        nm=norm_name(pl).split(); fz=[n for n in allnames(b) if norm_name(n).split() and nm and norm_name(n).split()[-1]==nm[-1] and norm_name(n)[0]==norm_name(pl)[0]]
        return ('fuzzy' if fz else ('absent' if len(allnames(b))>=30 else 'nomatch')),{}
    if explicit_dnp(b,'nhl',pl): return 'dnp',{}
    out={}
    for cat,row in rows:
        lab=cat.get('labels') or cat.get('keys') or []; s=row.get('stats') or []
        if not s or len(s)<len(lab) or 'G' not in lab or 'A' not in lab: continue
        v=dict(zip(lab,s))
        try:
            t=str(v.get('TOI','')); toi=float(t.split(':')[0])+(float(t.split(':')[1])/60 if ':' in t else 0)
            out=dict(toi=toi,pts=float(v['G'])+float(v['A']))
        except Exception: continue
    if not out: return 'nomatch',{}
    return ('ok' if out['toi']>0 else 'min0'),out
N=anchors(P[P.league=='nhl']); st=[]
for e,pl in zip(N.event_id,N.player):
    b=nhl_box(e); st.append(('nobox',{}) if b is None else nhl_stats(b,pl))
N['astat']=[s[0] for s in st]; N['y_val']=[s[1].get('pts',np.nan) for s in st]; N['toi']=[s[1].get('toi',np.nan) for s in st]
print('NHL pts anchors',len(N),'games',N.gid.nunique(),N.astat.value_counts().to_dict(),'lines',N.line.value_counts().to_dict(),'slots',N.slot.value_counts().to_dict()); N.to_pickle(f'{D}/anchors_nhl.pkl')
print('NHL anchors by status x line'); print(N.groupby(['line','astat']).size().unstack(fill_value=0))
