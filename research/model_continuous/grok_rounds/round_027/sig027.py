#!/usr/bin/env python3
"""Round 027 signals: player-level pregame 'off game' flags for the round-026 NHL HY leg pool. Read-only inputs. Paper only."""
import importlib.util, sqlite3, numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; MB=Path('/workspace/master-betting')
spec=importlib.util.spec_from_file_location('r26',G/'round_026'/'run_r026.py'); r26=importlib.util.module_from_spec(spec); spec.loader.exec_module(r26)
nm=r26.nm; PF=r26.PF.copy(); f=r26.f.copy(); GI=r26.GI.copy(); EG=r26.EG
# ---------- per-capture player state
f['src']=np.where(f.get('sourceName',pd.Series(['']*len(f))).astype(str).str.startswith('Last Game'),'LAST','PROJ') if 'sourceName' in f else 'UNK'
c2=sqlite3.connect(f'file:{MB}/data/lineups.db?mode=ro',uri=True)
src=pd.read_sql("select distinct captured_at,teamAbbreviation team,sourceName,name,positionIdentifier pos,groupIdentifier grp from dfo_lines",c2)
src['cap']=pd.to_datetime(src.captured_at,utc=True); src['pn']=src.name.map(nm)
capsrc=src.groupby(['team','cap']).sourceName.first().reset_index(); capsrc['proj']=~capsrc.sourceName.astype(str).str.startswith('Last Game')
def state(gs):
    gs=set(gs); fl=[int(g[1]) for g in gs if g in ('f1','f2','f3','f4')]; dl=[int(g[1]) for g in gs if g in ('d1','d2','d3','d4')]
    pp=1 if 'pp1' in gs else (2 if 'pp2' in gs else 3)
    ln=min(fl) if fl else (min(dl) if dl else None); kind='F' if fl else ('D' if dl else None)
    return kind,ln,pp
ps=src[src.grp!='ir'].groupby(['team','cap','pn']).grp.apply(lambda s:tuple(sorted(set(s)))).reset_index()
st=ps.grp.map(state); ps['kind']=[s[0] for s in st]; ps['ln']=[s[1] for s in st]; ps['pp']=[s[2] for s in st]
caps=ps[['team','cap']].drop_duplicates().sort_values(['team','cap']); caps['prevcap']=caps.groupby('team').cap.shift(1)
ps=ps.merge(caps,on=['team','cap'])
prev=ps[['team','cap','pn','kind','ln','pp']].rename(columns={'cap':'prevcap','kind':'kind0','ln':'ln0','pp':'pp0'})
ps=ps.merge(prev,on=['team','prevcap','pn'],how='left')
def move(r):
    if pd.isna(r.prevcap): return 'NOPREV'
    if r.kind is None: return 'NOGROUP'
    if pd.isna(r.ln0) or r.kind0 is None: return 'NEW'
    if r.kind!=r.kind0: return 'MIXED'
    dl=np.sign(r.ln-r.ln0); dp=np.sign(r.pp-r.pp0)
    if dl==0 and dp==0: return 'UNCH'
    if dl>=0 and dp>=0: return 'DEMOTED'
    if dl<=0 and dp<=0: return 'PROMOTED'
    return 'MIXED'
ps['mv']=ps.apply(move,axis=1)
# match each leg to the player's latest pregame capture (same rule as round 026: < tip, within 3 days)
lk=PF[['pn','tipT']].drop_duplicates().sort_values('tipT')
pss=ps[['pn','cap','team','mv','ln','pp','ln0','pp0','kind']].rename(columns={'cap':'capT2'}).sort_values('capT2')
m=pd.merge_asof(lk,pss,left_on='tipT',right_on='capT2',by='pn',direction='backward',tolerance=pd.Timedelta('3D'))
PF=PF.merge(m,on=['pn','tipT'],how='left'); PF['mv']=PF.mv.fillna('UNK')
PF=PF.merge(capsrc[['team','cap','proj']].rename(columns={'cap':'capT2'}),on=['team','capT2'],how='left')
# ---------- schedule: team, opponent, back-to-back (game_events dates)
c=sqlite3.connect(f'file:{MB}/data/game_lines.db?mode=ro',uri=True)
ge=pd.read_sql("select event_key,game_date,home,away,source_event_id gid from game_events where sport='NHL'",c)
ge['gd']=pd.to_datetime(ge.game_date)
tg=pd.concat([ge[['home','gd']].rename(columns={'home':'tm'}),ge[['away','gd']].rename(columns={'away':'tm'})]); TG=set(zip(tg.tm,tg.gd))
first=ge.gd.min()
gmap=ge.set_index('gid')[['gd','home','away']]
PF=PF.merge(gmap,left_on='gid',right_index=True,how='left')
PF['opp']=np.where(PF.team==PF.home,PF.away,np.where(PF.team==PF.away,PF.home,None))
def b2b(tm,gd):
    if not isinstance(tm,str) or pd.isna(gd) or gd<=first: return 'UNK'
    return 'B2B' if (tm,gd-pd.Timedelta('1D')) in TG else 'REST'
