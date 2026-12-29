"""Independent reconstruction of fixed losses, plus descriptive season rates."""
import gzip,csv,json,collections,math
from pathlib import Path
p=Path(__file__).resolve().parent
rows=[]
with gzip.open(p.parent/'round_4/nhl_2021_2025_slice.csv.gz','rt') as f:
 for r in csv.DictReader(f):
  assert 2021<=int(r['season'])<=2025
  if r['neutral_site_verified']!='0' or not all(r[k] for k in ('gid','team','arena','venue','game_date','sog','missed')):continue
  r['sog']=float(r['sog']);r['missed']=float(r['missed']);r['season']=int(r['season'])
  if min(r['sog'],r['missed'])>=0:rows.append(r)
bygame=collections.defaultdict(list)
for r in rows:bygame[r['gid']].append(r)
x=[r for rr in bygame.values() if sorted(t['side'] for t in rr)==['away','home'] for r in rr if r['side']=='away' and r['sog']+r['missed']>0]
seasons={}
for s in range(2021,2026):
 a=[r for r in x if r['season']==s]; shots=sum(r['sog'] for r in a); misses=sum(r['missed'] for r in a)
 seasons[str(s)]={'games':len(a),'sog':int(shots),'missed':int(misses),'fraction':shots/(shots+misses)}
ref=json.loads((p/'results.json').read_text());checks=[]
for season in (2024,2025):
 tr=[r for r in x if r['season']<season];ev=[r for r in x if r['season']==season]
 lg=sum(r['sog'] for r in tr)/sum(r['sog']+r['missed'] for r in tr)
 teams=collections.defaultdict(list)
 for r in tr:teams[r['team']].append(r)
 base={team:(sum(r['sog'] for r in rr)+100*lg)/(sum(r['sog']+r['missed'] for r in rr)+100) for team,rr in teams.items() if len(rr)>=10}
 tr=[r for r in tr if r['team'] in base];venues=collections.defaultdict(collections.Counter)
 for r in tr:venues[r['arena']][r['venue']]+=1
 mode={a:sorted(c.items(),key=lambda t:(-t[1],t[0]))[0][0] for a,c in venues.items()}
 ar=collections.defaultdict(list)
 for r in tr:
  if mode[r['arena']]==r['venue']:ar[r['arena']].append(r)
 delta={}
 for a,rr in ar.items():
  if len(rr)<20:continue
  n=sum(r['sog']+r['missed'] for r in rr);exp=sum((r['sog']+r['missed'])*base[r['team']] for r in rr)/n
  v=(sum(r['sog'] for r in rr)+300*exp)/(n+300)
  delta[a]=math.log(v/(1-v))-math.log(exp/(1-exp))
 ev=[r for r in ev if r['team'] in base and r['arena'] in delta and mode[r['arena']]==r['venue']]
 for sign,label in ((1,'persistence'),(-1,'reversal')):
  L0=L1=total=0
  for r in ev:
   b=base[r['team']];q=1/(1+math.exp(-(math.log(b/(1-b))+sign*delta[r['arena']])))
   L0-=r['sog']*math.log(b)+r['missed']*math.log(1-b);L1-=r['sog']*math.log(q)+r['missed']*math.log(1-q);total+=r['sog']+r['missed']
  old=next(z for z in ref['results'] if z['season']==season and z['direction']==label)
  checks.append({'season':season,'direction':label,'games':len(ev),'attempts':int(total),'ll_max_abs_error':max(abs(L0/total-old['baseline_ll']),abs(L1/total-old['adjusted_ll']))})
out={'checks':checks,'descriptive_away_sog_fraction_by_season':seasons,'limitations':'Independent code; same underlying source. Does not independently validate source accuracy, game bootstrap or multiple testing.'}
assert all(z['ll_max_abs_error']<1e-10 for z in checks)
(p/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
