
import json,collections
D=json.load(open('/tmp/ms_h14.json')); M=D['M']; LG=D['LG']
aff=[]
for t,m in M.items():
    sel=m.get('mve_selected_legs') or []
    sc=[L for L in sel if LG.get(L['market_ticker'],{}).get('result')=='scalar' or LG.get(L['market_ticker'],{}).get('status') in ('voided','cancelled','inactive')]
    if not sc: continue
    others=[L for L in sel if L not in sc]
    def hit(L):
        r=LG.get(L['market_ticker'],{}).get('result'); s=L.get('side','yes')
        return None if r not in ('yes','no') else (r==s)
    oh=[hit(L) for L in others]
    aff.append(dict(t=t,status=m['status'],result=m['result'],exp=m.get('expiration_value'),last=m.get('last_price_dollars'),n=len(sel),miss_allowed=m.get('allowed_leg_misses'),
      scalar=[(L['market_ticker'],L.get('side'),LG[L['market_ticker']].get('expiration_value'),LG[L['market_ticker']].get('status')) for L in sc],
      others_all_hit=all(x is True for x in oh), others_missed=sum(1 for x in oh if x is False), others_pending=sum(1 for x in oh if x is None)))
print('affected',len(aff))
for a in aff: print(json.dumps(a)[:700])
sc=[m for m in M.values() if m['result']=='scalar']
for m in sc: print('SCALAR COMBO',m['ticker'],m.get('expiration_value'),m.get('settlement_value_dollars'))
r=next(iter(M.values()))
print('RULES1',r.get('rules_primary')[:1500]); print('RULES2',(r.get('rules_secondary') or '')[:2500])
ls=next(v for v in LG.values() if v.get('result')=='scalar'); print('LEG scalar sample', {k:ls.get(k) for k in ('ticker','expiration_value','settlement_value_dollars','rules_secondary')}.__repr__()[:1200])
