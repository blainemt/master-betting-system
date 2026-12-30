import sys,json,glob
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
import place as p
import check_account as ca
from execpm import *
acc=ca.check()
t=transport()
pos=ca.pages('/portfolio/positions','market_positions','?limit=200&count_filter=position')
positions={x['ticker']:x for x in pos}
ledger=[]
for line in open(ROOT+'data/real_kalshi_combos.jsonl'):
 try:d=json.loads(line)
 except:continue
 if str(d.get('ticket','')).startswith('D29_PM_'):ledger.append(d)
summary=[];allids=set()
for tier in [50,100,250,500,1000]:
 rows=p.existing(tier);base=next(x for x in rows if x['ticket']==f'D29_PM_{tier}X')
 ls=base['legs'];mt=base['ticker']
 live=[f for f in acc['fills'] if f.get('ticker',f.get('market_ticker'))==mt]
 contracts=sum(float(f['count_fp']) for f in live)
 price=sum(float(f['count_fp'])*float(f['yes_price_dollars']) for f in live)
 cost=price+sum(float(f.get('fee_cost') or 0) for f in live)
 allids|={f['fill_id'] for f in live}
 players=[norm(l['player']) for l in ls if l.get('player')]
 s,b=t('GET',fp.TRADE+'/markets/'+mt)
 selected=((b or {}).get('market') or {}).get('mve_selected_legs') or []
 out=dict(ticket=base['ticket'],stake=round(cost,4),payout=round(contracts,2),all_in_multiple=round(contracts/cost,2),
 before_fee_multiple=round(contracts/price,2),**stats(ls),fills=len(live),
 position=positions.get(mt,{}).get('position_fp'),
 legs_match={(x['market_ticker'],x['side']) for x in selected}=={(l['ticker'],l['side']) for l in ls},
 unique_players=len(players)==len(set(players)),
 unprotected=[l['ticker'] for l in ls if l.get('player') and 'PROT' not in l['series']],
 pre_start_all=all(dt(l['start_utc'])>dt(base['ts_pt']) for l in ls))
 summary.append(out);print(json.dumps(out))
result=dict(cash_before=json.load(open(D+'account_before.json'))['balance']['balance_dollars'],cash_after=acc['balance']['balance_dollars'],
 total_stake=round(sum(x['stake'] for x in summary),4),total_payout=round(sum(x['payout'] for x in summary),2),
 live_fills=len(acc['fills']),matched_fills=len(allids),ledger_rows=len(ledger),resting=len(acc['resting']),tickets=summary,checked_at=datetime.now(PT).isoformat())
save(D+'final_summary.json',result)
print(json.dumps({k:v for k,v in result.items() if k!='tickets'}))
