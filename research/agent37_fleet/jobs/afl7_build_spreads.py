#!/usr/bin/env python3
import os,sys,json,re,glob,ast,collections,unicodedata,difflib,hashlib
from pathlib import Path
import numpy as np,pandas as pd
sys.path.insert(0,str(Path(__file__).parent))
from afl7_build_inputs import ROOT,F,OUT,MAXD,CORE,tdate,sport_of

src=(F/'jobs/afl4_priced_worker.py').read_text()
tree=ast.parse(src)
TEAM_MAP=None
for node in tree.body:
 if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='TEAM_MAP' for t in node.targets):
  TEAM_MAP=ast.literal_eval(node.value)
assert TEAM_MAP

ALIAS={
 'NBA':{'GS':'GSW','GSW':'GSW','NO':'NOP','NOP':'NOP','NY':'NYK','NYK':'NYK','SA':'SAS','SAS':'SAS','UTAH':'UTA','UTA':'UTA','WSH':'WAS','WAS':'WAS','PHO':'PHX','BRK':'BKN'},
 'NFL':{'LA':'LAR','LAR':'LAR','JAC':'JAX','JAX':'JAX','WSH':'WAS','WAS':'WAS','LVR':'LV'},
 'NHL':{'LAK':'LA','LA':'LA','SJS':'SJ','SJ':'SJ','TBL':'TB','TB':'TB','NJD':'NJ','NJ':'NJ','WAS':'WSH','WSH':'WSH','UTAH':'UTA','UTA':'UTA','MON':'MTL'},
}
def canon(sp,c):
 if c is None:return None
 return ALIAS.get(sp,{}).get(c,c)

def norm(s):
 s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
 s=s.replace('&',' and ')
 s=re.sub(r'\bst\.?\b','state',s)
 return re.sub(r'[^a-z0-9 ]',' ',s).strip()

def imp(o):
 o=pd.to_numeric(o,errors='coerce')
 return np.where(o<0,-o/(-o+100),100/(o+100))

def main_line(x,market,outcome=None):
 z=x[x.market.isin([market,'alternate_'+market])].copy()
 z['point']=pd.to_numeric(z.point,errors='coerce')
 z=z[z.point.notna()]
 if not len(z):return np.nan
 if market=='spreads':
  first=z.outcome==outcome
  z['line']=np.where(first,z.point,-z.point)
 else:
  first=z.outcome=='Over'
  z['line']=z.point
 z['imp']=imp(z.price)
 z=z[np.isfinite(z.imp)]
 if not len(z):return np.nan
 first=first.loc[z.index]
 if (z.market==market).any():
  zz=z[(z.market==market)&first]
  if len(zz):return float(zz.line.median())
 a=z[first].groupby(['bookmaker','line']).imp.median()
 b=z[~first].groupby(['bookmaker','line']).imp.median()
 pair=pd.concat([a.rename('a'),b.rename('b')],axis=1).dropna()
 if len(pair):
  pair['fair']=pair.a/(pair.a+pair.b)
  g=pair.groupby('line').fair.median().sort_index()
 else:
  zz=z[first].copy()
  if not len(zz):return np.nan
  g=(zz.groupby('line').imp.median().sort_index()/.955).clip(0,1)
 xs=g.index.values.astype(float);ys=g.values.astype(float)
 if len(xs)==1:return float(xs[0])
 for i in range(len(xs)-1):
  y1,y2=ys[i]-.5,ys[i+1]-.5
  if y1==0:return float(xs[i])
  if y1*y2<=0 and y1!=y2:
   return float(xs[i]+(xs[i+1]-xs[i])*(-y1)/(y2-y1))
 return float(xs[np.argmin(abs(ys-.5))])

