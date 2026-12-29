import json,gzip,collections,datetime,math
from pathlib import Path
base=Path(__file__).resolve().parents[2]; cache=base/'research/strategy_lab/exp43_cache'
series={'KXNBAPTS':('nba','PROP:player_points'),'KXNBAREB':('nba','PROP:player_rebounds'),'KXNBAAST':('nba','PROP:player_assists'),'KXNBA3PT':('nba','PROP:player_threes'),'KXNBAPRA':('nba','PROP:player_pra'),'KXNBASTL':('nba','PROP:player_steals'),'KXNBABLK':('nba','PROP:player_blocks'),'KXNHLPTS':('nhl','PROP:player_points'),'KXNHLAST':('nhl','PROP:player_assists'),'KXNHLGOAL':('nhl','PROP:player_goals'),'KXNHLSAVE':('nhl','PROP:goalie_saves')}
markets={m['ticker']:(lg,typ,m) for s,(lg,typ) in series.items() for m in json.load(open(cache/f'mk_{s}.json'))}
snaps=json.load(open(cache/'snapshots.json'))['snaps']; counts=collections.Counter(); rows=[]
for ticker,v in sorted(snaps.items()):
 if '-26NOV30' not in ticker: continue
 counts['snapshots']+=1
 if ticker not in markets: counts['missing market']+=1;continue
 lg,market,m=markets[ticker]; c=v['c']
 if not (v['T']-3600<=c['ts']<=v['T']) or c['bid'] is None or c['ask'] is None: counts['invalid quote']+=1;continue
 bid,ask=float(c['bid']),float(c['ask'])
 if not 0<bid<=ask<1: counts['invalid quote']+=1;continue
 if m['status'] not in ('settled','finalized'): counts['pending']+=1;continue
 if m['result'] not in ('yes','no'): counts['void/nonbinary']+=1;continue
 counts['binary markets']+=1
 for side,a in [('yes',ask),('no',round(1-bid,4))]:
  rows.append(dict(ticker=ticker,side=side,direction='More' if side=='yes' else 'Less',league=lg,market=market,market_type=None,ask=a,model_p=None,grade='win' if side==m['result'] else 'loss',actual=None,source='Exp 43 public S-2h candle substitute, not frozen',snapshot_end_ts=c['ts'],scheduled_start_ts=v['S']))
assert rows and len({(r['ticker'],r['side']) for r in rows})==len(rows)
out=base/'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-30/leg_grades_exp43_substitute_20261201.json.gz';out.parent.mkdir(parents=True,exist_ok=True)
with gzip.open(out,'xt') as f: json.dump(rows,f,separators=(',',':'))
print('counts',counts,'rows',len(rows))
for label,lo,hi in [('70-80',.7,.8),('80-90',.8,.9),('70-90',.7,.9),('all',0,1.01)]:
 rr=[r for r in rows if lo<=r['ask']<hi];w=sum(r['grade']=='win' for r in rr); print(label,len(rr),w,round(w/len(rr)*100,2) if rr else None,round(sum(r['ask'] for r in rr)/len(rr)*100,2) if rr else None)
