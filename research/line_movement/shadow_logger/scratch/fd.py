import json,urllib.request,collections,time
def g(u):
    r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'}),timeout=30); return json.load(r),dict(r.getheaders())
for p in ['nba','nhl','ncaab','ncaab-basketball','college-basketball']:
    try:
        d,h=g(f'https://sbapi.nj.sportsbook.fanduel.com/api/content-managed-page?page=CUSTOM&customPageId={p}&pbHorizontal=false&timezone=America/New_York&_ak=FhMFpcPWXMeyZxOx')
        a=d.get('attachments',{}); print(p,len(json.dumps(d)),{k:len(v) for k,v in a.items()},h.get('Age'))
        if p=='nba':
            json.dump(d,open('scratch/fd_nba_full.json','w'))
    except Exception as e: print(p,e)
    time.sleep(1.5)
