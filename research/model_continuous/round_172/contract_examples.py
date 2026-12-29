#!/usr/bin/env python3
import datetime,json,pathlib,requests
p=pathlib.Path(__file__).resolve().parent
rows=json.load(open(p/'marginal_cohort.json')); out=[]
for series in sorted({x['series'] for x in rows}):
 t=next(x['ticker'] for x in rows if x['series']==series)
 url='https://api.elections.kalshi.com/trade-api/v2/markets/'+t
 r=requests.get(url,timeout=15);r.raise_for_status(); m=r.json()['market']
 out.append({'ticker':t,'url':url,'fields':{k:m.get(k) for k in ('title','yes_sub_title','rules_primary','rules_secondary','strike_type','floor_strike')}})
(p/'contract_examples.json').write_text(json.dumps({'captured_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'examples':out},indent=2)+'\n')
