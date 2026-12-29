"""Dec 9 executor: fresh ESPN NCAAB injury pull for the ticket's teams vs the 1:59 PM availability snapshot. Prints new/changed entries."""
import json,urllib.request,sys
from datetime import datetime; from zoneinfo import ZoneInfo
T=['Arkansas-Pine Bluff','Murray State','California Baptist','Utah','Cal State Northridge','Fresno State','Incarnate Word','Gonzaga','Michigan','Rutgers','Purdue Fort Wayne','Xavier','New Hampshire','Marquette','Utah State','BYU']
u='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/injuries?limit=2000'
d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
def flat(d):
    out={}
    for t in d.get('injuries',[]):
        nm=t.get('displayName') or ''
        for i in t.get('injuries',[]):
            a=i.get('athlete',{}); out[(nm,a.get('displayName'))]=(i.get('status'),i.get('date'))
    return out
F=flat(d)
try: S=flat(json.load(open(sys.argv[1])))
except Exception as e: S={}; print('snapshot load',e)
ts=datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(timespec='seconds')
hits=[(k,v,S.get(k)) for k,v in F.items() if any(k[0].startswith(t+' ') or k[0]==t for t in T)]
print('pulled',ts,'entries',len(F),'ticket-team entries',len(hits))
for k,v,s in hits: print(' ','CHANGED' if s!=v else 'same', k, v, 'was', s)
json.dump(dict(ts=ts,hits=[[list(k),list(v),list(s) if s else None] for k,v,s in hits]),open('inj_cbb_last.json','w'))
