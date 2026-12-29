import os,sys,json
from pathlib import Path
import pandas as pd
IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'))
sys.path.insert(0,str(next(IN.rglob('afl18_worker.py')).parent))
sys.argv=[sys.argv[0],'--shard','26']
import afl18_worker as W

def pairs(x,signals,same_book):
 ex={(r.cohort,r.signal_id):r for r in x.itertuples(index=False)}
 out=[]
 for date,g in signals.groupby('game_date',sort=True):
  chosen=None
  rows=list(g.itertuples(index=False))
  for i,a in enumerate(rows):
   for b in rows[i+1:]:
    if a.game_key==b.game_key:continue
    if same_book and a.book!=b.book:continue
    chosen=(a,b);break
   if chosen:break
  if not chosen:continue
  a=ex.get((chosen[0].cohort,chosen[0].signal_id));b=ex.get((chosen[1].cohort,chosen[1].signal_id))
  if a is None or b is None:continue
  # Both legs must still be pregame when the second signal occurs.
  if max(a.t,b.t)>=min(a.canonical_start,b.canonical_start):continue
  payout=float(a.payout*b.payout)
  out.append(dict(game_date=date,profit=payout-1,payout=payout,price=float(a.price*b.price),
    result=1 if payout>1 else (-1 if payout<1 else 0),game_key=a.game_key,sport=a.sport,signal_t=max(a.signal_t,b.signal_t)))
 return pd.DataFrame(out)

allrows=[];allbank=[]
for s in [26,27,28,29]:
 for same in [False,True]:
  W.LEDGER.clear();W.DETAILS.clear()
  W.make_parlays=lambda x,signals,same=same:pairs(x,signals,same)
  W.track3(s)
  suffix='same_book_sequential' if same else 'cross_book_sequential'
  for r in W.LEDGER:
   if r.get('strategy')=='roll_parlay':
    r=dict(r);r['hypothesis']+='|'+suffix;r['description']+='|'+suffix
    r['strategy_name']='Supplemental $1 rollover, 2-leg parlay ('+suffix.replace('_',' ')+')'
    r['shard']=s
    allrows.append(r)
  for b in W.DETAILS['bankroll']:
   if b.get('strategy')=='roll_parlay':
    b=dict(b);b['hypothesis']+='|'+suffix;b['description']+='|'+suffix
    b['strategy_name']='Supplemental $1 rollover, 2-leg parlay ('+suffix.replace('_',' ')+')'
    allbank.append(b)
W.dump(W.OUT/'ledger.json',allrows)
W.dump(W.OUT/'details.json',dict(bankroll=allbank))
import hashlib
W.dump(W.OUT/'verification.json',dict(preregistration_sha256=hashlib.sha256(W.PREP.read_bytes()).hexdigest(),
 max_game_date=max(v['max'] for v in W.CHECKS.values() if v['max']),
 rows_ge_2026_12_27=sum(v['rows_ge_2026_12_27'] for v in W.CHECKS.values())))
