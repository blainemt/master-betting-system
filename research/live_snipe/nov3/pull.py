exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time
s,c=req('GET','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R')
col=c.get('multivariate_contract',c)
assoc={r['ticker']:r for r in col.get('associated_events',[])}
print('assoc',len(assoc))
ser=['KXNHLSOG','KXNHLPTS','KXNHLAST','KXNHLSAVES','KXNHLTOTAL','KXNHLGAME','KXNHLSPREAD','KXNHLTEAMTOTAL','KXNHLGOAL','KXNCAAFGAME','KXNCAAFSPREAD','KXNCAAFTOTAL','KXNCAAFTEAMTOTAL']
pref=sorted(set(k.split('-')[0] for k in assoc)); print([p for p in pref if 'NHL' in p or 'NCAAF' in p or 'CFB' in p])
out=[]
for sr in set(ser)|set(p for p in pref if 'NHL' in p or 'NCAAF' in p):
    cur=None
    while True:
        q=f'/trade-api/v2/markets?series_ticker={sr}&status=open&limit=1000'+(f'&cursor={cur}' if cur else '')
        st,j=req('GET',q)
        ms=j.get('markets',[])
        for m in ms:
            if '26NOV03' in m['event_ticker']:
                m['_elig']=m['event_ticker'] in assoc; m['_rules']={k:v for k,v in assoc.get(m['event_ticker'],{}).items() if k!='markets'}
                out.append(m)
        cur=j.get('cursor')
        if not cur or not ms: break
    print(sr,sum(1 for m in out if m['event_ticker'].startswith(sr+'-')))
json.dump(out,open('markets.json','w'))
json.dump(list(assoc.values()),open('assoc.json','w'))
