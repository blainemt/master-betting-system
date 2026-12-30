import sys,json,time,os,glob,fcntl,math
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
sys.path.insert(0,'/workspace/master-betting')
from execpm import *
import check_account as ca
from scripts.place_combo import append_combo_row

def existing(tier):
 base=f'D29_NBANHL_{tier}X'
 out=[]
 for f in glob.glob(ROOT+'data/real_bets/2026-12-29_'+base+'*.json'):
  d=json.load(open(f))
  if d.get('ticket')==base or str(d.get('ticket','')).startswith(base+'_TOPUP'):
   if d.get('placed'):out.append(d)
 return out

def duplicate_guard(tier,topup=False):
 acc=ca.check()
 known=set()
 with open(ROOT+'data/real_kalshi_combos.jsonl') as f:
  for line in f:
   try:d=json.loads(line)
   except:continue
   if d.get('order_id'):known.add(d['order_id'])
   for x in d.get('fills') or []:
    if isinstance(x,dict) and x.get('order_id'):known.add(x['order_id'])
 unknown=[x for x in acc['fills']+acc['orders'] if x.get('order_id') not in known]
 if unknown:
  raise RuntimeError('Unlogged afternoon Kalshi activity; inspect before placing: '+json.dumps([{k:x.get(k) for k in ['ticker','order_id','status','created_time']} for x in unknown]))
 if not topup:
  base=f'D29_NBANHL_{tier}X'
  with open(ROOT+'data/real_kalshi_combos.jsonl') as f:
   for line in f:
    try:d=json.loads(line)
    except:continue
    if d.get('ticket')==base and d.get('placed'):
     raise RuntimeError('Tier already placed: '+base)
 return acc

def injury_bad(legs):
 bad=[]
 names=[l for l in legs if l.get('player')]
 if not names:return bad
 for sp in sorted(set(l['sport'] for l in names)):
  p={'NBA':'basketball/nba','NHL':'hockey/nhl'}[sp]
  r=requests.get(f'https://site.api.espn.com/apis/site/v2/sports/{p}/injuries',timeout=20);r.raise_for_status()
  inj={}
  for team in r.json().get('injuries',[]):
   for i in team.get('injuries',[]):
    st=str(i.get('status') or '')
    if re.search(r'out|doubtful|questionable|day.to.day|game.time|gtd|dtd|injured reserve|suspend',st,re.I):
     inj[norm((i.get('athlete') or {}).get('displayName'))]=st
  for l in names:
   if l['sport']==sp and norm(l['player']) in inj:bad.append(dict(ticker=l['ticker'],reason='injury '+inj[norm(l['player'])]))
 return bad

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
  prot_legs=sum('PROT' in l['series'] for l in legs),placer='research/live_snipe/dec29_nbanhl/place.py',
  ticker=mt,market_ticker=mt,target_multiple=float(tier),requested_stake=rec['stake'],
  stake=allin,all_in=allin,allin=allin,fee=round(fee,6),contracts=contracts,payout=contracts,
  balance_before=str(before),balance_after=str(after),posted_mult=st['posted'],
  fill_multiple=round(1/quote_info(q)['yes'],4) if quote_info(q) else None,
  filled_mult=round(contracts/cost,4) if cost else None,
  decision='PLACED',placed=True,live=True,rfq_id=rec['rfq']['rfq_id'],order_id=fills[0]['order_id'],
  api_check=dict(fills=len(fills),combo_legs=len(selected),legs_match=actual==wanted,positions_status=s),
  n_legs=len(legs),min_leg_price=st['min'],avg_leg_price=st['avg'],model_floor=.90,
  ts_pt=datetime.now(PT).isoformat(),legs=legs,order=orders[0] if orders else None,fills=fills,
  side_ask=[l['side_ask'] for l in legs],under_target=(contracts/cost<tier if cost else None),
  chosen_quote=q,positions=pos)
 if '_TOPUP' in label:row['topup_of']=f'D29_NBANHL_{tier}X'
 if row['under_target']:
  row.update(allow_under_target=True,allow_under_target_reason='Blaine requested $3 NBA/NHL ladder Dec 29; fill best available quote if capped.')
 save(ROOT+f'data/real_bets/2026-12-29_{label}.json',row)
 append_combo_row(row,ticket_id=label,placer=row['placer'])
 print('FILLED',json.dumps({k:row[k] for k in ['ticket','stake','fee','payout','filled_mult','n_legs','min_leg_price','avg_leg_price','balance_before','balance_after','api_check']}),flush=True)
 return row

