#!/usr/bin/env python3
"""Preregistered fixed-origin historical ESPN alias audit; no protected data."""
import ast,base64,copy,gzip,hashlib,json,subprocess,urllib.request,urllib.error
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from scipy.stats import binomtest,false_discovery_control
P=Path(__file__).resolve().parent
OLD=P.parent/'round_135'
REG='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_136/PREREG.md'
sha=subprocess.check_output(['git','log','-1','--format=%H','--',REG],text=True).strip()
assert sha and subprocess.check_output(['git','show',sha+':'+REG])==(P/'PREREG.md').read_bytes(), 'committed prereg required'
# Load only validator and fixtures definitions; never execute the old analysis module.
tree=ast.parse((OLD/'analyze.py').read_text())
subset=ast.Module(body=[n for n in tree.body if isinstance(n,(ast.Import,ast.ImportFrom)) or isinstance(n,ast.FunctionDef) and n.name in ('require','minute','val','fixtures')],type_ignores=[])
ns={};exec(compile(subset,str(OLD/'analyze.py'),'exec'),ns)
ns['fixtures']()
base=json.loads((OLD/'results.json').read_text())['rows']
assert len(base)==9 and sum(r['reason']=='A' for r in base)==7 and sum(r['reason']=='S' for r in base)==2
with gzip.open(OLD/'receipts.json.gz','rt') as f: receipts=json.load(f)
for r in receipts:
 if 'body' in r:assert hashlib.sha256(base64.b64decode(r['body'])).hexdigest()==r['sha256']
lookup={r['url']:r for r in receipts};new=[]
if (P/'new_receipts.json.gz').exists():
 with gzip.open(P/'new_receipts.json.gz','rt') as f:new=json.load(f)
 for r in new:
  if 'body' in r:assert hashlib.sha256(base64.b64decode(r['body'])).hexdigest()==r['sha256']
  lookup[r['url']]=r
TZ={'POR':'America/Los_Angeles','LAL':'America/Los_Angeles','LAC':'America/Los_Angeles','ATL':'America/New_York','NOP':'America/Chicago','UTA':'America/Denver','SAS':'America/Chicago','WAS':'America/New_York'}
def norm(x):return {'GS':'GSW','SAN':'SAS'}.get(x,x)
def doc(r):
 if not r or r.get('status')!=200 or r.get('error'):return None
 try:return json.loads(base64.b64decode(r['body']))
 except (ValueError,KeyError):return None
def fetch(url):
 if url in lookup:return lookup[url]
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
 r.update(attempts=attempt+1,finished_utc=datetime.now(timezone.utc).isoformat());new.append(r);lookup[url]=r;return r
def normalize_teams(d):
 d=copy.deepcopy(d)
 # Normalize only explicitly identified team fields; never mutate player statistics.
 for c in d['header']['competitions']:
  for x in c['competitors']:x['team']['abbreviation']=norm(x['team']['abbreviation'])
 for sec in d['boxscore']['players']:sec['team']['abbreviation']=norm(sec['team']['abbreviation'])
 return d
# Synthetic test: alias is symmetric; a matching alias is not a fuzzy match.
assert norm('GS')==norm('GSW')=='GSW' and norm('SAN')==norm('SAS')=='SAS' and norm('GSA')=='GSA'
out=[]
for old in base:
 r={k:old.get(k) for k in ('gid','date','reason','max_period','period_scores','box_scores')}
 r['expected']={k:norm(v) for k,v in old['expected'].items()};r['old_usable']=bool(old['usable']);r['old_matched']=bool(old.get('event_id'))
 url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates='+r['date'].replace('-','')+'&limit=200'
 d=doc(lookup.get(url));matches=[]
 if d:
  for e in d.get('events',[]):
   try:
    cs=e['competitions'];assert len(cs)==1;c=cs[0];competitors=c['competitors'];assert len(competitors)==2 and {q['homeAway'] for q in competitors}=={'home','away'};teams={q['homeAway']:norm(q['team']['abbreviation']) for q in competitors};assert len(set(teams.values()))==2;local=datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(ZoneInfo(TZ[r['expected']['home']])).date().isoformat()
    if teams==r['expected'] and local==r['date'] and e['status']['type']['completed'] is True:matches.append((e,c))
   except (KeyError,ValueError,TypeError,AssertionError):continue
 r['scoreboard_matches']=len(matches);r['usable']=False;r['validation']='unmapped_or_unretrieved'
 if len(matches)==1:
  e,c=matches[0];r['event_id']=str(e['id']);r['scoreboard_period']=e['status']['period'];r['scoreboard_final_scores']={q['homeAway']:q['score'] for q in c['competitors']}
  url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event='+r['event_id'];summary=doc(fetch(url));r['summary_retrieved']=summary is not None
  if summary:
   try:
    r['validated']=ns['val'](normalize_teams(summary),r);r['usable']=True;r['validation']='pass'
    if r['reason']=='S' and r['max_period']==4:
     scores=r['validated']['scores'];a=scores==r['box_scores'];b=scores==r['period_scores'];r['agreement']='both' if a and b else 'player_only' if a else 'period_only' if b else 'neither'
   except (KeyError,ValueError,TypeError,OverflowError,IndexError) as exc:r['validation']='reject:'+str(exc)
 else:r['summary_retrieved']=False
 out.append(r)
a=[r for r in out if r['reason']=='A'];n=len(a);before=sum(r['old_usable'] for r in a);after=sum(r['usable'] for r in a);up=sum(not r['old_usable'] and r['usable'] for r in a);down=sum(r['old_usable'] and not r['usable'] for r in a)
p=binomtest(min(up,down),up+down,.5).pvalue if up+down else 1.;ci=binomtest(after,n).proportion_ci(confidence_level=.95,method='exact')
res={'prereg_commit':sha,'rows':out,'missing_origin':{'n':n,'old_usable':before,'new_usable':after,'increase':up,'decrease':down,'exact_mcnemar_p':p,'new_usable_binomial_ci95':[ci.low,ci.high]},'all_origins':{'n':len(out),'previously_mapped':sum(r['old_matched'] for r in out),'now_mapped':sum(r['scoreboard_matches']==1 for r in out),'previously_usable':sum(r['old_usable'] for r in out),'now_usable':sum(r['usable'] for r in out)},'hypothesis_slots':3,'diagnostic_tests_run':1,'economic_tests_run':0,'bh_q':false_discovery_control([p,1,1],method='bh').tolist(),'by_q':false_discovery_control([p,1,1],method='by').tolist(),'new_http_receipts':len(new),'historical_availability':'unknown','provider_independence':'unknown','test_limitations':'Selected repeatedly exposed origin set, shared provider and adaptive alias; no authenticated forecast or prices.'}
with gzip.open(P/'new_receipts.json.gz','wt') as f:json.dump(new,f,separators=(',',':'))
(P/'results.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')
print(json.dumps({k:v for k,v in res.items() if k!='rows'},indent=2))
