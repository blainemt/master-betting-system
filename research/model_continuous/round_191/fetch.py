#!/usr/bin/env python3
import concurrent.futures, hashlib, json, time, urllib.request
from pathlib import Path
D=Path(__file__).resolve().parent
src=json.loads((D.parent/'round_189/cohort.json').read_text())
ids=sorted({r['box_features']['home']['meeting_id'] for rows in src.values() for r in rows if r['h']})
def compact(p):
 return {'id':p.get('id'),'period':p.get('period',{}).get('number'),'clock':p.get('clock',{}).get('displayValue'),'type':p.get('type',{}).get('text'),'shooting':p.get('shootingPlay',False),'scoring':p.get('scoringPlay',False),'team':str(p.get('team',{}).get('id','')),'participants':[str(a.get('athlete',{}).get('id','')) for a in p.get('participants',[])], 'text':p.get('text','')}
def fetch(gid):
 url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event='+gid
 for attempt in range(2):
  try:
   req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 research paper diagnostic'})
   with urllib.request.urlopen(req,timeout=12) as f:raw=f.read()
   d=json.loads(raw);head=d.get('header',{}); comps=head.get('competitions',[]); teams=[str(c['id']) for c in comps[0]['competitors']] if comps else [];plays=d.get('plays',[])
   shots=[compact(p) for p in plays if p.get('shootingPlay',False) and not p.get('scoringPlay',False) and 'miss' in p.get('text','').lower()]
   blocks=[{'previous':compact(plays[i-1]) if i else None,'block':compact(p)} for i,p in enumerate(plays) if p.get('type',{}).get('text')=='Block Shot']
   return gid,{'url':url,'sha256_response':hashlib.sha256(raw).hexdigest(),'header_id':str(head.get('id','')),'teams':teams,'play_count':len(plays),'shots':shots,'blocks':blocks}
  except Exception as e:
   err=type(e).__name__+': '+str(e)
   if attempt==0:time.sleep(.5)
 return gid,{'error':err,'url':url}
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:out=dict(ex.map(fetch,ids))
(D/'prior_shots.json').write_text(json.dumps(out,sort_keys=True,separators=(',',':'))+'\n')
print(json.dumps({'requested':len(ids),'ok':sum('error' not in x for x in out.values()),'errors':{k:v['error'] for k,v in out.items() if 'error' in v}},indent=2))
