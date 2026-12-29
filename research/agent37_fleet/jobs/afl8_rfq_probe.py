
import sys,json,collections
from pathlib import Path
import pandas as pd
sys.path.insert(0,'/workspace/master-betting/research/agent37_fleet/jobs')
import afl7_build_inputs as a
b=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl7_inputs')
A=pd.read_parquet(b/'rfq_fills.parquet');B=pd.read_parquet(b/'rfq_quotes.parquet')
files=sorted(set(A.source)|set(B.source)|{'data/real_kalshi_combos_backfill.jsonl'})
ids=set(A.key)|set(B.key)|set(B.combo.dropna())
cnt=collections.Counter();lk=collections.Counter();examples={}
for p in files:
 path=a.ROOT/p
 if path.suffix not in ['.json','.jsonl','.csv','.parquet'] or not path.exists():continue
 for top in a.load(path):
  for d,ctx in a.walk(top):
   cid=a.combo_id(d) or ctx.get('combo')
   rid=d.get('rfq_id')
   if cid not in ids and rid not in ids:continue
   dates=[a.pdate(d.get(k)) for k in ['slate_date','game_date','date']]
   legs=d.get('legs') if isinstance(d.get('legs'),list) else ctx.get('legs',[])
   dates += [a.tdate(l.get('market_ticker') or l.get('ticker') or l.get('event_ticker')) for l in legs if isinstance(l,dict)]
   if any(x and x>a.MAXD for x in dates):continue
   for k,v in d.items():
    if 'quot' in k.lower() or k in ['same_game','n_games','games','sgp','is_sgp']:
     cnt[k]+=1
     if k not in examples:
      examples[k]=(type(v).__name__, v if isinstance(v,(int,float,str,bool,type(None))) else (len(v) if hasattr(v,'__len__') else None))
   for l in legs:
    if isinstance(l,dict):
     for k in l:
      if any(x in k.lower() for x in ['ask','game','ticker','event']):lk[k]+=1
print(cnt)
print(examples)
print(lk)
