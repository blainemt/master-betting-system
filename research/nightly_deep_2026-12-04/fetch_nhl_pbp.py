#!/usr/bin/env python3
"""One-worker, bounded NHL official PBP fetch; no live sources are modified."""
import gzip,json,time,urllib.request,urllib.error,datetime,pathlib,sys
O=pathlib.Path(__file__).resolve().parent
C=O/'nhl_pbp_cache';C.mkdir(exist_ok=True)
start=time.monotonic();started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat();last=0;counts={};errors=[] # resume with <=65 minutes remaining from the original 75-minute budget
for season in (2025,2026,2024,2023):
 counts[str(season)]={'saved':0,'existing':0,'http404':0,'other':0,'nonfinal':0}
 missing=0;nonfinal_run=0
 for num in range(1,1401):
  if time.monotonic()-start>=65*60:break
  gid=f'{season}02{num:04d}';path=C/(gid+'.json.gz')
  if path.exists():counts[str(season)]['existing']+=1;continue
  delay=.65-(time.monotonic()-last)
  if delay>0:time.sleep(delay)
  req=urllib.request.Request(f'https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play',headers={'User-Agent':'MasterBettingResearch/1.0 (noncommercial sports analysis; rate limited)'})
  try:
   last=time.monotonic()
   with urllib.request.urlopen(req,timeout=20) as f:d=json.load(f)
  except urllib.error.HTTPError as e:
   if e.code in (403,429):errors.append([gid,e.code,'STOP']);break
   if e.code==404:
    counts[str(season)]['http404']+=1;missing+=1
    if missing>=20:break
    continue
   counts[str(season)]['other']+=1;errors.append([gid,e.code]);continue
  except Exception as e:counts[str(season)]['other']+=1;errors.append([gid,type(e).__name__]);continue
  missing=0
  if d.get('gameState') not in ('OFF','FINAL') or d.get('gameDate','')>'2026-12-03':
   counts[str(season)]['nonfinal']+=1;nonfinal_run+=1
   if season==2026 and nonfinal_run>=40:break # bounded season tail; report potential rescheduled-game gaps
   continue
  nonfinal_run=0
  plays=[]
  for p in d.get('plays',[]):
   if p.get('periodDescriptor',{}).get('number',0)>3:continue
   details=p.get('details') or {}
   plays.append({'period':p.get('periodDescriptor',{}).get('number'),'time':p.get('timeInPeriod'),'situationCode':p.get('situationCode'),'type':p.get('typeDescKey'),'owner':details.get('eventOwnerTeamId'),'homeScore':details.get('homeScore'),'awayScore':details.get('awayScore'),'sortOrder':p.get('sortOrder')})
  small={k:d.get(k) for k in ('id','season','gameType','gameDate','startTimeUTC','gameState','homeTeam','awayTeam')};small['plays']=plays
  with gzip.open(path,'wt',encoding='utf-8',compresslevel=6) as f:json.dump(small,f,separators=(',',':'))
  counts[str(season)]['saved']+=1
  if num%100==0:print(gid,counts,flush=True)
 if errors and errors[-1][-1]=='STOP':break
 if time.monotonic()-start>=65*60:break
report={'started_utc':started_utc,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'elapsed_seconds':time.monotonic()-start,'counts':counts,'errors':errors,'rate_limit_seconds':.65,'cutoff_pt':'2026-12-03 (API gameDate filter)'}
(O/'nhl_fetch_manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
