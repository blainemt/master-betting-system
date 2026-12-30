import json,collections
from datetime import datetime
from zoneinfo import ZoneInfo
D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/'
PT=ZoneInfo('America/Los_Angeles')
for sp in ['nba','nhl','ncaab']:
 d=json.load(open(D+'espn_'+sp+'.json'))
 c=collections.Counter()
 for e in d['events']:
  t=datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(PT)
  c[(e['status']['type']['state'],t.strftime('%m-%d %H:%M') if sp!='ncaab' else t.strftime('%m-%d %H'))]+=1
 print(sp,len(d['events']),sorted(c.items()))
for sp in ['nba','nhl']:
 d=json.load(open(D+'tr_'+sp+'.json'))
 print('TR',sp,list(d.keys()))
 tr=d.get('transactions',[])
 print(len(tr),tr[:2])
 recent=[x for x in tr if str(x.get('date',''))[:10]>='2026-12-22']
 print('recent',len(recent))
 for x in recent:
  desc=x.get('description','')
  if sp=='nba' or any(k in desc.lower() for k in ['trad','acquir','waiv','claim','sign']):
   print(x.get('date'),(x.get('team') or {}).get('abbreviation'),desc)
 i=json.load(open(D+'inj_'+sp+'.json'))
 print('INJ',sp,collections.Counter(j.get('status') for t in i.get('injuries',[]) for j in t.get('injuries',[])))
 x=i['injuries'][0]
 print(json.dumps(x)[:2000])
