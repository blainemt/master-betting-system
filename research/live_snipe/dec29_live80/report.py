import sys,json,glob,collections
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live80')
from execlive import *

t=fp.Transport(fp.default_req(),allow_writes=False,deadline=time.monotonic()+180)
report=[];lines=[]
ledger=collections.Counter()
for line in open(ROOT+'data/real_kalshi_combos.jsonl'):
 try:d=json.loads(line)
 except:continue
 if d.get('placed'):ledger[d.get('ticket')]+=1

for prefix,floor in [('D29_LIVE',.9),('D29_LIVE80',.8)]:
 for tier in (50,100,250,500,1000):
  label=f'{prefix}_{tier}X'
  rows=[json.load(open(f)) for f in sorted(glob.glob(ROOT+f'data/real_bets/2026-12-29_{label}*.json'))]
  rows=[d for d in rows if d.get('placed')]
  if not rows:
   lines.append(label+' UNFILLED');continue
  d=next(x for x in rows if x['ticket']==label)
  stake=sum(x['stake'] for x in rows);pay=sum(x['payout'] for x in rows)
  fee=sum(x['fee'] for x in rows)
  ls=d['legs'];st=stats(ls);checks=[];issues=[]
  for x in rows:
   s,b=t('GET',fp.TRADE+'/portfolio/fills?ticker='+x['ticker']+'&limit=100')
   ids={f['fill_id'] for f in x['fills']}
   matched=[f for f in (b or {}).get('fills',[]) if f['fill_id'] in ids]
   ms,mb=t('GET',fp.TRADE+'/markets/'+x['ticker'])
   actual={(z.get('market_ticker'),z.get('side')) for z in (((mb or {}).get('market') or {}).get('mve_selected_legs') or [])}
   wanted={(l['ticker'],l['side']) for l in x['legs']}
   contracts=sum(float(f['count_fp']) for f in matched)
   checks.append(dict(ticket=x['ticket'],fills_status=s,matched_fills=len(matched),expected_fills=len(ids),
                      contracts=contracts,legs_match=actual==wanted,ledger_count=ledger[x['ticket']]))
   if len(matched)!=len(ids) or abs(contracts-float(x['payout']))>1e-6 or actual!=wanted:
    issues.append('API verification discrepancy '+x['ticket'])
  players=collections.Counter();fallback=0;research=0;legtexts=[]
  for l in ls:
   a=float(l['side_ask']);p=l.get('model_p')
   if a<floor-1e-8:issues.append('price below floor '+l['ticker'])
   if p is None:
    if l.get('near_locked_fallback'):fallback+=1
    else:issues.append('missing model '+l['ticker'])
   elif p<floor-1e-8 or p<a-1e-8:issues.append(f'model check {l["ticker"]}: {p}/{a}')
   if '-26DEC29' not in l['event_ticker']:issues.append('not today '+l['ticker'])
   player=''
   if l.get('player'):
    players[norm(l['player'])]+=1
    if 'PROT' not in l['series']:issues.append('unprotected '+l['ticker'])
    if float(l.get('projected_minutes') or 0)<25:issues.append('minutes '+l['ticker'])
    if l.get('phase')=='live' and not l.get('on_floor'):issues.append('not on floor '+l['ticker'])
    player=f'; projected {float(l["projected_minutes"]):g} min, played {float(l.get("current_minutes") or 0):g}'
   if l.get('model_research_only'):research+=1
   model=f'{p*100:.1f}%' if p is not None else f'near-locked {float(l.get("live_p") or 0)*100:.1f}%'
   legtexts.append(f'- {l["sport"]}: {l.get("title") or l["ticker"]} [{l["game"].split(":",1)[-1]}] — ask {a*100:.1f}%, model {model} ({l.get("game_state","")}{player})')
  if any(n>1 for n in players.values()):issues.append('duplicate player')
  item=dict(ticket=label,stake=round(stake,4),fee=round(fee,4),payout=round(pay,4),
   multiplier_before_fees=round(pay/(stake-fee),3),multiplier_all_in=round(pay/stake,3),
   **st,fallback=fallback,research_model_legs=research,checks=checks,issues=issues,time=d['ts_pt'],legs=legtexts)
  report.append(item)
  lines.append('## '+label)
  lines.append(json.dumps({k:v for k,v in item.items() if k!='legs'}))
  lines.extend(legtexts);lines.append('')

bal={p:json.load(open(p)) for p in glob.glob('/workspace/master-betting/research/live_snipe/dec29_live*/balance_*.json')}
current=balance(t)
header=[f'Current cash: {current:.4f}',f'Recorded balances: {bal}','']
open(D+'report.md','w').write(chr(10).join(header+lines))
save(D+'report.json',dict(current=current,balances=bal,tickets=report))
print(header)
for x in report:print(json.dumps({k:v for k,v in x.items() if k!='legs'}))
