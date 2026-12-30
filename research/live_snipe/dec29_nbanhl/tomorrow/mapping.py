import json,re,unicodedata,collections,difflib
from datetime import datetime,timezone
D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/tomorrow/'
def norm(s):
 s=unicodedata.normalize('NFKD',str(s or '')).encode('ascii','ignore').decode().lower()
 s=re.sub(r'\b(jr|sr|ii|iii|iv)\b\.?','',s)
 return re.sub(r'[^a-z0-9]','',s)
def tn(s):
 s=unicodedata.normalize('NFKD',str(s or '')).encode('ascii','ignore').decode().lower().replace('&','and')
 s=re.sub(r'\bst\.?\b','state',s)
 s=re.sub(r'\b(university|college|the|of)\b',' ',s)
 return re.sub(r'[^a-z0-9]','',s)
def dt(s):
 if not s:return None
 s=s.replace('Z','+00:00')
 return datetime.fromisoformat(s)
def sport(series):
 return 'NCAAB' if 'NCAAMB' in series else ('NBA' if series.startswith('KXNBA') else 'NHL')
SP={'NBA':'nba','NHL':'nhl','NCAAB':'ncaab'}
def teams(e):return [c['team'] for c in e['competitions'][0]['competitors']]
def aliases(t):
 return {tn(t.get(k)) for k in ['displayName','shortDisplayName','location','name'] if t.get(k)}
def name_score(a,t):
 a1=tn(a)
 if not a1:return 0
 best=0
 for k in ['location','displayName','shortDisplayName','name']:
  b=tn(t.get(k))
  if not b:continue
  if a1==b:return 1
  if k!='name' and (a1.startswith(b) or b.startswith(a1)) and min(len(a1),len(b))>=4:
   best=max(best,.88)
  if k!='name':best=max(best,difflib.SequenceMatcher(None,a1,b).ratio()*.85)
 return best
def match_pair(pair,events):
 if len(pair)!=2:return None
 scored=[]
 for e in events:
  ts=teams(e)
  if len(ts)!=2:continue
  x=(name_score(pair[0],ts[0]),name_score(pair[1],ts[1]))
  y=(name_score(pair[0],ts[1]),name_score(pair[1],ts[0]))
  v=x if sum(x)>=sum(y) else y
  scored.append((sum(v),min(v),e))
 scored.sort(key=lambda z:z[0],reverse=True)
 if not scored:return None
 best=scored[0]
 if best[1]>=.72 or (best[0]>=1.55 and (len(scored)<2 or best[0]-scored[1][0]>.3)):
  return best[2]
 return None

def build_mapping(pool,espn):
 groups=collections.defaultdict(list)
 for s,ms in pool.items():
  for m in ms:groups[(sport(s),m['event_ticker'].split('-')[1])].append(m)
 mapping={};unmatched=[]
 for (sp,g),ms in groups.items():
  events=espn[sp]['events'];e=None;pairs=[]
  for m in ms:
   rule=m.get('rules_primary') or ''
   mt=re.search(r'(?:wins the |in the )(.+?) (?:men.s college basketball|Pro Basketball|NHL|pro hockey|professional hockey).*?game',rule,re.I)
   if not mt:mt=re.search(r'(?:wins the |in the )(.+?) game',rule,re.I)
   if mt and ' vs ' in mt.group(1):
    pair=mt.group(1).split(' vs ')
    if pair not in pairs:pairs.append(pair)
  for pair in pairs:
   e=match_pair(pair,[e for e in events]) 
   if e:break
  if not e:
   code=g[7:]
   alias={'GSW':'GS','NYK':'NY','SAS':'SA','WSH':'WSH','NO':'NO','NOP':'NO','UTAH':'UTAH','LAK':'LA','NJD':'NJ','SJS':'SJ','TBL':'TB','MON':'MTL','NAS':'NSH'}
   found=[]
   for ev in events:
    ts={c['homeAway']:c['team']['abbreviation'] for c in ev['competitions'][0]['competitors']}
    if code in (ts.get('away','')+ts.get('home',''),ts.get('home','')+ts.get('away','')):found.append(ev)
   if len(found)==1:e=found[0]
  key=sp+':'+g
  if e:
   c=e['competitions'][0]
   mapping[key]=dict(id=e['id'],name=e['name'],start=e['date'],state=e['status']['type']['state'],
      time_valid=c.get('timeValid',True),teams=[dict(id=t['id'],abbreviation=t['abbreviation'],displayName=t['displayName'],location=t.get('location'),name=t.get('name'),shortDisplayName=t.get('shortDisplayName')) for t in teams(e)])
  else:unmatched.append((key,pairs[:1]))
 return mapping,unmatched

if __name__=='__main__':
 pool=json.load(open(D+'pool_markets.json'))
 espn={sp:json.load(open(D+'espn_'+k+'.json')) for sp,k in SP.items()}
 mapping,unmatched=build_mapping(pool,espn)
 json.dump(mapping,open(D+'mapping.json','w'),indent=1)
 now=datetime.now(timezone.utc)
 print('mapped',len(mapping),'unmatched',unmatched)
 print(collections.Counter((k.split(':')[0],v['state'],dt(v['start'])>now) for k,v in mapping.items()))
 for k,v in sorted(mapping.items()):
  if v['state']!='pre' or k.startswith(('NBA','NHL')):print(k,v['name'],v['start'],v['state'])
