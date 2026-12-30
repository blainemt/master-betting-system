import sys,json,time,datetime as dt,collections
sys.path.insert(0,'/workspace/master-betting')
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live')
from data import D
from models import gamelines_certified as gc
from zoneinfo import ZoneInfo

DAY='2026-12-29'
ALIASES={'GS':'GSW','NY':'NYK','SA':'SAS','NO':'NOP','WAS':'WSH','UTAH':'UTA','LA':'LAK','NJ':'NJD','SJ':'SJS','TB':'TBL'}
def ab(x):return ALIASES.get(x,x)
def stamp(x):return dt.datetime.fromisoformat(x.replace('Z','+00:00'))

out={}
b=json.load(open(D+'boards.json'))
mapping=json.load(open(D+'mapping.json'))
now=dt.datetime.now(dt.timezone.utc)

for sport in ['nba','nhl']:
 t=time.time()
 try:
  if sport=='nba':
   from models import history_freshness as hf
   hist=hf.fresh_nba_history(now,DAY)[0]
  else:
   from models import history_freshness_nhl as hf
   hist=hf.fresh_nhl_history(now,DAY)[0]
  hist=[r for r in hist if r['date']<DAY]
  arts=json.load(open(gc.ARTIFACT))
  a=arts[sport]
  print(sport,'history',len(hist),'latest',max(r['date'] for r in hist),'cutoff',a.get('cutoff'),'sec',round(time.time()-t,2),flush=True)
  for e in b[sport.upper()]['events']:
   if e['status']['type']['state'] not in ('in','pre'):continue
   cs={c['homeAway']:c for c in e['competitions'][0]['competitors']}
   h=ab(cs['home']['team']['abbreviation']);aw=ab(cs['away']['team']['abbreviation'])
   target=dict(gid=str(e['id']),home=h,away=aw,season=2026,date=DAY,home_score=None,away_score=None,neutral=e['competitions'][0].get('neutralSite',False))
   rows=[r for r in gc.panel(hist+[target],sport) if r['date']==DAY and r['gid']==str(e['id'])]
   row=rows[0]
   import numpy as np
   mu=gc.mean(row,a['mean_model'])+np.asarray(a.get('mean_bias',[0.,0.]))
   cov=a['cov_early' if row['early'] else 'cov_regular']
   out[sport.upper()+':'+e['id']]=dict(home=h,away=aw,home_mean=float(mu[0]),away_mean=float(mu[1]),cov=cov,
      source='models/gamelines_certified.py:'+gc.VERSION,features_asof=row['features_asof'])
   print(sport,aw,h,out[sport.upper()+':'+e['id']],flush=True)
 except Exception as ex:
  import traceback;traceback.print_exc()

cbb={}
for ln in open('/workspace/master-betting/research/cbb_track_2026-11-30/shadow/forecasts.jsonl'):
 try:r=json.loads(ln)
 except:continue
 if r.get('record_type')!='forecast' or r.get('pacific_date')!=DAY or r.get('dry_run'):continue
 obs=stamp(r['observed_at'])
 if obs>now or obs>=stamp(r['start_utc']):continue
 gid=str(r['game_id'])
 if gid not in cbb or r['run_id']>cbb[gid]['run_id']:cbb[gid]=r

for gid,r in cbb.items():
 vm=float(r['sd_margin'])**2;vt=float(r['sd_total'])**2
 vh=(vm+vt)/4;cv=(vt-vm)/4
 out['NCAAB:'+gid]=dict(home=r['home'],away=r['away'],
   home_mean=(r['mean_total']+r['mean_margin'])/2,away_mean=(r['mean_total']-r['mean_margin'])/2,
   cov=[[vh,cv],[cv,vh]],source='research/cbb_track_2026-11-30/shadow/forecasts.jsonl:'+r['model_id'],
   features_asof=r['observed_at'])
print('cbb',len(cbb))
json.dump(out,open(D+'game_forecasts.json','w'),indent=1)
