import json,re,gzip,csv,collections,math
from pathlib import Path
R=Path('/workspace/master-betting');J=R/'research/agent37_fleet/jobs'
D=J/'afl20_stage';D.mkdir(exist_ok=True)
known={r['combo']:r for r in csv.DictReader(open(J.parent/'outputs/afl19_kalshi_role_bust_models/shards/035/all_ticket_gate_decisions.csv'))}
months={m:i+1 for i,m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}
def tdate(t):
 m=re.search(r'-(\d{2})([A-Z]{3})(\d{2})',str(t))
 if m and m.group(2) in months:return f'20{m.group(1)}-{months[m.group(2)]:02d}-{int(m.group(3)):02d}'
 return None
def pos(v):
 try:
  if isinstance(v,bool):return None
  x=float(v)
  return x if math.isfinite(x) and x>0 else None
 except:return None
counts=collections.Counter();keys=collections.Counter();seen=set()
with gzip.open(D/'multipliers20.jsonl.gz','wt') as w,open(R/'data/real_kalshi_combos.jsonl') as f:
 for line in f:
  x=json.loads(line)
  ls=x.get('legs') if isinstance(x.get('legs'),list) else []
  ds=[str(x[k])[:10] for k in ['slate_date','game_date'] if isinstance(x.get(k),str)]
  ds += [d for l in ls if isinstance(l,dict) for d in [tdate(l.get('market_ticker') or l.get('ticker'))] if d]
  ds += [d for k in ['ticker','market_ticker'] for d in [tdate(x.get(k))] if d]
  if any(d>'2026-12-26' for d in ds):counts['future_excluded']+=1;continue
  if not ds:counts['undated_excluded']+=1;continue
  ids=[str(x[k]) for k in ['ticker','market_ticker','mve','combo'] if isinstance(x.get(k),str) and str(x[k]) in known]
  if not ids:continue
  for k in x:
   if re.search('mult|prod_ask|ask_joint|contracts|max_payout|payout_if|price',k):keys[k]+=1
  typ=str(x.get('row_type') or x.get('event') or 'other')
  for c in set(ids):
   z=dict(combo=c,game_date=known[c]['date_max'],row_type=typ)
   for k in ['posted_mult','prod_ask','ask_joint','filled_allin_mult','payout_multiple_allin','fill_multiple_net','filled_mult','mult_all_in','fill_allin_mult','contracts','actual_allin_cost','stake_allin','all_in','allin','total_cost','max_payout','payout_if_won','fill_multiple','target_multiple']:
    v=pos(x.get(k))
    if v is not None:z[k]=v
   asks=[]
   for l in ls:
    if not isinstance(l,dict):break
    a=next((pos(l.get(k)) for k in ['side_ask','ask_at_place','ask','ask_at_build'] if pos(l.get(k)) is not None),None)
    if a is None or a>1:break
    asks.append(a)
   if len(asks)==len(ls) and len(asks)>0:
    p=1.
    for a in asks:p*=a
    if p>0:z['reconstructed_posted']=1/p
   if len(z)>3:
    w.write(json.dumps(z)+'\n');seen.add(c);counts['written']+=1
print(dict(counts),'tickets',len(seen));print(dict(keys))
