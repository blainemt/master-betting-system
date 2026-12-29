from pathlib import Path
from datetime import datetime,timedelta,timezone
import csv,gzip,hashlib,json,math
P=Path(__file__).resolve().parent
with (P/'wind_games.csv').open() as f: games=list(csv.DictReader(f))
receipts=json.loads((P/'receipts.json').read_text());checks={'receipt_hashes':0,'selected_forecasts':0,'game_rows':0,'errors':[]}
by={}
for g in games:by.setdefault((int(g['season']),g['home']),[]).append(g)
for r in receipts:
 if r.get('status')!=200:continue
 b=gzip.decompress((P/r['file']).read_bytes())
 if hashlib.sha256(b).hexdigest()!=r['sha256']:checks['errors'].append('hash '+r['file'])
 else:checks['receipt_hashes']+=1
 forecasts=[]
 for row in csv.DictReader(b.decode().splitlines()):
  try:
   rt=datetime.fromisoformat(row['runtime']).replace(tzinfo=timezone.utc);ft=datetime.fromisoformat(row['ftime']).replace(tzinfo=timezone.utc);w=float(row['wsp'])
   if math.isfinite(w) and w>=0:forecasts.append((rt,ft,w))
  except (ValueError,KeyError,TypeError):pass
 for g in by.get((r['season'],r['team']),[]):
  ko=datetime.fromisoformat(g['kickoff_utc']);eligible=[(rt,ft,w) for rt,ft,w in forecasts if rt<=ko-timedelta(hours=5) and abs((ft-ko).total_seconds())<=5400]
  eligible.sort(key=lambda x:(-x[0].timestamp(),abs((x[1]-ko).total_seconds()),x[1]))
  if not eligible:checks['errors'].append('missing '+g['game_id']);continue
  rt,ft,w=eligible[0]
  if rt.isoformat()!=g['runtime_utc'] or ft.isoformat()!=g['valid_utc'] or abs(w*1.150779448-float(g['forecast_wind_mph']))>1e-8 or w*1.150779448<10:checks['errors'].append('forecast '+g['game_id'])
  else:checks['selected_forecasts']+=1
wanted={g['game_id']:g for g in games}
with Path('research/historical_trends/raw/nflverse_games.csv').open() as f:
 head=next(csv.reader([next(f)]))
 for raw in f:
  prefix=raw.split(',',2)
  if len(prefix)<3 or prefix[1] not in {'2021','2022','2023','2024'}:continue
  row=dict(zip(head,next(csv.reader([raw]))));g=wanted.get(row['game_id'])
  if g is None:continue
  score=float(row['home_score'])+float(row['away_score']);line=float(row['total_line']);u=float(row['under_odds']);o=float(row['over_odds']);im=lambda x:100/(100+x) if x>0 else -x/(100-x);fair=im(u)/(im(u)+im(o));y='' if score==line else str(int(score<line))
  if score!=float(g['score']) or line!=float(g['total']) or u!=float(g['under_odds']) or o!=float(g['over_odds']) or abs(fair-float(g['p_under_fair']))>1e-12 or y!=g['y']:checks['errors'].append('source '+g['game_id'])
  else:checks['game_rows']+=1
checks['selected_games']=len(games);checks['passed']=not checks['errors'] and checks['selected_forecasts']==len(games) and checks['game_rows']==len(games)
(P/'verification.json').write_text(json.dumps(checks,indent=2)+'\n');print(json.dumps(checks,indent=2))
