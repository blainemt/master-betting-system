from pathlib import Path
import json,shutil,collections
import pandas as pd,numpy as np
from datetime import datetime
from zoneinfo import ZoneInfo
F=Path('/workspace/master-betting/research/agent37_fleet');J=F/'jobs';I=J/'afl15_inputs'
shutil.copy2(I/'ticket_times.parquet',J/'afl15_versions/ticket_times_v1.parquet')

def ts(v):
 if not isinstance(v,str) or not v:return np.nan
 try:
  v=v.strip()
  if v.endswith(' PT'):
   return datetime.strptime(v[:-3],'%Y-%m-%d %H:%M:%S').replace(tzinfo=ZoneInfo('America/Los_Angeles')).timestamp()
  d=datetime.fromisoformat(v.replace('Z','+00:00'))
  if d.tzinfo is None:d=d.replace(tzinfo=ZoneInfo('America/Los_Angeles'))
  return d.timestamp()
 except Exception:return np.nan

P=pd.read_parquet(I/'ticket_times.parquet')
missing=set(P.loc[P.placed_t.isna(),'combo'])
found=collections.defaultdict(list)
cut=datetime(2026,12,27,tzinfo=ZoneInfo('America/Los_Angeles')).timestamp()
for line in open('/workspace/master-betting/data/real_kalshi_combos.jsonl'):
 x=json.loads(line)
 cid=next((x[k] for k in ['ticker','market_ticker','mve'] if isinstance(x.get(k),str) and x[k].startswith('KXMVE')),None)
 if cid not in missing:continue
 if any(isinstance(x.get(k),str) and x[k][:10]>'2026-12-26' for k in ['slate_date','game_date']):continue
 for k in ['placed_at','placed_at_pt','placed_pt','fill_time_utc','fill_pt','executed_ts','ts_pt','ts_rfq','created_time','logged_at_pt','ledgered_at']:
  v=ts(x.get(k))
  if np.isfinite(v) and v<cut:
   found[cid].append(v);break
 for k in ['fills','placement_sources']:
  if not found[cid] and isinstance(x.get(k),list):
   for z in x[k]:
    if isinstance(z,dict):
     for kk in ['created_time','placed_at','ts_pt','fill_time_utc']:
      v=ts(z.get(kk))
      if np.isfinite(v) and v<cut:found[cid].append(v)
for i,r in P.iterrows():
 if pd.isna(r.placed_t) and found[r.combo]:P.at[i,'placed_t']=min(found[r.combo])
P.to_parquet(I/'ticket_times.parquet',index=False,compression='zstd')
print('missing before',len(missing),'after',int(P.placed_t.isna().sum()))

p=J/'afl15_kalshi.py';s=p.read_text()
a=" L['ticker']=L.market_ticker.astype(str)"
assert a in s
b=""" # Canonical AFL-13 coverage ends Dec 25. For otherwise unmatched ticket games,
 # use the earliest recorded sportsbook start from the staged AFL-14 events.
 M0=game_mapping()
 E0=data('events.parquet')[['sport','gid','start']].copy()
 E0['gid']=E0.gid.astype(str)
 E0=E0.groupby(['sport','gid'],as_index=False).start.min()
 M0=M0.merge(E0,on=['sport','gid'],how='left')
 fallback={(r.sport,r.game_key):r.start for r in M0.itertuples() if pd.notna(r.start)}
 fb=pd.Series([fallback.get((sp,g),np.nan) for sp,g in zip(L.sport,L.game_key)],index=L.index,dtype=float)
 L['tipoff_source']=np.where(L.canonical_tip.notna(),'canonical',np.where(fb.notna(),'sportsbook_start_fallback','missing'))
 L['canonical_tip']=L.canonical_tip.fillna(fb)
 L['ticker']=L.market_ticker.astype(str)"""
p.write_text(s.replace(a,b,1))

