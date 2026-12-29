import json,collections
from pathlib import Path
p=Path('/workspace/master-betting/data/real_kalshi_combos.jsonl')
keys=collections.Counter(); dates=collections.Counter(); samples={}
for line in p.open():
 # Avoid decoding future outcomes: inspect placement timestamp first.
 import re
 m=re.search(r'"placed_at"\s*:\s*"([^"]+)"',line)
 if m and m.group(1)[:10]>'2026-12-26':
  dates['future_skipped']+=1;continue
 x=json.loads(line)
 if not m:
  dates['no_placed_at']+=1
 d=str(x.get('placed_at',''))[:10]
 dates[d]+=1
 keys.update(x.keys())
 for k in x:
  if k not in samples and d>='2026-12-20':
   samples[k]=str(x[k])[:700]
print('dates',sorted(dates.items()))
print('keys',keys)
for k,v in samples.items():print(k,':',v)
