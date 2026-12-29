
import json,re,urllib.request,time,collections
txt=open('data/real_kalshi_combos.jsonl').read()+open('research/bankroll_scaling/safe_leg_requote_log.jsonl').read()
mves=sorted(set(re.findall(r'KXMVE[A-Z]*-[A-Z0-9]+-[A-Z0-9]+',txt)))
print('mve tickers',len(mves))
def get(ts):
    out={}
    for i in range(0,len(ts),100):
        url='https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers='+','.join(ts[i:i+100])
        for a in range(3):
            try: d=json.load(urllib.request.urlopen(url,timeout=40)); break
            except Exception as e: time.sleep(2); d={'markets':[]}
        for m in d.get('markets',[]): out[m['ticker']]=m
    return out
M=get(mves); print('fetched',len(M))
print(collections.Counter((m.get('status'),m.get('result')) for m in M.values()).most_common(6))
ex=next(iter(M.values())); print(sorted(ex.keys()))
legs=set()
for m in M.values():
    for L in m.get('mve_selected_legs') or []: legs.add(L.get('market_ticker'))
legs=sorted(x for x in legs if x); print('legs',len(legs))
LG=get(legs); print('legs fetched',len(LG))
print(collections.Counter((m.get('status'),m.get('result')) for m in LG.values()).most_common(8))
json.dump({'M':M,'LG':LG},open('/tmp/ms_h14.json','w'))
