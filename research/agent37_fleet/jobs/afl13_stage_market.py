#!/usr/bin/env python3
import os,json,re,collections,warnings
from pathlib import Path
import numpy as np,pandas as pd,pyarrow.parquet as pq
warnings.filterwarnings('ignore')
IN=Path(os.environ['AGENT37_INPUT_DIR']);B=IN/'market';OUT=Path(os.environ['AGENT37_OUTPUT_DIR']);OUT.mkdir(parents=True,exist_ok=True)
MAX='2026-12-26';CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
CUT=pd.Timestamp('2026-12-27',tz='America/Los_Angeles').timestamp()
def ts(s):return pd.to_datetime(s,utc=True,errors='coerce',format='mixed')
def ep(s):
 t=ts(pd.Series(s).reset_index(drop=True))
 return (t-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds().to_numpy(float)
def num(x):
 try:
  v=float(x);return v if np.isfinite(v) else np.nan
 except:return np.nan
def amer(o):
 o=num(o)
 if not np.isfinite(o):return np.nan
 if o<=-100:return -o/(-o+100)
 if o>=100:return 100/(o+100)
 return np.nan
AL={'LA':'LAR','JAC':'JAX','WSH':'WAS','LVR':'LV','OAK':'LV','SD':'LAC','STL':'LAR'}
def cn(c):return AL.get(str(c),str(c))
def save(d,n):
 d=d.copy()
 if 'game_date' in d:
  d['game_date']=d.game_date.astype(str).str[:10]
  d=d[d.game_date<=MAX].copy()
  assert (d.game_date>='2026-12-27').sum()==0
 if 'sport' in d:d=d[d.sport.isin(CORE)].copy()
 for c in d:
  if isinstance(d[c].dtype,pd.CategoricalDtype):d[c]=d[c].astype(str)
 d=d.reset_index(drop=True)
 d.to_parquet(OUT/n,index=False,compression='zstd')
 print(n,len(d),(OUT/n).stat().st_size,flush=True)

F=pd.DataFrame([json.loads(l) for l in open(B/'nfl_feat.jsonl')])
F=F[F.d.astype(str)<=MAX].sort_values(['d','g']).reset_index(drop=True)
assert F.g.is_unique
N=pd.read_csv(B/'nfl_games.csv',dtype={'game_id':str})
N=N[N.gameday.astype(str)<=MAX].drop_duplicates('game_id').set_index('game_id')

# Strictly prior-date team efficiency. Carry across seasons with shrinkage.
hist=collections.defaultdict(list)
rows=[]
for dt,day in F.groupby('d',sort=True):
 for r in day.to_dict('records'):
  h=cn(r['h']);a=cn(r['a'])
  def stat(t):
   z=hist[t][-16:]
   if not z:return dict(pf=np.nan,pa=np.nan,ats=np.nan,ou=np.nan,margin=np.nan)
   w=np.exp(-np.arange(len(z))[::-1]/8.)
   out={}
   for k in ['pf','pa','ats','ou','margin']:
    v=np.array([q[k] for q in z],float);ok=np.isfinite(v)
    out[k]=float(np.average(v[ok],weights=w[ok])) if ok.any() else np.nan
   return out
  H=stat(h);A=stat(a)
  roof=str(r.get('roof') or '').lower()
  indoor=float(roof in ['dome','closed'])
  temp=num(r.get('temp'));wind=num(r.get('wind'))
  sp=num(r.get('sp'));tl=num(r.get('tl'))
  hs=num(r.get('hs'));aws=num(r.get('as'))
  x=dict(sport='NFL',gid=str(r['g']),game_key='NFL:'+str(r['g']),game_date=str(dt),season=int(r['s']),
    home=h,away=a,hs=hs,away_score=aws,sp=sp,tl=tl,
    indoor=indoor,wind=0. if indoor else wind,wind_high=0. if indoor else (float(wind>=15) if np.isfinite(wind) else np.nan),
    cold=0. if indoor else (float(temp<=40) if np.isfinite(temp) else np.nan),
    temp=70. if indoor else temp,
    weather_missing=float(not indoor and (not np.isfinite(temp) or not np.isfinite(wind))),
    division=num(r.get('div')),turf=float(str(r.get('surf') or '').lower() not in ['grass','','none','nan']),
    rest_diff=float(np.clip(num(r.get('hr'))-num(r.get('ar')),-7,7)),
    short_rest=float(min(num(r.get('hr')),num(r.get('ar')))<=4),
    pace=num(r.get('pace')),abs_spread=abs(sp),total_level=tl,
    prior_total=(H['pf']+H['pa']+A['pf']+A['pa'])/2-tl,
    prior_margin=(H['margin']-A['margin']),
    prior_ats=H['ats']-A['ats'],prior_ou=(H['ou']+A['ou'])/2,
    home_field=float(str(r.get('loc'))!='Neutral'),
    qb_home_backup=num(r.get('hqb')),qb_away_backup=num(r.get('aqb')))
  if str(r['g']) in N.index:
   n=N.loc[str(r['g'])]
   x.update(home_spread_price=amer(n.home_spread_odds),away_spread_price=amer(n.away_spread_odds),
            over_price=amer(n.over_odds),under_price=amer(n.under_odds),
            nflverse_spread=num(n.spread_line),nflverse_total=num(n.total_line))
  rows.append(x)
 for r in day.to_dict('records'):
  hs=num(r.get('hs'));aws=num(r.get('as'));sp=num(r.get('sp'));tl=num(r.get('tl'))
  if not np.isfinite(hs+aws):continue
  h=cn(r['h']);a=cn(r['a']);m=hs-aws
  hist[h].append(dict(pf=hs,pa=aws,ats=m-sp,ou=hs+aws-tl,margin=m))
  hist[a].append(dict(pf=aws,pa=hs,ats=-(m-sp),ou=hs+aws-tl,margin=-m))
G=pd.DataFrame(rows)

# Older archive opening totals; no opening prices are assumed to be recorded.
S=pd.read_parquet(B/'sbr.parquet')
S['game_date']=pd.to_datetime(S.game_date.astype(str),format='%Y%m%d').dt.strftime('%Y-%m-%d')
S=S[(S.game_date<=MAX)&(S.sport.astype(str).str.upper()=='NFL')].copy()
print('sbr sample',S[['game_date','home_team','away_team','open_total_line','close_total_line']].head(3).to_dict('records'),flush=True)
TM=json.load(open(B/'team_mapping.json'))['afl4_team_map']
old={'Oakland Raiders':'LV','San Diego Chargers':'LAC','St. Louis Rams':'LAR','St Louis Rams':'LAR','Washington Football Team':'WAS','Washington Redskins':'WAS','Los Angeles Chargers':'LAC'}
def nflcode(x):
 x=str(x)
 if x in old:return old[x]
 return cn(TM['NFL'].get(x,x))
idx=collections.defaultdict(list)
for i,r in G.iterrows():idx[(r.game_date,r.home,r.away)].append(i)
G['sbr_open_total']=np.nan;G['sbr_close_total']=np.nan;G['sbr_over_price']=np.nan;G['sbr_under_price']=np.nan
for r in S.itertuples():
 k=(r.game_date,nflcode(r.home_team),nflcode(r.away_team))
 if len(idx.get(k,[]))==1:
  i=idx[k][0]
  G.loc[i,'sbr_open_total']=num(r.open_total_line)
  G.loc[i,'sbr_close_total']=num(r.close_total_line)
  if r.price_source=='sbr_source_two_way_close_total':
   G.loc[i,'sbr_over_price']=amer(r.over_price_close);G.loc[i,'sbr_under_price']=amer(r.under_price_close)
save(G,'nfl_games.parquet')

# Actual two-sided Odds API NFL prices, preserving each bookmaker pair.
O=pd.read_parquet(B/'sharp_event_odds.parquet',filters=[('market','in',['totals','spreads'])])
O['sport']=O.sport.astype(str).str.upper()
O=O[O.sport=='NFL'].copy()
O['commence']=ts(O.commence_time);O['snap']=ts(O.snapshot_ts)
O['game_date']=O.commence.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
O=O[O.game_date.notna()&(O.game_date<=MAX)&(O.snap<O.commence)].copy()
O=O[~O.bookmaker.astype(str).str.lower().isin(['kalshi','polymarket','betfair_ex_eu','betfair_ex_uk','betfair_ex_au','matchbook','smarkets'])].copy()
O['imp']=O.price.map(amer)
O['family']=O.market.map({'totals':'Total','spreads':'Spread'})
O['first']=np.where(O.family=='Total',O.outcome=='Over',O.outcome==O.home_team)
second=np.where(O.family=='Total',O.outcome=='Under',O.outcome==O.away_team)
O=O[(O['first']|second)&O.imp.notna()].copy()
pt=pd.to_numeric(O.point,errors='coerce')
O['line']=np.where(O.family=='Total',pt,np.where(O['first'],pt,-pt))
O=O[np.isfinite(O.line)].copy()
O['phase']=np.where(O.kind.astype(str).eq('open'),'open','close')
sk=['event_id','family','phase']
ch=O.groupby(sk).snap.agg(['min','max']).reset_index()
ch['chosen']=np.where(ch.phase=='open',ch['min'],ch['max'])
O=O.merge(ch[sk+['chosen']],on=sk)
O=O[O.snap==O.chosen]
keys=['event_id','game_date','home_team','away_team','family','phase','bookmaker','line','snap']
pv=O.pivot_table(index=keys,columns='first',values='imp',aggfunc='median').reset_index()
out=[]
if True in pv and False in pv:
 pv=pv.dropna(subset=[True,False])
 pv=pv[(pv[True]+pv[False]).between(.95,1.25)].copy()
 pv['fair']=pv[True]/(pv[True]+pv[False])
 ck=['event_id','game_date','home_team','away_team','family','phase','line','snap']
 Q=pv.groupby(ck,as_index=False).agg(p1=(True,'median'),p2=(False,'median'),fair=('fair','median'),n_books=('bookmaker','nunique'))
 Q['dist']=(Q.fair-.5).abs()
 Q=Q.sort_values(['n_books','dist','line'],ascending=[False,True,True]).drop_duplicates(['event_id','family','phase'])
 for r in Q.itertuples():
  h=nflcode(r.home_team);a=nflcode(r.away_team)
  for off in [0,-1]:
   dd=(pd.Timestamp(r.game_date)+pd.Timedelta(days=off)).strftime('%Y-%m-%d')
   cand=idx.get((dd,h,a),[])
   if len(cand)==1:
    g=G.loc[cand[0]]
    out.append(dict(sport='NFL',gid=g.gid,game_key=g.game_key,game_date=g.game_date,market=r.family,phase=r.phase,
      line=float(r.line),p1=float(r.p1),p2=float(r.p2),fair=float(r.fair),n_books=int(r.n_books),
      snapshot_epoch=float(r.snap.timestamp()),source='sharp_event_odds'))
    break
save(pd.DataFrame(out,columns=['sport','gid','game_key','game_date','market','phase','line','p1','p2','fair','n_books','snapshot_epoch','source']),'nfl_odds_api_sharp.parquet')

# Paid Odds API sportsbook histories.
H=pd.read_parquet(B/'historical.parquet',filters=[('game_date','<=',MAX),('dataset','in',['odds_api_close','odds_api_open'])])
for c in H:
 if isinstance(H[c].dtype,pd.CategoricalDtype):H[c]=H[c].astype(str)
H=H[H.price_type=='real_sportsbook'].copy()
# Use one orientation per game/market; retain both prices by pairing.
first=H[H.side.isin(['HOME','OVER'])].copy()
second=H[H.side.isin(['AWAY','UNDER'])][['sport','game_key','dataset','market','price','pay','hit']].rename(columns={'price':'price2','pay':'pay2','hit':'hit2'})
first=first.merge(second,on=['sport','game_key','dataset','market'],how='inner',validate='one_to_one')

# Opening/closing movement features, only when both phases exist.
op=first[first.dataset=='odds_api_open'][['sport','game_key','market','line','fair']].rename(columns={'line':'open_line','fair':'open_fair'})
first=first.merge(op,on=['sport','game_key','market'],how='left')
first['line_move']=first.line-first.open_line
first['fair_move']=first.fair-first.open_fair
first['timing_note']=np.where(first.dataset=='odds_api_open','opening','closing')

# Kalshi: use only contemporaneous sportsbook quotes observed before the Kalshi quote.
X=pd.read_parquet(B/'crossbook.parquet',filters=[('game_date','<=',MAX)])
print('crossbook',X.benchmark.value_counts(dropna=False).to_dict(),X.timing.value_counts(dropna=False).to_dict(),flush=True)
X['quote_epoch']=ep(X.quote_ts);X['sb_epoch']=ep(X.sb_ts);X['commence_epoch']=ep(X.commence)
X=X[(X.timing=='pregame')&(X.quote_epoch<X.commence_epoch)&(X.sb_epoch<=X.quote_epoch)&(X.sb_epoch<X.commence_epoch)&(X.quote_epoch<CUT)].copy()
X=X[X.ask.between(.02,.98)&X.bid.between(0,.98)&(X.bid<=X.ask)&X.hit.isin([0,1])&X.sb_fair.between(.001,.999)].copy()
X['lag_min']=(X.quote_epoch-X.sb_epoch)/60
X=X[X.lag_min<=180].copy()
X=X.sort_values(['game_date','game_key','quote_epoch','ticker','side'],kind='stable')
# One contract per game, family and side orientation is not required; retain one side per ticker
# and select the ticker closest to 50% midpoint, using only pregame prices.
X['_dist']=(X.mid_prob-.5).abs()
X=X[X.side=='yes'].copy()
X=X.sort_values(['_dist','quote_epoch','ticker'],kind='stable').drop_duplicates(['sport','game_key','family'])
X=X.sort_values(['game_date','game_key','family']).reset_index(drop=True)

# Derive earlier sportsbook movement for each Kalshi contract from the same source.
parts=[]
for n in ['event_consensus.parquet','snapshot_consensus.parquet']:
 d=pd.read_parquet(B/n)
 d=d[d.sb_date.astype(str)<=MAX].copy()
 parts.append(d)
E=pd.concat(parts,ignore_index=True)
E['e']=ep(E.snap);E['c']=ep(E.commence)
E=E[E.e<E.c].copy()
E['home_line']=E.home_line.astype(float)
lookup={}
for k,d in E.sort_values('e').groupby(['sport','event_id','family','home_line','sb_source'],sort=False):
 lookup[k]=(d.e.to_numpy(float),d.fair_first.to_numpy(float))
moves=[];spreads=[]
for r in X.itertuples():
 z=lookup.get((r.sport,r.event_id,r.family,float(r.home_line),r.sb_source))
 mv=np.nan
 if z is not None:
  e,v=z
  j=np.searchsorted(e,r.sb_epoch,side='right')-1
  if j>=0:
   # Orient earlier consensus to the Kalshi side using the matched current value.
   cur=v[j]
   if abs(cur-r.sb_fair)<=abs((1-cur)-r.sb_fair):mv=float(v[j]-v[0])
   else:mv=float((1-v[j])-(1-v[0]))
 moves.append(mv)
X['sb_move']=moves

K=pd.DataFrame(dict(sport=X.sport,game_key=X.game_key,game_date=X.game_date.astype(str),dataset='odds_api_kalshi',
 market=X.family,side='YES',line=X.home_line,price=X.ask,fair=X.mid_prob,hit=X.hit,pay=X.hit,
 price2=1-X.bid,pay2=1-X.hit,hit2=1-X.hit,price_type='kalshi',price_source='real_kalshi_ask',
 ticker=X.ticker,quote_epoch=X.quote_epoch,commence_epoch=X.commence_epoch,
 p_sb_minus_mid=X.sb_fair-X.mid_prob,p_sb_move=X.sb_move,p_n_books=X.n_books,p_fair_sd=X.fair_sd,
 p_lag=X.lag_min,p_bidask=X.ask-X.bid,p_minutes=(X.commence_epoch-X.quote_epoch)/60))

P=pd.DataFrame(dict(sport=first.sport,game_key=first.game_key,game_date=first.game_date,dataset=first.dataset,
 market=first.market,side=first.side,line=first.line,price=first.price,fair=first.fair,hit=first.hit,pay=first.pay,
 price2=first.price2,pay2=first.pay2,hit2=first.hit2,price_type='real_sportsbook',price_source=first.price_source))
# Paid sportsbook features: market level, line, and (for closing only) movement since opening.
scale=P.sport.map({'NBA':20.,'NFL':14.,'NHL':2.,'MLB':4.,'NCAAF':17.,'NCAAB':17.}).astype(float)
P['p_line']=P.line/scale
P['p_abs_line']=P.line.abs()/scale
P['p_overround']=P.price+P.price2-1
P['p_line_move']=first.line_move.to_numpy()/scale.to_numpy()
P['p_fair_move']=first.fair_move.to_numpy()
P['p_has_open']=first.open_line.notna().astype(float).to_numpy()
P['p_fair_sq']=(P.fair-.5)*np.abs(P.fair-.5)
A=pd.concat([P,K],ignore_index=True)
A=A[A.game_date.astype(str)<=MAX].copy()
firstdate=A.groupby('game_key').game_date.transform('min')
A=A[A.game_date==firstdate].copy()
for sp in CORE:
 save(A[A.sport==sp],f'paid_{sp}.parquet')

inv=json.load(open(B/'paid_inventory.json'))
for x in inv:
 src=x['source']
 if src=='odds_api':
  x['status']='eligible_multi_date'
  x['reason']='Historical timestamped sportsbook odds; only pregame observations through 2026-12-26 are used.'
 else:
  x['status']='excluded_snapshot'
  x['reason']='Single-day or undated season-to-date paid snapshot captured on 2026-12-26; not usable for historical games.'
json.dump(inv,open(OUT/'paid_inventory.json','w'),indent=1)
meta=dict(nfl_games=len(G),nfl_min=str(G.game_date.min()),nfl_max=str(G.game_date.max()),
 nfl_seasons=[int(G.season.min()),int(G.season.max())],sbr_nfl_matched=int(G.sbr_close_total.notna().sum()),
 nfl_odds_api_rows=len(out),paid_rows={f'{a}|{b}':int(n) for (a,b),n in A.groupby(['sport','dataset']).size().items()})
json.dump(meta,open(OUT/'market_staging.json','w'),indent=2)
print(meta,flush=True)
