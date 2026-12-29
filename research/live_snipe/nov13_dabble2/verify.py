"""Backups per slip (same games only) + ESPN recent-minutes check for NBA legs. Public GETs only."""
import json,urllib.request,sys,time
sys.path.insert(0,'/workspace/master-betting')
from research.codex_nov5_spec_alts.score_spec import key
S=json.load(open('slips.json')); P=json.load(open('pool.json'))
exec(open('select2.py').read().split('EXCL=')[0].split('P=json.load')[1].split('\n',1)[1]) if False else None
STARS={'Jack Eichel','Adam Fox','Mitch Marner','Mika Zibanejad','Jalen Brunson','Shai Gilgeous-Alexander','James Harden','Filip Forsberg','J.T. Miller','Mark Stone','Roman Josi','Damian Lillard','Elias Pettersson','Quinn Hughes','Steven Stamkos'}
BAD={'IND','ORL','CLE','ATL','CHI','MEM','NO','HOU','SA','OKC'}
pred=json.load(open('/workspace/master-betting/data/predictions/nba_2026-11-13.json'))
aid={key(p['display']):p['athlete_id'] for p in pred['players'].values()}
def mins(name):
    a=aid.get(key(name))
    if not a: return None
    u=f'https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{a}/gamelog'
    try: d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
    except Exception as e: return str(e)
    lab=d.get('labels') or []; i=lab.index('MIN') if 'MIN' in lab else None; j=lab.index('3PM-3PA') if '3PM-3PA' in lab else None; r=lab.index('REB') if 'REB' in lab else None
    out=[]
    for st in d.get('seasonTypes',[]):
        for cat in st.get('categories',[]):
            for ev in cat.get('events',[]):
                s=ev.get('stats',[]); out.append((s[i] if i is not None else None, s[j] if j is not None else None, s[r] if r is not None else None))
    return out[:6]
res={}
for s in 'AB':
    games={c['game'] for c in S[s]['legs']}; used={c['player'] for c in S[s]['legs']}
    bk=[c for c in P if c['game'] in games and c['player'] not in used|STARS and c['team'] not in BAD][:4]
    res[s]=dict(backups=bk)
    for c in S[s]['legs']+bk:
        if c['league']=='nba': c['recent_min_3pm_reb']=mins(c['player']); time.sleep(.5)
        print(s,'BK' if c in bk else 'LEG',c['player'],c['team'],c['side'],c['line'],c['stat'],c['model_p'],c['dabble_novig_p'],c['kalshi_mid_p'],c.get('recent_min_3pm_reb'))
json.dump(dict(slips=S,backups=res),open('verify.json','w'),indent=1)
