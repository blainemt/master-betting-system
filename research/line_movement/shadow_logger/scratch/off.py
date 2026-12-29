import json,urllib.request,csv
B='https://api.elections.kalshi.com/trade-api/v2'
tips={}
for x in csv.DictReader(open('../clv/clv_ledger.csv')):
    if x['platform']=='kalshi' and x['event_key'].startswith('KX') and x['tip_utc'].startswith(('2026-12-08T2','2026-12-09')):
        tips[x['event_key']]=x['tip_utc']
ks=list(tips)[:100]
d=json.load(urllib.request.urlopen(B+'/markets?tickers='+','.join(ks),timeout=30))
print(len(ks),len(d['markets']))
seen=set()
for m in d['markets']:
    k=m['ticker'].split('-')[0]
    if k in seen: continue
    seen.add(k); print(k,tips[m['ticker']],m['expected_expiration_time'],m['occurrence_datetime'],m['close_time'],m['status'])
