from pathlib import Path
import ast
root=Path('/workspace/master-betting')
D=root/'research/live_snipe/dec29_live'
src=(root/'research/live_snipe/dec29_nbanhl/place.py').read_text()
tree=ast.parse(src)
funcs={n.name:ast.get_source_segment(src,n) for n in tree.body if isinstance(n,ast.FunctionDef)}

def rep(s,a,b):
 assert a in s,a
 return s.replace(a,b)

log=funcs['log']
log=log.replace('D29_NBANHL','D29_LIVE').replace('dec29_nbanhl','dec29_live')
log=rep(log,"Blaine requested $3 NBA/NHL ladder Dec 29; fill best available quote if capped.",
 "Blaine requested $2.50 live/today Dec 29 ladder; place best available quote with model-qualified legs.")
log=rep(log," save(ROOT+f'data/real_bets/2026-12-29_{label}.json',row)",
""" row.update(near_locked_fallback_count=sum(bool(l.get('near_locked_fallback')) for l in legs),
            live_legs=sum(l.get('phase')=='live' for l in legs),pregame_legs=sum(l.get('phase')=='pregame' for l in legs))
 save(ROOT+f'data/real_bets/2026-12-29_{label}.json',row)""")

acc=funcs['accept']
a=acc.index(" now=datetime.now(timezone.utc)")
b=acc.index(" before=balance(t)")
acc=acc[:a]+""" good,bad=refresh(t,legs)
 if bad:
  print('Final check rejected legs',bad,flush=True)
  return 'invalid'
 for l in good:
  if l['side_ask']<.90-1e-9 or '-26DEC29' not in l['event_ticker']:
   raise RuntimeError('Invalid leg '+l['ticker'])
  if l.get('model_p') is None:
   if not(l.get('near_locked_fallback') and l.get('phase')=='live' and not l.get('player')):
    raise RuntimeError('Missing model probability '+l['ticker'])
  elif l['model_p']<.90-1e-9 or l['model_p']<l['side_ask']-1e-9:
   raise RuntimeError('Model check failed '+l['ticker'])
  if l.get('player'):
   if 'PROT' not in l['series'] or float(l.get('projected_minutes') or 0)<25:
    raise RuntimeError('Player role check failed '+l['ticker'])
   if l.get('phase')=='live' and not l.get('on_floor'):
    raise RuntimeError('Player not on floor '+l['ticker'])
 rec['legs']=good
 s2,q2=t('GET',f'{fp.TRADE}/communications/rfqs/{rid}/quotes/{q["id"]}')
 if s2==200 and isinstance(q2,dict):
  current=q2.get('quote',q2)
  if isinstance(current,dict) and 'no_bid_dollars' in current:
   ci=quote_info(current)
   original=quote_info(q)
   if not ci or ci['yes']>original['yes']+1e-9:
    print('Quote changed or expired',ci,flush=True)
    return None
   q=current
"""+acc[b:]
acc=rep(acc,"prevspent+info['cost']+info['fee']>3.06","prevspent+info['cost']+info['fee']>2.53")

head="""import sys,json,time,os,glob,fcntl,math,collections
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live')
sys.path.insert(0,'/workspace/master-betting')
from execlive import *
from scripts.place_combo import append_combo_row

def existing(tier):
 base=f'D29_LIVE_{tier}X'
 out=[]
 for f in glob.glob(ROOT+'data/real_bets/2026-12-29_'+base+'*.json'):
  d=json.load(open(f))
  if (d.get('ticket')==base or str(d.get('ticket','')).startswith(base+'_TOPUP')) and d.get('placed'):
   out.append(d)
 return out
"""
(D/'place_base.py').write_text(head+chr(10)+chr(10)+log+chr(10)+chr(10)+acc+chr(10)+chr(10)+funcs['transport_get']+chr(10))