PF['b2b']=[b2b(a,b) for a,b in zip(PF.team,PF.gd)]
PF['oppb2b']=[b2b(a,b) if isinstance(a,str) else 'UNK' for a,b in zip(PF.opp,PF.gd)]
# ---------- opposing goalie: opp's latest pregame capture g1 vs opp's usual g1 (mode over that team's PRIOR captures, >=3)
g1=src[(src.grp=='g')&(src.pos=='g1')][['team','cap','pn']].sort_values('cap')
rows=[]
for tm,gg in g1.groupby('team'):
    seen=[]
    for r in gg.itertuples():
        usual=pd.Series(seen).mode().iloc[0] if len(seen)>=3 else None
        rows.append((tm,r.cap,r.pn,usual)); seen.append(r.pn)
G1=pd.DataFrame(rows,columns=['opp','gcap','g1','usual']).sort_values('gcap')
og=PF[['opp','tipT']].dropna().drop_duplicates().sort_values('tipT')
og=pd.merge_asof(og,G1,left_on='tipT',right_on='gcap',by='opp',direction='backward',tolerance=pd.Timedelta('3D'))
og['oppg']=np.where(og.usual.isna()|og.g1.isna(),'UNK',np.where(og.g1==og.usual,'USUAL','BACKUP'))
og=og.merge(capsrc.rename(columns={'team':'opp','cap':'gcap','proj':'gproj'})[['opp','gcap','gproj']],on=['opp','gcap'],how='left')
PF=PF.merge(og[['opp','tipT','oppg','g1','usual','gproj']],on=['opp','tipT'],how='left'); PF['oppg']=PF.oppg.fillna('UNK')
# ---------- form: Kalshi PTS 1+ settled history (prior dates only)
d=pd.read_csv(G/'round_017'/'rows_exposed.csv',usecols=['ticker','series','k','date','title','y'])
d=d[(d.series=='KXNHLPTS')&(pd.to_numeric(d.k,errors='coerce')==1)].drop_duplicates('ticker')
d['pn']=d.title.str.split(':').str[0].map(nm); d['pt1']=1-d.y.astype(int)
d=d.drop_duplicates(['pn','date']).sort_values(['pn','date'])
d['n_prior']=d.groupby('pn').cumcount()
d['season']=d.groupby('pn').pt1.transform(lambda s:s.shift(1).expanding().mean())
d['recent']=d.groupby('pn').pt1.transform(lambda s:s.shift(1).rolling(5,min_periods=5).mean())
# history for a leg's date = stats over PTS1 games strictly before that date: take player's rows before leg date
hist=d[['pn','date','pt1']]
def form_for(pn,date):
    h=hist[(hist.pn==pn)&(hist.date<date)].pt1.values
    if len(h)<8: return (np.nan,np.nan,len(h))
    return (h.mean(),h[-5:].mean(),len(h))
FK=PF[['pn','date']].drop_duplicates()
HG={k:v.sort_values('date') for k,v in hist.groupby('pn')}
out=[]
for pn,date in zip(FK.pn,FK.date):
    v=HG.get(pn)
    h=v[v.date<date].pt1.values if v is not None else np.array([])
    out.append((pn,date,len(h),h.mean() if len(h)>=8 else np.nan,h[-5:].mean() if len(h)>=8 else np.nan))
FK=pd.DataFrame(out,columns=['pn','date','nprior','season','recent5'])
FK['fdiff']=FK.recent5-FK.season
FK['form']=np.where(FK.season.isna(),'UNK',np.where(FK.fdiff<=-0.2,'COLD',np.where(FK.fdiff>=0.2,'HOT','NEUTRAL')))
PF=PF.merge(FK,on=['pn','date'],how='left'); PF['form']=PF.form.fillna('UNK')
PF['elig']=PF.gid.isin(EG)