# Extend orientation for ticket game-line contracts absent from AFL-14 Kalshi quotes.
a="""  o=orient.get((str(r.ticker),str(r.side)))
  if o is not None:"""
assert a in s
b="""  o=orient.get((str(r.ticker),str(r.side)))
  if o is None and hasattr(r,'family') and str(r.family) in ['ML','Spread','Total']:
   o=parse_orientation(sp,gid,str(r.ticker),str(r.side),str(r.family),em)
  if o is not None:"""
s=p.read_text();p.write_text(s.replace(a,b,1))

helper=r'''def parse_orientation(sp,gid,ticker,side,family,em):
 e=em.get((sp,gid))
 if e is None:return None
 bits=ticker.split('-')
 if len(bits)<3:return None
 suf=bits[-1]
 A=json_aliases()
 def codes(c):
  out=set()
  if sp in ['NBA','NHL','NFL','MLB']:
   out.add(str(c))
   for name,v in A['alias'].get(sp,{}).items():
    if v==c and len(name)<=4 and ' ' not in name:out.add(name.upper())
  elif sp in A['abbr']:
   v=A['abbr'][sp].get(c)
   if v:out.add(str(v).upper())
  return out
 line=np.nan;first=None
 try:
  if family=='Total':line=float(suf)-.5;first=True
  elif family=='ML':
   line=0.
   if suf in codes(e.home):first=True
   elif suf in codes(e.away):first=False
  elif family=='Spread':
   m=re.match(r'^([A-Z]+?)(d+(?:.d+)?)$',suf)
   if m:
    c=m.group(1);v=float(m.group(2))-.5
    if c in codes(e.home):line=-v;first=True
    elif c in codes(e.away):line=v;first=False
 except ValueError:return None
 if first is None:return None
 if side=='no':first=not first
 return family,float(line),bool(first)

@lru_cache(maxsize=None)
def json_aliases():
 return json.load(open(find('team_aliases.json')))

'''
s=p.read_text()
p.write_text(s.replace('def shift1k(',helper+'def shift1k(',1))

# Add a descriptive December 26 breakdown that does not depend on placement timing.
p=J/'afl15_tickets.py';s=p.read_text()
a=" bust=H[H.hit==0].copy()"
assert a in s
b=""" alldec=[]
 for typ in ['player_yes','player_no','game_team','game_total']:
  z=U[(U.leg_type==typ)&(U.ask>=.8)]
  for name,m in [('all',pd.Series(True,index=z.index)),('close_spread>=10',z.close_spread>=10),
                 ('close_spread<10',z.close_spread<10),('opening_spread>=10',z.open_spread>=10),
                 ('closing_steam_against>=0.02',z.steam_close<=-.02),
                 ('closing_steam_available',z.steam_close.notna())]:
   q=z[m]
   alldec.append(dict(leg_type=typ,group=name,legs=int(len(q)),busts=int(q.bust.sum()),
      bust_rate=float(q.bust.mean()) if len(q) else None,
      expected_bust=float((1-q.ask).mean()) if len(q) else None))
 out['dec26_all_timing_diagnostic']=alldec
 out['dec26_coverage']['closing_steam_available']=int(U.steam_close.notna().sum())
 out['dec26_coverage']['tipoff_sources']={str(k):int(v) for k,v in U.tipoff_source.value_counts().items()}
 bust=H[H.hit==0].copy()"""
p.write_text(s.replace(a,b,1))

w=''.join((J/n).read_text() for n in ['afl15_common.py','afl15_sports.py','afl15_kalshi.py','afl15_tickets.py','afl15_main.py'])
(J/'afl15_worker.py').write_text(w)
(J/'afl15_versions/afl15_worker_v5.py').write_text(w)
m=json.load(open(J/'afl15_manifest.json'))
(J/'afl15_retry4_manifest.json').write_text(json.dumps({'jobs':[m['jobs'][i] for i in [30,31,32,35]]},indent=2))
