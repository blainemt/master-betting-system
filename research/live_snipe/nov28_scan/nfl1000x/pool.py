import json,re
C=json.load(open('cands.json')); S=json.load(open('sleeper_players_nfl.json'))
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' ii','')).strip()
SL={}
for v in S.values():
    if v.get('full_name') and v.get('team'): SL.setdefault(norm(v['full_name']),[]).append(v)
TEAMS={'ATLMIN':('ATL','MIN'),'BALHOU':('BAL','HOU'),'LVCLE':('LV','CLE'),'NELAC':('NE','LAC'),'NOCIN':('NO','CIN'),'NYGIND':('NYG','IND'),'NYJMIA':('NYJ','MIA'),'SEASF':('SEA','SF'),'TENJAC':('TEN','JAX'),'WASARI':('WAS','ARI')}
KO={'ATLMIN':'10:00 AM','BALHOU':'10:00 AM','NOCIN':'10:00 AM','NYGIND':'10:00 AM','NYJMIA':'10:00 AM','TENJAC':'10:00 AM','NELAC':'1:05 PM','WASARI':'1:25 PM','SEASF':'1:25 PM','LVCLE':'5:20 PM'}
for c in C:
    tm=set(TEAMS[c['game']]); 
    if 'WAS' in tm: tm.add('WSH')
    m=[v for v in SL.get(norm(c['player']),[]) if v['team'] in tm]
    c['kickoff_pt']='Sun Nov 29 '+KO[c['game']]+' PT (ESPN)'
    if len(m)==1:
        c['sleeper']=(m[0].get('injury_status'),m[0].get('status'),m[0]['team'])
    else: c['sleeper']=('nomatch' if not m else 'ambiguous',None,None)
    c['inj_ok']= c['inj'] in ('Active','not listed') and c['sleeper'][0] is None and c['sleeper'][1]=='Active'
json.dump(C,open('pool.json','w'))
from collections import Counter
print(Counter((c['inj'],c['sleeper'][0],c['inj_ok']) for c in C))
