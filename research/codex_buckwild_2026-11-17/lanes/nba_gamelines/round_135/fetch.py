#!/usr/bin/env python3
"""Fetch only preregistered historical ESPN dates and matched game summaries."""
import base64,gzip,hashlib,json,subprocess,urllib.request,urllib.error
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from pathlib import Path
import pandas as pd
P=Path(__file__).resolve().parent; reg='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_135/PREREG.md'
assert subprocess.check_output(['git','show','af7c2b2ff:'+reg])==(P/'PREREG.md').read_bytes()
rows=json.loads((P.parent/'round_134/results.json').read_text())['rows'];assert len(rows)==9 and sum(x['reason']=='A' for x in rows)==7 and sum(x['reason']=='S' for x in rows)==2
p=pd.read_parquet(P.parents[4]/'research/quirky_edges/data/nba_games_pbp.parquet',columns=['game_id','season','date','home','away','max_period'],filters=[('season','in',[2024,2025])]);p['gid']=p.game_id.map(lambda x:str(int(x)).zfill(10));p=p[p.gid.isin([x['gid'] for x in rows])].set_index('gid');assert len(p)==9 and p.index.is_unique
TZ={'POR':'America/Los_Angeles','LAL':'America/Los_Angeles','LAC':'America/Los_Angeles','ATL':'America/New_York','NOP':'America/Chicago','UTA':'America/Denver','SAS':'America/Chicago','WAS':'America/New_York'}
def norm(x): return 'SAS' if x=='SAN' else x
receipts=[]
# reuse the already captured first receipt, without refetching
with gzip.open(P/'first_receipt.json.gz','rt') as f: receipts.extend(json.load(f))
def fetch(url):
 for r in receipts:
  if r['url']==url:return r
 r={'url':url,'started_utc':datetime.now(timezone.utc).isoformat()}
 for attempt in range(2):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'}),timeout=10) as f:
    b=f.read(2000001);r.update(status=f.status,headers={k:f.headers.get(k) for k in ('Date','Last-Modified','ETag','Content-Type') if f.headers.get(k)},sha256=hashlib.sha256(b).hexdigest(),body=base64.b64encode(b).decode())
   if len(b)>2000000:r['error']='response_too_large'
   break
  except urllib.error.HTTPError as e:
   r.update(status=e.code,error='HTTPError')
   if e.code!=429 and e.code<500:break
  except (urllib.error.URLError,TimeoutError,OSError) as e:r['error']=type(e).__name__
 r.update(attempts=attempt+1,finished_utc=datetime.now(timezone.utc).isoformat());receipts.append(r);return r
def doc(r):
 if r.get('status')!=200 or 'error' in r:return None
 try:return json.loads(base64.b64decode(r['body']))
 except (ValueError,KeyError):return None
out=[]
for x in rows:
 v=p.loc[x['gid']];date=x['date']; expected={'home':norm(v.home),'away':norm(v.away)};r={'gid':x['gid'],'date':date,'reason':x['reason'],'expected':expected,'max_period':int(v.max_period),'period_scores':x['period_scores'],'box_scores':x.get('box_scores')}
 u='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates='+date.replace('-','')+'&limit=200'; d=doc(fetch(u));matches=[]
 if d:
  for e in d.get('events',[]):
   try:
    comps=e['competitions'];assert len(comps)==1;c=comps[0];teams={q['homeAway']:norm(q['team']['abbreviation']) for q in c['competitors']};dt=datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(ZoneInfo(TZ[expected['home']])).date().isoformat()
    if teams==expected and dt==date and e['status']['type']['completed'] is True:matches.append((e,c))
   except (KeyError,ValueError,TypeError,AssertionError):continue
 r['scoreboard_matches']=len(matches)
 if len(matches)==1:
  e,c=matches[0];r['event_id']=str(e['id']);r['scoreboard_period']=e['status']['period'];r['scoreboard_final_scores']={q['homeAway']:q['score'] for q in c['competitors']};u='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event='+str(e['id']);s=doc(fetch(u));r['summary_retrieved']=s is not None
 else:r['summary_retrieved']=False
 out.append(r)
with gzip.open(P/'receipts.json.gz','wt') as f:json.dump(receipts,f,separators=(',',':'))
(P/'fetch_results.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({'scoreboards':len(rows),'mapped':sum('event_id' in x for x in out),'summary_retrieved':sum(x['summary_retrieved'] for x in out),'matches':[{k:x.get(k) for k in ('gid','scoreboard_matches','event_id','summary_retrieved')} for x in out]},indent=2))
