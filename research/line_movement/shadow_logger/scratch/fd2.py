import json,collections
d=json.load(open('scratch/fd_nba_full.json'))['attachments']
ev=d['events']; mk=d['markets']
e=list(ev.values())[0]; print(json.dumps(e)[:300])
print(collections.Counter(m['marketType'] for m in mk.values()).most_common(25))
m=[m for m in mk.values() if m['marketType']=='MONEY_LINE'][0]; print(json.dumps(m)[:900])
