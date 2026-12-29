import collections,datetime,hashlib,json,math,re
from pathlib import Path
import pyarrow.parquet as pq
D=Path('research/model_continuous/round_206'); B=Path('research/ideas/data_dig/clean')
g=pq.read_table(B/'nhl_games_2026-10-07_2026-11-30.parquet',columns=['game_id','game_date_local','state','home_abbr','away_abbr']).to_pylist()
p=pq.read_table(B/'nhl_pbp_2026-10-07_2026-11-30.parquet',columns=['game_id','period','time_remaining','situation']).to_pylist()
source=json.loads(Path('research/strategy_lab/real_legs_graded.json').read_text());rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()];result=json.loads((D/'results.json').read_text())
assert len(rows)==result['counts']['eligible']==3
canonical={'TB':'TBL','LA':'LAK','NJ':'NJD','SJ':'SJS','UTAH':'UTA'}
def norm(x):return canonical.get(x,x)
for r in rows:
 event=r['ticker'].split('-')[1]; team=norm(r['ticker'].split('-')[2]); date=datetime.datetime.strptime(event[:7],'%y%b%d').date().isoformat(); remaining=event[7:]
 target=[z for z in g if z['game_date_local']==date and z['state'] in ('OFF','FINAL') and team in (norm(z['home_abbr']),norm(z['away_abbr'])) and any(norm(remaining[:i])==norm(z['away_abbr']) and norm(remaining[i:])==norm(z['home_abbr']) for i in range(1,len(remaining)))]
 assert len(target)==1 and target[0]['game_id']==r['game_id'] and r['game_date']==date
 matches=[x for x in source if (x.get('date'),x.get('ticker'),x.get('side'))==(r['date'],r['ticker'],r['side'])]
 assert len({(x['p'],x['ask'],x['hit']) for x in matches})==1 and (r['p'],r['ask'],r['hit'])==(matches[0]['p'],matches[0]['ask'],matches[0]['hit'])
 for t,label in [(r['subject'],'subject_history'),(r['opponent'],'opponent_history')]:
  expected=[]
  for z in g:
   if z['state'] not in ('OFF','FINAL') or z['game_date_local']>=date or t not in (norm(z['home_abbr']),norm(z['away_abbr'])):continue
   ev=[]
   for v in p:
    if v['game_id']!=z['game_id'] or v['period']!=3:continue
    m=re.fullmatch(r'(\d{1,2}):(\d{2})',str(v['time_remaining']));code=str(v['situation'])
    if not m or int(m[2])>=60 or int(m[1])*60+int(m[2])>300 or not re.fullmatch('[01][0-6][0-6][01]',code):continue
    ev.append(code)
   if len(ev)<10:continue
   home=norm(z['home_abbr'])==t
   appearance=any((code[3]=='0' and code[2] in '56') if home else (code[0]=='0' and code[1] in '56') for code in ev)
   expected.append((int(z['game_id']),z['game_date_local'],'home' if home else 'away',len(ev),appearance))
  actual=[(x['game_id'],x['date'],x['side'],x['events'],x['appearance']) for x in r[label]]
  assert sorted(actual)==sorted(expected) and len(actual)>=3
 a=r['subject_history'];b=r['opponent_history'];x=(sum(z['appearance'] for z in a)+1)/(len(a)+2)-(sum(z['appearance'] for z in b)+1)/(len(b)+2)
 assert math.isclose(x,r['x'],abs_tol=1e-12)
 sign=1 if r['side']=='yes' else -1
 for label,v in [('plus',r['p']+sign*.05*x),('minus',r['p']-sign*.05*x)]:assert math.isclose(r[label],max(.001,min(.999,v)),abs_tol=1e-12)
for k in ('p','ask','plus','minus'):
 vals=[r[k] for r in rows]; y=[r['hit'] for r in rows]; brier=sum((v-h)**2 for v,h in zip(vals,y))/len(y); ll=sum(-h*math.log(max(.001,min(.999,v)))-(1-h)*math.log(1-max(.001,min(.999,v))) for v,h in zip(vals,y))/len(y)
 assert math.isclose(result['scores'][k]['brier'],brier,abs_tol=1e-12) and math.isclose(result['scores'][k]['log_loss'],ll,abs_tol=1e-12)
assert len({r['game_id'] for r in rows})==result['n_games'] and len({r['game_date'] for r in rows})==result['n_dates'] and sum(r['hit'] for r in rows)==result['hits']
for path,expected in result['sha256'].items():
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
 assert h.hexdigest()==expected
out={'verification':'PASS','rows':len(rows),'games':result['n_games'],'dates':result['n_dates'],'histories':sum(len(r[k]) for r in rows for k in ('subject_history','opponent_history')),'checked':'source hashes, outcome joins, strict prior date, complete eligible event histories, feature, forecasts and losses'}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