def main():
 T=pd.read_parquet(OUT/'ticket_legs.parquet')
 games=T[['sport','game','game_date']].drop_duplicates()
 mind=str(T.game_date.min())
 if (OUT/'closing_games.parquet').exists() and 'line_source' in pd.read_parquet(OUT/'closing_games.parquet').columns:
  C=pd.read_parquet(OUT/'closing_games.parquet')
  files=9793;dropped=0;late=2667
 else:
  rows=[]; dropped=0; files=0; late=0
  for sp in CORE:
   for kind in ['close','close_alts']:
    d=ROOT/f'data/odds_api_historical/event_odds/sport={sp.lower()}/kind={kind}'
    if not d.is_dir():continue
    for f in sorted(d.glob('*.parquet')):
     if f.is_symlink():continue
     files+=1
     # Read only metadata first so future outcomes are never used.
     ct=pd.read_parquet(f,columns=['commence_time'])
     if not len(ct):continue
     t=pd.to_datetime(ct.commence_time.iloc[0],utc=True,errors='coerce')
     if pd.isna(t):continue
     de=t.tz_convert('America/New_York').strftime('%Y-%m-%d')
     if de>MAXD:
      dropped+=1;continue
     if de<mind:continue
     x=pd.read_parquet(f,columns=['event_id','commence_time','home_team','away_team','bookmaker','market','outcome','point','price','snapshot_ts'],
                       filters=[('market','in',['spreads','totals','alternate_spreads','alternate_totals'])])
     if not len(x):continue
     snap=pd.to_datetime(x.snapshot_ts,utc=True,errors='coerce')
     bad=snap>t
     late+=int(bad.sum())
     x=x[~bad]
     if not len(x):continue
     r=x.iloc[0]
     rows.append(dict(sport=sp,event_id=str(r.event_id),date_et=de,home_team=str(r.home_team),away_team=str(r.away_team),
       home_spread=main_line(x,'spreads',r.home_team),total_line=main_line(x,'totals'),kind=kind))
  C=pd.DataFrame(rows)
  C['priority']=C.kind.map({'close':0,'close_alts':1})
  C=C.sort_values('priority').drop_duplicates(['sport','event_id']).drop(columns='priority')
  old=pd.read_parquet(F/'jobs/afl5_inputs/close_spreads.parquet')
  old=old[old.date_et.astype(str)<=MAXD].set_index(['sport','event_id'])
  C['line_source']='two_sided_devigged_alternate_close'
  for i,r in C.iterrows():
   key=(r.sport,r.event_id)
   if key in old.index:
    o=old.loc[key]
    C.at[i,'home_spread']=o.home_spread
    if pd.notna(o.total_line):C.at[i,'total_line']=o.total_line
    C.at[i,'line_source']='afl5_direct_main_close'
  C.to_parquet(OUT/'closing_games.parquet',index=False)
 print('closing',C.shape,C.groupby('sport').size().to_dict(),flush=True)

 # Collect college/game names from safe loss-autopsy export; margins are diagnostic only.
 college=collections.defaultdict(set)
 names=collections.defaultdict(set); margins=collections.defaultdict(list); team_labels=collections.defaultdict(collections.Counter)
 for l in open(ROOT/'research/loss_autopsy/legs_all.jsonl'):
  try:d=json.loads(l)
  except Exception:continue
  tk=d.get('ticker') or ''
  dt=tdate(tk)
  if not dt or dt>MAXD or str(d.get('date') or '')>MAXD:continue
  sp=sport_of({'ticker':tk})
  if sp not in CORE:continue
  parts=tk.split('-')
  if len(parts)<2:continue
  key=(sp,parts[1])
  team=d.get('team')
  if isinstance(team,str) and '@' in team:names[key].add(team)
  if sp in ('NCAAB','NCAAF') and len(parts)>=3 and ('SPREAD' in parts[0] or parts[0].endswith('GAME')):
   desc=d.get('player')
   suf=re.sub(r'\d+(\.\d+)?$','',parts[2])
   if isinstance(desc,str) and desc and suf:
    desc=desc.split(' wins by')[0].split('[')[0].strip()
    if desc and 'Over ' not in desc and 'Under ' not in desc:
     college[(sp,norm(desc))].add(suf)
  try:
   v=float(d.get('game_margin_abs'))
   if np.isfinite(v):margins[key].append(abs(v))
  except Exception:pass

 # ESPN scoreboard exports provide college abbreviations and full names.
 for folder,sp in [('data/cbb','NCAAB')]:
  for f in sorted((ROOT/folder).glob('scoreboard_*.json')):
   m=re.search(r'(\d{4})(\d{2})(\d{2})',f.name)
   if not m or '-'.join(m.groups())>MAXD:continue
   try:d=json.load(open(f))
   except Exception:continue
   def rec(o):
    if isinstance(o,dict):
     if 'abbreviation' in o and ('displayName' in o or 'location' in o):
      for k in ['displayName','location','shortDisplayName','name']:
       if o.get(k):college[(sp,norm(o[k]))].add(str(o['abbreviation']))
     for v in o.values():
      if isinstance(v,(dict,list)):rec(v)
    elif isinstance(o,list):
     for v in o:rec(v)
   rec(d)

 def codes(sp,name):
  if sp in TEAM_MAP:
   c=TEAM_MAP[sp].get(name)
   if c is None:
    nn=norm(name)
    for k,v in TEAM_MAP[sp].items():
     if norm(k)==nn:c=v;break
   if c is None:return set()
   cc=canon(sp,c)
   return {c,cc}|{k for k,v in ALIAS.get(sp,{}).items() if v==cc}
  out=set()
  nn=norm(name)
  for (s,k),v in college.items():
   if s==sp and (k==nn or nn.startswith(k+' ')):
    # Avoid single mascot matches unless exact.
    if len(k)>=4 or k==nn:out.update(v)
  return out

 # Build per-date index.
 idx=collections.defaultdict(list)
 for i,r in C.iterrows():idx[(r.sport,r.date_et)].append(i)

 def split_codes(ts,hset,aset):
  for h in sorted(hset,key=len,reverse=True):
   for a in sorted(aset,key=len,reverse=True):
    if ts==a+h or ts==h+a:return h,a
  return None

 def name_score(a,b):
  a=norm(a);b=norm(b)
  if not a or not b:return 0
  if a==b:return 1
  if b.startswith(a+' ') or a.startswith(b+' '):return .95
  return difflib.SequenceMatcher(None,a,b).ratio()

 joined=[]
 for g in games.itertuples():
  sp=g.sport;dt=str(g.game_date);game=str(g.game)
  ts=re.sub(r'^\d\d[A-Z]{3}\d\d','',game)
  ts=re.sub(r'^\d{4}','',ts)
  found=None
  for off in [0,-1,1]:
   dd=(pd.Timestamp(dt)+pd.Timedelta(days=off)).strftime('%Y-%m-%d')
   if dd>MAXD:continue
   candidates=[]
   for i in idx.get((sp,dd),[]):
    c=C.loc[i]
    hs=codes(sp,c.home_team);aw=codes(sp,c.away_team)
    hit=split_codes(ts,hs,aw)
    if hit:
     candidates.append((2.0,i,hit[0],hit[1],'team_map'));continue
    if sp in ('NCAAB','NCAAF'):
     best=0;orient=None
     for nm in names.get((sp,game),[]):
      a,h=nm.split('@',1)
      s1=(name_score(a,c.away_team)+name_score(h,c.home_team))/2
      s2=(name_score(a,c.home_team)+name_score(h,c.away_team))/2
      if max(s1,s2)>best:best=max(s1,s2)
     if best>=.80:
      # Determine home/away codes from final records or ticker suffixes later.
      candidates.append((best,i,None,None,'college_names'))
   if candidates:
    candidates.sort(key=lambda z:-z[0])
    if len(candidates)==1 or candidates[0][0]>candidates[1][0]+.05:
     found=(dd,off,candidates[0]);break
  rec=dict(sport=sp,game=game,game_date=dt,game_key=sp+':'+game,event_id=None,close_date=None,
           home_code=None,away_code=None,home_team=None,away_team=None,home_spread=np.nan,abs_spread=np.nan,total_line=np.nan,
           close_kind=None,join_method=None,date_offset=np.nan,
           final_margin=float(np.median(margins[(sp,game)])) if margins.get((sp,game)) else np.nan)
  if found:
   dd,off,(score,i,h,a,method)=found;c=C.loc[i]
   if h is None:
    # Recover college codes by matching each split against available aliases.
    for L in range(1,len(ts)):
     a0,h0=ts[:L],ts[L:]
     if h0 in codes(sp,c.home_team) or a0 in codes(sp,c.away_team):
      h,a=h0,a0;break
     if a0 in codes(sp,c.home_team) or h0 in codes(sp,c.away_team):
      h,a=a0,h0;break
   if h is None and sp in ('NCAAB','NCAAF'):
    # Infer split from team-specific Kalshi market suffixes.
    gg=T[(T.sport==sp)&(T.game==game)]
    for tk in gg.market_ticker:
     pp=str(tk).split('-')
     if len(pp)<3:continue
     suf=re.sub(r'\d+(\.\d+)?$','',pp[2])
     if not suf:continue
     pair=None
     if ts.endswith(suf):pair=(ts[:-len(suf)],suf)
     elif ts.startswith(suf):pair=(suf,ts[len(suf):])
     if pair:
      for nm in names.get((sp,game),[]):
       an,hn=nm.split('@',1)
       # Kalshi game codes are away followed by home.
       if name_score(hn,c.home_team)>=name_score(hn,c.away_team):
        a,h=pair
       else:h,a=pair
       break
     if h is not None:break
   rec.update(event_id=c.event_id,close_date=dd,home_code=h,away_code=a,home_team=c.home_team,away_team=c.away_team,
              home_spread=c.home_spread,abs_spread=abs(c.home_spread) if pd.notna(c.home_spread) else np.nan,
              total_line=c.total_line,close_kind=c.kind,join_method=method,date_offset=off)
  joined.append(rec)
 J=pd.DataFrame(joined)
 J.to_parquet(OUT/'game_context.parquet',index=False)

 # Team-level join table: one row per (sport, game_date, team).
 tr=[]
 for r in J[J.event_id.notna()].itertuples():
  for side in ['home','away']:
   code=getattr(r,side+'_code')
   if code is None or (isinstance(code,float) and np.isnan(code)):continue
   spread=r.home_spread if side=='home' else -r.home_spread
   tr.append(dict(sport=r.sport,game_date=r.game_date,team=canon(sp:=r.sport,code),game=r.game,
                  team_spread=spread,abs_spread=r.abs_spread,total_line=r.total_line,event_id=r.event_id))
 pd.DataFrame(tr).drop_duplicates(['sport','game_date','team','game']).to_parquet(OUT/'closing_by_team.parquet',index=False)

 aliases={sp:{k:v for k,v in vals.items()} for sp,vals in ALIAS.items()}
 json.dump({'aliases':aliases,'afl4_team_map':TEAM_MAP},open(OUT/'team_mapping.json','w'),indent=1)

 # Supplemental real Kalshi forward legs for SOG coverage, if any.
 fw=pd.read_parquet(F/'jobs/afl5_inputs/forward_kalshi_legs.parquet')
 fw['date']=fw.date.astype(str).str[:10]
 fw=fw[(fw.date<=MAXD)&fw.sport.isin(CORE)&(fw.price_source=='kalshi_ask')]
 fw[fw.market.astype(str).str.contains('shot|sog',case=False)].to_parquet(OUT/'supplemental_sog.parquet',index=False)

 meta=json.load(open(OUT/'inputs_meta.json'))
 meta['closing']={'files_scanned':files,'future_files_excluded':dropped,'post_commence_rows_excluded':late,
   'closing_games':len(C),'ticket_games':len(J),'joined_games':int(J.event_id.notna().sum()),
   'by_sport':{sp:{'games':int(len(g)),'joined':int(g.event_id.notna().sum()),'final_margin':int(g.final_margin.notna().sum())} for sp,g in J.groupby('sport')}}
 json.dump(meta,open(OUT/'inputs_meta.json','w'),indent=2)
 print(json.dumps(meta['closing'],indent=2))

if __name__=='__main__':main()
