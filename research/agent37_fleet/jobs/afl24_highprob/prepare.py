import pandas as pd, numpy as np, json
from pathlib import Path
R=Path('/workspace/master-betting/research')
O=R/'agent37_fleet/jobs/afl24_highprob'
MAX='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
b=pd.read_parquet(R/'agent37_fleet/jobs/afl23_bundle/base/board19.parquet',filters=[('game_date','<=',MAX)])
m=pd.read_parquet(R/'freebuff_runs/matchup_rating_work/panel_legs.parquet',filters=[('et_date','<=',MAX)])
b=b[b.pregame & ~b.in_game & ~b.timing_unknown & (b.t<b.tipoff)].copy()
m=m[m.pregame & m.ask_valid & (m.minutes_to_tip>0)].copy()

def event(t):
 p=str(t).split('-')
 return p[1] if len(p)>1 else str(t)

# Opening consensus is available before the decision; closing consensus is retained only as a diagnostic.
mm=m.copy()
team=mm.leg_team.astype('string')
home=team.eq(mm.home_code.astype('string')).fillna(False) if 'home_code' in mm else team.eq(mm.home_team.astype('string')).fillna(False)

# Determine home/away codes from consensus games by matching names.
c=pd.read_parquet(R/'freebuff_runs/matchup_rating_work/consensus_games.parquet',filters=[('et_date','<=',MAX)])
codes={}
for r in c[['sport','home_team','home_code','away_team','away_code']].itertuples(index=False):
 codes[(r.sport,r.home_team)]=r.home_code
 codes[(r.sport,r.away_team)]=r.away_code

mm['hc']=[codes.get((s,h)) for s,h in zip(mm.sport,mm.home_team)]
mm['ac']=[codes.get((s,a)) for s,a in zip(mm.sport,mm.away_team)]

# Map game events to consensus metadata.
mm['event']=mm.sport.astype(str)+':'+mm.ticker.map(event)
meta=mm.drop_duplicates('event').set_index('event')

def norm(d,datecol,familycol):
 x=pd.DataFrame({
 'sport':d.sport.astype(str),'date':d[datecol].astype(str).str[:10],
 'ticker':d.ticker.astype(str),'side':d.side.astype(str),'family':d[familycol].astype(str),
 'ask':pd.to_numeric(d.ask,errors='coerce'),'bid':pd.to_numeric(d.bid,errors='coerce'),
 'hit':pd.to_numeric(d.hit,errors='coerce')})
 x['game']=x.sport+':'+x.ticker.map(event)
 return x

x=norm(b,'game_date','family')
x['leg_type']=b.leg_type.astype(str)
x['player']=b.player.fillna('').astype(str)
x['team']=b.player_team.fillna('').astype(str)
for col in ['steam','pre_spread','starter_rate10','is_b2b','min_mean10','minutes_cv_last_10','floor_gap','prior_10g_hit_rate','injury_listed']:
 x[col]=pd.to_numeric(b[col],errors='coerce')
x['lead_min']=(b.tipoff-b.t)/60

y=norm(mm,'et_date','market_type')
y['family']=y.family.map({'spread':'Spread','moneyline':'ML','total':'Total'}).fillna(y.family)
y['leg_type']=np.where(y.family.eq('Total'),'game_total','game_team')
y['player']=''
y['team']=mm.leg_team.fillna('').astype(str)
y['lead_min']=mm.minutes_to_tip

# Prefer board rows for duplicate contracts; attach matchup metadata separately.
a=pd.concat([x,y],ignore_index=True).drop_duplicates(['ticker','side'],keep='first')
# For game-team legs, use the effective team supported by the selected side.
mt=mm.drop_duplicates(['ticker','side']).set_index(['ticker','side'])
idx=pd.MultiIndex.from_frame(a[['ticker','side']])
eff=mt.leg_team.reindex(idx).to_numpy()
mask=a.family.isin(['Spread','ML']).to_numpy() & pd.notna(eff)
a.loc[mask,'team']=eff[mask]

# Infer team for remaining game markets from ticker suffix only for YES.
suffix=a.ticker.str.split('-').str[-1].str.extract(r'^([A-Z]+)')[0].fillna('')
infer=a.family.isin(['Spread','ML']) & a.side.eq('yes') & a.team.eq('')
a.loc[infer,'team']=suffix[infer]

for col,src in [('hc','hc'),('ac','ac'),('open_home','open_p_home'),('close_home','close_p_home')]:
 a[col]=a.game.map(meta[src])

# Join remaining games to consensus by date and team codes encoded in Kalshi event ticker.
c=c.copy()
lookup={}
for r in c.itertuples(index=False):
 if isinstance(r.home_code,str) and isinstance(r.away_code,str):
  lookup[(r.sport,str(r.et_date)[:10],r.away_code+r.home_code)]=(r.home_code,r.away_code,r.open_p_home,r.close_p_home)
games=a[['game','sport','date']].drop_duplicates('game')
extra={}
for r in games.itertuples(index=False):
 ev=r.game.split(':',1)[1]
 # Kalshi event: 26DEC03CLECHI or 26DEC031930CLECHI
 tail=ev[7:]
 import re
 tail=re.sub(r'^\d{4}','',tail)
 v=lookup.get((r.sport,r.date,tail))
 if v is not None: extra[r.game]=v
for j,col in enumerate(['hc','ac','open_home','close_home']):
 vals=a.game.map({k:v[j] for k,v in extra.items()})
 a[col]=a[col].where(a[col].notna(),vals)

a['team_open']=np.where(a.team.eq(a.hc),a.open_home,np.where(a.team.eq(a.ac),1-a.open_home,np.nan))
a['team_close']=np.where(a.team.eq(a.hc),a.close_home,np.where(a.team.eq(a.ac),1-a.close_home,np.nan))
a['dominant']=np.where(a.team_open.notna(),(a.team_open>=.5).astype(float),np.nan)
a['dominance']=np.maximum(a.open_home,1-a.open_home)
a=a[a.sport.isin(CORE)&a.hit.isin([0,1])&a.ask.between(.85,.95)].copy()
a=a[(a.bid>=0)&(a.bid<=a.ask)].copy()
a['fee']=0.07*a.ask*(1-a.ask)  # proportional Kalshi taker fee; order-level rounding
a['cost']=a.ask+a.fee
a['profit']=a.hit-a.cost
a=a.drop(columns=['hc','ac'])
assert a.date.max()<=MAX
a=a.sort_values(['date','game','ticker','side']).reset_index(drop=True)
a.to_parquet(O/'legs.parquet',index=False)
print(json.dumps({'rows':len(a),'min':a.date.min(),'max':a.date.max(),'sports':a.sport.value_counts().to_dict(),
'leg_types':a.leg_type.value_counts().to_dict(),'dominant_known':int(a.dominant.notna().sum()),
'dominant':int((a.dominant==1).sum()),'underdog':int((a.dominant==0).sum())},indent=2))
