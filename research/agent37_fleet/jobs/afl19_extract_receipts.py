import json,re,gzip,collections,hashlib
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
R=Path('/workspace/master-betting');J=R/'research/agent37_fleet/jobs'
MAX='2026-12-26'
months={m:i+1 for i,m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}
def tdate(t):
 m=re.search(r'-(\d{2})([A-Z]{3})(\d{2})',str(t))
 if m and m.group(2) in months:return f'20{m.group(1)}-{months[m.group(2)]:02d}-{int(m.group(3)):02d}'
 return None
fields=['side_ask','ask','bid','side_bid','spread','side_spread','bid_at_place','ask_at_place','yes_ask_at_place','yes_bid_at_place','yes_ask','yes_bid','quote_ts','ts_quote','player','name','team','line','injury_status','injury_at_entry','espn_status','injury','live','is_live','in_game','tip','start_time','title','market','stat_type','fc_injury_fetched_at','blowout_spread']
counts=collections.Counter();out=J/'afl19_receipts.jsonl.gz'
with gzip.open(out,'wt') as w,open(R/'data/real_kalshi_combos.jsonl') as f:
 for line in f:
  x=json.loads(line);counts['raw']+=1
  ls=x.get('legs') if isinstance(x.get('legs'),list) else []
  ds=[str(x[k])[:10] for k in ['slate_date','game_date'] if isinstance(x.get(k),str)]
  ds += [d for l in ls if isinstance(l,dict) for d in [tdate(l.get('market_ticker') or l.get('ticker'))] if d]
  ds += [d for k in ['ticker','market_ticker'] for d in [tdate(x.get(k))] if d]
  if any(d>MAX for d in ds):counts['future_excluded']+=1;continue
  if not ds:counts['undated_excluded']+=1;continue
  typ=str(x.get('row_type') or x.get('event') or 'other')
  if typ not in ['combo_fill','accept_fill','accept_fill_reconstructed','combo_placed','other','fill_reconciliation']:continue
  ids=[str(x[k]) for k in ['ticker','market_ticker','mve'] if isinstance(x.get(k),str)]
  for l in ls:
   if not isinstance(l,dict):continue
   tk=l.get('market_ticker') or l.get('ticker')
   if not isinstance(tk,str):continue
   dt=tdate(tk) or max(ds)
   z=dict(ids=ids,ticker=tk,side=str(l.get('side') or 'yes').lower(),game_date=dt,row_type=typ)
   for k in ['placed_at','placed_pt','fill_time_utc','executed_ts','ts_pt']:
    if x.get(k) is not None:z[k]=x[k]
   for k in fields:
    if k in l and (l[k] is None or isinstance(l[k],(str,int,float,bool))):z[k]=l[k]
   w.write(json.dumps(z)+'\n');counts['legs']+=1
print(dict(counts),'bytes',out.stat().st_size)
