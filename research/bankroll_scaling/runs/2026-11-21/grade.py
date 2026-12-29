import json,sys
sys.path.insert(0,'.')
from kenv import req
s,b=req('GET','/trade-api/v2/portfolio/balance'); print('bal',s,b)
ids=[json.loads(l) for l in open('/workspace/master-betting/data/real_kalshi_combos.jsonl') if l.strip()]
s,st=req('GET','/trade-api/v2/portfolio/settlements?limit=200')
S={x['ticker']:x for x in st.get('settlements',[])}
for r in ids[-12:]:
    t=r.get('market_ticker'); x=S.get(t)
    print(r['id'], r.get('stake'), r.get('multiplier'), t, x and (x.get('market_result'), x.get('revenue'), x.get('settled_time')))
s,p=req('GET','/trade-api/v2/portfolio/positions?limit=200&count_filter=position')
for m in p.get('market_positions',[]): print('OPEN',m['ticker'],m.get('position_fp') or m.get('position'),m.get('market_exposure_dollars'))