def accept(tier,label,rec,q):
 t=transport();rid=rec['rfq']['rfq_id'];mt=rec['rfq']['market_ticker']
 legs=rec['legs']
 # GB-198 mandatory shared model gate (fresh model_p >= floor and >= side_ask, minutes/role, injury, trade)
 sys.path.insert(0,'/workspace/master-betting')
 from research.live_snipe.mandatory_model_gate import require_all_legs
 require_all_legs(legs, floor=float(globals().get('MODEL_GATE_FLOOR', 0.90)), ticket=label, path=__file__, allow_trade_refresh=True)
 s,b=t('GET',fp.TRADE+'/markets/'+mt)
 selected=((b or {}).get('market') or {}).get('mve_selected_legs') or []
 for _ in range(5):
  if selected:break
  time.sleep(1)
  s,b=t('GET',fp.TRADE+'/markets/'+mt)
  selected=((b or {}).get('market') or {}).get('mve_selected_legs') or []
 if {(x.get('market_ticker'),x.get('side')) for x in selected}!={(l['ticker'],l['side']) for l in legs}:
  raise RuntimeError('Combo market legs do not match requested legs')
 now=datetime.now(timezone.utc)
 for l in legs:
  if l['sport'] not in ('NBA','NHL') or not l['ticker'].startswith(('KXNBA','KXNHL')):
   raise RuntimeError('Non NBA/NHL leg '+l['ticker'])
  if l['side_ask']<.90-1e-9 or dt(l['start_utc'])<=now:raise RuntimeError('Invalid leg '+l['ticker'])
 before=balance(t)
 prevspent=sum(float(x['stake']) for x in existing(tier))
 info=quote_info(q)
 if not info:raise RuntimeError('No valid quote')
 if prevspent+info['cost']+info['fee']>3.06:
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

def topup_quote(prev,stake):
 t=transport()
 good,bad=refresh(t,prev['legs'])
 ib=injury_bad(good)
 if bad or ib:
  print('Skipping topup; legs changed',bad,ib,flush=True);return None
 s,rid,b=rq.create_rfq(t,prev['ticker'],stake)
 if s not in (200,201) or not rid:
  print('topup rfq failed',s,b,flush=True);return None
 qs=rq.poll_quotes(t,rid,wait_s=7,user_id=fp.OUR_USER_ID)
 rec=dict(label=prev['ticket'],stake=stake,legs=good,rfq=dict(rfq_id=rid,market_ticker=prev['ticker'],quotes=qs),quoted_at=time.time())
 print('topup quotes',[i for i,q in ranked(qs)][:6],flush=True)
 return rec

def main():
 tier=int(sys.argv[1]);mode=sys.argv[2] if len(sys.argv)>2 else 'target'
 label=f'D29_NBANHL_{tier}X'
 lock=open('/workspace/master-betting/data/afternoon_ladder_2026-12-29.lock','a')
 fcntl.flock(lock,fcntl.LOCK_EX)
 for p in glob.glob(D+'pending_*.json'):
  d=json.load(open(p))
  if d['state'] in ('accepting','accepted_unverified'):raise RuntimeError('Unresolved pending acceptance '+p)
 duplicate_guard(tier)
 rec=json.load(open(D+f'latest_{tier}X.json'))
 best=choose(rec['rfq'].get('quotes'),3)
 if not best or time.time()-rec['quoted_at']>20:
  if best:rq.delete_rfq(transport(),rec['rfq'].get('rfq_id'))
  rec=ask_quote(tier,rec['legs'],3)
  best=choose(rec['rfq'].get('quotes'),3)
 ib=injury_bad(rec['legs'])
 if ib:
  raise RuntimeError('New injuries; rebuild required: '+json.dumps(ib))
 if not best:raise RuntimeError('No quote')
 if rec.get('bad'):raise RuntimeError('Legs changed during refresh; reassess quote before placing')
 info,q=best
 if info['mult']<tier and mode!='best':
  print('NOT PLACED: below target',info,flush=True);return
 row=accept(tier,label,rec,q)
 if not row:
  print('Retrying failed acceptance with new RFQ',flush=True)
  rec=ask_quote(tier,rec['legs'],3);best=choose(rec['rfq'].get('quotes'),3)
  if not best or rec.get('bad'):raise RuntimeError('Retry quote unavailable or changed')
  if best[0]['mult']<tier and mode!='best':raise RuntimeError('Retry below target')
  row=accept(tier,label,rec,best[1])
 if not row:raise RuntimeError('Ticket not filled')
 for n in range(1,5):
  spent=sum(float(x['stake']) for x in existing(tier))
  remaining=round(3-spent,4)
  if remaining<.12:break
  tr=topup_quote(row,max(.01,round(remaining/1.07,2)))
  if not tr:break
  rr=ranked(tr['rfq']['quotes'])
  fits=[z for z in rr if z[0]['cost']+z[0]['fee']<=remaining+.005]
  # Avoid topping up at a materially worse payout than the original fill.
  base_mult=row['filled_mult']
  reasonable=[z for z in fits if z[0]['mult']>=min(tier,base_mult)*.85]
  if not reasonable:
   print('No reasonable topup quote',flush=True)
   rq.delete_rfq(transport(),tr['rfq']['rfq_id'])
   if fits:break
   continue
  z=reasonable[0]
  got=accept(tier,label+f'_TOPUP{n}',tr,z[1])
  if not got:break
 rows=existing(tier)
 stake=sum(x['stake'] for x in rows);pay=sum(x['payout'] for x in rows)
 print('TOTAL',label,json.dumps(dict(stake=round(stake,4),payout=round(pay,2),multiplier=round(pay/stake,2),**stats(rows[0]['legs']))),flush=True)

if __name__=='__main__':main()
