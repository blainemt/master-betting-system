import sys,json,time,os,glob,fcntl,math,collections
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live80')
sys.path.insert(0,'/workspace/master-betting')
from execlive import *
from scripts.place_combo import append_combo_row

def existing(tier):
 base=f'D29_LIVE80_{tier}X'
 out=[]
 for f in glob.glob(ROOT+'data/real_bets/2026-12-29_'+base+'*.json'):
  d=json.load(open(f))
  if (d.get('ticket')==base or str(d.get('ticket','')).startswith(base+'_TOPUP')) and d.get('placed'):
   out.append(d)
 return out


def log(tier,label,rec,q,fills,orders,before,after,accepted):
 legs=rec['legs'];mt=rec['rfq']['market_ticker']
 contracts=sum(float(f['count_fp']) for f in fills)
 cost=sum(float(f['count_fp'])*float(f['yes_price_dollars']) for f in fills)
 fee=sum(float(f.get('fee_cost') or 0) for f in fills)
 allin=round(cost+fee,4);st=stats(legs)
 t=transport()
 s,b=t('GET',fp.TRADE+'/markets/'+mt)
 selected=((b or {}).get('market') or {}).get('mve_selected_legs') or []
 actual={(x.get('market_ticker'),x.get('side')) for x in selected}
 wanted={(l['ticker'],l['side']) for l in legs}
 if actual!=wanted:print('WARNING combo verification mismatch',len(actual),len(wanted),flush=True)
 s,pos=t('GET',fp.TRADE+'/portfolio/positions?ticker='+mt)
 row=dict(event='combo_fill',ticket=label,ticket_id=label,tag=label,slate_date='2026-12-29',
  protected_picks=all('PROT' in l['series'] for l in legs if l.get('player')),
  prot_legs=sum('PROT' in l['series'] for l in legs),placer='research/live_snipe/dec29_live80/runlive.py',
  ticker=mt,market_ticker=mt,target_multiple=float(tier),requested_stake=rec['stake'],
  stake=allin,all_in=allin,allin=allin,fee=round(fee,6),contracts=contracts,payout=contracts,
  balance_before=str(before),balance_after=str(after),posted_mult=st['posted'],
  fill_multiple=round(1/quote_info(q)['yes'],4) if quote_info(q) else None,
  filled_mult=round(contracts/cost,4) if cost else None,
  decision='PLACED',placed=True,live=True,rfq_id=rec['rfq']['rfq_id'],order_id=fills[0]['order_id'],
  api_check=dict(fills=len(fills),combo_legs=len(selected),legs_match=actual==wanted,positions_status=s),
  n_legs=len(legs),min_leg_price=st['min'],avg_leg_price=st['avg'],model_floor=.80,
  ts_pt=datetime.now(PT).isoformat(),legs=legs,order=orders[0] if orders else None,fills=fills,
  side_ask=[l['side_ask'] for l in legs],under_target=(contracts/cost<tier if cost else None),
  chosen_quote=q,positions=pos)
 if '_TOPUP' in label:row['topup_of']=f'D29_LIVE80_{tier}X'
 if row['under_target']:
  row.update(allow_under_target=True,allow_under_target_reason='Blaine requested $2.00 live/today 80% Dec 29 ladder; place best available quote with model-qualified legs.')
 row.update(near_locked_fallback_count=sum(bool(l.get('near_locked_fallback')) for l in legs),
            live_legs=sum(l.get('phase')=='live' for l in legs),pregame_legs=sum(l.get('phase')=='pregame' for l in legs))
 save(ROOT+f'data/real_bets/2026-12-29_{label}.json',row)
 append_combo_row(row,ticket_id=label,placer=row['placer'])
 print('FILLED',json.dumps({k:row[k] for k in ['ticket','stake','fee','payout','filled_mult','n_legs','min_leg_price','avg_leg_price','balance_before','balance_after','api_check']}),flush=True)
 return row

def accept(tier,label,rec,q):
 t=transport();rid=rec['rfq']['rfq_id'];mt=rec['rfq']['market_ticker']
 legs=rec['legs']
 s,b=t('GET',fp.TRADE+'/markets/'+mt)
 selected=((b or {}).get('market') or {}).get('mve_selected_legs') or []
 for _ in range(5):
  if selected:break
  time.sleep(1)
  s,b=t('GET',fp.TRADE+'/markets/'+mt)
  selected=((b or {}).get('market') or {}).get('mve_selected_legs') or []
 if {(x.get('market_ticker'),x.get('side')) for x in selected}!={(l['ticker'],l['side']) for l in legs}:
  raise RuntimeError('Combo market legs do not match requested legs')
 good,bad=refresh(t,[dict(l,_final_check=True) for l in legs])
 if bad:
  print('Final check rejected legs',bad,flush=True)
  return 'invalid'
 for l in good:
  if l['side_ask']<.80-1e-9 or '-26DEC29' not in l['event_ticker']:
   raise RuntimeError('Invalid leg '+l['ticker'])
  if l.get('model_p') is None:
   if not(l.get('near_locked_fallback') and l.get('phase')=='live' and not l.get('player')):
    raise RuntimeError('Missing model probability '+l['ticker'])
  elif l['model_p']<.80-1e-9 or l['model_p']<l['side_ask']-1e-9:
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
 before=balance(t)
 prevspent=sum(float(x['stake']) for x in existing(tier))
 info=quote_info(q)
 if not info:raise RuntimeError('No valid quote')
 if prevspent+info['cost']+info['fee']>fp.default_ticket_stake()+.06:
  raise RuntimeError(f'Quote would exceed ticket budget: previous {prevspent}, quote {info}')
 if before<info['cost']+info['fee']:raise RuntimeError('Insufficient balance')
 s,old=t('GET',fp.TRADE+'/portfolio/fills?ticker='+mt+'&limit=100')
 if s!=200:raise RuntimeError('Could not read previous fills')
 oldids={f['fill_id'] for f in old.get('fills',[])}
 pending=dict(label=label,rfq_id=rid,quote_id=q['id'],market_ticker=mt,time=time.time(),state='accepting')
 save(D+f'pending_{label}.json',pending)
 s,b=t('PUT',f'{fp.TRADE}/communications/rfqs/{rid}/quotes/{q["id"]}/accept',{'accepted_side':'no'})
 print('accept',label,s,str(b)[:300],flush=True)
 fills=[]
 for i in range(10 if s in (200,201,204) else 3):
  time.sleep(1.2)
  fs,fb=transport_get(t,fp.TRADE+'/portfolio/fills?ticker='+mt+'&limit=100')
  fills=[f for f in (fb.get('fills') or []) if f['fill_id'] not in oldids]
  if fills:break
 if not fills:
  pending.update(state='unfilled' if s not in (200,201,204) else 'accepted_unverified',accept_status=s,body=b)
  save(D+f'pending_{label}.json',pending)
  if s in (200,201,204):raise RuntimeError('Accepted quote but fill not verified; stop to avoid duplicate')
  return None
 os_,ob=t('GET',fp.TRADE+'/portfolio/orders?ticker='+mt+'&limit=50')
 orders=[o for o in (ob.get('orders') or []) if o.get('order_id') in {f.get('order_id') for f in fills}]
 after=balance(t)
 row=log(tier,label,rec,q,fills,orders,before,after,s)
 pending.update(state='filled',order_id=row['order_id']);save(D+f'pending_{label}.json',pending)
 return row

def transport_get(t,p):
 for i in range(4):
  s,b=t('GET',p)
  if s==429:time.sleep(1+i);continue
  return s,b
 raise RuntimeError('GET failed')
