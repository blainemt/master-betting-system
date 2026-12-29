exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,sys,math
from datetime import datetime,timezone,timedelta
ROOT='/workspace/master-betting'; sys.path.insert(0,ROOT); from engine import injury_gate as ig
now=datetime.now(timezone.utc); E=ig.load(now)
D=json.load(open(ROOT+'/research/live_snipe/oct30/combo_200x_draft.json'))['chosen']
P={r['ticker']:r for r in json.load(open(ROOT+'/research/loop_runs/preview_2026-10-30/preview_refresh_1145.json'))['all_list_a_rows']}
tk=[l['ticker'] for l in D['legs']]
s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(tk)+'&limit=100'); Q={m['ticker']:m for m in j['markets']}
ok=True; out=[]
for l in D['legs']:
    r=P[l['ticker']]; f=E.fields(r); m=Q[l['ticker']]
    ask=float(m['yes_ask_dollars'] if l['side']=='yes' else m['no_ask_dollars'])
    pre=datetime.fromisoformat(r['start_utc'])>now+timedelta(minutes=10)
    good=pre and f.get('injury_soft_ok') and not f.get('injury_blocked') and m['status']=='active'
    ok&=bool(good)
    out.append(dict(l,ask_now=ask)); print(l['player'],l['leg'],'model',l['model'],'ask',l['ask'],'->',ask,'status',f.get('injury_status'),'fresh',f.get('injury_feed_fresh'),'pregame',pre,m['status'],'OK' if good else 'FAIL')
pa=math.prod(x['ask_now'] for x in out); print('ALL_OK',ok,'posted',round(1/pa,1),'model',round(math.prod(x['model'] for x in out)*100,3),'%')
json.dump(out,open('legs_live.json','w'),indent=1)
