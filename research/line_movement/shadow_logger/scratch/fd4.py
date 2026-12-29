import json,urllib.request,collections,time
def g(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'}),timeout=30))
K='_ak=FhMFpcPWXMeyZxOx&timezone=America/New_York'
nhl=g(f'https://sbapi.nj.sportsbook.fanduel.com/api/content-managed-page?page=CUSTOM&customPageId=nhl&pbHorizontal=false&{K}')
ml=[m for m in nhl['attachments']['markets'].values() if m['marketType']=='MONEY_LINE']
eid=ml[0]['eventId']; print(eid,[r['runnerName'] for r in ml[0]['runners']])
x=g(f'https://sbapi.nj.sportsbook.fanduel.com/api/event-page?eventId={eid}&{K}')
def walk(o,p=''):
    if isinstance(o,dict):
        for k,v in o.items():
            if k in('tabs','layout','tabTitle','title','tabId','tab','slug','tabName'): print(p+'/'+k,json.dumps(v)[:300])
            walk(v,p+'/'+k)
    elif isinstance(o,list):
        for i in o[:30]: walk(i,p)
print([k for k in x.keys()])
walk({k:v for k,v in x.items() if k!='attachments'})
