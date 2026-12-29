"""Plain GET only; shared raw cache; fail closed on robots errors/denials."""
import requests,pathlib,hashlib,json,time,urllib.parse,urllib.robotparser,fcntl
ROOT=pathlib.Path('/workspace/master-betting/data/raw/game_lines');ROOT.mkdir(parents=True,exist_ok=True)
UA='MBGameLinesResearch/1.0 (public historical sports research; Python requests)'
last=0

def raw(url):
 global last
 host=urllib.parse.urlsplit(url).netloc.lower()
 if any(x in host for x in ['draftkings','the-odds-api','odds-api']):raise ValueError('Forbidden provider')
 if host not in {'raw.githubusercontent.com','github.com','api.github.com','sports.core.api.espn.com','official.nba.com','www.nba.com','api-web.nhle.com'}:raise ValueError('Unreviewed host')
 with (ROOT/'request_spacing.lock').open('a+') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  stamp=ROOT/'last_get.txt'
  previous=float(stamp.read_text()) if stamp.exists() else 0
  time.sleep(max(0,1.1-(time.time()-previous)))
  try:r=requests.get(url,headers={'User-Agent':UA},timeout=40,allow_redirects=False)
  finally:stamp.write_text(str(time.time()))
 last=time.monotonic()
 key=hashlib.sha256(url.encode()).hexdigest();p=ROOT/(key+'.raw');p.write_bytes(r.content)
 m={'url':url,'fetched_at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'sha256':hashlib.sha256(r.content).hexdigest(),'status':r.status_code,'location':r.headers.get('Location'),'file':p.name};(ROOT/(key+'.meta.json')).write_text(json.dumps(m,indent=2));return r,m

def get(url):
 host=urllib.parse.urlsplit(url).netloc;rf=ROOT/('robots_'+host+'.json')
 if rf.exists():d=json.loads(rf.read_text())
 else:
  r,m=raw('https://'+host+'/robots.txt');d={'meta':m,'text':r.text};rf.write_text(json.dumps(d,indent=2))
 status=d['meta']['status'];rp=urllib.robotparser.RobotFileParser();rp.parse(d['text'].splitlines())
 allowed=status in (404,410) or (status==200 and rp.can_fetch(UA,url))
 if not allowed:return None,{'url':url,'robots_status':f'denied_or_unavailable_{status}'}
 key=hashlib.sha256(url.encode()).hexdigest();mp=ROOT/(key+'.meta.json')
 if mp.exists():m=json.loads(mp.read_text());b=(ROOT/m['file']).read_bytes()
 else:
  r,m=raw(url);b=r.content
 m['robots_status']=f'allowed_{status}';return b,m

if __name__=='__main__':
 import sys
 for u in sys.argv[1:]:
  try:
   b,m=get(u);print(json.dumps({k:v for k,v in m.items() if k!='sha256'}));
  except Exception as e:print(type(e).__name__)
