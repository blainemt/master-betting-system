import json,urllib.request,collections,time
def g(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'}),timeout=30))
K='_ak=FhMFpcPWXMeyZxOx&timezone=America/New_York'
for tab in ['goals','points-assists','shots','goalies','points/assists']:
    try:
        x=g(f'https://sbapi.nj.sportsbook.fanduel.com/api/event-page?eventId=36400566&tab={tab}&{K}')
        mk=x['attachments']['markets']; print(tab,len(mk),collections.Counter(m['marketType'] for m in mk.values()).most_common(4))
    except Exception as e: print(tab,e)
    time.sleep(1)
m=[m for m in mk.values() if 'SHOT' in m['marketType'] or 'POINT' in m['marketType']][:1]
print(json.dumps(m)[:900])
