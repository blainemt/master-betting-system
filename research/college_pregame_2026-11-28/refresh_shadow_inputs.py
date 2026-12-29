"""Fill missing public ESPN boards and final summaries, with immutable GET cache."""
import concurrent.futures,datetime as dt,importlib.util,json,re
from pathlib import Path
import pandas as pd
_spec=importlib.util.spec_from_file_location('college_pregame_collect',Path(__file__).resolve().parent/'collect.py')
_collect=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(_collect)
cfb_all,scoreboard,get,OUT=_collect.cfb_all,_collect.scoreboard,_collect.get,_collect.OUT
PT='America/Los_Angeles'

def _board_day(p):
 m=re.search(r'_(\d{8})(?:_\d+)?\.json$',p.name)
 return dt.datetime.strptime(m.group(1),'%Y%m%d').date() if m else None

def _summary(job):
 sport,eid=job;folder=OUT/('summaries' if sport=='cbb' else 'cfb_summaries');path=folder/f'{eid}.json'
 if path.exists():return None
 league='basketball/mens-college-basketball' if sport=='cbb' else 'football/college-football'
 try:
  x=get(f'https://site.api.espn.com/apis/site/v2/sports/{league}/summary',{'event':eid});folder.mkdir(exist_ok=True);path.write_text(json.dumps(x,separators=(',',':'))+'\n');return None
 except Exception as e:return f'{sport}:{eid}: {e}'

def refresh(target):
 today=pd.Timestamp.now(tz=PT).date();target=dt.date.fromisoformat(target)
 if target<today or target>today+dt.timedelta(days=1):raise ValueError('Shadow refresh supports today or tomorrow only')
 days={today-dt.timedelta(days=i) for i in range(7)}|{target};jobs=[]
 for day in sorted(days):
  if not (OUT/f'scoreboard_cbb_{day:%Y%m%d}.json').exists():jobs.append(('cbb',day,None))
  for group in (80,81):
   if not (OUT/f'scoreboard_cfb_{day:%Y%m%d}_{group}.json').exists():jobs.append(('cfb',day,group))
 def board(job):
  sport,day,group=job;return scoreboard((sport,day)) if sport=='cbb' else cfb_all((day,group))
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:r=list(pool.map(board,jobs))
 errors=[str(x['error']) for x in r if x.get('error')]
 # Fetch a final summary once only after at least eight hours. Keep older static
 # files untouched, even if a postponed game has no final at that first fetch.
 now=pd.Timestamp.now(tz='UTC');events={}
 for sport in ('cbb','cfb'):
  for path in OUT.glob(f'scoreboard_{sport}_*.json'):
   day=_board_day(path)
   if not day or day>=target or day<today-dt.timedelta(days=14):continue
   for event in json.loads(path.read_text()).get('events',[]):
    try:
     start=pd.Timestamp(event['date']);eid=event['id']
     if now-start<pd.Timedelta(hours=8):continue
     folder=OUT/('summaries' if sport=='cbb' else 'cfb_summaries')
     if (folder/f'{eid}.json').exists():continue
     if sport=='cbb' and (OUT.parents[1]/'data/cbb/summaries'/f'{eid}.json').exists():continue
     # CFB release already covers its own finals; skip redundant summaries.
     if sport=='cfb':
      latest=(OUT/'cfb_schedule_2026.parquet')
      if latest.exists():
       if 'cfb_ids' not in locals():
        x=pd.read_parquet(latest,columns=['game_id','status']);cfb_ids=set(x.loc[x.status=='STATUS_FINAL','game_id'].astype(str))
       if eid in cfb_ids:continue
     events[(sport,eid)]=True
    except (KeyError,ValueError,TypeError):continue
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  errors.extend(x for x in pool.map(_summary,events) if x)
 return {'board_requests':len(jobs),'summary_requests':len(events),'errors':errors}
