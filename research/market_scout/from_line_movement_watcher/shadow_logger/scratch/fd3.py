import json,urllib.request,collections,time
def g(u):
    r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'}),timeout=30); return json.load(r),dict(r.getheaders())
d=json.load(open('scratch/fd_nba_full.json'))['attachments']
ml=[m for m in d['markets'].values() if m['marketType']=='MONEY_LINE']
print([(m['eventId'],m['marketTime'],[r['runnerName'] for r in m['runners']]) for m in ml][:4])
eid=ml[0]['eventId']
for tab in ['','player-points','player-props']:
    try:
        x,h=g(f'https://sbapi.nj.sportsbook.fanduel.com/api/event-page?eventId={eid}&_ak=FhMFpcPWXMeyZxOx&timezone=America/New_York'+(f'&tab={tab}' if tab else ''))
        a=x['attachments']; print(tab,len(json.dumps(x)),len(a['markets']),h.get('Age'),h.get('Cache-Control'))
        print(collections.Counter(m['marketType'] for m in a['markets'].values()).most_common(6))
    except Exception as e: print(tab,e)
    time.sleep(1.5)
nhl,_=g('https://sbapi.nj.sportsbook.fanduel.com/api/content-managed-page?page=CUSTOM&customPageId=nhl&pbHorizontal=false&timezone=America/New_York&_ak=FhMFpcPWXMeyZxOx')
print(collections.Counter(m['marketType'] for m in nhl['attachments']['markets'].values()).most_common(8))
cb,_=g('https://sbapi.nj.sportsbook.fanduel.com/api/content-managed-page?page=CUSTOM&customPageId=ncaab&pbHorizontal=false&timezone=America/New_York&_ak=FhMFpcPWXMeyZxOx')
print(collections.Counter(m['marketType'] for m in cb['attachments']['markets'].values()).most_common(8))
