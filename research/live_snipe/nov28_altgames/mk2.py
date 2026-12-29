import json, math, sys, collections
sys.path.insert(0,'../nov28_big'); sys.path.insert(0,'.')
from spec_helpers import key
PMIN=0.80
C=json.load(open('cands_games.json'))
# injury-informed direction filters for NBA (model ignores injuries)
def ok(c):
    g,l=c['game'],c['leg']
    if c['sport']=='nhl': return c['market']=='SPREAD'   # NHL totals model biased low -> skip
    if c['market']=='TOTAL': return c['ask_now']>=0.88   # only deep/low alt totals (injury-depleted rosters)
    if g=='PHI @ HOU': return l.startswith('Houston over')   # PHI missing Embiid/LeBron/Brown
    if g=='IND @ CHI': return not l.startswith('Chicago over')  # CHI missing Powell, Giddey Q
    if g=='ORL @ WSH': return not l.startswith('Orlando over')  # ORL missing Banchero/Isaac/Porter
    if g=='OKC @ MIL': return c['market']=='SPREAD'   # both sides depleted
    if g=='BKN @ CHA': return not l.startswith('Charlotte over')  # CHA missing Knueppel/Schroder
    return True
slots=collections.defaultdict(list)
for c in C:
    if c['p']<PMIN or not ok(c) or not (0.76<=c['ask_now']<=0.95): continue
    slot=(c['game'],c['market'],c['team'] if c['market']=='TEAM_TOTAL' else '')
    slots[slot].append(c)
GL=[]
for s,v in sorted(slots.items()):
    v.sort(key=lambda c:(c['ask_now'],-c['p']))  # hardest that still has p>=0.80 & ask 0.78+
    GL.append(v[0])
# max 3 per NBA game: spread, total, and one team total (higher p)
byg=collections.defaultdict(list)
for c in GL: byg[c['game']].append(c)
GL=[]
for g,v in byg.items():
    sp=[c for c in v if c['market']=='SPREAD']; to=[c for c in v if c['market']=='TOTAL']; tt=sorted([c for c in v if c['market']=='TEAM_TOTAL'],key=lambda c:-c['p'])
    GL+=sp[:1]+to[:1]+tt[:1]
used=set(json.load(open('../nov28_big/pool.json'))['used'])
G=json.load(open('../nov28_big/placed.json'))
big=set()
for t in ('BIG250','BIG500','BIG750'): big|={l['ticker'] for l in G[t]['legs']}
nfl=[c for c in json.load(open('../nov28_big/nfl29/pool_nfl.json')) if c['p']>=PMIN and c['ask_now']<=c['p'] and c['ask_size']>=10 and c['ticker'] not in used]
nhlp=[c for c in json.load(open('../nov28_big/pool.json'))['U'] if c['p']>=PMIN and c['ask_now']<=c['p'] and c['ask_size']>=10 and c['ticker'] not in used]
TARGET=float(sys.argv[1]) if len(sys.argv)>1 else 1700
legs=list(GL); pa=math.prod(c['ask_now'] for c in legs)
props=sorted(nfl+nhlp,key=lambda c:(c['ticker'] in big, -c['p']))
cnt=collections.Counter(c['game'] for c in legs); usedp=set()
for maxg in (1,2,3):
  for c in props:
    if 1/pa>=TARGET: break
    if c in legs or key(c['player']) in usedp or cnt[c['game']]>=maxg+ (3 if c['sport']=='nhl' else 0) and False: continue
    if cnt[c['game']]>=maxg + (1 if c['sport']=='nhl' else 0): continue
    legs.append(c); usedp.add(key(c['player'])); cnt[c['game']]+=1; pa*=c['ask_now']
gl=[c for c in legs if c.get('kind')=='GAME']; pr=[c for c in legs if c.get('kind')!='GAME']
mj=math.prod(c['p'] for c in legs)
print('n',len(legs),'GL',len(gl),'props',len(pr),'(overlap w/ BIG',sum(c['ticker'] in big for c in pr),')','posted',round(1/pa,1),'model_joint',f'{mj:.4%}','fair',round(1/mj),'minp',round(min(c['p'] for c in legs),3),'meanp',round(sum(c['p'] for c in legs)/len(legs),3),'games',len(cnt),'maxper',cnt.most_common(1))
for c in gl: print('  GL',c['game'],c['leg'],c['ask_now'],round(c['p'],3))
json.dump(legs,open('legs_AG800.json','w'),indent=1,default=str)
