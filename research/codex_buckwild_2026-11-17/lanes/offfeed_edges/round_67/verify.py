import json,urllib.request
from pathlib import Path
p=Path(__file__).resolve().parent
rows=json.loads((p/'audit_receipts.json').read_text()); out=[]
for y in range(2021,2026):
 r=next(x for x in rows if x['season']==y and x['status']=='accepted'); gid=r['gid']
 try:
  req=urllib.request.Request(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore',headers={'User-Agent':'offfeed-paper-research/1.0'})
  with urllib.request.urlopen(req,timeout=8) as response: z=json.load(response)
  away=z['awayTeam']; sog=away.get('sog')
  out.append({'gid':gid,'season':y,'boxscore_sog':sog,'archive_sog':r['source_away_sog'],'boxscore_team':away.get('abbrev'),'archive_team':r['source_away_team'],'matches':sog==r['source_away_sog'] and away.get('abbrev')==r['source_away_team'] and str(z['id'])==gid})
 except Exception as e:out.append({'gid':gid,'error':str(e)[:100]})
(p/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
