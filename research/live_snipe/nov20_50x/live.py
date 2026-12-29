import json, urllib.request as u
exec(open('/tmp/kq.py').read().split('import sys')[0])
P=json.load(open('pool.json'))
T=sorted({r['kalshi_ticker'] for r in P if r['kalshi_ticker'] and (r['hit_prob'] or 0)>=0.74})
M={}
for i in range(0,len(T),100):
    s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(T[i:i+100])+'&limit=100')
    for m in j.get('markets') or []: M[m['ticker']]=m
json.dump(M,open('live_markets.json','w'))
inj=json.load(u.urlopen(u.Request('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries',headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
json.dump(inj,open('espn_injuries_nba.json','w'))
print(len(T),len(M))
