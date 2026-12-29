"""Early (read-only) grade of 2026-10-29 Dabble lists. Reads frozen files, never writes them."""
import json, sys, urllib.request
from pathlib import Path
ROOT=Path('/workspace/master-betting'); sys.path.insert(0,str(ROOT))
from models.grade_evidence import statistic, matched_rows, explicit_dnp
from models.harness import norm_name
OUT=Path(__file__).parent; CACHE=OUT/'boxes'; CACHE.mkdir(exist_ok=True)
SPORT={'nba':'basketball/nba','nhl':'hockey/nhl','nfl':'football/nfl'}
SPEC={'shots_on_goal':{'nhl':[('S',)]},'points':{'nhl':[('G',),('A',)],'nba':[('PTS',)]},'assists':{'nba':[('AST',)],'nhl':[('A',)]},
      'threes':{'nba':[('3PT',)]},'rebounds':{'nba':[('REB',)]},'receptions':{'nfl':[('receiving','REC')]},'reception_yds':{'nfl':[('receiving','YDS')]}}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=25) as r: return json.load(r)
def summary(lg,eid):
    p=CACHE/f'{lg}_{eid}.json'
    if p.exists():
        b=json.loads(p.read_text())
        if b['header']['competitions'][0]['status']['type'].get('completed'): return b
    b=get(f'https://site.api.espn.com/apis/site/v2/sports/{SPORT[lg]}/summary?event={eid}'); p.write_text(json.dumps(b)); return b
# all events on the slate
events={}
for lg in SPORT:
    sb=get(f'https://site.api.espn.com/apis/site/v2/sports/{SPORT[lg]}/scoreboard?dates=20261029&limit=100')
    for e in sb.get('events',[]): events[(lg,e['id'])]=e['shortName']
boxes={k:summary(*k) for k in events}
def find(lg,player,eid=None):
    for (l,i),b in boxes.items():
        if l!=lg or (eid and str(i)!=str(eid)): continue
        if matched_rows(b,lg,player): return i,b
    return None,None
def extra(lg,player,b):
    rows=matched_rows(b,lg,player); d={}
    for cat,row in rows:
        labels=cat.get('labels') or []; st=row.get('stats') or []
        for k in ('MIN','TOI','PPTOI','SHFT','TGTS','A','G','S','BS','HT'):
            if k in labels and labels.index(k)<len(st): d.setdefault(k,st[labels.index(k)])
        if row.get('didNotPlay'): d['DNP']=True
    comp=b['header']['competitions'][0]; sc={c['homeAway']:(c['team']['abbreviation'],int(c.get('score') or 0)) for c in comp['competitors']}
    d['final']=f"{sc['away'][0]} {sc['away'][1]} @ {sc['home'][0]} {sc['home'][1]}"; d['margin']=abs(sc['away'][1]-sc['home'][1])
    d['ot']=comp['status']['type'].get('detail','')
    return d
def grade(lg,player,stat,side,line,eid=None):
    i,b=find(lg,player,eid)
    if b is None: return dict(result='pending/unfound')
    st=b['header']['competitions'][0]['status']['type']
    done=bool(st.get('completed')); state=st.get('detail')
    if st.get('state')=='pre': return dict(result='pending',state=state)
    if explicit_dnp(b,lg,player): return dict(result='void' if done else 'live',note='DNP',state=state)
    v=statistic(b,lg,player,SPEC[stat][lg])
    if v is None: return dict(result='unresolved' if done else 'live',state=state)
    under=side in('under','Less')
    if done: res='hit' if ((v<line) if under else (v>line)) else 'miss'
    elif under and v>line: res='miss'          # locked: an under that has already gone over cannot win
    elif (not under) and v>line: res='hit'
    else: res='live'
    return dict(result=res,locked=not done,actual=v,dist=round(v-line,1),state=state,**extra(lg,player,b))
STAT=lambda m:m.split('player_')[-1]
out={}
for name,path in [('slip1_best20_v1','data/lists/best20_2026-10-29.json'),('slip2_top20_v2','data/lists/dabble_top20_v2_2026-10-29.json')]:
    d=json.loads((ROOT/path).read_text()); rows=[]
    for r in d['rows']:
        g=grade(r['league'],r['player'],STAT(r['market']),r['selection'],r['line'],r['event_id'])
        rows.append(dict(rank=r['rank'],player=r['player'],league=r['league'],stat=STAT(r['market']),side=r['selection'],line=r['line'],
            model=r['model_prob'],honest=r.get('honest_prob'),cal=r.get('calibrated_prob') or r.get('cal_prob'),book=r.get('market_nv'),game=r.get('game_label'),**g))
    out[name]=rows
p=json.loads((ROOT/'research/plans/plan_2026-10-29.json').read_text()); rows=[]
for i,r in enumerate(p['list_b_gaps'],1):
    g=grade(r['league'],r['player'],r['market'],r['side'],r['line'])
    rows.append(dict(rank=i,player=r['player'],league=r['league'],stat=r['market'],side=r['side'],line=r['line'],model=r['model'],cal=r['cal'],book=r['book_nv'],gap=r['gap'],**g))
out['less_gap_list_b']=rows
(OUT/'graded.json').write_text(json.dumps(out,indent=1,default=str))
for k,rows in out.items():
    print('==',k)
    for r in rows: print(r['rank'],r['player'],r['side'],r['line'],r['stat'],round(r['model']*100,1),r['result'],r.get('actual'),r.get('dist'),r.get('TOI') or r.get('MIN'),r.get('state'),r.get('final',''))
