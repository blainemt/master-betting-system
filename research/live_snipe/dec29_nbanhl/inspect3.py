import json,collections
D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/'
p=json.load(open(D+'pool_markets.json'))
for s,ms in p.items():
 if not ms:continue
 m=ms[len(ms)//2]
 print('===',s,len(ms))
 print({k:v for k,v in m.items() if k not in ['custom_strike','price_ranges','settlement_sources'] and v not in [None,'',[]]})
print('===== verified')
v=json.load(open('/workspace/master-betting/research/live_snipe/dec29_retry/verified_legs.json'))
print(type(v).__name__,str(v)[:1500])
