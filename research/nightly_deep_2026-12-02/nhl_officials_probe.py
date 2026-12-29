"""Cache the limited free NHL API coverage probe; no mutations to source."""
import gzip,hashlib,json,time,datetime
from pathlib import Path
import requests
O=Path(__file__).resolve().parent
urls=['https://api-web.nhle.com/v1/score/2026-12-01']+['https://api-web.nhle.com/v1/gamecenter/2026020436/'+x for x in ('boxscore','landing','play-by-play')]
r=[]
for url in urls:
 resp=requests.get(url,timeout=20);resp.raise_for_status();raw=resp.content;name=url.rsplit('/',1)[-1];path=O/('nhl_probe_'+name+'.json.gz')
 with gzip.open(path,'wb') as f:f.write(raw)
 data=resp.json();r.append({'url':url,'retrieved_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'sha256':hashlib.sha256(raw).hexdigest(),'gameInfo_present':'gameInfo' in data,'keys':list(data)})
 time.sleep(.3)
(O/'nhl_probe_manifest.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
