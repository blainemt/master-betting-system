#!/usr/bin/env python3
"""One retry of the recorded timeout; no parallel workers."""
import datetime,gzip,json,pathlib,time,urllib.request,urllib.error
O=pathlib.Path(__file__).resolve().parent;gid='2023020947';dest=O/'nhl_pbp_cache'/(gid+'.json.gz');start=datetime.datetime.now(datetime.timezone.utc)
req=urllib.request.Request(f'https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play',headers={'User-Agent':'MasterBettingResearch/1.0 (noncommercial sports analysis; rate limited)'})
try:
 with urllib.request.urlopen(req,timeout=20) as response:d=json.load(response)
 if d.get('gameState') not in ('OFF','FINAL'):raise ValueError('not final')
 plays=[]
 for p in d.get('plays',[]):
  if p.get('periodDescriptor',{}).get('number',0)>3:continue
  v=p.get('details') or {};plays.append({'period':p.get('periodDescriptor',{}).get('number'),'time':p.get('timeInPeriod'),'situationCode':p.get('situationCode'),'type':p.get('typeDescKey'),'owner':v.get('eventOwnerTeamId'),'homeScore':v.get('homeScore'),'awayScore':v.get('awayScore'),'sortOrder':p.get('sortOrder')})
 out={k:d.get(k) for k in ('id','season','gameType','gameDate','startTimeUTC','gameState','homeTeam','awayTeam')};out['plays']=plays
 with gzip.open(dest,'xt',encoding='utf-8',compresslevel=6) as f:json.dump(out,f,separators=(',',':'))
 result={'id':gid,'status':'saved','observed_at_utc':start.isoformat()}
except urllib.error.HTTPError as e:result={'id':gid,'status':'error','http':e.code,'stop':e.code in (403,429),'observed_at_utc':start.isoformat()}
except Exception as e:result={'id':gid,'status':'error','error':type(e).__name__,'observed_at_utc':start.isoformat()}
(O/'nhl_retry_manifest.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
