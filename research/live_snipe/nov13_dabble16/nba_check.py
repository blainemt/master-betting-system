"""ESPN gamelog last-6 MIN/3PM/STL for NBA candidates. Read-only public GETs."""
import json,urllib.request,sys,time
sys.path.insert(0,'/workspace/master-betting')
from research.codex_nov5_spec_alts.score_spec import key
pred=json.load(open('/workspace/master-betting/data/predictions/nba_2026-11-13.json'))
aid={key(p['display']):p['athlete_id'] for p in pred['players'].values()}
names=sys.argv[1:]; out={}
for n in names:
    a=aid.get(key(n)); u=f'https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{a}/gamelog'
    d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
    lab=d.get('labels') or []; ix={l:lab.index(l) for l in ('MIN','3PT','STL','REB','AST') if l in lab}
    rows=[]
    for st in d.get('seasonTypes',[]):
        if 'Regular' not in st.get('displayName',''): continue
        for cat in st.get('categories',[]):
            for ev in cat.get('events',[]): s=ev['stats']; rows.append({k:s[i] for k,i in ix.items()})
    out[n]=rows[:8]; print(n,a,[ (r.get('MIN'),r.get('3PT'),r.get('STL')) for r in rows[:8]]); time.sleep(.3)
json.dump(out,open('nba_check.json','w'),indent=1)
