import json, math, sys, collections
sys.path.insert(0,'../nov28_big'); sys.path.insert(0,'.')
from spec_helpers import key
NPROPS=int(sys.argv[1]) if len(sys.argv)>1 else 15
C={c['leg']+'|'+c['game']:c for c in json.load(open('cands_games.json'))}
pick=[('BKN @ CHA','NOT: Charlotte wins by over 15.5 points'),('BKN @ CHA','Brooklyn over 90.5 points scored'),
('IND @ CHI','NOT: Chicago wins by over 8.5 points'),('OKC @ MIL','NOT: Oklahoma City wins by over 21.5 points'),
('ORL @ WSH','NOT: Orlando wins by over 13.5 points'),('ORL @ WSH','Washington over 100.5 points scored'),
('PHI @ HOU','Houston over 107.5 points scored'),
('ANA @ LAK','NOT: Los Angeles wins by over 2.5 goals'),('SJS @ COL','NOT: Colorado wins by over 2.5 goals'),('NYI @ PHI','NOT: Philadelphia wins by over 2.5 goals'),('TOR @ PIT','NOT: Pittsburgh wins by over 2.5 goals'),('NSH @ DET','NOT: Detroit wins by over 2.5 goals'),('WSH @ STL','NOT: Washington wins by over 2.5 goals'),('CGY @ NYR','NOT: New York R wins by over 2.5 goals'),('TBL @ FLA','NOT: Florida wins by over 2.5 goals')]
GL=[]
for g,l in pick:
    c=dict(C[l+'|'+g]); 
    if c['sport']=='nhl': c['game']={'NYI @ PHI':'NYI @ PHI'}.get(c['game'],c['game'])
    GL.append(c)
# props: exclude every ticker in today's tickets
used=set(json.load(open('../nov28_big/pool.json'))['used'])
G=json.load(open('../nov28_big/placed.json'))
for t in ('BIG250','BIG500','BIG750'): used|={l['ticker'] for l in G[t]['legs']}
nfl=[c for c in json.load(open('../nov28_big/nfl29/pool_nfl.json')) if c['ticker'] not in used and c['p']>=0.70 and c['ask_now']<=c['p'] and c['ask_size']>=10]
def sc(c): return math.log(1/c['ask_now'])/math.log(1/c['p'])
by=collections.defaultdict(list)
for c in nfl: by[c['game']].append(c)
for g in by: by[g].sort(key=lambda c:(-sc(c),-c['p']))
props=[];usedp=set()
for rnd in range(3):
    for g in sorted(by,key=lambda g:-sc(by[g][0]) if by[g] else 0):
        if len(props)>=NPROPS: break
        cand=[c for c in by[g] if key(c['player']) not in usedp]
        if cand: props.append(cand[0]); usedp.add(key(cand[0]['player']))
for c in GL: c.setdefault('kind','GAME')
legs=GL+props
pa=math.prod(c['ask_now'] for c in legs); mj=math.prod(c['p'] for c in legs)
print('n',len(legs),'GL',len(GL),'props',len(props),'posted',round(1/pa,1),'model_joint',f'{mj:.4%}','fair',round(1/mj),'minp',round(min(c['p'] for c in legs),3),'games',len({c['game'] for c in legs}))
print('unused nfl pool',len(nfl))
json.dump(legs,open(f'legs_AG{NPROPS}.json','w'),indent=1,default=str)
