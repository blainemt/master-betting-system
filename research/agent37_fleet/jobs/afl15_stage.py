import os,json,gzip,hashlib,collections,re
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd,numpy as np,pyarrow.parquet as pq

F=Path('/workspace/master-betting/research/agent37_fleet');J=F/'jobs';I=J/'afl15_inputs'
R=Path('/workspace/master-betting');MAX='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
I.mkdir(exist_ok=True)

def link(src,name):
 src=Path(src);dst=I/name
 if re.search(r'(master\.db|pm\.db|snapshots\.db|odds_hist\.db|checkpoint\.sqlite|-wal$|-shm$)',src.name):raise RuntimeError('protected')
 if not dst.exists():os.link(src,dst)

for n in ['books.parquet','events.parquet','kalshi.parquet']:link(J/'afl14_inputs'/n,n)
link(F/'outputs/afl13_forensic_and_multiszn/canonical_tipoff_utc.parquet','canonical_tipoff_utc.parquet')
link(J/'afl13_inputs/contracts.parquet','contracts.parquet')
link(J/'afl13_inputs/quote_events.parquet','quote_events.parquet')
link(J/'afl8_inputs/ticket_legs.parquet','ticket_legs.parquet')
link(J/'afl7_inputs/tickets.parquet','tickets.parquet')
link(J/'afl7_inputs/game_context.parquet','game_context.parquet')
link(J/'afl14_stage/build/team_aliases.json','team_aliases.json')
link(J/'afl10_inputs/crossbook.parquet','crossbook.parquet')
link(J/'afl12_inputs/sportsbook_sequences.parquet','sportsbook_sequences.parquet')

cols=['game_date','sport','game_key','ticker','side','family','player_key','line','ask','bid','hit','timing','source','quote_ts',
 'injury_status','history_date','rest_days','is_b2b','min_mean10','min_trend','starter_rate10','usage_trend','dnp_rate10','team_pace','team_inj_out']
a=pd.read_parquet(J/'afl9_inputs/fullboard_features.parquet',columns=cols)
a=a[a.game_date.astype(str).le(MAX)&a.sport.isin(CORE)]
a.to_parquet(I/'player_features.parquet',index=False,compression='zstd')
del a

T=pd.read_parquet(I/'tickets.parquet')
known=set(T.combo.astype(str))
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

cut=datetime(2026,12,27,tzinfo=ZoneInfo('America/Los_Angeles')).timestamp()
months={m:i+1 for i,m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}
def tdate(t):
 m=re.search(r'-(\d{2})([A-Z]{3})(\d{2})',str(t))
 if m and m.group(2) in months:return f'20{m.group(1)}-{months[m.group(2)]:02d}-{int(m.group(3)):02d}'
 return None

placements=collections.defaultdict(list);legmeta={};grades={};rawtickets=collections.defaultdict(list)
counts=collections.Counter()
src=R/'data/real_kalshi_combos.jsonl'
h=hashlib.sha256()
for line in src.open('rb'):
 h.update(line);counts['raw_rows']+=1
 x=json.loads(line)
 ids=[x.get(k) for k in ['ticker','market_ticker','mve']]
 cid=next((str(v) for v in ids if isinstance(v,str) and v.startswith('KXMVE')),None)
 if cid is None:continue
 ls=x.get('legs') if isinstance(x.get('legs'),list) else []
 dates=[str(x[k])[:10] for k in ['slate_date','game_date'] if isinstance(x.get(k),str)]
 dates += [d for l in ls if isinstance(l,dict) for d in [tdate(l.get('market_ticker') or l.get('ticker'))] if d]
 if any(d>MAX for d in dates):
  counts['future_rows_excluded']+=1;continue
 if cid not in known:
  counts['other_combo_rows']+=1;continue
 counts['matched_rows']+=1
 typ=str(x.get('row_type') or x.get('event') or 'other')
 if typ in ['combo_fill','accept_fill','accept_fill_reconstructed','combo_placed','other','fill_reconciliation']:
  for k in ['placed_at','placed_pt','fill_time_utc','executed_ts','ts_pt']:
   v=ts(x.get(k))
   if np.isfinite(v):
    if v<cut:placements[cid].append(v)
    else:counts['future_placement_times_excluded']+=1
    break
  for l in ls:
   if not isinstance(l,dict):continue
   tk=l.get('market_ticker') or l.get('ticker');side=str(l.get('side') or 'yes').lower()
   if not isinstance(tk,str):continue
   inj=l.get('injury_status',l.get('espn_status'))
   if not isinstance(inj,str):inj=None
   qt=ts(l.get('quote_ts'))
   key=(cid,tk,side)
   old=legmeta.get(key,{})
   legmeta[key]=dict(combo=cid,market_ticker=tk,side=side,
      injury=inj if inj is not None else old.get('injury'),
      ticket_quote_t=qt if np.isfinite(qt) and qt<cut else old.get('ticket_quote_t',np.nan),
      live=bool(l.get('live')) if l.get('live') is not None else old.get('live',False))
 if typ in ['leg_grades','leg_grades_update']:
  for l in ls:
   if not isinstance(l,dict):continue
   tk=l.get('market_ticker') or l.get('ticker');side=str(l.get('side') or 'yes').lower()
   o=l.get('outcome')
   if isinstance(tk,str) and o in ['hit','miss','void']:
    grades[(cid,tk,side)]=o

P=[]
for r in T.itertuples():
 c=str(r.combo)
 P.append(dict(combo=c,placed_t=min(placements[c]) if placements[c] else np.nan,in_raw_history=bool(c in placements or any(k[0]==c for k in [])),game_date=str(r.date_max)))
pd.DataFrame(P).to_parquet(I/'ticket_times.parquet',index=False,compression='zstd')
pd.DataFrame(list(legmeta.values())).to_parquet(I/'ticket_preplacement.parquet',index=False,compression='zstd')

L=pd.read_parquet(I/'ticket_legs.parquet')
matched=0;diff=0
for r in L.itertuples():
 k=(str(r.combo),str(r.market_ticker),str(r.side).lower())
 if k in grades:
  matched+=1
  if grades[k]!=r.outcome:diff+=1
counts.update(dict(tickets=len(T),tickets_with_placement=len(placements),legs=len(L),raw_grade_matches=matched,raw_grade_differences=diff))
json.dump(dict(source=str(src),sha256=h.hexdigest(),counts=dict(counts)),open(I/'ticket_source.json','w'),indent=2)
print(dict(counts))
