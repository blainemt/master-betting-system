import sys,json,time
sys.path.insert(0,'research/live_snipe')
import fast_parlay_placer as P
t=P.Transport(P.default_req(), allow_writes=False, deadline=time.time()+120)
s,b=t("GET","%s/portfolio/balance"%P.TRADE); print('balance',s,json.dumps(b)[:200])
d=json.load(open('/tmp/d30am_live2.json'))
for r in d['rungs']:
    mt=r['market_ticker']
    s,f=t("GET","%s/portfolio/fills?ticker=%s&limit=50"%(P.TRADE,mt))
    s2,o=t("GET","%s/portfolio/orders?ticker=%s&limit=20"%(P.TRADE,mt))
    s3,p=t("GET","%s/portfolio/positions?ticker=%s"%(P.TRADE,mt))
    fills=(f or {}).get('fills',[]) if isinstance(f,dict) else []
    print(r['label'],mt,'fills',len(fills),json.dumps(fills)[:500],'| orders',json.dumps((o or {}).get('orders',[]) if isinstance(o,dict) else o)[:300],'| pos',json.dumps((p or {}).get('market_positions',[]) if isinstance(p,dict) else p)[:300])
