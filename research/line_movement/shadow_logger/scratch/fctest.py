import json,os,urllib.request,time
key=os.environ.get('FIRECRAWL_API_KEY') or json.load(open(os.path.expanduser('~/.config/firecrawl-cli/credentials.json')))['apiKey']
url='https://sbapi.nj.sportsbook.fanduel.com/api/content-managed-page?page=CUSTOM&customPageId=nba&pbHorizontal=false&timezone=America/New_York&_ak=FhMFpcPWXMeyZxOx'
t=time.time()
req=urllib.request.Request('https://api.firecrawl.dev/v2/scrape',data=json.dumps({'url':url,'formats':['rawHtml'],'onlyMainContent':False,'maxAge':0}).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
r=json.load(urllib.request.urlopen(req,timeout=90))
d=r.get('data') or {}
raw=d.get('rawHtml') or ''
print(r.get('success'),len(raw),raw[:80].replace('\n',' '),round(time.time()-t,1),{k:v for k,v in (d.get('metadata') or {}).items() if k in('creditsUsed','statusCode','error')})
try:
    i=raw.find('{');j=raw.rfind('}');x=json.loads(raw[i:j+1]);print('json ok',list(x.get('attachments',{}).keys()))
except Exception as e: print('parse fail',e)
