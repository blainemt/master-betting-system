from pathlib import Path
from datetime import datetime,timedelta
import csv,gzip,json,hashlib,math
P=Path(__file__).resolve().parent
nba=json.loads((P/'results.json').read_text()); wind=json.loads((P/'wind_results.json').read_text()); receipts=json.loads((P/'mos_bulk_receipts.json').read_text())
rows=list(csv.DictReader((P/'sample.csv').open()));train=[r for r in rows if r['season']=='2021'];val=[r for r in rows if r['season'] in ('2023','2024')]
assert len(rows)==nba['counts']['final'] and len(val)==nba['validation_n']
def mean(a):return sum(a)/len(a)
def imp(a):a=float(a);return 100/(a+100) if a>0 else -a/(100-a)
for r in rows:
 p=imp(r['hml'])/(imp(r['hml'])+imp(r['aml']));assert abs(p-float(r['p']))<1e-12
 assert (float(r['hs'])>float(r['as_'])) == bool(int(r['y']))
for g in ('B2B','rest1'):
 t=[float(r['y'])-float(r['p']) for r in train if r['group']==g];assert abs(mean(t)-nba['discovery_offsets'][g])<1e-12
pred=[];base=[];out=[]
for r in val:
 y=int(r['y']);p=float(r['p']);a=max(.01,min(.99,p+nba['discovery_offsets'][r['group']]));out.append(y);base.append(p);pred.append(a)
assert abs(mean([(y-p)**2 for y,p in zip(out,base)])-nba['baseline_brier'])<1e-12
assert abs(mean([(y-p)**2 for y,p in zip(out,pred)])-nba['model_brier'])<1e-12
ll=lambda y,p:-(y*math.log(p)+(1-y)*math.log(1-p))
assert abs(mean([ll(y,p) for y,p in zip(out,base)])-nba['baseline_log_loss'])<1e-12
assert abs(mean([ll(y,p) for y,p in zip(out,pred)])-nba['model_log_loss'])<1e-12
for r in receipts:
 if r.get('status')==200:assert hashlib.sha256(gzip.decompress((P/r['file']).read_bytes())).hexdigest()==r['sha256']
wrows=list(csv.DictReader((P/'wind_games.csv').open()));assert len(wrows)==wind['counts']['high_wind'];assert len({x['game_id'] for x in wrows})==len(wrows)
for g in wrows:
 kick=datetime.fromisoformat(g['kickoff_utc']);run=datetime.fromisoformat(g['runtime_utc']);valid=datetime.fromisoformat(g['valid_utc']);assert run<=kick-timedelta(hours=5);assert abs((valid-kick).total_seconds())<=5400;assert float(g['forecast_wind_mph'])>=10
 y=None if g['y']=='' else int(g['y']);assert y==(1 if float(g['score'])<float(g['total']) else 0 if float(g['score'])>float(g['total']) else None)
 under=imp(g['under_odds']);over=imp(g['over_odds']);assert abs(under/(under+over)-float(g['p_under_fair']))<1e-12
season=[x for x in wrows if x['season'] in ('2023','2024')];non=[x for x in season if x['y']!=''];assert len(non)==wind['validation']['nonpush'];assert sum(int(x['y']) for x in non)==wind['validation']['under_wins'];assert abs(mean([int(x['y'])-float(x['p_under_fair']) for x in non])-wind['validation']['residual'])<1e-12
# Independently reconstruct the latest eligible model initialization and nearest
# forecast-valid time from the archived rows for every selected wind game.
for receipt in receipts:
 if receipt.get('status')!=200: continue
 relevant=[x for x in wrows if x['season']==str(receipt['season']) and ('KCLE' if x['home']=='CLE' else 'KDEN')==receipt['station']]
 with gzip.open(P/receipt['file'],'rt',newline='') as f:
  archive=list(csv.DictReader(f))
 for game in relevant:
  kickoff=datetime.fromisoformat(game['kickoff_utc']);candidates=[]
  for record in archive:
   try:
    rt=datetime.fromisoformat(record['runtime']).replace(tzinfo=kickoff.tzinfo)
    ft=datetime.fromisoformat(record['ftime']).replace(tzinfo=kickoff.tzinfo)
    speed=float(record['wsp'])
    if math.isfinite(speed) and speed>=0 and rt<=kickoff-timedelta(hours=5) and abs((ft-kickoff).total_seconds())<=5400: candidates.append((rt,ft,speed))
   except (ValueError,TypeError,KeyError):continue
  best=sorted(candidates,key=lambda x:(-x[0].timestamp(),abs((x[1]-kickoff).total_seconds()),x[1]))[0]
  assert best[0].isoformat()==game['runtime_utc'] and best[1].isoformat()==game['valid_utc']
  assert abs(best[2]*1.150779448-float(game['forecast_wind_mph']))<1e-10
ps=[x['p_approx'] for x in nba['tests']]+[wind['validation_p']]
def qvals(ps,by):
 m=len(ps);factor=sum(1/i for i in range(1,m+1)) if by else 1;idx=sorted(range(m),key=ps.__getitem__);q=[0]*m;v=1
 for pos in range(m-1,-1,-1):i=idx[pos];v=min(v,ps[i]*m*factor/(pos+1));q[i]=v
 return q
out={'nba_rows_checked':len(rows),'nba_validation_rows_checked':len(val),'wind_rows_checked':len(wrows),'forecast_hashes_checked':sum(x.get('status')==200 for x in receipts),'wind_latest_forecasts_checked':len(wrows),'p_values':ps,'bh_q':qvals(ps,False),'by_q':qvals(ps,True),'not_checked':['NBA prior team-date joins against original parquet','bootstrap reproducibility and confidence coverage','public availability at the assumed time','game identity and settlement from independent source','stadium forecast representativeness']}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
